# -*- coding: utf-8 -*-
"""ダミー環境(架空の人とサンプルのデータが入った環境)を1つ作る。

使い方(app.py と同じフォルダで実行する):
  python dummy.py

  - 環境の名前は「ダミー環境」(同じ名前の環境があれば「ダミー環境2」「ダミー環境3」…)
  - メインの環境のマネージャー(admin を除く)を、この環境のマネージャーとしても登録する。登録された人は、
    ログインの後の環境を選ぶ画面から入れる(admin はシステム管理の「環境」で「開く」)
  - 必要なときだけ付ける: --name 名前(環境の名前を決める。同じ名前の環境があれば作らない)
                          --manager ログインID(ほかの人もマネージャーとして登録する。何人でも)

作るもの(日付はすべて今日を基準にした営業日):
  - 環境(システム管理の「環境」で追加したときと同じ処理。使う機能はすべて)
  - 架空のマネージャー1名とメンバー6名(ログインID dummy00〜dummy06。ログインはできない)・チーム2つ
  - タスク18件(進捗の記載・マネージャーのコメントと返信・状態の変更の記録・計画・必要スキル・成果)
  - 定型業務6件(リマインドの設定3件と完了の記録)・年休11件
  - スキル12項目と到達度・到達度の変更の記録・業務4つ・週報の対象者・メールアドレス(example.com)

変えないもの: ほかの環境・すべての環境で共通の勤務パターンと勤務表・基本設定・config.py・ldap_client.py。
環境の一覧(instance/environments.json)は、変える前に控え(environments.json.bak-before-dummy-日時)を作る。
メールは送らない(週報・期限超過通知・定型業務リマインドの自動送信はオフのまま)。AI にも接続しない。
サーバーを動かしたままでも実行できる(環境の一覧は、画面からの追加と同じ鍵をかけて書き換える)。
消すときは、admin でシステム管理の「環境」を開き、その環境を「停止」してから「削除」する。
"""
import argparse
import os
import re
import shutil
import sys
from datetime import datetime, time, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_NAME = "ダミー環境"
CREATED_BY = "dummy.py"
LOGIN_ID_MAX = 64
_BAD_LOGIN_ID = re.compile(r"[\s\x00-\x1f\x7f]")

# ---- 人とチーム -------------------------------------------------------------------------------------
MANAGER = ("dummy00", "早川 誠")
MEMBERS = [
    ("dummy01", "青木 翔太"),
    ("dummy02", "石井 美咲"),
    ("dummy03", "上田 健"),
    ("dummy04", "遠藤 由美"),
    ("dummy05", "小川 大輔"),
    ("dummy06", "木村 彩"),
]
TEAMS = [
    ("総務チーム", ["dummy00", "dummy01", "dummy02", "dummy03", "dummy06"]),
    ("事務チーム", ["dummy00", "dummy03", "dummy04", "dummy05"]),
]

