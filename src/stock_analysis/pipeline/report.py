"""Bước `report`: dựng và ghi báo cáo hằng ngày song ngữ (FR-013, FR-014); báo cáo tuần và gói xem
xét tháng do người dùng gọi (FR-038).

Thứ tự: bù giải thích còn thiếu, dựng `DailyReportData` một lần, vẽ biểu đồ từng mã, rồi đưa cho
mọi exporter. Mọi thứ được ghi vào thư mục tạm rồi đổi tên một lần, nên người đọc không bao giờ
thấy báo cáo ghi dở. Chạy lại cùng ngày thì tạo lại báo cáo của ngày đó. Một exporter lỗi không
làm mất báo cáo của các exporter khác; lỗi được trả về để nơi gọi ghi nhận.
"""

import logging
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.explain import ExplainTemplates
from stock_analysis.core.learned import state_statuses
from stock_analysis.core.models import (
    EXPLORATION,
    LANGUAGES,
    Forecast,
    Language,
    ScorecardSnapshot,
)
from stock_analysis.core.ports import (
    ChallengerRepository,
    Clock,
    ExperimentRepository,
    Exporter,
    ReportRepository,
)
from stock_analysis.pipeline.explain import ensure_explanations
from stock_analysis.pipeline.monitor import waiting_approvals
from stock_analysis.pipeline.promotion import open_comparisons
from stock_analysis.pipeline.safe_mode import in_safe_mode, safe_mode_enabled
from stock_analysis.reporting.daily_report import DailyReportData, build_daily_report
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.periodic_report import (
    ReviewData,
    WeeklyData,
    removal_findings,
    render_review,
    render_weekly,
)
from stock_analysis.reporting.price_chart import (
    RenderedChart,
    chart_data,
    level_values,
    render_chart,
)

logger = logging.getLogger(__name__)

DAILY_DIR = "daily"
WEEKLY_DIR = "weekly"
REVIEW_DIR = "review"
FIGURES_DIR = "figures"
# Số mức hỗ trợ và kháng cự gần giá nhất được kẻ lên biểu đồ.
LEVELS_PER_SIDE = 2


@dataclass
class ReportResult:
    """`directory` là thư mục `reports/daily/<ngày>`; `errors` là `exporter:ngôn ngữ` → lỗi."""

    session: date
    directory: Path
    files: list[Path] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)
    explanations_added: int = 0

    @property
    def summary(self) -> str:
        text = f"report: {len(self.files)} file trong {self.directory.as_posix()}"
        return f"{text}; {len(self.errors)} exporter lỗi" if self.errors else text


def _levels(forecasts: Sequence[Forecast]) -> tuple[list[float], list[float]]:
    supports = sorted({level for item in forecasts for level in item.key_levels.supports})
    resistances = sorted({level for item in forecasts for level in item.key_levels.resistances})
    return supports[-LEVELS_PER_SIDE:], resistances[:LEVELS_PER_SIDE]


def _charts(
    repository: ReportRepository, data: DailyReportData, locales: Locales, lang: Language
) -> dict[str, RenderedChart]:
    """Biểu đồ của từng mã có dự báo. Mã chưa đủ dữ liệu giá thì không có biểu đồ (không lỗi)."""
    labels = dict(locales.section(lang, "report")["chart"])
    title = labels["title"]
    found: dict[str, RenderedChart] = {}
    for section in data.symbols:
        symbol = section.symbol
        forecasts = repository.load_forecasts(symbol=symbol, as_of=data.session)
        supports, resistances = _levels(forecasts)
        series = chart_data(
            repository.load_bars(symbol),
            repository.load_actions(symbol),
            as_of=data.session,
            supports=supports,
            resistances=resistances,
        )
        if series is None:
            continue
        series = replace(
            series,
            supports=level_values(supports, series.frame),
            resistances=level_values(resistances, series.frame),
        )
        found[symbol] = render_chart(
            series, labels, title=title.format(symbol=symbol, date=data.session)
        )
    return found


def _replace(temporary: Path, final: Path) -> None:
    """Thay `final` bằng `temporary` sao cho không có lúc nào `final` ghi dở."""
    old = final.with_name(f"{final.name}.old")
    shutil.rmtree(old, ignore_errors=True)
    if final.exists():
        final.rename(old)
    temporary.rename(final)
    shutil.rmtree(old, ignore_errors=True)


