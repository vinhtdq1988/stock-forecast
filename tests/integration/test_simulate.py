"""`sa simulate`: bản sao, trường hợp từ chối, kết quả, báo cáo và quyết định (spec 004, US2)."""

import dataclasses
import hashlib
import io
import json
import shutil
import sqlite3
import uuid
import zipfile
from collections.abc import Callable, Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner, Result

from stock_analysis.adapters.storage.sqlite.migrator import latest_version
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli import composition
from stock_analysis.cli.app import app
from stock_analysis.config.loader import load_config
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import SimulationRun
from stock_analysis.pipeline.simulation_ledger import create_copy, require_copy
from stock_analysis.reporting.locales import load_locales
from stock_analysis.reporting.simulation_report import render_simulation_report
from tests.helpers.backtest_world import (
    LOADED_AT,
    NOW,
    ROOT,
    BacktestWorld,
    calendar,
    create_backtest_world,
    synthetic_bars,
)
from tests.helpers.cafef_zip import csv_name, zip_name
from tests.helpers.clock import FakeClock
from tests.unit.test_simulation import rule, table

NEW = ["experiment", "new", "--id", "phase4", "--hypothesis", "có lời", "--criteria", "FR-016"]
VARIANTS = ("main", "no_risk", "index_filter", "index_breadth_filter")
COSTS = ("low", "mid", "high")
FILE_DAY = date(2020, 4, 30)
MISSING_DAY = date(2020, 1, 15)
HEADER = "<Ticker>,<DTYYYYMMDD>,<Open>,<High>,<Low>,<Close>,<Volume>"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sa(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(world.config_file)])


def items(world: BacktestWorld, *args: str) -> list[dict[str, Any]]:
    result = sa(world, *args, "--json")
    assert result.exit_code == 0, result.output
    found: list[dict[str, Any]] = json.loads(result.stdout)["items"]
    return found


def runs(world: BacktestWorld) -> list[SimulationRun]:
    found = world.repository.load_simulation_runs()
    world.repository.close()
    return found


def add_market_file(world: BacktestWorld) -> None:
    """File giá điều chỉnh toàn sàn: ba cổ phiếu và quỹ E1VFVN30 thiếu giá một phiên."""
    rows = [HEADER]
    days = calendar().trading_days(date(2019, 10, 1), FILE_DAY)
    for number, name in enumerate(("XXA", "XXB", "XXC", "E1VFVN30")):
        for row in synthetic_bars(days, seed=500 + number).itertuples():
            if name == "E1VFVN30" and row.date.date() == MISSING_DAY:
                continue
            prices = ",".join(
                f"{value / 1000:.4f}" for value in (row.open, row.high, row.low, row.close)
            )
            rows.append(f"{name},{row.date:%Y%m%d},{prices},{row.volume}")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(csv_name("adjusted", FILE_DAY), "\r\n".join(rows))
    raw = world.context().raw_store.add(
        source="csv_cafef",
        dataset="adjusted",
        file_date=FILE_DAY,
        file_name=zip_name("adjusted", FILE_DAY),
        content=buffer.getvalue(),
        fetched_at=LOADED_AT,
        origin="manual",
    )
    world.repository.save_raw_file(raw)


def make_old(path: Path) -> None:
    """Đưa cơ sở dữ liệu giả về bản 15, giống dữ liệu thật lúc chưa nâng cấp."""
    connection = sqlite3.connect(path)
    connection.executescript("DROP TABLE simulation_runs; PRAGMA user_version = 15;")
    connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    connection.close()


@dataclasses.dataclass
class Ready:
    real: Path
    real_hash: str
    copy: BacktestWorld
    backtest: str


def with_config(world: BacktestWorld, name: str, **changes: dict[str, Any]) -> BacktestWorld:
    """Cùng kho, nhưng cấu hình có thêm vài khóa."""
    data = yaml.safe_load(world.config_file.read_text(encoding="utf-8"))
    for section, values in changes.items():
        data.setdefault(section, {}).update(values)
    path = world.directory / f"{name}.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    config = load_config(path, base_dir=ROOT, env={})
    repository = SqliteRepository(Path(config.storage.db_path))
    return BacktestWorld(world.directory, path, config, repository, world.clock)


def rules_file(directory: Path, name: str, **changes: Any) -> str:
    path = directory / name
    content = table(sell_tax=rule(0.001), settlement=rule(2), **changes)
    path.write_text(yaml.safe_dump(content), encoding="utf-8")
    return path.as_posix()


