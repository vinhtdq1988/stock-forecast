"""Champion của từng phiên theo các promotion đã ghi (spec 003, US1)."""

import json
from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.core.errors import ConfigError
from tests.helpers.backtest_world import BacktestWorld, create_backtest_world
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.promotions import OVERLAY, promote
from tests.helpers.scripted_source import ScriptedSource, shell_world

EFFECTIVE = date(2020, 3, 2)
THURSDAY, FRIDAY, MONDAY = date(2024, 6, 27), date(2024, 6, 28), date(2024, 7, 1)
WRONG = "specdaduyet1"


@pytest.fixture
def world(tmp_path: Path) -> Iterator[BacktestWorld]:
    found = create_backtest_world(tmp_path / "world")
    yield found
    found.repository.close()


def test_without_a_promotion_the_champion_is_the_base_config(world: BacktestWorld) -> None:
    context = world.context()

    assert context.champion(EFFECTIVE) is context


def test_a_promotion_counts_from_its_effective_session(world: BacktestWorld) -> None:
    base = world.context()
    new = promote(base, EFFECTIVE)

    before, after = base.champion(date(2020, 2, 28)), base.champion(EFFECTIVE)

    assert before.model_spec_version == base.model_spec_version
    assert after.model_spec_version == new != base.model_spec_version
    assert after.analysis_setup().version.model_spec_version == new
    # Không nêu phiên thì lấy phiên gần nhất theo đồng hồ (2026), sau ngày hiệu lực.
    assert base.champion().model_spec_version == new


def test_a_champion_that_no_longer_matches_the_approved_one_stops(world: BacktestWorld) -> None:
    base = world.context()
    promote(base, EFFECTIVE, spec=WRONG)
    current = base.with_overlay(OVERLAY).model_spec_version

    with pytest.raises(ConfigError, match=rf"{WRONG}.*{current}.*trả lại cấu hình gốc"):
        base.champion(EFFECTIVE)
    assert base.champion(date(2020, 2, 28)) is not None


def test_a_running_dashboard_sees_the_new_champion_once_it_is_effective(
    world: BacktestWorld,
) -> None:
    base = world.context()
    dashboard = base.dashboard(None)

    def seen() -> str:
        with dashboard.open_repository() as repository:
            dashboard.banner(repository)
            return dashboard.champion_version(repository)

    world.clock.set(datetime(2020, 2, 28, 22, tzinfo=VIETNAM))
    old = seen()
    new = promote(base, EFFECTIVE)

    assert old == seen() == base.model_spec_version
    world.clock.set(datetime(2020, 3, 2, 22, tzinfo=VIETNAM))
    assert seen() == new


# --- qua các lệnh ------------------------------------------------------------------------------


def at(day: date, hour: int = 22) -> datetime:
    return datetime.combine(day, time(hour), VIETNAM)


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


@pytest.fixture
def source(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    clock: FakeClock,
    fixed_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[ScriptedSource]:
    """Nguồn giả đã có file thứ Năm và thứ Sáu; đồng hồ ở tối thứ Sáu."""
    fixed_clock(at(FRIDAY))
    shell = shell_world(temp_config, workdir, clock)
    fake = ScriptedSource(shell, tmp_path / "files")
    fake.publish(THURSDAY)
    fake.publish(FRIDAY)
    monkeypatch.setattr(AppContext, "data_source", lambda self, source_id=None: fake)
    yield fake
    shell.repository.close()


def promoted(config: Path, effective: date, **options: Any) -> tuple[str, str]:
    """(spec cũ, spec mới) sau khi ghi một promotion."""
    with open_app(config) as context:
        context.repository.migrate()
        return context.model_spec_version, promote(context, effective, **options)


def specs(config: Path) -> dict[date, set[str | None]]:
    """Spec của các dự báo champion đã lưu, theo ngày."""
    found: dict[date, set[str | None]] = {}
    with open_app(config) as context:
        for item in context.repository.load_forecasts():
            found.setdefault(item.as_of_date, set()).add(item.model_spec_version)
    return found


@pytest.mark.parametrize(
    "command", [("run", "daily"), ("run", "auto"), ("run", "loop", "--once")], ids=" ".join
)
def test_every_run_command_uses_the_champion_of_its_session(
    temp_config: Path, source: ScriptedSource, command: tuple[str, ...]
) -> None:
    _, new = promoted(temp_config, FRIDAY)

    result = sa(temp_config, *command, "--json")

    assert json.loads(result.stdout)["status"] in ("ok", "partial"), result.output
    assert specs(temp_config) == {FRIDAY: {new}}


def test_the_old_champion_runs_until_the_promotion_is_effective(
    temp_config: Path, source: ScriptedSource
) -> None:
    old, _ = promoted(temp_config, MONDAY)

    assert sa(temp_config, "run", "auto").exit_code == 0

    assert specs(temp_config) == {FRIDAY: {old}}


def test_a_rerun_uses_the_champion_of_each_session(
    temp_config: Path, source: ScriptedSource
) -> None:
    old, new = promoted(temp_config, FRIDAY)

    result = sa(temp_config, "rerun", "--from", str(THURSDAY), "--to", str(FRIDAY))

    assert result.exit_code == 0, result.output
    assert specs(temp_config) == {THURSDAY: {old}, FRIDAY: {new}}


@pytest.mark.parametrize(
    "command",
    [
        ("run", "daily"),
        ("run", "auto"),
        ("rerun", "--from", str(THURSDAY), "--to", str(FRIDAY)),
    ],
    ids=lambda parts: " ".join(parts[:2]),
)
def test_a_champion_that_drifted_from_the_approved_one_stops_before_writing(
    temp_config: Path, source: ScriptedSource, command: tuple[str, ...]
) -> None:
    promoted(temp_config, FRIDAY, spec=WRONG)
    with open_app(temp_config) as context:
        current = context.with_overlay(OVERLAY).model_spec_version

    result = sa(temp_config, *command)

    assert result.exit_code == 2, result.output
    assert WRONG in result.output
    assert current in result.output
    assert "trả lại cấu hình gốc" in result.output
    # `rerun` cũng dừng cả lệnh: ngày thứ Năm còn dùng champion cũ nhưng không được chạy.
    with open_app(temp_config) as context:
        assert context.repository.list_runs() == []
