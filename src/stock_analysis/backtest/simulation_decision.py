"""Quyết định sau mô phỏng theo bảng FR-016 của spec 004.

Chỉ kết quả của biến thể chính ở mức chi phí giữa được dùng. Các kết quả khác chỉ để tham khảo.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from stock_analysis.config.schema import MAIN_COST, MAIN_VARIANT
from stock_analysis.core.errors import ConfigError

Row = Literal["stop", "expand_more_samples", "expand"]
PILOT_SIZE = 5
REFERENCE_ONLY = "chỉ để tham khảo"
NOT_BETTER = "chưa hơn mua và giữ sau chi phí"
_CONCLUSIONS: dict[Row, str] = {
    "stop": NOT_BETTER,
    "expand_more_samples": "hơn mua và giữ, nhưng khoảng tin cậy 95% còn chứa 0",
    "expand": "hơn mua và giữ, khoảng tin cậy 95% nằm hoàn toàn trên 0",
}
_NEXT_STEPS: dict[Row, str] = {
    "stop": "Dừng mở rộng, sửa phương pháp phân tích rồi đánh giá lại.",
    "expand_more_samples": ("Được mở rộng ra 30 mã để có thêm mẫu; không được kết luận là có lời."),
    "expand": "Được mở rộng ra 30 mã.",
}
# Quy tắc quyết định, được chụp lại khi đăng ký thí nghiệm. Đổi bảng là phải đăng ký mới.
DECISION_RULE: dict[str, Any] = {
    "variant": MAIN_VARIANT,
    "cost": MAIN_COST,
    "measure": "annual_return_after_costs",
    "benchmark": "buy_and_hold_group",
    "confidence": 0.95,
    "difference_at_most_zero": "stop",
    "interval_contains_zero": "expand_more_samples",
    "interval_above_zero": "expand",
}


@dataclass(frozen=True)
class Reference:
    """Dòng của bảng mà một cấu hình khác sẽ rơi vào; không ảnh hưởng quyết định."""

    variant: str
    cost: str
    difference: float
    row: Row
    note: str = REFERENCE_ONLY


@dataclass(frozen=True)
class SimulationDecision:
    """Dòng áp dụng, kết luận và bước tiếp theo."""

    row: Row
    difference: float
    ci: tuple[float, float] | None
    conclusion: str
    next_step: str
    others: tuple[Reference, ...]


def row_of(difference: float, ci: Sequence[float] | None) -> Row:
    """Dòng của bảng. Cận dưới bằng đúng 0 là khoảng tin cậy còn chứa 0."""
    if difference <= 0:
        return "stop"
    return "expand" if ci is not None and ci[0] > 0 else "expand_more_samples"


def decide(
    results: Mapping[tuple[str, str], tuple[float, Sequence[float] | None]], *, symbols: int
) -> SimulationDecision:
    """`results[(biến thể, mức chi phí)]` là chênh lệch hằng năm so với mua và giữ cả nhóm, kèm
    khoảng tin cậy. `symbols` là số mã đã mô phỏng."""
    main = results.get((MAIN_VARIANT, MAIN_COST))
    if main is None:
        raise ConfigError(
            f"Không có kết quả của cấu hình chính ({MAIN_VARIANT}, chi phí {MAIN_COST}) nên không "
            "quyết định được"
        )
    difference, ci = main
    row = row_of(difference, ci)
    next_step = _NEXT_STEPS[row]
    if symbols > PILOT_SIZE:
        # Bảng FR-016 chỉ áp dụng cho việc mở từ 5 lên 30 mã; đã mở rồi thì không thu hẹp lại.
        next_step = f"Tiếp tục giữ danh sách {symbols} mã để tích lũy dự báo thật."
        if row == "stop":
            next_step += " Sửa phương pháp trước khi thử quy tắc mua bán mới."
        elif row == "expand_more_samples":
            next_step += " Không được kết luận là có lời."
    return SimulationDecision(
        row=row,
        difference=difference,
        ci=None if ci is None else (ci[0], ci[1]),
        conclusion=_CONCLUSIONS[row],
        next_step=next_step,
        others=tuple(
            Reference(variant, cost, value, row_of(value, bounds))
            for (variant, cost), (value, bounds) in results.items()
            if (variant, cost) != (MAIN_VARIANT, MAIN_COST)
        ),
    )
