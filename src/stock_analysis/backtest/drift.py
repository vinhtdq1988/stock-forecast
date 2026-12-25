"""Số đo drift: dữ liệu và tín hiệu gần đây khác giai đoạn đã học đến mức nào (FR-036).

Hàm thuần, không đọc kho. Mỗi số đo so các phiên gần nhất với phân phối tham chiếu bằng PSI (chỉ số
đo mức khác nhau giữa hai phân phối). Ngưỡng là một phân vị của chính số đo đó khi trượt một cửa sổ
cùng độ dài trên dữ liệu phát triển. Quy tắc ở `contracts/monitoring.md`.

Dữ liệu của một số đo là bảng có hai cột `day`, `value`: `value` là số thực với đặc trưng, là thứ tự
lớp với tín hiệu và nhãn dự báo.
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

from stock_analysis.backtest.training import CLASSES
from stock_analysis.core.models import Model

# Ít phiên hơn mức này thì phân phối quá thô để so.
MIN_SESSIONS = 20
BINS = 10
# Tỷ lệ của khoảng rỗng được nâng lên mức này để PSI không ra vô cực.
MIN_SHARE = 1e-4
FORECAST_PREFIX = "forecast:"
SIGNAL_PREFIX = "signal:"
FORECAST_SHARES = len(CLASSES)
# Lớp cuối của tín hiệu là “im lặng”: phương pháp không có ý kiến.
SIGNAL_SHARES = len(CLASSES) + 1
_SILENT = len(CLASSES)
_LOOKBACK = 20
_CLASS_OF_DIRECTION = {1: 0, 0: 1, -1: 2}

Observations = Mapping[str, pd.DataFrame]


class MetricReference(Model):
    """Phân phối tham chiếu của một số đo. `edges` trống khi số đo chia theo lớp."""

    edges: tuple[float, ...] | None
    shares: tuple[float, ...]
    limit: float
    windows: int = 0


@dataclass(frozen=True)
class Measured:
    """Kết quả đo một phiên; `value` và `limit` trống khi chưa có tham chiếu."""

    value: float | None
    limit: float | None
    exceeded: bool
    sessions: int


def _psi(actual: np.ndarray, reference: np.ndarray) -> np.ndarray:
    first = np.maximum(actual, MIN_SHARE)
    second = np.maximum(reference, MIN_SHARE)
    found: np.ndarray = ((first - second) * np.log(first / second)).sum(axis=-1)
    return found


def psi(actual: Sequence[float], reference: Sequence[float]) -> float:
    """`Σ (a − b) · ln(a / b)` của hai phân phối cùng số khoảng."""
    return float(_psi(np.asarray(actual, dtype=float), np.asarray(reference, dtype=float)))


def unlocked_spans(
    start: date, end: date, locked: Sequence[tuple[date, date]]
) -> list[tuple[date, date]]:
    """Các đoạn liền nhau trong `[start, end]` không chạm cửa sổ khóa."""
    found = []
    first = start
    for low, high in sorted(locked):
        if first <= end and first < low:
            found.append((first, min(end, low - timedelta(days=1))))
        first = max(first, high + timedelta(days=1))
    if first <= end:
        found.append((first, end))
    return found


def feature_observations(tables: Iterable[pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Đặc trưng dạng tỷ lệ của mọi mã, từ giá đã điều chỉnh. Giá trị không hữu hạn bị bỏ."""
    parts: dict[str, list[pd.DataFrame]] = {}
    for bars in tables:
        change = bars["close"].pct_change()
        volume = bars["volume"].astype(float)
        features = {
            "ret_1": change,
            "range_pct": (bars["high"] - bars["low"]) / bars["close"],
            "volume_ratio": volume / volume.rolling(_LOOKBACK).mean(),
            "vol_20": change.rolling(_LOOKBACK).std(),
        }
        days = bars["date"].dt.date
        for name, values in features.items():
            table = pd.DataFrame({"day": days, "value": values})
            parts.setdefault(f"feature:{name}", []).append(table[np.isfinite(table["value"])])
    return {name: pd.concat(found, ignore_index=True) for name, found in parts.items()}


