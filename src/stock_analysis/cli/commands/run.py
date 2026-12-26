"""`sa run daily` và `sa run auto`."""

import threading
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

import typer

from stock_analysis.adapters.scheduler.loop import HEARTBEAT_FILE, install_stop_handlers, run_loop
from stock_analysis.cli.commands.analyze import fill_result, run_with_disclaimer
from stock_analysis.cli.commands.evaluate import evaluation_line, evaluation_summary
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    ErrorItem,
    JsonOption,
    SymbolsOption,
    parse_symbols,
)
from stock_analysis.core import run_context
from stock_analysis.core.errors import ConfigError
from stock_analysis.pipeline.auto import AutoResult, run_auto
from stock_analysis.pipeline.cycle import CycleResult, run_cycle
from stock_analysis.pipeline.daily import DailyResult, run_daily
from stock_analysis.pipeline.ingest import latest_session
from stock_analysis.pipeline.install_marker import record_first_install

commands = typer.Typer(
    help=bilingual(
        "Chạy đủ các bước: nạp, kiểm tra, điều chỉnh, phân tích.",
        "Run all the steps: ingest, check, adjust, analyze.",
    ),
    no_args_is_help=True,
)


def _add_forecasts(
    result: CommandResult, outcome: DailyResult, extras: dict[str, Any] | None = None
) -> None:
    """Thêm dự báo và tóm tắt chấm điểm. Chấm điểm lỗi chỉ là cảnh báo, không đổi trạng thái."""
    if outcome.analysis is not None:
        fill_result(result, outcome.analysis, problems=False)
    if outcome.evaluation is not None:
        if extras is not None:
            extras["evaluation"] = evaluation_summary(outcome.evaluation)
        result.warnings += outcome.evaluation.warnings
        result.lines.append(evaluation_line(outcome.evaluation))
    if outcome.evaluation_error is not None:
        result.warnings.append(
            f"Chấm điểm không chạy được, dự báo mới vẫn đã lưu: {outcome.evaluation_error}. "
            "Chạy `sa evaluate` để chấm lại."
        )
    for step in outcome.post_steps:
        if step.status == "failed":
            result.warnings.append(
                f"Bước phụ {step.name} lỗi, dự báo đã lưu vẫn còn nguyên: {step.message}"
            )


def fill_daily(
    result: CommandResult, outcome: DailyResult, extras: dict[str, Any] | None = None
) -> None:
    """Kết quả của một phiên chạy tay: mã chưa xong và nguồn chưa có file đều là lỗi."""
    _add_forecasts(result, outcome, extras)
    result.status = "failed" if outcome.status == "waiting" else outcome.status
    day = outcome.session.isoformat()
    for symbol, reason in outcome.missing.items():
        message = f"{symbol}: {reason}"
        result.errors.append(ErrorItem(message, symbol=symbol, date=day, step="daily"))
    if not outcome.missing and result.status == "failed":
        result.errors.append(ErrorItem(outcome.message, date=day, step="daily"))


