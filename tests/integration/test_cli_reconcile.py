"""`sa reconcile`: đối chiếu giá gốc và khối lượng giữa các nguồn (FR-023)."""

import json
from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.cli.composition import AppContext
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.scripted_source import ScriptedSource, backup_source, shell_world

SESSION = date(2024, 6, 28)

pytestmark = pytest.mark.usefixtures("fixed_clock")


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, ["reconcile", *args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def pair(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    clock: FakeClock,
    fixed_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[ScriptedSource, ScriptedSource]]:
    """Nguồn chính và nguồn dự phòng giả, đã có file của phiên 28/06/2024 trong kho thô."""
    fixed_clock(datetime.combine(SESSION, time(22), VIETNAM))
    shell = shell_world(temp_config, workdir, clock)
    primary = ScriptedSource(shell, tmp_path / "files")
    backup = backup_source(shell, tmp_path / "backup-files")
    by_id = {primary.id: primary, backup.id: backup}
    monkeypatch.setattr(
        AppContext, "data_source", lambda self, source_id=None: by_id[source_id or primary.id]
    )
    monkeypatch.setattr(AppContext, "fallback_sources", lambda self: [backup])
    yield primary, backup
    shell.repository.close()


def stocked(primary: ScriptedSource, backup: ScriptedSource, **backup_changes: Any) -> None:
    """Đặt file vào kho thô; xong thì đặt lại bộ đếm lần gọi bằng cách nhớ số lần hiện có."""
    primary.publish(SESSION)
    backup.publish(SESSION, **backup_changes)
    primary.fetch(SESSION)
    backup.fetch(SESSION)


def test_it_compares_the_primary_with_the_backup_without_any_request(
    temp_config: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    stocked(primary, backup)

    code, payload = sa_json(temp_config, "--symbols", "all")

    assert code == 0, payload
    assert payload["status"] == "ok"
    assert sorted(item["symbol"] for item in payload["items"]) == [
        "MBB",
        "SSI",
        "STB",
        "VCB",
        "VNM",
    ]
    assert {item["verdict"] for item in payload["items"]} == {"PASS"}
    assert (primary.calls, backup.calls) == (1, 1)  # chỉ lần gọi của bước chuẩn bị


def test_fetch_asks_each_source_once(
    temp_config: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    stocked(primary, backup)

    code, _ = sa_json(temp_config, "--fetch")

    assert code == 0
    assert (primary.calls, backup.calls) == (2, 2)


def test_a_fail_verdict_exits_with_1_and_the_human_output_names_the_symbol(
    temp_config: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    stocked(primary, backup, missing=[("VCB", date(2024, 6, 26)), ("VCB", date(2024, 6, 27))])

    result = sa(temp_config, "--symbols", "VCB")

    assert result.exit_code == 1, result.output
    assert "VCB" in result.stdout
    assert "FAIL" in result.stdout
    assert "reconcile" in result.stdout  # đường dẫn báo cáo


def test_sources_selects_which_sources_are_compared(
    temp_config: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    stocked(primary, backup)

    code, payload = sa_json(
        temp_config, "--sources", f"{backup.id},{primary.id}", "--symbols", "VCB"
    )

    assert code == 0
    assert [(i["source_a"], i["source_b"]) for i in payload["items"]] == [(backup.id, primary.id)]


def test_from_and_to_limit_the_window(
    temp_config: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    stocked(primary, backup)

    code, payload = sa_json(
        temp_config, "--symbols", "VCB", "--from", "2024-06-24", "--to", "2024-06-28"
    )

    assert code == 0
    assert payload["items"][0]["sessions"] == 5
    assert payload["items"][0]["compared"] == 5


def test_a_source_without_data_is_an_error_and_exits_with_3(
    temp_config: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    primary.publish(SESSION)
    primary.fetch(SESSION)  # nguồn dự phòng chưa có file nào

    code, payload = sa_json(temp_config, "--symbols", "VCB")

    assert code == 3
    assert payload["status"] == "failed"
    assert any(backup.id in error["message"] for error in payload["errors"])


def test_fewer_than_two_sources_is_a_usage_error(
    temp_config: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, _ = pair

    code, payload = sa_json(temp_config, "--sources", primary.id)

    assert code == 2
    assert "hai nguồn" in payload["errors"][0]["message"]
