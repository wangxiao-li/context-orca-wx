"""End-to-end checks with synthetic samples and isolated workspaces."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "intent-inbox" / "scripts" / "inbox.py"
SAMPLE = {"text": "那另一组呢？", "intent": "仅检查另一组的结果", "context": "已看过第一组"}


class InboxTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="inbox-", dir=os.getenv("RELAY_TEST_DIR")))
        self.session = "demo"

    def call(self, *args, data=None, fail=False):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPT), "--session", self.session, *args],
            cwd=self.root, capture_output=True, timeout=10,
            input=json.dumps(data, ensure_ascii=False).encode() if data is not None else b"",
        )
        if fail:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"Traceback", result.stderr)
            self.assertNotIn(SAMPLE["text"].encode(), result.stderr)
            self.assertFalse(result.stdout)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        if args[0] == "export":
            return [json.loads(line) for line in result.stdout.splitlines()]
        return json.loads(result.stdout)

    def test_consent_is_local(self):
        self.assertFalse(self.call("status")["enabled"])
        self.call("capture", data=SAMPLE, fail=True)
        self.assertFalse((self.root / ".context-relay").exists())
        self.assertTrue(self.call("start")["enabled"])
        receipt = self.call("capture", data=SAMPLE)
        self.assertNotIn("sample", receipt)
        self.session = "another"
        self.assertFalse(self.call("status")["enabled"])
        self.call("show", receipt["id"], fail=True)
        self.session = "demo"
        other = self.root / "other"
        other.mkdir()
        self.root = other
        self.assertFalse(self.call("status")["enabled"])
        self.root = other.parent
        self.assertFalse(self.call("stop")["enabled"])
        self.call("capture", data=SAMPLE, fail=True)
        self.assertEqual(self.call("list"), [receipt])

    def test_revision_consent_and_exclusion(self):
        key = self.call("single", data=SAMPLE)["id"]
        self.assertFalse(self.call("status")["enabled"])
        self.assertEqual(self.call("export", "train"), [])
        self.call("confirm", key, "--revision", "1")
        self.assertEqual(self.call("export", "train"), [])
        self.call("confirm", key, "--revision", "2", "--purpose", "train")
        self.assertEqual(self.call("export", "train"), [SAMPLE])
        self.assertEqual(self.call("export", "eval"), [])
        self.call("correct", key, data=SAMPLE, fail=True)
        change = {"intent": "比较两组结果"}
        self.call("correct", key, data=change)
        self.assertEqual(self.call("show", key)["sample"], {**SAMPLE, **change})
        self.assertEqual(self.call("export", "train"), [])
        self.call("confirm", key, "--revision", "3", "--purpose", "eval", fail=True)
        self.call("confirm", key, "--revision", "4", "--purpose", "eval")
        self.assertEqual(self.call("export", "eval"), [{**SAMPLE, **change}])
        self.call("exclude", key)
        self.call("confirm", key, "--revision", "6", "--purpose", "train", fail=True)
        self.assertEqual(self.call("export", "eval"), [])

    def test_tampering_blocks_export(self):
        key = self.call("single", data=SAMPLE)["id"]
        self.call("confirm", key, "--revision", "1", "--purpose", "train")
        latest = max(self.root.rglob(f"{key}.*.json"))
        record = json.loads(latest.read_bytes())
        record["sample"]["intent"] = "changed"
        latest.write_text(json.dumps(record), encoding="utf-8")
        self.call("export", "train", fail=True)

    def test_reject_untrusted_fields_and_paths(self):
        self.call("single", data={**SAMPLE, "status": "confirmed"}, fail=True)
        self.call("show", "../demo", fail=True)
        self.session = "../demo"
        self.call("start", fail=True)
        self.assertFalse((self.root / ".context-relay").exists())


if __name__ == "__main__":
    unittest.main()
