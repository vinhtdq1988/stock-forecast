"""Chọn những phiên cần gọi API: bỏ phiên đã chắc chắn, gọi lại vài phiên gần nhất (FR-020).

Hàm thuần: không đọc kho thô, không gọi mạng. Người gọi đưa vào ba tập ngày.

- Phiên đã đóng và đã có trong kho thô thì **không** gọi lại, trừ `refetch_sessions` phiên đóng
  gần nhất, vì nguồn có thể sửa số liệu của những phiên này.
- Phiên chưa có trong kho thô, hoặc chưa đóng (file có thể chưa đủ), thì luôn được gọi.

Nhờ vậy gọi hai lần cùng một khoảng ngày cũ thì lần hai không có yêu cầu mạng.
"""

from collections.abc import Collection, Sequence
from datetime import date


def api_window(
    wanted: Collection[date],
    *,
    stored: Collection[date],
    closed: Collection[date],
    refetch_sessions: int,
) -> list[date]:
    """Các phiên trong `wanted` cần gọi, xếp tăng dần.

    `closed` là mọi phiên đã đóng tính đến lúc gọi (không chỉ trong `wanted`), để biết đâu là
    `refetch_sessions` phiên gần nhất.
    """
    if refetch_sessions < 1:
        raise ValueError(f"refetch_sessions phải từ 1 trở lên, nhận {refetch_sessions}")
    recent = set(sorted(closed)[-refetch_sessions:])
    settled = (set(closed) & set(stored)) - recent
    return sorted(set(wanted) - settled)


def as_ranges(days: Collection[date], *, sessions: Sequence[date]) -> list[tuple[date, date]]:
    """Gộp các ngày liền nhau theo danh sách phiên `sessions` thành các khoảng `(đầu, cuối)`.

    Hai ngày liền nhau khi chúng đứng cạnh nhau trong `sessions` (thứ Sáu và thứ Hai liền nhau).
    """
    position = {day: index for index, day in enumerate(sorted(sessions))}
    ranges: list[tuple[date, date]] = []
    for day in sorted(set(days)):
        if ranges and position.get(day) == position.get(ranges[-1][1], -2) + 1:
            ranges[-1] = (ranges[-1][0], day)
        else:
            ranges.append((day, day))
    return ranges
