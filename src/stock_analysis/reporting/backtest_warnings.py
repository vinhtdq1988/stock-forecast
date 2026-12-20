"""Khối cảnh báo bắt buộc của báo cáo backtest (`contracts/backtest-report.md`).

Khối này không tắt được: không có tham số hay cấu hình nào bỏ được một ý. Ý nào không có gì để
cảnh báo thì ghi rõ là không có.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from stock_analysis.pipeline.experiments import ThresholdDiff

_BANK = "bank"
_FINANCIAL = ("bank", "securities", "insurance")


@dataclass(frozen=True)
class WarningFacts:
    """`sectors` theo thứ tự của `symbols`. `missing` là mã bị bỏ qua hoặc lỗi và lý do."""

    symbols: tuple[str, ...]
    sectors: tuple[str, ...]
    unverified_events: int
    holdout_opened: int
    holdout_remaining: int
    n_variants: int
    n_variants_total: int
    difference: ThresholdDiff
    missing: Mapping[str, str]


def _difference(difference: ThresholdDiff) -> str:
    if not difference.keys and difference.seed is None:
        return "Ngưỡng và `seed` so với bản đã đăng ký: Không có khóa nào khác."
    parts = []
    if difference.keys:
        parts.append("ngưỡng khác: " + ", ".join(f"`{key}`" for key in difference.keys))
    if difference.seed is not None:
        registered, current = difference.seed
        parts.append(f"`seed` đã đăng ký là {registered}, lần chạy này dùng {current}")
    return "Khác với bản đã đăng ký: " + "; ".join(parts) + "."


def backtest_warnings(facts: WarningFacts) -> list[str]:
    """Chín ý, theo thứ tự trong hợp đồng."""
    total = len(facts.symbols)
    banks = sum(1 for sector in facts.sectors if sector == _BANK)
    financial = sum(1 for sector in facts.sectors if sector in _FINANCIAL)
    if facts.missing:
        reasons = "; ".join(f"{symbol}: {why}" for symbol, why in sorted(facts.missing.items()))
        missing = f"Có mã bị bỏ qua hoặc bị lỗi: {reasons}."
    else:
        missing = "Đủ mọi mã trong cấu hình, không mã nào bị bỏ qua hoặc lỗi."
    return [
        f"{total} mã được chọn từ VN30 hiện tại, nên quá khứ có thể trông đẹp hơn thực tế.",
        f"{banks} trong {total} mã là ngân hàng, {financial} trong {total} mã thuộc ngành tài "
        "chính; không suy rộng cho toàn VN30.",
        "Dữ liệu chỉ từ CafeF, chưa đối chiếu với nguồn độc lập.",
        f"Số sự kiện doanh nghiệp chưa xác minh: {facts.unverified_events} sự kiện. Giá dùng hệ "
        "số của CafeF, khối lượng không được điều chỉnh ở các ngày đó.",
        f"Số cửa sổ khóa: đã mở {facts.holdout_opened}, còn lại {facts.holdout_remaining}.",
        "Số biến thể đã thử trên các cửa sổ dùng lại — của thí nghiệm này: "
        f"{facts.n_variants}; của toàn dự án: {facts.n_variants_total}.",
        _difference(facts.difference),
        missing,
        "Điểm tin cậy chưa được hiệu chỉnh, chưa phải xác suất; Brier chỉ để tham khảo.",
    ]
