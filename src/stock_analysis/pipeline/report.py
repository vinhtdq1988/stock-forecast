"""Bước `report`: dựng và ghi báo cáo hằng ngày song ngữ (FR-013, FR-014).

Thứ tự: bù giải thích còn thiếu, dựng `DailyReportData` một lần, vẽ biểu đồ từng mã, rồi đưa cho
mọi exporter. Mọi thứ được ghi vào thư mục tạm rồi đổi tên một lần, nên người đọc không bao giờ
thấy báo cáo ghi dở. Chạy lại cùng ngày thì tạo lại báo cáo của ngày đó. Một exporter lỗi không
làm mất báo cáo của các exporter khác; lỗi được trả về để nơi gọi ghi nhận.
"""

import logging
import shutil
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.explain import ExplainTemplates
from stock_analysis.core.models import LANGUAGES, Forecast, Language
from stock_analysis.core.ports import Clock, Exporter, ReportRepository
from stock_analysis.pipeline.explain import ensure_explanations
from stock_analysis.reporting.daily_report import DailyReportData, build_daily_report
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.price_chart import (
    RenderedChart,
    chart_data,
    level_values,
    render_chart,
)

logger = logging.getLogger(__name__)

DAILY_DIR = "daily"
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
