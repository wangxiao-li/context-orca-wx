"""Offline context meter, skill lookup and rule receipts. Python 3.10+."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sys

REFS = Path(__file__).resolve().parents[1] / "references"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def terms(text):
    """English words and overlapping Han bigrams."""
    for part in re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", text.lower()):
        if part.isascii() or len(part) == 1:
            yield part
        else:
            yield from (part[i:i + 2] for i in range(len(part) - 1))


def catalog(path):
    rows = []
    for line in path.read_text("utf-8-sig").splitlines():
        if not line.startswith("|"):
            continue
        fields = [field.strip() for field in line.strip("|").split("|")]
        if len(fields) != 2 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", fields[1]):
            continue
        label, skill = fields
        rows.append((label, skill, Counter(terms(f"{label} {skill}"))))
    if not rows:
        raise ValueError("empty catalog, expected | search terms | skill-name |")
    return rows


def find(rows, query, limit=3):
    """BM25, k1=1.2 and b=0.75."""
    counts = Counter(word for _, _, words in rows for word in words)
    average = sum(w.total() for _, _, w in rows) / len(rows)
    keys = set(terms(query))
    hits = []
    for label, skill, words in rows:
        score = 0
        for term in sorted(keys & words.keys()):
            idf = math.log(1 + (len(rows) - counts[term] + 0.5) / (counts[term] + 0.5))
            norm = 1.2 * (0.25 + 0.75 * words.total() / average)
            score += idf * 2.2 * words[term] / (words[term] + norm)
        if score:
            hits.append({"skill": skill, "match": label, "score": round(score, 4)})
    return sorted(hits, key=lambda hit: -hit["score"])[:limit]


def sections(path):
    """Index level-3 numbered headings. Return one-based inclusive line numbers."""
    lines = path.read_text("utf-8-sig").splitlines()
    headings = []
    fence = None
    for i, line in enumerate(lines):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
        elif mark := re.match(r" {0,3}(`{3,}|~{3,})", line):
            fence = mark[1]
        elif re.match(r"^#{1,3} ", line):
            headings.append(i)
    indexed = {}
    for start, end in zip(headings, headings[1:] + [len(lines)]):
        match = re.match(r"^### (\d+(?:\.[A-Za-z0-9]+)*)\.?\s+(.+)", lines[start])
        if not match:
            continue
        key, title = match.groups()
        if key in indexed:
            raise ValueError(f"duplicate rule {key}")
        while not lines[end - 1].strip():
            end -= 1
        indexed[key] = {"rule": key, "title": title, "lines": [start + 1, end],
                        "body": "\n".join(lines[start:end])}
    if not indexed:
        raise ValueError("missing numbered rules, expected ### 1. Title")
    return indexed


def receipt(path, row):
    return {"rule": row["rule"], "source": path.name, "lines": row["lines"],
            "sha256": digest(row["body"].encode())}


def verify(path, indexed, claim):
    if not isinstance(claim, dict) or not isinstance(claim.get("rule"), str):
        return False
    row = indexed.get(claim["rule"])
    return bool(row and json.dumps(claim, sort_keys=True) ==
                json.dumps(receipt(path, row), sort_keys=True))


def count(value, field, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return value


def measure(used=None, window=None, cached=None, compactions=None, tools=0, milestone=False):
    count(tools, "tools")
    if compactions is not None:
        count(compactions, "compactions")
    if type(milestone) is not bool:
        raise ValueError("milestone must be boolean")
    if used is None and window is None and cached is None:
        band, pct, checkpoint = "unknown", None, None
    else:
        count(used, "input")
        count(window, "window", 1)
        if cached is not None and count(cached, "cached") > used:
            raise ValueError("cached cannot exceed input")
        pct = round(used * 100 / window, 2)
        checkpoint = used * 100 >= window * 60
        if used * 100 > window * 65:
            band = "red"
        elif used * 100 >= window * 40:
            band = "yellow"
        else:
            band = "green"
    if (tools >= 12 or milestone) and band in ("green", "unknown"):
        band = "yellow"
    return {"context_band": band, "input": used, "window": window, "input_pct": pct,
            "checkpoint": checkpoint, "window_index": compactions, "last_cached": cached,
            "sample_cache_pct": round(100 * cached / used, 2) if used and cached is not None else None}


def from_events(stream, tools, milestone):
    """Read one explicitly selected thread, leaving no transcript or message in the output."""
    index = sampled = hits = 0
    latest = measure(compactions=index, tools=tools, milestone=milestone)
    for number, line in enumerate(stream, 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            raise ValueError(f"invalid JSON on line {number}") from None
        if not isinstance(event, dict):
            raise ValueError(f"invalid event on line {number}")
        if event.get("type") == "compacted":
            index += 1
            sampled = hits = 0
            latest = measure(compactions=index, tools=tools, milestone=milestone)
            continue
        payload = event.get("payload")
        if event.get("type") != "event_msg" or not isinstance(payload, dict):
            continue
        if payload.get("type") != "token_count":
            continue
        info = payload.get("info")
        usage = info.get("last_token_usage") if isinstance(info, dict) else None
        if not isinstance(usage, dict):
            continue
        used, window = usage.get("input_tokens"), info.get("model_context_window")
        if used is None or window is None:
            continue
        cached = usage.get("cached_input_tokens")
        latest = measure(used, window, cached, index, tools, milestone)
        if cached is not None:
            hits += cached
            sampled += used
        latest["sample_cache_pct"] = round(100 * hits / sampled, 2) if sampled else None
    return latest


def notify(data):
    """Optional adapter for a host sending explicit counters on stdin."""
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    session = data.get("session")
    if not isinstance(session, str) or not session.strip():
        return {}
    if any(data.get(k) is None for k in ("input", "window", "compactions")):
        return {}
    stats = measure(data["input"], data["window"], compactions=data["compactions"])
    if not stats["checkpoint"]:
        return {}
    root = Path.cwd() / ".context-relay"
    markers = root / "notifications"
    for path in (root, markers):
        if path.resolve() != path or path.is_symlink():
            raise ValueError("state path must stay in the workspace")
        path.mkdir(mode=0o700, exist_ok=True)
    name = digest(json.dumps([session, data["compactions"]]).encode())
    try:
        (markers / name).touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        return {}
    return {"systemMessage": f"Context {stats['input_pct']}%. Record goal, evidence, next step, "
                             "permissions and constraints before continuing."}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules", type=Path, default=REFS / "rules.md")
    parser.add_argument("--catalog", type=Path, default=REFS / "catalog.md")
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status", help="Read explicit token counts or a single JSONL stream")
    for flag in ("input", "window", "cached", "compactions"):
        status.add_argument("--" + flag, type=int)
    status.add_argument("--events", type=Path, help="Path to JSONL, or - for stdin")
    status.add_argument("--tools", type=int, default=0)
    status.add_argument("--milestone", action="store_true")
    commands.add_parser("notify", help="Read explicit session counters from stdin")
    commands.add_parser("find").add_argument("query")
    commands.add_parser("batch").add_argument("queries", nargs="+")
    commands.add_parser("rules").add_argument("ids", nargs="*")
    commands.add_parser("snapshot", help="Fingerprint rules and catalog, plus optional config").add_argument(
        "--config", type=Path)
    commands.add_parser("evidence").add_argument("id")
    commands.add_parser("verify", help="Verify a rule receipt on stdin")
    return parser.parse_args()


def run(args):
    op = args.command
    if op == "status":
        values = [args.input, args.window, args.cached, args.compactions]
        if args.events is None:
            return measure(*values, args.tools, args.milestone)
        if any(v is not None for v in values):
            raise ValueError("choose either events or explicit token counts")
        if str(args.events) == "-":
            return from_events(sys.stdin.buffer, args.tools, args.milestone)
        with args.events.open("rb") as stream:
            return from_events(stream, args.tools, args.milestone)
    if op == "notify":
        return notify(json.load(sys.stdin.buffer))
    if op == "find":
        return find(catalog(args.catalog), args.query)
    if op == "batch":
        if len(args.queries) > 10:
            raise ValueError("at most 10 queries")
        rows = catalog(args.catalog)
        return [find(rows, query, 1) for query in args.queries]
    indexed = sections(args.rules)
    if op == "snapshot":
        result = {"rules": len(indexed), "rules_sha256": digest(args.rules.read_bytes()),
                  "catalog_sha256": digest(args.catalog.read_bytes())}
        if args.config:
            result["config_sha256"] = digest(args.config.read_bytes())
        return result
    if op == "verify":
        return {"valid": verify(args.rules, indexed, json.load(sys.stdin.buffer))}
    if op == "evidence":
        return receipt(args.rules, indexed[args.id])
    if args.ids:
        return [indexed[key] for key in args.ids]
    return [{k: v for k, v in row.items() if k != "body"} for row in indexed.values()]


if __name__ == "__main__":
    try:
        output = run(parse_args())
        sys.stdout.buffer.write((json.dumps(output, ensure_ascii=False) + "\n").encode())
        if output == {"valid": False}:
            sys.exit(1)
    except (KeyError, OSError, ValueError, OverflowError) as exc:
        message = "unknown rule" if isinstance(exc, KeyError) else str(exc)
        sys.exit(f"budget: {message}")
