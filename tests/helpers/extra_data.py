"""Dữ liệu bổ sung giả: dòng tiền, độ rộng toàn sàn và số liệu quý."""

import json
from collections.abc import Sequence
from datetime import date, timedelta

from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.extra_data import (
    BreadthDay,
    ExtraBatch,
    ExtraData,
    FlowDay,
    QuarterReport,
)

SYMBOL = "MBB"


def flows(days: Sequence[date], net: float, *, symbol: str = SYMBOL) -> tuple[FlowDay, ...]:
    return tuple(FlowDay(symbol, day, foreign_net=net) for day in days)


def breadth(days: Sequence[date], up: int, down: int) -> tuple[BreadthDay, ...]:
    return tuple(BreadthDay(day, up, down, 0) for day in days)


def quarter_end(year: int, quarter: int) -> date:
    following = date(year + quarter // 4, quarter % 4 * 3 + 1, 1)
    return following - timedelta(days=1)


def reports(
    first_year: int, profits: Sequence[float], *, equity: float = 1000.0, symbol: str = SYMBOL
) -> tuple[QuarterReport, ...]:
    """Các quý liền nhau từ quý 1 của `first_year`, công bố 30 ngày sau khi hết quý."""
    found = []
    for position, profit in enumerate(profits):
        year, quarter = first_year + position // 4, position % 4 + 1
        found.append(
            QuarterReport(
                symbol,
                f"{year}Q{quarter}",
                quarter_end(year, quarter) + timedelta(days=30),
                net_profit=profit,
                equity=equity,
            )
        )
    return tuple(found)


def full_extra(days: Sequence[date], *, net: float = 1e9) -> ExtraData:
    """Đủ cả ba loại cho các phiên `days`; số liệu quý tăng dần, đủ dài cho `fundamental`."""
    years = days[-1].year - days[0].year + 4
    profits = [10.0 + number for number in range(years * 4)]
    return ExtraData(
        flows=flows(days, net),
        breadth=breadth(days, 300, 100),
        reports=reports(days[0].year - 3, profits, equity=200.0),
    )


class SampleSource:
    """Nguồn mẫu đọc một phản hồi JSON, dùng để kiểm hợp đồng `ExtraDataSource`."""

    id = "sample"

    def __init__(self, response: str, status: int = 200) -> None:
        self.response, self.status, self.calls = response, status, 0

    def fetch(self, symbols: Sequence[str], start: date, end: date) -> ExtraBatch:
        self.calls += 1
        if self.status != 200:
            raise SourceDataError(f"Nguồn từ chối truy cập: HTTP {self.status}")
        try:
            data = json.loads(self.response)
        except json.JSONDecodeError as error:
            raise SourceDataError("Phản hồi không phải JSON") from error
        found, problems = [], []
        for item in data.get("quarters", []):
            if item["symbol"] not in symbols:
                continue
            published = item.get("published")
            try:
                found.append(
                    QuarterReport(
                        item["symbol"],
                        item["quarter"],
                        None if published is None else date.fromisoformat(published),
                        net_profit=float(item["net_profit"]),
                        equity=float(item["equity"]),
                    )
                )
            except (KeyError, ValueError) as error:
                problems.append(f"{item['symbol']}: dòng hỏng ({type(error).__name__}: {error})")
        return ExtraBatch(reports=tuple(found), problems=tuple(problems))
