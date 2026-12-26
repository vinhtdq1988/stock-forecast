"""Dựng `aggregators.md`: báo cáo chung của các cách tổng hợp (spec 003, US3).

Dữ liệu vào là `metrics.aggregators`. Báo cáo luôn có khối cảnh báo bắt buộc (rỗng thì lỗi) và tuyên
bố miễn trừ.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from stock_analysis.reporting import disclaimer

_NOT_COMPUTABLE = "không tính được"
_NAMES = {
    "weighted_vote": "bỏ phiếu có trọng số",
    "meta_model": "meta-model",
    "regime_weighted": "trọng số theo chế độ",
}


def _number(value: float | None) -> str:
    return _NOT_COMPUTABLE if value is None else f"{value:.4f}"


def _conclusion(found: Mapping[str, Any]) -> str:
    if found["significant"] and found["improvement"] > 0:
        return "tốt hơn, có ý nghĩa thống kê"
    return "chưa đủ bằng chứng là tốt hơn"


def _row(horizon: str, name: str, item: Mapping[str, Any]) -> str:
    cells = [
        horizon,
        f"{_NAMES.get(name, name)} (`{name}`)",
        str(item["n_days"]),
        _number(item["brier"]),
        _number(item["ece"]),
    ]
    versus = item["versus_base"]
    if versus is None:
        cells += ["mốc so sánh", "—", "—"]
    else:
        ci = versus["ci"]
        limits = "" if ci is None else f" [{ci[0]:.4f}; {ci[1]:.4f}]"
        cells += [
            _number(versus["improvement"]) + limits,
            _number(versus["p"]),
            _conclusion(versus),
        ]
    return f"| {' | '.join(cells)} |"


def render_aggregator_report(
    found: Mapping[str, Any], *, run_id: str, experiment_id: str, warnings: Sequence[str]
) -> str:
    """Nội dung `aggregators.md` từ `metrics.aggregators`."""
    if not warnings:
        raise ValueError("Báo cáo cách tổng hợp phải có khối cảnh báo bắt buộc")
    variants = found["variants"]
    horizons = next(iter(variants.values()))["horizons"]
    lines = [
        "# So sánh các cách tổng hợp",
        "",
        f"- Lần chạy: `{run_id}`; thí nghiệm: `{experiment_id}`.",
        "- Mọi cách dùng cùng tín hiệu, cùng tập ngày và cùng quy tắc tái học.",
        "- Chỉ tính các ngày mà mọi cách đều đã có tham số học.",
        "- Mỗi cách được tính vào số biến thể đã thử: "
        f"{found['n_variants_total']} biến thể, ngưỡng p là {found['threshold']:.5f}.",
        "- Báo cáo này không tự đổi cấu hình. Muốn dùng cách mới phải qua shadow và promotion.",
        "",
        "Brier là sai số của xác suất, càng nhỏ càng tốt. ECE là độ lệch giữa xác suất đã ghi và",
        "tần suất đúng thật. “Mức cải thiện” là Brier của mốc so sánh trừ Brier của cách đang xét:",
        "số dương nghĩa là tốt hơn. Khoảng tin cậy nằm trong ngoặc vuông.",
        "",
        "| Khung | Cách tổng hợp | Số ngày | Brier | ECE | Mức cải thiện | p | Kết luận |",
        "|---|---|---|---|---|---|---|---|",
        *(
            _row(horizon, name, item["horizons"][horizon])
            for horizon in horizons
            for name, item in variants.items()
        ),
        "",
        "## Phiên bản cấu trúc",
        "",
        *(f"- `{name}`: `{item['spec']}`" for name, item in variants.items()),
        "",
        "## Cảnh báo",
        "",
        *(f"- {line}" for line in warnings),
        "",
    ]
    return disclaimer.add_to_markdown("\n".join(lines))