def signal_observations(
    signals: pd.DataFrame, analyzers: Collection[str]
) -> dict[str, pd.DataFrame]:
    """Lớp tín hiệu của từng (phương pháp, khung): tăng, đi ngang, giảm, im lặng.

    `signals` có các cột `symbol`, `horizon`, `as_of_date`, `analyzer_id`, `direction`, `strength`,
    `confidence`. Phương pháp không cho dòng nào ở một (mã, ngày) thì tính là im lặng.
    """
    if signals.empty:
        return {}
    silent = (signals["strength"] == 0) | (signals["confidence"] == 0)
    codes = signals["direction"].astype(int).map(_CLASS_OF_DIRECTION).where(~silent, _SILENT)
    rows = signals.assign(value=codes, as_of_date=pd.to_datetime(signals["as_of_date"]).dt.date)
    found = {}
    for horizon, part in rows.groupby("horizon", sort=True):
        index = pd.MultiIndex.from_frame(part[["as_of_date", "symbol"]].drop_duplicates())
        for name in analyzers:
            own = part[part["analyzer_id"] == name].set_index(["as_of_date", "symbol"])["value"]
            values = own.reindex(index, fill_value=_SILENT).astype(int)
            found[f"{SIGNAL_PREFIX}{name}:{horizon}"] = pd.DataFrame(
                {"day": index.get_level_values(0), "value": values.to_numpy()}
            )
    return found


def forecast_observations(forecasts: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Nhãn dự báo của từng khung: tăng, đi ngang, giảm."""
    if forecasts.empty:
        return {}
    return {
        f"{FORECAST_PREFIX}{horizon}": pd.DataFrame(
            {
                "day": pd.to_datetime(part["as_of_date"]).dt.date.to_numpy(),
                "value": [CLASSES.index(label) for label in part["label"]],
            }
        )
        for horizon, part in forecasts.groupby("horizon", sort=True)
    }


def _codes(values: np.ndarray, edges: Sequence[float] | None) -> np.ndarray:
    if edges is None:
        return values.astype(np.int64)
    found: np.ndarray = np.searchsorted(np.asarray(edges), values.astype(float), side="right")
    return found


def _counts(table: pd.DataFrame, edges: Sequence[float] | None, size: int) -> np.ndarray:
    """Số quan sát theo (phiên, khoảng), phiên cũ nhất trước."""
    codes = _codes(table["value"].to_numpy(), edges)
    days = np.array(table["day"].tolist(), dtype="datetime64[D]")
    sessions, position = np.unique(days, return_inverse=True)
    counts = np.zeros((len(sessions), size))
    np.add.at(counts, (position, codes), 1)
    return counts


def _shares(counts: np.ndarray) -> np.ndarray:
    found: np.ndarray = counts / counts.sum(axis=-1, keepdims=True)
    return found


def build_reference(
    observations: Observations, *, window: int, quantile: float
) -> dict[str, MetricReference]:
    """Tham chiếu và ngưỡng của từng số đo từ dữ liệu phát triển.

    Số đo có ít phiên hơn `window` không có trong kết quả: chưa đặt được ngưỡng cho nó.
    """
    found = {}
    for name, table in observations.items():
        if table["day"].nunique() < window:
            continue
        edges: tuple[float, ...] | None = None
        if name.startswith(SIGNAL_PREFIX):
            size = SIGNAL_SHARES
        elif name.startswith(FORECAST_PREFIX):
            size = FORECAST_SHARES
        else:
            cuts = np.quantile(table["value"].astype(float), np.linspace(0, 1, BINS + 1)[1:-1])
            edges = tuple(float(value) for value in np.unique(cuts))
            size = len(edges) + 1
        counts = _counts(table, edges, size)
        shares = _shares(counts.sum(axis=0))
        total = np.vstack([np.zeros(size), counts.cumsum(axis=0)])
        values = _psi(_shares(total[window:] - total[:-window]), shares)
        found[name] = MetricReference(
            edges=edges,
            shares=tuple(float(value) for value in shares),
            limit=float(np.quantile(values, quantile)),
            windows=len(values),
        )
    return found


def measure(table: pd.DataFrame, reference: MetricReference | None) -> Measured | None:
    """Số đo của các phiên trong `table`; `None` khi có ít hơn `MIN_SESSIONS` phiên."""
    sessions = int(table["day"].nunique())
    if sessions < MIN_SESSIONS:
        return None
    if reference is None:
        return Measured(None, None, False, sessions)
    counts = _counts(table, reference.edges, len(reference.shares)).sum(axis=0)
    value = float(_psi(_shares(counts), np.asarray(reference.shares)))
    return Measured(value, reference.limit, value > reference.limit, sessions)


def trailing_streak(exceeded: Sequence[bool]) -> int:
    """Số phiên vượt ngưỡng liên tiếp tính từ phiên cuối; đứt một phiên thì đếm lại."""
    count = 0
    for value in reversed(exceeded):
        if not value:
            break
        count += 1
    return count
