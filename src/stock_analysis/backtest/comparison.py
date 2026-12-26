"""So cặp champion và challenger bằng Brier (spec 003, US1).

Brier là sai số xác suất, thấp hơn là tốt hơn. Hai mô hình chỉ được so ở cùng mã, ngày và khung.
“Mức cải thiện” là Brier của champion trừ Brier của challenger, nên số dương nghĩa là challenger
tốt hơn. Hàm thuần; backtest và shadow dùng chung.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from stock_analysis.backtest.bootstrap import interval
from stock_analysis.backtest.metrics_probability import brier_rows
from stock_analysis.backtest.significance import paired_bootstrap_p
from stock_analysis.backtest.training import CLASSES

KEYS = ["symbol", "horizon", "as_of_date"]
# Ngưỡng càng nhỏ càng cần nhiều mẫu: dưới ngưỡng phải còn chỗ cho khoảng 20 mẫu.
_SAMPLES_AT_THRESHOLD = 20
_BATCH = 1000


@dataclass(frozen=True)
class HorizonComparison:
    """Kết quả của một khung. `ci` là khoảng tin cậy hai phía của mức cải thiện.

    `enough` sai khi có ít hơn số phiên tối thiểu; khi đó `significant` luôn sai. Không có cặp nào
    thì `improvement`, `ci` và `p` đều trống.
    """

    sessions: int
    pairs: int
    enough: bool
    improvement: float | None
    ci: tuple[float, float] | None
    p: float | None
    significant: bool
    block: int
    samples: int


@dataclass(frozen=True)
class ShadowComparison:
    """Kết quả shadow của một challenger, dùng chung cho cổng promotion, báo cáo và dashboard.

    Chỉ tính các phiên sau `after`. `learned` đúng khi chỉ đếm từ lúc có bản mô hình được duyệt.
    `horizons` rỗng khi không so được, ví dụ thí nghiệm chưa đăng ký ngưỡng.
    """

    model_spec_version: str
    experiment_id: str
    after: date | None = None
    min_sessions: int = 0
    margin: float = 0.0
    learned: bool = False
    horizons: Mapping[str, HorizonComparison] = field(default_factory=dict)
    # Các khung mà vài chục phiên chỉ chứa rất ít kỳ dự báo độc lập.
    long_horizons: tuple[str, ...] = ()


def with_brier(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Khóa và Brier của các dự báo đã có nhãn thật (các cột của `engine.COLUMNS`)."""
    known = forecasts[forecasts["actual"].notna()]
    truth = np.array([CLASSES.index(label) for label in known["actual"]], dtype=np.int64)
    points = known[["p_up", "p_side", "p_down"]].to_numpy(dtype=float)
    return known[KEYS].assign(brier=brier_rows(truth, points))


def pair_improvements(
    champion: pd.DataFrame, challenger: pd.DataFrame, *, after: date | None = None
) -> pd.DataFrame:
    """Mức cải thiện của từng cặp cùng mã, ngày, khung, xếp theo ngày.

    `after` là ngày đăng ký thí nghiệm: chỉ tính các ngày sau nó.
    """
    pairs = champion.merge(
        challenger, on=KEYS, suffixes=("_champion", "_challenger"), validate="one_to_one"
    )
    if after is not None:
        # Mảng kiểu bool rõ ràng: danh sách rỗng sẽ bị hiểu là chọn không cột nào.
        pairs = pairs[np.array([day > after for day in pairs["as_of_date"]], dtype=bool)]
    pairs = pairs.assign(improvement=pairs["brier_champion"] - pairs["brier_challenger"])
    return pairs.sort_values(["as_of_date", "symbol"]).reset_index(drop=True)


def threshold_for(alpha: float, *, variants: int, horizons: int) -> float:
    """Ngưỡng của `p`, chặt dần khi đã thử nhiều biến thể."""
    return alpha / (max(variants, 1) * horizons)


def samples_needed(threshold: float, *, at_least: int) -> int:
    # Làm tròn trước để sai số số thực không cộng thêm một mẫu.
    return max(at_least, math.ceil(round(_SAMPLES_AT_THRESHOLD / threshold, 6)))


def block_means(
    totals: np.ndarray,
    counts: np.ndarray,
    *,
    block: int,
    samples: int,
    seed: int,
    batch: int = _BATCH,
) -> np.ndarray:
    """Trung bình của từng mẫu bootstrap theo khối ngày: tổng `totals` chia tổng `counts`.

    Lấy đúng các khối mà `bootstrap.block_weights` lấy với cùng `seed`, nhưng cộng bằng tổng dồn
    theo từng lô nên không giữ bảng `(samples, n_days)` trong bộ nhớ. Cỡ lô không đổi kết quả.
    """
    n_days = len(totals)
    if not n_days:
        return np.full(samples, np.nan)
    length = min(block, n_days)
    blocks = math.ceil(n_days / length)
    # Khối cuối bị cắt để mỗi mẫu có đúng `n_days` ngày.
    sizes = np.full(blocks, length)
    sizes[-1] = n_days - length * (blocks - 1)
    # Nối chuỗi với chính nó vì khối xoay vòng ở cuối chuỗi.
    running = [
        np.concatenate([[0.0], np.cumsum(np.concatenate([values, values]))])
        for values in (totals, counts)
    ]
    generator = np.random.default_rng(seed)
    found = np.empty(samples)
    for first in range(0, samples, batch):
        size = min(batch, samples - first)
        starts = generator.integers(0, n_days, size=(size, blocks))
        total, count = ((sums[starts + sizes] - sums[starts]).sum(axis=1) for sums in running)
        found[first : first + size] = total / count
    return found


def compare(
    champion: pd.DataFrame,
    challenger: pd.DataFrame,
    *,
    horizons: Mapping[str, int],
    threshold: float,
    samples: int,
    seed: int,
    confidence: float,
    block_multiple: int = 1,
    min_sessions: int = 1,
    after: date | None = None,
) -> dict[str, HorizonComparison]:
    """So hai bảng `with_brier` theo từng khung.

    Khối bootstrap dài `block_multiple × số phiên của khung`. Shadow dùng 1, vì khối dài hơn sẽ
    dài hơn cả chuỗi 60 phiên; backtest dùng `backtest.bootstrap.block_multiple`.
    """
    pairs = pair_improvements(champion, challenger, after=after)
    drawn = samples_needed(threshold, at_least=samples)
    found = {}
    for name, ahead in horizons.items():
        own = pairs[pairs["horizon"] == name]
        by_day = own.groupby("as_of_date", sort=True)["improvement"].agg(["sum", "count"])
        block, enough = block_multiple * ahead, len(by_day) >= max(min_sessions, 1)
        if by_day.empty:
            found[name] = HorizonComparison(0, 0, False, None, None, None, False, block, drawn)
            continue
        means = block_means(
            by_day["sum"].to_numpy(dtype=float),
            by_day["count"].to_numpy(dtype=float),
            block=block,
            samples=drawn,
            seed=seed,
        )
        limits, p = interval(means, confidence), paired_bootstrap_p(means)
        found[name] = HorizonComparison(
            sessions=len(by_day),
            pairs=len(own),
            enough=enough,
            improvement=float(own["improvement"].mean()),
            ci=None if limits is None else (limits[0], limits[1]),
            p=p,
            significant=enough and p < threshold,
            block=block,
            samples=drawn,
        )
    return found
