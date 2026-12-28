# context-orca-wx

[简体中文](README.md) · **日本語** · [English](README.en.md) · [Русский](README.ru.md) · [한국어](README.ko.md)

長い作業でも、確認できたところから次の会話で再開できます。単独で使える 4 つの Python スクリプトと、コーディング支援 AI 向けのスキル定義を収録しています。

[導入ガイド](examples/WORKFLOW.ja.md) · [MIT ライセンス](LICENSE)

| こんなときに | スキル | できること |
| --- | --- | --- |
| コンテキストの残りが少ない。どの規則を読み直せばいい？ | [context-budget](skills/context-budget/SKILL.ja.md) | 使用率の確認、チェックポイントの通知、スキルの検索、規則の原文と位置の照合 |
| セッションを切り替えた。どこまで終わった？ | [compact-handoff](skills/compact-handoff/SKILL.ja.md) | 役割ごとの引き継ぎメモ、継続課題、過去の版の管理 |
| 「じゃあ、先月は？」という発話の意図を残したい | [intent-inbox](skills/intent-inbox/SKILL.ja.md) | 初期状態では収集を停止。個別の訂正、除外、承認された用途別の書き出しに対応 |
| 引き継ぎ後も同じ期限を守るには？ | [swarm-it](skills/swarm-it/SKILL.ja.md) | 作業時間を共有し、モデルごとに利用可能な最高の推論強度を要求 |

## 入手方法

```sh
git clone https://github.com/wangxiao-li/context-orca-wx.git
cd context-orca-wx
```

すでにクローンしている場合は、元の作業ディレクトリで `git remote set-url origin https://github.com/wangxiao-li/context-orca-wx.git` を実行してください。既存のメモや発話の記録を引き続き利用できるように、データの保存先は `.context-relay/` のままです。

## 1 分で試す

Python 3.10 以上の標準ライブラリだけで動作します。リポジトリのルートで次のコマンドを実行してください。すべて読み取り専用で、発話の収集、メモの保存、ネットワーク接続は行いません。

```sh
python skills/context-budget/scripts/budget.py --lang ja status --input 62000 --window 100000
python skills/context-budget/scripts/budget.py --lang ja find "引き継ぎ"
python skills/compact-handoff/scripts/handoff.py --lang ja status --role dev --compactions 1
python skills/intent-inbox/scripts/inbox.py --lang ja --session demo status
```

最初のコマンドは使用率 62%、黄、`checkpoint: true` を返します。ここで作業状況を短くまとめておきます。2 番目は引き継ぎ用のスキルを見つけます。初回であれば、3 番目の `sha256` は `absent`、最後の結果は `{"enabled": false}` です。

`--lang ja` はスクリプト名の直後に指定します。ヘルプ、通知、規則の例、カタログが日本語になります。コマンドの引数と JSON のキーはどの言語でも共通です。

## チェックポイントから次のセッションへ

**1. 実測値で引き継ぎの時期を判断する。** 使用率は 40% 未満が緑、40% 以上 65% 以下が黄、65% 超が赤です。ツールの呼び出しが 12 ラウンドに達した場合や `--milestone` を指定した場合は、少なくとも黄になります。計測値がない場合、使用率は不明のままです。自動通知を使うには、ホストから `notify` の標準入力へ[計測値の例](examples/metrics.json)と同じ形式でデータを渡します。60% に達すると、同一セッションでは次の圧縮までに 1 回だけ通知します。

**2. 規則を番号で参照する。** まず一覧を表示し、必要な箇所だけを読みます。プロジェクトの規則を使う場合は、サブコマンドの前に `--rules FILE` を指定します。照合で確認できるのは原文と位置の一致です。

```sh
python skills/context-budget/scripts/budget.py --lang ja rules
python skills/context-budget/scripts/budget.py --lang ja rules 2.A
python skills/context-budget/scripts/budget.py --lang ja evidence 2.A | python skills/context-budget/scripts/budget.py --lang ja verify
```

**3. 引き継ぎメモをプレビューする。** [架空のタスク](examples/handoff.ja.json)を使い、次のいずれかの方法を試します。初回は `absent` を指定します。その役割にすでにメモがある場合は、最初に `status` で内容を確認して変更を統合し、`absent` を取得した `sha256` に置き換えてください。

```sh
# Bash
python skills/compact-handoff/scripts/handoff.py --lang ja save --role dev --expect absent < examples/handoff.ja.json
```

```powershell
# PowerShell
$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding UTF8 examples/handoff.ja.json | python skills/compact-handoff/scripts/handoff.py --lang ja save --role dev --expect absent
```

**4. 確認してから保存する。** `save` の引数に `--write` を加えた場合にだけ書き込みます。次のセッションで `status --role dev` を再実行すると、作業内容、完了事項、次の作業、リスク、継続課題を確認できます。版が競合した場合は上書きを拒否します。旧版は役割別の `archive/` に残ります。外部操作の許可については別途確認が必要です。

## 発話と意図の収集は任意

ユーザーが明示的に依頼した場合だけ登録します。会話の自動監視は行いません。`single` で[入力例](examples/intent.ja.json)を 1 件だけ登録するか、セッションごとに `start` を実行してから `capture` を使います。JSON は標準入力に渡します。`show` で確認し、版番号を指定して承認します。訂正すると再び確認待ちになります。既定の用途は保存のみで、学習用と評価用はそれぞれ明示的な承認が必要です。詳しくは[確認と書き出しの手順](skills/intent-inbox/SKILL.ja.md)を参照してください。

## プロジェクトへの導入

コマンドラインだけで使う場合は、対象プロジェクトのルートからフルパスでスクリプトを実行します。データは作業ディレクトリごとに管理されます。

`SKILL.md` に対応するアシスタント向けに、日本語版の 4 つのスキルを新しいディレクトリに書き出せます。

```sh
python tools/export_skills.py --lang ja --out ./my-skills
```

ホストに同名のスキルがないか確認してから、必要なスキルのディレクトリをスクリプトや参照ファイルごとコピーします。各スキルは単独でも使えます。

[導入ガイド](examples/WORKFLOW.ja.md)では、情報を読む範囲の絞り方、計測イベントの形式、カタログの管理方法を紹介しています。ホストのアダプターがなくても計測値を手入力できます。自動で会話ログを探したり、新しいセッションを開始したり、アシスタントの設定を書き換えたりすることはありません。

## データの扱いとテスト

状態は現在のディレクトリの `.context-relay/` に**平文**で保存されます。別のプロジェクトで使う場合にも、このディレクトリと書き出しファイルをバージョン管理の対象から外してください。収集を停止したり、項目を除外したりしても履歴は残ります。過去に書き出したファイルは自動更新されません。信頼できるローカルディレクトリを使い、機密情報や個人情報は入力しないでください。

```sh
python -I -B -X utf8 -m unittest discover -s tests -v
```

テストには架空のデータと独立した一時ディレクトリを使います。出力先を指定する場合は、既存のディレクトリを環境変数 `RELAY_TEST_DIR` に設定します。
