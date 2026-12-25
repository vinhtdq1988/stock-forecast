"""`sa report`: in báo cáo hằng ngày đã lưu, báo cáo của một lần backtest, hoặc lập báo cáo tuần và
gói xem xét tháng."""

from datetime import date, datetime
from typing import Annotated, Any

import typer

from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import LANGUAGES, Language
from stock_analysis.pipeline.report import DAILY_DIR, run_review, run_weekly
from stock_analysis.reporting.daily_report import Format, build_daily_report, render_daily
from stock_analysis.reporting.locales import load_locales

TYPES = ("daily", "backtest", "weekly", "review")
PERIODIC = ("weekly", "review")
FORMATS: tuple[Format, ...] = ("md", "html")


def _choice[T: str](name: str, value: str, valid: tuple[T, ...]) -> T:
    """`value` nếu hợp lệ (đã thu hẹp về kiểu của `valid`), ngược lại báo các giá trị đúng."""
    for item in valid:
        if item == value:
            return item
    raise ConfigError(f"{name} “{value}” không hợp lệ. Các giá trị hợp lệ: {', '.join(valid)}")


def _backtest(context: AppContext, run_id: str, result: CommandResult) -> None:
    run = context.repository.get_backtest_run(run_id)
    if run is None:
        raise ConfigError(f"Không có lần backtest nào có mã “{run_id}”")
    text = context.artifact_store().load_report(run_id)
    if text is None:
        raise ConfigError(f"Lần backtest {run_id} không có báo cáo (trạng thái {run.status})")
    result.items.append(
        {"run_id": run_id, "experiment_id": run.experiment_id, "metrics": run.metrics}
    )
    result.lines.append(text.rstrip("\n"))


def _latest_session(context: AppContext) -> date:
    days = [item.as_of_date for item in context.repository.load_forecasts()]
    if not days:
        raise ConfigError("Chưa có dự báo nào để lập báo cáo. Chạy `sa run daily` trước.")
    return max(days)


def _daily(
    context: AppContext,
    result: CommandResult,
    *,
    day: date | None,
    fmt: Format,
    lang: Language,
) -> None:
    """Báo cáo của `day` (mặc định: phiên mới nhất có dự báo).

    Báo cáo bước `report` đã ghi thì in nguyên văn (kèm hình); chưa có thì dựng ngay từ cơ sở dữ
    liệu, không có biểu đồ. Cả hai đều đã có tuyên bố miễn trừ song ngữ.
    """
    session = day or _latest_session(context)
    stored = context.reports_dir / DAILY_DIR / session.isoformat() / lang / f"report.{fmt}"
    if stored.is_file():
        text, source = stored.read_text(encoding="utf-8"), "stored"
    else:
        data = build_daily_report(
            repository=context.repository,
            config=context.config,
            session=session,
            generated_at=context.clock.now(),
        )
        text, source = render_daily(data, lang=lang, fmt=fmt, locales=load_locales()), "rendered"
    result.items.append(
        {
            "type": "daily",
            "date": session.isoformat(),
            "lang": lang,
            "format": fmt,
            "source": source,
        }
    )
    result.lines.append(text.rstrip("\n"))


def _periodic(
    context: AppContext, result: CommandResult, *, kind: str, day: date | None, lang: Language
) -> None:
    """Dựng và ghi báo cáo tuần hoặc gói tháng (cả hai ngôn ngữ), in bản của `lang`."""
    arguments: dict[str, Any] = {
        "repository": context.repository,
        "config": context.config,
        "session": day or _latest_session(context),
        "clock": context.clock,
        "locales": load_locales(),
        "reports_dir": context.reports_dir,
        "current_version": context.model_spec_version,
    }
    if kind == "weekly":
        found = run_weekly(**arguments)
    else:
        found = run_review(**arguments, calendar=context.calendar)
    path = found.files[lang]
    result.items.append(
        {"type": kind, "period": found.period, "lang": lang, "format": "md", "path": str(path)}
    )
    result.lines.append(path.read_text(encoding="utf-8").rstrip("\n"))


def report(
    run_id: Annotated[
        str | None,
        typer.Option(
            "--run-id",
            help=bilingual(
                "Mã của lần backtest (dùng với --type backtest).",
                "Backtest run id (used with --type backtest).",
            ),
        ),
    ] = None,
    type_: Annotated[
        str | None,
        typer.Option(
            "--type",
            help=bilingual(
                "Loại báo cáo: daily (mặc định), weekly (tuần), review (gói xem xét tháng) hoặc "
                "backtest. Có --run-id thì mặc định backtest.",
                "Report type: daily (default), weekly, review (monthly pack) or backtest. "
                "With --run-id it defaults to backtest.",
            ),
        ),
    ] = None,
    date_: Annotated[
        datetime | None,
        typer.Option(
            "--date",
            formats=["%Y-%m-%d"],
            help=bilingual(
                "Phiên của báo cáo daily, hoặc một ngày trong tuần, tháng cần lập; mặc định gần "
                "nhất.",
                "Session of the daily report, or a day of the wanted week or month; defaults to "
                "the latest.",
            ),
        ),
    ] = None,
    fmt: Annotated[
        str,
        typer.Option(
            "--format",
            help=bilingual("Dạng báo cáo daily: md hoặc html.", "Daily report format: md or html."),
        ),
    ] = "md",
    lang: Annotated[
        str | None,
        typer.Option(
            "--lang",
            help=bilingual(
                "Ngôn ngữ báo cáo: vi hoặc en, mặc định theo cấu hình.",
                "Report language: vi or en, defaults to the configuration.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """In báo cáo hằng ngày (daily) đã lưu, hoặc báo cáo của một lần backtest."""

    def action(result: CommandResult) -> None:
        kind = type_ or ("backtest" if run_id else "daily")
        _choice("--type", kind, TYPES)
        report_format = _choice("--format", fmt, FORMATS)
        chosen = None if lang is None else _choice("--lang", lang, LANGUAGES)
        if kind == "backtest" and not run_id:
            raise ConfigError("Báo cáo backtest cần --run-id")
        if kind in PERIODIC and report_format != "md":
            raise ConfigError(f"Báo cáo {kind} chỉ có dạng md (--format md)")
        with open_app(config) as context:
            context.repository.migrate()
            if kind == "backtest":
                assert run_id is not None
                _backtest(context, run_id, result)
                return
            day = None if date_ is None else date_.date()
            language = chosen or context.config.delivery.language
            if kind in PERIODIC:
                _periodic(context, result, kind=kind, day=day, lang=language)
                return
            _daily(context, result, day=day, fmt=report_format, lang=language)

    # Báo cáo đã có tuyên bố miễn trừ; chỉ kết quả `--json` cần chèn thêm.
    if as_json:
        run_with_disclaimer("report", as_json=True, action=action)
    else:
        run_command("report", as_json=False, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "In báo cáo hằng ngày đã lưu, báo cáo backtest, hoặc lập báo cáo tuần, gói tháng.",
            "Print the stored daily report or a backtest report, or write the weekly or monthly "
            "one.",
        )
    )(report)
