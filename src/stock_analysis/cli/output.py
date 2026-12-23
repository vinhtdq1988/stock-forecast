"""Kết quả của một lệnh: in cho người hoặc cho máy (`--json`), và mã thoát.

Mã thoát theo `contracts/cli.md`: 0 thành công, 1 thành công một phần, 2 sai cấu hình hoặc
tham số, 3 thất bại.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Annotated, Any, Literal

import typer

from stock_analysis.cli.help_text import bilingual
from stock_analysis.core import run_context
from stock_analysis.core.errors import ConfigError, StockAnalysisError

EXIT_OK = 0
EXIT_PARTIAL = 1
EXIT_USAGE = 2
EXIT_FAILED = 3

SymbolsOption = Annotated[
    str,
    typer.Option(
        "--symbols",
        help=bilingual(
            "Danh sách mã cách nhau bằng dấu phẩy, hoặc all.",
            "Comma-separated symbols, or all.",
        ),
    ),
]
ConfigOption = Annotated[
    Path | None,
    typer.Option(
        "--config",
        help=bilingual(
            "File cấu hình ghi đè config/default.yaml.",
            "Config file that overrides config/default.yaml.",
        ),
    ),
]
JsonOption = Annotated[
    bool,
    typer.Option(
        "--json", help=bilingual("In kết quả cho máy đọc.", "Print machine-readable output.")
    ),
]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ErrorItem:
    """Một lỗi hiển thị cho người dùng, kèm mã, ngày và bước nếu có."""

    message: str
    symbol: str | None = None
    date: str | None = None
    step: str | None = None


@dataclass
class CommandResult:
    """Lệnh ghi vào đây: `items` cho máy đọc, `lines` cho người đọc."""

    run_id: str
    status: Literal["ok", "partial", "failed"] = "ok"
    items: list[dict[str, Any]] = field(default_factory=list)
    errors: list[ErrorItem] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    # Cảnh báo không đổi trạng thái; khi `--json` chỉ có khóa `warnings` nếu danh sách không rỗng.
    warnings: list[str] = field(default_factory=list)

    def fail(self, error: Exception, step: str) -> None:
        self.status = "failed"
        if isinstance(error, StockAnalysisError):
            day = None if error.date is None else error.date.isoformat()
            self.errors.append(ErrorItem(str(error), error.symbol, day, error.step or step))
        else:
            self.errors.append(ErrorItem(f"{type(error).__name__}: {error}", step=step))


def parse_symbols(value: str) -> list[str] | None:
    """`--symbols`: danh sách cách nhau bằng dấu phẩy, hoặc `all` (trả `None`)."""
    if value.strip().lower() == "all":
        return None
    return [part.strip().upper() for part in value.split(",") if part.strip()]


def _exit_code(result: CommandResult) -> int:
    return {"ok": EXIT_OK, "partial": EXIT_PARTIAL, "failed": EXIT_FAILED}[result.status]


def _emit(result: CommandResult, *, as_json: bool) -> None:
    if as_json:
        payload = {
            "run_id": result.run_id,
            "status": result.status,
            "items": result.items,
            "errors": [asdict(error) for error in result.errors],
        }
        if result.warnings:
            payload["warnings"] = result.warnings
        typer.echo(json.dumps(payload, ensure_ascii=False, default=str))
        return
    for line in result.lines:
        typer.echo(line)
    for warning in result.warnings:
        typer.echo(f"Cảnh báo: {warning}", err=True)
    for error in result.errors:
        typer.echo(f"Lỗi: {error.message}", err=True)
    typer.echo(f"run_id: {result.run_id}")


def run_command(step: str, *, as_json: bool, action: Callable[[CommandResult], None]) -> None:
    """Chạy `action` như một lần chạy mới, in kết quả và thoát với mã tương ứng."""
    result = CommandResult(run_id=run_context.start_run())
    with run_context.scope(step=step):
        try:
            action(result)
            code = _exit_code(result)
        except ConfigError as error:
            result.fail(error, step)
            code = EXIT_USAGE
        except Exception as error:  # ranh giới của chương trình: báo lỗi và trả mã 3
            result.fail(error, step)
            code = EXIT_FAILED
    _emit(result, as_json=as_json)
    raise typer.Exit(code)