# ---- スキル(区分は app.py の SKILL_TECHNICAL など。到達度は Lv0〜3) -------------------------------
SKILLS = [
    ("technical", "Excelで表を作る", "表を作り、かんたんな計算式で合計や平均を出す。"),
    ("technical", "Excelで数字を集計する", "並べ替え・絞り込み・合計で、数字をまとめる。"),
    ("technical", "Wordで文書を作る", "お知らせ・案内文・手順書を、読みやすく作る。"),
    ("technical", "PowerPointで資料を作る", "会議や説明会で使う資料を作る。"),
    ("technical", "メールの書き方", "用件が伝わるメールを、ていねいに書く。"),
    ("technical", "ファイルの整理", "決まった場所・名前でファイルを保存し、すぐに見つけられるようにする。"),
    ("conceptual", "段取り・スケジュール管理", "やることの順番と期限を決めて、間に合うように進める。"),
    ("conceptual", "ムダや困りごとに気づく", "いつもの仕事の中で、もっと楽にできるところを見つける。"),
    ("conceptual", "改善のアイデアを出す", "気づいたことを、具体的なやり方の案にする。"),
    ("human", "報告・連絡・相談", "必要なことを、早めに・正しく周りに伝える。"),
    ("human", "電話・来客の対応", "ていねいに応対し、用件を正しく取り次ぐ。"),
    ("human", "人に教える", "新しい人や後輩に、仕事のやり方を教える。"),
]
# メンバーの今の到達度(書いていないスキルは Lv0 = 行を作らない)
RATINGS = {
    "dummy01": {"Excelで表を作る": 2, "Excelで数字を集計する": 1, "Wordで文書を作る": 2, "メールの書き方": 2,
                "ムダや困りごとに気づく": 2, "改善のアイデアを出す": 1, "報告・連絡・相談": 1, "電話・来客の対応": 2},
    "dummy02": {"Excelで表を作る": 2, "Wordで文書を作る": 2, "PowerPointで資料を作る": 2, "段取り・スケジュール管理": 1,
                "報告・連絡・相談": 2, "電話・来客の対応": 1, "人に教える": 1},
    "dummy03": {"Excelで表を作る": 3, "Excelで数字を集計する": 2, "Wordで文書を作る": 2, "メールの書き方": 2,
                "ファイルの整理": 1, "ムダや困りごとに気づく": 2, "改善のアイデアを出す": 2, "段取り・スケジュール管理": 2,
                "人に教える": 2},
    "dummy04": {"Excelで表を作る": 2, "Excelで数字を集計する": 2, "PowerPointで資料を作る": 1, "メールの書き方": 1,
                "ムダや困りごとに気づく": 1},
    "dummy05": {"Wordで文書を作る": 1, "メールの書き方": 2, "ファイルの整理": 2, "改善のアイデアを出す": 1,
                "段取り・スケジュール管理": 1, "報告・連絡・相談": 1},
    "dummy06": {"Excelで表を作る": 1, "PowerPointで資料を作る": 2, "報告・連絡・相談": 1, "電話・来客の対応": 1,
                "人に教える": 1},
}
# 到達度の変更の記録(マネージャーが変えたもの): (ログインID, スキル, 前, 後, 今日から何営業日前)
LEVEL_CHANGES = [
    ("dummy02", "PowerPointで資料を作る", 1, 2, 50),
    ("dummy03", "Wordで文書を作る", 1, 2, 35),
    ("dummy04", "Excelで数字を集計する", 1, 2, 25),
    ("dummy03", "ファイルの整理", 0, 1, 15),
    ("dummy06", "電話・来客の対応", 0, 1, 10),
    ("dummy05", "ファイルの整理", 1, 2, 6),
]
# 業務(スキルマップの横軸の「業務」)と必要なレベル
OPERATIONS = [
    ("書類・資料の作成", "お知らせ・手順書・会議の資料を作る。",
     [("Wordで文書を作る", 2), ("PowerPointで資料を作る", 1), ("ファイルの整理", 1)]),
    ("数字の集計", "毎月の数字を集めて、表にまとめる。",
     [("Excelで表を作る", 2), ("Excelで数字を集計する", 1)]),
    ("窓口・問い合わせ対応", "電話・来客・メールの問い合わせに答え、担当に取り次ぐ。",
     [("電話・来客の対応", 2), ("メールの書き方", 1), ("報告・連絡・相談", 1)]),
    ("新人の受け入れ", "新しく来た人に仕事を教え、早く慣れるように支える。",
     [("人に教える", 2), ("段取り・スケジュール管理", 1)]),
]

