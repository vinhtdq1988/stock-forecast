"""Chạy các phương pháp cho một mã và một ngày: kiểm tra tín hiệu và cô lập lỗi."""

from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel

from stock_analysis.core.analyzer import run_analyzers
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Reason, Signal
from tests.helpers.analysis import context_at
from tests.helpers.bars import rising


class Stub:
    """Phương pháp giả: trả các tín hiệu do test định sẵn."""

    version = "1"
    Params = BaseModel

    def __init__(
        self,
        plugin_id: str,
        horizons: Sequence[str] = ("h5", "h20"),
        *,
        min_sessions: int = 1,
        error: Exception | None = None,
        **changes: Any,
    ) -> None:
        self.id = plugin_id
        self.requires = DataRequirements(min_sessions=min_sessions)
        self._horizons = horizons
        self._error = error
        self._changes = changes
        self.calls = 0

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        self.calls += 1
        if self._error is not None:
            raise self._error
        values: dict[str, Any] = {
            "symbol": ctx.symbol,
            "as_of_date": ctx.as_of,
            "analyzer_id": self.id,
            "analyzer_version": self.version,
            "direction": 1,
            "strength": 0.5,
            "confidence": 0.5,
            "rationale": [Reason(code="X", text="x")],
        }
        return [
            Signal.model_validate({**values, **self._changes, "horizon": horizon})
            for horizon in self._horizons
        ]


CONTEXT = context_at(rising(60))


def test_every_method_gives_its_signals() -> None:
    outcome = run_analyzers([Stub("a"), Stub("b")], CONTEXT)

    assert [(s.analyzer_id, s.horizon) for s in outcome.signals] == [
        ("a", "h5"),
        ("a", "h20"),
        ("b", "h5"),
        ("b", "h20"),
    ]
    assert outcome.errors == outcome.skipped == {}


def test_a_failing_method_does_not_stop_the_others() -> None:
    broken = Stub("broken", error=RuntimeError("hỏng"))

    outcome = run_analyzers([broken, Stub("b")], CONTEXT)

    assert {s.analyzer_id for s in outcome.signals} == {"b"}
    assert "hỏng" in outcome.errors["broken"]


def test_too_little_data_gives_a_reason_and_no_signal() -> None:
    hungry = Stub("hungry", min_sessions=61)

    outcome = run_analyzers([hungry], CONTEXT)

    assert outcome.signals == ()
    assert "61" in outcome.skipped["hungry"]
    assert hungry.calls == 0


def test_two_signals_for_one_horizon_are_rejected() -> None:
    outcome = run_analyzers([Stub("a", ("h5", "h5")), Stub("b")], CONTEXT)

    assert {s.analyzer_id for s in outcome.signals} == {"b"}
    assert "h5" in outcome.errors["a"]


def test_a_signal_about_something_else_is_rejected() -> None:
    wrong = [
        Stub("symbol", symbol="SSI"),
        Stub("horizon", ("h60",)),
        Stub("name", analyzer_id="other"),
    ]

    outcome = run_analyzers(wrong, CONTEXT)

    assert outcome.signals == ()
    assert sorted(outcome.errors) == ["horizon", "name", "symbol"]
