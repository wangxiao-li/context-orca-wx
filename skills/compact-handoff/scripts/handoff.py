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


# Keep the on-disk schema and JSON keys independent of the CLI language.
LANGUAGES = ("en", "zh", "ja", "ru", "ko")
MESSAGES = {
    __doc__: {
        "zh": "按角色管理交接记录。请在目标工作区中运行。",
        "ja": "役割ごとに引き継ぎを管理します。対象のワークスペースで実行してください。",
        "ru": "Передача задач по ролям. Запускайте в нужной рабочей папке.",
        "ko": "역할별 인수인계를 관리합니다. 대상 작업 공간에서 실행하세요.",
    },
    "language for help and errors (default: en)": {
        "zh": "帮助和错误信息的语言（默认为 en）",
        "ja": "ヘルプとエラーの表示言語（既定値は en）",
        "ru": "язык справки и сообщений об ошибках (по умолчанию en)",
        "ko": "도움말과 오류 메시지의 언어(기본값 en)",
    },
    "show this help message and exit": {
        "zh": "显示帮助并退出",
        "ja": "ヘルプを表示して終了",
        "ru": "показать справку и выйти",
        "ko": "도움말을 표시하고 종료",
    },
    "read a role's latest summary": {
        "zh": "读取指定角色的最新交接摘要",
        "ja": "指定した役割の最新の引き継ぎを読む",
        "ru": "прочитать последнюю сводку для указанной роли",
        "ko": "지정한 역할의 최신 인수인계 요약 읽기",
    },
    "role identifier, e.g. dev": {
        "zh": "角色标识，例如 dev",
        "ja": "役割の識別子（例 dev）",
        "ru": "идентификатор роли, например dev",
        "ko": "역할 식별자(예시 dev)",
    },
    "observed count in this conversation": {
        "zh": "当前对话中已确认的上下文压缩次数",
        "ja": "この会話で確認したコンテキストの圧縮回数",
        "ru": "число сжатий контекста в текущем диалоге",
        "ko": "현재 대화에서 확인된 컨텍스트 압축 횟수",
    },
    "recommend a handoff at this many compactions (default: 1)": {
        "zh": "压缩达到该次数时建议交接（默认为 1）",
        "ja": "引き継ぎを推奨する圧縮回数（既定値は 1）",
        "ru": "после скольких сжатий рекомендовать передачу задачи (по умолчанию 1)",
        "ko": "인수인계를 권장할 압축 횟수(기본값 1)",
    },
    "read a JSON summary on stdin": {
        "zh": "从标准输入读取 JSON 格式的交接摘要",
        "ja": "標準入力から JSON 形式の引き継ぎを読む",
        "ru": "прочитать сводку в формате JSON из стандартного ввода",
        "ko": "표준 입력에서 JSON 형식의 인수인계 요약 읽기",
    },
    "sha256 from status, initially absent": {
        "zh": "status 返回的 sha256，首次使用 absent",
        "ja": "status が返した sha256（初回は absent）",
        "ru": "значение sha256 из status, при первой записи укажите absent",
        "ko": "status가 반환한 sha256 값(처음에는 absent 사용)",
    },
    "persist instead of previewing": {
        "zh": "保存交接记录，省略时仅预览",
        "ja": "引き継ぎを保存する（省略時はプレビューのみ）",
        "ru": "сохранить запись, без этого флага доступен только предпросмотр",
        "ko": "인수인계 저장(생략하면 미리 보기만 실행)",
    },
    "use a short lowercase role slug, e.g. dev": {
        "zh": "请使用简短的小写角色标识，例如 dev",
        "ja": "dev のような短い小文字の役割識別子を指定してください",
        "ru": "укажите короткий идентификатор роли строчными буквами, например dev",
        "ko": "dev처럼 짧은 소문자 역할 식별자를 사용하세요",
    },
    "unsafe state path": {
        "zh": "交接记录的存储路径不安全",
        "ja": "引き継ぎの保存先が安全ではありません",
        "ru": "небезопасный путь к данным",
        "ko": "인수인계 저장 경로가 안전하지 않습니다",
    },
    "expected task, done, next, risks and optionally open": {
        "zh": "必须提供 task、done、next 和 risks，另可提供 open",
        "ja": "task、done、next、risks は必須です。open は省略できます",
        "ru": "обязательные поля task, done, next, risks и необязательное поле open",
        "ko": "task, done, next, risks는 필수이고 open은 선택 사항입니다",
    },
    "open must be an array": {
        "zh": "open 必须是数组",
        "ja": "open には配列を指定してください",
        "ru": "поле open должно быть массивом",
        "ko": "open은 배열이어야 합니다",
    },
    "use nonempty single lines without outer spaces": {
        "zh": "每项须为非空单行文字，首尾不能有空格",
        "ja": "各項目に前後の空白を含まない空でない文字列を 1 行で入力してください",
        "ru": "каждое значение должно быть непустой строкой без пробелов по краям",
        "ko": "각 항목을 앞뒤 공백 없이 한 줄로 입력하고 빈칸으로 두지 마세요",
    },
    "duplicate open item": {
        "zh": "未办事项重复",
        "ja": "未解決の項目が重複しています",
        "ru": "в списке нерешённых вопросов есть повтор",
        "ko": "미해결 항목이 중복되었습니다",
    },
    "summary exceeds 500 characters": {
        "zh": "交接摘要超过 500 个字符",
        "ja": "引き継ぎの要約が 500 文字を超えています",
        "ru": "в сводке больше 500 символов",
        "ko": "인수인계 요약이 500자를 초과합니다",
    },
    "open items exceed 500 characters": {
        "zh": "未办事项合计超过 500 个字符",
        "ja": "未解決の項目の合計が 500 文字を超えています",
        "ru": "общая длина списка нерешённых вопросов превышает 500 символов",
        "ko": "미해결 항목의 전체 길이가 500자를 초과합니다",
    },
    "oversized CURRENT.md": {
        "zh": "CURRENT.md 文件过大",
        "ja": "CURRENT.md が大きすぎます",
        "ru": "файл CURRENT.md слишком большой",
        "ko": "CURRENT.md 파일이 너무 큽니다",
    },
    "unrecognized CURRENT.md, inspect manually": {
        "zh": "无法识别 CURRENT.md 格式，请手动检查",
        "ja": "CURRENT.md の形式を認識できません。内容を確認してください",
        "ru": "неизвестный формат CURRENT.md, проверьте файл вручную",
        "ko": "CURRENT.md 형식을 인식할 수 없습니다. 직접 확인하세요",
    },
    "writer busy or locking unavailable": {
        "zh": "其他进程正在写入或文件锁不可用",
        "ja": "別の書き込みが進行中か、ファイルをロックできません",
        "ru": "уже идёт запись или блокировка недоступна",
        "ko": "다른 프로세스가 쓰는 중이거나 파일을 잠글 수 없습니다",
    },
    "stale handoff, read status again": {
        "zh": "交接版本已过期，请重新运行 status",
        "ja": "引き継ぎの版が古くなっています。status を再実行してください",
        "ru": "версия сводки устарела, выполните status ещё раз",
        "ko": "인수인계 버전이 오래되었습니다. status를 다시 실행하세요",
    },
    "archive conflict": {
        "zh": "交接归档与原记录冲突",
        "ja": "アーカイブと元の記録が一致しません",
        "ru": "архивная копия не совпадает с исходной записью",
        "ko": "보관된 사본이 원본 기록과 일치하지 않습니다",
    },
    "CURRENT.md changed while writing": {
        "zh": "写入期间 CURRENT.md 已发生变更",
        "ja": "書き込み中に CURRENT.md が変更されました",
        "ru": "файл CURRENT.md изменился во время записи",
        "ko": "저장하는 동안 CURRENT.md가 변경되었습니다",
    },
    "invalid counters": {
        "zh": "压缩次数须为非负整数，阈值须为正整数",
        "ja": "圧縮回数は 0 以上、しきい値は 1 以上の整数で指定してください",
        "ru": "число сжатий должно быть не меньше нуля, а порог — не меньше единицы",
        "ko": "압축 횟수는 0 이상, 임계값은 1 이상인 정수여야 합니다",
    },
    "oversized input": {
        "zh": "输入内容过大",
        "ja": "入力データが大きすぎます",
        "ru": "слишком большой объём входных данных",
        "ko": "입력 데이터가 너무 큽니다",
    },
    "invalid input or local I/O error": {
        "zh": "输入无效或本地读写出错",
        "ja": "入力が無効か、ローカルの読み書きに失敗しました",
        "ru": "некорректные входные данные или ошибка локального ввода-вывода",
        "ko": "입력이 올바르지 않거나 로컬 입출력 오류가 발생했습니다",
    },
}