def run_report(
    *,
    repository: ReportRepository,
    config: AppConfig,
    session: date,
    clock: Clock,
    locales: Locales,
    templates: ExplainTemplates,
    reports_dir: Path,
    exporters: Sequence[tuple[str, Exporter]],
) -> ReportResult:
    """Ghi báo cáo của `session` vào `reports_dir/daily/<ngày>/{vi,en}/`.

    Mỗi ngôn ngữ có `figures/<mã>.{svg,png}` và các file của exporter (`report.md`, `report.html`).
    """
    backfill = ensure_explanations(repository, templates, config.explanation)
    data = build_daily_report(
        repository=repository, config=config, session=session, generated_at=clock.now()
    )
    final = reports_dir / DAILY_DIR / session.isoformat()
    temporary = final.with_name(f"{final.name}.tmp")
    result = ReportResult(session, final, explanations_added=backfill.added)
    shutil.rmtree(temporary, ignore_errors=True)
    try:
        for lang in LANGUAGES:
            directory = temporary / lang
            figures_dir = directory / FIGURES_DIR
            figures_dir.mkdir(parents=True)
            figures = _charts(repository, data, locales, lang)
            for symbol, chart in figures.items():
                (figures_dir / f"{symbol}.svg").write_bytes(chart.svg)
                (figures_dir / f"{symbol}.png").write_bytes(chart.png)
            for name, exporter in exporters:
                try:
                    exporter.export(data, lang=lang, directory=directory, figures=figures)
                except Exception as error:  # một kênh lỗi không làm mất các kênh khác
                    logger.exception(
                        "exporter %s lỗi",
                        name,
                        extra={"event": "report_exporter_failed", "lang": lang},
                    )
                    result.errors[f"{name}:{lang}"] = f"{type(error).__name__}: {error}"
        final.parent.mkdir(parents=True, exist_ok=True)
        _replace(temporary, final)
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    result.files = sorted(path for path in final.rglob("*") if path.is_file())
    return result


# --- báo cáo tuần và gói tháng ----------------------------------------------------------------


class PeriodicRepository(ReportRepository, ExperimentRepository, ChallengerRepository, Protocol):
    """Những gì báo cáo tuần và gói tháng cần đọc; hai báo cáo này không ghi gì vào kho."""


@dataclass(frozen=True)
class PeriodicResult:
    """`period` là tuần ISO (`2024-W26`) hoặc tháng (`2024-06`); `files` theo ngôn ngữ."""

    period: str
    files: dict[Language, Path]


def _write_periodic(folder: Path, period: str, texts: dict[Language, str]) -> PeriodicResult:
    """Ghi `folder/<kỳ>/<ngôn ngữ>/report.md`, thay bản cũ của cùng kỳ trong một lần đổi tên."""
    final = folder / period
    temporary = folder / f"{period}.tmp"
    shutil.rmtree(temporary, ignore_errors=True)
    try:
        for lang, text in texts.items():
            (temporary / lang).mkdir(parents=True)
            (temporary / lang / "report.md").write_text(text, encoding="utf-8")
        _replace(temporary, final)
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    return PeriodicResult(period, {lang: final / lang / "report.md" for lang in texts})


def _spec_in_use(repository: ReportRepository, session: date, current: str) -> str:
    """Model spec của dự báo thật tạo muộn nhất đến `session`; chưa có thì lấy cấu hình hiện tại."""
    found = [
        item
        for item in repository.scoring_forecasts()
        if item.as_of_date <= session and item.created_at is not None
    ]
    latest = max(found, key=lambda item: (item.as_of_date, item.created_at), default=None)
    return (latest.model_spec_version if latest else None) or current


def _snapshot(repository: ReportRepository, spec: str, session: date) -> ScorecardSnapshot | None:
    found = [
        item
        for item in repository.list_snapshots(model_spec_version=spec)
        if item.data_day <= session
    ]
    return found[-1] if found else None


def week_name(day: date) -> str:
    """Tên tuần ISO, ví dụ `2024-W26`."""
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def month_name(day: date) -> str:
    return f"{day:%Y-%m}"


