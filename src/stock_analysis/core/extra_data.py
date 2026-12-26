"""Dữ liệu bổ sung ngoài giá: dòng tiền, độ rộng toàn sàn và số liệu quý (spec 003, US4).

Một phân tích của ngày D chỉ thấy dòng tiền và độ rộng đến D, và số liệu quý **đã công bố** đến D.
Chạy hằng ngày và backtest cùng cắt bằng `cut_extra`.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from stock_analysis.core.models import Direction


@dataclass(frozen=True)
class FlowDay:
    """Giá trị mua trừ bán của khối ngoại, tự doanh, và giá trị thỏa thuận một phiên (đồng)."""

    symbol: str
    day: date
    foreign_net: float | None = None
    proprietary_net: float | None = None
    put_through: float | None = None


@dataclass(frozen=True)
class BreadthDay:
    """Số mã tăng, giảm và đứng giá của **toàn sàn** trong một phiên."""

    day: date
    advancing: int
    declining: int
    unchanged: int

    @property
    def total(self) -> int:
        return self.advancing + self.declining + self.unchanged


@dataclass(frozen=True)
class QuarterReport:
    """Số liệu một quý (`2024Q1`). `report_date` là ngày công bố; nguồn không cho biết thì trống và
    số liệu này không được dùng."""

    symbol: str
    quarter: str
    report_date: date | None
    net_profit: float | None = None
    equity: float | None = None


@dataclass(frozen=True)
class ExtraBatch:
    """Kết quả một lần hỏi nguồn. `problems` là các dòng bị bỏ, kèm lý do."""

    flows: tuple[FlowDay, ...] = ()
    breadth: tuple[BreadthDay, ...] = ()
    reports: tuple[QuarterReport, ...] = ()
    problems: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExtraData:
    """Dữ liệu bổ sung của một mã, xếp theo ngày. `breadth` chung cho mọi mã.

    Một quý có thể có nhiều dòng: mỗi lần số liệu bị sửa là một dòng với ngày công bố mới.
    """

    flows: tuple[FlowDay, ...] = ()
    breadth: tuple[BreadthDay, ...] = ()
    reports: tuple[QuarterReport, ...] = ()

    @property
    def is_empty(self) -> bool:
        return not (self.flows or self.breadth or self.reports)


def cut_extra(data: ExtraData, as_of: date) -> ExtraData:
    """Phần đã biết tại `as_of`. Giữ mọi bản của từng quý, nên cắt hai lần vẫn đúng."""
    return ExtraData(
        flows=tuple(item for item in data.flows if item.day <= as_of),
        breadth=tuple(item for item in data.breadth if item.day <= as_of),
        reports=tuple(
            item
            for item in data.reports
            if item.report_date is not None and item.report_date <= as_of
        ),
    )


def known_quarters(reports: Iterable[QuarterReport]) -> list[QuarterReport]:
    """Bản công bố mới nhất của từng quý, quý cũ nhất trước."""
    latest: dict[str, QuarterReport] = {}
    for item in sorted(reports, key=lambda one: (one.quarter, one.report_date or date.min)):
        latest[item.quarter] = item
    return list(latest.values())


def vote(parts: Mapping[str, Direction], minimum: float) -> tuple[Direction, float]:
    """Hướng và độ mạnh từ trung bình các thành phần; chưa tới `minimum` thì không nghiêng."""
    score = sum(parts.values()) / len(parts) if parts else 0.0
    if score == 0 or abs(score) < minimum:
        return 0, 0.0
    return (1 if score > 0 else -1), abs(score)


def side(value: float, low: float, high: float) -> Direction:
    """1 khi `value` từ `high` trở lên, -1 khi từ `low` trở xuống, còn lại 0."""
    if value >= high:
        return 1
    return -1 if value <= low else 0


def next_quarter(quarter: str) -> str:
    year, number = int(quarter[:4]), int(quarter[-1])
    return f"{year + number // 4}Q{number % 4 + 1}"


def trailing_run(reports: Sequence[QuarterReport]) -> list[QuarterReport]:
    """Đoạn quý liền nhau dài nhất tính ngược từ quý mới nhất, chỉ gồm quý đủ số liệu."""
    found: list[QuarterReport] = []
    for item in reversed(reports):
        if item.net_profit is None or item.equity is None:
            break
        if found and next_quarter(item.quarter) != found[-1].quarter:
            break
        found.append(item)
    return found[::-1]
