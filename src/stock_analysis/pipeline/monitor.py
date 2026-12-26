"""Bước `monitor`: phát hiện các tình huống cần báo và giữ đúng một cảnh báo mở cho mỗi tình huống
(FR-011).

`find_conditions` là hàm thuần. `run_monitor` đọc cơ sở dữ liệu, mở hoặc cập nhật cảnh báo, rồi
tự đóng cảnh báo đã hết điều kiện, trừ `pipeline_missed`: phiên lỡ không tự lành nên chỉ đóng
bằng `sa alerts ack`.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from stock_analysis.config.schema import AppConfig, MonitoringConfig
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.learned import (
    LearnedState,
    MonitorEvent,
    SafeModeEvent,
    StateEvent,
    state_statuses,
)
from stock_analysis.core.models import (
    ALL_SYMBOLS,
    Alert,
    AlertKind,
    RawFile,
    ReconcileResult,
    RunRecord,
    RunStatus,
    Trigger,
)
from stock_analysis.core.ports import Clock, DailyRepository, DiskProbe
from stock_analysis.pipeline.auto_decision import target_session
from stock_analysis.pipeline.degradation import open_measures
from stock_analysis.pipeline.drift import Streak, drift_streaks
from stock_analysis.pipeline.health import HealthReport, collect_health
from stock_analysis.pipeline.safe_mode import in_safe_mode, safe_mode_enabled

logger = logging.getLogger(__name__)

STEP = "monitor"
BACKUP_STEP = "backup"
# Bước phụ mà lần chạy lỗi của phiên gần nhất được báo.
WATCHED_STEPS = ("evaluate", "monitor", "learn", "report")
# Loại cảnh báo tự đóng khi hết điều kiện. `pipeline_missed` không có trong danh sách này, cũng như
# `data_revised`: việc nguồn sửa giá do bước kiểm drift và bước chấm điểm mở, chờ người đóng. Hai
# loại suy giảm cũng chờ người đóng, vì mô hình đã kém đi thì không tự lành.
AUTO_CLOSE_KINDS: tuple[AlertKind, ...] = (
    "pipeline_failed",
    "data_stale",
    "disk_high",
    "backup_failed",
    "quality_blocked",
    "source_fallback",
    "reconcile_failed",
    "approval_overdue",
    "drift",
    "safe_mode",
)


@dataclass(frozen=True)
class Condition:
    """Một tình huống đang đúng: loại, đối tượng (khóa gom trùng) và nội dung cho người đọc."""

    kind: AlertKind
    subject: str
    message: str


@dataclass
class MonitorResult:
    """Kết quả một lần `monitor`: tình huống tìm thấy, cảnh báo đã mở hoặc cập nhật, đã đóng."""

    run_id: str
    session: date
    conditions: list[Condition]
    alerts: list[Alert]
    resolved: list[Alert]

    @property
    def summary(self) -> str:
        return (
            f"{len(self.conditions)} tình huống; {len(self.alerts)} cảnh báo đang mở; "
            f"{len(self.resolved)} cảnh báo đã tự đóng"
        )


def _latest(rows: Sequence[RunRecord]) -> RunRecord | None:
    """Dòng bắt đầu muộn nhất; cùng thời điểm thì lấy dòng đứng sau."""
    return max(reversed(rows), key=lambda row: row.started_at, default=None)


def _missing_text(missing: dict[str, str]) -> str:
    return "; ".join(f"{symbol}: {reason}" for symbol, reason in missing.items())


def _session_conditions(health: HealthReport, runs: Sequence[RunRecord]) -> list[Condition]:
    found: list[Condition] = []
    daily_rows: dict[date, list[RunRecord]] = {}
    for run in runs:
        if run.step == "daily" and run.target_session is not None:
            daily_rows.setdefault(run.target_session, []).append(run)
    for item in health.sessions:
        if item.status in ("waiting", "complete"):
            continue
        day = item.session.isoformat()
        detail = _missing_text(item.missing)
        if item.missed:
            found.append(
                Condition(
                    "pipeline_missed",
                    day,
                    f"Phiên {day} bị lỡ: quá hạn mà không có lần chạy nào. "
                    f"Chưa có dự báo: {detail}",
                )
            )
            continue
        last = _latest(daily_rows.get(item.session, []))
        if last is not None and last.status == "ok":
            continue  # đã chạy bù xong
        found.append(
            Condition(
                "pipeline_failed",
                day,
                f"Phiên {day} chưa đủ dự báo thật dù đã quá hạn. Chưa có dự báo: {detail}",
            )
        )
    return found


def _post_step_conditions(health: HealthReport, runs: Sequence[RunRecord]) -> list[Condition]:
    if not health.sessions:
        return []
    latest = health.sessions[-1].session
    found: list[Condition] = []
    for step in WATCHED_STEPS:
        last = _latest([r for r in runs if r.step == step and r.target_session == latest])
        if last is not None and last.status == "failed":
            found.append(
                Condition(
                    "pipeline_failed",
                    f"{latest.isoformat()}:{step}",
                    f"Bước {step} của phiên {latest} lỗi: {last.message or 'không rõ lý do'}",
                )
            )
    return found


def _quality_blocked_conditions(runs: Sequence[RunRecord]) -> list[Condition]:
    """Mỗi mã có dòng `analyze` mới nhất là `blocked` được một cảnh báo (FR-024)."""
    symbols = sorted({run.symbol for run in runs if run.step == "analyze"})
    found: list[Condition] = []
    for symbol in symbols:
        last = _latest([run for run in runs if run.step == "analyze" and run.symbol == symbol])
        if last is not None and last.status == "blocked":
            found.append(
                Condition(
                    "quality_blocked",
                    symbol,
                    f"Mã {symbol} không có dự báo vì dữ liệu chưa đạt chất lượng: "
                    f"{last.message or 'không rõ lý do'}",
                )
            )
    return found


def _reconcile_conditions(results: Mapping[str, Sequence[ReconcileResult]]) -> list[Condition]:
    """Mỗi mã có kết quả đối chiếu mới nhất là `FAIL` được một cảnh báo (FR-023)."""
    found: list[Condition] = []
    for symbol in sorted(results):
        failing = [result for result in results[symbol] if result.verdict == "FAIL"]
        if not failing:
            continue
        details = "; ".join(
            f"{r.source_a} so với {r.source_b}: lệch giá {r.close_mismatch} ngày, "
            f"lệch khối lượng {r.volume_mismatch} ngày, thiếu {r.only_a}+{r.only_b}/{r.sessions} "
            f"phiên"
            for r in failing
        )
        found.append(
            Condition("reconcile_failed", symbol, f"Mã {symbol} đối chiếu không đạt: {details}")
        )
    return found


def _fallback_condition(raw_files: Sequence[RawFile], *, primary: str) -> list[Condition]:
    """Phiên gần nhất có file giá mà không có file nào của nguồn chính (FR-021).

    File của nguồn phụ lấy thêm để đối chiếu không tính, vì phiên đó vẫn có file của nguồn chính.
    """
    files = [file for file in raw_files if file.dataset == "raw"]
    if not files:
        return []
    latest = max(file.file_date for file in files)
    sources = sorted({file.source for file in files if file.file_date == latest})
    if primary in sources:
        return []
    return [
        Condition(
            "source_fallback",
            latest.isoformat(),
            f"Phiên {latest} chỉ có file giá từ nguồn dự phòng ({', '.join(sources)}); "
            f"nguồn chính {primary} chưa có file của phiên này",
        )
    ]


def _stale_condition(
    health: HealthReport, *, target: date, calendar: TradingCalendar, limit: int
) -> list[Condition]:
    latest = health.latest_data
    if latest is None:
        return [Condition("data_stale", "data", "Chưa có dữ liệu giá nào")]
    if latest >= target:
        return []
    lag = len(calendar.trading_days(latest + timedelta(days=1), target))
    if lag <= limit:
        return []
    return [
        Condition(
            "data_stale",
            "data",
            f"Dữ liệu mới nhất là ngày {latest}, cũ hơn phiên {target} tới {lag} phiên "
            f"(ngưỡng {limit})",
        )
    ]


def _backup_condition(
    runs: Sequence[RunRecord], *, now: datetime, max_age_hours: int | None
) -> list[Condition]:
    if max_age_hours is None:
        return []
    backups = [run for run in runs if run.step == BACKUP_STEP]
    last = _latest(backups)
    if last is not None and last.status == "failed":
        return [
            Condition(
                "backup_failed",
                "backup",
                f"Lần sao lưu gần nhất lỗi: {last.message or 'không rõ lý do'}",
            )
        ]
    cutoff = now - timedelta(hours=max_age_hours)
    done = [run.started_at for run in backups if run.status == "ok"]
    if done:
        stale = max(done) < cutoff
    else:
        first = min((run.started_at for run in runs), default=None)
        stale = first is not None and first <= cutoff
    if not stale:
        return []
    return [
        Condition("backup_failed", "backup", f"Không có bản sao lưu nào trong {max_age_hours} giờ")
    ]


def waiting_approvals(
    states: Sequence[LearnedState],
    events: Sequence[StateEvent],
    *,
    now: datetime,
    calendar: TradingCalendar,
) -> dict[str, int]:
    """Số phiên mỗi bản chờ duyệt đã chờ, không tính ngày tạo (FR-035)."""
    statuses = state_statuses(events)
    today = now.date()
    return {
        state.state_id: len(calendar.trading_days(first, today)) if first <= today else 0
        for state in states
        if statuses.get(state.state_id) == "pending"
        for first in (state.created_at.astimezone(now.tzinfo).date() + timedelta(days=1),)
    }


def _approval_conditions(waiting: Mapping[str, int], limit: int) -> list[Condition]:
    return [
        Condition(
            "approval_overdue",
            state_id,
            f"Trạng thái học {state_id} đã chờ duyệt {count} phiên (nhắc sau {limit} phiên). "
            f"Duyệt bằng: sa state approve {state_id} --note <lý do>",
        )
        for state_id, count in waiting.items()
        if count > limit
    ]


def _drift_conditions(streaks: Mapping[str, Streak], limit: int) -> list[Condition]:
    """Mỗi số đo vượt ngưỡng đủ `limit` phiên liên tiếp được một cảnh báo (FR-036)."""
    return [
        Condition(
            "drift",
            name,
            f"Số đo {name} vượt ngưỡng {streak.count} phiên liên tiếp, từ {streak.start}: "
            f"{streak.value:.3f} (ngưỡng {streak.limit:.3f})",
        )
        for name, streak in sorted(streaks.items())
        if streak.count >= limit and streak.value is not None and streak.limit is not None
    ]


def _degradation_conditions(measures: Sequence[MonitorEvent]) -> list[Condition]:
    """Chạm nửa ngưỡng CUSUM là nhắc trước, chạm ngưỡng là cảnh báo suy giảm (FR-018)."""
    found = []
    for event in measures:
        item = event.payload
        horizon = event.key.rpartition(":")[2]
        over = item["peak"] >= item["limit"]
        found.append(
            Condition(
                "degradation" if over else "degradation_warn",
                event.key,
                f"Mô hình {'kém dần' if over else 'có dấu hiệu kém dần'} ở khung {horizon} so với "
                f"baseline {item['baseline']}: CUSUM cao nhất {item['peak']:.2f} "
                f"(ngưỡng {item['limit']:.2f}) sau {item['sessions']} phiên có kết quả. "
                "Xem xét rồi đóng bằng: sa alerts ack <số>",
            )
        )
    return found


def safe_mode_condition(entered: SafeModeEvent) -> Condition:
    """Cảnh báo của lần bật safe mode chưa được thoát (bước `monitor` và banner dùng chung)."""
    return Condition(
        "safe_mode",
        "safe_mode",
        f"Đang ở safe mode từ phiên {entered.effective_from}: {entered.reason}. "
        "Thoát bằng: sa monitor resume --reason <lý do>",
    )


def find_conditions(
    *,
    health: HealthReport,
    runs: Sequence[RunRecord],
    now: datetime,
    target: date,
    calendar: TradingCalendar,
    disk_percent: float,
    monitoring: MonitoringConfig,
    backup_max_age_hours: int | None,
    reconciliations: Mapping[str, Sequence[ReconcileResult]] | None = None,
    raw_files: Sequence[RawFile] = (),
    primary_source: str | None = None,
    waiting_approvals: Mapping[str, int] | None = None,
    approval_limit: int = 0,
    drift: Mapping[str, Streak] | None = None,
    safe_mode: SafeModeEvent | None = None,
    degradation: Sequence[MonitorEvent] = (),
) -> list[Condition]:
    """Mọi tình huống đang đúng lúc `now`.

    `target` là phiên đích hiện tại. `backup_max_age_hours` là `None` khi sao lưu bị tắt.
    `runs` là mọi dòng `pipeline_runs`, cũ nhất trước. `reconciliations` là kết quả đối chiếu mới
    nhất theo mã; `raw_files` và `primary_source` để phát hiện phiên chỉ có file của nguồn dự
    phòng (không có `primary_source` thì bỏ qua điều kiện này). `waiting_approvals` là số phiên đã
    chờ của từng trạng thái học chờ duyệt; quá `approval_limit` phiên thì nhắc. `drift` là chuỗi
    vượt ngưỡng của từng số đo; `safe_mode` là lần bật safe mode chưa được thoát.
    `degradation` là các số đo CUSUM đã chạm ít nhất nửa ngưỡng.
    """
    found = _session_conditions(health, runs)
    found += _post_step_conditions(health, runs)
    found += _quality_blocked_conditions(runs)
    found += _reconcile_conditions(reconciliations or {})
    if primary_source is not None:
        found += _fallback_condition(raw_files, primary=primary_source)
    found += _stale_condition(
        health, target=target, calendar=calendar, limit=monitoring.data_stale_sessions
    )
    if disk_percent > monitoring.disk_percent_max:
        found.append(
            Condition(
                "disk_high",
                "disk",
                f"Đĩa chứa dữ liệu đã dùng {disk_percent:.0f}% "
                f"(ngưỡng {monitoring.disk_percent_max:g}%)",
            )
        )
    found += _backup_condition(runs, now=now, max_age_hours=backup_max_age_hours)
    found += _approval_conditions(waiting_approvals or {}, approval_limit)
    found += _drift_conditions(drift or {}, monitoring.drift.consecutive_sessions)
    found += _degradation_conditions(degradation)
    if safe_mode is not None:
        found.append(safe_mode_condition(safe_mode))
    return found


def run_monitor(
    *,
    repository: DailyRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    disk: DiskProbe,
    current_version: str,
    backup_max_age_hours: int | None = None,
    trigger: Trigger = "manual",
) -> MonitorResult:
    """Tìm tình huống, mở hoặc cập nhật cảnh báo, tự đóng cảnh báo đã hết điều kiện.

    Ghi một dòng `pipeline_runs` bước `monitor`. Lỗi thì ghi dòng `failed` rồi ném tiếp, để nơi
    gọi quyết định (bước phụ của `run_daily` và `run_cycle` đều cô lập lỗi này).

    Dòng này không có `target_session`: nếu có, lần `monitor` đầu tiên sẽ làm phiên đang bị lỡ
    trông như “đã có lần chạy”, và `build_health` thôi coi phiên đó là lỡ.
    """
    run_id = run_context.current().run_id or run_context.start_run()
    started_at = clock.now()
    target = target_session(
        started_at,
        calendar=calendar,
        first_run_time=config.schedule.first_run_time,
        timezone=config.market_rules.timezone,
    )

    def log(status: RunStatus, text: str) -> None:
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step=STEP,
                symbol=ALL_SYMBOLS,
                trigger=trigger,
                status=status,
                started_at=started_at,
                finished_at=clock.now(),
                message=text,
            )
        )

    try:
        result = _monitor(
            repository=repository,
            config=config,
            calendar=calendar,
            clock=clock,
            disk=disk,
            current_version=current_version,
            backup_max_age_hours=backup_max_age_hours,
            run_id=run_id,
            target=target,
        )
    except Exception as error:
        log("failed", f"{type(error).__name__}: {error}")
        raise
    log("ok", result.summary)
    return result


def _monitor(
    *,
    repository: DailyRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    disk: DiskProbe,
    current_version: str,
    backup_max_age_hours: int | None,
    run_id: str,
    target: date,
) -> MonitorResult:
    health = collect_health(
        repository=repository,
        config=config,
        calendar=calendar,
        clock=clock,
        current_version=current_version,
    )
    now = clock.now()
    found = find_conditions(
        health=health,
        runs=repository.list_runs(),
        now=now,
        target=target,
        calendar=calendar,
        disk_percent=disk.used_percent(),
        monitoring=config.monitoring,
        backup_max_age_hours=backup_max_age_hours,
        reconciliations={
            item.symbol: repository.latest_results(item.symbol) for item in config.universe.symbols
        },
        raw_files=repository.load_raw_files(),
        primary_source=config.data_source.primary,
        waiting_approvals=waiting_approvals(
            repository.load_learned_states(model_spec_version=current_version),
            repository.load_state_events(),
            now=now,
            calendar=calendar,
        )
        if config.learning.enabled
        else None,
        approval_limit=config.learning.approval_reminder_sessions,
        drift=drift_streaks(repository.load_monitor_events("measure")),
        safe_mode=in_safe_mode(repository.load_safe_mode_events())
        if safe_mode_enabled(config)
        else None,
        degradation=open_measures(
            repository.load_monitor_events("sequential"),
            repository.list_alerts(include_resolved=True),
            current_version,
        )
        if config.monitoring.sequential.enabled
        else (),
    )
    alerts = [repository.raise_alert(c.kind, c.subject, c.message, at=now) for c in found]
    resolved: list[Alert] = []
    for kind in AUTO_CLOSE_KINDS:
        still = {c.subject for c in found if c.kind == kind}
        gone = [
            a.subject for a in repository.list_alerts() if a.kind == kind and a.subject not in still
        ]
        if gone:
            resolved += repository.resolve_alerts(kind, gone, at=now)
    for alert in resolved:
        logger.info("cảnh báo %s tự đóng", alert.kind, extra={"event": "alert_resolved"})
    return MonitorResult(run_id, target, found, alerts, resolved)
