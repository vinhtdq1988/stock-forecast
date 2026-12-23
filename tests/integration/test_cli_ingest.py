"""`sa ingest` với file CafeF mẫu và cơ sở dữ liệu tạm."""

import json
import shutil
import sqlite3
from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.cli.composition import AppContext
from stock_analysis.core.models import Dataset
from tests.helpers.cafef_zip import FIXTURES_DIR, build_zip
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.scripted_source import ScriptedSource, backup_source, shell_world

SESSION = date(2024, 6, 28)
# Một ngày sau đoạn liên tục mà dữ liệu mẫu có giá của VCB (quanh sự kiện 12/03/2025).
LATER = date(2025, 3, 12)
SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]
DATASETS: tuple[Dataset, ...] = ("raw", "adjusted", "index")

pytestmark = pytest.mark.usefixtures("fixed_clock")


def files(folder: Path, day: date = SESSION, fixtures: Path = FIXTURES_DIR) -> list[str]:
    args = []
    for dataset in DATASETS:
        args += ["--file", str(build_zip(dataset, day, folder, fixtures_dir=fixtures))]
    return args


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


def rows(workdir: Path, query: str) -> list[tuple[Any, ...]]:
    database = sqlite3.connect(workdir / "db" / "stock_analysis.sqlite")
    try:
        return database.execute(query).fetchall()
    finally:
        database.close()


@pytest.fixture
def pair(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    clock: FakeClock,
    fixed_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[ScriptedSource, ScriptedSource]]:
    """Nguồn chính và nguồn dự phòng giả; đồng hồ ở tối thứ Sáu 28/06/2024."""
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


def stored_sources(workdir: Path) -> set[str]:
    found = rows(
        workdir, "SELECT DISTINCT substr(file_id, 1, instr(file_id, ':') - 1) FROM daily_bars"
    )
    return {name for (name,) in found}


