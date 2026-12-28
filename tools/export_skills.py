"""Export only the files needed to run four skills in a new directory."""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = {
    "context-budget": "budget.py",
    "compact-handoff": "handoff.py",
    "intent-inbox": "inbox.py",
    "swarm-it": "swarm.py",
}
LABELS = {
    "zh": ("导出四个技能", "技能语言", "新建的输出目录", "目录已存在，请选择新路径"),
    "ja": ("4つのスキルを書き出す", "スキルの言語", "新しい出力先", "出力先が既に存在します。別のパスを選んでください"),
    "en": ("Export four skills", "Language of skill instructions", "New output directory",
           "Destination already exists. Choose a new path"),
    "ru": ("Экспорт четырёх навыков", "Язык инструкций", "Новая папка для экспорта",
           "Папка уже существует. Выберите другой путь"),
    "ko": ("스킬 네 개 내보내기", "스킬 언어", "새 출력 디렉터리", "이미 있는 경로입니다. 새 경로를 선택하세요"),
}


def suffix(lang):
    return "" if lang == "zh" else "." + lang


def bundle(lang):
    """Collect the allowlist before writing. Ignore backups, user state and test outputs."""
    files = {}
    license_text = (ROOT / "LICENSE").read_bytes()
    for skill, script in SCRIPTS.items():
        base = ROOT / "skills" / skill
        chosen = base / f"SKILL{suffix(lang)}.md"
        instructions = chosen.read_text(encoding="utf-8")
        # Language links are for browsing the full repository, not an installed skill.
        lines = [s for s in instructions.splitlines() if "](SKILL." not in s]
        files[Path(skill, "SKILL.md")] = ("\n".join(lines) + "\n").encode()
        files[Path(skill, "scripts", script)] = (base / "scripts" / script).read_bytes()
        files[Path(skill, "LICENSE")] = license_text
    # Keep --lang usable when a project switches languages after installation.
    for lang_code in LABELS:
        for name in ("catalog", "rules"):
            path = Path("context-budget", "references", f"{name}{suffix(lang_code)}.md")
            files[path] = (ROOT / "skills" / path).read_bytes()
    return files


def main():
    probe = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    probe.add_argument("--lang", choices=LABELS)
    lang = probe.parse_known_args()[0].lang or "en"
    title, language, destination, exists = LABELS[lang]
    parser = argparse.ArgumentParser(description=title, allow_abbrev=False)
    parser.add_argument("--lang", required=True, choices=LABELS, help=language)
    parser.add_argument("--out", required=True, type=Path, help=destination)
    args = parser.parse_args()
    try:
        files = bundle(args.lang)
        args.out.mkdir(parents=True, exist_ok=False)
        for relative, content in files.items():
            target = args.out / relative
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as stream:
                stream.write(content)
    except FileExistsError:
        parser.error(exists)
    except OSError as exc:
        parser.error(str(exc))
    print(f"{title} → {args.out}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
