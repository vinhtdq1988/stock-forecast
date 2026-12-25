"""Phân tích một ngày trên pipeline thật: bỏ qua, cô lập lỗi, phiên bản và lưu."""

from collections.abc import Iterator, Sequence
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.analyzers.momentum import MomentumAnalyzer
from stock_analysis.core import run_context
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.fingerprint import data_fingerprint
from stock_analysis.core.learned import LearnedState, StateEvent
from stock_analysis.core.models import CorporateAction
from stock_analysis.pipeline.analyze import AnalyzeResult, SymbolAnalysis, run_analyze
from tests.helpers.analysis_world import app_context, build_template, copy_world
from tests.helpers.clock import VIETNAM
from tests.helpers.learned import state
from tests.helpers.pipeline_world import SYMBOLS, World

AS_OF = date(2024, 6, 28)


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("analyze"))


@pytest.fixture
def world(template: Path, tmp_path: Path) -> Iterator[World]:
    found = copy_world(template, tmp_path / "world")
    yield found
    found.repository.close()


def analyze(
    world: World,
    *,
    analyzers: Sequence[str] | None = None,
    code_dirty: bool | None = None,
    gate: bool = True,
    **changes: Any,
) -> AnalyzeResult:
    arguments: dict[str, Any] = {
        "repository": world.repository,
        "calendar": world.calendar,
        "clock": world.clock,
        "manual": world.sources().manual,
        "as_of": AS_OF,
    }
    run_context.start_run()  # như một lệnh mới; không dùng lại run_id của test trước
    setup = app_context(world).analysis_setup(analyzers)
    if code_dirty is not None:  # ép cờ để test không phụ thuộc cây làm việc thật
        setup = replace(setup, code_dirty=code_dirty)
    if not gate:  # dữ liệu mẫu của ngày 18/12/2026 thiếu nhiều phiên nên cổng chất lượng sẽ chặn
        quality = setup.config.quality
        gate_off = quality.gate.model_copy(update={"enabled": False})
        off = quality.model_copy(update={"gate": gate_off})
        setup = replace(setup, config=setup.config.model_copy(update={"quality": off}))
    return run_analyze(setup, **{**arguments, **changes})


def by_symbol(result: AnalyzeResult) -> dict[str, SymbolAnalysis]:
    return {item.symbol: item for item in result.symbols}


def test_every_symbol_gets_both_horizons_with_full_provenance(world: World) -> None:
    result = analyze(world)

    assert result.status == "ok"
    saved = world.repository.load_forecasts()
    assert sorted((f.symbol, f.horizon) for f in saved) == sorted(
        (symbol, horizon) for symbol in SYMBOLS for horizon in ("h5", "h20")
    )
    latest = max(f.fetched_at for f in world.repository.load_raw_files())
    for forecast in saved:
        assert forecast.run_id == result.run_id
        assert forecast.data_cutoff == AS_OF
        assert forecast.raw_files_until == latest
        assert forecast.code_version
        assert forecast.model_spec_version
        assert len(forecast.signals_ref) == 3
        assert len(forecast.contributions) == 3
        assert not forecast.live_eligible  # đồng hồ giả ở tháng 12/2026
        assert forecast.input_hash == data_fingerprint(
            bars=world.repository.load_bars(forecast.symbol),
            actions=world.repository.load_actions(forecast.symbol),
            index_bars=world.repository.load_index_bars("VNINDEX"),
            history_start=world.config.analysis.history_start,
            as_of=AS_OF,
        )
    runs = world.repository.list_runs(run_id=result.run_id, step="analyze")
    assert sorted((r.symbol, r.status, r.target_session) for r in runs) == [
        (symbol, "ok", AS_OF) for symbol in SYMBOLS
    ]


def test_the_setup_carries_templates_and_every_forecast_gets_both_languages(
    world: World,
) -> None:
    setup = app_context(world).analysis_setup()
    result = analyze(world)

    assert setup.templates.version
    assert set(setup.templates.texts) == {"vi", "en"}
    for item in result.symbols:
        assert len(item.forecasts) == 2
        for forecast in item.forecasts:
            assert set(item.explanations[forecast.forecast_id or ""]) == {"vi", "en"}
    stored = world.repository.load_explanations(
        [f.forecast_id or "" for item in result.symbols for f in item.forecasts]
    )
    assert len(stored) == len(SYMBOLS) * 2 * 2