# ---- タスク(日付は今日から何営業日後。負は前。"manager" は架空のマネージャー) -------------------------
#   steps: (手順, 実行予定日, 完了か)   comments: (日, ログインID, 本文)   done: 完了にした日   hold: 保留にした日
TASKS = [
    # ---- 完了(6) ----
    dict(title="毎月の経費の集計表を作り直す", status="完了", priority="高", scale="2w", start=-58, due=-40, done=-41,
         assignees=["dummy03"], skills=[("Excelで数字を集計する", 2), ("Excelで表を作る", 2)],
         description="電卓で計算していた経費の集計を、Excel の表で自動で合計されるようにする。",
         comments=[(-55, "dummy03", "今の集計のやり方を書き出しました（12の手順）。"),
                   (-47, "manager", "新しい表の計算が合っているか、確かめた結果を教えてください。"),
                   (-46, "dummy03", "先月の分で試し、今までの結果と同じになりました。"),
                   (-41, "dummy03", "今月から新しい表で集計しています。")],
         steps=[("今のやり方を書き出す", -55, True), ("新しい表を作る", -48, True), ("計算が合うか確かめる", -46, True),
                ("使い始める", -41, True)],
         outcome=dict(qe=10, qeu="ｈ/月", qa=12, qau="ｈ/月", note="電卓での計算をやめ、表で自動で合計されるようにした。",
                      le="集計の手間と計算ミスを減らしたい", la="毎月の集計が10分で終わるようになった")),
    dict(title="会議の資料のひな形を作る", status="完了", priority="中", scale="1w", start=-50, due=-42, done=-43,
         assignees=["dummy02"], skills=[("PowerPointで資料を作る", 2)],
         description="定例会議の資料の形をそろえ、作る時間を短くする。",
         comments=[(-49, "dummy02", "今使っている資料を5種類集めて、共通の項目をまとめました。"),
                   (-43, "dummy02", "ひな形を共有フォルダに置きました。")],
         steps=[], outcome=dict(qe=2, qeu="ｈ/月", qa=3, qau="ｈ/月", note="資料づくりの時間を短くした。",
                                le="資料の形をそろえたい", la="資料づくりが1回30分ほど短くなった")),
    dict(title="よくある問い合わせの回答集を作る", status="完了", priority="中", scale="2w", start=-42, due=-25, done=-27,
         assignees=["dummy01"], skills=[("電話・来客の対応", 1)],
         description="よくある問い合わせの答え方と、担当への取り次ぎ方をまとめる。",
         comments=[(-40, "dummy01", "よくある問い合わせを20件集めました。"),
                   (-33, "manager", "取り次ぎ先の連絡先も載せてください。"),
                   (-32, "dummy01", "連絡先の一覧を足しました。"),
                   (-27, "dummy01", "回答集をみんなに共有しました。")],
         steps=[], outcome=dict(le="答え方のばらつきをなくしたい",
                                la="回答集を共有し、新しい人も答えられるようになった")),
    dict(title="共有フォルダの整理", status="完了", priority="低", scale="3d", start=-32, due=-22, done=-23,
         assignees=["dummy06"], skills=[],
         description="フォルダの名前の付け方と、古いファイルの置き場所を決める。",
         comments=[(-30, "dummy06", "今のフォルダの数と使われ方を調べました。"),
                   (-23, "dummy06", "ルールを決めて、全員に案内しました。")],
         steps=[], outcome=dict(qa=1, qau="ｈ/月", note="ファイルを探す時間が減った。",
                                le="ファイルを探す時間を減らしたい", la="名前の付け方を決めて、全員に案内した")),
    dict(title="アンケートの集計表を作る", status="完了", priority="中", scale="1w", start=-26, due=-15, done=-16,
         assignees=["dummy04", "dummy05"], skills=[("Excelで数字を集計する", 2), ("Excelで表を作る", 1)],
         description="社内アンケートの集計を、Excel の表で楽にする。",
         comments=[(-24, "dummy04", "集計する項目を決めました。"),
                   (-20, "dummy05", "表の下書きを作りました。"),
                   (-16, "dummy04", "前回のアンケートで試して、完成しました。")],
         steps=[], outcome=dict(qe=4, qeu="ｈ/月", qa=5, qau="ｈ/月", note="手で数えていた集計を、表で行うようにした。",
                                le="集計の手間を減らしたい", la="回答を貼り付けるだけで集計できるようになった")),
    dict(title="新人向けの仕事の説明資料を作る", status="完了", priority="低", scale="1w", start=-18, due=-8, done=-9,
         assignees=["dummy02"], skills=[("PowerPointで資料を作る", 1), ("人に教える", 1)],
         description="新しく来た人が最初の1週間で読む資料を作る。",
         comments=[(-16, "dummy02", "目次を作りました。"),
                   (-9, "dummy02", "資料ができました。次に来る新人から使います。")],
         steps=[], outcome=dict(le="新人が早く仕事に慣れるようにしたい", la="新人の質問が減り、早く慣れるようになった")),
    # ---- 進行中(7) ----
    dict(title="毎週の報告書を作りやすくする", status="進行中", priority="高", scale="1m", start=-14, due=11,
         assignees=["dummy03"], skills=[("Excelで表を作る", 2), ("Wordで文書を作る", 1)],
         description="毎週の報告書を、ひな形と集計表で短い時間で作れるようにする。",
         comments=[(-13, "dummy03", "今の作り方を書き出しました（8の手順）。"),
                   (-7, "dummy03", "数字を集める表を作りました。"),
                   (-2, "dummy03", "報告書の形を決めました。来週からひな形づくりに取りかかります。")],
         steps=[("今の作り方を書き出す", -13, True), ("数字を集める表を作る", -7, True), ("報告書の形を決める", -3, True),
                ("ひな形を作る", 4, False), ("試して直す", 9, False)],
         outcome=dict(qe=8, qeu="ｈ/月", le="毎週の作業の時間を短くしたい")),
    dict(title="入力ミスのチェック表を作る", status="進行中", priority="中", scale="2w", start=-17, due=-2,
         assignees=["dummy04"], skills=[("Excelで数字を集計する", 2)],
         description="書類の入力ミスを、チェック表で見つけやすくする。",
         comments=[(-15, "dummy04", "ミスの多い項目を3つに絞りました。"),
                   (-5, "dummy04", "チェック表を作っています。確かめる項目が増えたため、遅れています。")],
         steps=[("ミスの多い項目を調べる", -14, True), ("チェック表を作る", -7, False), ("試す", -3, False)],
         outcome=dict(qe=5, qeu="ｈ/月", le="入力ミスを減らしたい")),
    dict(title="仕事の手順書の見直し", status="進行中", priority="中", scale="2w", start=-20, due=7,
         assignees=["dummy01"], skills=[("Wordで文書を作る", 1)],
         description="古くなった手順書を、今のやり方に合わせて直す。",
         comments=[(-19, "dummy01", "直す章を決めました（全5章のうち3章）。"),
                   (-15, "dummy01", "第1章を直しました。")],
         steps=[("直す章を決める", -19, True), ("第1章〜第3章を直す", -9, False), ("見てもらう", 4, False)],
         outcome=dict(le="手順書を今のやり方に合わせたい")),
    dict(title="申請書のひな形を作る", status="進行中", priority="高", scale="1m", start=-10, due=14,
         assignees=["dummy05"], skills=[("Wordで文書を作る", 1), ("改善のアイデアを出す", 1)],
         description="手書きの申請書を、パソコンで入力できるひな形にする。",
         comments=[(-9, "dummy05", "申請書に必要な項目を決めました。"),
                   (-4, "manager", "申請を確認する人の順番も確かめておいてください。")],
         steps=[("必要な項目を決める", -9, True), ("ひな形を作る", 2, False), ("記入例を作る", 7, False),
                ("使ってもらう", 12, False)],
         outcome=dict(qe=6, qeu="ｈ/月", le="申請の手間を半分にしたい")),
    dict(title="Excel の勉強会の準備", status="進行中", priority="低", scale="3d", start=-6, due=6,
         assignees=["dummy06", "dummy02"], skills=[("人に教える", 1), ("Excelで表を作る", 2)],
         description="Excel の基本を学ぶ勉強会を開く。",
         comments=[(-5, "dummy06", "テーマを表の作り方に決めました。"),
                   (-1, "dummy02", "資料の半分ができました。")],
         steps=[("テーマを決める", -5, True), ("資料を作る", 2, False), ("勉強会を開く", 5, False)],
         outcome=dict(le="Excel を使える人を増やしたい")),
    dict(title="備品の在庫表の見直し", status="進行中", priority="低", scale="3d", start=-6, due=-1,
         assignees=["dummy04"], skills=[],
         description="備品の在庫表の項目を見直し、足りない物がすぐ分かるようにする。",
         comments=[(-4, "dummy04", "今の在庫表の困っている点を書き出しました。")],
         steps=[], outcome=dict(le="備品の在庫切れをなくしたい")),
    dict(title="問い合わせの記録表を作る", status="進行中", priority="中", scale="2w", start=-8, due=10,
         assignees=["dummy03", "dummy05"], skills=[("Excelで表を作る", 1)],
         description="問い合わせの件数と内容を、1つの表で見られるようにする。",
         comments=[(-7, "dummy05", "記録したい項目を確かめました。"),
                   (-3, "dummy03", "表の形を考えています。")],
         steps=[], outcome=dict(le="問い合わせの多い内容をすぐにつかみたい")),
    # ---- 未着手(3) ----
    dict(title="来年の行事予定表を作る", status="未着手", priority="中", scale="1w", start=-1, due=3,
         assignees=["dummy01"], skills=[("段取り・スケジュール管理", 1)],
         description="来年の行事と締め切りを、1枚の予定表にまとめる。",
         comments=[], steps=[("今年の予定表を見直す", 1, False), ("予定表の案を作る", 3, False)], outcome={}),
    dict(title="名刺と封筒の在庫を確かめる", status="未着手", priority="低", scale="half_d", start=4, due=8,
         assignees=["dummy06"], skills=[],
         description="名刺と封筒の残りを数え、足りない物を注文する。",
         comments=[], steps=[("残りを数える", 5, False), ("注文する物をまとめる", 8, False)], outcome={}),
    dict(title="来客用の案内表示を作る", status="未着手", priority="中", scale="1w", start=6, due=22,
         assignees=["dummy05"], skills=[("PowerPointで資料を作る", 1)],
         description="受付と会議室の場所が分かる案内表示を作る。",
         comments=[], steps=[("案内が必要な場所を調べる", 8, False), ("案内表示の案を作る", 14, False),
                             ("貼り出す", 20, False)],
         outcome={}),
    # ---- 保留(2) ----
    dict(title="会議のペーパーレス化", status="保留", priority="低", scale="1m", start=-30, due=25, hold=-24,
         assignees=["dummy03"], skills=[("改善のアイデアを出す", 2)],
         description="会議の資料を紙で配らず、画面で見るようにする。",
         comments=[(-28, "dummy03", "やり方の候補を2つに絞りました。"),
                   (-24, "dummy03", "ほかの仕事を先にするため、いったん保留にします。"),
                   (-23, "manager", "わかりました。来月に再開を考えましょう。"),
                   (-23, "dummy03", "はい、よろしくお願いします。")],
         steps=[("やり方の候補を比べる", -27, True), ("試すときの計画を立てる", 15, False)], outcome={}),
    dict(title="古い書類のスキャンと保存", status="保留", priority="中", scale="3w", start=-35, due=18, hold=-29,
         assignees=["dummy01", "dummy04"], skills=[],
         description="紙で残している古い書類をスキャンして、共有フォルダに保存する。",
         comments=[(-33, "dummy01", "スキャンする書類の種類を決めました。"),
                   (-29, "dummy01", "スキャナーの準備を待つため、保留にします。")],
         steps=[("スキャンする書類を決める", -33, True), ("スキャンの手順を決める", 10, False)], outcome={}),
]

