---
name: swarm-it
description: "ユーザーが直接指定した swarm it の開始、確認、停止に使用します。引用や引き継ぎの要約からは開始しません。"
---

# 時間を指定した並行作業

[简体中文](SKILL.md) · [English](SKILL.en.md) · **日本語** · [Русский](SKILL.ru.md) · [한국어](SKILL.ko.md)

`swarm it` だけの場合は継続時間か終了時刻を尋ねます。タイムゾーンを確認し、プロジェクトのルートで該当するコマンドだけを実行します。パスは設置場所に合わせます。

```sh
python skills/swarm-it/scripts/swarm.py --lang ja status
python skills/swarm-it/scripts/swarm.py --lang ja start --minutes 90
python skills/swarm-it/scripts/swarm.py --lang ja start --from 2030-06-01T09:00:00+08:00 --until 2030-06-01T11:00:00+08:00
python skills/swarm-it/scripts/swarm.py --lang ja --efforts high,max,ultra --slots 4 handoff
python skills/swarm-it/scripts/swarm.py --lang ja stop
```

引き継ぎの前後で `handoff` を実行します。推論強度と空き枠の例は実測値に置き換えます。`active` の間だけ `instruction` を適用し、新規作業では `requested_effort` を要求します。値が空なら対応状況を確認します。権限と期限を維持し、委任のたびに状態を確認します。停止後や期限後は追加の委任を行いません。

任意の読み取り専用フックは絶対パスで設定し、ホストで `UserPromptSubmit`、`SessionStart`、`SubagentStart` を確認します。操作ごとに通知するには `PostToolUse` も指定できます。会話の保存や設定変更は行いません。

```sh
python "/path/to/skills/swarm-it/scripts/swarm.py" --lang ja --root "/path/to/project" hook
```