def test_a_failed_primary_hands_over_to_the_backup_and_the_summary_says_so(
    temp_config: Path, workdir: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    primary.fail(SESSION)
    backup.publish(SESSION, omit=("index",))

    result = sa(temp_config, "ingest")

    assert result.exit_code == 0, result.output
    assert "Nguồn đã dùng: backup" in result.stdout
    assert "nguồn không có file chỉ số" in result.stdout
    assert stored_sources(workdir) == {"backup"}


def test_source_forces_one_source_and_never_falls_back(
    temp_config: Path, workdir: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    primary.fail(SESSION)
    backup.publish(SESSION)

    code, payload = sa_json(temp_config, "ingest", "--source", primary.id)

    assert (code, payload["status"]) == (3, "failed")
    assert backup.calls == 0
    assert rows(workdir, "SELECT COUNT(*) FROM daily_bars") == [(0,)]


def test_source_can_name_the_backup_and_the_primary_is_not_asked(
    temp_config: Path, workdir: Path, pair: tuple[ScriptedSource, ScriptedSource]
) -> None:
    primary, backup = pair
    backup.publish(SESSION)

    code, payload = sa_json(temp_config, "ingest", "--source", backup.id)

    assert (code, payload["status"]) == (0, "ok")
    assert primary.calls == 0
    assert stored_sources(workdir) == {"backup"}


def test_first_load_summarises_each_symbol(temp_config: Path, tmp_path: Path) -> None:
    code, payload = sa_json(temp_config, "ingest", "--mode", "backfill", *files(tmp_path / "in"))

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    items = {item["symbol"]: item for item in payload["items"]}
    assert sorted(items) == sorted([*SYMBOLS, "VNINDEX"])
    vcb = items["VCB"]
    assert vcb["inserted"] > 300
    assert (vcb["updated"], vcb["unchanged"], vcb["last_date"]) == (0, 0, SESSION.isoformat())
    assert vcb["first_date"] < "2016"
    assert vcb["files"]


def test_human_output_lists_counts_and_dates(temp_config: Path, tmp_path: Path) -> None:
    result = sa(temp_config, "ingest", *files(tmp_path / "in"))

    assert result.exit_code == 0, result.output
    for symbol in SYMBOLS:
        assert symbol in result.stdout
    assert SESSION.isoformat() in result.stdout
    assert "run_id: " in result.stdout


def test_loading_again_adds_no_rows(temp_config: Path, workdir: Path, tmp_path: Path) -> None:
    args = files(tmp_path / "in")
    sa(temp_config, "ingest", *args)
    count = rows(workdir, "SELECT count(*) FROM daily_bars")

    code, payload = sa_json(temp_config, "ingest", *args)

    assert code == 0
    assert {(i["inserted"], i["updated"]) for i in payload["items"]} == {(0, 0)}
    assert rows(workdir, "SELECT count(*) FROM daily_bars") == count


def test_a_newer_file_only_adds_new_sessions(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    fixed_clock: Callable[[datetime], None],
) -> None:
    sa(temp_config, "ingest", *files(tmp_path / "old"))
    fixed_clock(datetime(2025, 3, 12, 22))  # noqa: DTZ001 - giờ Việt Nam

    code, payload = sa_json(temp_config, "ingest", *files(tmp_path / "new", LATER))

    assert code == 0, payload
    vcb = next(i for i in payload["items"] if i["symbol"] == "VCB")
    assert vcb["inserted"] > 0
    assert (vcb["updated"], vcb["last_date"]) == (0, LATER.isoformat())
    query = "SELECT DISTINCT file_id FROM daily_bars WHERE symbol = 'VCB' AND date {} '2024-06-28'"
    (old,) = rows(workdir, query.format("<="))
    (new,) = rows(workdir, query.format(">"))
    assert old != new
    assert vcb["files"][0] == new[0]


def test_partial_failure_exits_with_1(temp_config: Path, tmp_path: Path) -> None:
    fixtures = tmp_path / "fixtures"
    shutil.copytree(FIXTURES_DIR, fixtures)
    text = (fixtures / "raw.csv").read_text(encoding="utf-8-sig")
    (fixtures / "raw.csv").write_text(
        text.replace("VCB,20240628,", "VCB,20240628,x", 1), encoding="utf-8-sig"
    )

    code, payload = sa_json(temp_config, "ingest", *files(tmp_path / "in", fixtures=fixtures))

    assert (code, payload["status"]) == (1, "partial")
    assert [e["symbol"] for e in payload["errors"]] == ["VCB"]
    assert payload["errors"][0]["step"] == "ingest"


@pytest.mark.parametrize(
    "args",
    [
        ("--symbols", "ZZZ"),
        ("--mode", "sometimes"),
        ("--from", "28/06/2024"),
        ("--from", "2024-06-28", "--to", "2024-06-01"),
    ],
)
def test_wrong_parameters_exit_with_2(temp_config: Path, args: tuple[str, ...]) -> None:
    assert sa(temp_config, "ingest", *args).exit_code == 2


def test_unusable_file_exits_with_3(temp_config: Path, tmp_path: Path) -> None:
    path = tmp_path / "CafeF.SolieuGD.Raw.Upto28062024.zip"
    path.write_bytes(b"not a zip")

    result = sa(temp_config, "ingest", "--file", str(path))

    assert result.exit_code == 3
    assert "zip" in result.output


def test_downloading_switched_off_and_nothing_stored_exits_with_3(temp_config: Path) -> None:
    text = temp_config.read_text(encoding="utf-8")
    temp_config.write_text(
        text + "data_source:\n  csv_cafef:\n    auto_download: false\n", encoding="utf-8"
    )

    result = sa(temp_config, "ingest")

    assert result.exit_code == 3
    assert "--file" in result.output


def test_unknown_source_is_a_configuration_error(temp_config: Path) -> None:
    text = temp_config.read_text(encoding="utf-8")
    temp_config.write_text(text + "data_source:\n  primary: nope\n", encoding="utf-8")

    result = sa(temp_config, "ingest")

    assert result.exit_code == 2
    assert "csv_cafef" in result.output


def test_dry_run_and_symbol_selection(temp_config: Path, workdir: Path, tmp_path: Path) -> None:
    code, payload = sa_json(
        temp_config, "ingest", "--dry-run", "--symbols", "VCB,MBB", *files(tmp_path / "in")
    )

    assert code == 0
    assert sorted(i["symbol"] for i in payload["items"]) == ["MBB", "VCB", "VNINDEX"]
    assert rows(workdir, "SELECT count(*) FROM daily_bars") == [(0,)]
