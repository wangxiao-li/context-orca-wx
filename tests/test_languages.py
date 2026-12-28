"""End-to-end language checks using exported skills and synthetic data only."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT / "tools/export_skills.py"
SCRIPTS = {
    "context-budget": "budget.py",
    "compact-handoff": "handoff.py",
    "intent-inbox": "inbox.py",
    "swarm-it": "swarm.py",
}
QUERIES = {
    "zh": ["上下文预算", "压缩交接", "意图签收"],
    "ja": ["コンテキスト予算", "引き継ぎ", "意図収集"],
    "en": ["context budget", "handoff", "intent"],
    "ru": ["Бюджет контекста", "передача", "намерение"],
    "ko": ["컨텍스트 예산", "인수인계", "의도 수집"],
}
WRITING = {"zh": r"[一-鿿]", "ja": r"[ぁ-ゟァ-ヿ]", "ru": r"[А-Яа-я]", "ko": r"[가-힣]"}


def variant(filename, lang):
    path = Path(filename)
    return path if lang == "zh" else path.with_suffix("." + lang + path.suffix)


def example(name, lang):
    return (ROOT / "examples" / variant(name + ".json", lang)).read_bytes()


class Languages(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="lang-", dir=os.getenv("RELAY_TEST_DIR"))).resolve()

    def call(self, script, lang, *args, data=None, code=0):
        command = [sys.executable, "-I", "-B", "-X", "utf8", str(script), "--lang", lang, *args]
        process = subprocess.run(command, input=data, capture_output=True, cwd=self.work, timeout=20)
        err = process.stderr.decode()
        self.assertEqual(process.returncode, code, err)
        self.assertNotIn("Traceback", err)
        return err if code else process.stdout.decode()

    def localized(self, text, lang):
        self.assertNotIn("\ufffd", text)
        if lang == "en":
            self.assertTrue(text.isascii() or re.search("[A-Za-z]{4,}", text))
            self.assertNotRegex(text, "|".join(WRITING.values()))
        else:
            self.assertRegex(text, WRITING[lang])

    def test_guide_links_and_language_switches(self):
        guides = ["README.md", "examples/WORKFLOW.md", *[f"skills/{s}/SKILL.md" for s in SCRIPTS]]
        for lang in QUERIES:
            for guide in guides:
                with self.subTest(lang=lang, guide=guide):
                    path = ROOT / variant(guide, lang)
                    body = path.read_text(encoding="utf-8")
                    self.assertNotIn("<!-- languages -->", body)
                    links = re.findall(r"\]\(([^)]+)\)", body)
                    for other in QUERIES:
                        if other != lang:
                            self.assertIn(variant(Path(guide).name, other).name, links)
                    for target in links:
                        if "://" not in target:
                            link = (path.parent / target.split("#")[0]).resolve()
                            self.assertTrue(link.is_relative_to(ROOT) and link.is_file(), target)
                    if guide == "README.md":
                        self.assertIn("git clone https://github.com/wangxiao-li/context-orca-wx.git", body)
                        self.assertIn("tools/export_skills.py --lang " + lang, body)

    def test_export_and_standalone_usage(self):
        for lang, queries in QUERIES.items():
            with self.subTest(lang=lang):
                out = self.work / ("bundle-" + lang)
                self.call(EXPORT, lang, "--out", str(out))
                self.assertEqual(set(p.name for p in out.iterdir()), set(SCRIPTS))
                self.assertEqual(len([f for f in out.rglob("*") if f.is_file()]), 22)
                scripts = []
                for skill, name in SCRIPTS.items():
                    base = out / skill
                    instructions = (base / "SKILL.md").read_text(encoding="utf-8")
                    self.assertTrue(instructions.startswith(f"---\nname: {skill}\n"))
                    self.assertIn("--lang " + lang, instructions)
                    self.assertNotIn("](SKILL.", instructions)
                    self.assertEqual((base / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
                    for target in re.findall(r"\]\(([^)]+)\)", instructions):
                        self.assertTrue((base / target).is_file(), target)
                    script = base / "scripts" / name
                    self.localized(self.call(script, lang, "--help"), lang)
                    scripts.append(script)

                budget, handoff, inbox, swarm = scripts
                self.assertEqual(json.loads(self.call(swarm, lang, "status"))["state"], "off")
                results = json.loads(self.call(budget, lang, "batch", *queries, "swarm it"))
                self.assertEqual([r[0]["skill"] if r else None for r in results], list(SCRIPTS))
                section = json.loads(self.call(budget, lang, "rules", "2.A"))[0]
                self.localized(section["body"], lang)
                receipt = self.call(budget, lang, "evidence", "2.A")
                self.assertTrue(json.loads(self.call(budget, lang, "verify", data=receipt.encode()))["valid"])
                note = example("handoff", lang)
                result = self.call(handoff, lang, "save", "--role", "dev", "--expect", "absent", data=note)
                self.assertFalse(json.loads(result)["written"])
                self.assertEqual(json.loads(result)["preview"], json.loads(note))
                session = ["--session", "example-" + lang]
                state = self.call(inbox, lang, *session, "status")
                self.assertFalse(json.loads(state)["enabled"])
                sample = example("intent", lang)
                item = json.loads(self.call(inbox, lang, *session, "single", data=sample))
                card = json.loads(self.call(inbox, lang, *session, "show", item["id"]))
                for key, value in json.loads(sample).items():
                    self.assertEqual(card["sample"][key], value)

    def test_localized_errors_and_notifications(self):
        budget, handoff, inbox, _ = [ROOT / "skills" / k / "scripts" / v for k, v in SCRIPTS.items()]
        for lang in QUERIES:
            with self.subTest(lang=lang):
                self.localized(self.call(budget, lang, "rules", "404", code=1), lang)
                self.localized(self.call(handoff, lang, "status", "--role", "dev", "--threshold", "0",
                                         code=1), lang)
                self.localized(self.call(inbox, lang, "--session", "test", "capture", code=2), lang)
                data = json.dumps(dict(session=lang, input=60, window=100, compactions=0)).encode()
                result = json.loads(self.call(budget, lang, "notify", data=data))
                self.localized(result["systemMessage"], lang)
                again = self.call(budget, "en", "notify", data=data)
                self.assertEqual(json.loads(again), {})

    def test_existing_folder_is_never_merged(self):
        self.call(EXPORT, "zh", "--out", str(self.work), code=2)
        self.assertFalse(list(self.work.iterdir()))


if __name__ == "__main__":
    unittest.main()
