"""Quy tắc thị trường theo ngày hiệu lực: tra cứu, giá trần sàn và kiểm bảng quy tắc."""

from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.config.trading_rules import (
    MISSING_SOURCE,
    load_trading_rules,
    parse_trading_rules,
    rules_hash,
)
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.trading_rules import RULE_NAMES, price_limits, tick_size

ROOT = Path(__file__).resolve().parents[2]
CHANGE = date(2021, 1, 4)
BEFORE = date(2021, 1, 3)
OLD_TICKS = [[0, 100], [50_000, 500], [100_000, 1000]]
NEW_TICKS = [[0, 10], [10_000, 50], [50_000, 100]]


def two_periods(old: Any, new: Any) -> list[dict[str, Any]]:
    return [
        {"from": date(2016, 1, 1), "to": BEFORE, "value": old, "source": "VB 1", "verified": True},
        {"from": CHANGE, "to": None, "value": new, "source": "VB 2", "verified": True},
    ]


def table() -> dict[str, Any]:
    """Cả năm quy tắc đều đổi vào cùng một ngày."""
    return {
        "lot_size": {"HOSE": two_periods(10, 100)},
        "price_band": {"HOSE": two_periods(0.05, 0.07)},
        "tick_size": {"HOSE": two_periods(OLD_TICKS, NEW_TICKS)},
        "sell_tax": {"HOSE": two_periods(0.002, 0.001)},
        "settlement": {"HOSE": two_periods(4, 3)},
    }


def test_each_rule_changes_exactly_on_its_effective_day() -> None:
    rules = parse_trading_rules(table())

    before, after = rules.on(BEFORE, "HOSE"), rules.on(CHANGE, "HOSE")

    assert (before.lot_size, after.lot_size) == (10, 100)
    assert (before.price_band, after.price_band) == (0.05, 0.07)
    assert (before.sell_tax, after.sell_tax) == (0.002, 0.001)
    assert (before.settlement, after.settlement) == (4, 3)
    assert tick_size(20_000, before.ticks) == 100
    assert tick_size(20_000, after.ticks) == 50


@pytest.mark.parametrize(
    ("day", "exchange", "words"), [(date(2015, 12, 31), "HOSE", "2015-12-31"), (CHANGE, "X", "X")]
)
def test_a_day_or_exchange_outside_the_table_is_an_error(
    day: date, exchange: str, words: str
) -> None:
    with pytest.raises(ConfigError, match=words):
        parse_trading_rules(table()).on(day, exchange)


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        # 20.000 × 0,93 = 18.600; × 1,07 = 21.400; cả hai chia hết cho 50.
        (20_000, (18_600, 21_400)),
        # 23.450 × 0,93 = 21.808,5 → lên 21.850; × 1,07 = 25.091,5 → xuống 25.050.
        (23_450, (21_850, 25_050)),
        # 48.000 × 1,07 = 51.360: từ 50.000 bước giá là 100 → 51.300; × 0,93 = 44.640 → 44.650.
        (48_000, (44_650, 51_300)),
        # 9.500 × 0,93 = 8.835 → 8.840; × 1,07 = 10.165 → bước 50 → 10.150.
        (9_500, (8_840, 10_150)),
    ],
)
def test_limits_are_rounded_inside_the_band(
    reference: float, expected: tuple[float, float]
) -> None:
    assert price_limits(reference, parse_trading_rules(table()).on(CHANGE, "HOSE")) == expected


def test_a_valid_table_can_have_unverified_rows_and_lists_them_for_a_period() -> None:
    data = table()
    data["lot_size"]["HOSE"][0]["verified"] = False
    rules = parse_trading_rules(data)

    [found] = rules.unverified(date(2020, 1, 1), date(2022, 1, 1), ["HOSE"])

    assert (found.rule, found.exchange, found.start) == ("lot_size", "HOSE", date(2016, 1, 1))
    assert rules.unverified(CHANGE, date(2022, 1, 1), ["HOSE"]) == []


@pytest.mark.parametrize(
    ("change", "path"),
    [
        (lambda d: d["lot_size"]["HOSE"][1].pop("source"), "lot_size.HOSE.1"),
        (lambda d: d["lot_size"]["HOSE"][1].update(source=" "), "lot_size.HOSE.1"),
        (lambda d: d["price_band"]["HOSE"][1].update({"from": BEFORE}), "price_band.HOSE.1"),
        (
            lambda d: d["sell_tax"]["HOSE"][1].update({"from": date(2021, 1, 6)}),
            "sell_tax.HOSE.1",
        ),
        (lambda d: d["settlement"]["HOSE"][0].update(extra=1), "settlement.HOSE.0"),
        (lambda d: d.update(fees={}), "fees"),
        (lambda d: d.pop("tick_size"), "tick_size"),
        (lambda d: d["lot_size"]["HOSE"][0].update(value=0), "lot_size.HOSE.0"),
        (lambda d: d["tick_size"]["HOSE"][0].update(value=[[5, 10]]), "tick_size.HOSE.0"),
        (
            lambda d: d["lot_size"]["HOSE"][0].update(source=MISSING_SOURCE),
            "lot_size.HOSE.0",
        ),
    ],
)
def test_a_bad_row_is_rejected_with_its_place(change: Any, path: str) -> None:
    data = deepcopy(table())
    change(data)

    with pytest.raises(ConfigError) as caught:
        parse_trading_rules(data)

    assert [issue.path for issue in caught.value.issues] == [path]


def test_the_hash_follows_the_content() -> None:
    changed = table()
    changed["lot_size"]["HOSE"][0]["value"] = 20

    assert rules_hash(parse_trading_rules(table())) == rules_hash(parse_trading_rules(table()))
    assert rules_hash(parse_trading_rules(changed)) != rules_hash(parse_trading_rules(table()))


def test_the_shipped_table_covers_the_backtest_period() -> None:
    rules = load_trading_rules(ROOT / "config" / "trading_rules_vn.yaml")

    assert {item.rule for item in rules.periods} == set(RULE_NAMES)
    for year in range(2017, 2027):
        rules.on(date(year, 1, 1), "HOSE")
    assert rules.on(date(2020, 12, 31), "HOSE").lot_size == 10
    assert rules.on(date(2021, 12, 31), "HOSE").lot_size == 100


def test_a_missing_or_broken_file_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="khong_co"):
        load_trading_rules(tmp_path / "khong_co.yaml")
    (tmp_path / "bad.yaml").write_text("- 1\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="bad"):
        load_trading_rules(tmp_path / "bad.yaml")
