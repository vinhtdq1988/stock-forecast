"""Exporter HTML: ghi `report.html`, một trang tự đủ để mở offline (hình SVG nằm trong trang)."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from stock_analysis.core.models import Language
from stock_analysis.registry import register_exporter
from stock_analysis.reporting.daily_report import DailyReportData, render_daily
from stock_analysis.reporting.locales import load_locales


@register_exporter("html")
class HtmlExporter:
    """Ghi `report.html` trong thư mục của ngôn ngữ. `figures` là `{mã: RenderedChart}`."""

    version = "1"

    def export(
        self,
        report: DailyReportData,
        *,
        lang: Language,
        directory: Path,
        figures: Mapping[str, Any],
    ) -> Sequence[Path]:
        # Bỏ phần khai báo XML đầu file SVG: nhúng vào trang HTML thì chỉ cần thẻ <svg>.
        charts = {
            symbol: (text := chart.svg.decode("utf-8"))[text.index("<svg") :]
            for symbol, chart in figures.items()
        }
        text = render_daily(report, lang=lang, fmt="html", locales=load_locales(), charts=charts)
        target = directory / "report.html"
        target.write_text(text, encoding="utf-8", newline="\n")
        return [target]
