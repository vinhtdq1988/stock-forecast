"""Gọi chỉ báo theo `id` và tham số, có lưu đệm (F4.01).

Bộ đệm khóa theo mã, chỉ báo, tham số và mã băm của dữ liệu đầu vào, nên nhiều phương pháp
dùng chung một chỉ báo chỉ tính một lần.
"""

import hashlib
import json
from collections.abc import Mapping
from typing import Any

import pandas as pd

from stock_analysis.registry import BoundIndicator, Registry, default_registry


class IndicatorEngine:
    """Gọi chỉ báo theo `id` và tham số, có bộ nhớ đệm theo mã, tham số và mã băm dữ liệu."""

    def __init__(
        self,
        overrides: Mapping[str, Mapping[str, Any]] | None = None,
        *,
        registry: Registry | None = None,
    ) -> None:
        """`overrides` là mục `indicators` của cấu hình; sai `id` hoặc tham số là lỗi ngay."""
        self._registry = default_registry if registry is None else registry
        self._overrides = {name: dict(values) for name, values in (overrides or {}).items()}
        self._cache: dict[tuple[str, str, str, str], pd.DataFrame] = {}
        for indicator_id in self._overrides:
            self._bind(indicator_id, {})

    def _bind(self, indicator_id: str, params: Mapping[str, Any]) -> BoundIndicator:
        values = {**self._overrides.get(indicator_id, {}), **params}
        bound: BoundIndicator = self._registry.create("indicator", indicator_id, values)
        return bound

    def compute(
        self, symbol: str, indicator_id: str, bars: pd.DataFrame, **params: Any
    ) -> pd.DataFrame:
        """Các cột của chỉ báo trên `bars`, cùng chỉ mục với `bars`."""
        bound = self._bind(indicator_id, params)
        key = (
            symbol,
            indicator_id,
            json.dumps(dict(bound.params), sort_keys=True, default=str),
            _digest(bars, bound.definition.inputs),
        )
        if key not in self._cache:
            self._cache[key] = bound.compute(bars)
        # Bản sao nông: nhờ copy-on-write, người gọi sửa cũng không đổi bộ đệm.
        return self._cache[key].copy(deep=False)


def _digest(bars: pd.DataFrame, inputs: tuple[str, ...]) -> str:
    digest = hashlib.blake2b(digest_size=16)
    digest.update(pd.util.hash_pandas_object(bars[list(inputs)], index=True).to_numpy().tobytes())
    return digest.hexdigest()
