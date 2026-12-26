"""`AnalysisContext`: thứ duy nhất một phương pháp phân tích được đọc (F5.01).

Mọi dữ liệu trả ra đều kết thúc tại `as_of`. Ngữ cảnh không giữ kho dữ liệu hay kết nối mạng.
"""

from collections.abc import Collection, Mapping, Sequence
from datetime import date
from typing import Any, Protocol, Self

import pandas as pd

from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.errors import LookAheadError
from stock_analysis.core.extra_data import ExtraData, cut_extra
from stock_analysis.core.linear_model import LinearModel
from stock_analysis.core.models import CorporateAction


class IndicatorProvider(Protocol):
    """Nơi tính chỉ báo, do `indicators/engine.py` cài đặt."""

    def compute(
        self, symbol: str, indicator_id: str, bars: pd.DataFrame, **params: Any
    ) -> pd.DataFrame: ...


class AnalysisContext:
    """Dữ liệu chỉ đọc mà một phương pháp phân tích được dùng cho mã và ngày `as_of`.

    Đọc ngày sau `as_of` gây `LookAheadError`.
    """

    def __init__(
        self,
        *,
        symbol: str,
        as_of: date,
        horizons: Sequence[str],
        bars: pd.DataFrame,
        index_bars: pd.DataFrame,
        indicators: IndicatorProvider,
        models: Mapping[str, LinearModel] | None = None,
        extra: ExtraData | None = None,
    ) -> None:
        """`bars` đã điều chỉnh bằng sự kiện ≤ `as_of`, xếp theo ngày, có cột `date`.

        `bars` được phép dài hơn `as_of` (cả đoạn giữa hai sự kiện): chỉ báo tính một lần trên
        đó rồi cắt, vì mọi chỉ báo chỉ dùng dữ liệu đến dòng hiện tại.

        `models` là mô hình đã học của từng khung, nếu có. `extra` là dữ liệu bổ sung của mã; ngữ
        cảnh tự cắt tại `as_of`.
        """
        self._symbol = symbol
        self._as_of = as_of
        self._horizons = tuple(horizons)
        self._segment = bars
        limit = pd.Timestamp(as_of)
        self._length = int(bars["date"].searchsorted(limit, side="right"))
        self._bars = bars.iloc[: self._length]
        self._index_bars = index_bars.iloc[
            : int(index_bars["date"].searchsorted(limit, side="right"))
        ]
        self._indicators = indicators
        self._models = dict(models or {})
        self._extra = ExtraData() if extra is None else cut_extra(extra, as_of)

    @classmethod
    def from_raw(
        cls,
        *,
        symbol: str,
        as_of: date,
        horizons: Sequence[str],
        bars: pd.DataFrame,
        actions: Collection[CorporateAction],
        index_bars: pd.DataFrame,
        indicators: IndicatorProvider,
        models: Mapping[str, LinearModel] | None = None,
        extra: ExtraData | None = None,
    ) -> Self:
        """Từ giá gốc: điều chỉnh bằng đúng những sự kiện đã biết tại `as_of`."""
        return cls(
            symbol=symbol,
            as_of=as_of,
            horizons=horizons,
            bars=adjust_series(bars, actions, as_of=as_of),
            index_bars=index_bars,
            indicators=indicators,
            models=models,
            extra=extra,
        )

    @property
    def symbol(self) -> str:
        return self._symbol

    @property
    def as_of(self) -> date:
        return self._as_of

    @property
    def horizons(self) -> tuple[str, ...]:
        return self._horizons

    @property
    def bars(self) -> pd.DataFrame:
        """Giá đã điều chỉnh của các phiên ≤ `as_of`."""
        # Bản sao nông: nhờ copy-on-write, phương pháp sửa nó cũng không đổi ngữ cảnh.
        return self._bars.copy(deep=False)

    @property
    def index_bars(self) -> pd.DataFrame:
        """Chỉ số tham chiếu đến `as_of`."""
        return self._index_bars.copy(deep=False)

    @property
    def extra(self) -> ExtraData:
        """Dữ liệu bổ sung đã biết tại `as_of`; rỗng khi không có."""
        return self._extra

    def bar(self, day: date) -> pd.Series:
        """Giá của một phiên. Ngày sau `as_of` là lỗi; ngày không có giá là `KeyError`."""
        return self._row(self._bars, day)

    def index_bar(self, day: date) -> pd.Series:
        return self._row(self._index_bars, day)

    def indicator(self, indicator_id: str, **params: Any) -> pd.DataFrame:
        """Chỉ báo của các phiên ≤ `as_of`."""
        values = self._indicators.compute(self._symbol, indicator_id, self._segment, **params)
        return values.iloc[: self._length]

    def model(self, horizon: str) -> LinearModel | None:
        """Mô hình đã học của khung. Mô hình có mốc học sau `as_of` coi như chưa có."""
        found = self._models.get(horizon)
        return found if found is not None and found.cutoff <= self._as_of else None

    def _row(self, bars: pd.DataFrame, day: date) -> pd.Series:
        if day > self._as_of:
            raise LookAheadError(
                f"Đọc dữ liệu ngày {day} khi đang phân tích ngày {self._as_of}",
                symbol=self._symbol,
                date=self._as_of,
            )
        found = bars[bars["date"] == pd.Timestamp(day)]
        if found.empty:
            raise KeyError(day)
        return found.iloc[0]
