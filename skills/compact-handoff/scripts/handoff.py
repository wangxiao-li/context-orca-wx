"""Portable, role-scoped handoffs. Run from the workspace you want to use."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import os
import re
import stat
import sys
from uuid import uuid4


FIELDS = ("task", "done", "next", "risks")
MAX_BYTES = 16_384


def check(condition, message):
    if not condition:
        raise ValueError(message)


def location(role):
    # Use portable slugs so case folding and device names cannot alias roles.
    check(re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", role)
          and not re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[0-9]", role),
          "use a short lowercase role slug, e.g. dev")
    home = Path(".context-relay") / "handoffs" / role
    for directory in (home.parents[1], home.parent, home):
        validate_path(directory, directory=True)
    return home


def validate_path(path, *, directory=False):
    """Refuse links, Windows junctions and unexpected file types."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    check(expected(info.st_mode) and not (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ), "unsafe state path")


def validate(data, previous):
    keys = set(FIELDS)
    check(isinstance(data, dict) and keys <= data.keys() <= keys | {"open"},
          "expected task, done, next, risks and optionally open")
    entries = data.setdefault("open", previous)
    check(isinstance(entries, list), "open must be an array")
    values = [data[key] for key in FIELDS] + entries
    for text in values:
        check(isinstance(text, str) and text.strip() and text == text.strip()
              and text.isprintable(), "use nonempty single lines without outer spaces")
    check(len(set(entries)) == len(entries), "duplicate open item")
    check(sum(map(len, values[:4])) <= 500, "summary exceeds 500 characters")
    check(sum(map(len, entries)) <= 500, "open items exceed 500 characters")
    return data


def render(role, data, revision):
    # Indented blocks keep links and other Markdown in user text inert.
    sections = [f"# Handoff / {role}\n\n{revision}"]
    sections.extend(f"## {key.title()}\n\n    {data[key]}" for key in FIELDS)
    sections.append("## Open items\n\n" + "\n".join("    " + t for t in data["open"]))
    return ("\n\n".join(sections).rstrip() + "\n").encode("utf-8")


def load_current(home):
    path = home / "CURRENT.md"
    validate_path(path)
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return "absent", None, None
    check(len(raw) <= MAX_BYTES, "oversized CURRENT.md")
    text = raw.decode("utf-8").replace("\r\n", "\n")
    lines = text.splitlines()
    # Require an exact round trip before overwriting an existing note.
    error = "unrecognized CURRENT.md, inspect manually"
    check(len(lines) >= 21 and re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ / [0-9a-f]{32}", lines[2]), error)
    values = [line[4:] for line in lines if line.startswith("    ")]
    data = dict(zip(FIELDS, values))
    data["open"] = values[4:]
    validate(data, [])
    check(render(home.name, data, lines[2]) == text.encode("utf-8"), error)
    return hashlib.sha256(raw).hexdigest(), data, raw


@contextmanager
def writer(home):
    """One cooperative writer per role. OS releases locks on process exit."""
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = home / ".writer"
    validate_path(lock)
    with lock.open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("writer busy or locking unavailable") from exc
        yield


def publish(home, expected, old, new):
    with writer(home):
        check(load_current(home)[0] == expected, "stale handoff, read status again")
        if old is not None:
            archive = home / "archive"
            validate_path(archive, directory=True)
            archive.mkdir(exist_ok=True, mode=0o700)
            target = archive / f"{expected}.md"
            validate_path(target)
            if target.exists():
                check(target.stat().st_size == len(old) and target.read_bytes() == old,
                      "archive conflict")
            else:
                write_new(target, old)
        pending = home / f".{uuid4().hex}.pending"
        write_new(pending, new)
        check(load_current(home)[0] == expected, "CURRENT.md changed while writing")
        pending.replace(home / "CURRENT.md")


def write_new(path, content):
    with path.open("xb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())


def run(args):
    home = location(args.role)
    digest, current, old = load_current(home)
    result = {"role": args.role, "sha256": digest, "current": current}
    if args.command == "status":
        count = args.compactions
        check(args.threshold > 0 and (count is None or count >= 0), "invalid counters")
        result.update(compactions=count, threshold=args.threshold,
                      handoff_due=None if count is None else count >= args.threshold)
        return result

    check(args.expect == digest, "stale handoff, read status again")
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    check(len(raw) <= MAX_BYTES, "oversized input")
    data = validate(json.loads(raw.decode("utf-8-sig")), current["open"] if current else [])
    result.update(written=False, preview=data)
    if args.write:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        new = render(args.role, data, f"{stamp} / {uuid4().hex}")
        publish(home, digest, old, new)
        return {"role": args.role, "written": True,
                "sha256": hashlib.sha256(new).hexdigest()}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status", allow_abbrev=False, help="read a role's latest summary")
    status.add_argument("--compactions", type=int, help="observed count in this conversation")
    status.add_argument("--threshold", type=int, default=1)
    save = commands.add_parser("save", allow_abbrev=False, help="read a JSON summary on stdin")
    save.add_argument("--expect", required=True, help="sha256 from status, initially absent")
    save.add_argument("--write", action="store_true", help="persist instead of previewing")
    for command in (status, save):
        command.add_argument("--role", required=True)
    try:
        result = run(parser.parse_args())
    except (ValueError, OSError, RecursionError) as exc:
        reason = str(exc) if type(exc) is ValueError else "invalid input or local I/O error"
        print(json.dumps({"error": reason}), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
