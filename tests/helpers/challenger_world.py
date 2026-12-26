"""Nhiều tháng dự báo của champion, có hoặc không có một challenger chạy song song.

Hai kho dựng bởi `fill` chỉ khác nhau ở các dòng của challenger, nên mọi đầu ra chính của hai kho
phải giống hệt nhau.
"""

from collections.abc import Sequence
from datetime import date, timedelta

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.challenger import Challenger, ChallengerEvent
from stock_analysis.core.models import (
    ALL_SYMBOLS,
    BaselineOutcome,
    ConfigVersion,
    Experiment,
    Forecast,
    ForecastLabel,
    ForecastOutcome,
    OutcomeBatch,
)
from tests.helpers.pipeline_world import ROOT
from tests.helpers.report_world import (
    HORIZONS,
    SESSION,
    SPEC,
    forecast,
    run_row,
    store,
    symbols,
)
from tests.helpers.scorecard_rows import NOW, RUN

START = date(2024, 4, 1)
CHALLENGER_SPEC = "specCHALLENG"
EXPERIMENT = "thu-mo-hinh-moi"
OVERLAY = {"aggregator": {"p_min": 0.5}}
CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
LABELS: tuple[ForecastLabel, ...] = ("UP", "SIDEWAYS", "DOWN")


def sessions() -> list[date]:
    return CALENDAR.trading_days(START, SESSION)


def _label(position: int, shift: int) -> ForecastLabel:
    return LABELS[(position // 3 + shift) % 3]


def champion_forecasts() -> list[Forecast]:
    return [
        forecast(symbol, day, horizon, _label(position + number, 0))
        for position, day in enumerate(sessions())
        for number, symbol in enumerate(symbols())
        for horizon in HORIZONS
    ]


def challenger_forecasts() -> list[Forecast]:
    """Cùng mã, ngày, khung với champion nhưng luôn khác nhãn."""
    return [
        item.model_copy(update={"role": "challenger", "experiment_id": EXPERIMENT})
        for position, day in enumerate(sessions())
        for number, symbol in enumerate(symbols())
        for horizon in HORIZONS
        for item in (
            forecast(symbol, day, horizon, _label(position + number, 1), spec=CHALLENGER_SPEC),
        )
    ]


def outcomes(forecasts: Sequence[Forecast], *, suspect: bool = False) -> list[OutcomeBatch]:
    """Kết quả của mọi dự báo đã đáo hạn; giá luôn đi ngang. `suspect`: tất cả là nghi vấn."""
    found = []
    for item in forecasts:
        target = CALENDAR.add_sessions(item.as_of_date, 5 if item.horizon == "h5" else 20)
        if target > SESSION:
            continue
        hit = item.label == "SIDEWAYS"
        found.append(
            OutcomeBatch(
                outcome=ForecastOutcome(
                    outcome_id=f"o-{item.forecast_id}",
                    forecast_id=item.forecast_id or "",
                    status="suspect" if suspect else "ok",
                    reason="giá bị sửa" if suspect else None,
                    target_date=target,
                    actual="SIDEWAYS",
                    thr=0.02,
                    hit=hit,
                    directional_hit=None if hit else False,
                    brier=0.24 if hit else 0.96,
                    run_id=RUN,
                    code_version="abc123",
                    evaluated_at=NOW,
                ),
                baselines=(
                    BaselineOutcome(
                        baseline="climatology",
                        predicted_label="SIDEWAYS",
                        p_up=0.25,
                        p_side=0.5,
                        p_down=0.25,
                    ),
                ),
            )
        )
    return found


def fill(repository: SqliteRepository, *, with_challenger: bool) -> None:
    """Ghi champion và kết quả của nó; `with_challenger` thêm challenger cùng kết quả nghi vấn."""
    champion = champion_forecasts()
    store(repository, champion)
    repository.save_outcomes(outcomes(champion))
    repository.create_experiment(
        Experiment(
            experiment_id=EXPERIMENT,
            registered_at=NOW - timedelta(days=200),
            hypothesis="mô hình mới tốt hơn",
            success_criteria="Brier thấp hơn",
            registered_spec=CHALLENGER_SPEC,
        )
    )
    repository.save_run(run_row("daily", ALL_SYMBOLS, "ok"))
    if not with_challenger:
        return
    repository.save_config_version(
        ConfigVersion(
            config_version=f"cfg-{CHALLENGER_SPEC}",
            model_spec_version=CHALLENGER_SPEC,
            snapshot={},
            first_seen_at=NOW,
        )
    )
    repository.save_challenger(
        Challenger(
            model_spec_version=CHALLENGER_SPEC,
            experiment_id=EXPERIMENT,
            overlay=OVERLAY,
            created_at=NOW,
        ),
        ChallengerEvent(
            model_spec_version=CHALLENGER_SPEC,
            experiment_id=EXPERIMENT,
            kind="opened",
            actor="vinh",
            at=NOW,
        ),
    )
    shadow = challenger_forecasts()
    repository.save_forecasts(RUN, [], shadow)
    repository.save_outcomes(outcomes(shadow, suspect=True))


__all__ = ["CHALLENGER_SPEC", "EXPERIMENT", "SPEC", "fill"]
