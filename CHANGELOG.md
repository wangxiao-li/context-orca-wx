# 发布记录 · Changelog

## 0.2.0 · 2026-12-28

### 限时协作

新增 [swarm-it](skills/swarm-it/SKILL.md)。用户只输入 `swarm it` 时，先询问截止时间。用户指定时长或带时区的起止时间后，在项目根目录启动。下面的示例开启 90 分钟协作，查询交接时可用的推理档位，最后提前停止。

```sh
python skills/swarm-it/scripts/swarm.py --lang zh start --minutes 90
python skills/swarm-it/scripts/swarm.py --lang zh --efforts high,max,ultra --slots 4 handoff
python skills/swarm-it/scripts/swarm.py --lang zh stop
```

- 接手方从同一项目读取原截止时间。重复开启会报错，交接不会续期。
- `status` 区分关闭、预约、生效和过期。到达截止时间后，查询和钩子立即停止返回协作指令。已开始的任务由宿主管理。
- 可选的 `hook` 支持 `SessionStart`、`UserPromptSubmit`、`SubagentStart` 和 `PostToolUse`，需在宿主侧配置和审核。钩子本身只读，也不会解析消息来开启时段。
- `--efforts` 和 `--slots` 由调用方提供。示例值仅用于演示。公开版返回最高可用推理档请求，实际模型切档、并发和委派由宿主决定。脚本不写宿主配置、不启动聊天、不更改权限。
- 本地状态位于 `.context-relay/swarm.json`，只记录时间和停止标记。无需迁移旧数据。五种语言的导出包均新增第四个技能。

### Timed collaboration

[swarm-it](skills/swarm-it/SKILL.en.md) adds a workspace deadline shared across agents. Ask for the time window before activation. Run `status` or `handoff` from the same root before delegating. A second start cannot extend a live or scheduled window.

The optional read-only hook returns instructions during the active interval. The host supplies its supported effort levels and available slots and decides what it can apply. This portable edition leaves client settings, permissions and running sessions untouched. No messages or account data are stored. All five language bundles now include four skills.

## 0.1.0

[首次发布](https://github.com/wangxiao-li/context-orca-wx/tree/v0.1.0) 包含上下文预算、按角色交接和可选意图收集，以及五种语言的指南和导出工具。

The initial release included context budgeting, role-based handoffs, opt-in intent review and localized skill exports.
