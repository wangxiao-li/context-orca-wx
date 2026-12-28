"""Offline, workspace-scoped collaboration windows. Only explicit start/stop change policy."""
import argparse
import contextlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
import uuid

TEXT = {
    "zh": ("管理本地限时协作", "截止时间", "尽全力完成并核验已授权任务。选用当前模型支持的最高推理档。在宿主允许的容量内按需并行委派独立任务，避免重复写入。交接沿用截止时间，派工前重新查询。"),
    "en": ("Manage a local collaboration window", "Deadline", "Give the authorized task your best effort and verify results. Request the highest supported reasoning level for this model. Delegate independent work in parallel within host limits. Avoid overlapping writes. Keep the deadline across handoffs and recheck before delegation."),
    "ja": ("共同作業の時間帯を管理", "終了時刻", "許可された作業に全力を尽くし、結果を検証してください。モデルが対応する最高の推論強度を選び、ホストの上限内で独立した作業を並行して委任してください。重複した書き込みを避け、引き継ぎ後も期限を守り、委任前に状態を確認してください。"),
    "ru": ("Управление периодом совместной работы", "Срок", "Приложите все усилия к разрешённой задаче и проверьте результат. Запросите максимальный доступный уровень рассуждения. Распределяйте независимые задачи в пределах возможностей среды. Избегайте конфликтов записи. Сохраните срок при передаче и проверяйте его перед делегированием."),
    "ko": ("협업 시간대 관리", "종료 시각", "승인된 작업에 최선을 다하고 결과를 검증하세요. 현재 모델이 지원하는 최고 추론 수준을 요청하세요. 호스트 한도 안에서 독립 작업을 병렬로 위임하고 중복 쓰기를 피하세요. 인계 시 종료 시각을 유지하고 위임 전에 상태를 다시 확인하세요."),
}
LEVELS = ("ultra", "max", "xhigh", "high", "medium", "low")
EVENTS = {"SessionStart", "UserPromptSubmit", "SubagentStart", "PostToolUse"}


def instant(value):
    dt = datetime.fromisoformat(value.removesuffix("Z") + ("+00:00" if value.endswith("Z") else ""))
    if dt.tzinfo is None:
        raise ValueError("use an explicit UTC offset or Z")
    return dt.timestamp()


def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat().replace("+00:00", "Z")


def phase(data, now):
    if not data or data.get("stopped"):
        return "off"
    if now < data["start"]:
        return "scheduled"
    return "active" if now < data["end"] else "expired"


def load(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_bytes())
    if (not isinstance(data, dict) or type(data.get("start")) not in (int, float)
            or type(data.get("end")) not in (int, float)
            or not 0 <= data["start"] < data["end"] < 253402300800):
        raise ValueError("invalid window")
    return data


@contextlib.contextmanager
def writer(folder):
    folder.mkdir(exist_ok=True)
    with (folder / "swarm.lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        yield


def change(path, args):
    begin = instant(args.start_at) if args.command == "start" and args.start_at else None
    until = instant(args.until) if args.command == "start" and args.until else None
    if args.command == "stop" and not path.exists():
        return {}
    with writer(path.parent):
        current = load(path)
        now = time.time()
        running = phase(current, now) in ("scheduled", "active")
        if args.command == "stop":
            if not running:
                return current
            data = dict(current, stopped=True)
        else:
            if running:
                raise ValueError("window already exists")
            if begin is None:
                begin = now
            if until is None:
                until = begin + args.minutes * 60
            if begin < 0 or not max(now, begin) < until < 253402300800:
                raise ValueError("invalid window")
            data = {"start": begin, "end": until}
        tmp = path.with_name("swarm-" + uuid.uuid4().hex + ".tmp")
        with tmp.open("x", encoding="ascii") as out:
            json.dump(data, out, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
        return data


def request(data, now, lang, efforts, slots):
    result = {"state": phase(data, now)}
    if data:
        result.update(start=stamp(data["start"]), until=stamp(data["end"]))
    if result["state"] == "active":
        options = {s.strip() for s in efforts.split(",")}
        level = next((v for v in LEVELS if v in options), None)
        result.update(instruction=f"{TEXT[lang][1]} {result['until']}. {TEXT[lang][2]}",
                      requested_effort=level, available_slots=slots)
    return result


def hook(root, result, event):
    kind = event.get("hook_event_name")
    if (kind not in EVENTS or not event.get("cwd")
            or not Path(event["cwd"]).resolve().is_relative_to(root)
            or result["state"] != "active"):
        return {}
    return {"hookSpecificOutput": {"hookEventName": kind, "additionalContext": result["instruction"]}}


def main():
    language = argparse.ArgumentParser(add_help=False)
    language.add_argument("--lang", choices=TEXT, default="en")
    selected, _ = language.parse_known_args()
    parser = argparse.ArgumentParser(parents=[language], description=TEXT[selected.lang][0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--efforts", default="", help="supported levels, comma-separated")
    parser.add_argument("--slots", type=int, help="available child slots reported by host")
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start")
    start.add_argument("--from", dest="start_at")
    ends = start.add_mutually_exclusive_group(required=True)
    ends.add_argument("--until")
    ends.add_argument("--minutes", type=int)
    for command in ("status", "handoff", "hook", "stop"):
        commands.add_parser(command)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    path = root / ".context-relay/swarm.json"
    if not root.is_dir() or path.resolve() != path or (args.slots is not None and args.slots < 0):
        raise ValueError("invalid workspace or capacity")
    data = change(path, args) if args.command in ("start", "stop") else load(path)
    result = request(data, time.time(), args.lang, args.efforts, args.slots)
    if args.command == "hook":
        return hook(root, result, json.load(sys.stdin.buffer))
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=True))
    except (OSError, ValueError, TypeError, AttributeError, OverflowError, RuntimeError):
        print(json.dumps({"error": "Check the workspace, window and existing state."}), file=sys.stderr)
        sys.exit(2)
