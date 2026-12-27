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


# Keep translations local so an exported skill runs without a shared package.
# Tuple order follows TRANSLATIONS. English is the fallback.
LANGUAGES = ("zh", "ja", "en", "ru", "ko")
TRANSLATIONS = tuple(code for code in LANGUAGES if code != "en")

# One English line per operation is shared by the command list and its help.
OPERATIONS = {
    "start": "enable collection for this session",
    "stop": "stop collection and retain history",
    "status": "check whether collection is enabled",
    "list": "list card IDs, revisions and review states",
    "capture": "read a sample as JSON from stdin while collection is on",
    "single": "read one sample as JSON from stdin without enabling collection",
    "show": "show a card and its current revision",
    "correct": "read a correction as JSON from stdin and reset approval",
    "exclude": "exclude a card from future exports",
    "confirm": "approve a reviewed revision for one purpose",
    "export": "write approved samples for one purpose to stdout as JSONL",
}

MESSAGES = {
    __doc__: (
        "仅在用户同意后收集意图，记录保存在本地，可逐版审核并导出 JSONL。",
        "同意を得た意図のみをローカルに記録し、版ごとに確認して JSONL で出力します。",
        "Локальные записи о намерениях с согласия пользователя. Проверка каждой версии и экспорт в JSONL.",
        "사용자 동의를 받아 의도를 로컬에 기록하고 버전별로 검토한 뒤 JSONL로 내보냅니다.",
    ),
    "language for help and errors": (
        "帮助和错误提示的语言", "ヘルプとエラーの表示言語",
        "язык справки и сообщений об ошибках", "도움말 및 오류 메시지 언어",
    ),
    "unique, non-secret chat identifier": (
        "当前会话的唯一标识，请勿使用密钥", "会話を一意に識別する機密性のない ID",
        "уникальный идентификатор чата без секретных данных", "비밀 정보가 아닌 고유한 대화 ID",
    ),
    "card ID from list": (
        "list 返回的条目 ID", "list に表示される記録の ID",
        "идентификатор записи из list", "list에 표시된 항목 ID",
    ),
    "revision reviewed with show": (
        "用 show 核对过的版本号", "show で確認した版番号",
        "номер версии, проверенной через show", "show로 검토한 버전 번호",
    ),
    "keep locally (default), train or evaluate": (
        "仅收藏（默认）、训练或评测", "ローカル保存のみ（既定）、学習、評価のいずれか",
        "локальное хранение (по умолчанию), обучение или оценка", "로컬 보관만(기본값), 학습 또는 평가",
    ),
    "approved use for the export": (
        "已获批准的导出用途", "承認済みの出力用途",
        "одобренная цель экспорта", "승인된 내보내기 용도",
    ),
    OPERATIONS["start"]: (
        "开启本会话的收集", "この会話で収集を開始する",
        "включить сбор в этом чате", "현재 대화에서 수집 시작",
    ),
    OPERATIONS["stop"]: (
        "停止收集并保留历史", "収集を停止し、履歴を残す",
        "остановить сбор и сохранить историю", "수집을 중지하고 기록 유지",
    ),
    OPERATIONS["status"]: (
        "检查本会话是否开启收集", "収集が有効か確認する",
        "проверить, включён ли сбор", "수집 활성화 여부 확인",
    ),
    OPERATIONS["list"]: (
        "列出条目 ID、版本和审核状态", "記録の ID、版番号、確認状況を一覧表示する",
        "показать идентификаторы, версии и статусы проверки", "항목 ID, 버전 및 검토 상태 나열",
    ),
    OPERATIONS["capture"]: (
        "开启收集后从标准输入读取一条 JSON 样本", "収集中に標準入力から JSON 形式のサンプルを 1 件読み込む",
        "при включённом сборе прочитать один пример JSON из стандартного ввода",
        "수집 중에 표준 입력에서 JSON 예시 한 건 읽기",
    ),
    OPERATIONS["single"]: (
        "从标准输入读取单条 JSON 样本，保持收集开关不变",
        "収集設定を変えずに標準入力から JSON 形式のサンプルを 1 件読み込む",
        "прочитать один пример JSON из стандартного ввода без изменения настроек сбора",
        "수집 설정을 바꾸지 않고 표준 입력에서 JSON 예시 한 건 읽기",
    ),
    OPERATIONS["show"]: (
        "查看条目和当前版本号", "記録と現在の版番号を表示する",
        "показать запись и номер текущей версии", "항목과 현재 버전 번호 표시",
    ),
    OPERATIONS["correct"]: (
        "从标准输入读取 JSON 更正内容，重置审批", "標準入力から JSON 形式の修正を読み込み、承認を解除する",
        "прочитать исправление JSON из стандартного ввода и сбросить одобрение",
        "표준 입력에서 JSON 수정 내용을 읽고 승인 초기화",
    ),
    OPERATIONS["exclude"]: (
        "将条目排除在后续导出之外", "今後の出力から記録を除外する",
        "исключить запись из последующих выгрузок", "이후 내보내기에서 항목 제외",
    ),
    OPERATIONS["confirm"]: (
        "为核对过的版本确认一个用途", "確認した版を指定した用途に限って承認する",
        "одобрить проверенную версию для одной цели", "검토한 버전을 한 가지 용도로 승인",
    ),
    OPERATIONS["export"]: (
        "将指定用途的已确认样本以 JSONL 格式写入标准输出",
        "指定した用途で承認済みのサンプルを JSONL 形式で標準出力に書き出す",
        "вывести в формате JSONL примеры, одобренные для указанной цели",
        "지정한 용도로 승인된 예시를 JSONL 형식으로 표준 출력에 쓰기",
    ),
    "redirected data path": (
        "数据路径存在链接或重定向", "データのパスが別の場所に転送されています",
        "путь к данным перенаправлен", "데이터 경로가 다른 위치로 연결됩니다",
    ),
    "invalid data path": (
        "数据路径无效", "データのパスが無効です",
        "недопустимый путь к данным", "잘못된 데이터 경로입니다",
    ),
    "invalid session": (
        "会话标识无效", "会話 ID が無効です",
        "неверный идентификатор чата", "잘못된 대화 ID입니다",
    ),
    "expected a directory": (
        "此处应为目录", "ディレクトリを指定してください",
        "ожидался каталог", "디렉터리가 필요합니다",
    ),
    "invalid id": (
        "条目 ID 无效", "記録の ID が無効です",
        "неверный идентификатор записи", "잘못된 항목 ID입니다",
    ),
    "unknown card": (
        "找不到该条目", "記録が見つかりません",
        "запись не найдена", "항목을 찾을 수 없습니다",
    ),
    "invalid record": (
        "记录格式无效", "記録の形式が無効です",
        "неверный формат записи", "잘못된 기록 형식입니다",
    ),
    "modified record": (
        "记录已被修改，校验失败", "記録が変更されたため検証に失敗しました",
        "запись изменена, проверка не пройдена", "기록이 변경되어 검증에 실패했습니다",
    ),
    "wrong revision": (
        "记录版本不匹配", "記録の版番号が一致しません",
        "версия записи не совпадает", "기록 버전이 일치하지 않습니다",
    ),
    "input exceeds 64 KiB": (
        "输入超过 64 KiB", "入力が 64 KiB を超えています",
        "объём ввода превышает 64 КиБ", "입력이 64 KiB를 초과합니다",
    ),
    "unexpected fields": (
        "输入的字段不符合要求", "入力フィールドが正しくありません",
        "недопустимые поля во входных данных", "허용되지 않은 필드가 있습니다",
    ),
    "expected string fields": (
        "字段值必须为字符串", "フィールドの値は文字列で指定してください",
        "значения полей должны быть строками", "필드 값은 문자열이어야 합니다",
    ),
    "missing intent": (
        "缺少意图字段 intent", "意図を示す intent がありません",
        "отсутствует поле intent", "의도 필드 intent가 없습니다",
    ),
    "missing text": (
        "缺少原话字段 text", "原文を示す text がありません",
        "отсутствует поле text", "원문 필드 text가 없습니다",
    ),
    "collection is off": (
        "本会话未开启收集", "この会話では収集が無効です",
        "сбор в этом чате отключён", "현재 대화에서 수집이 비활성화되어 있습니다",
    ),
    "stale review, show the card again": (
        "版本已变化，请用 show 重新核对", "版が変わりました。show で記録を再確認してください",
        "версия изменилась, проверьте запись заново с помощью show",
        "버전이 변경되었습니다. show로 항목을 다시 검토하세요",
    ),
    "correct the excluded card before review": (
        "请先用 correct 更正已排除的条目，再重新审核",
        "除外した記録は correct で修正してから再確認してください",
        "перед проверкой исправьте исключённую запись через correct",
        "제외된 항목은 correct로 수정한 뒤 다시 검토하세요",
    ),
    "cannot read or write local data, check UTF-8 JSON and storage": (
        "无法读写本地数据，请检查 JSON 格式、UTF-8 编码和存储状态",
        "ローカルデータを読み書きできません。UTF-8 の JSON と保存先を確認してください",
        "ошибка чтения или записи, проверьте JSON в UTF-8 и хранилище",
        "로컬 데이터를 읽거나 쓸 수 없습니다. UTF-8 JSON과 저장소를 확인하세요",
    ),
}


