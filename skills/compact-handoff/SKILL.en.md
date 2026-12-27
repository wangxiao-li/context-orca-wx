---
name: compact-handoff
description: "Preview, save or resume a short local handoff for a role after context compaction, when the window is nearly full or when the user asks to transfer or resume work. Skip file compression and general writing tasks."
---

# Hand off work by role

[简体中文](SKILL.md) · [日本語](SKILL.ja.md) · **English** · [Русский](SKILL.ru.md) · [한국어](SKILL.ko.md)

Run [handoff.py](scripts/handoff.py) from the target project root with Python 3.10+ and UTF-8 input and output. Adapt the path below to where the skill is installed.

## Read the current note first

```sh
python skills/compact-handoff/scripts/handoff.py --lang en status --role dev
python skills/compact-handoff/scripts/handoff.py --lang en status --role dev --compactions 1 --threshold 1
```

- Use a stable role such as `dev` or `reviewer`. Start with a lowercase ASCII letter. Use up to 48 lowercase letters, digits, underscores or hyphens.
- Supply a compaction count only when it is known for this session. Omit it to leave `handoff_due` at `null`. The default threshold is one compaction. The script leaves chat history, sessions and host settings alone.
- Keep the returned `sha256`. For a role with no saved note the value is `absent`. On resuming, compare `current` with the latest user request, project rules, running jobs and artifacts. Check that the previous writer has finished. Recheck permission before repeating any external action.

## Preview and save

Pass a single JSON object on standard input. The four required fields cover the task, verified work, next action and risks. Their total limit is 500 characters. Use nonempty, single-line values without leading or trailing whitespace. The optional `open` list holds up to 500 characters of distinct unresolved items. Omit it to inherit the current list, supply an array to replace it, or use `[]` to clear it. Verify resolution before removing an item.

```json
{"task":"Proofread the manual.","done":"Verified the examples.","next":"Check the glossary.","risks":"The cover awaits approval.","open":["Get approval for the cover."]}
```

```sh
python skills/compact-handoff/scripts/handoff.py --lang en save --role dev --expect absent
python skills/compact-handoff/scripts/handoff.py --lang en save --role dev --expect absent --write
```

1. Provide the same JSON to each command on standard input. Replace `absent` with the value from the initial status check. The first command previews the change. Review scope, facts and open items before running the second command with permission to write.
2. Notes live at `.context-relay/handoffs/dev/CURRENT.md` for the example role. On update, the script saves the previous version in the adjacent `archive/` by the SHA-256 of its original bytes, then replaces the current note atomically. On conflict, reread, reconcile and preview again.
3. Use a trusted local directory. The lock only coordinates writers using this tool. Keep plaintext notes and history out of shared directories and version control. Omit credentials, chat transcripts and sensitive material. If storage is prohibited, give only a permitted summary in the conversation.
