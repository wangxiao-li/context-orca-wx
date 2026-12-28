---
name: swarm-it
description: "只处理用户直接发出的 swarm it、状态查询和停止命令。仅讨论、引用及交接摘要不启动协作。"
---

# 限时并行协作

**简体中文** · [English](SKILL.en.md) · [日本語](SKILL.ja.md) · [Русский](SKILL.ru.md) · [한국어](SKILL.ko.md)

只说 `swarm it` 时，先问持续时间或截止时间。明确起止时间和时区后，才运行对应命令。每次只执行一项。在项目根目录运行，脚本安装位置不同可以替换路径。

```sh
python skills/swarm-it/scripts/swarm.py --lang zh status
python skills/swarm-it/scripts/swarm.py --lang zh start --minutes 90
python skills/swarm-it/scripts/swarm.py --lang zh start --from 2030-06-01T09:00:00+08:00 --until 2030-06-01T11:00:00+08:00
python skills/swarm-it/scripts/swarm.py --lang zh --efforts high,max,ultra --slots 4 handoff
python skills/swarm-it/scripts/swarm.py --lang zh stop
```

交接前和接手后都运行 `handoff`，用实际档位清单和空闲席位替换示例值。仅在 `active` 时执行 `instruction`。让宿主按 `requested_effort` 启动新工作，空值时先核实能力。保留任务授权，原截止时间不变。每批派工前复查状态，到期或停止后不再新增委派。

可选钩子只读。将下方命令的两个路径换成绝对路径，在宿主中配置并审核 `UserPromptSubmit`、`SessionStart`、`SubagentStart`。需要在工具调用后提醒时也可配置 `PostToolUse`。只输出协作指令，不保存对话，不改宿主配置。

```sh
python "/path/to/skills/swarm-it/scripts/swarm.py" --lang zh --root "/path/to/project" hook
```