def test_the_latest_session_is_the_default_day(world: World) -> None:
    result = analyze(world, as_of=None)

    assert result.as_of == date(2026, 12, 18)


def test_a_live_forecast_from_uncommitted_code_is_saved_with_a_warning(world: World) -> None:
    result = analyze(world, as_of=None, code_dirty=True, gate=False)

    # Dữ liệu mẫu chỉ có giá ngày 18/12/2026 cho một số mã; mã khác bị bỏ qua.
    saved = world.repository.load_forecasts()
    assert saved
    assert all(f.live_eligible and f.code_dirty for f in saved)
    [warning] = result.warnings
    assert "code chưa commit" in warning
    assert "không truy ngược được" in warning


def test_clean_code_gives_no_warning(world: World) -> None:
    result = analyze(world, as_of=None, code_dirty=False, gate=False)

    assert world.repository.load_forecasts()
    assert all(f.live_eligible and not f.code_dirty for f in world.repository.load_forecasts())
    assert result.warnings == []


def test_exploratory_forecasts_from_uncommitted_code_give_no_warning(world: World) -> None:
    result = analyze(world, code_dirty=True)  # ngày 28/06/2024: không phải dự báo thật

    assert not any(f.live_eligible for f in world.repository.load_forecasts())
    assert result.warnings == []


@pytest.mark.parametrize("day", [date(2024, 6, 29), date(2030, 1, 2)])
def test_a_day_without_trading_is_refused(world: World, day: date) -> None:
    with pytest.raises(ConfigError):
        analyze(world, as_of=day)


def test_an_unknown_horizon_is_refused(world: World) -> None:
    with pytest.raises(ConfigError, match="h99"):
        analyze(world, horizons=["h99"])


def test_only_the_requested_horizons_are_saved(world: World) -> None:
    analyze(world, horizons=["h20"])

    assert {f.horizon for f in world.repository.load_forecasts()} == {"h20"}


def learn(world: World, name: str, approved_at: datetime, *, enabled: bool = True) -> LearnedState:
    """Bật tự học rồi lưu một trạng thái đã duyệt lúc `approved_at`."""
    learning = world.config.learning.model_copy(update={"enabled": enabled})
    world.config = world.config.model_copy(update={"learning": learning})
    spec = app_context(world).model_spec_version
    saved = state(name, model_spec_version=spec)
    world.repository.save_learned_state(
        saved,
        [
            StateEvent(state_id=name, kind="created", actor="system", at=approved_at),
            StateEvent(state_id=name, kind="approved", actor="vinh", at=approved_at),
        ],
    )
    return saved


IN_TIME = datetime(2024, 6, 28, 22, tzinfo=VIETNAM)


def test_the_approved_state_is_used_and_recorded(world: World) -> None:
    saved = learn(world, "good", IN_TIME)

    analyze(world)
    analyze(world, horizons=["h20"])

    forecasts = world.repository.load_forecasts()
    assert len(forecasts) == 15
    for forecast in forecasts:
        assert forecast.learned_state_version == "good"
        weights = {c.analyzer_id: c.weight for c in forecast.contributions}
        assert weights == saved.params[forecast.horizon].weights
        assert forecast.calibrated == (forecast.horizon == "h5")


def test_the_stored_state_is_ignored_while_learning_is_off(world: World) -> None:
    learn(world, "good", IN_TIME, enabled=False)

    analyze(world)

    assert {f.learned_state_version for f in world.repository.load_forecasts()} == {None}


def test_a_backfill_ignores_a_state_approved_after_the_next_open(world: World) -> None:
    learn(world, "good", IN_TIME)
    learn(world, "late", datetime(2024, 7, 1, 9, 0, 1, tzinfo=VIETNAM))  # phiên kế tiếp đã mở cửa

    analyze(world)

    assert {f.learned_state_version for f in world.repository.load_forecasts()} == {"good"}


