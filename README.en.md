# context-orca-wx

[简体中文](README.md) · [日本語](README.ja.md) · **English** · [Русский](README.ru.md) · [한국어](README.ko.md)

Resume a long coding task from the last verified result. Four standalone Python tools help you track context usage, hand work to the next session, review user intent and coordinate agents against a shared deadline.

[Integration guide](examples/WORKFLOW.en.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)

| Question | Skill | Result |
| --- | --- | --- |
| Which instructions should I reread as the context window fills? | [context-budget](skills/context-budget/SKILL.en.md) | Usage, checkpoints, skill lookup and verifiable rule references |
| Where did the previous session stop? | [compact-handoff](skills/compact-handoff/SKILL.en.md) | A four-part note per role, unresolved items and revision history |
| What did “What about last month?” mean? | [intent-inbox](skills/intent-inbox/SKILL.en.md) | An opt-in inbox for corrections, exclusions and purpose-specific exports |
| How can the next agent keep the same deadline? | [swarm-it](skills/swarm-it/SKILL.en.md) | Share a time window and request the highest reasoning level supported by each model |

## Get the project

```sh
git clone https://github.com/wangxiao-li/context-orca-wx.git
cd context-orca-wx
```

For an existing clone, run `git remote set-url origin https://github.com/wangxiao-li/context-orca-wx.git` in the original directory. The state directory remains `.context-relay/` for compatibility with earlier handoffs and intent samples.

## Try it in a minute

Use Python 3.10 or later. All tools use the standard library. Run these read-only commands in the repository root. They leave collection settings and handoff files unchanged and require no network connection.

```sh
python skills/context-budget/scripts/budget.py --lang en status --input 62000 --window 100000
python skills/context-budget/scripts/budget.py --lang en find "handoff"
python skills/compact-handoff/scripts/handoff.py --lang en status --role dev --compactions 1
python skills/intent-inbox/scripts/inbox.py --lang en --session demo status
```

The first command reports yellow, 62% and `"checkpoint": true`. Summarize your progress now. The second finds the handoff skill. In a fresh workspace, the third reports `"sha256": "absent"` and the last returns `{"enabled": false}`.

## From checkpoint to next session

**1. Use actual counts.** Green means below 40%, yellow covers 40% through 65% and red means above 65%. At 12 tool rounds or with `--milestone`, the result is at least yellow. Missing input counts leave the percentage unknown. For reminders, a host can send [explicit counters](examples/metrics.json) to `notify`. At 60% or above it sends one reminder per session and compaction window.

**2. Check the relevant rule.** Read the index, then request specific sections. Use `--rules FILE` before the subcommand to replace the sample rules with your project's file. A matching receipt verifies the file name, section and line range. Review permissions separately.

```sh
python skills/context-budget/scripts/budget.py --lang en rules
python skills/context-budget/scripts/budget.py --lang en rules 2.A
python skills/context-budget/scripts/budget.py --lang en evidence 2.A | python skills/context-budget/scripts/budget.py --lang en verify
```

**3. Preview a handoff.** Choose the command for your shell to try a [synthetic task](examples/handoff.en.json). Use `absent` for a new role. If a note exists, read `status` first, reconcile the content and replace `absent` with the returned digest.

```sh
# Bash
python skills/compact-handoff/scripts/handoff.py --lang en save --role dev --expect absent < examples/handoff.en.json
```

```powershell
# PowerShell
$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding UTF8 examples/handoff.en.json | python skills/compact-handoff/scripts/handoff.py --lang en save --role dev --expect absent
```

**4. Save after review.** Add `--write` to the command arguments before any input redirection. Next session, run `status --role dev` again for the task, verified work, next step, risks and open items. A stale digest blocks the write. Previous revisions stay in the role's `archive/`. A handoff grants no permission for external actions.

## Optional intent collection

Only record samples when explicitly requested. The script accepts individual submissions without listening to conversations. Pass the [example input](examples/intent.en.json) to `single` for a one-off entry, or use `start` followed by `capture` in the same session. Send JSON on standard input. Use `show` to review the meaning and confirm the exact revision. Corrections reset approval. The default purpose is `keep`. Training and evaluation each require explicit approval. See the [review and export instructions](skills/intent-inbox/SKILL.en.md).

## Use the skills in a project

- Run a script by its full path from the target project root. The current working directory determines where state is stored.
- Choose `--lang en` immediately after the script name for English help, reminders, sample rules and skill catalog. Command names and JSON keys stay the same in every language.
- For an assistant that reads `SKILL.md`, export four installable skills in English to a new directory. Copy the skill folders you want to your assistant's skill directory, preserving their contents and checking for name conflicts first.

```sh
python tools/export_skills.py --lang en --out ./my-skills
```

The [integration guide](examples/WORKFLOW.en.md) explains which files to read first, event formats and catalog maintenance. Without a host adapter, pass counts manually. The tools leave chat logs, session creation and host settings under your control.

## Data and tests

Runtime state is **plaintext** under `.context-relay/`. Exclude this directory and exported samples from version control in every project. Stopping collection and excluding samples preserve history. Earlier exports remain unchanged. Use trusted local directories and omit sensitive or personal information.

```sh
python -I -B -X utf8 -m unittest discover -s tests -v
```

Tests use synthetic inputs and separate temporary directories. Set `RELAY_TEST_DIR` to an existing test output directory to choose where the workspaces are created.
