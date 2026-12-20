"""Trường bắt buộc của từng loại sự kiện (`data-model.md`, mục `corporate_actions`)."""

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import CorporateAction


def action(type_: str, **fields: Any) -> CorporateAction:
    values = {"symbol": "VNM", "ex_date": date(2024, 9, 24), "source": "manual", **fields}
    return CorporateAction.model_validate({"type": type_, **values})


@pytest.mark.parametrize(
    ("type_", "fields"),
    [
        ("cash_dividend", {"amount": 1500}),
        ("stock_dividend", {"ratio": 0.35}),
        ("bonus_share", {"ratio": 0.2}),
        ("split", {"ratio": 1}),
        ("rights_issue", {"ratio": 0.5, "price": 10_000}),
    ],
)
def test_each_type_accepts_its_required_fields(type_: str, fields: dict[str, float]) -> None:
    built = action(type_, **fields)

    assert (built.type, built.seq, built.verified, built.factor) == (type_, 1, False, None)


@pytest.mark.parametrize(
    ("type_", "fields"),
    [
        ("cash_dividend", {}),
        ("cash_dividend", {"amount": 0}),
        ("cash_dividend", {"amount": "1500"}),
        ("cash_dividend", {"ratio": 0.1}),
        ("cash_dividend", {"amount": 1500, "ratio": 0.1}),
        ("stock_dividend", {}),
        ("stock_dividend", {"ratio": -0.1}),
        ("bonus_share", {"amount": 1000}),
        ("split", {"ratio": True}),
        ("rights_issue", {"ratio": 0.5}),
        ("rights_issue", {"price": 10_000}),
        ("merger", {"ratio": 0.5}),
    ],
)
def test_missing_or_wrong_fields_are_rejected(type_: str, fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        action(type_, **fields)


def test_inferred_needs_a_factor_and_cannot_come_from_the_user() -> None:
    built = action("inferred", factor=0.9664, source="csv_cafef")

    assert built.factor == 0.9664
    with pytest.raises(ValidationError):
        action("inferred", factor=0.9664)
    with pytest.raises(ValidationError):
        action("inferred", source="csv_cafef")
    with pytest.raises(ValidationError):
        action("inferred", factor=0, source="csv_cafef")
    with pytest.raises(ValidationError):
        action("cash_dividend", amount=1500, factor=0.9)


def test_verified_needs_a_manual_entry_with_a_reference() -> None:
    fields = {"amount": 1500, "verified": True}

    assert action("cash_dividend", source_ref="Thông báo HOSE", **fields).verified
    for bad in ({}, {"source_ref": ""}, {"source_ref": "x", "source": "csv_cafef"}):
        with pytest.raises(ValidationError):
            action("cash_dividend", **{**fields, **bad})
    with pytest.raises(ValidationError):
        action("inferred", factor=0.9, source="csv_cafef", source_ref="x", verified=True)
