"""So giá mới đọc với giá đã lưu (`data-model.md`, mục `daily_bars`).

Hàm thuần: không đọc, không ghi. Kho dữ liệu áp dụng kết quả trong một transaction mỗi mã.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pandas as pd

VALUE_COLUMNS = ("open", "high", "low", "close", "volume")
# Chỉ liệt kê vài ngày trong cảnh báo, để một file cũ không tạo ra dòng chữ dài hàng trang.
_DATES_SHOWN = 5


@dataclass(frozen=True)
class BarChanges:
    """Việc phải làm cho một mã."""

    inserted: pd.DataFrame
    updated: pd.DataFrame
    history: pd.DataFrame
    unchanged: int
    missing: tuple[date, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class UpsertCount:
    """Số dòng thêm mới, cập nhật và giữ nguyên."""

    inserted: int = 0
    updated: int = 0
    unchanged: int = 0


def _listed(days: list[date]) -> str:
    shown = ", ".join(day.isoformat() for day in days[:_DATES_SHOWN])
    more = len(days) - _DATES_SHOWN
    return f"{shown} và {more} ngày khác" if more > 0 else shown


def closed_sessions(
    bars: pd.DataFrame, *, fetched_at: datetime, cutoff: time, timezone: str
) -> tuple[pd.DataFrame, tuple[date, ...]]:
    """Bỏ các phiên chưa tới giờ chốt dữ liệu tại lúc tải file.

    Xét theo thời điểm tải, không theo giờ hiện tại, để dựng lại cho cùng kết quả.
    """
    local = fetched_at.astimezone(ZoneInfo(timezone))
    last = local.date() if local.time() >= cutoff else local.date() - pd.Timedelta(days=1)
    closed = bars["date"] <= pd.Timestamp(last)
    dropped = tuple(sorted({day.date() for day in bars.loc[~closed, "date"]}))
    return bars[closed], dropped


def merge_bars(stored: pd.DataFrame, incoming: pd.DataFrame) -> BarChanges:
    """So `incoming` (một mã, một file) với `stored` (giá đã lưu của mã đó).

    - Phiên chưa có: thêm. Giống hệt: bỏ qua. Khác: thay, chép bản cũ vào lịch sử.
    - Bản cũ là giá quy đổi và file có giá thật: thay, không tính là nguồn sửa dữ liệu.
    - Phiên đã lưu mà file không có: giữ lại và cảnh báo.
    """
    old = stored.set_index("date", drop=False)
    new = incoming.set_index("date", drop=False)
    common = new.index.intersection(old.index)
    before, after = old.loc[common], new.loc[common]

    differs = pd.Series(False, index=common)
    for column in (*VALUE_COLUMNS, "derived"):
        differs |= before[column].to_numpy() != after[column].to_numpy()
    changed = common[differs.to_numpy()]

    updated = new.loc[changed]
    history = old.loc[changed].assign(
        replaced_at=updated["ingested_at"],
        replaced_by_file_id=updated["file_id"],
    )
    was_derived = history["derived"].astype(bool) & ~updated["derived"].astype(bool)
    history["reason"] = was_derived.map({True: "derived_replaced", False: "source_revision"})

    # Phiên quy đổi vốn không có trong file giá gốc, nên không coi là bị mất.
    absent = old.index.difference(new.index)
    absent = absent[~old.loc[absent, "derived"].astype(bool).to_numpy()]
    missing = tuple(day.date() for day in absent.sort_values())

    warnings = []
    revised = [day.date() for day in history.index[history["reason"] == "source_revision"]]
    if revised:
        warnings.append(f"Nguồn sửa giá {len(revised)} phiên: {_listed(revised)}")
    if missing:
        warnings.append(
            f"File mới thiếu {len(missing)} phiên đã lưu (vẫn giữ): {_listed(list(missing))}"
        )
    return BarChanges(
        inserted=new.loc[new.index.difference(old.index)].reset_index(drop=True),
        updated=updated.reset_index(drop=True),
        history=history.reset_index(drop=True),
        unchanged=len(common) - len(changed),
        missing=missing,
        warnings=tuple(warnings),
    )
