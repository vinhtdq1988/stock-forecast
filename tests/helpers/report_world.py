"""Dự báo của năm mã trong cấu hình mặc định, đã lưu vào kho, để test báo cáo hằng ngày."""

from collections.abc import Collection, Mapping, Sequence
from datetime import date, datetime
from pathlib import Path

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.models import (
    ALL_SYMBOLS,
    ConfigVersion,
    Forecast,
    ForecastExplanation,
    ForecastLabel,
    Instrument,
    LabelRule,
    RunRecord,
    RunStatus,
    Signal,
)
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import ROOT
from tests.helpers.scorecard_rows import NOW, RUN

SESSION = date(2024, 6, 28)
PREVIOUS = date(2024, 6, 27)
SPEC = "specREPORT001"
HORIZONS = ("h5", "h20")
GENERATED_AT = datetime(2024, 6, 28, 22, 30, tzinfo=VIETNAM)
POINTS = {"UP": (0.6, 0.2, 0.2), "SIDEWAYS": (0.2, 0.6, 0.2), "DOWN": (0.2, 0.2, 0.6)}


def config() -> AppConfig:
    return load_config(base_dir=ROOT, env={})


def symbols() -> list[str]:
    return [item.symbol for item in config().universe.symbols]


def forecast(
    symbol: str,
    day: date,
    horizon: str,
    label: ForecastLabel,
    *,
    uncertain: bool = False,
    spec: str = SPEC,
) -> Forecast:
    up, side, down = POINTS[label]
    identifier = f"{spec}-{symbol}-{day}-{horizon}"
    return Forecast(
        symbol=symbol,
        as_of_date=day,
        horizon=horizon,
        p_up=up,
        p_side=side,
        p_down=down,
        label=label,
        uncertain=uncertain,
        confidence=0.6,
        agreement=0.8,
        aggregator_id="weighted_vote",
        label_rule=LabelRule(method="atr", horizon_sessions=5, thr=0.02),
        ref_close=25_000.0,
        data_cutoff=day,
        forecast_id=identifier,
        run_id=RUN,
        model_spec_version=spec,
        config_version=f"cfg-{spec}",
        code_version="abc123",
        input_hash="f" * 64,
        raw_files_until=NOW,
        created_at=NOW,
        live_eligible=True,
    )


def explanation(item: Forecast) -> list[ForecastExplanation]:
    return [
        ForecastExplanation(
            forecast_id=item.forecast_id or "",
            lang="vi",
            text=f"Giải thích {item.symbol} {item.horizon} {item.label}.",
            template_version="t1",
        ),
        ForecastExplanation(
            forecast_id=item.forecast_id or "",
            lang="en",
            text=f"Explanation {item.symbol} {item.horizon} {item.label}.",
            template_version="t1",
        ),
    ]


def default_forecasts(skip: Collection[str] = ()) -> list[Forecast]:
    """Năm mã × hai khung ở `SESSION`, trừ mã trong `skip`; MBB còn có phiên trước đó: h5 giữ
    nguyên nhãn, h20 đổi nhãn."""
    found = []
    for symbol in symbols():
        if symbol in skip:
            continue
        for horizon in HORIZONS:
            label: ForecastLabel = "DOWN" if (symbol, horizon) == ("MBB", "h20") else "UP"
            found.append(forecast(symbol, SESSION, horizon, label, uncertain=symbol == "VNM"))
    found.append(forecast("MBB", PREVIOUS, "h5", "UP"))
    found.append(forecast("MBB", PREVIOUS, "h20", "UP"))
    return found


def run_row(step: str, symbol: str, status: RunStatus, message: str | None = None) -> RunRecord:
    return RunRecord(
        run_id=RUN,
        step=step,
        symbol=symbol,
        target_session=SESSION,
        trigger="manual",
        status=status,
        started_at=NOW,
        message=message,
    )


def open_repository(directory: Path) -> SqliteRepository:
    directory.mkdir(parents=True, exist_ok=True)
    repository = SqliteRepository(directory / "report.sqlite")
    repository.migrate()
    return repository


def store(
    repository: SqliteRepository,
    forecasts: list[Forecast],
    *,
    with_explanations: bool = True,
    extra_runs: Mapping[str, RunRecord] | None = None,
    signals: Sequence[Signal] = (),
) -> None:
    """Lưu dự báo (kèm giải thích hai ngôn ngữ), các tín hiệu mà dự báo dẫn tới
    (`signals_ref`) và các dòng nhật ký thêm."""
    repository.save_instruments(
        [Instrument(symbol=name, exchange="HOSE", sector="bank") for name in symbols()]
    )
    spec = forecasts[0].model_spec_version or SPEC
    repository.save_config_version(
        ConfigVersion(
            config_version=f"cfg-{spec}", model_spec_version=spec, snapshot={}, first_seen_at=NOW
        )
    )
    repository.save_run(run_row("analyze", ALL_SYMBOLS, "ok"))
    entries = (
        [entry for item in forecasts for entry in explanation(item)] if with_explanations else []
    )
    repository.save_forecasts(RUN, list(signals), forecasts, entries)
    for record in (extra_runs or {}).values():
        repository.save_run(record)
