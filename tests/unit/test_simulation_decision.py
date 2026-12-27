"""Bảng quyết định FR-016: ba dòng, biên 0 và chỉ dùng cấu hình chính (tiêu chí 22, 24, 25)."""

import pytest

from stock_analysis.backtest.simulation_decision import (
    NOT_BETTER,
    REFERENCE_ONLY,
    decide,
    row_of,
)
from stock_analysis.core.errors import ConfigError

Found = dict[tuple[str, str], tuple[float, list[float] | None]]


@pytest.mark.parametrize(
    ("difference", "ci", "row"),
    [
        (-0.01, [-0.05, 0.03], "stop"),
        (0.0, [0.0, 0.0], "stop"),
        (1e-9, [-0.05, 0.05], "expand_more_samples"),
        (0.02, [0.0, 0.05], "expand_more_samples"),
        (0.02, [1e-9, 0.05], "expand"),
        (0.02, None, "expand_more_samples"),
    ],
)
def test_each_row_of_the_table(difference: float, ci: list[float] | None, row: str) -> None:
    assert row_of(difference, ci) == row


def test_only_the_main_configuration_decides() -> None:
    found: Found = {
        ("main", "low"): (0.05, [0.01, 0.09]),
        ("main", "mid"): (-0.01, [-0.05, 0.03]),
        ("no_risk", "mid"): (0.03, [-0.02, 0.08]),
    }

    decision = decide(found, symbols=5)

    assert (decision.row, decision.difference) == ("stop", -0.01)
    assert [(item.variant, item.cost, item.row) for item in decision.others] == [
        ("main", "low", "expand"),
        ("no_risk", "mid", "expand_more_samples"),
    ]
    assert {item.note for item in decision.others} == {REFERENCE_ONLY}
    # Đổi mọi kết quả khác không làm đổi quyết định.
    changed: Found = {**found, ("main", "low"): (-1.0, None), ("no_risk", "mid"): (-1.0, None)}
    assert decide(changed, symbols=5).row == decision.row


def test_the_main_configuration_is_required() -> None:
    with pytest.raises(ConfigError, match="main"):
        decide({("no_risk", "mid"): (0.1, [0.0, 0.2])}, symbols=5)


@pytest.mark.parametrize("difference", [0.0, -0.02])
def test_thirty_symbols_without_an_edge_keep_the_list(difference: float) -> None:
    decision = decide({("main", "mid"): (difference, [-0.1, 0.1])}, symbols=30)

    assert decision.conclusion == NOT_BETTER == "chưa hơn mua và giữ sau chi phí"
    assert "giữ danh sách 30 mã" in decision.next_step


def test_five_symbols_without_an_edge_stop_the_expansion() -> None:
    decision = decide({("main", "mid"): (-0.02, [-0.1, 0.1])}, symbols=5)

    assert "Dừng mở rộng" in decision.next_step


def test_an_uncertain_gain_is_never_called_a_profit() -> None:
    decision = decide({("main", "mid"): (0.02, [-0.1, 0.1])}, symbols=5)

    assert "không được kết luận là có lời" in decision.next_step
