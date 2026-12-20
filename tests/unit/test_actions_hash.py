"""`actions_hash`: đổi đầu vào của danh sách sự kiện thì đổi (`data-model.md`)."""

from datetime import date
from typing import Any

from stock_analysis.core.adjustment.actions_hash import actions_hash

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


def test_order_other_symbols_and_the_file_path_do_not_matter() -> None:
    assert digest(DIVIDEND, SPLIT) == digest(SPLIT, DIVIDEND)
    assert digest(DIVIDEND) == digest(DIVIDEND, OTHER)
    assert digest(DIVIDEND) == digest(DIVIDEND, file="elsewhere.yaml")
    assert digest(DIVIDEND) == digest(dict(reversed(DIVIDEND.items())))
