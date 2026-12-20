"""Đóng dữ liệu mẫu thành file zip giống file tải từ CafeF, cho một ngày `D` bất kỳ.

Tên file và định dạng theo `specs/001-trend-forecast-poc/contracts/cafef-files.md`.
"""

import zipfile
from collections.abc import Collection
from datetime import date
from pathlib import Path
from typing import Literal

Dataset = Literal["raw", "adjusted", "index"]

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "cafef"

_ZIP_NAMES: dict[Dataset, str] = {
    "raw": "CafeF.SolieuGD.Raw.Upto{day:%d%m%Y}.zip",
    "adjusted": "CafeF.SolieuGD.Upto{day:%d%m%Y}.zip",
    "index": "CafeF.Index.Upto{day:%d%m%Y}.zip",
}
_CSV_NAMES: dict[Dataset, str] = {
    "raw": "CafeF.RAW_HSX.Upto{day:%d.%m.%Y}.csv",
    "adjusted": "CafeF.HSX.Upto{day:%d.%m.%Y}.csv",
    "index": "CafeF.INDEX.Upto{day:%d.%m.%Y}.csv",
}
# Thời điểm cố định trong zip, để cùng nội dung luôn cho cùng mã băm.
_FIXED_TIMESTAMP = (2020, 1, 1, 0, 0, 0)


def zip_name(dataset: Dataset, upto: date) -> str:
    """Tên file zip của CafeF cho ngày `upto`."""
    return _ZIP_NAMES[dataset].format(day=upto)


def csv_name(dataset: Dataset, upto: date) -> str:
    """Tên file CSV nằm trong zip cho ngày `upto`."""
    return _CSV_NAMES[dataset].format(day=upto)


def build_zip(
    dataset: Dataset,
    upto: date,
    dest_dir: Path,
    *,
    start: date | None = None,
    exclude: Collection[tuple[str, date]] = (),
    fixtures_dir: Path = FIXTURES_DIR,
) -> Path:
    """Lấy các dòng có ngày từ `start` đến `upto`, đóng thành zip trong `dest_dir`.

    `exclude` bỏ từng cặp (mã, ngày), để giả lập phiên thiếu. Dòng giữ nguyên thứ tự và
    nội dung của file mẫu. Trả về đường dẫn file zip. Báo lỗi nếu không còn dòng nào,
    vì khi đó test thường đã chọn sai khoảng ngày.
    """
    text = (fixtures_dir / f"{dataset}.csv").read_text(encoding="utf-8-sig")
    header, *rows = text.splitlines()
    excluded = {(symbol, f"{day:%Y%m%d}") for symbol, day in exclude}
    first = f"{start:%Y%m%d}" if start is not None else ""
    last = f"{upto:%Y%m%d}"

    kept = []
    for row in rows:
        symbol, day, _ = row.split(",", 2)
        if first <= day <= last and (symbol, day) not in excluded:
            kept.append(row)
    if not kept:
        raise ValueError(f"file mẫu {dataset}.csv không có dòng nào từ {start} đến {upto}")

    content = "".join(f"{line}\r\n" for line in [header, *kept]).encode("utf-8-sig")
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / zip_name(dataset, upto)
    entry = zipfile.ZipInfo(csv_name(dataset, upto), date_time=_FIXED_TIMESTAMP)
    entry.compress_type = zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(entry, content)
    return path