@pytest.fixture(scope="module")
def ready(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Ready]:
    """Bản sao đã có thí nghiệm đăng ký và một lần backtest."""
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(ROOT)
        patch.setattr(composition, "SystemClock", lambda timezone: FakeClock(NOW))
        directory = tmp_path_factory.mktemp("simulate")
        real = create_backtest_world(directory / "real")
        add_market_file(real)
        real.repository.close()
        make_old(directory / "real" / "db.sqlite")
        before = sha(directory / "real" / "db.sqlite")
        copy = with_config(
            real,
            "simulation",
            storage={
                "db_path": (directory / "copy" / "db.sqlite").as_posix(),
                "artifacts_dir": (directory / "copy" / "artifacts").as_posix(),
            },
            simulation={"trading_rules_file": rules_file(directory, "rules.yaml")},
        )
        source = str(directory / "real" / "db.sqlite")
        made = sa(copy, "simulate", "init", "--from", source)
        assert made.exit_code == 0, made.output
        assert sa(copy, *NEW).exit_code == 0
        [run] = items(copy, "backtest", "--experiment", "phase4")
        yield Ready(directory / "real" / "db.sqlite", before, copy, run["run_id"])
        copy.repository.close()


@pytest.fixture(autouse=True)
def clock_of_commands(fixed_clock: Callable[[datetime], None]) -> None:
    fixed_clock(NOW)


def simulate(ready: Ready, *extra: str) -> list[str]:
    return ["simulate", "run", "--experiment", "phase4", "--backtest", ready.backtest, *extra]


# --- bản sao --------------------------------------------------------------------------------------


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "source.sqlite"
    repository = SqliteRepository(path)
    repository.migrate()
    repository.close()
    return path


def test_a_copy_is_marked_and_the_source_stays_the_same(source: Path, tmp_path: Path) -> None:
    before, target = sha(source), tmp_path / "copy" / "db.sqlite"

    create_copy(source, target, at=NOW)

    mark = require_copy(target)
    assert (mark.source, mark.created_at) == (source.resolve().as_posix(), NOW)
    assert sha(source) == before
    assert [path.name for path in target.parent.iterdir()] == ["db.sqlite"]
    with pytest.raises(ConfigError, match="không phải bản sao"):
        require_copy(source)


def test_an_existing_copy_is_never_overwritten(source: Path, tmp_path: Path) -> None:
    target = tmp_path / "copy.sqlite"
    create_copy(source, target, at=NOW)
    before = sha(target)

    with pytest.raises(ConfigError, match="đã có"):
        create_copy(source, target, at=NOW)
    with pytest.raises(ConfigError, match="trùng"):
        create_copy(source, source, at=NOW)

    assert sha(target) == before


def test_a_missing_or_broken_source_leaves_nothing_behind(tmp_path: Path) -> None:
    broken = tmp_path / "broken.sqlite"
    broken.write_bytes(b"khong phai sqlite" * 100)
    folder = tmp_path / "copy"

    for bad in (tmp_path / "khong-co.sqlite", broken):
        with pytest.raises(ConfigError):
            create_copy(bad, folder / "db.sqlite", at=NOW)

    assert not folder.exists() or list(folder.iterdir()) == []


def test_init_needs_a_config_file(source: Path) -> None:
    result = CliRunner().invoke(app, ["simulate", "init", "--from", str(source)])

    assert result.exit_code == 2
    assert "config/simulation.yaml" in result.output


# --- từ chối --------------------------------------------------------------------------------------


def refused(ready: Ready, world: BacktestWorld, reason: str, *args: str) -> None:
    """Lệnh bị từ chối vì `reason`; kho và thư mục kết quả không đổi."""
    folder = Path(ready.copy.config.storage.artifacts_dir) / "simulations"
    before = runs(ready.copy), sorted(folder.glob("*"))

    result = sa(world, *(args or simulate(ready)))

    assert result.exit_code == 2, result.output
    assert reason in result.output
    assert (runs(ready.copy), sorted(folder.glob("*"))) == before


def test_a_database_without_the_mark_is_refused_and_not_upgraded(ready: Ready) -> None:
    storage = {"db_path": ready.real.as_posix()}

    refused(ready, with_config(ready.copy, "that", storage=storage), "không phải bản sao")

    assert sha(ready.real) == ready.real_hash


def test_an_unregistered_or_changed_rule_is_refused(ready: Ready) -> None:
    named = ["simulate", "run", "--backtest", ready.backtest, "--experiment"]
    refused(ready, ready.copy, "khong-co", *named, "khong-co")
    refused(ready, ready.copy, "exploration", *named, "exploration")

    changed = with_config(ready.copy, "khac", simulation={"capital": 2e9})
    refused(ready, changed, "simulation.capital")


@pytest.mark.parametrize(
    "field", ["confidence", "p_up", "p_side", "p_down", "agreement", "uncertain"]
)
def test_an_uncalibrated_score_is_refused(ready: Ready, field: str) -> None:
    world = with_config(ready.copy, field, simulation={"signal_fields": ["label", field]})

    refused(ready, world, field)


