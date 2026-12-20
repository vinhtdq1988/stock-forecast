"""Hợp nhất vùng hỗ trợ và kháng cự từ metadata của các tín hiệu (F6.02)."""

from collections.abc import Sequence

from stock_analysis.core.models import KeyLevels, Signal


def _merge(levels: Sequence[float], merge_pct: float) -> list[float]:
    """Gộp các mức cách mức thấp nhất của nhóm không quá `merge_pct`, lấy trung bình.

    So với mức thấp nhất, không so với mức liền trước, để nhóm không nối dài thành chuỗi.
    """
    groups: list[list[float]] = []
    for level in sorted(levels):
        if groups and level - groups[-1][0] <= merge_pct * groups[-1][0]:
            groups[-1].append(level)
        else:
            groups.append([level])
    return [sum(group) / len(group) for group in groups]


def merge_key_levels(
    signals: Sequence[Signal], *, price: float, merge_pct: float, max_levels: int
) -> KeyLevels:
    """Mỗi phía tối đa `max_levels` mức, mức gần `price` nhất đứng trước."""
    levels = [
        float(level)
        for signal in signals
        for side in ("supports", "resistances")
        for level in signal.metadata.get("key_levels", {}).get(side, ())
    ]
    below = _merge([level for level in levels if 0 < level < price], merge_pct)
    above = _merge([level for level in levels if level > price], merge_pct)
    return KeyLevels(
        supports=tuple(reversed(below))[:max_levels],
        resistances=tuple(above)[:max_levels],
    )
