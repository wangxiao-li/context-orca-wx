"""Exercise the public CLI in fresh workspaces, without touching live state."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/compact-handoff/scripts/handoff.py"
NOTE = dict(task="整理手册", done="示例通过", next="补充术语", risks="无")
SAVE = ("save", "--expect", "absent")


class TestHandoff(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="handoff-", dir=os.getenv("RELAY_TEST_DIR")))
        self.state = self.work / ".context-relay"
        self.home = self.state / "handoffs" / "dev"
        self.current = self.home / "CURRENT.md"

    def command(self, *args, role="dev"):
        return [sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPT), *args, "--role", role]

    def cli(self, *args, data=None, role="dev", fail=False):
        raw = json.dumps(data, ensure_ascii=False).encode() if data is not None else b""
        proc = subprocess.run(self.command(*args, role=role), input=raw,
                              cwd=self.work, capture_output=True, timeout=15)
        if fail:
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(proc.stdout)
            return json.loads(proc.stderr)["error"]
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_status_and_preview_have_no_side_effects(self):
        status = self.cli("status")
        self.assertEqual(status["sha256"], "absent")
        self.assertIsNone(status["current"])
        self.assertIsNone(status["handoff_due"])
        self.assertTrue(self.cli("status", "--compactions", "1")["handoff_due"])
        self.assertFalse(self.cli("status", "--compactions", "1", "--threshold", "2")["handoff_due"])
        self.cli("status", "--threshold", "0", fail=True)
        self.cli("status", "--compactions", "-1", fail=True)
        preview = self.cli(*SAVE, data=NOTE)
        self.assertFalse(preview["written"])
        self.assertEqual(preview["preview"], {**NOTE, "open": []})
        self.assertFalse(self.state.exists())

    def test_ledger_archive_and_conflict(self):
        first = self.cli(*SAVE, "--write", data={**NOTE, "open": ["检查图片"]})
        original = self.current.read_bytes()
        digest = hashlib.sha256(original).hexdigest()
        self.assertEqual(first["sha256"], digest)
        self.assertFalse((self.home / "archive").exists())
        self.assertIsNone(self.cli("status", role="qa")["current"])
        second = self.cli("save", "--write", "--expect", digest, data=NOTE)
        self.assertEqual(self.cli("status")["current"]["open"], ["检查图片"])
        archived = list((self.home / "archive").iterdir())
        self.assertEqual(archived, [self.home / "archive" / (digest + ".md")])
        self.assertEqual(archived[0].read_bytes(), original)
        self.assertNotEqual(second["sha256"], digest)
        self.cli("save", "--expect", digest, "--write", data=NOTE, fail=True)
        self.assertEqual(self.cli("status")["sha256"], second["sha256"])
        self.cli("save", "--expect", second["sha256"], "--write", data={**NOTE, "open": []})
        self.assertEqual(self.cli("status")["current"]["open"], [])

    def test_reject_invalid_input_and_unsafe_roles(self):
        for item in [{}, {**NOTE, "other": 1}, {**NOTE, "open": "bad"},
                     {**NOTE, "open": ["a", "a"]}, {**NOTE, "done": "a\nb"},
                     {**NOTE, "next": "a" * 501}]:
            self.cli(*SAVE, "--write", data=item, fail=True)
        for role in ("../tmp", "nul", "Dev"):
            self.cli(*SAVE, "--write", role=role, data=NOTE, fail=True)
        self.assertFalse(self.state.exists())

    def test_unrecognized_file_is_preserved(self):
        self.home.mkdir(parents=True)
        self.current.write_bytes(b"handwritten")
        digest = hashlib.sha256(self.current.read_bytes()).hexdigest()
        self.cli("save", "--write", "--expect", digest, data=NOTE, fail=True)
        self.assertEqual(self.current.read_bytes(), b"handwritten")
        self.assertFalse((self.home / "archive").exists())

    def test_competing_writers(self):
        processes = [subprocess.Popen(self.command(*SAVE, "--write"), cwd=self.work,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE) for _ in range(2)]
        for i, proc in enumerate(processes):
            proc.stdin.write(json.dumps({**NOTE, "done": str(i)}).encode())
            proc.stdin.close()
        codes = [proc.wait(timeout=15) for proc in processes]
        for proc in processes:
            proc.stdout.close()
            proc.stderr.close()
        self.assertEqual(sorted(codes), [0, 1])
        self.assertEqual(self.cli("status")["current"]["done"], str(codes.index(0)))


if __name__ == "__main__":
    unittest.main()