@commands.command(
    help=bilingual("Chạy đủ các bước cho một phiên.", "Run all the steps for one session.")
)
def daily(
    date_: Annotated[
        datetime | None,
        typer.Option(
            "--date",
            formats=["%Y-%m-%d"],
            help=bilingual(
                "Phiên cần chạy, mặc định gần nhất.", "Session to run, defaults to the latest."
            ),
        ),
    ] = None,
    symbols: SymbolsOption = "all",
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Chạy đủ các bước cho một phiên."""
    extras: dict[str, Any] = {}

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            calendar = context.calendar
            session = (
                latest_session(context.clock, calendar, context.config)
                if date_ is None
                else date_.date()
            )
            if not calendar.is_trading_day(session):
                raise ConfigError(f"Ngày {session} không phải ngày giao dịch")
            context.repository.migrate()
            with context.run_lock().hold():
                outcome = run_daily(
                    context.champion(session).analysis_setup(),
                    challengers=context.challengers(),
                    extra_data=context.extra_data,
                    source=context.data_source(),
                    fallbacks=context.fallback_sources(),
                    repository=context.repository,
                    sources=context.action_sources(),
                    calendar=calendar,
                    clock=context.clock,
                    reports_dir=context.reports_dir,
                    session=session,
                    symbols=parse_symbols(symbols),
                    post_steps=context.post_steps(),
                )
            fill_daily(result, outcome, extras)
            result.lines.append(f"Phiên {session}: {outcome.status}")

    run_with_disclaimer("run_daily", as_json=as_json, action=action, extras=extras)


@commands.command(
    help=bilingual(
        "Tự xét có việc cần làm không rồi chạy. Dành cho bộ lập lịch.",
        "Decide by itself whether there is work to do, then run it. Meant for the scheduler.",
    )
)
def auto(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Tự xét có việc cần làm không rồi chạy. Dành cho bộ lập lịch."""
    extras: dict[str, Any] = {}

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            outcome = run_auto(
                context.champion_setups(),
                config=context.config,
                challengers=context.challengers(),
                extra_data=context.extra_data,
                source=context.data_source(),
                fallbacks=context.fallback_sources(),
                repository=context.repository,
                sources=context.action_sources(),
                calendar=context.calendar,
                clock=context.clock,
                lock=context.run_lock(),
                reports_dir=context.reports_dir,
                post_steps=context.post_steps(),
            )
            result.items.append(
                {
                    "action": outcome.action,
                    "session": outcome.session.isoformat(),
                    "symbols": list(outcome.symbols),
                    "reason": outcome.reason,
                }
            )
            if outcome.daily is not None:
                _add_forecasts(result, outcome.daily, extras)
            result.status = outcome.status
            result.lines.append(outcome.reason)
            if outcome.status != "ok":
                result.errors.append(
                    ErrorItem(outcome.reason, date=outcome.session.isoformat(), step="daily")
                )

    run_with_disclaimer("run_auto", as_json=as_json, action=action, extras=extras)


def run_loop_cycle(config: Path | None) -> CycleResult:
    """Một chu kỳ của vòng lặp. Mở lại ứng dụng nên đọc lại cấu hình mới nhất.

    Mỗi chu kỳ có `run_id` riêng, vì `pipeline_runs` ghi đè dòng cùng `(run_id, step, symbol)`.
    Chu kỳ đầu ghi dòng `schedule_install` nếu chưa có: trên Linux không có `sa schedule install`,
    mà thiếu mốc này thì `sa health` không thấy phiên nào bị lỡ (SC-006).
    """
    run_id = run_context.start_run()
    with open_app(config) as context:
        context.repository.migrate()
        record_first_install(
            context.repository,
            context.clock,
            run_id=run_id,
            message="Chu kỳ đầu tiên của `sa run loop`",
        )

        def auto() -> AutoResult:
            return run_auto(
                context.champion_setups(),
                config=context.config,
                challengers=context.challengers(),
                extra_data=context.extra_data,
                source=context.data_source(),
                fallbacks=context.fallback_sources(),
                repository=context.repository,
                sources=context.action_sources(),
                calendar=context.calendar,
                clock=context.clock,
                lock=context.run_lock(),
                reports_dir=context.reports_dir,
                post_steps=context.post_steps(),
            )

        result = run_cycle(
            auto=auto,
            monitor=lambda: context.monitor(trigger="auto"),
            backup=lambda: context.backup(trigger="auto"),
            notify=context.notify,
            repository=context.repository,
            clock=context.clock,
            policy=context.config.backup,
            retry_minutes=context.config.schedule.retry_minutes,
        )
    result.run_id = run_id
    return result


def _cycle_item(cycle: CycleResult) -> dict[str, Any]:
    auto, monitor, backup = cycle.auto, cycle.monitor, cycle.backup
    return {
        "kind": "cycle",
        "run_id": cycle.run_id,
        "auto": None
        if auto is None
        else {
            "action": auto.action,
            "session": auto.session.isoformat(),
            "symbols": list(auto.symbols),
            "reason": auto.reason,
            "status": auto.status,
        },
        "monitor": None if monitor is None else {"summary": monitor.summary},
        "backup": None
        if backup is None
        else {"snapshot_id": backup.snapshot_id, "files": backup.files},
        "notify": None if cycle.notify is None else {"summary": cycle.notify.summary},
        "failures": cycle.failures,
    }


@commands.command(
    help=bilingual(
        "Vòng lặp cho máy chủ: mỗi chu kỳ chạy `auto`, `monitor`, rồi sao lưu nếu đến hạn. "
        "Dừng gọn bằng SIGTERM (sau chu kỳ đang chạy). Một chu kỳ lỗi chỉ được ghi log.",
        "Loop for servers: each cycle runs `auto`, `monitor`, then a backup when due. "
        "Stops cleanly on SIGTERM (after the running cycle). A failed cycle is only logged.",
    )
)
def loop(
    once: Annotated[
        bool,
        typer.Option(
            "--once",
            help=bilingual(
                "Chạy đúng một chu kỳ rồi thoát, không chờ.",
                "Run exactly one cycle, then exit without waiting.",
            ),
        ),
    ] = False,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Vòng lặp cho máy chủ: mỗi chu kỳ chạy `auto`, `monitor`, rồi sao lưu nếu đến hạn.

    Dừng gọn bằng SIGTERM (sau chu kỳ đang chạy). Một chu kỳ lỗi chỉ được ghi log.
    """
    extras: dict[str, Any] = {}

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            heartbeat = context.base_dir / context.config.storage.artifacts_dir / HEARTBEAT_FILE
            now = context.clock.now
        stop = threading.Event()
        latest: deque[CycleResult] = deque(maxlen=1)

        def one_cycle() -> float:
            outcome = run_loop_cycle(config)
            latest.append(outcome)
            return outcome.retry_minutes * 60.0

        restore = None if once else install_stop_handlers(stop)
        try:
            report = run_loop(
                one_cycle, heartbeat=heartbeat, now=now, sleep=stop.wait, stop=stop, once=once
            )
        finally:
            if restore is not None:
                restore()
        result.lines.append(f"Đã chạy {report.cycles} chu kỳ, {report.failures} chu kỳ lỗi")
        if report.last_error is not None:
            result.status = "failed"
            result.errors.append(ErrorItem(report.last_error, step="loop"))
        for cycle in latest:
            result.items.append(_cycle_item(cycle))
            if cycle.auto is not None and cycle.auto.daily is not None:
                _add_forecasts(result, cycle.auto.daily, extras)
            if cycle.notify is not None and cycle.notify.channels:
                # Kênh lỗi chỉ là cảnh báo: việc chính của chu kỳ vẫn xong.
                target = result.lines if cycle.notify.ok else result.warnings
                target.append(f"Thông báo đẩy: {cycle.notify.summary}")
            for name, message in cycle.failures.items():
                result.errors.append(ErrorItem(message, step=name))
            if cycle.failures and result.status == "ok":
                result.status = "partial"
            if cycle.auto is not None and result.status == "ok":
                result.status = cycle.auto.status

    run_with_disclaimer("run_loop", as_json=as_json, action=action, extras=extras)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="run")
