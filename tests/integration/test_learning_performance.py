"""Hiệu năng của ngày có tái học (SC-008): 5 mã, chưa có bộ đệm, dưới 5 phút."""

import time
from datetime import date, datetime
from datetime import time as clock_time
from pathlib import Path

from stock_analysis.config.schema import AppConfig
from tests.helpers.analysis_world import app_context, check_and_adjust
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import SYMBOLS, create_world

LIMIT_SECONDS = 300.0  # SC-008
SESSION = date(2026, 12, 18)


def learning_config(config: AppConfig, artifacts: Path) -> AppConfig:
    """Cấu hình mặc định có bật tự học; bộ đệm nằm trong thư mục của test."""
    return config.model_copy(
        update={
            "learning": config.learning.model_copy(update={"enabled": True}),
            "storage": config.storage.model_copy(update={"artifacts_dir": artifacts}),
        }
    )


def test_a_refit_day_without_a_cache_stays_within_the_limit(tmp_path: Path) -> None:
    world = create_world(tmp_path / "world")
    world.ingest()
    check_and_adjust(world)
    world.config = learning_config(world.config, tmp_path / "artifacts")
    world.clock.set(datetime.combine(SESSION, clock_time(22), VIETNAM))
    context = app_context(world)

    seconds = []
    results = []
    for _ in range(2):  # lần đầu chưa có đệm, lần sau đọc đệm
        started = time.perf_counter()
        results.append(context.learn(session=SESSION, force=True, dry_run=True))
        seconds.append(time.perf_counter() - started)
    world.repository.close()

    cached = list((tmp_path / "artifacts").rglob("*.parquet"))
    detail = f"không đệm {seconds[0]:.1f}s, có đệm {seconds[1]:.1f}s; {results[0].message}"
    # Console Windows có thể không dùng UTF-8, nên dòng in ra chỉ có ký tự ASCII.
    print(f"uncached={seconds[0]:.1f}s cached={seconds[1]:.1f}s {results[0].outcome}")
    assert len(cached) == len(SYMBOLS), detail
    assert results[0].outcome == results[1].outcome, detail
    assert max(seconds) < LIMIT_SECONDS, detail
