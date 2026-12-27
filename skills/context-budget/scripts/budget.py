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


LANGUAGES = ("zh", "ja", "en", "ru", "ko")

# Stable CLI flags and machine-readable fields are shared across languages.
# Each row follows LANGUAGES, with named slots for values supplied at runtime.
TEXT = {
    "about": (
        "离线查看上下文预算、查找技能、核验规则回执。",
        "オフラインでコンテキストの使用量を確認し、スキルを検索してルールの照合情報を検証します。",
        __doc__,
        "Локальная проверка объёма контекста, поиск навыков и сверка правил.",
        "오프라인에서 컨텍스트 사용량을 확인하고 스킬을 검색하며 규칙을 대조합니다."),
    "lang": ("帮助、提醒及示例的语言", "ヘルプ、通知、サンプルの言語",
             "Language of help, reminders and examples", "Язык справки, напоминаний и примеров",
             "도움말, 알림 및 예시 언어"),
    "status": ("读取用量或一条会话的 JSONL 事件", "使用量または単一セッションの JSONL を読み込む",
               "Read token counts or one JSONL stream", "Прочитать счётчики или JSONL одной сессии",
               "토큰 수 또는 한 세션의 JSONL 읽기"),
    "input": ("输入令牌数", "入力トークン数", "Input tokens", "Входные токены", "입력 토큰 수"),
    "window": ("窗口容量", "ウィンドウサイズ", "Window size", "Размер окна", "컨텍스트 창 크기"),
    "cached": ("已缓存输入量", "キャッシュ済みの入力", "Cached input tokens", "Кешированные токены", "캐시된 입력 토큰 수"),
    "compactions": ("压缩次数", "圧縮回数", "Compaction count", "Число сжатий", "압축 횟수"),
    "events": ("JSONL 文件路径，- 表示标准输入", "JSONL のパス。標準入力は -",
               "JSONL path, or - for stdin", "Путь к JSONL или - для стандартного ввода", "JSONL 파일 경로, 표준 입력은 -"),
    "tools": ("工具调用轮数", "ツールの使用ラウンド数", "Tool rounds", "Число раундов вызова инструментов", "도구 호출 라운드 수"),
    "milestone": ("已到达阶段节点", "節目に到達", "Mark a milestone", "Контрольная точка этапа", "주요 단계 도달"),
    "notify": ("按会话和窗口提醒一次", "セッションの各圧縮区間で一度だけ通知する",
               "Remind once per session window", "Напомнить один раз для каждого окна сессии", "세션의 창마다 한 번 알림"),
    "find": ("按关键词查找技能", "キーワードでスキルを検索する", "Find skills by keyword",
             "Найти навыки по ключевым словам", "키워드로 스킬 찾기"),
    "batch": ("批量检索，最多十项", "最大10件をまとめて検索する", "Search up to ten queries",
              "Выполнить до десяти запросов", "한 번에 최대 10개 검색"),
    "rules": ("列出规则或读取指定编号", "ルールの一覧または指定番号の本文を表示する",
              "List rules or read selected IDs", "Показать список правил или текст по номерам", "규칙 목록 또는 지정 번호의 본문 보기"),
    "snapshot": ("计算规则、目录及可选配置的指纹", "ルール、一覧、任意の設定のハッシュを取得する",
                 "Fingerprint rules, catalog and optional config", "Рассчитать хеши правил, каталога и настроек", "규칙, 목록 및 선택한 설정의 해시 계산"),
    "evidence": ("生成规则回执", "ルールの照合情報を生成する", "Create a rule receipt",
                 "Создать данные для сверки правила", "규칙 검증 정보 생성"),
    "verify": ("核验标准输入中的回执", "標準入力の照合情報を検証する", "Verify a receipt on stdin",
               "Сверить данные из стандартного ввода", "표준 입력으로 받은 정보 검증"),
    "reminder": (
        "上下文已用 {pct}%。继续前请记录目标、证据、下一步、权限和限制。",
        "コンテキスト使用率は {pct}% です。続行前に目的、根拠、次の手順、権限、制約を記録してください。",
        "Context {pct}%. Record goal, evidence, next step, permissions and constraints before continuing.",
        "Использовано {pct}% контекста. Перед продолжением запишите цель, подтверждения, следующий шаг, разрешения и ограничения.",
        "컨텍스트를 {pct}% 사용했습니다. 계속하기 전에 목표, 근거, 다음 단계, 권한과 제약을 기록하세요."),
    "catalog_empty": ("目录为空，需要 | 关键词 | skill-name |", "一覧が空です。| 検索語 | skill-name | の形式で指定してください",
                      "empty catalog, expected | search terms | skill-name |", "Пустой каталог. Формат | слова | skill-name |",
                      "목록이 비어 있습니다. | 검색어 | skill-name | 형식이 필요합니다"),
    "duplicate": ("规则编号重复 {key}", "ルール番号 {key} が重複しています", "duplicate rule {key}",
                  "Номер правила {key} повторяется", "규칙 번호 {key} 중복"),
    "numbered": ("未找到编号规则，格式为 ### 1. 标题", "番号付きルールがありません。書式は ### 1. 見出し",
                 "missing numbered rules, expected ### 1. Title", "Нет правил с номерами. Формат ### 1. Заголовок",
                 "번호가 있는 규칙이 없습니다. 형식은 ### 1. 제목"),
    "count": ("{field} 必须是大于等于 {minimum} 的整数", "{field} は {minimum} 以上の整数にしてください",
              "{field} must be an integer >= {minimum}", "{field} должно быть целым числом не меньше {minimum}",
              "{field} 값은 {minimum} 이상의 정수여야 합니다"),
    "boolean": ("milestone 必须是布尔值", "milestone は真偽値で指定してください", "milestone must be boolean",
                "Для milestone укажите логическое значение", "milestone은 불리언이어야 합니다"),
    "cache_high": ("缓存量不能超过输入量", "キャッシュ量が入力量を超えています", "cached cannot exceed input",
                   "Число кешированных токенов превышает число входных", "캐시된 토큰이 입력 토큰보다 많습니다"),
    "json": ("第 {number} 行 JSON 无效", "{number} 行目の JSON が無効です", "invalid JSON on line {number}",
             "Некорректный JSON в строке {number}", "{number}행의 JSON이 올바르지 않습니다"),
    "event": ("第 {number} 行事件无效", "{number} 行目のイベントが無効です", "invalid event on line {number}",
              "Некорректное событие в строке {number}", "{number}행의 이벤트가 올바르지 않습니다"),
    "object": ("需要 JSON 对象", "JSON オブジェクトが必要です", "expected a JSON object",
               "Ожидается объект JSON", "JSON 객체가 필요합니다"),
    "state": ("状态目录必须在工作区内", "状態の保存先は作業ディレクトリ内に限定されます",
              "state path must stay in the workspace", "Каталог состояния должен быть внутри рабочей папки",
              "상태 경로는 작업 공간 안에 있어야 합니다"),
    "mixed": ("事件和显式计数只能选一种", "イベントと直接指定のトークン数は併用できません",
              "choose either events or explicit token counts", "Укажите события или счётчики по отдельности",
              "이벤트와 직접 입력한 토큰 수 중 하나만 선택하세요"),
    "many": ("最多十个查询", "検索は10件までです", "at most 10 queries", "Не более 10 запросов", "최대 10개까지 검색할 수 있습니다"),
    "unknown": ("未知规则编号", "不明なルール番号です", "unknown rule", "Неизвестный номер правила", "알 수 없는 규칙 번호입니다"),
}
_language = LANGUAGES.index("en")


