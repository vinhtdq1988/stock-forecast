"""Một lần mô phỏng chiến lược trọn vẹn (`sa simulate run`, spec 004, US2).

Mọi lý do từ chối được xét **trước khi** ghi gì. Mô phỏng chỉ đọc dự báo đã có của một lần backtest,
không tạo dự báo mới và không mở cửa sổ khóa.
"""

import hashlib
import json
import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Protocol

import pandas as pd

from stock_analysis.backtest.holdout import SymbolData, cut_data, cut_table
from stock_analysis.backtest.simulation import (
    EquityPoint,
    Market,
    SimulationResult,
    SymbolInput,
    prepare,
    simulate,
)
from stock_analysis.backtest.simulation_benchmarks import (
    Benchmark,
    buy_and_hold,
    hold_index,
    missing_ranges,
)
from stock_analysis.backtest.simulation_decision import (
    DECISION_RULE,
    SimulationDecision,
    decide,
)
from stock_analysis.backtest.simulation_metrics import (
    annual_difference,
    equity_summary,
    summarize,
)
from stock_analysis.backtest.windows import evaluation_windows
from stock_analysis.config.schema import AppConfig, SimulationConfig, VariantConfig
from stock_analysis.config.trading_rules import rules_hash
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.extra_data import BreadthDay
from stock_analysis.core.fingerprint import data_fingerprint
from stock_analysis.core.models import (
    EXPLORATION,
    LANGUAGES,
    BacktestRun,
    Experiment,
    Instrument,
    SimulationRun,
)
from stock_analysis.core.ports import (
    ArtifactStore,
    Clock,
    SimulationArtifacts,
    SimulationRepository,
)
from stock_analysis.core.trading_rules import TradingRules
from stock_analysis.pipeline.backtest import BacktestSetup, _merged
from stock_analysis.pipeline.experiments import (
    SIMULATION_PREFIX,
    compare_thresholds,
    require_experiment,
    thresholds_snapshot,
)
from stock_analysis.pipeline.extra_data import load_extra
from stock_analysis.pipeline.scorecard import operating_forecasts
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.simulation_report import render_simulation_report

logger = logging.getLogger(__name__)

VN30_INDEX = "VN30"
VN30_FUND = "E1VFVN30"
# Quy tắc chỉ được đọc nhãn dự báo. Các trường điểm tin cậy của backtest đều chưa hiệu chỉnh.
_ALLOWED_FIELDS = {"label"}


@dataclass(frozen=True)
class MarketFile:
    """Số liệu lấy từ file giá điều chỉnh toàn sàn; trống khi không có file phủ hết giai đoạn."""

    breadth: tuple[BreadthDay, ...] = ()
    fund: pd.DataFrame | None = None


class BacktestArtifacts(ArtifactStore, SimulationArtifacts, Protocol):
    """Kho file có cả kết quả backtest lẫn kết quả mô phỏng."""


@dataclass(frozen=True)
class SimulationOutcome:
    """Kết quả của một lần chạy: số liệu tổng hợp, quyết định và nơi lưu."""

    runs: tuple[SimulationRun, ...]
    summary: dict[str, Any]
    decision: SimulationDecision


@dataclass(frozen=True)
class _Checked:
    """Những gì đã đọc và đã kiểm, đủ để mô phỏng."""

    run: BacktestRun
    data: list[SymbolData]
    sessions: tuple[date, ...]
    cutoff: date


# ------------------------------------------------------------------ kiểm điều kiện


