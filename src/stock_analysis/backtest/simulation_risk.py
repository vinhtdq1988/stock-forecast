"""Quản trị rủi ro của mô phỏng: khối lượng được phép mua, cắt lỗ và chốt lời (spec 004, FR-017).

Mọi hàm đều thuần: chỉ tính từ đầu vào. Giá trị tiền tính bằng đồng.
"""

from collections.abc import Mapping, Sequence

# Chênh lệch nhỏ hơn mức này là sai số số thực, không phải vượt giới hạn.
_TOLERANCE = 1e-9


def limit_order(
    value: float,
    *,
    equity: float,
    average_value: float | None,
    liquidity_share: float,
    max_weight: float | None,
) -> tuple[float, tuple[str, ...]]:
    """Giảm một lệnh mua theo tỷ trọng tối đa của mã rồi theo thanh khoản; trả lý do đã giảm.

    `max_weight` trống là không áp dụng quản trị rủi ro. Chưa biết thanh khoản thì bỏ lệnh.
    """
    reasons = []
    if average_value is None:
        return 0.0, ("no_liquidity_data",)
    if max_weight is not None and value > max_weight * equity * (1 + _TOLERANCE):
        value = max_weight * equity
        reasons.append("symbol_weight")
    if value > liquidity_share * average_value * (1 + _TOLERANCE):
        value = liquidity_share * average_value
        reasons.append("liquidity")
    return value, tuple(reasons)


def share_sectors(
    values: Mapping[str, float],
    *,
    sectors: Mapping[str, str],
    held: Mapping[str, float],
    equity: float,
    max_weight: float,
) -> tuple[dict[str, float], set[str]]:
    """Giảm các lệnh mua của ngành vượt trần theo cùng một tỷ lệ; trả các mã bị giảm.

    `held` là giá trị đang nắm giữ của từng ngành.
    """
    found = dict(values)
    reduced: set[str] = set()
    for sector in sorted({sectors[symbol] for symbol in values}):
        members = [symbol for symbol in values if sectors[symbol] == sector]
        wanted = sum(values[symbol] for symbol in sorted(members))
        room = max(max_weight * equity - held.get(sector, 0.0), 0.0)
        if wanted <= room * (1 + _TOLERANCE):
            continue
        for symbol in members:
            found[symbol] = values[symbol] * room / wanted
            reduced.add(symbol)
    return found, reduced


def share_cash(values: Mapping[str, float], cash: float) -> tuple[dict[str, float], bool]:
    """Tổng lệnh mua vượt tiền mặt thì giảm mọi lệnh theo cùng một tỷ lệ."""
    wanted = sum(values[symbol] for symbol in sorted(values))
    if wanted <= cash * (1 + _TOLERANCE):
        return dict(values), False
    return {symbol: value * max(cash, 0.0) / wanted for symbol, value in values.items()}, True


def true_atr(
    highs: Sequence[float],
    lows: Sequence[float],
    references: Sequence[float | None],
    factors: Sequence[float],
    sessions: int,
) -> list[float | None]:
    """ATR (làm mượt kiểu Wilder) theo mức giá của chính từng phiên.

    `references[i]` là giá đóng cửa liền trước đã nhân hệ số của phiên `i`. Vào ngày không hưởng
    quyền, phần quá khứ được nhân `factors[i]`, nên giá giảm do chia quyền không tạo biên độ giả.
    """
    found: list[float | None] = []
    ranges: list[float] = []
    current: float | None = None
    for high, low, reference, factor in zip(highs, lows, references, factors, strict=True):
        spread = high - low
        if reference is not None:
            spread = max(spread, abs(high - reference), abs(low - reference))
        if current is not None:
            current = (current * factor * (sessions - 1) + spread) / sessions
        else:
            ranges = [item * factor for item in ranges] + [spread]
            if len(ranges) == sessions:
                current = sum(ranges) / sessions
        found.append(current)
    return found


def stop_price(entry: float, atr: float, multiple: float) -> float:
    """Mức cắt lỗ, đặt một lần lúc mua và không dời theo giá."""
    return entry - multiple * atr


def exit_in_session(
    open_: float, high: float, low: float, *, stop: float | None, take: float | None
) -> tuple[float, str] | None:
    """Giá khớp và lý do khi phiên chạm cắt lỗ hoặc chốt lời; không chạm thì `None`.

    Mở cửa đã qua mức thì khớp ở giá mở cửa. Chạm cả hai mức thì tính là cắt lỗ, vì không biết mức
    nào chạm trước.
    """
    if stop is not None and low <= stop:
        return min(open_, stop), "stop_loss"
    if take is not None and high >= take:
        return max(open_, take), "take_profit"
    return None
