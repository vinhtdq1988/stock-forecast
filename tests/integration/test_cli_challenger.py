"""`sa challenger add`, `list`, `close` (spec 003, US1, tiêu chí 2 và 6)."""

import json
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.core.challenger import open_challengers
from tests.helpers.backtest_world import NOW, BacktestWorld, create_backtest_world
from tests.helpers.promotions import promote


@pytest.fixture
def world(tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> Iterator[BacktestWorld]:
    fixed_clock(NOW)
    found = create_backtest_world(tmp_path / "world")
    yield found
    found.repository.close()


def sa(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(world.config_file)])


def overlay_file(world: BacktestWorld, p_min: float = 0.5) -> str:
    path = world.directory / f"phu-{p_min}.yaml"
    path.write_text(f"aggregator: {{p_min: {p_min}}}\n", encoding="utf-8")
    return str(path)


def register(world: BacktestWorld, name: str, p_min: float = 0.5) -> str:
    """Đăng ký thí nghiệm cho file phủ; trả đường dẫn file."""
    overlay = overlay_file(world, p_min)
    result = sa(
        world,
        *("experiment", "new", "--id", name, "--hypothesis", "h", "--criteria", "c"),
        *("--overlay", overlay),
    )
    assert result.exit_code == 0, result.output
    return overlay


def add(world: BacktestWorld, name: str, overlay: str, *more: str) -> Result:
    return sa(world, "challenger", "add", "--experiment", name, "--overlay", overlay, *more)


def opened(world: BacktestWorld) -> list[str]:
    repository = world.repository
    found = open_challengers(repository.load_challengers(), repository.load_challenger_events())
    return [item.experiment_id for item in found]


def test_adding_stores_the_overlay_so_the_file_can_change_later(world: BacktestWorld) -> None:
    overlay = register(world, "thu")
    spec = world.context().with_overlay({"aggregator": {"p_min": 0.5}}).model_spec_version

    result = add(world, "thu", overlay, "--by", "vinh")
    Path(overlay).write_text("aggregator: {p_min: 0.6}\n", encoding="utf-8")

    assert result.exit_code == 0, result.output
    [saved] = world.repository.load_challengers()
    assert (saved.model_spec_version, saved.overlay) == (spec, {"aggregator": {"p_min": 0.5}})
    [event] = world.repository.load_challenger_events()
    assert (event.kind, event.actor, event.at) == ("opened", "vinh", NOW)
    payload = json.loads(sa(world, "challenger", "list", "--json").stdout)
    [item] = payload["items"]
    assert (item["model_spec_version"], item["status"]) == (spec, "opened")
    assert spec in sa(world, "challenger", "list").stdout


def test_an_experiment_that_cannot_carry_a_challenger_is_refused(world: BacktestWorld) -> None:
    overlay = register(world, "thu")
    other = overlay_file(world, 0.55)
    repository = world.repository
    found = repository.get_experiment("thu")
    assert found is not None
    kept = {
        key: value
        for key, value in (found.registered_thresholds or {}).items()
        if key != "champion_challenger.non_inferiority_margin"
    }
    repository.create_experiment(
        found.model_copy(update={"experiment_id": "cu", "registered_thresholds": kept})
    )
    repository.create_experiment(found.model_copy(update={"experiment_id": "dong"}))
    repository.update_experiment(
        found.model_copy(
            update={"experiment_id": "dong", "status": "closed", "decision": "rejected"}
        )
    )

    for name, file, reason in (
        ("khong-co", overlay, "Không có thí nghiệm"),
        ("exploration", overlay, "exploration"),
        ("dong", overlay, "đã đóng"),
        ("cu", overlay, "non_inferiority_margin"),
        ("thu", other, "đã đăng ký"),
    ):
        result = add(world, name, file)
        assert result.exit_code == 2, name
        assert reason in result.output, result.output
    assert repository.load_challengers() == []


def test_the_champion_itself_is_not_a_challenger(world: BacktestWorld) -> None:
    overlay = register(world, "thu")
    promote(world.context(), NOW.date().replace(day=1), name="truoc")

    result = add(world, "thu", overlay)

    assert result.exit_code == 2
    assert "champion" in result.output


def test_a_fourth_challenger_waits_until_one_is_closed(world: BacktestWorld) -> None:
    values = {"a": 0.45, "b": 0.5, "c": 0.55, "d": 0.6}
    files = {name: register(world, name, p_min) for name, p_min in values.items()}
    for name in ("a", "b", "c"):
        assert add(world, name, files[name]).exit_code == 0

    refused = add(world, "d", files["d"])
    again = add(world, "a", files["a"])
    spec = world.repository.load_challengers()[0].model_spec_version
    closed = sa(world, "challenger", "close", spec, "--note", "kém hơn", "--by", "vinh")
    accepted = add(world, "d", files["d"])

    assert refused.exit_code == 2
    assert "3" in refused.output
    assert again.exit_code == 2
    assert closed.exit_code == 0, closed.output
    assert accepted.exit_code == 0, accepted.output
    assert opened(world) == ["b", "c", "d"]
    [event] = [e for e in world.repository.load_challenger_events() if e.kind == "closed"]
    assert (event.actor, event.note) == ("vinh", "kém hơn")


def test_closing_clears_its_alert_and_only_works_on_an_open_challenger(
    world: BacktestWorld,
) -> None:
    add(world, "thu", register(world, "thu"))
    [saved] = world.repository.load_challengers()
    spec = saved.model_spec_version
    world.repository.raise_alert("challenger_failed", spec, "hỏng", at=NOW)

    assert sa(world, "challenger", "close", "khong-co").exit_code == 2
    assert sa(world, "challenger", "close", spec).exit_code == 0
    assert sa(world, "challenger", "close", spec).exit_code == 2
    assert world.repository.list_alerts() == []


def test_adding_and_closing_wait_for_the_shared_run_lock(world: BacktestWorld) -> None:
    overlay = register(world, "thu")
    with world_lock(world):
        refused = add(world, "thu", overlay)
    assert refused.exit_code != 0
    assert opened(world) == []

    add(world, "thu", overlay)
    [saved] = world.repository.load_challengers()
    with world_lock(world):
        assert sa(world, "challenger", "close", saved.model_spec_version).exit_code != 0
    assert opened(world) == ["thu"]


def world_lock(world: BacktestWorld) -> AbstractContextManager[None]:
    return world.context().run_lock().hold()
