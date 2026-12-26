"""Các bước phụ và lệnh chạy tay sau khi một promotion có hiệu lực (spec 003, US1)."""

import json
from collections.abc import Callable, Iterator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.pipeline.steps import StepContext
from tests.helpers.backtest_world import BacktestWorld, create_backtest_world
from tests.helpers.learned import event, state
from tests.helpers.learning_world import LEARNING, REFITS, after, analyze, evening, learning_world
from tests.helpers.promotions import promote

DAY = REFITS[0]
BEFORE = after(DAY, -1)
ON = {"analyzers": [{"id": "trend", "enabled": True, "weight": 1.0}], "learning": LEARNING}
OFF = {"aggregator": {"p_min": 0.5}, "learning": {"enabled": False}}


@pytest.fixture
def plain(tmp_path: Path) -> Iterator[BacktestWorld]:
    """Cấu hình gốc tắt tự học."""
    found = create_backtest_world(tmp_path / "plain")
    yield found
    found.repository.close()


@pytest.fixture
def learning(tmp_path: Path) -> Iterator[BacktestWorld]:
    """Cấu hình gốc bật tự học."""
    found = learning_world(tmp_path / "learning")
    yield found
    found.repository.close()


def overlay(world: BacktestWorld, extra: dict[str, Any]) -> dict[str, Any]:
    """File phủ `ON` nhưng giữ đủ tham số của `trend` trong cấu hình gốc."""
    if "analyzers" not in extra:
        return extra
    [trend] = [item for item in world.config.analyzers if item.id == "trend"]
    return {**extra, "analyzers": [{**trend.model_dump(mode="json"), "enabled": True}]}


def step(world: BacktestWorld, name: str, session: date) -> str:
    [found] = [item for item in world.context().post_steps() if item.name == name]
    message: str = found.run(
        StepContext(
            session, "00000000-0000-4000-8000-000000000001", "manual", notify=True, symbols=()
        )
    ).message
    return message


def test_learn_follows_the_champion_when_only_the_overlay_turns_it_on(
    plain: BacktestWorld,
) -> None:
    plain.clock.set(evening(DAY))
    assert "learn" not in [item.name for item in plain.context().post_steps()]
    new = promote(plain.context(), DAY, overlay=overlay(plain, ON))

    old_day = step(plain, "learn", BEFORE)
    assert "tự học đang tắt" in old_day.lower()
    assert plain.repository.load_learned_states() == []

    step(plain, "learn", DAY)
    [saved] = plain.repository.load_learned_states()
    assert saved.model_spec_version == new
    assert set(saved.params["h5"].weights) == {"trend"}


def test_learn_stops_when_the_overlay_turns_it_off_but_old_sessions_keep_the_old_champion(
    learning: BacktestWorld,
) -> None:
    learning.clock.set(evening(DAY))
    base = learning.context()
    promote(base, after(DAY), overlay=OFF)

    assert "tự học đang tắt" in step(learning, "learn", after(DAY)).lower()
    assert learning.repository.load_learned_states() == []
    step(learning, "learn", DAY)

    [saved] = learning.repository.load_learned_states()
    assert saved.model_spec_version == base.model_spec_version


