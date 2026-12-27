"""Exercise the public CLI in a fresh workspace with invented events."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/context-budget/scripts/budget.py"


def event(used, cached):
    return {"type": "event_msg", "payload": {"type": "token_count", "info": {
        "model_context_window": 100,
        "last_token_usage": {"input_tokens": used, "cached_input_tokens": cached}}}}


class Budget(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="budget-", dir=os.getenv("RELAY_TEST_DIR")))

    def cli(self, *args, data=None, code=0):
        proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPT), *args],
                              input=data, capture_output=True, encoding="utf-8",
                              cwd=self.root, timeout=15)
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        return json.loads(proc.stdout) if proc.stdout else None

    def test_exact_boundaries(self):
        for used, expected in [(0, "green"), (39, "green"), (40, "yellow"), (59, "yellow"),
                               (60, "yellow"), (65, "yellow"), (66, "red")]:
            with self.subTest(used=used):
                out = self.cli("status", "--input", str(used), "--window", "100")
                self.assertEqual(out["context_band"], expected)
                self.assertEqual(out["checkpoint"], used >= 60)
        # The threshold is evaluated before rounding.
        out = self.cli("status", "--input", "65001", "--window", "100000")
        self.assertEqual(out["context_band"], "red")

    def test_unknown_and_milestones(self):
        self.assertEqual(self.cli("status")["context_band"], "unknown")
        out = self.cli("status", "--tools", "12")
        self.assertIsNone(out["input_pct"])
        self.assertEqual(out["context_band"], "yellow")
        for option in (["--tools", "12"], ["--milestone"]):
            out = self.cli("status", "--input", "3", "--window", "100", *option)
            self.assertEqual(out["context_band"], "yellow")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_weighted_cache_reset(self):
        def stream(*events):
            return self.cli("status", "--events", "-", data="\n".join(map(json.dumps, events)))

        before = [event(10, 10), event(70, 10)]
        out = stream(*before, {"type": "message", "content": "compacted"})
        self.assertEqual(out["sample_cache_pct"], 25)
        out = stream(*before, {"type": "compacted"})
        self.assertEqual(out["window_index"], 1)
        self.assertIsNone(out["input"])
        self.assertIsNone(out["sample_cache_pct"])
        out = stream(*before, {"type": "compacted"}, event(15, 3))
        self.assertEqual(out["sample_cache_pct"], 20)
        self.assertEqual(out["input_pct"], 15)

    def test_reject_ambiguous_or_invalid_counts(self):
        for args in (["--window", "0"], ["--input", "1", "--window", "2", "--cached", "3"],
                     ["--events", "-", "--input", "5"], ["--tools", "-1"]):
            self.cli("status", *args, code=1)
        self.cli("status", "--events", "-", data="{", code=1)
        self.cli("status", "--events", "-", data=json.dumps(event(True, 0)), code=1)

    def test_notify_once_per_session_and_window(self):
        def call(**values):
            return self.cli("notify", data=json.dumps(values))

        data = dict(session="example", input=60, window=100)
        self.assertEqual(call(**data), {})
        self.assertEqual(call(**dict(data, input=59), compactions=0), {})
        self.assertEqual(list(self.root.iterdir()), [])
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: call(**data, compactions=0), range(4)))
        self.assertEqual(sum("systemMessage" in result for result in results), 1)
        self.assertIn("systemMessage", call(**data, compactions=1))
        self.assertIn("systemMessage", call(**dict(data, session="other"), compactions=0))
        markers = list((self.root / ".context-relay/notifications").iterdir())
        self.assertEqual(len(markers), 3)
        self.assertTrue(all(m.stat().st_size == 0 and "example" not in m.name for m in markers))

    def test_mixed_language_lookup(self):
        results = self.cli("batch", "压缩交接", "cache", "意图签收", "unmatched")
        self.assertEqual([r[0]["skill"] for r in results[:3]],
                         ["compact-handoff", "context-budget", "intent-inbox"])
        self.assertEqual(results[3], [])
        self.assertEqual(self.cli("find", "tokenS")[0]["skill"], "context-budget")
        self.cli("batch", *(["cache"] * 11), code=1)

    def test_receipts_and_snapshots(self):
        receipt = self.cli("evidence", "2.A")
        self.assertTrue(self.cli("verify", data=json.dumps(receipt))["valid"])
        receipt["lines"][0] += 1
        self.assertFalse(self.cli("verify", data=json.dumps(receipt), code=1)["valid"])
        self.assertEqual(self.cli("snapshot")["rules"], len(self.cli("rules")))
        self.assertIn("body", self.cli("rules", "2.A")[0])
        self.cli("rules", "7.X", code=1)

    def test_external_rules(self):
        base = self.root / "rules.md"
        base.write_text("### 1. One\n~~~\n### 2. Fake\n~~~\n## Stop\n", encoding="utf-8")
        args = ["--rules", str(base)]
        self.assertEqual(self.cli(*args, "rules")[0]["lines"], [1, 4])
        saved = self.cli(*args, "evidence", "1")
        other = self.root / "new"
        other.mkdir()
        (other / base.name).write_text("### 1. One\nChanged\n", encoding="utf-8")
        changed = ["--rules", str(other / base.name)]
        self.cli(*changed, "verify", data=json.dumps(saved), code=1)
        bad = self.root / "duplicate.md"
        bad.write_text("### 1. One\n### 1. Two\n", encoding="utf-8")
        self.cli("--rules", str(bad), "rules", code=1)


if __name__ == "__main__":
    unittest.main()
