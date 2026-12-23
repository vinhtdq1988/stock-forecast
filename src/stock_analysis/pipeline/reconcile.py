"""Đối chiếu giá gốc và khối lượng giữa các nguồn (FR-023).

Đọc từ **kho thô** của từng nguồn (chỉ file `raw`), không đọc `daily_bars` vì bảng đó mỗi ngày chỉ
giữ một nguồn. Mỗi ngày lấy từ file mới nhất có ngày đó. Nguồn đầu tiên là nguồn tham chiếu; mỗi
nguồn còn lại được so với nó.

Không có `fetch` thì chỉ đọc kho thô, không gọi mạng. Có `fetch` thì mỗi nguồn được gọi đúng một
lần (cho phiên gần nhất), nên số yêu cầu không phụ thuộc số mã hay số phiên.
"""

import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import RawFileSet, ReconcileResult
from stock_analysis.core.ports import Clock, MarketDataSource, RawStore, ReconcileRepository
from stock_analysis.core.reconcile import RawBar, compare, points_from_frame
from stock_analysis.pipeline.ingest import latest_session, selected_symbols
from stock_analysis.reporting.reconcile_report import write_reconcile_report

logger = logging.getLogger(__name__)

Points = dict[str, dict[date, RawBar]]


@dataclass
class ReconcileOutcome:
    """Kết quả một lần đối chiếu.

    `errors` theo tên nguồn hoặc `nguồn/mã`; một lỗi không làm hỏng kết quả của mã khác.
    """

    run_id: str
    results: list[ReconcileResult] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)
    report_path: Path | None = None

    @property
    def failed(self) -> int:
        """Số kết quả `FAIL`."""
        return sum(1 for result in self.results if result.verdict == "FAIL")

    @property
    def summary(self) -> str:
        counts = {
            verdict: sum(1 for r in self.results if r.verdict == verdict)
            for verdict in ("PASS", "FAIL", "NO_DATA")
        }
        parts = [f"{verdict} {count}" for verdict, count in counts.items()]
        text = f"đối chiếu {len(self.results)} kết quả: {', '.join(parts)}"
        return f"{text}; {len(self.errors)} lỗi" if self.errors else text


def _window(
    calendar: TradingCalendar,
    config: AppConfig,
    clock: Clock,
    date_from: date | None,
    date_to: date | None,
) -> tuple[list[date], int]:
    """Các phiên cần so và số phiên cửa sổ dùng cho `compare`."""
    end = date_to or latest_session(clock, calendar, config)
    if not calendar.is_trading_day(end):
        end = calendar.previous_trading_day(end)
    size = config.reconcile.window_sessions
    if date_from is None:
        sessions = calendar.trading_days(calendar.add_sessions(end, -(size - 1)), end)
    else:
        sessions = calendar.trading_days(date_from, end)
        size = max(len(sessions), 1)
    if not sessions:
        raise ConfigError(f"Không có phiên giao dịch nào trong khoảng đối chiếu đến {end}")
    return sessions, size


def _load(
    source: MarketDataSource, store: RawStore, symbols: Sequence[str], sessions: Sequence[date]
) -> tuple[Points, dict[str, str]]:
    """Giá gốc từng mã của nguồn: mỗi ngày lấy từ file `raw` mới nhất có ngày đó.

    File có ngày cuối trước phiên đầu của cửa sổ không thể có ngày nào trong cửa sổ nên bỏ qua.
    """
    files = [
        file
        for file in store.list(source=source.id, dataset="raw")
        if file.file_date >= sessions[0]
    ]
    points: Points = {symbol: {} for symbol in symbols}
    problems: dict[str, str] = {}
    wanted = set(sessions)
    for file in reversed(files):
        batch = source.read_bars(RawFileSet(raw=file), symbols)
        problems.update(batch.symbol_errors)
        for symbol, frame in batch.bars.groupby("symbol"):
            if symbol not in points:
                continue
            for day, bar in points_from_frame(frame).items():
                if day in wanted:
                    points[str(symbol)].setdefault(day, bar)
        if all(wanted <= points[symbol].keys() for symbol in symbols):
            break
    return points, {s: r for s, r in problems.items() if not points.get(s)}


def run_reconcile(
    *,
    sources: Sequence[MarketDataSource],
    store: RawStore,
    repository: ReconcileRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    symbols: Sequence[str] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    fetch: bool = False,
) -> ReconcileOutcome:
    """So từng nguồn với nguồn đầu tiên cho từng mã; lưu kết quả và ghi báo cáo.

    Lỗi của một nguồn hoặc một mã được ghi vào `errors` và không làm hỏng các cặp khác. Báo
    `ConfigError` khi có dưới hai nguồn.
    """
    if len(sources) < 2:
        raise ConfigError("Đối chiếu cần ít nhất hai nguồn dữ liệu")
    selected = selected_symbols(config, symbols)
    sessions, size = _window(calendar, config, clock, date_from, date_to)
    settings = config.reconcile.model_copy(update={"window_sessions": size})
    run_id = run_context.current().run_id or str(uuid.uuid4())
    outcome = ReconcileOutcome(run_id=run_id)

    loaded: dict[str, Points] = {}
    for source in sources:
        if fetch:
            _fetch_latest(source, sessions[-1], outcome.errors)
        try:
            points, problems = _load(source, store, selected, sessions)
        except Exception as error:  # cô lập lỗi từng nguồn
            logger.exception("đọc kho thô của nguồn %s lỗi", source.id)
            _note(outcome.errors, source.id, f"{type(error).__name__}: {error}")
            continue
        if not any(points.values()):
            _note(
                outcome.errors, source.id, "kho thô chưa có dữ liệu giá gốc trong khoảng đối chiếu"
            )
            continue
        loaded[source.id] = points
        for symbol, reason in problems.items():
            outcome.errors[f"{source.id}/{symbol}"] = reason

    reference = sources[0]
    for other in sources[1:]:
        if reference.id not in loaded or other.id not in loaded:
            continue
        for symbol in selected:
            if (
                f"{reference.id}/{symbol}" in outcome.errors
                or f"{other.id}/{symbol}" in outcome.errors
            ):
                continue
            outcome.results.append(
                compare(
                    loaded[reference.id][symbol],
                    loaded[other.id][symbol],
                    sessions,
                    settings,
                    symbol=symbol,
                    source_a=reference.id,
                    source_b=other.id,
                )
            )

    if outcome.results:
        repository.save_results(run_id, outcome.results, at=clock.now())
    path = reports_dir / "reconcile" / f"{run_id}.md"
    write_reconcile_report(path, outcome.results, run_id=run_id, errors=outcome.errors)
    outcome.report_path = path
    return outcome


def _fetch_latest(source: MarketDataSource, session: date, errors: dict[str, str]) -> None:
    """Nhờ nguồn bảo đảm kho thô có dữ liệu phiên `session`: đúng một yêu cầu mỗi nguồn."""
    try:
        result = source.fetch(session)
    except Exception as error:  # cô lập lỗi từng nguồn
        logger.exception("lấy dữ liệu của nguồn %s lỗi", source.id)
        _note(errors, source.id, f"lấy dữ liệu lỗi: {type(error).__name__}: {error}")
        return
    if result.status != "ready":
        _note(errors, source.id, f"{result.status}: {result.reason}")


def _note(errors: dict[str, str], name: str, reason: str) -> None:
    errors[name] = f"{errors[name]}; {reason}" if name in errors else reason