# ---- 定型業務(頻度の単位は 日・週・月・期・年) -----------------------------------------------------
#   reminder: (ルール, 曜日 0=月〜6=日, 月の日, 開始日〔今日から何営業日前〕) または None
ROUTINES = [
    dict(name="問い合わせメールの確認", assignees=["dummy01"], purpose="問い合わせの見落としを防ぐ",
         count=1, unit="日", minutes=15, manual="完", content="問い合わせのメールを確かめ、担当に振り分ける。",
         reminder=("daily", "", "", 15)),
    dict(name="週の会議の資料の準備", assignees=["dummy02"], purpose="1週間の進み具合をみんなで共有する",
         count=1, unit="週", minutes=60, manual="完", content="みんなの仕事の進み具合を集めて、資料にまとめる。",
         reminder=("weekly", "4", "", 20)),
    dict(name="月末の経費の締め", assignees=["dummy03"], purpose="月ごとの経費をまとめて報告する",
         count=1, unit="月", minutes=120, manual="未完", content="月の経費を集計し、報告書を作って共有する。",
         reminder=("monthly", "", "last_bd", 21)),
    dict(name="共有フォルダの片付け", assignees=["dummy06", "dummy04"], purpose="ファイルの置き方のルールを守る",
         count=1, unit="月", minutes=30, manual="未完", content="ルールに合わないファイルを見つけて、正しい場所に移す。",
         reminder=None),
    dict(name="保管している書類の整理", assignees=["dummy05"], purpose="保管の期限が過ぎた書類を残さない",
         count=1, unit="期", minutes=60, manual="完", content="保管の期限を過ぎた書類を確かめ、決まったやり方で処分する。",
         reminder=None),
    dict(name="年末の大掃除の段取り", assignees=["dummy01"], purpose="年末の大掃除を、決まった日に終わらせる",
         count=1, unit="年", minutes=240, manual="未完", content="分担と日程を決め、道具を準備する。",
         reminder=None),
]