def test_unverified_market_rules_are_refused(ready: Ready) -> None:
    lots = rule(100)
    lots["HOSE"][0]["verified"] = False
    path = rules_file(ready.copy.directory, "unverified.yaml", lot_size=lots)

    refused(
        ready,
        with_config(ready.copy, "chua-kiem", simulation={"trading_rules_file": path}),
        "lot_size",
    )


def test_an_unknown_backtest_is_refused(ready: Ready) -> None:
    refused(
        ready,
        ready.copy,
        "Không có lần backtest",
        *["simulate", "run", "--experiment", "phase4", "--backtest", "khong-co"],
    )


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"data_hash": "0" * 64}, "Dữ liệu"),
        ({"model_spec_version": "khac"}, "mô hình"),
        ({"status": "partial"}, "partial"),
        ({"experiment_id": "exploration"}, "exploration"),
        ({"windows": ("2020-02", "2020-03")}, "còn khóa"),
    ],
)
def test_a_backtest_that_does_not_match_is_refused(
    ready: Ready, tmp_path: Path, changes: dict[str, Any], reason: str
) -> None:
    # Dòng giả nằm ở một kho riêng, vì kho không cho xóa và các test khác đếm số biến thể.
    ready.copy.repository.close()
    path = tmp_path / "db.sqlite"
    shutil.copy(ready.copy.repository.path, path)
    world = with_config(ready.copy, "sai", storage={"db_path": path.as_posix()})
    original = world.repository.get_backtest_run(ready.backtest)
    assert original is not None
    name = str(uuid.uuid4())
    world.repository.save_backtest_run(original.model_copy(update={"run_id": name, **changes}))
    before = runs(world)

    refused(ready, world, reason, "simulate", "run", "--experiment", "phase4", "--backtest", name)

    assert runs(world) == before


# --- chạy, báo cáo, quyết định --------------------------------------------------------------------


@pytest.fixture(scope="module")
def simulated(ready: Ready) -> dict[str, Any]:
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(ROOT)
        patch.setattr(composition, "SystemClock", lambda timezone: FakeClock(NOW))
        [item] = items(ready.copy, *simulate(ready))
    return item


def of(ready: Ready, run_id: str) -> list[SimulationRun]:
    return [run for run in runs(ready.copy) if run.run_id == run_id]


def test_every_variant_and_cost_is_saved_and_a_rerun_is_identical(
    ready: Ready, simulated: dict[str, Any]
) -> None:
    first = of(ready, simulated["run_id"])
    counted = ready.copy.repository.count_variants("phase4", adding=())
    ready.copy.repository.close()

    [again] = items(ready.copy, *simulate(ready))

    second = of(ready, again["run_id"])
    assert [(run.variant, run.cost_level) for run in first] == [
        (variant, cost) for variant in VARIANTS for cost in COSTS
    ]
    assert [run.result_hash for run in second] == [run.result_hash for run in first]
    assert [run.data_hash for run in second] == [run.data_hash for run in first]
    assert len({run.rule_hash for run in first}) == 4
    # Một cấu trúc mô hình của backtest và bốn bộ quy tắc; chạy lại không tăng.
    assert counted == (5, 5)
    assert ready.copy.repository.count_variants("phase4", adding=()) == counted
    ready.copy.repository.close()
    assert again["n_variants"] == simulated["n_variants"] == 5


def test_the_orders_and_the_daily_equity_are_saved(ready: Ready, simulated: dict[str, Any]) -> None:
    store = ready.copy.context().artifact_store()

    equity = store.load_simulation_table(simulated["run_id"], "equity")
    orders = store.load_simulation_table(simulated["run_id"], "orders")

    sessions = calendar().trading_days(date(2020, 1, 1), date(2020, 2, 29))
    assert len(equity) == len(sessions) * len(VARIANTS) * len(COSTS)
    assert max(equity["day"]) == sessions[-1]  # không chạm cửa sổ khóa tháng 3
    assert (orders["shares"] > 0).any()
    assert (orders["day"] >= orders["decided_on"]).all()


