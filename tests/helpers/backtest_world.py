"""Cơ sở dữ liệu giả đã sẵn sàng cho backtest: hai mã, giá sinh ngẫu nhiên có seed.

Cấu hình thu nhỏ để một lần backtest chỉ mất vài giây: lịch sử từ 2019, bốn cửa sổ một tháng
của đầu năm 2020, trong đó hai cửa sổ tháng 3 và tháng 4 bị khóa. Không đọc file CafeF: giá,
chỉ số và nhật ký `ingest`, `quality`, `adjust` được ghi thẳng vào kho.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from stock_analysis.adapters.datasource.manual_corporate_actions import ManualCorporateActions
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.composition import AppContext, load_builtin_plugins
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig
from stock_analysis.config.version import read_versioned_files
from stock_analysis.core.bar_merge import merge_bars
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import Instrument, RawFile, RunRecord
from stock_analysis.pipeline.actions import current_actions_hashes
from tests.helpers.clock import VIETNAM, FakeClock

ROOT = Path(__file__).resolve().parents[2]
SYMBOLS = ["AAA", "BBB"]
FIRST_SESSION = date(2019, 1, 1)
LAST_SESSION = date(2020, 4, 30)
NOW = datetime(2026, 12, 20, 10, tzinfo=VIETNAM)
LOADED_AT = datetime(2026, 12, 19, 22, tzinfo=VIETNAM)


def calendar() -> TradingCalendar:
    return TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")


def overrides(directory: Path) -> dict[str, Any]:
    return {
        "universe": {
            "symbols": [
                {"symbol": "AAA", "exchange": "HOSE", "sector": "bank", "is_vn30": True},
                {"symbol": "BBB", "exchange": "HOSE", "sector": "securities", "is_vn30": True},
            ]
        },
        "storage": {
            "db_path": (directory / "db.sqlite").as_posix(),
            "raw_dir": (directory / "raw").as_posix(),
            "artifacts_dir": (directory / "artifacts").as_posix(),
        },
        "logging": {"dir": (directory / "logs").as_posix()},
        "corporate_actions": {"file": (directory / "corporate_actions.yaml").as_posix()},
        "quality": {"min_history_sessions": 100},
        "analysis": {"history_start": FIRST_SESSION},
        "backtest": {
            "test_windows": {
                "first": date(2020, 1, 1),
                "last": date(2020, 4, 30),
                "length_months": 1,
                "locked_from": date(2020, 3, 1),
            },
            "min_train_sessions": 100,
            "refit_every": 10,
            "random_baseline_draws": 20,
            "bootstrap": {"samples": 200, "block_multiple": 4, "confidence": 0.95},
            "workers": 1,
        },
    }


def synthetic_bars(days: list[date], seed: int) -> pd.DataFrame:
    """Bước ngẫu nhiên với xu hướng đổi theo từng đoạn, để có đủ ba loại nhãn."""
    rng = np.random.default_rng(seed)
    n = len(days)
    drift = np.repeat(rng.choice([-0.006, 0.0, 0.006], size=n // 30 + 1), 30)[:n]
    close = 20_000.0 * np.cumprod(1 + drift + rng.normal(0, 0.012, n))
    open_ = np.concatenate([close[:1], close[:-1]])
    high = np.maximum(open_, close) * (1 + 0.006 * rng.uniform(0, 1, n))
    low = np.minimum(open_, close) * (1 - 0.006 * rng.uniform(0, 1, n))
    volume = (1_000_000 * rng.uniform(0.7, 1.3, n)).astype(np.int64)
    return pd.DataFrame(
        {
            "date": pd.to_datetime(pd.Series(days)),
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        }
    )


@dataclass
class BacktestWorld:
    directory: Path
    config_file: Path
    config: AppConfig
    repository: SqliteRepository
    clock: FakeClock

    @property
    def actions_file(self) -> Path:
        return self.directory / "corporate_actions.yaml"

    def context(self) -> AppContext:
        """Ngữ cảnh lệnh dùng kho, cấu hình và đồng hồ giả này."""
        load_builtin_plugins()
        return AppContext(
            config=self.config,
            files=read_versioned_files(self.config, base_dir=ROOT),
            clock=self.clock,
            repository=self.repository,
            base_dir=ROOT,
        )

    def reload(self, **changes: dict[str, Any]) -> None:
        """Ghi đè thêm vài khóa (theo mục) rồi nạp lại cấu hình."""
        data = yaml.safe_load(self.config_file.read_text(encoding="utf-8"))
        for section, values in changes.items():
            data.setdefault(section, {}).update(values)
        self.config_file.write_text(yaml.safe_dump(data), encoding="utf-8")
        self.config = load_config(self.config_file, base_dir=ROOT, env={})

    def mark_checked(self, at: datetime, symbols: list[str] | None = None) -> None:
        """Ghi một lần `quality` và `adjust` thành công tại thời điểm `at`."""
        chosen = SYMBOLS if symbols is None else symbols
        manual = ManualCorporateActions(self.actions_file)
        hashes = current_actions_hashes(manual, self.config, chosen)
        for step in ("quality", "adjust"):
            run_id = str(uuid.uuid4())
            for symbol in chosen:
                self.repository.save_run(
                    RunRecord(
                        run_id=run_id,
                        step=step,
                        symbol=symbol,
                        trigger="manual",
                        status="ok",
                        started_at=at,
                        finished_at=at,
                        actions_hash=hashes[symbol],
                    )
                )

    def mark_loaded(self, at: datetime) -> None:
        run_id = str(uuid.uuid4())
        for symbol in SYMBOLS:
            self.repository.save_run(
                RunRecord(
                    run_id=run_id,
                    step="ingest",
                    symbol=symbol,
                    trigger="manual",
                    status="ok",
                    started_at=at,
                    finished_at=at,
                )
            )


def create_backtest_world(directory: Path) -> BacktestWorld:
    directory.mkdir(parents=True, exist_ok=True)
    config_file = directory / "config.yaml"
    config_file.write_text(yaml.safe_dump(overrides(directory)), encoding="utf-8")
    config = load_config(config_file, base_dir=ROOT, env={})
    repository = SqliteRepository(directory / "db.sqlite")
    repository.migrate()
    world = BacktestWorld(directory, config_file, config, repository, FakeClock(NOW))

    days = calendar().trading_days(FIRST_SESSION, LAST_SESSION)
    repository.save_instruments(
        [Instrument.model_validate(item.model_dump()) for item in config.universe.symbols]
    )
    raw = RawFile(
        file_id="csv_cafef:raw:synthetic",
        source="csv_cafef",
        dataset="raw",
        file_date=days[-1],
        sha256="a" * 64,
        path="synthetic.zip",
        size_bytes=1,
        fetched_at=LOADED_AT,
        origin="manual",
    )
    repository.save_raw_file(raw)
    for number, symbol in enumerate(SYMBOLS):
        incoming = synthetic_bars(days, seed=100 + number).assign(
            symbol=symbol, derived=False, file_id=raw.file_id, ingested_at=pd.Timestamp(LOADED_AT)
        )
        repository.save_symbol_prices(symbol, merge_bars(incoming.iloc[0:0], incoming), None)
    repository.save_index_bars("VNINDEX", synthetic_bars(days, seed=7).assign(file_id=raw.file_id))
    world.mark_loaded(LOADED_AT)
    world.mark_checked(LOADED_AT + timedelta(minutes=5))
    return world
