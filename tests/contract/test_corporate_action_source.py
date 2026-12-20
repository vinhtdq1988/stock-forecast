"""Contract test cho port `CorporateActionSource`: nguồn nhập tay và nguồn suy ra."""

from datetime import date, datetime
from pathlib import Path

import pytest

from stock_analysis.adapters.datasource.csv_cafef import CsvCafefSource
from stock_analysis.adapters.datasource.inferred_corporate_actions import (
    InferredCorporateActions,
)
from stock_analysis.adapters.datasource.manual_corporate_actions import ManualCorporateActions
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.config.loader import load_config
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import CorporateAction
from stock_analysis.core.ports import CorporateActionSource
from tests.helpers.cafef_zip import build_zip
from tests.helpers.clock import VIETNAM, FakeClock

ROOT = Path(__file__).resolve().parents[2]
SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]
MANUAL = """
- symbol: VNM
  ex_date: 2024-09-24
  type: cash_dividend
  amount: 1500
  source_ref: "Thông báo HOSE"
- symbol: VNM
  ex_date: 2024-09-24
  type: cash_dividend
  amount: 950
- symbol: VCB
  ex_date: 2025-03-12
  type: stock_dividend
  ratio: 0.495
  note: ghi chú được phép
"""


def manual(tmp_path: Path, text: str | None = MANUAL) -> ManualCorporateActions:
    path = tmp_path / "corporate_actions.yaml"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    return ManualCorporateActions(path)


def inferred(tmp_path: Path) -> InferredCorporateActions:
    """Nguồn suy ra trên bộ ba file mẫu đã nạp vào kho thô."""
    config = load_config(base_dir=ROOT, env={})
    store = FileRawStore(tmp_path / "raw")
    clock = FakeClock(datetime(2025, 3, 12, 22, tzinfo=VIETNAM))
    source = CsvCafefSource(
        settings=config.data_source.csv_cafef,
        store=store,
        calendar=TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml"),
        clock=clock,
        index_codes=config.universe.indices,
    )
    for dataset in ("raw", "adjusted"):
        source.add_file(build_zip(dataset, date(2025, 3, 12), tmp_path / "in"))
    return InferredCorporateActions(
        data_source=source,
        store=store,
        min_change=0.002,
        cutoff=config.market_rules.data_cutoff_time,
        timezone=config.market_rules.timezone,
        cache_dir=tmp_path / "cache",
    )


@pytest.fixture(params=["manual", "inferred"])
def source(request: pytest.FixtureRequest, tmp_path: Path) -> CorporateActionSource:
    return manual(tmp_path) if request.param == "manual" else inferred(tmp_path)


def test_has_an_id_and_returns_valid_actions_of_the_asked_symbols(
    source: CorporateActionSource,
) -> None:
    batch = source.load(["VNM"])

    assert source.id
    assert batch.actions
    assert all(isinstance(a, CorporateAction) for a in batch.actions)
    assert {a.symbol for a in batch.actions} == {"VNM"}
    assert batch.rejected == ()


def test_loading_twice_gives_the_same_result(source: CorporateActionSource) -> None:
    assert source.load(SYMBOLS).actions == source.load(SYMBOLS).actions


def test_no_symbols_gives_no_actions(source: CorporateActionSource) -> None:
    assert source.load([]).actions == ()


def test_manual_entries_are_numbered_and_verified_by_their_reference(tmp_path: Path) -> None:
    batch = manual(tmp_path).load(SYMBOLS)

    vnm = [a for a in batch.actions if a.symbol == "VNM"]
    assert [(a.amount, a.seq, a.verified, a.source) for a in vnm] == [
        (1500, 1, True, "manual"),
        (950, 2, False, "manual"),
    ]
    assert len(batch.entries) == 3


def test_an_entry_missing_a_field_only_warns(tmp_path: Path) -> None:
    text = MANUAL + "- symbol: MBB\n  ex_date: 2021-07-12\n  type: stock_dividend\n"

    batch = manual(tmp_path, text).load(SYMBOLS)

    (rejected,) = batch.rejected
    assert (rejected.symbol, rejected.ex_date) == ("MBB", date(2021, 7, 12))
    assert "ratio" in rejected.reason
    assert len(batch.actions) == 3
    assert len(batch.entries) == 4


@pytest.mark.parametrize(
    "entry",
    [
        "- symbol: MBB\n  ex_date: 2023-xx-xx\n  type: split\n  ratio: 1\n",
        "- symbol: MBB\n  ex_date: 2021-07-12\n  type: inferred\n  factor: 0.7\n",
        "- symbol: MBB\n  ex_date: 2021-07-12\n  type: cash_dividend\n  amout: 100\n",
        "- ex_date: 2021-07-12\n  type: split\n  ratio: 1\n",
        "- just a string\n",
    ],
)
def test_any_broken_entry_is_reported_and_skipped(tmp_path: Path, entry: str) -> None:
    batch = manual(tmp_path, entry).load(SYMBOLS)

    assert batch.actions == ()
    assert len(batch.rejected) == 1


@pytest.mark.parametrize("text", ["", "[]\n", "# chỉ có chú thích\n", None])
def test_an_empty_or_missing_file_is_fine(tmp_path: Path, text: str | None) -> None:
    batch = manual(tmp_path, text).load(SYMBOLS)

    assert (batch.actions, batch.rejected, batch.entries) == ((), (), ())


@pytest.mark.parametrize("text", ["- symbol: [\n", "symbol: VNM\n", "- ex_date: 2024-13-01\n"])
def test_a_file_that_is_not_a_yaml_list_is_a_configuration_error(tmp_path: Path, text: str) -> None:
    with pytest.raises(ConfigError, match="corporate_actions.yaml"):
        manual(tmp_path, text).load(SYMBOLS)