def test_the_report_has_every_required_part(ready: Ready, simulated: dict[str, Any]) -> None:
    result = sa(ready.copy, "simulate", "report", simulated["run_id"])

    assert result.exit_code == 0, result.output
    text = result.stdout
    head = text[: text.index("## 1.")]
    assert "không phải bằng chứng độc lập" in head
    assert "Chỉ cấu hình chính" in head
    assert "không phải khuyến nghị đầu tư" in head
    assert "not investment advice" in head
    names = load_locales().section("vi", "simulation")
    for metric in names["metrics"].values():
        assert metric in text
    for cost in names["costs"].values():
        assert cost in text
    for part in (
        "Có và không có quản trị rủi ro",
        "Có và không có bộ lọc VN-Index",
        "Tỷ lệ vốn đã dùng",
        "Lệnh bị chặn",
        "Số biến thể đã thử: 5",
        "khoảng tin cậy 95%",
        "Mua và giữ AAA",
        "Mua và giữ cả nhóm",
        "Theo năm",
        "Theo ngành",
        "chỉ để tham khảo",
    ):
        assert part in text
    # Tiêu chí 21: dùng quỹ, nói rõ là quỹ và nêu ngày thiếu giá.
    assert "E1VFVN30" in text
    assert "là quỹ, không phải chỉ số" in text
    assert "2020-01-15" in text


def test_missing_benchmark_sessions_are_shown_as_ranges(
    ready: Ready, simulated: dict[str, Any]
) -> None:
    summary = ready.copy.context().artifact_store().load_simulation_summary(simulated["run_id"])
    assert summary is not None
    assert summary["vn30"]["missing_ranges"] == [["2020-01-15", "2020-01-15", 1]]
    days = [f"2020-02-{day:02}" for day in range(3, 8)]
    summary["vn30"] = {
        "source": "fund",
        "missing": ["2020-01-15", *days],
        "missing_ranges": [["2020-01-15", "2020-01-15", 1], [days[0], days[-1], 5]],
    }

    text = render_simulation_report(summary, load_locales().section("vi", "simulation"))

    assert "thiếu giá 6 phiên" in text
    assert "2020-01-15, 2020-02-03 đến 2020-02-07 (5 phiên)" in text
    assert "2020-02-04" not in text


def test_the_english_report_has_no_missing_text(ready: Ready, simulated: dict[str, Any]) -> None:
    result = sa(ready.copy, "simulate", "report", simulated["run_id"], "--lang", "en")

    assert result.exit_code == 0, result.output
    assert "Buy and hold the whole group" in result.stdout
    assert "not independent evidence" in result.stdout
    assert "không phải khuyến nghị đầu tư" in result.stdout
    bad = sa(ready.copy, "simulate", "report", simulated["run_id"], "--lang", "fr")
    assert bad.exit_code == 2


def test_the_vn30_index_is_used_when_it_is_available(ready: Ready) -> None:
    repository = ready.copy.repository
    days = calendar().trading_days(date(2019, 1, 1), FILE_DAY)
    raw = repository.load_raw_files()[0]
    repository.save_index_bars("VN30", synthetic_bars(days, seed=9).assign(file_id=raw.file_id))
    try:
        [item] = items(ready.copy, *simulate(ready))
        summary = ready.copy.context().artifact_store().load_simulation_summary(item["run_id"])
    finally:
        repository.connection.execute("DELETE FROM index_bars WHERE index_code = 'VN30'")
        repository.close()

    assert summary is not None
    assert summary["vn30"] == {"source": "index", "missing": [], "missing_ranges": []}


def test_decide_prints_one_row_and_the_text_to_record(
    ready: Ready, simulated: dict[str, Any]
) -> None:
    result = sa(ready.copy, "simulate", "decide", simulated["run_id"])

    assert result.exit_code == 0, result.output
    assert result.stdout.count("Dòng áp dụng:") == 1
    assert "docs/simulation-decision.md" in result.stdout
    assert "chỉ để tham khảo" in result.stdout
    [item] = items(ready.copy, "simulate", "decide", simulated["run_id"])
    [main] = [
        run
        for run in of(ready, simulated["run_id"])
        if (run.variant, run.cost_level) == ("main", "mid")
    ]
    assert item["difference"] == main.metrics["difference"]["value"]
    assert item["row"] in ("stop", "expand_more_samples", "expand")
    assert item["row"] == simulated["row"]


@pytest.mark.parametrize("command", ["report", "decide"])
def test_an_unknown_simulation_is_refused(ready: Ready, command: str) -> None:
    result = sa(ready.copy, "simulate", command, "khong-co")

    assert result.exit_code == 2
    assert "Không có lần mô phỏng" in result.output


def test_the_real_database_never_changes(ready: Ready, simulated: dict[str, Any]) -> None:
    """Tiêu chí 23: từ tạo bản sao đến quyết định, dữ liệu thật và schema của nó giữ nguyên."""
    assert sa(ready.copy, "simulate", "decide", simulated["run_id"]).exit_code == 0

    assert sha(ready.real) == ready.real_hash
    for path, version in ((ready.real, 15), (ready.copy.repository.path, latest_version())):
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        assert connection.execute("PRAGMA user_version").fetchone()[0] == version
        connection.close()
