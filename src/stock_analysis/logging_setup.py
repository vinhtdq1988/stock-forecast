"""Nhật ký của chương trình (F0.05).

- File `stock_analysis.jsonl`: mỗi dòng một bản ghi JSON, xoay vòng theo kích thước.
- Màn hình (stderr, để stdout dành cho kết quả `--json`): dạng dễ đọc.
- Cả hai nơi đều che chuỗi giống mật khẩu, khóa API hoặc token.

Module khác chỉ cần `logging.getLogger(__name__)`.
"""

import json
import logging
import re
import sys
from collections.abc import Callable
from datetime import datetime
from logging.handlers import RotatingFileHandler
from typing import Any, TextIO
from zoneinfo import ZoneInfo

from stock_analysis.config.schema import LoggingConfig
from stock_analysis.core import run_context

LOGGER_NAME = "stock_analysis"
LOG_FILE = "stock_analysis.jsonl"
MASK = "***"

_SECRET_NAME = r"token|secret|password|passwd|stock_pass|api[_-]?key|authorization"
_SECRETS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            rf"((?:{_SECRET_NAME})[\"']?\s*[:=]\s*[\"']?(?:Bearer\s+)?)[^\s\"',;]+",
            re.IGNORECASE,
        ),
        rf"\1{MASK}",
    ),
    (re.compile(r"(\bBearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE), rf"\1{MASK}"),
    # Token bot Telegram, kể cả trong địa chỉ `/bot<token>/` và khi dấu hai chấm bị mã hóa.
    (re.compile(r"(?<!\d)\d{6,}(?::|%3A)[A-Za-z0-9_-]{30,}", re.IGNORECASE), MASK),
    # Mật khẩu trong địa chỉ dạng `smtp://người-dùng:mật-khẩu@máy-chủ`.
    (re.compile(r"(://[^\s/:@]*:)[^\s/@]+(?=@)"), rf"\1{MASK}"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}"), MASK),
)
MIN_SECRET_LENGTH = 4
_SECRET_VALUES: set[str] = set()
# Thuộc tính có sẵn của một bản ghi; phần còn lại là trường do `extra=` thêm vào.
_STANDARD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


def register_secret_value(value: str) -> None:
    """Đăng ký một **giá trị** bí mật (ví dụ mật khẩu SSH) để bị che ở mọi nơi nó xuất hiện,
    kể cả giữa một câu lỗi không có từ khóa. Giá trị quá ngắn bị bỏ qua để không che nhầm chữ
    thường."""
    if len(value) >= MIN_SECRET_LENGTH:
        _SECRET_VALUES.add(value)


def clear_secret_values() -> None:
    """Quên mọi giá trị đã đăng ký (dùng trong test)."""
    _SECRET_VALUES.clear()


def mask(text: str) -> str:
    """Thay mọi chuỗi giống bí mật, và mọi giá trị đã đăng ký, bằng `***`."""
    for value in sorted(_SECRET_VALUES, key=len, reverse=True):
        text = text.replace(value, MASK)
    for pattern, replacement in _SECRETS:
        text = pattern.sub(replacement, text)
    return text


def _masked(value: Any) -> Any:
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {
            key: MASK if re.search(_SECRET_NAME, str(key), re.IGNORECASE) else _masked(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple):
        return [_masked(item) for item in value]
    if value is None or isinstance(value, bool | int | float):
        return value
    return mask(str(value))


class JsonFormatter(logging.Formatter):
    """Ghi nhật ký dạng JSON, mỗi dòng một bản ghi kèm `run_id`, bước và mã."""

    def __init__(self, timezone: ZoneInfo) -> None:
        super().__init__()
        self._timezone = timezone

    def format(self, record: logging.LogRecord) -> str:
        context = run_context.current()
        line: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, self._timezone).isoformat(),
            "level": record.levelname,
            "run_id": context.run_id,
            "step": context.step,
            "symbol": context.symbol,
            "event": None,
            "msg": mask(record.getMessage()),
        }
        for name, value in vars(record).items():
            if name not in _STANDARD:
                line[name] = _masked(value)
        if record.exc_info:
            line["exception"] = mask(self.formatException(record.exc_info))
        return json.dumps(line, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    """Ghi nhật ký dạng chữ dễ đọc cho màn hình."""

    def format(self, record: logging.LogRecord) -> str:
        context = run_context.current()
        where = " ".join(part for part in (context.step, context.symbol) if part)
        prefix = f"[{where}] " if where else ""
        text = f"{record.levelname} {prefix}{record.getMessage()}"
        if record.exc_info:
            text = f"{text}\n{self.formatException(record.exc_info)}"
        return mask(text)


def setup_logging(
    config: LoggingConfig, *, timezone: str, stream: TextIO | None = None
) -> Callable[[], None]:
    """Bật nhật ký theo cấu hình. Trả về hàm đóng file và gỡ các handler vừa thêm."""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    config.dir.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        config.dir / LOG_FILE,
        maxBytes=config.max_bytes,
        backupCount=config.backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(JsonFormatter(ZoneInfo(timezone)))
    screen_handler = logging.StreamHandler(sys.stderr if stream is None else stream)
    screen_handler.setFormatter(TextFormatter())

    handlers: tuple[logging.Handler, ...] = (file_handler, screen_handler)
    for handler in handlers:
        logger.addHandler(handler)
    logger.setLevel(config.level)
    logger.propagate = False

    def close() -> None:
        for handler in handlers:
            if handler in logger.handlers:
                logger.removeHandler(handler)
                handler.close()
        if not logger.handlers:
            logger.setLevel(logging.NOTSET)
            logger.propagate = True

    return close
