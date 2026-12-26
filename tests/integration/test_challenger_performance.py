"""Hiệu năng của pipeline hằng ngày có challenger (SC-006): 5 mã, 1 champion, 3 challenger, trong đó
có một challenger học máy. Đo ngày nặng nhất: tối đầu tiên, phải huấn luyện khi chưa có bộ đệm."""

import threading
import time
import warnings
from datetime import date
from pathlib import Path
from types import TracebackType
from typing import Any, Self

import pandas as pd
import psutil

from stock_analysis.core.bar_merge import merge_bars
from stock_analysis.core.models import Instrument, RawFile
from tests.helpers.analysis_world import app_context
from tests.helpers.ml_world import price_bars
from tests.helpers.pipeline_world import SYMBOLS, create_world
from tests.integration.test_challenger_run import GOOD, OTHER, Shadow

LIMIT_SECONDS = 300.0
LIMIT_BYTES = 4 * 1024**3
# `docker-compose.yml` chỉ cho dịch vụ `app` 3 GB.
CONTAINER_BYTES = 3 * 1024**3
MACHINE_LEARNING: dict[str, Any] = {
    "analyzers": [
        {"id": "trend", "enabled": True, "weight": 1.0},
        {"id": "momentum", "enabled": True, "weight": 1.0},
        {"id": "volatility_breakout", "enabled": True, "weight": 1.0},
        {"id": "ml_trend", "enabled": True, "weight": 1.0},
    ],
    "learning": {"enabled": True},
}
# Dữ liệu mẫu chỉ có khoảng 500 phiên nên phải hạ mức tối thiểu để mô hình học được.
SHORT_HISTORY: dict[str, Any] = {
    **MACHINE_LEARNING,
    "analyzers": [
        *MACHINE_LEARNING["analyzers"][:-1],
        {
            "id": "ml_trend",
            "enabled": True,
            "weight": 1.0,
            "params": {
                "min_train_sessions": 100,
                "calibration_sessions": 60,
                "min_class_samples": 5,
                "max_brier_excess": 10.0,
            },
        },
    ],
}
FULL_HISTORY_END = date(2026, 12, 18)


def memory(process: psutil.Process) -> int:
    """Bộ nhớ của tiến trình này và mọi tiến trình con đang chạy."""
    total = 0
    for item in [process, *process.children(recursive=True)]:
        try:
            total += item.memory_info().rss
        except psutil.NoSuchProcess:  # tiến trình vừa kết thúc
            continue
    return total


class PeakMemory:
    """Lấy mẫu bộ nhớ trong một luồng riêng và giữ giá trị lớn nhất."""

    def __init__(self) -> None:
        self.peak = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self) -> None:
        process = psutil.Process()
        while not self._stop.wait(0.2):
            self.peak = max(self.peak, memory(process))

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self._stop.set()
        self._thread.join()


def check_limits(name: str, seconds: float, peak: int) -> None:
    gigabytes = peak / 1024**3
    # Console Windows có thể không dùng UTF-8, nên dòng in ra chỉ có ký tự ASCII.
    print(f"{name}: seconds={seconds:.1f} peak_gb={gigabytes:.2f}")
    assert seconds < LIMIT_SECONDS, f"{seconds:.1f}s"
    assert peak < LIMIT_BYTES, f"{gigabytes:.2f} GB"
    if peak > CONTAINER_BYTES:
        warnings.warn(f"Vượt 3 GB của container: {gigabytes:.2f} GB", stacklevel=2)


def test_a_day_with_three_challengers_stays_within_the_limits(tmp_path: Path) -> None:
    shadow = Shadow(tmp_path)
    config = shadow.world.config
    shadow.world.config = config.model_copy(
        update={
            "storage": config.storage.model_copy(
                update={"artifacts_dir": tmp_path / "artifacts", "db_path": tmp_path / "db.sqlite"}
            ),
            # Đối chiếu nguồn sẽ gọi mạng.
            "reconcile": config.reconcile.model_copy(update={"enabled": False}),
        }
    )
    shadow.add("thu-1", GOOD)
    shadow.add("thu-2", OTHER)
    learned = shadow.add("hoc-may", SHORT_HISTORY)
    steps = app_context(shadow.world).post_steps()

    started = time.perf_counter()
    with PeakMemory() as measured:
        result = shadow.run(post_steps=steps)
    seconds = time.perf_counter() - started

    repository = shadow.world.repository
    shadows = repository.load_forecasts(role="challenger")
    states = repository.load_learned_states(model_spec_version=learned)
    failures = shadow.failures()
    alerts = [f"{item.kind}: {item.message}" for item in repository.list_alerts()]
    repository.close()
    check_limits("daily", seconds, measured.peak)
    assert result.status == "ok"
    assert failures == []
    assert len(shadows) == 30
    # Mô hình học được thật, nên số đo có cả phần huấn luyện.
    trained = [name for state in states for name, item in state.params.items() if item.ml_trend]
    assert trained, alerts


def test_learning_from_the_full_history_stays_within_the_limits(tmp_path: Path) -> None:
    """Dữ liệu mẫu ngắn hơn thật, nên đo riêng phần nặng nhất trên giá giả từ 2015 của 5 mã."""
    world = create_world(tmp_path / "world")
    config = world.config
    world.config = config.model_copy(
        update={
            "storage": config.storage.model_copy(update={"artifacts_dir": tmp_path / "artifacts"})
        }
    )
    world.repository.save_instruments(
        [Instrument.model_validate(item.model_dump()) for item in config.universe.symbols]
    )
    raw = RawFile(
        file_id="csv_cafef:raw:synthetic",
        source="csv_cafef",
        dataset="raw",
        file_date=FULL_HISTORY_END,
        sha256="a" * 64,
        path="synthetic.zip",
        size_bytes=1,
        fetched_at=world.clock.now(),
        origin="manual",
    )
    world.repository.save_raw_file(raw)
    days = world.calendar.trading_days(config.analysis.history_start, FULL_HISTORY_END)
    for seed, symbol in enumerate(SYMBOLS, start=1):
        incoming = price_bars(days, seed, predictable=True).assign(
            symbol=symbol,
            derived=False,
            file_id=raw.file_id,
            ingested_at=pd.Timestamp(world.clock.now()),
        )
        world.repository.save_symbol_prices(symbol, merge_bars(incoming.iloc[0:0], incoming), None)
    index = price_bars(days, 9, predictable=True).assign(file_id=raw.file_id)
    world.repository.save_index_bars("VNINDEX", index)
    context = app_context(world).with_overlay(MACHINE_LEARNING)

    started = time.perf_counter()
    with PeakMemory() as measured:
        found = context.learn(session=FULL_HISTORY_END, force=True, dry_run=True)
    seconds = time.perf_counter() - started
    world.repository.close()

    check_limits("full-history refit", seconds, measured.peak)
    assert len(days) > 2500
    assert found.result is not None
    assert found.result.state is not None, found.message
    assert all(item.ml_trend is not None for item in found.result.state.params.values())
