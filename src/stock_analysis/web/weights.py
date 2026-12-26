"""Trang diễn biến trọng số qua các mốc học (spec 003, US5). Chỉ đọc."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from stock_analysis.core.challenger import open_challengers
from stock_analysis.core.learned import LearnedState, StateStatus, state_statuses
from stock_analysis.core.models import ForecastRole
from stock_analysis.core.ports import ChallengerRepository, LearnedStateRepository
from stock_analysis.reporting.periodic_report import by_cutoff


class WeightsRepository(LearnedStateRepository, ChallengerRepository, Protocol):
    """Những gì trang trọng số cần."""


@dataclass(frozen=True)
class WeightRow:
    """Trọng số tại một mốc học. Phương pháp chưa có ở mốc đó thì không có khóa."""

    cutoff: date
    state_id: str
    status: StateStatus
    weights: Mapping[str, float]


@dataclass(frozen=True)
class HorizonWeights:
    """Một khung: mọi phương pháp từng có trọng số, và các mốc học, cũ nhất trước."""

    horizon: str
    methods: tuple[str, ...]
    rows: tuple[WeightRow, ...]


@dataclass(frozen=True)
class SpecWeights:
    """Một mô hình. `horizons` rỗng khi mô hình đó chưa học lần nào."""

    model_spec_version: str
    role: ForecastRole
    horizons: tuple[HorizonWeights, ...]


@dataclass(frozen=True)
class WeightsView:
    """Champion trước, rồi các challenger đang mở."""

    sections: tuple[SpecWeights, ...]


def _horizons(
    states: Sequence[LearnedState], statuses: Mapping[str, StateStatus]
) -> tuple[HorizonWeights, ...]:
    refits = by_cutoff(states)
    names = sorted({name for state in refits for name in state.params})
    found = []
    for name in names:
        rows = tuple(
            WeightRow(
                state.cutoff,
                state.state_id,
                statuses.get(state.state_id, "pending"),
                state.params[name].weights,
            )
            for state in refits
            if name in state.params
        )
        methods = tuple(sorted({method for row in rows for method in row.weights}))
        found.append(HorizonWeights(name, methods, rows))
    return tuple(found)


def weights_view(*, repository: WeightsRepository, champion_spec: str) -> WeightsView:
    statuses = state_statuses(repository.load_state_events())
    running = open_challengers(repository.load_challengers(), repository.load_challenger_events())
    specs: list[tuple[str, ForecastRole]] = [(champion_spec, "champion")]
    specs += [(item.model_spec_version, "challenger") for item in running]
    return WeightsView(
        tuple(
            SpecWeights(
                spec,
                role,
                _horizons(repository.load_learned_states(model_spec_version=spec), statuses),
            )
            for spec, role in specs
        )
    )
