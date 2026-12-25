"""Dựng `sensitivity.md` từ `metrics.sensitivity` (FR-029).

Mọi chuỗi hiển thị nằm trong `templates/sensitivity_report.md.j2`. Báo cáo luôn có khối cảnh báo
bắt buộc (rỗng thì lỗi) và tuyên bố miễn trừ.
"""

from collections.abc import Mapping, Sequence
from typing import Any

import jinja2

from stock_analysis.backtest.sensitivity import METRICS
from stock_analysis.reporting import disclaimer


def _number(value: float | None) -> str:
    return "không tính được" if value is None else f"{value:.3f}"


def _params(params: Mapping[str, Any] | None) -> str:
    if params is None:
        return "không xác định"
    return ", ".join(f"{name}={value}" for name, value in params.items())


def render_sensitivity_report(
    sensitivity: Mapping[str, Any],
    *,
    run_id: str,
    experiment_id: str,
    n_variants: int,
    n_variants_total: int,
    warnings: Sequence[str],
) -> str:
    """Nội dung `sensitivity.md`."""
    if not warnings:
        raise ValueError("Báo cáo độ nhạy phải có khối cảnh báo bắt buộc")
    horizons = [
        {
            "name": name,
            "rows": [
                [
                    _params(point["params"]),
                    *(
                        _number(point[part][metric])
                        for metric in METRICS
                        for part in ("in_sample", "out_of_sample")
                    ),
                ]
                for point in found["points"]
            ],
            "best": _params(found["best"]),
            "stable_share": _number(found["stable_share"]),
            "warnings": found["warnings"],
        }
        for name, found in sensitivity["horizons"].items()
    ]
    environment = jinja2.Environment(
        loader=jinja2.PackageLoader("stock_analysis.reporting", "templates"),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
        autoescape=False,  # đầu ra là Markdown, không phải HTML
    )
    body = environment.get_template("sensitivity_report.md.j2").render(
        analyzer=sensitivity["analyzer"],
        metric=sensitivity["metric"],
        metric_names=METRICS,
        in_sample=sensitivity["in_sample"],
        out_of_sample=sensitivity["out_of_sample"],
        horizons=horizons,
        run_id=run_id,
        experiment_id=experiment_id,
        n_variants=n_variants,
        n_variants_total=n_variants_total,
        warnings=warnings,
    )
    return disclaimer.add_to_markdown(body)