def tr(message, **values):
    return TEXT[message][_language].format(**values)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def terms(text):
    """Index words in Latin, Cyrillic and Hangul, plus overlapping CJK bigrams."""
    for part in re.findall(r"[\u3040-\u30ff\u3400-\u9fff]+|[^\W_]+", text.casefold()):
        if len(part) < 2 or not "\u3040" <= part[0] <= "\u9fff":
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
        raise ValueError(tr("catalog_empty"))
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
            raise ValueError(tr("duplicate", key=key))
        while not lines[end - 1].strip():
            end -= 1
        indexed[key] = {"rule": key, "title": title, "lines": [start + 1, end],
                        "body": "\n".join(lines[start:end])}
    if not indexed:
        raise ValueError(tr("numbered"))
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
        raise ValueError(tr("count", field=field, minimum=minimum))
    return value


def measure(used=None, window=None, cached=None, compactions=None, tools=0, milestone=False):
    count(tools, "tools")
    if compactions is not None:
        count(compactions, "compactions")
    if type(milestone) is not bool:
        raise ValueError(tr("boolean"))
    if used is None and window is None and cached is None:
        band, pct, checkpoint = "unknown", None, None
    else:
        count(used, "input")
        count(window, "window", 1)
        if cached is not None and count(cached, "cached") > used:
            raise ValueError(tr("cache_high"))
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
            raise ValueError(tr("json", number=number)) from None
        if not isinstance(event, dict):
            raise ValueError(tr("event", number=number))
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
        raise ValueError(tr("object"))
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
            raise ValueError(tr("state"))
        path.mkdir(mode=0o700, exist_ok=True)
    name = digest(json.dumps([session, data["compactions"]]).encode())
    try:
        (markers / name).touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        return {}
    return {"systemMessage": tr("reminder", pct=stats["input_pct"])}