# ---- 年休: (ログインID, 今日から何営業日後〔負は前〕, 種別) ------------------------------------------
LEAVES = [
    ("dummy01", -12, "全休"),
    ("dummy02", -8, "午前半休"),
    ("dummy03", -5, "全休"),
    ("dummy04", -3, "午後時間休"),
    ("dummy05", -1, "午後半休"),
    ("dummy06", 2, "全休"),
    ("dummy01", 4, "午前時間休"),
    ("dummy02", 6, "全休"),
    ("dummy03", 9, "午後半休"),
    ("dummy04", 12, "全休"),
    ("dummy05", 15, "全休"),
]


def _say(text):
    print(text, flush=True)


def _parse_args(argv):
    parser = argparse.ArgumentParser(
        description="ダミー環境(架空の人とサンプルのデータが入った環境)を1つ作る。app.py と同じフォルダで "
                    "python dummy.py と実行する(オプションは無くてよい)。")
    parser.add_argument("--name", help="環境の名前(省略すると「{}」。同じ名前があれば番号を付ける)".format(DEFAULT_NAME))
    parser.add_argument("--manager", action="append", default=[], metavar="ログインID",
                        help="メインの環境のマネージャーのほかに、マネージャーとして登録するログインID(何人でも)")
    return parser.parse_args(argv)


def _reserved_ids():
    return {MANAGER[0]} | {username for username, _name in MEMBERS}


def _check_managers(ids, admin_username):
    """--manager のログインIDを確かめる。戻り値: (登録するID, 案内の文の一覧)。誤りがあれば ValueError。"""
    reserved = _reserved_ids()
    chosen, notes = [], []
    for raw in ids:
        login_id = (raw or "").strip()
        if not login_id or len(login_id) > LOGIN_ID_MAX or _BAD_LOGIN_ID.search(login_id):
            raise ValueError("--manager のログインID「{}」は使えません（空白・改行を含まない{}文字以内）。".format(
                raw, LOGIN_ID_MAX))
        if login_id in reserved:
            raise ValueError("--manager に {} は指定できません（ダミーの人のログインIDです）。".format(login_id))
        if login_id == admin_username:
            notes.append("{} は登録しなくても、システム管理からすべての環境を開けるため、登録しません。".format(login_id))
            continue
        if login_id not in chosen:
            chosen.append(login_id)
    return chosen, notes


def _main_env_managers(appmod):
    """メインの環境の有効なマネージャーのログインID(admin とダミーの人の ID を除く。登録の順)。"""
    reserved = _reserved_ids()
    rows = (appmod.User.query.filter_by(role=appmod.ROLE_MANAGER, is_active=True)
            .order_by(appmod.User.id).all())
    return [u.username for u in rows if u.username != appmod.ADMIN_USERNAME and u.username not in reserved]


