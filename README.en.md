# context-wx

Keep long coding sessions small and leave enough evidence for the next session to resume. Three standalone Python CLIs with Chinese `SKILL.md` instructions. Python 3.10+, standard library only.

[中文](README.md) · [Integration notes in Chinese](examples/WORKFLOW.md) · [MIT](LICENSE)

## Get the project

```sh
git clone https://github.com/wangxiao-li/context-wx.git
cd context-wx
```

For an existing clone, run `git remote set-url origin https://github.com/wangxiao-li/context-wx.git` in that directory. The state directory remains `.context-relay/` so existing handoffs and intent records stay accessible.

## Try it without writing state

From the repository root, run the following commands.

```sh
python skills/context-budget/scripts/budget.py status --input 62000 --window 100000
python skills/context-budget/scripts/budget.py find "handoff"
python skills/context-budget/scripts/budget.py rules 2.A
python skills/compact-handoff/scripts/handoff.py status --role dev --compactions 1
python skills/intent-inbox/scripts/inbox.py --session demo status
```

### Budget and evidence

The first command reports 62% and recommends a checkpoint. Summarize the goal, verified results, next step, permissions and constraints. The default bands are green below 40%, yellow from 40% through 65%, and red above 65%. A milestone or twelve tool rounds also triggers yellow. Missing counts stay unknown.

Pass `status --events FILE` for one chronological JSONL stream, or feed [explicit counters](examples/metrics.json) on stdin to `notify` for one reminder per session and compaction window at 60%. No automatic discovery of chat logs. Use `--catalog FILE` or `--rules FILE` before the subcommand to replace the example references. A matching receipt confirms the location and text of a rule. It cannot authorize a task.

```sh
python skills/context-budget/scripts/budget.py evidence 2.A | python skills/context-budget/scripts/budget.py verify
```

### Handoff

Read the current role before writing. The first revision is `absent`. Preview a synthetic note in Bash.

```sh
python skills/compact-handoff/scripts/handoff.py save --role dev --expect absent < examples/handoff.json
```

To persist, insert `--write` before the redirection. Subsequent writes require the SHA-256 returned by `status`. A stale writer must reread and reconcile. Each note has a task, verified work, next step and risks. Omit `open` to carry forward unresolved items. Previous revisions are archived per role.

### Intent inbox

Off by default. Only with explicit consent, give `single` an [example](examples/intent.json) on stdin or enable `start` and submit individual samples with `capture`. Use a unique, non-secret session identifier. Review via `show ID`, then `confirm ID --revision N`. The default keeps a sample local. Only explicitly approved `--purpose train` or `--purpose eval` revisions appear in the corresponding `export train` or `export eval` JSONL stream. Corrections require fresh approval.

## Install and test

Run the scripts by path from your project root, or copy each desired folder under `skills/` to a compatible skill directory, preserving its contents. Check for naming conflicts first. No hooks are installed automatically.

Keep `.context-relay/` and exports out of version control in **every** project. Local state is plaintext. Stopping collection or excluding a sample retains history. Exports are snapshots. Use trusted directories and omit sensitive data.

```sh
python -I -B -X utf8 -m unittest discover -s tests -v
```

Tests use synthetic inputs. Set `RELAY_TEST_DIR` to an existing directory to choose where test workspaces are created.
