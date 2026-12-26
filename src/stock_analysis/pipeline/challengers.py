"""Thêm, đóng và chạy các challenger sau champion (spec 003, US1).

Mỗi challenger được chạy riêng: lỗi của nó chỉ mở cảnh báo `challenger_failed` cho chính nó, không
đổi trạng thái của phiên và không được tự chạy lại. Dòng nhật ký mang bước `challenger:<spec>`, vì
dùng lại tên `analyze` sẽ ghi đè dòng của champion.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal, Protocol

from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.challenger import Challenger, ChallengerEvent, open_challengers
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import ALL_SYMBOLS, EXPLORATION, RunRecord, Trigger
from stock_analysis.core.ports import (
    AlertRepository,
    AnalysisRepository,
    ChallengerRepository,
    Clock,
    CorporateActionSource,
    ExperimentRepository,
)
from stock_analysis.pipeline.analyze import AnalysisSetup, AnalyzeResult, run_analyze
from stock_analysis.pipeline.experiments import require_experiment, require_same_structure

logger = logging.getLogger(__name__)


# Ngưỡng của cổng promotion phải có trong bản đã đăng ký; thiếu thì sau này không xét được.
GATE_KEYS = (
    "champion_challenger.non_inferiority_margin",
    "champion_challenger.min_shadow_sessions",
    "significance.alpha",
)


class ChallengerLog(ExperimentRepository, ChallengerRepository, AlertRepository, Protocol):
    """Những gì việc thêm và đóng challenger cần."""


def _open(repository: ChallengerRepository) -> list[Challenger]:
    return open_challengers(repository.load_challengers(), repository.load_challenger_events())


def add_challenger(
    repository: ChallengerLog,
    *,
    experiment_id: str,
    overlay: Mapping[str, Any],
    spec: str,
    champion_spec: str,
    limit: int,
    actor: str,
    now: datetime,
) -> Challenger:
    """Mở một challenger. `spec` là mô hình của `overlay` trên cấu hình gốc hiện tại.

    Bị từ chối là `ConfigError` và không ghi gì.
    """
    experiment = require_experiment(repository, experiment_id)
    if experiment.experiment_id == EXPLORATION:
        raise ConfigError(
            f"Challenger cần một thí nghiệm đã đăng ký, không dùng với `{EXPLORATION}`"
        )
    if experiment.status == "closed":
        raise ConfigError(f"Thí nghiệm “{experiment_id}” đã đóng; hãy đăng ký thí nghiệm mới")
    registered = experiment.registered_thresholds or {}
    missing = [key for key in GATE_KEYS if key not in registered]
    if missing or experiment.registered_spec is None:
        what = ", ".join(missing) or "cấu trúc mô hình"
        raise ConfigError(
            f"Thí nghiệm “{experiment_id}” chưa đăng ký {what}; hãy đăng ký thí nghiệm mới bằng "
            "`sa experiment new --overlay <file>`"
        )
    require_same_structure(experiment, spec)
    if spec == champion_spec:
        raise ConfigError(f"Mô hình {spec} đang là champion, không có gì để so")
    running = _open(repository)
    if any(item.model_spec_version == spec for item in running):
        raise ConfigError(f"Challenger {spec} đang chạy")
    if len(running) >= limit:
        raise ConfigError(
            f"Đã có {len(running)} challenger đang chạy (tối đa {limit}). "
            "Hãy đóng một cái bằng `sa challenger close <spec>`"
        )
    challenger = Challenger(
        model_spec_version=spec,
        experiment_id=experiment_id,
        overlay=dict(overlay),
        created_at=now,
    )
    repository.save_challenger(
        challenger,
        ChallengerEvent(
            model_spec_version=spec, experiment_id=experiment_id, kind="opened", actor=actor, at=now
        ),
    )
    return challenger


def require_open(repository: ChallengerRepository, spec: str) -> Challenger:
    running = _open(repository)
    for item in running:
        if item.model_spec_version == spec:
            return item
    known = ", ".join(item.model_spec_version for item in running) or "không có"
    raise ConfigError(f"Không có challenger {spec} đang chạy. Đang chạy: {known}")


def close_challenger(
    repository: ChallengerLog, spec: str, *, actor: str, note: str, now: datetime
) -> Challenger:
    """Đóng một challenger đang chạy và cảnh báo lỗi của nó. Dự báo đã lưu giữ nguyên."""
    found = require_open(repository, spec)
    repository.save_challenger_event(
        ChallengerEvent(
            model_spec_version=spec,
            experiment_id=found.experiment_id,
            kind="closed",
            actor=actor,
            at=now,
            note=note,
        )
    )
    repository.resolve_alerts("challenger_failed", [spec], at=now)
    return found


def step_name(model_spec_version: str) -> str:
    return f"challenger:{model_spec_version}"


@dataclass(frozen=True)
class ChallengerRun:
    """Một challenger đang mở và hàm dựng mô hình của nó.

    Mô hình được dựng lúc chạy, để file phủ không còn hợp lệ chỉ làm hỏng challenger đó.
    """

    challenger: Challenger
    setup: Callable[[], AnalysisSetup]


@dataclass(frozen=True)
class ChallengerResult:
    """Kết quả một challenger trong một phiên; `message` là lý do khi `failed`."""

    model_spec_version: str
    experiment_id: str
    status: Literal["ok", "failed"]
    message: str = ""


def _problems(analysis: AnalyzeResult) -> str:
    """Lỗi của challenger. Mã bị bỏ qua hoặc bị cổng chất lượng chặn là do dữ liệu, không phải
    lỗi của mô hình."""
    return "; ".join(
        f"{item.symbol}: {item.error or '; '.join(item.analyzer_errors.values())}"
        for item in analysis.symbols
        if item.status == "failed"
    )


def _run_one(
    run: ChallengerRun,
    *,
    repository: AnalysisRepository,
    calendar: TradingCalendar,
    clock: Clock,
    manual: CorporateActionSource,
    symbols: Sequence[str],
    session: date,
    trigger: Trigger,
) -> str:
    """Phân tích bằng mô hình của challenger; trả lý do lỗi, rỗng khi xong."""
    challenger = run.challenger
    setup = run.setup()
    current = setup.version.model_spec_version
    if current != challenger.model_spec_version:
        raise ConfigError(
            f"Cấu hình hiện tại cho ra {current}, lệch bản đã đăng ký "
            f"{challenger.model_spec_version}. Hãy đóng challenger này rồi đăng ký lại."
        )
    analysis = run_analyze(
        setup,
        repository=repository,
        calendar=calendar,
        clock=clock,
        manual=manual,
        symbols=symbols,
        as_of=session,
        trigger=trigger,
        role="challenger",
        experiment_id=challenger.experiment_id,
        step=step_name(challenger.model_spec_version),
    )
    return _problems(analysis)


def _record_failure(
    repository: AnalysisRepository,
    spec: str,
    message: str,
    *,
    session: date,
    trigger: Trigger,
    started_at: datetime,
    finished_at: datetime,
) -> None:
    """Dòng nhật ký khi lỗi xảy ra trước hoặc ngoài phần phân tích từng mã."""
    repository.save_run(
        RunRecord(
            run_id=run_context.current().run_id or run_context.start_run(),
            step=step_name(spec),
            symbol=ALL_SYMBOLS,
            target_session=session,
            trigger=trigger,
            status="failed",
            started_at=started_at,
            finished_at=finished_at,
            message=message,
        )
    )


def run_challengers(
    runs: Sequence[ChallengerRun],
    *,
    repository: AnalysisRepository,
    calendar: TradingCalendar,
    clock: Clock,
    manual: CorporateActionSource,
    symbols: Sequence[str],
    session: date,
    trigger: Trigger = "manual",
) -> list[ChallengerResult]:
    """Chạy từng challenger cho `session`. Gọi sau khi mọi dự báo của champion đã lưu.

    Chạy được thì cảnh báo `challenger_failed` đang mở của challenger đó tự đóng.
    """
    results = []
    for run in runs:
        challenger = run.challenger
        spec, started_at = challenger.model_spec_version, clock.now()
        try:
            message = _run_one(
                run,
                repository=repository,
                calendar=calendar,
                clock=clock,
                manual=manual,
                symbols=symbols,
                session=session,
                trigger=trigger,
            )
        except Exception as error:  # cô lập lỗi từng challenger
            logger.exception("challenger %s lỗi", spec, extra={"event": "challenger_failed"})
            message = f"{type(error).__name__}: {error}"
            _record_failure(
                repository,
                spec,
                message,
                session=session,
                trigger=trigger,
                started_at=started_at,
                finished_at=clock.now(),
            )
        if message:
            repository.raise_alert(
                "challenger_failed",
                spec,
                f"Challenger {spec} (thí nghiệm {challenger.experiment_id}) lỗi ở phiên "
                f"{session}, phiên này không được tính vào shadow: {message}",
                at=clock.now(),
            )
        else:
            repository.resolve_alerts("challenger_failed", [spec], at=clock.now())
        results.append(
            ChallengerResult(spec, challenger.experiment_id, "failed" if message else "ok", message)
        )
    return results