def _choose_name(appmod, registry, wanted):
    """環境の名前。指定がなければ「ダミー環境」(使われていれば番号を付ける)。使えない名前なら ValueError。"""
    if wanted is not None:
        name = appmod.clean_env_name(wanted)
        problem = appmod._env_name_error(name, registry)
        if problem:
            raise ValueError(problem)
        return name
    for number in range(1, 1000):
        name = DEFAULT_NAME if number == 1 else "{}{}".format(DEFAULT_NAME, number)
        if appmod._env_name_error(name, registry) is None:
            return name
    raise ValueError("「{}」の名前が使い切られています。--name で名前を指定してください。".format(DEFAULT_NAME))


def _backup_registry(shared):
    """環境の一覧のファイルの控えを作る(ファイルが無ければ作らない)。戻り値: 控えのパス または None。"""
    path = os.path.join(shared, "environments.json")
    if not os.path.isfile(path):
        return None
    backup = "{}.bak-before-dummy-{}".format(path, datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, backup)
    return backup


def _main_env_names(appmod, ids):
    """マネージャーとして登録する人の氏名(メインの環境に登録があればその氏名、無ければログインID。ログインすると LDAP の氏名になる)。"""
    names = {}
    for login_id in ids:
        user = appmod.User.query.filter_by(username=login_id).first()
        names[login_id] = appmod.name_override(login_id) or (user.display_name if user is not None else login_id)
    return names


class _Days:
    """今日を基準にした営業日(土日・祝日を除く。app.py の営業日カレンダー)。"""

    def __init__(self, appmod, today):
        self.is_business_day = appmod.is_business_day
        self.today = today

    def day(self, offset):
        """今日から offset 営業日後(負は前)。offset 0 は今日(休日なら次の営業日)。"""
        day = self.today
        while not self.is_business_day(day):
            day += timedelta(days=1)
        step = 1 if offset >= 0 else -1
        for _ in range(abs(offset)):
            day += timedelta(days=step)
            while not self.is_business_day(day):
                day += timedelta(days=step)
        return day

    def at(self, offset, hour, minute=0):
        return datetime.combine(self.day(offset), time(hour, minute))


