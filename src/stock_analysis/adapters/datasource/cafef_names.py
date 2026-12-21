"""Đổi qua lại giữa ngày, loại dữ liệu, địa chỉ và tên file của CafeF."""

import re
from datetime import date, datetime

from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import Dataset

# dataset -> (tiền tố tên zip, tiền tố tên CSV bên trong)
_PARTS: dict[Dataset, tuple[str, str]] = {
    "raw": ("CafeF.SolieuGD.Raw.Upto", "CafeF.RAW_HSX.Upto"),
    "adjusted": ("CafeF.SolieuGD.Upto", "CafeF.HSX.Upto"),
    "index": ("CafeF.Index.Upto", "CafeF.INDEX.Upto"),
}


def zip_name(dataset: Dataset, day: date) -> str:
    return f"{_PARTS[dataset][0]}{day:%d%m%Y}.zip"


def csv_name(dataset: Dataset, day: date) -> str:
    """Tên file CSV nằm trong zip. Mỗi zip giá còn có file của sàn khác, không dùng ở đây."""
    return f"{_PARTS[dataset][1]}{day:%d.%m.%Y}.csv"


def download_url(base_url: str, dataset: Dataset, day: date) -> str:
    return f"{base_url.rstrip('/')}/{day:%Y%m%d}/{zip_name(dataset, day)}"


def parse_zip_name(name: str) -> tuple[Dataset, date]:
    """Nhận ra loại dữ liệu và ngày `D` từ tên file nạp tay."""
    for dataset, (prefix, _) in _PARTS.items():
        match = re.fullmatch(rf"{re.escape(prefix)}(\d{{8}})\.zip", name)
        if match is None:
            continue
        try:
            day = datetime.strptime(match.group(1), "%d%m%Y").date()  # noqa: DTZ007 - chỉ lấy ngày
        except ValueError:
            break
        return dataset, day
    expected = ", ".join(f"{prefix}ddmmyyyy.zip" for prefix, _ in _PARTS.values())
    raise SourceDataError(f"Không nhận ra tên file “{name}”. Cần một trong: {expected}")