def _check_rules(config: AppConfig, experiment: Experiment) -> None:
    name = experiment.experiment_id
    if name == EXPLORATION:
        raise ConfigError(f"Mô phỏng cần một thí nghiệm đã đăng ký, không dùng với `{EXPLORATION}`")
    if experiment.status == "closed":
        raise ConfigError(f"Thí nghiệm “{name}” đã đóng; hãy đăng ký thí nghiệm mới")
    fields = [item for item in config.simulation.signal_fields if item not in _ALLOWED_FIELDS]
    if fields:
        raise ConfigError(
            f"Quy tắc mua bán không được dùng {', '.join(fields)}: điểm tin cậy chưa hiệu chỉnh "
            "(FR-018). Chỉ được dùng `label`"
        )
    current, registered = thresholds_snapshot(config), experiment.registered_thresholds or {}
    missing = [
        key for key in current if key.startswith(SIMULATION_PREFIX) and key not in registered
    ]
    if missing:
        raise ConfigError(
            f"Thí nghiệm “{name}” chưa đăng ký quy tắc mua bán ({', '.join(missing)}). "
            "Hãy đăng ký thí nghiệm mới bằng `sa experiment new`"
        )
    different = compare_thresholds(current, registered).keys
    if different:
        raise ConfigError(
            f"Quy tắc đang dùng khác bản đã đăng ký của “{name}” ở: {', '.join(different)}. "
            "Hãy trả lại quy tắc cũ, hoặc đăng ký thí nghiệm mới bằng `sa experiment new`"
        )


def _check_backtest(
    repository: SimulationRepository, run_id: str, experiment: Experiment, setup: BacktestSetup
) -> BacktestRun:
    run = repository.get_backtest_run(run_id)
    if run is None:
        raise ConfigError(f"Không có lần backtest “{run_id}” trong bản sao")
    if run.experiment_id != experiment.experiment_id:
        raise ConfigError(
            f"Lần backtest “{run_id}” thuộc thí nghiệm “{run.experiment_id}”, không thuộc "
            f"“{experiment.experiment_id}”"
        )
    if run.status != "ok":
        raise ConfigError(
            f"Lần backtest “{run_id}” có trạng thái {run.status}; mô phỏng cần đủ mọi mã (ok)"
        )
    if run.model_spec_version != setup.version.model_spec_version:
        raise ConfigError(
            f"Phiên bản mô hình của lần backtest là {run.model_spec_version}, khác bản đang dùng "
            f"{setup.version.model_spec_version}"
        )
    return run


def _period(
    config: AppConfig,
    repository: SimulationRepository,
    calendar: TradingCalendar,
    run: BacktestRun,
) -> tuple[date, date]:
    """Ngày đầu và cuối của giai đoạn; từ chối cửa sổ còn khóa hoặc không liền nhau."""
    windows = evaluation_windows(
        config.backtest.test_windows,
        calendar=calendar,
        opened=[item.window_id for item in repository.list_holdout_usage()],
    )
    chosen = [window for window in windows if window.window_id in run.windows]
    if not chosen or len(chosen) != len(run.windows):
        raise ConfigError("Cấu hình hiện tại không có đủ các cửa sổ của lần backtest")
    locked = [window.window_id for window in chosen if window.status == "locked"]
    if locked:
        raise ConfigError(f"Cửa sổ {', '.join(locked)} còn khóa; mô phỏng không được dùng")
    first, last = chosen[0], chosen[-1]
    if len([w for w in windows if first.start <= w.start <= last.start]) != len(chosen):
        raise ConfigError("Các cửa sổ của lần backtest không liền nhau nên không mô phỏng được")
    return first.start, last.end


def _check(
    setup: BacktestSetup,
    *,
    repository: SimulationRepository,
    calendar: TradingCalendar,
    rules: TradingRules,
    experiment_id: str,
    backtest_run_id: str,
) -> _Checked:
    """Mọi điều kiện của plan; chỉ đọc."""
    config = setup.config
    experiment = require_experiment(repository, experiment_id)
    _check_rules(config, experiment)
    run = _check_backtest(repository, backtest_run_id, experiment, setup)
    start, cutoff = _period(config, repository, calendar, run)

    instruments = [Instrument.model_validate(i.model_dump()) for i in config.universe.symbols]
    unverified = rules.unverified(start, cutoff, {item.exchange for item in instruments})
    if unverified:
        names = ", ".join(f"{item.rule} ({item.exchange}, từ {item.start})" for item in unverified)
        raise ConfigError(
            f"Quy tắc thị trường chưa được đối chiếu với văn bản gốc: {names}. Chủ dự án đối chiếu "
            f"rồi đặt `verified: true` trong {config.simulation.trading_rules_file}"
        )

    data = [
        cut_data(
            SymbolData(
                instrument=item,
                bars=repository.load_bars(item.symbol),
                actions=tuple(repository.load_actions(item.symbol)),
            ),
            cutoff,
        )
        for item in instruments
    ]
    needs_extra = setup.model_factory().needs_extra_data
    extra = load_extra(repository, [i.symbol for i in instruments], cutoff) if needs_extra else {}
    current = data_fingerprint(
        bars=pd.concat(
            [item.bars.assign(symbol=item.instrument.symbol) for item in data], ignore_index=True
        ),
        actions=[action for item in data for action in item.actions],
        index_bars=cut_table(repository.load_index_bars(setup.index_code), cutoff),
        history_start=config.analysis.history_start,
        as_of=cutoff,
        extra=_merged(list(extra.values())) if needs_extra else None,
    )
    if current != run.data_hash:
        raise ConfigError(
            "Dữ liệu trong bản sao đã khác lúc chạy backtest nguồn. Hãy chạy lại `sa backtest`"
        )
    traded = {stamp.date() for item in data for stamp in item.bars["date"]}
    sessions = tuple(day for day in calendar.trading_days(start, cutoff) if day in traded)
    if len(sessions) < 2:
        raise ConfigError("Giai đoạn mô phỏng phải có ít nhất hai phiên có giá")
    return _Checked(run, data, sessions, cutoff)


