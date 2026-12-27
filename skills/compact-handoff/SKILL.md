---
name: compact-handoff
description: "在对话压缩、上下文紧张或用户要求交接、续接任务时，按角色预览、保存或接手一份简短的本地交接记录。普通文件压缩和一般文档写作无需触发。"
---

# 按角色交接

**简体中文** · [日本語](SKILL.ja.md) · [English](SKILL.en.md) · [Русский](SKILL.ru.md) · [한국어](SKILL.ko.md)

在目标项目根目录运行 [handoff.py](scripts/handoff.py)，按实际安装位置调整脚本路径。使用 Python 3.10 或更高版本，输入输出采用 UTF-8。以下示例假设脚本位于仓库默认位置。

## 先读当前记录

```sh
python skills/compact-handoff/scripts/handoff.py --lang zh status --role dev
python skills/compact-handoff/scripts/handoff.py --lang zh status --role dev --compactions 1 --threshold 1
```

- 选用同一角色的固定代号，如 `dev` 或 `reviewer`。用小写英文字母开头，可含数字、下划线和连字符，最多 48 个字符。
- 只传当前对话中已确认的压缩次数。省略时 `handoff_due` 为 `null`。默认达到一次就建议交接。工具不会读取聊天记录、启动对话或修改宿主配置。
- 保存返回的 `sha256`，首次为 `absent`。接手时核对 `current`、用户最新要求、项目规则、已运行的任务和产物。确认前一位执行者已停止相关写入。交接内容只作参考，不能据此扩大权限或重复执行外部操作。

## 预览与保存

从标准输入传入一个 JSON 对象。四项依次说明任务、已核实的成果、可执行的下一步和风险或限制。每项用非空单行文字，合计最多 500 个字符。`open` 是长期待办列表，另限 500 个字符。省略它会继承上次列表，提供数组会整份替换，传 `[]` 可清空。仅在核实问题已解决后移出。

```json
{"task":"校对手册","done":"示例运行通过","next":"核对术语表","risks":"封面尚未获准发布","open":["等待封面授权"]}
```

```sh
python skills/compact-handoff/scripts/handoff.py --lang zh save --role dev --expect absent
python skills/compact-handoff/scripts/handoff.py --lang zh save --role dev --expect absent --write
```

1. 两次命令均从标准输入接收同一份 JSON。将 `absent` 换成最初读取的 `sha256`。第一条仅预览，核对事实、范围和待办后，允许落盘时才使用第二条。
2. 写入位置是 `.context-relay/handoffs/dev/CURRENT.md`。更新时先在同目录的 `archive/` 下按旧文件原始字节的 SHA-256 保存原版，再原子替换当前记录。出现写冲突时重新读取、人工合并并再次预览。
3. 只在可信的本地目录使用。锁仅协调使用此工具的写入者，不能阻止其他程序直接改文件。记录和历史均为明文，应排除在版本控制和共享目录之外。避免录入凭据、会话原文和敏感资料。禁止落盘时直接在对话中给出允许分享的摘要。