def test_short_history_and_suspension_are_skipped_with_a_reason(world: World) -> None:
    symbols = list(world.config.universe.symbols)
    symbols[0] = symbols[0].model_copy(update={"suspended_from": date(2024, 6, 1)})
    universe = world.config.universe.model_copy(update={"symbols": tuple(symbols)})
    quality = world.config.quality.model_copy(update={"min_history_sessions": 100_000})

    configured = world.config
    world.config = configured.model_copy(update={"universe": universe})
    suspended = analyze(world)
    world.config = configured.model_copy(update={"quality": quality})
    short = analyze(world)

    assert suspended.status == "partial"
    assert by_symbol(suspended)["MBB"].status == "skipped"
    assert "tạm ngừng" in by_symbol(suspended)["MBB"].skip_reasons[0]
    assert short.status == "failed"
    assert all("Chưa đủ lịch sử" in i.skip_reasons[0] for i in short.symbols)
    [run] = world.repository.list_runs(run_id=short.run_id, step="analyze", symbol="SSI")
    assert run.status == "skipped"
    assert "Chưa đủ lịch sử" in (run.message or "")


def test_a_new_configuration_adds_copies_and_keeps_the_old(world: World) -> None:
    analyze(world)
    old = world.repository.load_forecasts()
    aggregator = world.config.aggregator.model_copy(update={"p_min": 0.5})
    world.config = world.config.model_copy(update={"aggregator": aggregator})

    analyze(world)

    saved = world.repository.load_forecasts()
    assert len(saved) == 2 * len(old)
    assert saved[: len(old)] == old
    assert {f.config_version for f in saved[len(old) :]} != {f.config_version for f in old}
    assert {f.model_spec_version for f in saved[len(old) :]} != {f.model_spec_version for f in old}


def test_choosing_analyzers_changes_the_model_version(world: World) -> None:
    full = analyze(world)
    only = analyze(world, analyzers=["trend"])

    saved = world.repository.load_forecasts()
    first = [f for f in saved if f.run_id == full.run_id]
    second = [f for f in saved if f.run_id == only.run_id]
    assert {f.model_spec_version for f in first} != {f.model_spec_version for f in second}
    assert {len(f.contributions) for f in second} == {1}


def test_an_unknown_analyzer_is_refused(world: World) -> None:
    with pytest.raises(ConfigError, match="khong_co"):
        analyze(world, analyzers=["khong_co"])


def test_one_broken_symbol_does_not_stop_the_others(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    load = world.repository.load_actions

    def broken(symbol: str) -> list[CorporateAction]:
        if symbol == "STB":
            raise RuntimeError("hỏng dữ liệu")
        return load(symbol)

    monkeypatch.setattr(world.repository, "load_actions", broken)

    result = analyze(world)

    assert result.status == "partial"
    assert by_symbol(result)["STB"].error == "RuntimeError: hỏng dữ liệu"
    assert len(world.repository.load_forecasts()) == 8
    [run] = world.repository.list_runs(run_id=result.run_id, symbol="STB")
    assert (run.step, run.status) == ("analyze", "failed")
    assert "hỏng dữ liệu" in (run.message or "")
    assert "không phân tích được mã" in caplog.text


def test_an_analyzer_error_is_partial_and_named(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: object, ctx: object) -> None:
        raise RuntimeError("lỗi giả")

    monkeypatch.setattr(MomentumAnalyzer, "analyze", broken)

    result = analyze(world)

    assert result.status == "partial"
    assert len(world.repository.load_forecasts()) == 10
    assert "lỗi giả" in by_symbol(result)["MBB"].analyzer_errors["momentum"]


def test_new_data_must_be_checked_first(world: World) -> None:
    world.ingest()

    result = analyze(world)

    assert result.status == "failed"
    reasons = " ".join(result.symbols[0].skip_reasons)
    assert "sa quality" in reasons
    assert "sa adjust" in reasons
    assert world.repository.load_forecasts() == []


def test_an_edited_event_file_must_be_checked_first(world: World) -> None:
    world.actions_file.write_text(
        "- symbol: MBB\n  ex_date: 2024-05-02\n  type: cash_dividend\n  amount: 500\n",
        encoding="utf-8",
    )

    result = analyze(world)

    assert result.status == "partial"
    assert [i.symbol for i in result.symbols if i.status == "skipped"] == ["MBB"]
    assert "sự kiện đã đổi" in by_symbol(result)["MBB"].skip_reasons[0]