# ------------------------------------------------------------------ mô phỏng


def _digest(*parts: Any) -> str:
    text = "\n".join(
        part.to_csv(index=False, lineterminator="\n")
        if isinstance(part, pd.DataFrame)
        else json.dumps(part, sort_keys=True, ensure_ascii=False, default=str)
        for part in parts
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def rule_hash(config: SimulationConfig, variant: VariantConfig) -> str:
    """Mã của một bộ quy tắc mua bán. Mức chi phí là điều kiện đo nên không nằm trong mã."""
    data = config.model_dump(
        mode="json", exclude={"variants", "costs", "trading_rules_file", "signal_fields"}
    )
    return _digest({**data, "variant": variant.model_dump(mode="json", exclude={"name"})})


def _labels(forecasts: pd.DataFrame, symbol: str, horizon: str) -> dict[date, str]:
    own = forecasts[(forecasts["symbol"] == symbol) & (forecasts["horizon"] == horizon)]
    return dict(zip(own["as_of_date"], own["label"].astype(str), strict=True))


def _vn30_prices(
    repository: SimulationRepository, market_file: MarketFile, sessions: Sequence[date]
) -> tuple[str | None, pd.DataFrame]:
    """(`index`, `fund` hoặc trống, giá VN30). Có chỉ số thì không dùng quỹ."""
    first, last = pd.Timestamp(sessions[0]), pd.Timestamp(sessions[-1])
    for source, table in (
        ("index", repository.load_index_bars(VN30_INDEX)),
        ("fund", market_file.fund),
    ):
        if table is None:
            continue
        inside = table[table["date"].between(first, last)]
        if not inside.empty:
            return source, inside[["date", "open", "close"]].reset_index(drop=True)
    return None, pd.DataFrame({"date": [], "open": [], "close": []})


def _rows(items: Sequence[Any], columns: Sequence[str], **labels: str) -> pd.DataFrame:
    table = pd.DataFrame([asdict(item) for item in items], columns=list(columns))
    for position, (name, value) in enumerate(labels.items()):
        table.insert(position, name, value)
    return table


_EQUITY = ("day", "equity", "invested")
_ORDERS = ("decided_on", "day", "symbol", "side", "shares", "price", "reason")
_TRADES = (
    "symbol",
    "sector",
    "entry_day",
    "exit_day",
    "shares",
    "cost",
    "proceeds",
    "sessions_held",
    "reason",
)


def _result_tables(result: SimulationResult, variant: str, cost: str) -> dict[str, pd.DataFrame]:
    return {
        "equity": _rows(result.equity, _EQUITY, variant=variant, cost_level=cost),
        "orders": _rows(result.orders, _ORDERS, variant=variant, cost_level=cost),
        "trades": _rows(result.trades, _TRADES, variant=variant, cost_level=cost),
    }


def _benchmark(found: Benchmark, capital: float, sessions: int) -> dict[str, Any] | None:
    """`sessions` là độ dài giai đoạn, vì mốc VN30 có thể thiếu phiên."""
    if len(found.equity) < 2:
        return None
    return {
        **equity_summary(found.equity, capital, sessions=sessions),
        "approximate": found.approximate,
    }


def _values(equity: Sequence[EquityPoint]) -> list[float]:
    return [point.equity for point in equity]


@dataclass(frozen=True)
class _Measured:
    results: dict[str, dict[str, dict[str, Any]]]
    benchmarks: dict[str, dict[str, Any]]
    missing: tuple[date, ...]
    tables: dict[str, pd.DataFrame]


def _measure(market: Market, config: AppConfig, vn30: pd.DataFrame) -> _Measured:
    """Chạy mọi biến thể ở mọi mức chi phí, cùng ba mốc so sánh."""
    settings = config.simulation
    capital, symbols = settings.capital, tuple(market.inputs)
    results: dict[str, dict[str, dict[str, Any]]] = {item.name: {} for item in settings.variants}
    benchmarks: dict[str, dict[str, Any]] = {}
    parts: dict[str, list[pd.DataFrame]] = {}
    missing: tuple[date, ...] = ()
    length = len(market.sessions)
    for cost in settings.costs:
        group = buy_and_hold(market, symbols, config=settings, cost=cost)
        index = hold_index(vn30, market.sessions, capital=capital, cost=cost)
        single = {
            name: buy_and_hold(market, [name], config=settings, cost=cost) for name in symbols
        }
        missing = index.missing
        benchmarks[cost.name] = {
            "group": _benchmark(group, capital, length),
            "vn30": _benchmark(index, capital, length),
            "symbols": {name: _benchmark(found, capital, length) for name, found in single.items()},
        }
        for name, found in {"group": group, "vn30": index, **single}.items():
            parts.setdefault("benchmarks", []).append(
                _rows(found.equity, _EQUITY, benchmark=name, cost_level=cost.name)
            )
        for variant in settings.variants:
            result = simulate(market, config=settings, variant=variant, cost=cost)
            tables = _result_tables(result, variant.name, cost.name)
            metrics = summarize(result, capital)
            metrics["difference"] = annual_difference(
                _values(result.equity),
                _values(group.equity),
                capital=capital,
                samples=config.backtest.bootstrap.samples,
                confidence=DECISION_RULE["confidence"],
                seed=config.backtest.seed,
            )
            metrics["symbols"] = len(symbols)
            # Qua JSON một lượt để bản trong bộ nhớ giống hệt bản đọc lại từ kho.
            metrics = json.loads(json.dumps(metrics))
            metrics["result_hash"] = _digest(*tables.values(), metrics)
            results[variant.name][cost.name] = metrics
            for name, table in tables.items():
                parts.setdefault(name, []).append(table)
    joined = {name: pd.concat(found, ignore_index=True) for name, found in parts.items()}
    return _Measured(results, benchmarks, missing, joined)


def decision_of(runs: Sequence[SimulationRun]) -> SimulationDecision:
    """Quyết định FR-016 từ các dòng đã lưu của một lần chạy."""
    return decide(
        {
            (run.variant, run.cost_level): (
                run.metrics["difference"]["value"],
                run.metrics["difference"]["ci"],
            )
            for run in runs
        },
        symbols=runs[0].metrics["symbols"],
    )


def load_simulation(repository: SimulationRepository, run_id: str) -> list[SimulationRun]:
    """Các dòng của một lần chạy; không có thì báo `ConfigError`."""
    found = repository.load_simulation_runs(run_id=run_id)
    if not found:
        raise ConfigError(f"Không có lần mô phỏng “{run_id}”")
    return found


def run_simulation(
    setup: BacktestSetup,
    *,
    repository: SimulationRepository,
    artifacts: BacktestArtifacts,
    calendar: TradingCalendar,
    clock: Clock,
    rules: TradingRules,
    read_market_file: Callable[[date], MarketFile],
    locales: Locales,
    experiment_id: str,
    backtest_run_id: str,
    run_id: str,
) -> SimulationOutcome:
    """Kiểm điều kiện, chạy mọi biến thể đã đăng ký rồi lưu kết quả và báo cáo.

    `read_market_file(phiên cuối)` đọc độ rộng và giá quỹ VN30 từ file giá điều chỉnh toàn sàn. Yêu
    cầu bị từ chối là `ConfigError` và không để lại dấu vết.
    """
    config, settings = setup.config, setup.config.simulation
    checked = _check(
        setup,
        repository=repository,
        calendar=calendar,
        rules=rules,
        experiment_id=experiment_id,
        backtest_run_id=backtest_run_id,
    )
    sessions = checked.sessions
    forecasts = operating_forecasts(artifacts, checked.run)
    inputs = [
        SymbolInput(
            symbol=item.instrument.symbol,
            exchange=item.instrument.exchange,
            sector=item.instrument.sector,
            bars=item.bars,
            actions=item.actions,
            labels=_labels(forecasts, item.instrument.symbol, settings.rules.horizon),
        )
        for item in checked.data
    ]
    market_file = read_market_file(sessions[-1])
    breadth = tuple(item for item in market_file.breadth if item.day <= checked.cutoff)
    index_bars = cut_table(repository.load_index_bars(settings.filters.index), checked.cutoff)
    source, vn30 = _vn30_prices(repository, market_file, sessions)
    market = prepare(
        inputs,
        sessions=sessions,
        rules=rules,
        config=settings,
        index_bars=index_bars,
        breadth=breadth,
    )
    measured = _measure(market, config, vn30)

    hashes = {item.name: rule_hash(settings, item) for item in settings.variants}
    n_variants, n_total = repository.count_variants(experiment_id, adding=list(hashes.values()))
    data_hash = _digest(
        checked.run.data_hash,
        [str(day) for day in sessions],
        {item.symbol: {str(day): name for day, name in item.labels.items()} for item in inputs},
        index_bars[["date", "close"]],
        vn30,
        [asdict(item) for item in breadth],
    )
    code_version = setup.code_commit + ("-dirty" if setup.code_dirty else "")
    created_at = clock.now()
    period = f"{sessions[0].isoformat()}..{sessions[-1].isoformat()}"
    path = artifacts.simulation_dir(run_id).as_posix()
    runs = tuple(
        SimulationRun(
            run_id=run_id,
            variant=variant.name,
            cost_level=cost.name,
            experiment_id=experiment_id,
            backtest_run_id=backtest_run_id,
            rule_hash=hashes[variant.name],
            trading_rules_hash=rules_hash(rules),
            data_hash=data_hash,
            result_hash=measured.results[variant.name][cost.name]["result_hash"],
            period=period,
            metrics=measured.results[variant.name][cost.name],
            artifacts_path=path,
            code_version=code_version,
            created_at=created_at,
        )
        for variant in settings.variants
        for cost in settings.costs
    )
    decision = decision_of(runs)
    known_breadth = {item.day for item in breadth}
    summary: Mapping[str, Any] = {
        "run_id": run_id,
        "experiment_id": experiment_id,
        "backtest_run_id": backtest_run_id,
        "created_at": created_at.isoformat(),
        "code_version": code_version,
        "period": period,
        "sessions": len(sessions),
        "symbols": list(market.inputs),
        "data_hash": data_hash,
        "trading_rules_hash": rules_hash(rules),
        "n_variants": n_variants,
        "n_variants_total": n_total,
        "settings": settings.model_dump(mode="json"),
        "vn30": {
            "source": source,
            "missing": [str(day) for day in measured.missing],
            "missing_ranges": [
                (str(first), str(last), count)
                for first, last, count in missing_ranges(sessions, measured.missing)
            ],
        },
        "breadth_missing": sum(day not in known_breadth for day in sessions),
        "results": measured.results,
        "benchmarks": measured.benchmarks,
        "decision": asdict(decision),
    }
    summary = json.loads(json.dumps(summary))
    artifacts.save_simulation(
        run_id,
        tables=measured.tables,
        summary=summary,
        reports={
            f"report.{lang}.md": render_simulation_report(
                summary, locales.section(lang, "simulation")
            )
            for lang in LANGUAGES
        },
    )
    repository.save_simulation_runs(runs)
    logger.info("mô phỏng xong", extra={"event": "simulation_done"})
    return SimulationOutcome(runs, dict(summary), decision)
