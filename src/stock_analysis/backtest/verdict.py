"""Kết luận và bước tiếp theo (`contracts/backtest-report.md`, `requirements.md` mục 11).

Với mỗi baseline có hai khoảng tin cậy: `A` là độ chính xác cân bằng của mô hình trừ của
baseline, `B` là tỷ lệ đúng hướng trừ tỷ lệ nền (dùng chung cho mọi baseline).
"""

from collections.abc import Collection, Mapping, Sequence
from typing import Literal

from stock_analysis.core.models import PHASE_RULE

Verdict = Literal["better", "not_better", "inconclusive"]


def judge(balanced: Sequence[float] | None, directional: Sequence[float] | None) -> Verdict:
    """`balanced` là khoảng `A`, `directional` là khoảng `B`; trống là không tính được."""
    known = [ci for ci in (balanced, directional) if ci is not None]
    if any(high < 0 for _, high in known):
        return "not_better"
    if len(known) == 2 and all(low > 0 for low, _ in known):
        return "better"
    return "inconclusive"


def overall(verdicts: Collection[Verdict]) -> Verdict:
    """Kết luận chung của một khung từ kết luận với từng baseline."""
    if "not_better" in verdicts:
        return "not_better"
    if verdicts and all(item == "better" for item in verdicts):
        return "better"
    return "inconclusive"


def next_step(
    verdicts: Mapping[str, Verdict],
    *,
    missing_symbols: Sequence[str],
    missing_windows: Sequence[str],
) -> tuple[str | None, str | None]:
    """`(next_step, next_step_reason)`: theo kết luận của h5, chỉ khi lần chạy đầy đủ."""
    reasons = []
    if missing_symbols:
        reasons.append(f"Thiếu mã: {', '.join(missing_symbols)}")
    if missing_windows:
        reasons.append(f"Thiếu cửa sổ trước mốc khóa: {', '.join(missing_windows)}")
    horizon = PHASE_RULE["horizon"]
    if horizon not in verdicts:
        reasons.append(f"Không có kết quả cho khung {horizon}")
    if reasons:
        return None, "; ".join(reasons)
    return PHASE_RULE[verdicts[horizon]], None