def parse_args():
    global _language
    language = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    language.add_argument("--lang", choices=LANGUAGES)
    selected, _ = language.parse_known_args()
    # Unflagged calls retain the original English CLI and Chinese sample files.
    _language = LANGUAGES.index(selected.lang or "en")
    suffix = "" if selected.lang in (None, "zh") else "." + selected.lang
    parser = argparse.ArgumentParser(description=tr("about"), allow_abbrev=False)
    parser.add_argument("--lang", choices=LANGUAGES, help=tr("lang"))
    parser.add_argument("--rules", type=Path, default=REFS / f"rules{suffix}.md")
    parser.add_argument("--catalog", type=Path, default=REFS / f"catalog{suffix}.md")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name):
        return commands.add_parser(name, description=tr(name), help=tr(name))

    status = command("status")
    for flag in ("input", "window", "cached", "compactions"):
        status.add_argument("--" + flag, type=int, help=tr(flag))
    status.add_argument("--events", type=Path, help=tr("events"))
    status.add_argument("--tools", type=int, default=0, help=tr("tools"))
    status.add_argument("--milestone", action="store_true", help=tr("milestone"))
    command("notify")
    command("find").add_argument("query")
    command("batch").add_argument("queries", nargs="+")
    command("rules").add_argument("ids", nargs="*")
    command("snapshot").add_argument("--config", type=Path)
    command("evidence").add_argument("id")
    command("verify")
    return parser.parse_args()


def run(args):
    op = args.command
    if op == "status":
        values = [args.input, args.window, args.cached, args.compactions]
        if args.events is None:
            return measure(*values, args.tools, args.milestone)
        if any(v is not None for v in values):
            raise ValueError(tr("mixed"))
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
            raise ValueError(tr("many"))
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
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        output = run(parse_args())
        sys.stdout.buffer.write((json.dumps(output, ensure_ascii=False) + "\n").encode())
        if output == {"valid": False}:
            sys.exit(1)
    except (KeyError, OSError, ValueError, OverflowError) as exc:
        message = tr("unknown") if isinstance(exc, KeyError) else str(exc)
        sys.exit(f"budget: {message}")
