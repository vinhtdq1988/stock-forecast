"""Dựng `learning_report.md` từ `metrics.learning` (FR-034).

Mọi chuỗi giải thích nằm trong `templates/learning_report.md.j2`. Báo cáo luôn có khối cảnh báo bắt
buộc (rỗng thì lỗi) và tuyên bố miễn trừ.
"""

from collections.abc import Mapping, Sequence
from typing import Any

import jinja2

from stock_analysis.reporting import disclaimer

_NOT_COMPUTABLE = "không tính được"
_OUTCOMES = {
    "candidate": "đạt rào chắn",
    "rejected": "bị từ chối",
    "no_new_labels": "không có nhãn mới",
    "insufficient": "chưa đủ mẫu",
}


def _number(value: float | None) -> str:
    return _NOT_COMPUTABLE if value is None else f"{value:.4f}"


def _gain(found: Mapping[str, Any]) -> str:
    if found["value"] is None:
        return _NOT_COMPUTABLE
    ci = found["ci"]
    limits = _NOT_COMPUTABLE if ci is None else f"[{ci[0]:.4f}; {ci[1]:.4f}]"
    return f"{found['value']:.4f} {limits}"


def _weights(found: Mapping[str, Mapping[str, float]]) -> str:
    return "; ".join(
        f"{horizon}: " + ", ".join(f"{name} {weights[name]:.3f}" for name in sorted(weights))
        for horizon, weights in sorted(found.items())
    )


def _step(step: Mapping[str, Any]) -> list[str]:
    return [
        step["cutoff"],
        _OUTCOMES[step["outcome"]],
        "có" if step["applied"] else "không",
        _weights(step["weights"]) or "—",
        step["detail"],
    ]


def render_learning_report(
    learning: Mapping[str, Any], *, run_id: str, experiment_id: str, warnings: Sequence[str]
) -> str:
    """Nội dung `learning_report.md`. `warnings` là khối cảnh báo bắt buộc của báo cáo backtest."""
    if not warnings:
        raise ValueError("Báo cáo tự học phải có khối cảnh báo bắt buộc")
    environment = jinja2.Environment(
        loader=jinja2.PackageLoader("stock_analysis.reporting", "templates"),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
        autoescape=False,  # đầu ra là Markdown, không phải HTML
    )
    horizons = learning["horizons"].items()
    body = environment.get_template("learning_report.md.j2").render(
        run_id=run_id,
        experiment_id=experiment_id,
        briers=[
            [
                name,
                str(item["n_days"]),
                f"{item['n_effective']:.1f}",
                *(
                    _number(item[key])
                    for key in ("brier_equal", "brier_learned_raw", "brier_learned")
                ),
            ]
            for name, item in horizons
        ],
        gains=[[name, _gain(item["gain"]), _gain(item["gain_weights"])] for name, item in horizons],
        errors=[
            [name, _number(item["ece_before"]), _number(item["ece_after"])]
            for name, item in horizons
        ],
        steps=[_step(step) for step in learning["steps"]],
        warnings=warnings,
    )
    return disclaimer.add_to_markdown(body)
