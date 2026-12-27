# context-wx

让下一次对话能从已验证的进度继续。三个可以单独使用的 Python 脚本，配有面向 AI 编程助手的中文技能说明。

[English](README.en.md) · [项目接入指南](examples/WORKFLOW.md) · [MIT](LICENSE)

| 遇到的问题 | 用哪个技能 | 得到什么 |
| --- | --- | --- |
| 上下文快满了，哪些规则需要重读？ | [context-budget](skills/context-budget/SKILL.md) | 用量、检查点、技能检索和可核对的规则原文位置 |
| 换了会话，怎么知道做到哪一步？ | [compact-handoff](skills/compact-handoff/SKILL.md) | 按角色保存的四项交接、未办事项和历史版本 |
| 用户说“那上个月呢”，怎样记录真实意图？ | [intent-inbox](skills/intent-inbox/SKILL.md) | 默认关闭的本地收件箱，可更正、排除并按确认用途导出 |

## 获取项目

```sh
git clone https://github.com/wangxiao-li/context-wx.git
cd context-wx
```

如果你已克隆旧仓库，在原目录运行 `git remote set-url origin https://github.com/wangxiao-li/context-wx.git` 即可。为兼容已有交接和意图记录，运行数据目录仍为 `.context-relay/`。

## 一分钟试用

需要 Python 3.10 或更高版本，只用标准库。在仓库根目录运行下列命令。它们只读，不会开启收集、写交接或连接网络。

```sh
python skills/context-budget/scripts/budget.py status --input 62000 --window 100000
python skills/context-budget/scripts/budget.py find "压缩交接"
python skills/compact-handoff/scripts/handoff.py status --role dev --compactions 1
python skills/intent-inbox/scripts/inbox.py --session demo status
```

第一条得到黄色状态、62% 和 `checkpoint: true`。这是写一段检查点的时机。第二条会找到交接技能。初次运行时，第三条给出的 `sha256` 是 `absent`，最后一条返回 `{"enabled": false}`。

## 从检查点到下一次会话

**1. 依据真实计数决定何时交接。** 默认低于 40% 为绿，40% 至 65% 为黄，超过 65% 为红。工具调用达到 12 轮或指定 `--milestone` 时至少为黄。没有输入计数时，占比保持未知。需要自动提醒的宿主可向 `notify` 传入[计数样例](examples/metrics.json)，达到 60% 后每个会话的每个压缩窗口提醒一次。

**2. 按编号核实规则。** 先看索引，再取需要的段落。仓库自带演示规则，可以用 `--rules FILE` 指定项目文件。核验只检查原文和位置是否匹配。

```sh
python skills/context-budget/scripts/budget.py rules
python skills/context-budget/scripts/budget.py rules 2.A
python skills/context-budget/scripts/budget.py evidence 2.A | python skills/context-budget/scripts/budget.py verify
```

**3. 预览交接。** 用[虚构任务](examples/handoff.json)试跑，下面两种命令任选一种。首版的版本标识为 `absent`。如果该角色已有记录，请先读 `status`，合并内容并替换为返回的摘要。

```sh
# Bash
python skills/compact-handoff/scripts/handoff.py save --role dev --expect absent < examples/handoff.json
```

```powershell
# PowerShell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding UTF8 examples/handoff.json | python skills/compact-handoff/scripts/handoff.py save --role dev --expect absent
```

**4. 确认后保存。** 在 `save` 命令的参数中加入 `--write` 才会写入。新会话重跑 `status --role dev`，可以看到任务、完成项、下一步、风险及长期待办。版本冲突时工具会拒绝覆盖。旧版保留在该角色的 `archive/` 下。交接本身不授予执行外部操作的权限。

## 可选的意图收集

只有用户明确要求时才登记，脚本不监听对话。用 `single` 接收一次[示例输入](examples/intent.json)，或按会话 `start` 后使用 `capture`。通过标准输入传递 JSON。先 `show` 核对，再以版本号确认。更正会重置审批。默认用途是仅收藏，训练与评测必须单独指定。详见[审核与导出步骤](skills/intent-inbox/SKILL.md)。

## 接入项目

- 只用命令行时可直接从目标工作目录调用脚本的完整路径。脚本将当前目录当作数据边界。
- 使用支持 `SKILL.md` 的助手时，将需要的技能子目录连同脚本和引用文件复制到宿主的技能目录。先核对已有同名技能，避免覆盖。各技能均可独立使用。
- [接入指南](examples/WORKFLOW.md)给出分层读取、计数事件格式和目录维护方法。没有宿主适配器时可以手动传入计数。项目不会自动查找聊天日志、启动新会话或改写助手配置。

## 数据与测试

运行状态以**明文**保存在当前目录的 `.context-relay/`。在其他项目使用时，也要把这个目录及导出文件加入忽略规则。停止收集或排除条目仍会保留历史。旧导出不会自动更新。只使用可信的本地目录，避免输入秘密或个人资料。

```sh
python -I -B -X utf8 -m unittest discover -s tests -v
```

测试使用合成数据和独立临时目录。可以通过 `RELAY_TEST_DIR` 指向已有的测试输出目录。
