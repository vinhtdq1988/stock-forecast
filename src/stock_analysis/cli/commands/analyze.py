"""`sa analyze`: tạo và lưu tín hiệu, dự báo cho một ngày."""

import contextlib
import io
import json
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Annotated, Any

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
from stock_analysis.pipeline.analyze import AnalyzeResult, run_analyze
from stock_analysis.reporting import disclaimer
from stock_analysis.reporting.forecast_view import forecast_item, forecast_lines


def run_with_disclaimer(
    step: str,
    *,
    as_json: bool,
    action: Callable[[CommandResult], None],
    extras: Mapping[str, Any] | None = None,
) -> None:
    """Như `run_command`, nhưng kèm tuyên bố miễn trừ song ngữ ở đầu ra (có dự báo).

    Với `--json` tuyên bố nằm ở trường `disclaimer`; ngược lại là hai dòng cuối màn hình.
    `extras` là các khóa thêm vào khung JSON; `action` điền vào đó trong lúc chạy.
    """
    captured = io.StringIO()
    try:
        with contextlib.redirect_stdout(captured):
            run_command(step, as_json=as_json, action=action)
    finally:
        text = captured.getvalue()
        if as_json:
            payload = {**json.loads(text), **(extras or {})}
            typer.echo(json.dumps(disclaimer.add_to_json(payload), ensure_ascii=False))
        else:
            typer.echo(disclaimer.add_to_console(text), nl=False)


def fill_result(result: CommandResult, report: AnalyzeResult, *, problems: bool = True) -> None:
    """Đổi kết quả phân tích thành kết quả của lệnh.

    `problems=False` khi nơi gọi tự báo mã chưa xong (lệnh `sa run`).
    """
    result.status = report.status
    result.warnings += report.warnings
    for item in report.symbols:
        by_id = {signal.signal_id or "": signal for signal in item.signals}
        for forecast in item.forecasts:
            explanation = item.explanations.get(forecast.forecast_id or "")
            result.items.append(forecast_item(forecast, by_id, explanation))
            result.lines += forecast_lines(
                forecast,
                by_id,
                None if explanation is None else explanation[report.language],
                report.language,
            )
        if item.error is not None and problems:
            result.errors.append(
                ErrorItem(f"{item.symbol}: {item.error}", symbol=item.symbol, step="analyze")
            )
        elif item.skip_reasons or item.blocked_reasons:
            if item.skip_reasons:
                reasons = "; ".join(item.skip_reasons)
                message = f"{item.symbol}: bỏ qua: {reasons}"
            else:
                reasons = "; ".join(item.blocked_reasons)
                message = f"{item.symbol}: bị cổng chất lượng chặn: {reasons}"
            if problems:
                result.errors.append(
                    ErrorItem(
                        message, symbol=item.symbol, date=report.as_of.isoformat(), step="analyze"
                    )
                )
            result.lines.append(message)
        for name, text in item.analyzer_errors.items():
            message = f"{item.symbol}: phương pháp {name} lỗi: {text}"
            result.errors.append(
                ErrorItem(
                    message, symbol=item.symbol, date=report.as_of.isoformat(), step="analyze"
                )
            )
            result.lines.append(message)
        for name, text in item.analyzer_skips.items():
            result.lines.append(f"{item.symbol}: phương pháp {name} chưa chạy: {text}")


def _names(value: str | None) -> list[str] | None:
    if value is None:
        return None
    return [part.strip() for part in value.split(",") if part.strip()]


def analyze(
    symbols: SymbolsOption = "all",
    date_: Annotated[
        datetime | None,
        typer.Option(
            "--date",
            formats=["%Y-%m-%d"],
            help=bilingual(
                "Ngày phân tích, mặc định phiên gần nhất.",
                "Analysis date, defaults to the latest session.",
            ),
        ),
    ] = None,
    horizons: Annotated[
        str | None,
        typer.Option(
            "--horizons",
            help=bilingual(
                "Các khung cách nhau bằng dấu phẩy, ví dụ h5,h20.",
                "Comma-separated horizons, for example h5,h20.",
            ),
        ),
    ] = None,
    analyzers: Annotated[
        str | None,
        typer.Option(
            "--analyzers",
            help=bilingual(
                "Chỉ dùng các phương pháp này; mô hình khác nên không thay dự báo chính.",
                "Use only these analyzers; the model differs, so the main forecast is not "
                "replaced.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Tạo và lưu tín hiệu, dự báo của một ngày."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            as_of = None if date_ is None else date_.date()
            chosen = _names(analyzers)
            # `--analyzers` chọn trong cấu hình gốc; không có thì dùng champion của ngày phân tích.
            source = context if chosen is not None else context.champion(as_of)
            report = run_analyze(
                source.analysis_setup(chosen),
                repository=context.repository,
                calendar=context.calendar,
                clock=context.clock,
                manual=context.manual_actions(),
                symbols=parse_symbols(symbols),
                as_of=as_of,
                horizons=_names(horizons),
            )
            fill_result(result, report)

    run_with_disclaimer("analyze", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Tạo và lưu tín hiệu, dự báo của một ngày.",
            "Create and store the signals and forecasts of one day.",
        )
    )(analyze)
