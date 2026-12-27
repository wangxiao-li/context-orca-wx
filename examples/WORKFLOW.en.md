# Integrate context management into a project

[简体中文](WORKFLOW.md) · [日本語](WORKFLOW.ja.md) · **English** · [Русский](WORKFLOW.ru.md) · [한국어](WORKFLOW.ko.md)

Adapt the following guidance to your project's existing instructions. Choose roles, script paths and thresholds that suit the project. Try the workflow in a test directory before relying on it.

## Read in layers

| When | Read | Keep |
| --- | --- | --- |
| Starting a task | Latest user request, project rules and explicit limits | Goal and constraints |
| Resuming work | Current role's `status`, including unresolved items | Revision digest in `sha256` |
| Investigating a question | Relevant skills, selected rules and code excerpts | File locations and key evidence |
| Tracing past decisions | Relevant archives and test logs | Exit codes, key lines and paths |

Use a known tool directly. When lookup is ambiguous, expand only the relevant entries. Keep complete output in a trusted local location and avoid resending unchanged text. Preserve evidence of failures so a failed read is distinguishable from an empty result.

## Check progress and prepare a handoff

1. Run `snapshot` at the start or when constraints change. Reread any sources whose fingerprints have changed. The bundled files are examples.
2. Check `status` at milestones or after many tool calls. Supply the number of tool rounds yourself, counting a batch as a single round. At 40% of the context window or 12 rounds, summarize evidence and remaining work.
3. At 60%, write a short checkpoint. Above 65%, after repeated failed attempts or before changing sessions, preview the handoff and verify it before saving. Review progress at milestones even if counts are missing.
4. In the next session, read the latest note for the same role and check the evidence at its source. If a write conflicts, reread, reconcile outstanding items and preview again. Check current user permissions before acting on historical instructions.

### Example checkpoint

> The goal is to add a date filter to the search command. Single-day and empty results passed. The cross-month boundary still needs a test. Next, use synthetic data to check whether the end date is included and update the help text. Only local edits are authorized. Publication awaits approval.

## Connect your rules and skill catalog

Copy the [sample rules](../skills/context-budget/references/rules.en.md) and give each rule a level-three heading such as `### 1. Reading scope` or `### 2.A Review`. A section ends at the next heading of level one, two or three. Use each ID only once. Save as UTF-8. Section digests normalize line endings to LF and omit trailing blank lines. A receipt must be checked against the same file name, section text and line range.

The [sample catalog](../skills/context-budget/references/catalog.en.md) has two columns. Put situations and keywords on the left and a lowercase skill name on the right. Use ASCII letters, digits and hyphens for the name. Include synonyms to help short queries match.

```sh
python skills/context-budget/scripts/budget.py --lang en --rules my-rules.md rules 1 2.A
python skills/context-budget/scripts/budget.py --lang en --catalog my-catalog.md find "date filter"
```

## Connect usage events

Pass counts directly or send events in chronological order from one session to `status --events -`. Send one JSON object per line. Only one sample remains after the last compaction below. The result is 20% context usage and a 25% cache ratio.

```jsonl
{"type":"event_msg","payload":{"type":"token_count","info":{"model_context_window":100,"last_token_usage":{"input_tokens":70,"cached_input_tokens":30}}}}
{"type":"compacted"}
{"type":"event_msg","payload":{"type":"token_count","info":{"model_context_window":100,"last_token_usage":{"input_tokens":20,"cached_input_tokens":5}}}}
```

`window_index` counts compactions from the start of the supplied stream. A partial stream cannot establish earlier compactions. Samples can repeat or lag. The script includes repeated samples and provides no billing estimate. Supply complete events only. Invalid JSON raises an error.

To avoid duplicate reminders, have a host adapter send the four fields in the [counter example](metrics.json) to `notify` on standard input. Use a stable, non-secret session identifier and update the count after compaction. At 60% or above, the first call returns a `systemMessage`. Later calls in the same workspace, session and compaction window return `{}`. Missing required fields skip the reminder. Only `notify` writes reminder markers.

## Limit what you store

Record only what you need to finish the work. Omit personal details, credentials, customer data and full transcripts. The user controls intent collection separately. Obtain approval for each revision and the intended use before exporting it. Keep runtime state, private examples and exports out of shared repositories.
