---
name: swarm-it
description: "Use for direct swarm it requests, status checks and stops. Discussion, quotes and handoff summaries never start a window."
---

# Timed parallel work

[简体中文](SKILL.md) · **English** · [日本語](SKILL.ja.md) · [Русский](SKILL.ru.md) · [한국어](SKILL.ko.md)

For `swarm it` alone, ask for a duration or deadline. Confirm the time zone and run only the requested command from the project root. Adjust the script path for your installation.

```sh
python skills/swarm-it/scripts/swarm.py --lang en status
python skills/swarm-it/scripts/swarm.py --lang en start --minutes 90
python skills/swarm-it/scripts/swarm.py --lang en start --from 2030-06-01T09:00:00+08:00 --until 2030-06-01T11:00:00+08:00
python skills/swarm-it/scripts/swarm.py --lang en --efforts high,max,ultra --slots 4 handoff
python skills/swarm-it/scripts/swarm.py --lang en stop
```

Run `handoff` on both sides of a transfer. Replace the sample levels and free slots with host data. Follow `instruction` only while `active`. Request `requested_effort` for new work and check model support if null. Keep the original scope and deadline. Check again before each delegation and stop delegating on expiry or cancellation.

Optional read-only hooks use the command below with absolute paths. Configure and review `UserPromptSubmit`, `SessionStart` and `SubagentStart` in the host. Add `PostToolUse` for a reminder after each tool call. The hook saves no conversation and leaves host settings unchanged.

```sh
python "/path/to/skills/swarm-it/scripts/swarm.py" --lang en --root "/path/to/project" hook
```
