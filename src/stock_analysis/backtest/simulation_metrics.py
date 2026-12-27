"""Chỉ số của mô phỏng và khoảng tin cậy của chênh lệch lợi nhuận (spec 004, FR-008).

Lợi suất tính theo phiên, quy ra năm bằng 250 phiên. Sharpe và Sortino dùng lãi phi rủi ro 0%. Chỉ
số không tính được (chưa có lệnh, không có lệnh lỗ, tài sản không đổi) là `None`.

`sessions` là độ dài giai đoạn. Chỉ cần truyền khi chuỗi thiếu phiên: quy ra năm theo số phiên có
giá sẽ thổi phồng kết quả, vì một lợi suất có thể trải qua nhiều phiên.
"""

import math
from collections.abc import Sequence
from typing import Any

import numpy as np

from stock_analysis.backtest.bootstrap import block_weights, interval
from stock_analysis.backtest.simulation import EquityPoint, SimulationResult, Trade

SESSIONS_PER_YEAR = 250
# Mỗi khối lấy mẫu dài một tháng giao dịch, để giữ tương quan giữa các phiên gần nhau.
BLOCK_SESSIONS = 20


def _returns(values: Sequence[float], capital: float) -> np.ndarray:
    levels = np.array([capital, *values], dtype=float)
    found: np.ndarray = levels[1:] / levels[:-1] - 1
    return found


def annual_return(values: Sequence[float], capital: float, *, sessions: int | None = None) -> float:
    return float((values[-1] / capital) ** (SESSIONS_PER_YEAR / (sessions or len(values))) - 1)


def _returns_per_year(values: Sequence[float], sessions: int | None) -> float:
    """Số lợi suất bình quân mỗi năm; bằng 250 khi chuỗi đủ phiên."""
    return SESSIONS_PER_YEAR * len(values) / (sessions or len(values))


def sharpe(values: Sequence[float], capital: float, *, sessions: int | None = None) -> float | None:
    returns = _returns(values, capital)
    spread = float(returns.std(ddof=1)) if len(returns) > 1 else 0.0
    if spread <= 1e-12:
        return None
    return float(returns.mean()) / spread * math.sqrt(_returns_per_year(values, sessions))


def sortino(
    values: Sequence[float], capital: float, *, sessions: int | None = None
) -> float | None:
    returns = _returns(values, capital)
    downside = math.sqrt(float(np.mean(np.minimum(returns, 0.0) ** 2)))
    if downside <= 1e-12:
        return None
    return float(returns.mean()) / downside * math.sqrt(_returns_per_year(values, sessions))


def max_drawdown(values: Sequence[float], capital: float) -> float:
    """Mức sụt lớn nhất từ đỉnh, là số âm hoặc 0; đỉnh đầu tiên là vốn ban đầu."""
    levels = np.array([capital, *values], dtype=float)
    return float((levels / np.maximum.accumulate(levels) - 1).min())


def equity_summary(
    equity: Sequence[EquityPoint], capital: float, *, sessions: int | None = None
) -> dict[str, Any]:
    """Các chỉ số chỉ cần chuỗi tài sản; dùng cho cả chiến lược lẫn mốc so sánh."""
    values = [point.equity for point in equity]
    return {
        "total_return": values[-1] / capital - 1,
        "annual_return": annual_return(values, capital, sessions=sessions),
        "sharpe": sharpe(values, capital, sessions=sessions),
        "sortino": sortino(values, capital, sessions=sessions),
        "max_drawdown": max_drawdown(values, capital),
        "by_year": _by_year(equity, capital),
    }


def _by_year(equity: Sequence[EquityPoint], capital: float) -> dict[str, float]:
    ends: dict[str, float] = {}
    for point in equity:
        ends[str(point.day.year)] = point.equity
    found, start = {}, capital
    for year, end in ends.items():
        found[year] = end / start - 1
        start = end
    return found


def _win_rate(trades: Sequence[Trade]) -> float | None:
    return sum(item.pnl > 0 for item in trades) / len(trades) if trades else None


def summarize(result: SimulationResult, capital: float) -> dict[str, Any]:
    """Mọi chỉ số của một lần mô phỏng, dạng ghi được thành JSON."""
    trades = result.trades
    gains = sum(item.pnl for item in trades if item.pnl > 0)
    losses = -sum(item.pnl for item in trades if item.pnl < 0)
    average = sum(point.equity for point in result.equity) / len(result.equity)
    sectors = sorted({item.sector for item in trades})
    by_sector = {name: [item for item in trades if item.sector == name] for name in sectors}
    return {
        **equity_summary(result.equity, capital),
        "trades": len(trades),
        "win_rate": _win_rate(trades),
        "profit_factor": gains / losses if losses > 0 else None,
        "turnover": result.traded / average * SESSIONS_PER_YEAR / len(result.equity),
        "holding_sessions": (
            sum(item.sessions_held for item in trades) / len(trades) if trades else None
        ),
        "exposure": sum(point.invested / point.equity for point in result.equity)
        / len(result.equity),
        "by_sector": {
            name: {
                "trades": len(found),
                "pnl": sum(item.pnl for item in found),
                "win_rate": _win_rate(found),
            }
            for name, found in by_sector.items()
        },
        "blocked": dict(result.blocked),
        "approximate": result.approximate,
    }


def annual_difference(
    strategy: Sequence[float],
    benchmark: Sequence[float],
    *,
    capital: float,
    samples: int,
    confidence: float,
    seed: int,
) -> dict[str, Any]:
    """Chênh lệch lợi nhuận hằng năm và khoảng tin cậy, lấy mẫu theo khối phiên chung hai bên."""
    if len(strategy) != len(benchmark):
        raise ValueError("Hai chuỗi tài sản phải có cùng số phiên")
    logs = np.log1p(np.column_stack([_returns(strategy, capital), _returns(benchmark, capital)]))
    weights = block_weights(len(logs), block=BLOCK_SESSIONS, samples=samples, seed=seed)
    annual = np.exp(weights @ logs / len(logs) * SESSIONS_PER_YEAR) - 1
    return {
        "value": annual_return(strategy, capital) - annual_return(benchmark, capital),
        "ci": interval(annual[:, 0] - annual[:, 1], confidence),
    }
