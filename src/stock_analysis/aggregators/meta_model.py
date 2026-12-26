"""Cách tổng hợp `meta_model`: mô hình logistic học cách kết hợp tín hiệu (F6.06).

Đầu vào là điểm tăng và điểm giảm của từng phương pháp (trừ đi 1/3) cùng chế độ thị trường. Mô hình
được học ở `backtest/meta_learning.py` và chỉ dùng được sau khi có bản được duyệt.
"""

from collections.abc import Mapping, Sequence
from typing import Annotated, ClassVar, cast

from pydantic import Field

from stock_analysis.aggregators.frame import THIRD, signal_probs
from stock_analysis.aggregators.weighted_vote import WeightedVote, WeightedVoteParams
from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.linear_model import contributions, predict
from stock_analysis.core.models import REGIMES, Combination, Regime, Signal
from stock_analysis.core.ports import Aggregator, AggregatorExtras
from stock_analysis.core.regime import RegimeParams
from stock_analysis.registry import register_aggregator

# Đổi cách tính đầu vào thì tăng số này; mô hình học bằng bản cũ khi đó bị từ chối.
META_FEATURE_VERSION = "meta-1"
NO_MODEL = (
    "Meta-model chưa có bản nào được duyệt cho khung này nên không có dự báo. "
    "Bật `learning.enabled`, chờ bước học rồi duyệt bằng `sa state approve`"
)


class MetaModelParams(RegimeParams):
    """Tham số huấn luyện; ý nghĩa giống các tham số cùng tên của `ml_trend`."""

    l2: Annotated[float, Field(gt=0)] = 0.01
    max_iterations: Annotated[int, Field(ge=1)] = 50
    calibration_sessions: Annotated[int, Field(ge=20)] = 120
    min_train_sessions: Annotated[int, Field(ge=20)] = 250
    min_class_samples: Annotated[int, Field(ge=1)] = 30
    max_brier_excess: Annotated[float, Field(ge=0)] = 0.005


def meta_names(analyzers: Sequence[str]) -> tuple[str, ...]:
    """Tên các đầu vào khi dùng những phương pháp `analyzers` (đã xếp thứ tự)."""
    return (
        *(f"{name}.{side}" for name in analyzers for side in ("up", "down")),
        *(f"regime.{name}" for name in REGIMES),
    )


def meta_row(
    signals: Sequence[Signal], analyzers: Sequence[str], regime: Regime | None
) -> list[float]:
    """Đầu vào của một dự báo. Phương pháp không cho tín hiệu thì là 0, như khi không có ý kiến."""
    given = {signal.analyzer_id: signal for signal in signals if not signal.is_empty}
    row = []
    for name in analyzers:
        up, _, down = signal_probs(given[name]) if name in given else (THIRD,) * 3
        row += [up - THIRD, down - THIRD]
    return row + [float(name == regime) for name in REGIMES]


@register_aggregator("meta_model")
class MetaModel:
    """Mô hình học cách kết hợp tín hiệu của các phương pháp (F6.06)."""

    id = "meta_model"
    version = "1"
    Params = MetaModelParams
    needs_extras: ClassVar[bool] = True

    def __init__(self, params: MetaModelParams) -> None:
        self.params = params
        self.regime_params: RegimeParams = params
        self._vote = WeightedVote(WeightedVoteParams())

    def weights_for(
        self, weights: Mapping[str, float], extras: AggregatorExtras
    ) -> Mapping[str, float]:
        """Meta-model không dùng trọng số; giữ nguyên để ghi vào dự báo."""
        return weights

    def missing(self, extras: AggregatorExtras) -> str | None:
        """Chưa có mô hình được duyệt thì không được đoán thay."""
        return NO_MODEL if extras.params is None or extras.params.meta_model is None else None

    def before_learning(self) -> Aggregator:
        """Trong backtest, các ngày trước khi học được mô hình dùng bỏ phiếu."""
        return cast(Aggregator, self._vote)

    def combine(
        self,
        signals: Sequence[Signal],
        weights: Mapping[str, float],
        extras: AggregatorExtras | None = None,
    ) -> Combination:
        """Trọng số hiệu dụng của một phương pháp là độ lớn phần nó đẩy vào lớp được chọn."""
        model = None if extras is None or extras.params is None else extras.params.meta_model
        if extras is None or model is None:
            raise StockAnalysisError(NO_MODEL, step="aggregate")
        analyzers = sorted(weights)
        names, row = meta_names(analyzers), meta_row(signals, analyzers, extras.regime)
        points = predict(model, row, version=META_FEATURE_VERSION, names=names)
        pushes = dict(
            contributions(
                model, row, points.index(max(points)), version=META_FEATURE_VERSION, names=names
            )
        )
        return Combination(
            p_up=points[0],
            p_side=points[1],
            p_down=points[2],
            weights={
                signal.analyzer_id: 0.0
                if signal.is_empty
                else abs(pushes[f"{signal.analyzer_id}.up"] + pushes[f"{signal.analyzer_id}.down"])
                for signal in signals
            },
        )