def translator(language):
    if language == "en":
        return lambda message: message
    column = TRANSLATIONS.index(language)

    def translate(message):
        variants = MESSAGES.get(message)
        return variants[column] if variants else message

    return translate


def main():
    # Resolve the language before argparse displays either level of --help.
    probe = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    probe.add_argument("--lang", choices=LANGUAGES, default="en")
    language = probe.parse_known_args()[0].lang
    tr = translator(language)
    parser = argparse.ArgumentParser(description=tr(__doc__))
    parser.add_argument("--lang", choices=LANGUAGES, default="en",
                        help=tr("language for help and errors"))
    parser.add_argument("--session", required=True, help=tr("unique, non-secret chat identifier"))
    commands = parser.add_subparsers(dest="command", required=True)
    for op, description in OPERATIONS.items():
        summary = tr(description)
        sub = commands.add_parser(op, help=summary, description=summary)
        if op in ("show", "correct", "exclude", "confirm"):
            sub.add_argument("id", help=tr("card ID from list"))
        if op == "confirm":
            sub.add_argument("--revision", type=int, required=True, help=tr("revision reviewed with show"))
            sub.add_argument("--purpose", choices=("keep", "train", "eval"), default="keep",
                             help=tr("keep locally (default), train or evaluate"))
        if op == "export":
            sub.add_argument("purpose", choices=("train", "eval"), help=tr("approved use for the export"))
    try:
        for row in run(parser.parse_args()):
            sys.stdout.buffer.write(encode(row) + b"\n")
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError, KeyError):
        parser.error(tr("cannot read or write local data, check UTF-8 JSON and storage"))
    except ValueError as exc:
        parser.error(tr(str(exc)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