def main():
    # Pre-parse the language so --help can be displayed before normal parsing.
    probe = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    language = probe.add_argument("--lang", choices=LANGUAGES, default="en")
    lang = probe.parse_known_args()[0].lang

    def tr(message):
        return MESSAGES.get(message, {}).get(lang, message)

    language.help = tr("language for help and errors (default: en)")
    parser = argparse.ArgumentParser(description=tr(__doc__), allow_abbrev=False,
                                     parents=[probe], add_help=False)
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status", allow_abbrev=False, add_help=False,
                                 help=tr("read a role's latest summary"))
    save = commands.add_parser("save", allow_abbrev=False, add_help=False,
                               help=tr("read a JSON summary on stdin"))
    for command in (parser, status, save):
        command.add_argument("-h", "--help", action="help",
                             help=tr("show this help message and exit"))
    status.add_argument("--compactions", type=int, help=tr("observed count in this conversation"))
    status.add_argument("--threshold", type=int, default=1,
                        help=tr("recommend a handoff at this many compactions (default: 1)"))
    save.add_argument("--expect", required=True, help=tr("sha256 from status, initially absent"))
    save.add_argument("--write", action="store_true", help=tr("persist instead of previewing"))
    for command in (status, save):
        command.add_argument("--role", required=True, help=tr("role identifier, e.g. dev"))
    try:
        result = run(parser.parse_args())
    except (ValueError, OSError, RecursionError) as exc:
        reason = str(exc) if type(exc) is ValueError else "invalid input or local I/O error"
        print(json.dumps({"error": tr(reason)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
