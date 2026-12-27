---
name: context-budget
description: "Check context usage, cache samples and checkpoints in long sessions. Find a skill by task, read a numbered rule or verify a rule receipt. Skip lookup for short tasks and known tools."
---

# Manage the context budget

[简体中文](SKILL.md) · [日本語](SKILL.ja.md) · **English** · [Русский](SKILL.ru.md) · [한국어](SKILL.ko.md)

Run [budget.py](scripts/budget.py) from the target project's root. Adjust the script path to its installed location. Use only the current session's counts and local inputs the user has designated.

## Decide when to hand off

```sh
python skills/context-budget/scripts/budget.py --lang en status --input 48000 --window 100000 --tools 9
```

- Supply reliable counts. Add `--cached`, `--compactions` or `--milestone` if available. Leave missing counts unknown. Character counts cannot establish token usage.
- Use `status --events FILE` or `status --events -` only for an explicitly selected single-session stream. Usage reflects the latest valid sample since compaction and may lag. The cache ratio weights valid samples by input size, including repeated samples. Avoid using it for billing.
- Below 40% and fewer than 12 tool rounds is green. At 40% through 65%, at 12 tool rounds or at a milestone, expect at least yellow. Narrow further reads and prepare a handoff. At 60%, record the goal, verified results, next step, outstanding permissions and constraints. Above 65% or after repeated unsuccessful attempts, prioritize a handoff. Follow the project's own policy for the next action.
- Call `notify` only with a host configured to send checkpoint reminders. It writes a local marker to avoid duplicate reminders. Without a reliable session identifier and compaction count, use read-only `status`. Avoid initiating compaction, switching models or starting sessions automatically.

## Find the right skill

```sh
python skills/context-budget/scripts/budget.py --lang en find "handoff"
python skills/context-budget/scripts/budget.py --lang en batch "cache" "intent"
```

A single query returns up to three matches. A batch takes up to ten independent queries and returns the top match for each. Check that the selected skill is installed. If there is no match, inspect the catalog.

The [sample catalog](references/catalog.en.md) and [sample rules](references/rules.en.md) illustrate the format. For a real project, pass `--rules PATH` and `--catalog PATH` after `--lang en` and before the subcommand. Sample rules grant no permissions.

## Check the source

Use `rules` for an index with line numbers, then `rules 1 2.A` for the selected sections. Use `snapshot` to compare rule and catalog fingerprints. Optionally include `--config FILE`. File fingerprints tell you nothing about server-side cache state.

```sh
python skills/context-budget/scripts/budget.py --lang en evidence 2.A | python skills/context-budget/scripts/budget.py --lang en verify
```

To verify another person's receipt, pass its original JSON to `verify` on standard input against the same rule source. Exit code 0 means a match. A mismatched receipt returns 1. This checks the file name, rule ID, line range and section digest. Independently verify provenance, conclusions and permissions.
