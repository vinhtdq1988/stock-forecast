"""Exporter Markdown: ghi `report.md`, đã kèm tuyên bố miễn trừ song ngữ."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from stock_analysis.core.models import Language
from stock_analysis.registry import register_exporter
from stock_analysis.reporting.daily_report import DailyReportData, render_daily
from stock_analysis.reporting.locales import load_locales


@register_exporter("markdown")
class MarkdownExporter:
    """Ghi `report.md` trong thư mục của ngôn ngữ."""

    version = "1"

    def export(
        self,
        report: DailyReportData,
        *,
        lang: Language,
        directory: Path,
        figures: Mapping[str, Any],
    ) -> Sequence[Path]:
        text = render_daily(report, lang=lang, fmt="md", locales=load_locales())
        target = directory / "report.md"
        target.write_text(text, encoding="utf-8", newline="\n")
        return [target]
