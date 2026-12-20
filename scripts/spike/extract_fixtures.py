"""Cắt dữ liệu mẫu cho test từ bộ file CafeF thật ngày 18/12/2026.

    uv run python scripts/spike/extract_fixtures.py --dataset raw

Đây là script dùng một lần (spike), không phải một phần của sản phẩm.

Chỉ giữ 5 mã và VNINDEX, gồm:

- Đoạn liên tục 03/01/2023–28/06/2024.
- 5 phiên trước và 5 phiên sau mỗi trường hợp ở bảng “Đặc điểm đã biết” của
  `specs/001-trend-forecast-poc/contracts/cafef-files.md`: phiên bị thiếu, bốn mức giá
  không hợp lệ và ngày sự kiện từ năm 2015.

Ba file dùng chung một tập (mã, ngày). Dòng được giữ nguyên nội dung và thứ tự của file gốc.
"""

import argparse
import io
import sys
import zipfile
from bisect import bisect_left
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = ROOT / "data" / "raw" / "cafef" / "20261218"
OUTPUT_DIR = ROOT / "tests" / "fixtures" / "cafef"

# dataset -> (file zip, file CSV của sàn HOSE nằm trong zip)
FILES = {
    "raw": ("CafeF.SolieuGD.Raw.Upto18122026.zip", "CafeF.RAW_HSX.Upto18.12.2026.csv"),
    "adjusted": ("CafeF.SolieuGD.Upto18122026.zip", "CafeF.HSX.Upto18.12.2026.csv"),
    "index": ("CafeF.Index.Upto18122026.zip", "CafeF.INDEX.Upto18.12.2026.csv"),
}
SYMBOLS = ("MBB", "SSI", "STB", "VCB", "VNM")
INDEX_CODE = "VNINDEX"

CONTINUOUS = ("20230103", "20240628")
CASES_FROM = "20150101"
NEIGHBOURS = 5
# Ngưỡng nhận ra ngày sự kiện, như `corporate_actions.inferred_min_change`.
EVENT_MIN_CHANGE = 0.002
# Phiên thiếu đã biết; `None` nghĩa là cả 5 mã.
MISSING_SESSIONS: tuple[tuple[str, tuple[str, ...] | None], ...] = (
    ("20250203", None),
    ("20180417", ("STB",)),
    ("20250814", ("VCB", "VNM")),
)
# Sự kiện được nêu đích danh trong `research.md` R6.
NAMED_DAYS = (("MBB", "20210712"), ("VCB", "20250312"))

# (mã, ngày dạng yyyymmdd) -> dòng nguyên bản
Rows = dict[tuple[str, str], str]


def read_rows(dataset: str, codes: tuple[str, ...]) -> tuple[str, Rows]:
    """Đọc dòng tiêu đề và các dòng của `codes`, giữ nguyên thứ tự trong file."""
    zip_name, csv_name = FILES[dataset]
    wanted = set(codes)
    rows: Rows = {}
    with zipfile.ZipFile(SOURCE_DIR / zip_name) as archive, archive.open(csv_name) as handle:
        lines = io.TextIOWrapper(handle, encoding="utf-8-sig", newline="")
        header = next(lines).rstrip("\r\n")
        for line in lines:
            symbol, _, rest = line.partition(",")
            if symbol in wanted:
                rows[symbol, rest[:8]] = line.rstrip("\r\n")
    return header, rows


def prices(row: str) -> tuple[float, float, float, float]:
    """Bốn mức giá của một dòng: mở, cao, thấp, đóng."""
    open_, high, low, close = (float(value) for value in row.split(",")[2:6])
    return open_, high, low, close


def invalid_price_days(raw: Rows) -> list[tuple[str, str]]:
    """Các (mã, ngày) có bốn mức giá không hợp lệ."""
    found = []
    for (symbol, day), row in raw.items():
        open_, high, low, close = prices(row)
        bad = min(open_, high, low, close) <= 0 or high < max(open_, close, low)
        if day >= CASES_FROM and (bad or low > min(open_, close)):
            found.append((symbol, day))
    return found


def event_days(raw: Rows, adjusted: Rows) -> list[tuple[str, str]]:
    """Các (mã, ngày) mà tỷ số giá điều chỉnh / giá gốc đổi quá ngưỡng."""
    found = []
    for symbol in SYMBOLS:
        previous = None
        for day in sorted(d for s, d in raw.keys() & adjusted.keys() if s == symbol):
            ratio = prices(adjusted[symbol, day])[3] / prices(raw[symbol, day])[3]
            changed = previous is not None and abs(previous / ratio - 1) > EVENT_MIN_CHANGE
            if changed and day >= CASES_FROM:
                found.append((symbol, day))
            previous = ratio
    return found


def window(sessions: list[str], day: str) -> list[str]:
    """`day` cùng `NEIGHBOURS` phiên mỗi bên, tính theo lịch phiên của VNINDEX."""
    position = bisect_left(sessions, day)
    return sessions[max(position - NEIGHBOURS, 0) : position + NEIGHBOURS + 1]


def select(raw: Rows, adjusted: Rows, sessions: list[str]) -> set[tuple[str, str]]:
    """Tập (mã, ngày) cần giữ."""
    cases = [*invalid_price_days(raw), *event_days(raw, adjusted), *NAMED_DAYS]
    for day, symbols in MISSING_SESSIONS:
        cases += [(symbol, day) for symbol in symbols or SYMBOLS]

    first, last = CONTINUOUS
    keep = {(symbol, day) for symbol in SYMBOLS for day in sessions if first <= day <= last}
    keep |= {(symbol, near) for symbol, day in cases for near in window(sessions, day)}
    return keep


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0] if __doc__ else None)
    parser.add_argument("--dataset", required=True, choices=sorted(FILES))
    dataset = parser.parse_args().dataset

    index_header, index_rows = read_rows("index", (INDEX_CODE,))
    raw_header, raw_rows = read_rows("raw", SYMBOLS)
    adjusted_header, adjusted_rows = read_rows("adjusted", SYMBOLS)
    keep = select(raw_rows, adjusted_rows, sorted(day for _, day in index_rows))

    if dataset == "index":
        dates = {day for _, day in keep}
        header, rows = index_header, index_rows
        lines = [row for (_, day), row in rows.items() if day in dates]
    else:
        header, rows = (
            (raw_header, raw_rows) if dataset == "raw" else (adjusted_header, adjusted_rows)
        )
        lines = [row for key, row in rows.items() if key in keep]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{dataset}.csv"
    content = "".join(f"{line}\r\n" for line in [header, *lines])
    path.write_bytes(content.encode("utf-8-sig"))
    print(f"{path.relative_to(ROOT)}: {len(lines)} dòng, {path.stat().st_size} byte")
    return 0


if __name__ == "__main__":
    sys.exit(main())
