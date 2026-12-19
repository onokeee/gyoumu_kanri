# -*- coding: utf-8 -*-
"""ダミー環境(架空の人とサンプルのデータが入った環境)を1つ作る。

使い方(app.py と同じフォルダで実行する):
  python dummy.py

  - この python にアプリのパッケージ(Flask など)が入っていないとき(ターミナルの python と、flask・pip の
    Python が別のとき)は、flask・pip と同じ Python を探して、その Python で実行し直す

  - 環境の名前は「ダミー環境」(同じ名前の環境があれば「ダミー環境2」「ダミー環境3」…)
  - メインの環境のマネージャー(admin を除く)を、この環境のマネージャーとしても登録する。登録された人は、
    ログインの後の環境を選ぶ画面から入れる(admin はシステム管理の「環境」で「開く」)
  - 必要なときだけ付ける: --name 名前(環境の名前を決める。同じ名前の環境があれば作らない)
                          --manager ログインID(ほかの人もマネージャーとして登録する。何人でも)

作るもの(日付はすべて今日を基準にした営業日。各機能の画面に内容が出るように):
  - 環境(システム管理の「環境」で追加したときと同じ処理。使う機能はすべて)
  - 架空のマネージャー1名とメンバー6名(ログインID dummy00〜dummy06。ログインはできない)・無効化したメンバー1名・
    チーム2つ
  - タスク18件(進捗の記載 約110件・マネージャーのコメントと返信・状態の変更の記録・計画・必要スキル・
    成果〔時間と金額〕。期限超過・計画の遅れ・記載が止まっている・返信の無いコメント・期限が近い未着手・保留を含む)
  - 定型業務6件(リマインド5件〔毎営業日・毎週・毎月・指定日。追加の宛先〕と完了の記録)・年休20件
  - スキル12項目と到達度・マネージャーの変更の記録・スキルの自動更新の記録(判定と上げた到達度・取り消し。
    AI には接続せず記録だけ)・業務4つ
  - 週報の対象者・メールの宛先・メールアドレス(すべて架空の example.com)
  AI の分析(ダッシュボードのエグゼクティブサマリーとスキルマップの「AIで分析」)の結果は作らない(画面で実行する)。

変えないもの: ほかの環境・すべての環境で共通の勤務パターンと勤務表・基本設定・config.py・ldap_client.py。
環境の一覧(instance/environments.json)は、変える前に控え(environments.json.bak-before-dummy-日時)を作る。
メールは送らない(週報・期限超過通知・定型業務リマインドの自動送信はオフのまま)。AI にも接続しない。
サーバーを動かしたままでも実行できる(環境の一覧は、画面からの追加と同じ鍵をかけて書き換える)。
消すときは、admin でシステム管理の「環境」を開き、その環境を「停止」してから「削除」する。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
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
# 無効化したメンバー(異動した人。チーム管理の「無効化されたメンバー」に出る)
INACTIVE_MEMBERS = [("dummy07", "中村 さくら")]
TEAMS = [
    ("総務チーム", ["dummy00", "dummy01", "dummy02", "dummy03", "dummy06"]),
    ("事務チーム", ["dummy00", "dummy03", "dummy04", "dummy05"]),
]

# ---- スキル(区分は app.py の SKILL_TECHNICAL など。到達度は Lv0〜3) -------------------------------
SKILLS = [
    ("technical", "Excel基本操作", "表の作成、合計・平均などの基本的な計算式、印刷の設定。"),
    ("technical", "Excel関数・集計", "SUMIF・VLOOKUP などの関数と、並べ替え・フィルター・ピボットテーブルでの集計。"),
    ("technical", "Excelマクロ作成", "繰り返しの作業を、マクロの記録や VBA で自動にする。"),
    ("technical", "Word文書作成", "お知らせ・案内文・手順書など、読みやすい文書の作成。"),
    ("technical", "PowerPoint資料作成", "会議・説明会で使う、伝わりやすいスライドの作成。"),
    ("technical", "ビジネスメール", "用件が伝わる、ていねいなメールの作成と送受信のマナー。"),
    ("conceptual", "スケジュール管理", "やることの順番と期限を決め、間に合うように進める力。"),
    ("conceptual", "問題発見", "いつもの仕事の中で、ムダや困りごとに気づく力。"),
    ("conceptual", "改善提案", "気づいたことを、具体的なやり方の案にまとめる力。"),
    ("human", "報告・連絡・相談", "必要なことを、早めに・正しく周りに伝える力。"),
    ("human", "電話・来客応対", "ていねいな応対と、用件の正しい取り次ぎ。"),
    ("human", "後輩指導", "新しい人や後輩に、仕事のやり方を教える力。"),
]
# メンバーの今の到達度(書いていないスキルは Lv0 = 行を作らない。下の変更の記録・自動更新の後の値)
RATINGS = {
    "dummy01": {"Excel基本操作": 2, "Excel関数・集計": 1, "Word文書作成": 2, "ビジネスメール": 2,
                "問題発見": 2, "改善提案": 1, "報告・連絡・相談": 1, "電話・来客応対": 2},
    "dummy02": {"Excel基本操作": 2, "Word文書作成": 2, "PowerPoint資料作成": 2, "スケジュール管理": 1,
                "報告・連絡・相談": 2, "電話・来客応対": 1, "後輩指導": 1},
    "dummy03": {"Excel基本操作": 3, "Excel関数・集計": 2, "Excelマクロ作成": 1, "Word文書作成": 2, "ビジネスメール": 2,
                "問題発見": 2, "改善提案": 2, "スケジュール管理": 2, "後輩指導": 2},
    "dummy04": {"Excel基本操作": 2, "Excel関数・集計": 2, "PowerPoint資料作成": 1, "ビジネスメール": 1,
                "問題発見": 1},
    "dummy05": {"Excel基本操作": 1, "Excelマクロ作成": 2, "Word文書作成": 1, "ビジネスメール": 2, "改善提案": 1,
                "スケジュール管理": 1, "報告・連絡・相談": 1},
    "dummy06": {"Excel基本操作": 1, "PowerPoint資料作成": 2, "報告・連絡・相談": 1, "電話・来客応対": 1,
                "後輩指導": 1},
}
# 到達度の変更の記録(マネージャーが到達度の画面で変えたもの): (ログインID, スキル, 前, 後, 今日から何営業日前)
LEVEL_CHANGES = [
    ("dummy03", "Word文書作成", 1, 2, 35),
    ("dummy01", "問題発見", 1, 2, 30),
    ("dummy03", "Excelマクロ作成", 0, 1, 15),
    ("dummy06", "電話・来客応対", 0, 1, 10),
    ("dummy05", "Excelマクロ作成", 1, 2, 6),
]
# スキルの自動更新の記録(タスクを完了にしたときの判定と、上げた到達度。AI には接続せず、記録だけを作る)
#   ups: (ログインID, スキル, 前, 後, 理由, 根拠〔本人の進捗の記載の引用〕, 取り消した日〔今日から何営業日前。無ければ None〕)
AUTO_JUDGMENTS = [
    dict(task="会議の資料のひな形を作る", ups=[
        ("dummy02", "PowerPoint資料作成", 1, 2, "会議の資料のひな形を自分で組み立て、みんなが使える形に仕上げたため。",
         "表紙・今週の予定・進み具合・相談したいことの4ページの形にします。", None)]),
    dict(task="毎月の経費の集計表を作り直す", ups=[
        ("dummy03", "Excel関数・集計", 1, 2, "費目ごとに自動で合計される集計表を一人で作り、使い始めるところまで進めたため。",
         "新しい表ができました。金額を入れると、費目ごとに自動で合計されます。", None)]),
    dict(task="よくある問い合わせの回答集を作る", ups=[
        ("dummy01", "電話・来客応対", 1, 2, "よくある問い合わせ20件の答え方と取り次ぎ方を、一人でまとめたため。",
         "よくある問い合わせを20件集めました。", None)]),
    dict(task="共有フォルダの整理", ups=[]),
    dict(task="アンケートの集計表を作る", ups=[
        ("dummy04", "Excel関数・集計", 1, 2, "書いて答える欄を似た内容ごとに分けて数える集計を、自分で組み立てたため。",
         "似た内容ごとに分けて、件数を数える形にします。", None),
        ("dummy05", "Excel基本操作", 0, 1, "集計表の下書きを作り、表づくりに取り組んだため。",
         "表の下書きを作りました。", None)]),
    dict(task="新人向けの仕事の説明資料を作る", ups=[
        ("dummy02", "後輩指導", 0, 1, "新人が最初の1週間で読む説明資料を作り、教える準備を整えたため。",
         "資料ができました。次に来る新人から使います。", None),
        ("dummy02", "PowerPoint資料作成", 2, 3, "説明資料を一人で作り上げたため。",
         "1日目〜3日目の分ができました。", 8)]),
]
# 業務(スキルマップの横軸の「業務」)と必要なレベル
OPERATIONS = [
    ("書類・資料の作成", "お知らせ・手順書・会議の資料を作る。",
     [("Word文書作成", 2), ("PowerPoint資料作成", 1)]),
    ("数字の集計", "毎月の数字を集めて、表にまとめる。",
     [("Excel基本操作", 2), ("Excel関数・集計", 2), ("Excelマクロ作成", 1)]),
    ("窓口・問い合わせ対応", "電話・来客・メールの問い合わせに答え、担当に取り次ぐ。",
     [("電話・来客応対", 2), ("ビジネスメール", 1), ("報告・連絡・相談", 1)]),
    ("新人の受け入れ", "新しく来た人に仕事を教え、早く慣れるように支える。",
     [("後輩指導", 2), ("スケジュール管理", 1)]),
]

# ---- タスク(日付は今日から何営業日後。負は前。"manager" は架空のマネージャー) -------------------------
#   steps: (手順, 実行予定日, 完了か)   comments: (日, ログインID, 本文)   done: 完了にした日   hold: 保留にした日
# 週報用の項目 {タスクのタイトル: (週報に書く案件名〔別名。空ならタイトル〕, チーム週報の対象か)}。
# ここに無いタスクは、案件名なし・チーム週報の対象(チーム全体の週報には、対象のタスクだけが書かれる)
TASK_REPORTS = {
    "毎週の報告書を作りやすくする": ("報告書の作成の効率化", True),
    "申請書のひな形を作る": ("申請書の様式の統一", True),
    "入力ミスのチェック表を作る": ("入力ミスの防止", True),
    "共有フォルダの整理": ("", False),
    "Excel の勉強会の準備": ("", False),
    "備品の在庫表の見直し": ("", False),
    "名刺と封筒の在庫を確かめる": ("", False),
}

TASKS = [
    # ---- 完了(6) ----
    dict(title="毎月の経費の集計表を作り直す", status="完了", priority="高", scale="2w", start=-58, due=-40, done=-41,
         assignees=["dummy03"], skills=[("Excel関数・集計", 2), ("Excel基本操作", 2)],
         description="電卓で計算していた経費の集計を、Excel の表で自動で合計されるようにする。",
         comments=[(-58, "dummy03", "今日から取りかかります。まず今の集計の流れを確かめます。"),
                   (-57, "dummy03", "今の集計のやり方を、前の担当の方に教えてもらいました。"),
                   (-55, "dummy03", "今の集計のやり方を書き出しました（12の手順）。電卓での計算と転記が半分を占めています。"),
                   (-54, "manager", "手順の一覧を見ました。転記をなくせると大きいですね。"),
                   (-53, "dummy03", "はい、転記をなくすことを一番の目標にします。"),
                   (-51, "dummy03", "表の項目を決めました。費目・日付・金額・担当の4つです。"),
                   (-48, "dummy03", "新しい表ができました。金額を入れると、費目ごとに自動で合計されます。"),
                   (-47, "manager", "新しい表の計算が合っているか、確かめた結果を教えてください。"),
                   (-46, "dummy03", "先月の分で試し、今までの結果と同じになりました。"),
                   (-44, "dummy03", "使い方のメモを1枚にまとめました。"),
                   (-42, "dummy03", "チームのみなさんに使い方を説明しました。質問は2件で、その場で解決しました。"),
                   (-41, "dummy03", "今月から新しい表で集計しています。")],
         steps=[("今のやり方を書き出す", -55, True), ("新しい表を作る", -48, True), ("計算が合うか確かめる", -46, True),
                ("使い始める", -41, True)],
         outcome=dict(qe=10, qeu="ｈ/月", qa=12, qau="ｈ/月", note="電卓での計算をやめ、表で自動で合計されるようにした。",
                      le="集計の手間と計算ミスを減らしたい", la="毎月の集計が10分で終わるようになった")),
    dict(title="会議の資料のひな形を作る", status="完了", priority="中", scale="1w", start=-50, due=-42, done=-43,
         assignees=["dummy02"], skills=[("PowerPoint資料作成", 2)],
         description="定例会議の資料の形をそろえ、作る時間を短くする。",
         comments=[(-50, "dummy02", "今日から取りかかります。まず今使っている資料を集めます。"),
                   (-49, "dummy02", "今使っている資料を5種類集めて、共通の項目をまとめました。"),
                   (-48, "dummy02", "表紙・今週の予定・進み具合・相談したいことの4ページの形にします。"),
                   (-47, "manager", "相談したいことのページは、毎回前のほうにしてください。"),
                   (-46, "dummy02", "わかりました。相談したいことを2ページ目に移しました。"),
                   (-45, "dummy02", "下書きを上田さんに見てもらい、文字を大きくするように言われたので直しました。"),
                   (-43, "dummy02", "ひな形を共有フォルダに置きました。")],
         steps=[], outcome=dict(qe=2, qeu="ｈ/月", qa=3, qau="ｈ/月", note="資料づくりの時間を短くした。",
                                le="資料の形をそろえたい", la="資料づくりが1回30分ほど短くなった")),
    dict(title="よくある問い合わせの回答集を作る", status="完了", priority="中", scale="2w", start=-42, due=-25, done=-27,
         assignees=["dummy01"], skills=[("電話・来客応対", 1)],
         description="よくある問い合わせの答え方と、担当への取り次ぎ方をまとめる。",
         comments=[(-42, "dummy01", "今日から取りかかります。この3か月の問い合わせのメモを集めます。"),
                   (-40, "dummy01", "よくある問い合わせを20件集めました。"),
                   (-38, "dummy01", "20件を「手続き」「場所・時間」「書類」の3つに分けました。"),
                   (-36, "dummy01", "答え方の下書きを10件書きました。"),
                   (-34, "dummy01", "残りの10件の下書きも書き終えました。"),
                   (-33, "manager", "取り次ぎ先の連絡先も載せてください。"),
                   (-32, "dummy01", "連絡先の一覧を足しました。"),
                   (-30, "dummy01", "石井さんと木村さんに読んでもらい、分かりにくい3か所を直しました。"),
                   (-27, "dummy01", "回答集をみんなに共有しました。")],
         steps=[], outcome=dict(qe=3, qeu="ｈ/月", qa=4, qau="ｈ/月",
                                note="問い合わせ1件の対応の時間が3分ほど短くなった（月80件）。",
                                le="答え方のばらつきをなくしたい",
                                la="回答集を共有し、新しい人も答えられるようになった")),
    dict(title="共有フォルダの整理", status="完了", priority="低", scale="3d", start=-32, due=-22, done=-23,
         assignees=["dummy06"], skills=[],
         description="フォルダの名前の付け方と、古いファイルの置き場所を決める。",
         comments=[(-32, "dummy06", "今日から取りかかります。まずフォルダの一覧を作ります。"),
                   (-30, "dummy06", "今のフォルダの数と使われ方を調べました。フォルダは全部で86個ありました。"),
                   (-28, "dummy06", "名前の付け方の案を作りました（日付_内容_担当 の形）。"),
                   (-27, "manager", "案はよいと思います。古いファイルの置き場所も決めてください。"),
                   (-26, "dummy06", "「過去のファイル」フォルダを作り、1年以上使っていないファイルはそこに移すことにしました。"),
                   (-25, "dummy06", "ファイルの移動が終わりました。フォルダは86個から34個に減りました。"),
                   (-23, "dummy06", "ルールを決めて、全員に案内しました。")],
         steps=[], outcome=dict(qa=24000, qau="￥/年",
                                note="使わないファイルを消して、共有ドライブの追加の容量の契約（月2,000円）をやめた。",
                                le="ファイルを探す時間を減らしたい", la="名前の付け方を決めて、全員に案内した")),
    dict(title="アンケートの集計表を作る", status="完了", priority="中", scale="1w", start=-26, due=-15, done=-16,
         assignees=["dummy04", "dummy05"], skills=[("Excel関数・集計", 2), ("Excel基本操作", 1)],
         description="社内アンケートの集計を、Excel の表で楽にする。",
         comments=[(-26, "dummy04", "今日から取りかかります。前回のアンケートの集計のやり方を確かめます。"),
                   (-24, "dummy04", "集計する項目を決めました。"),
                   (-23, "dummy05", "答え方（選ぶ・書く）ごとに、集計の方法を分けます。"),
                   (-20, "dummy05", "表の下書きを作りました。"),
                   (-19, "manager", "書いて答える欄は、どのようにまとめる予定ですか。"),
                   (-18, "dummy04", "似た内容ごとに分けて、件数を数える形にします。"),
                   (-17, "dummy04", "前回のアンケートの回答を貼り付けて試しています。"),
                   (-16, "dummy04", "前回のアンケートで試して、完成しました。")],
         steps=[], outcome=dict(qe=120000, qeu="￥/年", qa=150000, qau="￥/年",
                                note="これまで外に頼んでいた集計（1回25,000円・年6回）を、自分たちで行うようにした。",
                                le="集計を外に頼む費用を減らしたい", la="回答を貼り付けるだけで、自分たちで集計できるようになった")),
    dict(title="新人向けの仕事の説明資料を作る", status="完了", priority="低", scale="1w", start=-18, due=-8, done=-9,
         assignees=["dummy02"], skills=[("PowerPoint資料作成", 1), ("後輩指導", 1)],
         description="新しく来た人が最初の1週間で読む資料を作る。",
         comments=[(-18, "dummy02", "今日から取りかかります。新人のときに困ったことを、みんなに聞いてみます。"),
                   (-17, "dummy02", "5人から聞きました。「どこに何があるか分からない」が一番多かったです。"),
                   (-16, "dummy02", "目次を作りました。"),
                   (-14, "dummy02", "1日目〜3日目の分ができました。"),
                   (-13, "manager", "よくできています。電話の取り方も入れてください。"),
                   (-12, "dummy02", "電話の取り方のページを足しました。"),
                   (-11, "dummy02", "4日目・5日目の分ができました。"),
                   (-9, "dummy02", "資料ができました。次に来る新人から使います。")],
         steps=[], outcome=dict(le="新人が早く仕事に慣れるようにしたい", la="新人の質問が減り、早く慣れるようになった")),
    # ---- 進行中(7) ----
    dict(title="毎週の報告書を作りやすくする", status="進行中", priority="高", scale="1m", start=-14, due=11,
         assignees=["dummy03"], skills=[("Excel基本操作", 2), ("Word文書作成", 1)],
         description="毎週の報告書を、ひな形と集計表で短い時間で作れるようにする。",
         comments=[(-14, "dummy03", "今日から取りかかります。"),
                   (-13, "dummy03", "今の作り方を書き出しました（8の手順）。"),
                   (-12, "dummy03", "数字を集めるのに一番時間がかかっていると分かりました（全体の約6割）。"),
                   (-10, "manager", "数字を集める先は何か所ありますか。"),
                   (-10, "dummy03", "4か所です。1つの表にまとめられるか試してみます。"),
                   (-8, "dummy03", "4か所の数字を1つの表に集める形を考えています。"),
                   (-7, "dummy03", "数字を集める表を作りました。"),
                   (-5, "dummy03", "先週の分で試しました。今までの半分の時間で数字がそろいました。"),
                   (-3, "dummy03", "報告書の形の案を、石井さんに見てもらいました。"),
                   (-2, "dummy03", "報告書の形を決めました。来週からひな形づくりに取りかかります。"),
                   (-1, "dummy03", "ひな形に入れる項目を書き出しています。")],
         steps=[("今の作り方を書き出す", -13, True), ("数字を集める表を作る", -7, True), ("報告書の形を決める", -3, True),
                ("ひな形を作る", 4, False), ("試して直す", 9, False)],
         outcome=dict(qe=8, qeu="ｈ/月", le="毎週の作業の時間を短くしたい")),
    dict(title="入力ミスのチェック表を作る", status="進行中", priority="中", scale="2w", start=-17, due=-2,
         assignees=["dummy04"], skills=[("Excel関数・集計", 2), ("Excelマクロ作成", 1)],
         description="書類の入力ミスを、チェック表で見つけやすくする。",
         comments=[(-17, "dummy04", "今日から取りかかります。この半年の入力ミスの記録を集めます。"),
                   (-15, "dummy04", "ミスの多い項目を3つに絞りました。"),
                   (-14, "dummy04", "3つの項目は、日付・金額・番号でした。"),
                   (-12, "dummy04", "チェック表の作り方を考えています。"),
                   (-10, "manager", "進み具合はいかがですか。期限に間に合いそうですか。"),
                   (-9, "dummy04", "チェックする項目を足してほしいと相談があり、少し遅れそうです。"),
                   (-7, "dummy04", "チェックする項目が3つから7つに増えました。"),
                   (-5, "dummy04", "チェック表を作っています。確かめる項目が増えたため、遅れています。"),
                   (-3, "dummy04", "7つのうち5つのチェックができました。"),
                   (-1, "dummy04", "残りの2つを作っています。来週の前半に試せる見込みです。")],
         steps=[("ミスの多い項目を調べる", -14, True), ("チェック表を作る", -7, False), ("試す", -3, False)],
         outcome=dict(qe=5, qeu="ｈ/月", le="入力ミスを減らしたい")),
    dict(title="仕事の手順書の見直し", status="進行中", priority="中", scale="2w", start=-20, due=7,
         assignees=["dummy01"], skills=[("Word文書作成", 1)],
         description="古くなった手順書を、今のやり方に合わせて直す。",
         comments=[(-20, "dummy01", "今日から取りかかります。今の手順書を読み直します。"),
                   (-19, "dummy01", "直す章を決めました（全5章のうち3章）。"),
                   (-18, "dummy01", "第1章は、使わなくなった書類の説明が残っていました。"),
                   (-17, "dummy01", "第1章の直す点を、石井さんに確かめてもらいました。"),
                   (-15, "dummy01", "第1章を直しました。")],
         steps=[("直す章を決める", -19, True), ("第1章〜第3章を直す", -9, False), ("見てもらう", 4, False)],
         outcome=dict(le="手順書を今のやり方に合わせたい")),
    dict(title="申請書のひな形を作る", status="進行中", priority="高", scale="1m", start=-10, due=14,
         assignees=["dummy05"], skills=[("Word文書作成", 1), ("改善提案", 1)],
         description="手書きの申請書を、パソコンで入力できるひな形にする。",
         comments=[(-10, "dummy05", "今日から取りかかります。今の申請書を集めます。"),
                   (-9, "dummy05", "申請書に必要な項目を決めました。"),
                   (-8, "dummy05", "今の申請書は6種類あり、共通の項目が多いと分かりました。"),
                   (-7, "dummy05", "6種類を2つのひな形にまとめられそうです。"),
                   (-6, "dummy05", "入力する欄の並びを考えています。"),
                   (-4, "manager", "申請を確認する人の順番も確かめておいてください。")],
         steps=[("必要な項目を決める", -9, True), ("ひな形を作る", 2, False), ("記入例を作る", 7, False),
                ("使ってもらう", 12, False)],
         outcome=dict(qe=6, qeu="ｈ/月", le="申請の手間を半分にしたい")),
    dict(title="Excel の勉強会の準備", status="進行中", priority="低", scale="3d", start=-6, due=6,
         assignees=["dummy06", "dummy02"], skills=[("後輩指導", 1), ("Excel基本操作", 2)],
         description="Excel の基本を学ぶ勉強会を開く。",
         comments=[(-6, "dummy06", "今日から取りかかります。参加したい人を聞いてみます。"),
                   (-5, "dummy06", "テーマを表の作り方に決めました。"),
                   (-5, "dummy02", "参加したい人は8人でした。"),
                   (-4, "dummy02", "会議室を予約しました。"),
                   (-3, "manager", "当日の練習用のファイルも用意してください。"),
                   (-2, "dummy06", "練習用のファイルを作ります。"),
                   (-1, "dummy02", "資料の半分ができました。")],
         steps=[("テーマを決める", -5, True), ("資料を作る", 2, False), ("勉強会を開く", 5, False)],
         outcome=dict(le="Excel を使える人を増やしたい")),
    dict(title="備品の在庫表の見直し", status="進行中", priority="低", scale="3d", start=-6, due=-1,
         assignees=["dummy04"], skills=[],
         description="備品の在庫表の項目を見直し、足りない物がすぐ分かるようにする。",
         comments=[(-6, "dummy04", "今日から取りかかります。今の在庫表を確かめます。"),
                   (-4, "dummy04", "今の在庫表の困っている点を書き出しました。"),
                   (-3, "dummy04", "よく使う20品を先に見直すことにしました。"),
                   (-2, "dummy04", "20品のうち12品の項目を直しました。")],
         steps=[], outcome=dict(qe=1500, qeu="￥/月", le="備品の在庫切れと、急ぎの注文の送料をなくしたい")),
    dict(title="問い合わせの記録表を作る", status="進行中", priority="中", scale="2w", start=-8, due=10,
         assignees=["dummy03", "dummy05"], skills=[("Excel基本操作", 1)],
         description="問い合わせの件数と内容を、1つの表で見られるようにする。",
         comments=[(-8, "dummy05", "今日から取りかかります。今の記録のしかたを調べます。"),
                   (-7, "dummy05", "記録したい項目を確かめました。"),
                   (-6, "dummy03", "今は紙のメモとメールに分かれて記録されていました。"),
                   (-5, "manager", "電話の問い合わせも記録できるようにしてください。"),
                   (-4, "dummy05", "わかりました。電話の欄も作ります。"),
                   (-3, "dummy03", "表の形を考えています。"),
                   (-1, "dummy05", "表の下書きができました。明日みんなに見てもらいます。")],
         steps=[], outcome=dict(le="問い合わせの多い内容をすぐにつかみたい")),
    # ---- 未着手(3) ----
    dict(title="来年の行事予定表を作る", status="未着手", priority="中", scale="1w", start=-1, due=3,
         assignees=["dummy01"], skills=[("スケジュール管理", 1)],
         description="来年の行事と締め切りを、1枚の予定表にまとめる。",
         comments=[], steps=[("今年の予定表を見直す", 1, False), ("予定表の案を作る", 3, False)], outcome={}),
    dict(title="名刺と封筒の在庫を確かめる", status="未着手", priority="低", scale="half_d", start=4, due=8,
         assignees=["dummy06"], skills=[],
         description="名刺と封筒の残りを数え、足りない物を注文する。",
         comments=[], steps=[("残りを数える", 5, False), ("注文する物をまとめる", 8, False)],
         outcome=dict(qe=6000, qeu="￥/年", le="まとめて注文して、急ぎの注文の送料をなくしたい")),
    dict(title="来客用の案内表示を作る", status="未着手", priority="中", scale="1w", start=6, due=22,
         assignees=["dummy05"], skills=[("PowerPoint資料作成", 1)],
         description="受付と会議室の場所が分かる案内表示を作る。",
         comments=[], steps=[("案内が必要な場所を調べる", 8, False), ("案内表示の案を作る", 14, False),
                             ("貼り出す", 20, False)],
         outcome={}),
    # ---- 保留(2) ----
    dict(title="会議のペーパーレス化", status="保留", priority="低", scale="1m", start=-30, due=25, hold=-24,
         assignees=["dummy03"], skills=[("改善提案", 2)],
         description="会議の資料を紙で配らず、画面で見るようにする。",
         comments=[(-30, "dummy03", "今日から取りかかります。やり方を調べます。"),
                   (-29, "dummy03", "画面で資料を見る方法は、3つありそうです。"),
                   (-28, "dummy03", "やり方の候補を2つに絞りました。"),
                   (-26, "dummy03", "試すには、会議室に大きな画面が必要と分かりました。"),
                   (-24, "dummy03", "ほかの仕事を先にするため、いったん保留にします。"),
                   (-23, "manager", "わかりました。来月に再開を考えましょう。"),
                   (-23, "dummy03", "はい、よろしくお願いします。")],
         steps=[("やり方の候補を比べる", -27, True), ("試すときの計画を立てる", 15, False)],
         outcome=dict(qe=30000, qeu="￥/年", le="印刷の費用と、資料を配る手間を減らしたい")),
    dict(title="古い書類のスキャンと保存", status="保留", priority="中", scale="3w", start=-35, due=18, hold=-29,
         assignees=["dummy01", "dummy04"], skills=[],
         description="紙で残している古い書類をスキャンして、共有フォルダに保存する。",
         comments=[(-35, "dummy01", "今日から取りかかります。保管している書類の量を確かめます。"),
                   (-34, "dummy04", "書類の箱は全部で15箱ありました。"),
                   (-33, "dummy01", "スキャンする書類の種類を決めました。"),
                   (-31, "dummy04", "1箱を試しにスキャンしたところ、2時間かかりました。"),
                   (-30, "manager", "時間がかかりますね。スキャナーを借りられるか確かめます。"),
                   (-29, "dummy01", "スキャナーの準備を待つため、保留にします。")],
         steps=[("スキャンする書類を決める", -33, True), ("スキャンの手順を決める", 10, False)],
         outcome=dict(qe=60000, qeu="￥/年", le="書類の保管箱を置く場所の費用を減らしたい")),
]

# ---- 定型業務(頻度の単位は 日・週・月・期・年) -----------------------------------------------------
#   reminder: ルール(daily 毎営業日 / weekly 毎週〔weekdays 0=月〜6=日〕/ monthly 毎月〔month_days 1〜31・last・last_bd〕/
#             dates 指定日〔dates 今日から何営業日後〕)・start 開始日〔今日から何営業日前〕・追加の宛先(extra_users・extra_emails)
#             または None
ROUTINES = [
    dict(name="問い合わせメールの確認", assignees=["dummy01"], purpose="問い合わせの見落としを防ぐ",
         count=1, unit="日", minutes=15, manual="完", content="問い合わせのメールを確かめ、担当に振り分ける。",
         reminder=dict(rule="daily", start=15)),
    dict(name="週の会議の資料の準備", assignees=["dummy02"], purpose="1週間の進み具合をみんなで共有する",
         count=1, unit="週", minutes=60, manual="完", content="みんなの仕事の進み具合を集めて、資料にまとめる。",
         reminder=dict(rule="weekly", weekdays="4", start=20)),
    dict(name="月末の経費の締め", assignees=["dummy03"], purpose="月ごとの経費をまとめて報告する",
         count=1, unit="月", minutes=120, manual="未完", content="月の経費を集計し、報告書を作って共有する。",
         reminder=dict(rule="monthly", month_days="last_bd", start=21, extra_users=["manager"],
                       extra_emails=["office@example.com"])),
    dict(name="共有フォルダの片付け", assignees=["dummy06", "dummy04"], purpose="ファイルの置き方のルールを守る",
         count=1, unit="月", minutes=30, manual="未完", content="ルールに合わないファイルを見つけて、正しい場所に移す。",
         reminder=dict(rule="monthly", month_days="1", start=21)),
    dict(name="保管している書類の整理", assignees=["dummy05"], purpose="保管の期限が過ぎた書類を残さない",
         count=1, unit="期", minutes=60, manual="完", content="保管の期限を過ぎた書類を確かめ、決まったやり方で処分する。",
         reminder=None),
    dict(name="年末の大掃除の段取り", assignees=["dummy01"], purpose="年末の大掃除を、決まった日に終わらせる",
         count=1, unit="年", minutes=240, manual="未完", content="分担と日程を決め、道具を準備する。",
         reminder=dict(rule="dates", dates=[8], start=5)),
]

# ---- 年休: (ログインID, 今日から何営業日後〔負は前〕, 種別) ------------------------------------------
#   勤務表で休みの日に当たったときは、前(過去の分)・後(今日からの分)の出勤の日にずらす
LEAVES = [
    ("dummy01", -22, "全休"),
    ("dummy03", -18, "午前半休"),
    ("dummy06", -14, "全休"),
    ("dummy01", -12, "全休"),
    ("dummy02", -8, "午前半休"),
    ("dummy03", -5, "全休"),
    ("dummy04", -3, "午後時間休"),
    ("dummy05", -1, "午後半休"),
    ("dummy06", 0, "午前半休"),
    ("dummy06", 2, "全休"),
    ("dummy01", 4, "午前時間休"),
    ("dummy02", 6, "全休"),
    ("dummy05", 7, "午前半休"),
    ("dummy03", 9, "午後半休"),
    ("dummy04", 12, "全休"),
    ("dummy05", 15, "全休"),
    ("dummy01", 17, "全休"),
    ("dummy06", 19, "午後半休"),
    ("dummy02", 21, "全休"),
    ("dummy03", 24, "全休"),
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
    return {MANAGER[0]} | {username for username, _name in MEMBERS + INACTIVE_MEMBERS}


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

    def next_business_day(self, day, step):
        """day の次(step=1)・前(step=-1)の営業日。"""
        day += timedelta(days=step)
        while not self.is_business_day(day):
            day += timedelta(days=step)
        return day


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
    people += [(login_id, name, appmod.ROLE_MEMBER) for login_id, name in INACTIVE_MEMBERS]
    inactive = {login_id for login_id, _name in INACTIVE_MEMBERS}
    for login_id, name, role in people:
        user = appmod.User(username=login_id, display_name=name, role=role, is_active=login_id not in inactive,
                           created_at=days.at(-60, 9))
        db.session.add(user)
        users[login_id] = user
    db.session.flush()
    users["manager"] = users[MANAGER[0]]
    member_ids = [login_id for login_id, _name in MEMBERS]
    dummies = [MANAGER[0]] + member_ids
    for login_id in dummies + sorted(inactive):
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
    tasks = {}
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
        report_name, in_team = TASK_REPORTS.get(spec["title"], ("", True))
        task.report = appmod.TaskReport(report_name=report_name, in_team_report=in_team)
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
        per_day = {}
        for ago, login_id, body in spec["comments"]:
            per_day[ago] = per_day.get(ago, -1) + 1
            written = days.at(ago, 10 + 2 * per_day[ago], 15)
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
        tasks[spec["title"]] = task

    # ---- スキルの自動更新の記録(完了にしたタスクの判定と、上げた到達度。AI には接続しない) ----
    db.session.flush()
    auto_count = 0
    for spec in AUTO_JUDGMENTS:
        task = tasks[spec["task"]]
        done_spec = next(t for t in TASKS if t["title"] == spec["task"])
        judged_at = days.at(done_spec["done"], 17, 1)
        comments = sorted(task.comments, key=lambda c: (c.created_at, c.id))
        targets = {}
        for c in comments:
            if c.user.role == appmod.ROLE_MEMBER:
                targets.setdefault(c.user_id, {"user_id": c.user_id, "name": c.user.display_name, "comments": 0})
                targets[c.user_id]["comments"] += 1
        judgment = appmod.SkillAutoJudgment(
            task_id=task.id, task_title=task.title, triggered_by_id=users[done_spec["assignees"][0]].id,
            created_at=judged_at, finished_at=judged_at + timedelta(minutes=1), status=appmod.JUDGE_DONE,
            targets=json.dumps(list(targets.values()), ensure_ascii=False),
            fingerprint=appmod._comments_fingerprint(comments), model="")
        db.session.add(judgment)
        db.session.flush()
        proposals = []
        for login_id, skill_name, old, new, reason, evidence, undone_ago in spec["ups"]:
            user, skill = users[login_id], skills[skill_name]
            proposals.append({"user_id": user.id, "skill_id": skill.id, "level": new, "reason": reason,
                              "evidence": evidence, "result": "反映（Lv{}→Lv{}）".format(old, new)})
            change = appmod.SkillLevelChange(
                user_id=user.id, skill_id=skill.id, old_level=old, new_level=new, source=appmod.CHANGE_AUTO,
                task_id=task.id, task_title=task.title, judgment_id=judgment.id, reason=reason, evidence=evidence,
                created_at=judged_at + timedelta(minutes=1))
            if undone_ago is not None:   # マネージャーが取り消した(到達度は前の値のまま)
                change.undone_at = days.at(-undone_ago, 10)
                change.undone_by_id = manager.id
            db.session.add(change)
            auto_count += 1
        judgment.proposals = json.dumps(proposals, ensure_ascii=False)
        judgment.applied_count = len(proposals)
        judgment.message = ("{}件のスキルを上げました。".format(len(proposals)) if proposals
                            else "上げられるスキルはありませんでした。")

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
        rem = spec["reminder"]
        if rem is not None:
            db.session.add(appmod.RoutineReminder(
                routine_id=routine.id, enabled=True, rule_type=rem["rule"], weekdays=rem.get("weekdays", ""),
                month_days=rem.get("month_days", ""),
                dates=",".join(days.day(offset).isoformat() for offset in rem.get("dates", [])),
                holiday_rule="prev", start_date=days.day(-rem["start"]),
                extra_user_ids=",".join(str(users[login_id].id) for login_id in rem.get("extra_users", [])),
                extra_emails="\n".join(rem.get("extra_emails", [])), updated_by_id=manager.id))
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

    # ---- 年休(勤務表で休みの日は、出勤の日にずらす。同じ人の同じ日には入れない) ----
    taken = set()
    for login_id, offset, kind in LEAVES:
        user = users[login_id]
        step = -1 if offset < 0 else 1
        day = days.day(offset)
        for _ in range(30):
            if (user.id, day) not in taken and not appmod.shift_leave_day_error(user, day):
                break
            day = days.next_business_day(day, step)
        taken.add((user.id, day))
        db.session.add(appmod.LeaveRequest(user_id=user.id, leave_date=day, leave_type=kind,
                                           created_at=min(days.at(min(offset, 0) - 5, 12), now)))

    db.session.commit()

    # ---- 週報の対象者(メンバー全員。自動送信はオフのまま) ----
    appmod.save_weekly_settings({
        "target_user_ids": sorted(users[login_id].id for login_id in member_ids),
        "target_usernames": {str(users[login_id].id): login_id for login_id in member_ids},
    })
    # ---- メールの宛先(週報・期限超過通知。架空のアドレス) ----
    appmod.ENV_MAIL_SETTINGS.save({"MAIL_TO": ["{}@example.com".format(MANAGER[0])], "MAIL_CC": ["office@example.com"]})
    return {"members": len(MEMBERS), "managers": 1 + len(managers), "teams": len(TEAMS), "tasks": len(TASKS),
            "steps": step_count, "comments": comment_count, "routines": len(ROUTINES), "reminders": reminders,
            "open_occurrences": open_count, "leaves": len(LEAVES), "skills": len(SKILLS), "ratings": rating_count,
            "operations": len(OPERATIONS), "shift": shift.name if shift is not None else None,
            "judgments": len(AUTO_JUDGMENTS), "auto_changes": auto_count, "manual_changes": len(LEVEL_CHANGES),
            "inactive": len(INACTIVE_MEMBERS)}


# ---- アプリと同じ Python で動かす -----------------------------------------------------------------
# app.py が使うパッケージ(import の名前。requirements.txt と同じ)
REQUIRED_MODULES = ("flask", "flask_sqlalchemy", "flask_login", "sqlalchemy", "openpyxl", "docx")


def _missing_modules():
    """この Python で読み込めない、アプリに必要なパッケージの名前。"""
    missing = []
    for name in REQUIRED_MODULES:
        try:
            __import__(name)
        except ImportError:
            missing.append(name)
    return missing


def _shebang_python(path):
    """スクリプトの1行目(#!…)が指す Python。1行目が #! でなければ None。"""
    try:
        with open(path, "rb") as fh:
            first = fh.readline(4096)
            second = fh.readline(4096)
    except OSError:
        return None
    if not first.startswith(b"#!"):
        return None
    words = first[2:].decode("utf-8", "replace").strip().split()
    if not words:
        return None
    if os.path.basename(words[0]) == "env":   # #!/usr/bin/env python3
        names = [w for w in words[1:] if not w.startswith("-")]
        return shutil.which(names[0]) if names else None
    if os.path.basename(words[0]) == "sh":
        # Python のパスが長いときに pip が作る形(2行目が  '''exec' "/…/python" "$0" "$@"  )
        found = re.match(r"""\s*'''exec'\s+"?([^"\s]+)""", second.decode("utf-8", "replace"))
        return found.group(1) if found else None
    return words[0]


def _app_python_candidates():
    """アプリの起動に使う flask コマンドと pip が属している Python の候補(この Python を除く。順に)。"""
    found = []
    for command in ("flask", "pip", "pip3"):
        path = shutil.which(command)
        if not path:
            continue
        found.append(_shebang_python(path))             # Linux・macOS: 1行目の #!/…/python
        folder = os.path.dirname(path)
        found += [os.path.join(folder, "python3"), os.path.join(folder, "python"),
                  os.path.join(folder, "python.exe"),
                  os.path.join(os.path.dirname(folder), "python.exe")]   # Windows: Scripts の1つ上
    seen = {os.path.normcase(os.path.realpath(sys.executable))}
    result = []
    for path in found:
        if not path or not os.path.basename(path).lower().startswith("python") or not os.path.isfile(path):
            continue
        key = os.path.normcase(os.path.realpath(path))
        if key not in seen:
            seen.add(key)
            result.append(path)
    return result


def _find_app_python():
    """アプリに必要なパッケージがすべて入っている、flask・pip と同じ Python。見つからなければ None。"""
    probe = "import " + ", ".join(REQUIRED_MODULES)
    for path in _app_python_candidates():
        try:
            done = subprocess.run([path, "-c", probe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  timeout=120)
        except (OSError, subprocess.SubprocessError):
            continue
        if done.returncode == 0:
            return path
    return None


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    raw_args = sys.argv[1:] if argv is None else list(argv)
    args = _parse_args(raw_args)
    os.chdir(HERE)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    if not os.path.isfile(os.path.join(HERE, "app.py")):
        _say("app.py が見つかりません。dummy.py は app.py と同じフォルダに置いて実行してください。")
        return 1
    # この python にアプリのパッケージが無い(ターミナルの python と、flask・pip の Python が別のとき)は、
    # flask・pip と同じ Python を探して、その Python で実行し直す
    missing = _missing_modules()
    if missing:
        other = _find_app_python()
        if other is None:
            _say("この python（{}）には、アプリに必要なパッケージ（{}）が入っていません。".format(
                sys.executable, "・".join(missing)))
            _say("アプリを起動するとき（flask --app app run）と同じ Python で実行してください"
                 "（例: flask コマンドと同じフォルダの python で「python dummy.py」）。"
                 "この python に入れるときは「python -m pip install -r requirements.txt」です。")
            return 1
        _say("この python（{}）には、アプリに必要なパッケージ（{}）が入っていないため、"
             "flask・pip と同じ Python（{}）で実行し直します。".format(sys.executable, "・".join(missing), other))
        flags = ["-X", "utf8"] if sys.flags.utf8_mode else []
        return subprocess.call([other] + flags + [os.path.abspath(__file__)] + raw_args)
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
    _say("  スキル {skills}項目（到達度 {ratings}件・マネージャーの変更 {manual_changes}件・自動更新の判定 {judgments}件"
         "〔上げた到達度 {auto_changes}件〕）・業務 {operations}件・無効化したメンバー {inactive}名".format(**counts))
    _say("  メールの宛先・リマインドの追加の宛先は架空のアドレス（example.com）")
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
