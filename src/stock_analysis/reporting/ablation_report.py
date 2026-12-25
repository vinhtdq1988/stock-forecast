"""Dựng `ablation.md` từ `metrics.ablation` (FR-027, FR-028).

Mọi chuỗi hiển thị nằm trong `templates/ablation_report.md.j2`. File này chỉ đổi số thành chữ.
Báo cáo luôn có khối cảnh báo bắt buộc (do nơi gọi truyền vào, rỗng thì lỗi) và tuyên bố miễn trừ.
"""

from collections.abc import Mapping, Sequence
from typing import Any

import jinja2

from stock_analysis.backtest.ablation import rank
from stock_analysis.reporting import disclaimer

NOT_COMPUTABLE = "không tính được"
_UNDEFINED = "không xác định"


def _number(value: float | None, digits: int = 3) -> str:
    return NOT_COMPUTABLE if value is None else f"{value:.{digits}f}"


def _interval(found: Mapping[str, Any]) -> str:
    ci = found["ci"]
    if ci is None:
        return NOT_COMPUTABLE
    return f"[{ci[0]:.3f}; {ci[1]:.3f}]"


def _delta(found: Mapping[str, Any]) -> str:
    return f"{_number(found['value'])} {_interval(found)}"


def _verdict(name: str, entry: Mapping[str, Any], horizon: Mapping[str, Any]) -> str:
    if name in horizon["clearly_negative"]:
        return "âm rõ"
    if name in horizon["negative"]:
        return "âm (chưa rõ)"
    if entry["significant"]:
        return "có ích, có ý nghĩa"
    return "chưa đủ bằng chứng"


def _ranking(horizon: Mapping[str, Any]) -> list[list[str]]:
    solo = horizon["solo"]
    return [
        [
            str(place),
            name,
            _number(solo[name]["balanced_accuracy"]),
            _number(solo[name]["brier"]),
            _number(solo[name]["hit_rate"]),
            _number(solo[name]["p"]),
            _number(solo[name]["p_adj"]),
            "có ý nghĩa" if solo[name]["significant"] else "chưa đủ bằng chứng",
        ]
        for place, name in enumerate(rank(solo), start=1)
    ]


def _deltas(horizon: Mapping[str, Any]) -> list[list[str]]:
    rows = []
    for name, entry in horizon["drop"].items():
        accuracy = entry["balanced_accuracy"]
        rows.append(
            [
                name,
                _delta(entry["brier"]),
                _delta(accuracy),
                _number(accuracy["p"]),
                _number(accuracy["p_adj"]),
                _delta(entry["hit_rate"]),
                _verdict(name, entry, horizon),
            ]
        )
    return rows


def _correlation(horizon: Mapping[str, Any]) -> tuple[list[str], list[list[str]]]:
    found = horizon.get("correlation")
    if not found:
        return [], []
    rows = [
        [name, *(_UNDEFINED if value is None else f"{value:.2f}" for value in line)]
        for name, line in zip(found["ids"], found["matrix"], strict=True)
    ]
    return list(found["ids"]), rows


def _pattern_row(code: str, entry: Mapping[str, Any]) -> list[str]:
    tested = entry["p"] is not None
    if not entry["direction"]:
        verdict = "không có hướng"
    elif not entry["enough"]:
        verdict = "chưa đủ mẫu"
    else:
        verdict = "có ý nghĩa" if entry["significant"] else "chưa đủ bằng chứng"
    excess = _number(entry["excess"], 4)
    if entry["ci"] is not None:
        excess += f" [{entry['ci'][0]:.4f}; {entry['ci'][1]:.4f}]"
    return [
        code,
        str(entry["occurrences"]),
        _number(entry["hit_rate"]),
        _number(entry["mean_return"], 4),
        excess,
        _number(entry["p"]),
        _number(entry["p_adj"] if tested else None),
        verdict,
    ]


def _environment() -> jinja2.Environment:
    return jinja2.Environment(
        loader=jinja2.PackageLoader("stock_analysis.reporting", "templates"),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
        autoescape=False,  # đầu ra là Markdown, không phải HTML
    )


def render_ablation_report(
    ablation: Mapping[str, Any],
    *,
    run_id: str,
    experiment_id: str,
    symbols: int,
    n_variants: int,
    n_variants_total: int,
    warnings: Sequence[str],
    pattern_stats: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None,
) -> str:
    """Nội dung `ablation.md`. `warnings` là khối cảnh báo bắt buộc của báo cáo backtest."""
    if not warnings:
        raise ValueError("Báo cáo ablation phải có khối cảnh báo bắt buộc")
    horizons = []
    for name, horizon in ablation["horizons"].items():
        ids, correlation = _correlation(horizon)
        horizons.append(
            {
                "name": name,
                "n_days": horizon["n_days"],
                "ranking": _ranking(horizon),
                "deltas": _deltas(horizon),
                "correlation_ids": ids,
                "correlation": correlation,
            }
        )
    found = pattern_stats or {}
    patterns = [
        {"name": name, "rows": [_pattern_row(code, entry) for code, entry in codes.items()]}
        for name, codes in found.items()
    ]
    ready = any(e.get("significant") for codes in found.values() for e in codes.values())
    body = (
        _environment()
        .get_template("ablation_report.md.j2")
        .render(
            run_id=run_id,
            experiment_id=experiment_id,
            symbols=symbols,
            horizons=horizons,
            m=ablation["m"],
            alpha=ablation["alpha"],
            skipped=sorted(ablation["skipped"].items()),
            n_variants=n_variants,
            n_variants_total=n_variants_total,
            warnings=warnings,
            patterns=patterns,
            ready=ready,
        )
    )
    return disclaimer.add_to_markdown(body)