def weekly_data(
    *,
    repository: PeriodicRepository,
    config: AppConfig,
    session: date,
    now: datetime,
    current_version: str,
) -> WeeklyData:
    """Dữ liệu của tuần chứa `session`, từ thứ Hai đến `session`. Chỉ đọc."""
    start = session - timedelta(days=session.weekday())
    zone = now.tzinfo
    spec = _spec_in_use(repository, session, current_version)

    def within(moment: datetime) -> bool:
        return start <= moment.astimezone(zone).date() <= session

    return WeeklyData(
        start=start,
        end=session,
        model_spec_version=spec,
        snapshot=_snapshot(repository, spec, session),
        scored=tuple(
            row
            for row in repository.scoring_rows(model_spec_version=spec)
            if row.outcome.target_date is not None and row.outcome.target_date <= session
        ),
        states=tuple(
            item
            for item in repository.load_learned_states(model_spec_version=spec)
            if item.cutoff <= session
        ),
        statuses=state_statuses(repository.load_state_events()),
        alerts=tuple(
            item
            for item in repository.list_alerts(include_resolved=True)
            if item.first_seen_at.astimezone(zone).date() <= session
            and item.last_seen_at.astimezone(zone).date() >= start
        ),
        revisions=tuple(
            item
            for item in repository.load_monitor_events("data_revised")
            if start <= item.session <= session
        ),
        safe_mode=tuple(item for item in repository.load_safe_mode_events() if within(item.at)),
        comparisons=open_comparisons(
            repository, champion_spec=spec, config=config, session=session, until=session
        ),
    )


def run_weekly(
    *,
    repository: PeriodicRepository,
    config: AppConfig,
    session: date,
    clock: Clock,
    locales: Locales,
    reports_dir: Path,
    current_version: str,
) -> PeriodicResult:
    """Ghi báo cáo của tuần chứa `session` (từ thứ Hai đến `session`) vào `reports_dir/weekly/`."""
    data = weekly_data(
        repository=repository,
        config=config,
        session=session,
        now=clock.now(),
        current_version=current_version,
    )
    return _write_periodic(
        reports_dir / WEEKLY_DIR,
        week_name(session),
        {lang: render_weekly(data, lang=lang, locales=locales) for lang in LANGUAGES},
    )


def _latest_ablation(
    repository: PeriodicRepository, spec: str
) -> tuple[str, Mapping[str, Any]] | None:
    for run in reversed(repository.list_backtest_runs()):
        if run.model_spec_version == spec and run.status == "ok" and "ablation" in run.metrics:
            return run.run_id, run.metrics["ablation"]
    return None


def review_data(
    *,
    repository: PeriodicRepository,
    config: AppConfig,
    session: date,
    now: datetime,
    calendar: TradingCalendar,
    current_version: str,
) -> ReviewData:
    """Dữ liệu gói xem xét của tháng chứa `session`. Chỉ đọc."""
    spec = _spec_in_use(repository, session, current_version)
    states = repository.load_learned_states(model_spec_version=spec)
    events = repository.load_state_events()
    waiting = waiting_approvals(states, events, now=now, calendar=calendar)
    ablation = _latest_ablation(repository, spec)
    return ReviewData(
        month=month_name(session),
        model_spec_version=spec,
        snapshot=_snapshot(repository, spec, session),
        states=tuple(states),
        statuses=state_statuses(events),
        removals=removal_findings(
            states,
            ablation[1] if ablation else None,
            floor=config.learning.weight_bounds[0],
        ),
        ablation_run_id=ablation[0] if ablation else None,
        pending=tuple(
            (item.state_id, item.cutoff, waiting[item.state_id])
            for item in states
            if item.state_id in waiting
        ),
        experiments=tuple(
            item
            for item in repository.list_experiments()
            if item.status != "closed" and item.experiment_id != EXPLORATION
        ),
        safe_mode=in_safe_mode(repository.load_safe_mode_events())
        if safe_mode_enabled(config)
        else None,
        comparisons=open_comparisons(
            repository, champion_spec=spec, config=config, session=session, until=session
        ),
    )


def run_review(
    *,
    repository: PeriodicRepository,
    config: AppConfig,
    session: date,
    clock: Clock,
    calendar: TradingCalendar,
    locales: Locales,
    reports_dir: Path,
    current_version: str,
) -> PeriodicResult:
    """Ghi gói xem xét của tháng chứa `session` vào `reports_dir/review/`. Chỉ đọc kho và cấu hình:
    đề xuất loại phương pháp không tự có hiệu lực."""
    data = review_data(
        repository=repository,
        config=config,
        session=session,
        now=clock.now(),
        calendar=calendar,
        current_version=current_version,
    )
    return _write_periodic(
        reports_dir / REVIEW_DIR,
        data.month,
        {lang: render_review(data, lang=lang, locales=locales) for lang in LANGUAGES},
    )
