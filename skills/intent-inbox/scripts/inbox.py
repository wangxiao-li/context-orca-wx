"""Local, opt-in intent cards with per-revision review and JSONL export."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def check_path(path):
    """Reject redirected data paths, including directory junctions on Windows."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    redirected = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    require(not (stat.S_ISLNK(info.st_mode) or redirected), "redirected data path")
    require(stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode), "invalid data path")


class Inbox:
    def __init__(self, session):
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", session), "invalid session")
        root = Path.cwd().resolve()
        self.key = digest([os.path.normcase(str(root)), session])
        self.path = root
        for part in (".context-relay", "inbox", self.key):
            self.path /= part
            check_path(self.path)
            require(not self.path.exists() or self.path.is_dir(), "expected a directory")

    def read(self, card_id):
        require(card_id == "switch" or re.fullmatch(r"[0-9a-f]{16}", card_id), "invalid id")
        path = max(self.path.glob(f"{card_id}.*.json"), default=None)
        if path is None:
            require(card_id == "switch", "unknown card")
            return {"id": "switch", "revision": 0, "enabled": False}
        check_path(path)
        record = json.loads(path.read_bytes())
        require(isinstance(record, dict), "invalid record")
        checksum = record.pop("checksum", None)
        require(checksum == digest([self.key, record]), "modified record")
        require(record["id"] == card_id and path.name == self.filename(record), "wrong revision")
        return record

    @staticmethod
    def filename(record):
        return f"{record['id']}.{record['revision']:010d}.json"

    def save(self, record):
        # Exclusive creation prevents overwriting a concurrent review of this revision.
        for folder in (self.path.parent.parent, self.path.parent, self.path):
            folder.mkdir(mode=0o700, exist_ok=True)
        record["revision"] += 1
        data = encode({**record, "checksum": digest([self.key, record])})
        path = self.path / self.filename(record)
        with path.open("xb") as stream:
            stream.write(data + b"\n")

    def cards(self):
        ids = {path.name.partition(".")[0] for path in self.path.glob("*.json")}
        return [self.read(key) for key in sorted(ids - {"switch"})]


def fields(new):
    raw = sys.stdin.buffer.read(65537)
    require(len(raw) <= 65536, "input exceeds 64 KiB")
    data = json.loads(raw.decode("utf-8-sig"))
    allowed = {"intent", "action", "boundary", "question"}
    if new:
        allowed.update({"text", "context"})
    require(isinstance(data, dict) and data.keys() <= allowed, "unexpected fields")
    require(all(isinstance(v, str) for v in data.values()), "expected string fields")
    require(data.get("intent", "").strip(), "missing intent")
    if new:
        require(data.get("text", "").strip(), "missing text")
    return data


def receipt(card):
    return {k: card[k] for k in ("id", "revision", "status", "purpose")}


def run(args):
    box = Inbox(args.session)
    op = args.command
    if op in ("start", "stop", "status", "capture"):
        switch = box.read("switch")
        if op == "capture":
            require(switch["enabled"], "collection is off")
        else:
            if op != "status" and switch["enabled"] != (op == "start"):
                switch["enabled"] = op == "start"
                box.save(switch)
            return [{"enabled": switch["enabled"]}]

    if op == "list":
        return [[receipt(card) for card in box.cards()]]
    if op == "export":
        # Validate every latest revision before emitting any output.
        return [card["sample"] for card in box.cards()
                if card["status"] == "confirmed" and card["purpose"] == args.purpose]

    if op in ("capture", "single"):
        card = {"id": secrets.token_hex(8), "revision": 0, "status": "pending",
                "purpose": "keep", "sample": fields(new=True)}
    else:
        require(args.id != "switch", "invalid id")
        card = box.read(args.id)
        if op == "show":
            return [card]
        if op == "correct":
            card["sample"].update(fields(new=False))
            card.update(status="pending", purpose="keep")
        elif op == "exclude":
            card.update(status="excluded", purpose="keep")
        elif op == "confirm":
            require(args.revision == card["revision"], "stale review, show the card again")
            require(card["status"] != "excluded", "correct the excluded card before review")
            card.update(status="confirmed", purpose=args.purpose)
    box.save(card)
    return [receipt(card)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, help="unique, non-secret chat identifier")
    commands = parser.add_subparsers(dest="command", required=True)
    for op in ("start", "stop", "status", "list", "capture", "single"):
        commands.add_parser(op)
    for op in ("show", "correct", "exclude", "confirm"):
        sub = commands.add_parser(op)
        sub.add_argument("id")
        if op == "confirm":
            sub.add_argument("--revision", type=int, required=True)
            sub.add_argument("--purpose", choices=("keep", "train", "eval"), default="keep")
    commands.add_parser("export").add_argument("purpose", choices=("train", "eval"))
    try:
        for row in run(parser.parse_args()):
            sys.stdout.buffer.write(encode(row) + b"\n")
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError, KeyError):
        parser.error("cannot read or write local data, check UTF-8 JSON and storage")
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