def test_drift_measures_the_forecasts_of_the_champion_of_the_session(
    plain: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    used: list[tuple[str, list[str]]] = []

    def fake(**arguments: Any) -> None:
        enabled = [item.id for item in arguments["config"].analyzers if item.enabled]
        used.append((arguments["current_version"], enabled))

    monkeypatch.setattr("stock_analysis.cli.composition.run_drift", fake)
    plain.clock.set(evening(DAY))
    base = plain.context()
    new = promote(base, DAY, overlay=overlay(plain, ON))

    base.drift(session=BEFORE)
    base.drift(session=DAY)
    base.drift()

    assert [spec for spec, _ in used] == [base.model_spec_version, new, new]
    assert used[0][1] != ["trend"] == used[1][1]


def test_monitor_reminds_about_the_waiting_state_of_the_current_champion(
    plain: BacktestWorld,
) -> None:
    plain.clock.set(evening(DAY))
    base = plain.context()
    new = promote(base, DAY, overlay=overlay(plain, ON))
    long_ago = evening(DAY) - timedelta(days=60)
    plain.repository.save_learned_state(
        state("cho", model_spec_version=new, created_at=long_ago),
        [event("cho", "created", 0).model_copy(update={"at": long_ago})],
    )

    base.monitor()
    first = [item.subject for item in plain.repository.list_alerts()]
    step(plain, "monitor", BEFORE)  # chạy bù phiên cũ, đồng hồ vẫn ở hiện tại

    overdue = [i.subject for i in plain.repository.list_alerts() if i.kind == "approval_overdue"]
    assert overdue
    assert set(overdue) <= set(first)


def test_monitor_still_watches_when_the_champion_no_longer_matches(plain: BacktestWorld) -> None:
    """Lệch spec làm `sa run` dừng; `monitor` phải còn chạy để báo phiên bị lỡ."""
    plain.clock.set(evening(DAY))
    promote(plain.context(), DAY, spec="specdaduyet1")

    assert plain.context().monitor().summary


def test_calibration_and_status_use_the_same_champion(
    plain: BacktestWorld, fixed_clock: Callable[[datetime], None]
) -> None:
    plain.clock.set(evening(after(DAY, 5)))
    fixed_clock(evening(after(DAY, 5)))
    base = plain.context()
    new = promote(base, DAY, overlay=overlay(plain, ON))

    reference = base.calibrate_drift()

    assert reference is not None
    assert reference.model_spec_version == new
    payload = json.loads(sa(plain, "monitor", "status", "--json").stdout)
    assert payload["items"][0]["calibrated_at"] == reference.created_at.isoformat()


def sa(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(world.config_file)])


def test_analyze_uses_the_champion_of_the_analysis_date(
    plain: BacktestWorld, fixed_clock: Callable[[datetime], None]
) -> None:
    fixed_clock(evening(DAY))
    plain.clock.set(evening(DAY))
    base = plain.context()
    old, new = base.model_spec_version, promote(base, DAY, overlay=overlay(plain, ON))

    for arguments in (("--date", str(BEFORE)), ("--date", str(DAY)), ()):
        assert sa(plain, "analyze", *arguments).exit_code == 0
    found = plain.repository.load_forecasts()
    assert {(f.as_of_date, f.model_spec_version) for f in found} == {(BEFORE, old), (DAY, new)}

    # `--analyzers` giữ cách chọn cũ: phương pháp trong cấu hình gốc.
    chosen = base.analysis_setup(["momentum"]).version.model_spec_version
    assert sa(plain, "analyze", "--analyzers", "momentum").exit_code == 0
    assert chosen in {f.model_spec_version for f in plain.repository.load_forecasts()}
    # Ngày không giao dịch vẫn báo lỗi như trước.
    assert sa(plain, "analyze", "--date", "2020-03-01").exit_code == 2


def test_health_judges_a_session_without_a_run_by_the_current_champion(
    plain: BacktestWorld, fixed_clock: Callable[[datetime], None]
) -> None:
    fixed_clock(evening(DAY))
    plain.clock.set(evening(DAY))
    new = promote(plain.context(), DAY, overlay=overlay(plain, ON))
    assert sa(plain, "analyze").exit_code == 0

    payload = json.loads(sa(plain, "health", "--since", str(DAY), "--json").stdout)

    [session] = [item for item in payload["items"] if item["kind"] == "session"]
    assert (session["model_spec_version"], session["status"]) == (new, "complete")


def test_without_a_promotion_nothing_changes(learning: BacktestWorld) -> None:
    context = learning.context()

    assert [item.name for item in context.post_steps()] == ["monitor", "learn", "report"]
    assert context.champion_version() == context.model_spec_version
    assert {f.model_spec_version for f in analyze(learning, DAY)} == {context.model_spec_version}
