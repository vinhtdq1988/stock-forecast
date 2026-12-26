"""`sa experiment`: đăng ký, xem, sửa, đóng."""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.app import app

NEW = ["experiment", "new", "--id", "phase1", "--hypothesis", "h5 tốt", "--criteria", "mục 11"]


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def config(temp_config: Path, fixed_clock: Callable[[datetime], None]) -> Path:
    fixed_clock(datetime(2026, 12, 20, 10))  # noqa: DTZ001 - giờ Việt Nam
    return temp_config


def lock(workdir: Path) -> None:
    """Giả như thí nghiệm đã có kết quả."""
    repository = SqliteRepository(workdir / "db" / "stock_analysis.sqlite")
    found = repository.get_experiment("phase1")
    assert found is not None
    repository.update_experiment(found.model_copy(update={"status": "locked"}))
    repository.close()


def test_new_fills_in_the_unlocked_windows(config: Path) -> None:
    code, payload = sa_json(config, *NEW)

    assert (code, payload["status"]) == (0, "ok")
    [item] = payload["items"]
    assert item["experiment_id"] == "phase1"
    assert len(item["data_region"]) == 16
    assert (item["data_region"][0], item["data_region"][-1]) == ("2017H1", "2024H2")
    assert item["registered_thresholds"]["aggregator.p_min"] == 0.4


def test_new_registers_a_candidate_structure_without_editing_the_config(config: Path) -> None:
    before = config.read_text(encoding="utf-8")
    _, plain = sa_json(config, *NEW)
    other = [part if part != "phase1" else "phase2" for part in NEW]
    code, payload = sa_json(config, *other, "--analyzers", "trend,momentum,volume_wyckoff")

    assert code == 0, payload
    spec = payload["items"][0]["registered_spec"]
    assert spec
    assert spec != plain["items"][0]["registered_spec"]
    assert config.read_text(encoding="utf-8") == before
    shown = sa(config, "experiment", "show", "phase2")
    assert spec in shown.stdout
    assert "biến thể đã thử: 0" in shown.stdout


def test_new_with_an_overlay_registers_the_overlaid_structure(config: Path, tmp_path: Path) -> None:
    overlay = tmp_path / "phu.yaml"
    overlay.write_text("aggregator: {p_min: 0.5}\n", encoding="utf-8")
    _, plain = sa_json(config, *NEW)
    other = [part if part != "phase1" else "phase2" for part in NEW]

    code, payload = sa_json(config, *other, "--overlay", str(overlay))

    assert code == 0, payload
    [item] = payload["items"]
    assert item["registered_spec"] not in (None, plain["items"][0]["registered_spec"])
    assert item["registered_thresholds"]["aggregator.p_min"] == 0.5
    assert item["registered_thresholds"]["champion_challenger.min_shadow_sessions"] == 60


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("labels: {k: 0.9}\n", "labels"),
        ("aggregator: {p_min: 7}\n", "aggregator.p_min"),
        ("analyzers: [{id: khong-co, enabled: true, weight: 1.0}]\n", "khong-co"),
        ("- a\n", "phu.yaml"),
    ],
)
def test_a_wrong_overlay_is_refused_with_a_clear_reason(
    config: Path, tmp_path: Path, text: str, reason: str
) -> None:
    overlay = tmp_path / "phu.yaml"
    overlay.write_text(text, encoding="utf-8")

    result = sa(config, *NEW, "--overlay", str(overlay))

    assert result.exit_code == 2, result.output
    assert reason in result.output
    _, listed = sa_json(config, "experiment", "list")
    assert [i["experiment_id"] for i in listed["items"]] == ["exploration"]


def test_overlay_and_analyzers_do_not_go_together(config: Path, tmp_path: Path) -> None:
    overlay = tmp_path / "phu.yaml"
    overlay.write_text("aggregator: {p_min: 0.5}\n", encoding="utf-8")

    result = sa(config, *NEW, "--overlay", str(overlay), "--analyzers", "trend")

    assert result.exit_code == 2
    assert "--overlay" in result.output


def test_new_with_an_unknown_analyzer_exits_with_code_2(config: Path) -> None:
    assert sa(config, *NEW, "--analyzers", "khong-co").exit_code == 2
    _, listed = sa_json(config, "experiment", "list")
    assert [i["experiment_id"] for i in listed["items"]] == ["exploration"]


def test_list_and_show(config: Path) -> None:
    assert sa(config, *NEW).exit_code == 0

    code, listed = sa_json(config, "experiment", "list")
    shown = sa(config, "experiment", "show", "phase1")

    assert code == 0
    # Không kiểm thứ tự: `exploration` mang giờ thật lúc tạo cơ sở dữ liệu, `phase1` mang giờ giả.
    assert sorted(i["experiment_id"] for i in listed["items"]) == ["exploration", "phase1"]
    assert shown.exit_code == 0
    assert "h5 tốt" in shown.stdout
    assert "mục 11" in shown.stdout
    assert "2017H1" in shown.stdout
    assert "aggregator.p_min" in shown.stdout
    assert sa(config, "experiment", "show", "khong-co").exit_code == 2


def test_edit_works_only_before_the_first_result(config: Path, workdir: Path) -> None:
    assert sa(config, *NEW).exit_code == 0

    first = sa(config, "experiment", "edit", "phase1", "--criteria", "mới")
    lock(workdir)
    code, payload = sa_json(config, "experiment", "edit", "phase1", "--criteria", "khác")

    assert first.exit_code == 0
    assert (code, payload["status"]) == (2, "failed")
    _, shown = sa_json(config, "experiment", "show", "phase1")
    assert shown["items"][0]["success_criteria"] == "mới"


def test_close_records_the_decision(config: Path, workdir: Path) -> None:
    assert sa(config, *NEW).exit_code == 0
    assert sa(config, "experiment", "close", "phase1", "--decision", "accepted").exit_code == 2
    lock(workdir)

    assert sa(config, "experiment", "close", "phase1", "--decision", "maybe").exit_code == 2
    code, payload = sa_json(config, "experiment", "close", "phase1", "--decision", "rejected")

    assert code == 0
    assert (payload["items"][0]["status"], payload["items"][0]["decision"]) == (
        "closed",
        "rejected",
    )


@pytest.mark.parametrize(
    "arguments",
    [
        [*NEW, "--data-region", "2017H1,2025H1"],
        [*NEW, "--data-region", "2017H9"],
        ["experiment", "new", "--id", "exploration", "--hypothesis", "a", "--criteria", "b"],
    ],
)
def test_a_refused_registration_changes_nothing(config: Path, arguments: list[str]) -> None:
    result = sa(config, *arguments)

    assert result.exit_code == 2
    _, listed = sa_json(config, "experiment", "list")
    assert [i["experiment_id"] for i in listed["items"]] == ["exploration"]


def test_an_existing_id_is_refused_and_kept(config: Path) -> None:
    assert sa(config, *NEW).exit_code == 0

    again = sa(config, *NEW[:-1], "khác", "--data-region", "2017H1")

    assert again.exit_code == 2
    _, shown = sa_json(config, "experiment", "show", "phase1")
    assert shown["items"][0]["success_criteria"] == "mục 11"
    assert len(shown["items"][0]["data_region"]) == 16


def test_a_chosen_region_is_kept(config: Path) -> None:
    code, payload = sa_json(config, *NEW, "--data-region", "2017H1, 2017H2")

    assert code == 0
    assert payload["items"][0]["data_region"] == ["2017H1", "2017H2"]
