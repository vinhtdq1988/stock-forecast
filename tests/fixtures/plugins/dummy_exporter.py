"""Một exporter giả: ghi `dummy.txt`. Dùng để chứng minh thêm kênh không phải sửa lõi (FR-014)."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from stock_analysis.registry import register_exporter


@register_exporter("dummy_exporter")
class DummyExporter:
    version = "1"

    def export(
        self, report: Any, *, lang: str, directory: Path, figures: Mapping[str, Any]
    ) -> Sequence[Path]:
        target = directory / "dummy.txt"
        symbols = ",".join(row.symbol for row in report.overview)
        target.write_text(f"{report.session} {lang} {symbols}\n", encoding="utf-8")
        return [target]
