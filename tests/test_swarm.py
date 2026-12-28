"""Exercise the standalone skill without a live agent, network or host settings."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/swarm-it/scripts/swarm.py"
API = runpy.run_path(str(SCRIPT))


class Swarm(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="swarm-", dir=os.getenv("RELAY_TEST_DIR"))).resolve()

    def call(self, *args, event=None, fail=False):
        p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPT), *args],
                           input=json.dumps(event).encode(), capture_output=True, cwd=self.work, timeout=8)
        self.assertEqual(p.returncode, 2 if fail else 0, p.stderr)
        self.assertNotIn(b"Traceback", p.stderr)
        if not fail:
            return json.loads(p.stdout)

    def test_off_and_invalid_times(self):
        self.assertEqual(self.call("status"), {"state": "off"})
        self.assertEqual(self.call("stop"), {"state": "off"})
        self.call("start", fail=True)
        self.call("start", "--until", "2030-01-01T12:00", fail=True)
        self.assertFalse((self.work / ".context-relay").exists())
        self.call("start", "--minutes", "0", fail=True)
        self.call("start", "--until", "2000-01-01T00:00Z", fail=True)
        self.assertEqual(self.call("status")["state"], "off")

    def test_boundary(self):
        d = dict(start=10, end=20)
        self.assertEqual(API["instant"]("2030-01-01T08:00+08:00"), API["instant"]("2030-01-01T00:00Z"))
        for t, state in ((9, "scheduled"), (10, "active"), (19, "active"), (20, "expired")):
            r = API["request"](d, t, "en", "persistent,max,ultra", 3)
            self.assertEqual(r["state"], state)
            self.assertEqual("instruction" in r, state == "active")
            if state == "active":
                self.assertEqual(r["requested_effort"], "ultra")

    def test_inheritance(self):
        first = self.call("start", "--minutes", "2")
        self.call("start", "--minutes", "3", fail=True)
        result = self.call("--efforts", "high,max", "--slots", "0", "handoff")
        self.assertEqual(result["until"], first["until"])
        self.assertEqual(result["requested_effort"], "max")
        self.assertEqual(result["available_slots"], 0)
        self.assertIsNone(self.call("handoff")["requested_effort"])
        self.assertEqual(self.call("stop")["state"], "off")
        self.assertNotIn("instruction", self.call("handoff"))

    def test_read_only_hooks(self):
        event = dict(hook_event_name="UserPromptSubmit", cwd=str(self.work), prompt="swarm it 2h")
        self.assertEqual(self.call("hook", event=event), {})
        self.assertFalse((self.work / ".context-relay").exists())
        d = self.call("start", "--minutes", "1")
        state = self.work / ".context-relay/swarm.json"
        original = state.read_bytes()
        for kind in ("SessionStart", "UserPromptSubmit", "SubagentStart", "PostToolUse"):
            ctx = self.call("hook", event=dict(event, hook_event_name=kind))["hookSpecificOutput"]
            self.assertEqual(kind, ctx["hookEventName"])
            self.assertIn(d["until"], ctx["additionalContext"])
        self.assertEqual(self.call("hook", event=dict(event, cwd=str(self.work.parent))), {})
        self.assertEqual(state.read_bytes(), original)
        self.assertEqual(set(json.loads(original)), {"start", "end"})

    def test_scheduled_stop(self):
        d = self.call("start", "--from", "2099-01-01T00:00Z", "--minutes", "60")
        self.assertEqual(d["state"], "scheduled")
        self.assertNotIn("instruction", d)
        self.assertEqual(self.call("stop")["state"], "off")
