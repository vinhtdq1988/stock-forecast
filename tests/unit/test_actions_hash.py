"""`actions_hash`: đổi đầu vào của danh sách sự kiện thì đổi (`data-model.md`)."""

from datetime import date
from typing import Any

from stock_analysis.core.adjustment.actions_hash import actions_hash
from stock_analysis.core.models import CorporateAction

SETTINGS: dict[str, Any] = {
    "file": "config/corporate_actions.yaml",
    "infer_missing": True,
    "inferred_min_change": 0.002,
    "match_window_sessions": 5,
}
DIVIDEND = {"symbol": "VNM", "ex_date": date(2024, 9, 24), "type": "cash_dividend", "amount": 1500}
SPLIT = {"symbol": "VNM", "ex_date": date(2023, 8, 1), "type": "split", "ratio": 1}
OTHER = {"symbol": "MBB", "ex_date": date(2021, 7, 12), "type": "stock_dividend", "ratio": 0.35}


def digest(*entries: dict[str, Any], version: str = "adjustment@1", **settings: Any) -> str:
    return actions_hash(
        "VNM", entries, settings={**SETTINGS, **settings}, adjustment_version=version
    )


def test_it_is_a_sha256_and_repeatable() -> None:
    assert len(digest(DIVIDEND)) == 64
    assert digest(DIVIDEND) == digest(dict(DIVIDEND))


def test_changing_an_entry_of_the_symbol_changes_it() -> None:
    assert digest(DIVIDEND) != digest({**DIVIDEND, "amount": 1400})
    assert digest(DIVIDEND) != digest()
    assert digest(DIVIDEND) != digest(DIVIDEND, {**SPLIT, "ratio": "sai"})


def test_changing_a_parameter_or_the_adjustment_version_changes_it() -> None:
    assert digest(DIVIDEND) != digest(DIVIDEND, inferred_min_change=0.003)
    assert digest(DIVIDEND) != digest(DIVIDEND, infer_missing=False)
    assert digest(DIVIDEND) != digest(DIVIDEND, version="adjustment@2")


def outside(symbol: str = "VNM", day: date = date(2024, 9, 24), **fields: Any) -> CorporateAction:
    values = {"type": "cash_dividend", "amount": 1500, **fields}
    return CorporateAction.model_validate(
        {"symbol": symbol, "ex_date": day, "source": "vendor_x", **values}
    )


def with_external(*external: CorporateAction, entries: tuple[dict[str, Any], ...] = ()) -> str:
    return actions_hash(
        "VNM", entries, settings=SETTINGS, adjustment_version="adjustment@1", external=external
    )


def test_an_empty_or_missing_external_source_leaves_the_hash_as_before() -> None:
    before = digest(DIVIDEND)

    assert with_external(entries=(DIVIDEND,)) == before
    assert (
        actions_hash(
            "VNM", [DIVIDEND], settings=SETTINGS, adjustment_version="adjustment@1", external=None
        )
        == before
    )


def test_changing_an_external_event_of_the_symbol_changes_it() -> None:
    base = with_external(outside())

    assert base != with_external()
    assert base != with_external(outside(amount=1400))
    assert base != with_external(outside(), outside(day=date(2025, 3, 3)))
    assert base != with_external(outside(source="vendor_y"))


def test_external_events_of_other_symbols_and_their_order_do_not_matter() -> None:
    first, second = outside(), outside(day=date(2025, 3, 3))

    assert with_external(first, second) == with_external(second, first)
    assert with_external(first) == with_external(first, outside(symbol="MBB"))


def test_order_other_symbols_and_the_file_path_do_not_matter() -> None:
    assert digest(DIVIDEND, SPLIT) == digest(SPLIT, DIVIDEND)
    assert digest(DIVIDEND) == digest(DIVIDEND, OTHER)
    assert digest(DIVIDEND) == digest(DIVIDEND, file="elsewhere.yaml")
    assert digest(DIVIDEND) == digest(dict(reversed(DIVIDEND.items())))
