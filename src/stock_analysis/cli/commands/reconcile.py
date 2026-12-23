"""`sa reconcile`: đối chiếu giá gốc và khối lượng giữa các nguồn dữ liệu (FR-023)."""

from datetime import datetime
from typing import Annotated

import typer

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    ErrorItem,
    JsonOption,
    SymbolsOption,
    parse_symbols,
    run_command,
)
from stock_analysis.pipeline.reconcile import ReconcileOutcome


def fill_result(result: CommandResult, outcome: ReconcileOutcome) -> None:
    """Đổi kết quả đối chiếu thành kết quả của lệnh.

    Có kết quả `FAIL` hoặc có lỗi nhưng vẫn có kết quả thì là `partial` (mã thoát 1); không có
    kết quả nào mà có lỗi thì là `failed` (mã thoát 3).
    """
    for item in outcome.results:
        result.items.append(
            {
                "symbol": item.symbol,
                "source_a": item.source_a,
                "source_b": item.source_b,
                "date_from": item.date_from,
                "date_to": item.date_to,
                "sessions": item.sessions,
                "compared": item.compared,
                "only_a": item.only_a,
                "only_b": item.only_b,
                "close_mismatch": item.close_mismatch,
                "volume_mismatch": item.volume_mismatch,
                "missing_rate": item.missing_rate,
                "mismatch_rate": item.mismatch_rate,
                "median_ratio": item.median_ratio,
                "verdict": item.verdict,
            }
        )
        result.lines.append(
            f"{item.symbol:<8} {item.source_a} so với {item.source_b}: {item.verdict} "
            f"(so {item.compared} ngày, thiếu {item.only_a}+{item.only_b}, "
            f"lệch giá {item.close_mismatch}, lệch khối lượng {item.volume_mismatch})"
        )
    for name, reason in outcome.errors.items():
        result.errors.append(ErrorItem(f"{name}: {reason}", step="reconcile"))
    result.lines.append(outcome.summary)
    result.lines.append(f"Báo cáo: {outcome.report_path}")
    if outcome.errors and not outcome.results:
        result.status = "failed"
    elif outcome.errors or outcome.failed:
        result.status = "partial"


def reconcile(
    symbols: SymbolsOption = "all",
    sources: Annotated[
        str | None,
        typer.Option(
            "--sources",
            help=bilingual(
                "Danh sách nguồn cách nhau bằng dấu phẩy; nguồn đầu là nguồn tham chiếu. "
                "Mặc định: nguồn chính và các nguồn dự phòng.",
                "Comma-separated source ids; the first is the reference. "
                "Default: the primary and the fallback sources.",
            ),
        ),
    ] = None,
    date_from: Annotated[
        datetime | None,
        typer.Option(
            "--from",
            formats=["%Y-%m-%d"],
            help=bilingual("Từ ngày.", "Start date (YYYY-MM-DD)."),
        ),
    ] = None,
    date_to: Annotated[
        datetime | None,
        typer.Option(
            "--to", formats=["%Y-%m-%d"], help=bilingual("Đến ngày.", "End date (YYYY-MM-DD).")
        ),
    ] = None,
    fetch: Annotated[
        bool,
        typer.Option(
            "--fetch",
            help=bilingual(
                "Nhờ mỗi nguồn lấy phiên gần nhất trước khi so (có gọi mạng). "
                "Không có tùy chọn này thì chỉ đọc kho thô.",
                "Ask each source for the latest session first (uses the network). "
                "Without this option only the raw store is read.",
            ),
        ),
    ] = False,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Đối chiếu giá gốc và khối lượng giữa các nguồn."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            changes: dict[str, object] = {}
            if sources is not None:
                names = [part.strip() for part in sources.split(",") if part.strip()]
                changes["sources"] = [context.data_source(name) for name in names]
            outcome = context.reconcile(
                symbols=parse_symbols(symbols),
                date_from=None if date_from is None else date_from.date(),
                date_to=None if date_to is None else date_to.date(),
                fetch=fetch,
                **changes,
            )
            fill_result(result, outcome)

    run_command("reconcile", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Đối chiếu giá gốc và khối lượng giữa các nguồn dữ liệu.",
            "Reconcile raw prices and volume between data sources.",
        )
    )(reconcile)
