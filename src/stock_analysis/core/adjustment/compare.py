"""So giá tự điều chỉnh với giá điều chỉnh của CafeF (F3.03 bước 6, FR-015).

Một sự kiện sai làm lệch mọi phiên trước đó, nên chỗ lệch giá được gom theo **ngày tỷ số giữa
hai giá thay đổi**, không liệt kê từng phiên. Phiên quy đổi không được so, vì giá của chúng
suy ra từ chính giá điều chỉnh. Sự kiện suy ra không kiểm được bằng phép so này nên được liệt
kê riêng.
"""

from collections.abc import Collection

import numpy as np
import pandas as pd

from stock_analysis.core.models import AdjustmentMismatch, CorporateAction

INFERRED_EXPLANATION = "Hệ số suy ra từ giá điều chỉnh của CafeF, chưa xác minh"


def compare_adjusted(
    own: pd.DataFrame,
    source: pd.DataFrame,
    actions: Collection[CorporateAction],
    *,
    mismatch_threshold: float,
    change_tolerance: float,
) -> list[AdjustmentMismatch]:
    """Chỗ lệch của một mã, xếp theo ngày.

    `own` là kết quả của `adjust_series`, `source` là giá điều chỉnh của nguồn.
    `change_tolerance` là mức đổi tỷ số nhỏ nhất được coi là một lần thay đổi.
    """
    if own.empty:
        return []
    symbol = str(own["symbol"].iloc[0])
    found = _inferred(symbol, own, actions)
    if not source.empty:
        found += _missing_days(symbol, own, source)
        found += _price_mismatches(symbol, own, source, mismatch_threshold, change_tolerance)
    return sorted(found, key=lambda m: (m.change_date, m.kind))


def _inferred(
    symbol: str, own: pd.DataFrame, actions: Collection[CorporateAction]
) -> list[AdjustmentMismatch]:
    factors: dict[pd.Timestamp, float] = {}
    for action in actions:
        if action.factor is not None:
            day = pd.Timestamp(action.ex_date)
            factors[day] = factors.get(day, 1.0) * action.factor
    result = []
    for day, factor in factors.items():
        affected = int((own["date"] < day).sum())
        if affected == 0 or day > own["date"].max():
            continue
        result.append(
            AdjustmentMismatch(
                symbol=symbol,
                change_date=day.date(),
                kind="inferred",
                own_factor=factor,
                source_factor=factor,
                affected_sessions=affected,
                explanation=INFERRED_EXPLANATION,
            )
        )
    return result


def _missing_days(symbol: str, own: pd.DataFrame, source: pd.DataFrame) -> list[AdjustmentMismatch]:
    """Phiên chỉ có ở một bên, tính từ phiên đầu tiên của giá tự điều chỉnh."""
    mine = set(own["date"])
    theirs = set(source.loc[source["date"] >= own["date"].min(), "date"])
    return [
        AdjustmentMismatch(
            symbol=symbol, change_date=day.date(), kind="missing_day", affected_sessions=1
        )
        for day in sorted(mine ^ theirs)
    ]


def _price_mismatches(
    symbol: str,
    own: pd.DataFrame,
    source: pd.DataFrame,
    threshold: float,
    tolerance: float,
) -> list[AdjustmentMismatch]:
    if "derived" in own.columns:
        own = own[~own["derived"].astype(bool)]
    both = own.merge(source[["date", "close"]], on="date", suffixes=("", "_source"))
    both = both[(both["close"] > 0) & (both["close_source"] > 0)].sort_values("date")
    if both.empty:
        return []
    days = both["date"].to_numpy()
    mine = both["close"].to_numpy(dtype="float64")
    theirs = both["close_source"].to_numpy(dtype="float64")
    factor = both["adj_factor"].to_numpy(dtype="float64")

    ratio = mine / theirs
    bad = np.flatnonzero(np.abs(ratio - 1) > threshold)
    changes = np.flatnonzero(np.abs(ratio[1:] / ratio[:-1] - 1) > tolerance) + 1
    # Mỗi phiên lệch thuộc về lần thay đổi đầu tiên sau nó.
    groups = np.searchsorted(changes, bad, side="right")

    # Tỷ số điều chỉnh / gốc của nguồn; giá gốc suy lại từ giá và hệ số của mình.
    source_ratio = theirs * factor / mine
    result = []
    for group in np.unique(groups):
        sessions = bad[groups == group]
        own_step: float | None = None
        source_step: float | None = None
        if group < len(changes):
            at = int(changes[group])
            own_step = float(factor[at - 1] / factor[at])
            source_step = float(source_ratio[at - 1] / source_ratio[at])
        else:
            at = int(sessions[-1])
        result.append(
            AdjustmentMismatch(
                symbol=symbol,
                change_date=pd.Timestamp(days[at]).date(),
                kind="price_mismatch",
                own_factor=own_step,
                source_factor=source_step,
                affected_sessions=len(sessions),
            )
        )
    return result
