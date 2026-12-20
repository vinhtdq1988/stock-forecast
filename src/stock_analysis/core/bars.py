"""Bảng giá chuẩn (F0.07 (a)), dùng chung giữa adapter và lõi.

Đơn vị là đồng. `date` là ngày giao dịch, không kèm giờ và múi giờ. Hàm kiểm tra chỉ xét
cột và kiểu: giá trị của nguồn được giữ nguyên, kể cả khi bốn mức giá không hợp lệ. Việc đó
do các quy tắc chất lượng xét.
"""

import re

import pandas as pd
from pandas.api import types

from stock_analysis.core.errors import SourceDataError

PRICE_COLUMNS = ("open", "high", "low", "close")
# Cột bắt buộc. `value` (giá trị giao dịch) không bắt buộc vì không phải nguồn nào cũng có.
BAR_COLUMNS = (
    "symbol",
    "date",
    *PRICE_COLUMNS,
    "volume",
    "derived",
    "source",
    "ingested_at",
)
_SYMBOL = re.compile(r"[A-Z0-9]+")


def _is_number(column: pd.Series) -> bool:
    return types.is_numeric_dtype(column) and not types.is_bool_dtype(column)


def _problem(name: str, column: pd.Series) -> str | None:
    """Lý do cột `name` sai kiểu, hoặc `None` nếu đạt."""
    if name == "value":
        if column.isna().all() or _is_number(column):
            return None
        return "phải là số hoặc để trống"
    if column.isna().any():
        return "không được để trống"
    if name == "symbol":
        ok = all(isinstance(v, str) and _SYMBOL.fullmatch(v) for v in column)
        return None if ok else "phải là mã viết hoa"
    if name == "date":
        ok = types.is_datetime64_dtype(column) and (column.dt.normalize() == column).all()
        return None if ok else "phải là ngày, không kèm giờ hay múi giờ"
    if name in PRICE_COLUMNS:
        return None if _is_number(column) else "phải là số"
    if name == "volume":
        return None if types.is_integer_dtype(column) else "phải là số nguyên"
    if name == "derived":
        return None if types.is_bool_dtype(column) else "phải là đúng hoặc sai"
    if name == "source":
        return None if all(isinstance(v, str) and v for v in column) else "phải là chuỗi"
    ok = isinstance(column.dtype, pd.DatetimeTZDtype)
    return None if ok else "phải là thời điểm có múi giờ"


def validate_bars(frame: pd.DataFrame) -> pd.DataFrame:
    """Trả lại chính `frame` nếu đúng schema, ngược lại báo `SourceDataError`.

    Cột thừa (ví dụ `file_id`) được phép có.
    """
    missing = [name for name in BAR_COLUMNS if name not in frame.columns]
    if missing:
        raise SourceDataError(f"Bảng giá thiếu cột: {', '.join(missing)}")
    checked = [*BAR_COLUMNS, *(["value"] if "value" in frame.columns else [])]
    problems = [f"{name} {reason}" for name in checked if (reason := _problem(name, frame[name]))]
    if problems:
        raise SourceDataError(f"Bảng giá sai kiểu: {'; '.join(problems)}")
    return frame