def _fill(appmod, today, managers, manager_names):
    """今の環境(アプリのコンテキストの中)にサンプルのデータを入れる。戻り値: 作った件数。"""
    db = appmod.db
    days = _Days(appmod, today)
    now = datetime.now()

    # ---- 人 ----
    users = {}
    people = [(MANAGER[0], MANAGER[1], appmod.ROLE_MANAGER)] + [
        (login_id, name, appmod.ROLE_MEMBER) for login_id, name in MEMBERS]
    people += [(login_id, manager_names[login_id], appmod.ROLE_MANAGER) for login_id in managers]
    for login_id, name, role in people:
        user = appmod.User(username=login_id, display_name=name, role=role, is_active=True,
                           created_at=days.at(-60, 9))
        db.session.add(user)
        users[login_id] = user
    db.session.flush()
    users["manager"] = users[MANAGER[0]]
    member_ids = [login_id for login_id, _name in MEMBERS]
    dummies = [MANAGER[0]] + member_ids
    for login_id in dummies:
        db.session.add(appmod.UserEmail(user_id=users[login_id].id, email="{}@example.com".format(login_id)))

    # ---- チーム・勤務(勤務はすべての環境で共通のため作らない。有効な勤務があれば最初の勤務を割り当てる) ----
    for order, (team_name, login_ids) in enumerate(TEAMS, start=1):
        team = appmod.Department(name=team_name, sort_order=order)
        team.users = [users[login_id] for login_id in login_ids]
        db.session.add(team)
    shift = (appmod.WorkShift.query.filter(appmod.WorkShift.is_active.is_(True))
             .order_by(appmod.WorkShift.sort_order, appmod.WorkShift.id).first())
    if shift is not None:
        for login_id in dummies:
            db.session.add(appmod.UserShift(user_id=users[login_id].id, shift_id=shift.id))

    # ---- スキル・到達度・変更の記録・業務 ----
    types = {"technical": appmod.SKILL_TECHNICAL, "conceptual": appmod.SKILL_CONCEPTUAL, "human": appmod.SKILL_HUMAN}
    skills, orders = {}, {}
    for kind, name, description in SKILLS:
        orders[kind] = orders.get(kind, 0) + 1
        skill = appmod.Skill(name=name, skill_type=types[kind], description=description, sort_order=orders[kind],
                             created_at=days.at(-60, 9))
        db.session.add(skill)
        skills[name] = skill
    db.session.flush()
    manager = users["manager"]
    rating_count = 0
    for login_id, levels in RATINGS.items():
        for skill_name, level in levels.items():
            db.session.add(appmod.SkillRating(skill_id=skills[skill_name].id, user_id=users[login_id].id, level=level,
                                              rated_by_id=manager.id, rated_at=days.at(-40, 15), created_at=days.at(-60, 9)))
            rating_count += 1
    for login_id, skill_name, old, new, ago in LEVEL_CHANGES:
        db.session.add(appmod.SkillLevelChange(user_id=users[login_id].id, skill_id=skills[skill_name].id,
                                               old_level=old, new_level=new, source=appmod.CHANGE_MANUAL,
                                               created_at=days.at(-ago, 16), created_by_id=manager.id))
    for order, (op_name, description, needs) in enumerate(OPERATIONS, start=1):
        op = appmod.Operation(name=op_name, description=description, sort_order=order)
        db.session.add(op)
        db.session.flush()
        for skill_name, level in needs:
            db.session.add(appmod.OperationSkill(operation_id=op.id, skill_id=skills[skill_name].id, level=level))

    # ---- タスク ----
    step_count = comment_count = 0
    for spec in TASKS:
        start, due = days.day(spec["start"]), days.day(spec["due"])
        created = min(days.at(spec["start"] - 3, 9), now)
        task = appmod.Task(title=spec["title"], description=spec["description"], status=spec["status"],
                           priority=spec["priority"], scale=spec["scale"], start_date=start, due_date=due,
                           creator_id=manager.id, created_at=created)
        outcome = spec["outcome"]
        task.outcome_quant_estimate = outcome.get("qe")
        task.outcome_quant_estimate_unit = outcome.get("qeu")
        task.outcome_quant_actual = outcome.get("qa")
        task.outcome_quant_actual_unit = outcome.get("qau")
        task.outcome_quant_note = outcome.get("note")
        task.outcome_qual_estimate = outcome.get("le")
        task.outcome_qual_actual = outcome.get("la")
        task.assignees = [users[login_id] for login_id in spec["assignees"]]
        for skill_name, level in spec["skills"]:
            task.skill_reqs.append(appmod.TaskSkill(skill=skills[skill_name], level=level))
        # 状態の変更の記録(作った日に未着手、開始日に進行中、保留・完了の日にその状態)
        changes = [(appmod.STATUS_TODO, created)]
        if spec["status"] != appmod.STATUS_TODO:
            changes.append((appmod.STATUS_DOING, days.at(spec["start"], 9, 30)))
        if spec.get("hold") is not None:
            changes.append((appmod.STATUS_HOLD, days.at(spec["hold"], 17)))
        if spec.get("done") is not None:
            changes.append((appmod.STATUS_DONE, days.at(spec["done"], 17)))
        for status, changed_at in changes:
            task.status_changes.append(appmod.TaskStatusChange(status=status, changed_at=changed_at))
        stamps = [changed_at for _status, changed_at in changes]
        for position, (ago, login_id, body) in enumerate(spec["comments"]):
            written = days.at(ago, 10 + position % 6, 15)
            task.comments.append(appmod.TaskComment(user_id=users[login_id].id, body=body, created_at=written))
            stamps.append(written)
            comment_count += 1
        owner = users[spec["assignees"][0]]
        for position, (title, planned, done) in enumerate(spec["steps"], start=1):
            done_at = days.at(planned, 16, 30) if done else None
            step = appmod.TaskStep(position=position, title=title, planned_date=days.day(planned), done_at=done_at,
                                   done_by_id=owner.id if done else None, created_at=days.at(spec["start"], 11),
                                   created_by_id=owner.id, updated_at=done_at or days.at(spec["start"], 11),
                                   updated_by_id=owner.id)
            task.steps.append(step)
            stamps.append(step.updated_at)
            step_count += 1
        task.updated_at = min(max(stamps), now)
        db.session.add(task)

    # ---- 定型業務・リマインド ----
    reminders = 0
    for spec in ROUTINES:
        routine = appmod.RoutineWork(name=spec["name"], assignee_id=users[spec["assignees"][0]].id,
                                     purpose=spec["purpose"], frequency_count=spec["count"], frequency_unit=spec["unit"],
                                     minutes_per=spec["minutes"], content=spec["content"], manual_status=spec["manual"],
                                     creator_id=manager.id, created_at=days.at(-60, 9), updated_at=days.at(-30, 9))
        routine.set_assignees([users[login_id] for login_id in spec["assignees"]])
        db.session.add(routine)
        db.session.flush()
        if spec["reminder"] is not None:
            rule, weekdays, month_days, ago = spec["reminder"]
            db.session.add(appmod.RoutineReminder(routine_id=routine.id, enabled=True, rule_type=rule, weekdays=weekdays,
                                                  month_days=month_days, holiday_rule="prev",
                                                  start_date=days.day(-ago), updated_by_id=manager.id))
            reminders += 1
    db.session.flush()
    appmod.ensure_routine_occurrences(today, commit=False)
    db.session.flush()
    yesterday = days.day(-1)
    open_count = 0
    for occ in appmod.RoutineOccurrence.query.order_by(appmod.RoutineOccurrence.due_date).all():
        routine = db.session.get(appmod.RoutineWork, occ.routine_id)
        # 毎営業日の業務は、前の営業日と今日の回を未完了に残す(画面に「未完了」が出るように)。ほかは今日より前を完了に
        keep_open = occ.due_date >= (yesterday if routine.frequency_unit == appmod.FREQ_DAY else today)
        if keep_open:
            open_count += 1
            continue
        occ.completed_at = datetime.combine(occ.due_date, time(16, 30))
        occ.completed_by_id = routine.assignee_id

    # ---- 年休 ----
    for login_id, offset, kind in LEAVES:
        db.session.add(appmod.LeaveRequest(user_id=users[login_id].id, leave_date=days.day(offset), leave_type=kind,
                                           created_at=min(days.at(min(offset, 0) - 5, 12), now)))

    db.session.commit()

    # ---- 週報の対象者(メンバー全員。自動送信はオフのまま) ----
    appmod.save_weekly_settings({
        "target_user_ids": sorted(users[login_id].id for login_id in member_ids),
        "target_usernames": {str(users[login_id].id): login_id for login_id in member_ids},
    })
    return {"members": len(MEMBERS), "managers": 1 + len(managers), "teams": len(TEAMS), "tasks": len(TASKS),
            "steps": step_count, "comments": comment_count, "routines": len(ROUTINES), "reminders": reminders,
            "open_occurrences": open_count, "leaves": len(LEAVES), "skills": len(SKILLS), "ratings": rating_count,
            "operations": len(OPERATIONS), "shift": shift.name if shift is not None else None}


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    os.chdir(HERE)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    if not os.path.isfile(os.path.join(HERE, "app.py")):
        _say("app.py が見つかりません。dummy.py は app.py と同じフォルダに置いて実行してください。")
        return 1
    import app as appmod  # noqa: E402  (同じフォルダの app.py)

    main_app = appmod.create_app()
    with main_app.app_context():
        try:
            extra, notes = _check_managers(args.manager, appmod.ADMIN_USERNAME)
        except ValueError as exc:
            _say(str(exc))
            return 1
        for note in notes:
            _say(note)
        main_managers = _main_env_managers(appmod)
        managers = main_managers + [login_id for login_id in extra if login_id not in main_managers]
        shared = appmod.shared_instance_path()
        try:
            registry = appmod.read_env_registry(shared, strict=True)
            name = _choose_name(appmod, registry, args.name)
        except (ValueError, appmod.SettingsFileError) as exc:
            _say("環境を作りませんでした: {}".format(exc))
            return 1
        manager_names = _main_env_names(appmod, managers)
        backup = _backup_registry(shared)
        try:
            entry = appmod.create_environment(name, CREATED_BY, registry["version"])
        except appmod.SettingsConflictError:
            _say("環境を作りませんでした: ちょうど環境の一覧が変わりました。もう一度実行してください。")
            return 1
        except (ValueError, OSError, appmod.SettingsFileError) as exc:
            _say("環境を作りませんでした: {}".format(exc))
            return 1
        key = entry["key"]
        env_app = appmod.env_dispatcher().app_for(key)

    _say("環境を作りました: {}（キー {}・URL /env/{}/）".format(name, key, key))
    if backup:
        _say("環境の一覧の控え: {}".format(os.path.relpath(backup, HERE)))
    today = datetime.now().date()
    with env_app.app_context():
        try:
            counts = _fill(appmod, today, managers, manager_names)
        except Exception as exc:  # 入れる途中で失敗したら、何も入れていない空の環境が残る
            appmod.db.session.rollback()
            _say("サンプルのデータを入れられませんでした（{}: {}）。".format(exc.__class__.__name__, exc))
            _say("空の環境「{}」が残っています。admin でシステム管理の「環境」を開き、停止してから削除してください。".format(name))
            return 1

    shown = ["{}（{}・架空）".format(MANAGER[1], MANAGER[0])] + [
        "{}（{}）".format(manager_names[login_id], login_id) for login_id in managers]
    _say("サンプルのデータを入れました:")
    _say("  マネージャー: {}".format("、".join(shown)))
    _say("  メンバー {members}名・チーム {teams}・タスク {tasks}件（計画の手順 {steps}・進捗の記載とコメント {comments}）".format(**counts))
    _say("  定型業務 {routines}件（リマインド {reminders}件・未完了の回 {open_occurrences}件）・年休 {leaves}件".format(**counts))
    _say("  スキル {skills}項目（到達度 {ratings}件）・業務 {operations}件".format(**counts))
    if counts["shift"]:
        _say("  勤務: 共通の勤務「{}」をメンバーに割り当てました（勤務の設定は変えていません）".format(counts["shift"]))
    _say("メールの自動送信（週報・期限超過通知・定型業務リマインド）はオフのままです。")
    if managers:
        _say("見る: {} はログインの後、環境を選ぶ画面で「{}」を選ぶ（admin はシステム管理の「環境」で「開く」）".format(
            "・".join(managers), name))
    else:
        _say("見る: admin でログインし、システム管理の「環境」で「{}」を「開く」".format(name))
    _say("消す: admin でシステム管理の「環境」を開き、「{}」を停止してから削除".format(name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
