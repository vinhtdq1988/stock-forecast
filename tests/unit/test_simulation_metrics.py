"""Chỉ số của mô phỏng trên chuỗi ngắn tính tay (spec 004, FR-008)."""

from datetime import date

import pytest

from stock_analysis.backtest.simulation import EquityPoint, SimulationResult, Trade
from stock_analysis.backtest.simulation_metrics import (
    annual_difference,
    annual_return,
    equity_summary,
    max_drawdown,
    sharpe,
    sortino,
    summarize,
)

DAYS = [date(2023, 12, 28), date(2023, 12, 29), date(2024, 1, 2)]


def points(*values: float, invested: float = 50.0) -> tuple[EquityPoint, ...]:
    return tuple(EquityPoint(day, value, invested) for day, value in zip(DAYS, values, strict=True))


def trade(pnl: float, *, sector: str = "bank", sessions: int = 4) -> Trade:
    return Trade("AAA", sector, DAYS[0], DAYS[2], 1, 100.0, 100.0 + pnl, sessions, "expired")


def result(*trades: Trade, traded: float = 0.0) -> SimulationResult:
    return SimulationResult(
        equity=points(110.0, 99.0, 108.9),
        orders=(),
        decisions=(),
        trades=trades,
        blocked={},
        traded=traded,
        approximate=False,
    )


def test_returns_risk_and_drawdown() -> None:
    # Vốn 100 → 110 → 99 → 108,9: lợi suất +10%, −10%, +10%; trung bình 3,3333%.
    values = [110.0, 99.0, 108.9]

    assert annual_return(values, 100.0) == pytest.approx(1.089 ** (250 / 3) - 1)
    # Độ lệch chuẩn mẫu 0,11547; 0,033333 / 0,11547 × √250 = 4,5644.
    assert sharpe(values, 100.0) == pytest.approx(4.5644, abs=1e-4)
    # Độ lệch phía giảm √(0,01 / 3) = 0,057735; 0,57735 × √250 = 9,1287.
    assert sortino(values, 100.0) == pytest.approx(9.1287, abs=1e-4)
    # Từ đỉnh 110 xuống 99.
    assert max_drawdown(values, 100.0) == pytest.approx(-0.1)


def test_a_series_with_missing_sessions_is_annualized_over_the_whole_period() -> None:
    # Ba phiên có giá trong giai đoạn sáu phiên: 250 / 6 giai đoạn và 125 lợi suất mỗi năm.
    found = equity_summary(points(110.0, 99.0, 108.9), 100.0, sessions=6)

    assert found["total_return"] == pytest.approx(0.089)
    assert found["annual_return"] == pytest.approx(1.089 ** (250 / 6) - 1)
    assert found["sharpe"] == pytest.approx(4.5644 / 2**0.5, abs=1e-4)
    assert found["sortino"] == pytest.approx(9.1287 / 2**0.5, abs=1e-4)


def test_a_flat_or_losing_start_is_handled() -> None:
    assert sharpe([100.0, 100.0], 100.0) is None
    assert sortino([101.0, 102.0], 100.0) is None
    # Sụt ngay từ vốn ban đầu cũng tính.
    assert max_drawdown([80.0, 90.0], 100.0) == pytest.approx(-0.2)


def test_the_trade_figures() -> None:
    found = summarize(result(trade(30), trade(-10, sessions=10), trade(20), traded=318.0), 100.0)

    assert found["total_return"] == pytest.approx(0.089)
    assert found["trades"] == 3
    assert found["win_rate"] == pytest.approx(2 / 3)
    assert found["profit_factor"] == pytest.approx(5.0)
    assert found["holding_sessions"] == pytest.approx(6.0)
    # Tài sản bình quân 317,9 / 3; 318 / (317,9 / 3) = 3,00094 vòng trong 3 phiên → × 250 / 3.
    assert found["turnover"] == pytest.approx(318 / (317.9 / 3) * 250 / 3)
    assert found["exposure"] == pytest.approx((50 / 110 + 50 / 99 + 50 / 108.9) / 3)


def test_no_trade_and_no_losing_trade() -> None:
    empty = summarize(result(), 100.0)
    winners = summarize(result(trade(5)), 100.0)

    assert (empty["trades"], empty["win_rate"], empty["profit_factor"]) == (0, None, None)
    assert empty["holding_sessions"] is None
    assert (winners["win_rate"], winners["profit_factor"]) == (1.0, None)


def test_results_are_split_by_year_and_by_sector() -> None:
    found = summarize(result(trade(30), trade(-10), trade(20, sector="retail")), 100.0)

    # 2023: 100 → 99; 2024: 99 → 108,9.
    assert found["by_year"] == {"2023": pytest.approx(-0.01), "2024": pytest.approx(0.1)}
    assert found["by_sector"]["bank"] == {
        "trades": 2,
        "pnl": pytest.approx(20.0),
        "win_rate": pytest.approx(0.5),
    }
    assert found["by_sector"]["retail"]["pnl"] == pytest.approx(20.0)


def series(step: float, count: int) -> list[float]:
    return [100.0 * (1 + step) ** (i + 1) for i in range(count)]


def test_the_difference_of_two_steady_series_has_no_spread() -> None:
    better, worse = series(0.001, 100), series(0.0005, 100)

    found = annual_difference(better, worse, capital=100.0, samples=200, confidence=0.95, seed=1)

    expected = 1.001**250 - 1.0005**250
    assert found["value"] == pytest.approx(expected)
    assert found["ci"] == pytest.approx([expected, expected])


def test_the_interval_repeats_with_the_same_seed() -> None:
    wavy = [100.0 + (i % 7) for i in range(120)]
    flat = [100.0] * 120

    def measure(seed: int) -> dict[str, object]:
        return annual_difference(wavy, flat, capital=100.0, samples=200, confidence=0.95, seed=seed)

    assert measure(1) == measure(1)
    assert measure(1)["ci"] != measure(2)["ci"]


def test_series_of_different_lengths_are_refused() -> None:
    with pytest.raises(ValueError, match="cùng số phiên"):
        annual_difference([1.0], [1.0, 2.0], capital=1.0, samples=10, confidence=0.95, seed=1)
