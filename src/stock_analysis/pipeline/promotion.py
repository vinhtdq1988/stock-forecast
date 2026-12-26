"""Cổng promotion: đưa một challenger lên làm champion (spec 003, US1).

Bốn điều kiện: bằng chứng backtest, kết quả shadow, không có cảnh báo mức `alert`, và có người
duyệt. Thiếu một điều kiện là từ chối. Ngưỡng lấy từ bản đã đăng ký, không từ cấu hình hiện tại.
"""

import logging
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from typing import Any, Protocol
from zoneinfo import ZoneInfo

import pandas as pd

from stock_analysis.backtest.comparison import (
    KEYS,
    HorizonComparison,
    ShadowComparison,
    compare,
    samples_needed,
    threshold_for,
)
from stock_analysis.config.overlay import apply_overlay
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.challenger import (
    Challenger,
    ChallengerEvent,
    ConditionResult,
    Promotion,
    open_challengers,
    promotion_at,
)
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import BacktestRun, Experiment, ScoredForecast
from stock_analysis.core.ports import (
    AnalysisRepository,
    ChallengerRepository,
    Clock,
    LearnedStateRepository,
)
from stock_analysis.core.ports import ExperimentRepository as Experiments
from stock_analysis.core.severity import severity_of
from stock_analysis.pipeline.auto_decision import target_session
from stock_analysis.pipeline.challengers import require_open
from stock_analysis.pipeline.experiments import require_experiment
from stock_analysis.pipeline.ingest import latest_session
from stock_analysis.pipeline.safe_mode import in_safe_mode

logger = logging.getLogger(__name__)

_DIRTY = "-dirty"
# Từ khung này trở lên, vài chục phiên shadow chứa rất ít kỳ dự báo không chồng nhau.
_LONG_HORIZON = 20
# Phương pháp hoặc cách tổng hợp cần học trước, và trường của `LearnedParams` chứa phần đã học.
_LEARNED_PARTS = {
    "ml_trend": "ml_trend",
    "meta_model": "meta_model",
    "regime_weighted": "regime_weights",
}


class PromotionRepository(
    AnalysisRepository, Experiments, ChallengerRepository, LearnedStateRepository, Protocol
):
    """Những gì cổng promotion cần."""


@dataclass(frozen=True)
class Assessment:
    """Kết quả xét. `blockers` là lý do từ chối nằm ngoài bốn điều kiện, ví dụ safe mode."""

    challenger: Challenger
    experiment: Experiment
    champion_spec: str
    conditions: tuple[ConditionResult, ...]
    blockers: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return not self.blockers and all(item.passed for item in self.conditions)


def _registered(experiment: Experiment, key: str) -> float:
    value = (experiment.registered_thresholds or {}).get(key)
    if value is None:
        raise ConfigError(f"Thí nghiệm “{experiment.experiment_id}” chưa đăng ký `{key}`")
    return float(value)


def _run_problem(run: BacktestRun, experiment: Experiment, champion_spec: str) -> str | None:
    """Lý do một lần backtest không dùng làm bằng chứng được."""
    if run.code_version.endswith(_DIRTY):
        return "chạy từ code chưa commit"
    measured = run.metrics["comparison"]["champion_spec"]
    if measured != champion_spec:
        return f"so với {measured}, không phải champion hiện tại {champion_spec}"
    if set(run.windows) != set(experiment.data_region):
        return "không chạy đúng vùng dữ liệu đã đăng ký"
    return None


def _backtest(
    repository: PromotionRepository,
    challenger: Challenger,
    experiment: Experiment,
    champion_spec: str,
    horizons: Sequence[str],
) -> ConditionResult:
    def refused(detail: str) -> ConditionResult:
        return ConditionResult(name="backtest", passed=False, detail=detail)

    runs = [
        run
        for run in repository.list_backtest_runs(experiment_id=experiment.experiment_id)
        if run.status == "ok"
        and run.model_spec_version == challenger.model_spec_version
        and "comparison" in run.metrics
    ]
    if not runs:
        return refused("Chưa có backtest so với champion; hãy chạy `sa backtest --overlay`")
    problems = [_run_problem(run, experiment, champion_spec) for run in runs]
    usable = [run for run, problem in zip(runs, problems, strict=True) if problem is None]
    if not usable:
        return refused(f"Backtest gần nhất không dùng được: {problems[-1]}")
    run = usable[-1]
    measured: dict[str, dict[str, Any]] = run.metrics["comparison"]["horizons"]
    missing = [name for name in horizons if (measured.get(name) or {}).get("p") is None]
    if missing:
        return refused(f"Backtest {run.run_id} không có số so sánh của {', '.join(missing)}")

    margin = _registered(experiment, "champion_challenger.non_inferiority_margin")
    # Đếm lại lúc xét: biến thể thử sau lần backtest cũng làm ngưỡng chặt hơn.
    variants = repository.count_variants(experiment.experiment_id)[1]
    threshold = threshold_for(
        _registered(experiment, "significance.alpha"), variants=variants, horizons=len(horizons)
    )
    needed = samples_needed(threshold, at_least=1)
    if any(measured[name]["samples"] < needed for name in horizons):
        return refused(
            f"Ngưỡng nay là {threshold:.2g} ({variants} biến thể), cần ít nhất {needed} mẫu "
            "bootstrap; hãy chạy lại backtest"
        )
    wins = [name for name in horizons if measured[name]["p"] < threshold]
    losses = [
        name for name in horizons if name not in wins and measured[name]["improvement"] < -margin
    ]
    numbers = "; ".join(
        f"{name}: cải thiện {measured[name]['improvement']:+.4f}, p = {measured[name]['p']:.2g}"
        for name in horizons
    )
    return ConditionResult(
        name="backtest",
        passed=bool(wins) and not losses,
        detail=f"{numbers}. Cần một khung có p < {threshold:.2g} ({variants} biến thể) và khung "
        f"còn lại cải thiện ≥ {-margin:g}",
        values={
            "run_id": run.run_id,
            "horizons": measured,
            "threshold": threshold,
            "variants": variants,
            "margin": margin,
        },
    )


def _frame(rows: Sequence[ScoredForecast]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            (row.forecast.symbol, row.forecast.horizon, row.forecast.as_of_date, row.outcome.brier)
            for row in rows
            if row.outcome.brier is not None
        ],
        columns=[*KEYS, "brier"],
    )


def learned_parts(config: AppConfig) -> tuple[str, ...]:
    """Các trường của `LearnedParams` mà mô hình phải học xong mới dự báo đúng như thiết kế."""
    enabled = {item.id for item in config.analyzers if item.enabled} | {config.aggregator.id}
    return tuple(field for name, field in _LEARNED_PARTS.items() if name in enabled)


def countable_shadow(
    repository: LearnedStateRepository,
    rows: Sequence[ScoredForecast],
    *,
    spec: str,
    config: AppConfig,
) -> list[ScoredForecast]:
    """Các dự báo shadow được đếm: từ phiên đầu tiên dùng một bản mô hình đã duyệt.

    `config` là cấu hình đã phủ của challenger. Challenger không cần học trước thì đếm mọi phiên;
    cần mà chưa có bản nào được dùng thì không đếm phiên nào. Trang so sánh dùng cùng hàm này.
    """
    parts = learned_parts(config)
    if not parts:
        return list(rows)
    ready = {
        state.state_id
        for state in repository.load_learned_states(model_spec_version=spec)
        if set(config.labels.horizons) <= set(state.params)
        and all(getattr(item, part) is not None for item in state.params.values() for part in parts)
    }
    started = [
        row.forecast.as_of_date for row in rows if row.forecast.learned_state_version in ready
    ]
    first = min(started, default=None)
    return [] if first is None else [row for row in rows if row.forecast.as_of_date >= first]


def _shadow_line(name: str, found: HorizonComparison, minimum: int) -> str:
    text = f"{name}: {found.sessions}/{minimum} phiên"
    return text if found.ci is None else f"{text}, cận dưới {found.ci[0]:+.4f}"


def shadow_comparison(
    repository: PromotionRepository,
    challenger: Challenger,
    experiment: Experiment,
    *,
    champion_spec: str,
    config: AppConfig,
    current: Promotion | None,
    until: date | None = None,
) -> ShadowComparison:
    """So challenger với champion trên dự báo thật đã chấm, theo ngưỡng đã đăng ký.

    `current` là promotion của champion hiện tại. `until` chỉ lấy kết quả đáo hạn đến ngày đó, để
    báo cáo của một kỳ cũ không đổi khi có thêm dữ liệu.
    """

    def known(rows: Sequence[ScoredForecast]) -> list[ScoredForecast]:
        return [
            row
            for row in rows
            if until is None
            or (row.outcome.target_date is not None and row.outcome.target_date <= until)
        ]

    margin = _registered(experiment, "champion_challenger.non_inferiority_margin")
    minimum = int(_registered(experiment, "champion_challenger.min_shadow_sessions"))
    zone = ZoneInfo(config.market_rules.timezone)
    after = experiment.registered_at.astimezone(zone).date()
    if current is not None:
        # Champion mới thì đếm lại, kể cả khi mô hình đó từng là champion trước đây.
        after = max(after, current.effective_from - timedelta(days=1))
    # `scoring_rows` chỉ có dự báo thật đã chấm được; phiên challenger lỗi không có dòng nào.
    champion = known(repository.scoring_rows(model_spec_version=champion_spec, role="champion"))
    shadow = [
        row
        for row in known(
            repository.scoring_rows(
                model_spec_version=challenger.model_spec_version, role="challenger"
            )
        )
        if row.forecast.experiment_id == experiment.experiment_id
    ]
    own_config = apply_overlay(config, challenger.overlay)
    counted = countable_shadow(
        repository, shadow, spec=challenger.model_spec_version, config=own_config
    )
    horizons, bootstrap = config.labels.horizons, config.backtest.bootstrap
    found = compare(
        _frame(champion),
        _frame(counted),
        horizons=horizons,
        threshold=_registered(experiment, "significance.alpha"),
        samples=bootstrap.samples,
        seed=config.backtest.seed,
        confidence=bootstrap.confidence,
        min_sessions=minimum,
        after=after,
    )
    return ShadowComparison(
        model_spec_version=challenger.model_spec_version,
        experiment_id=experiment.experiment_id,
        after=after,
        min_sessions=minimum,
        margin=margin,
        learned=bool(learned_parts(own_config)),
        horizons=found,
        long_horizons=tuple(name for name, ahead in horizons.items() if ahead >= _LONG_HORIZON),
    )


def open_comparisons(
    repository: PromotionRepository,
    *,
    champion_spec: str,
    config: AppConfig,
    session: date,
    until: date | None = None,
) -> tuple[ShadowComparison, ...]:
    """Kết quả shadow của mọi challenger đang mở, để hiển thị; cùng cách đếm với cổng promotion.

    `session` cho biết champion hiện tại có từ bao giờ. Challenger không so được vẫn có một mục,
    với `horizons` rỗng, để một challenger hỏng không làm mất trang hay báo cáo.
    """
    current = promotion_at(repository.load_promotions(), session)
    found = []
    for item in open_challengers(
        repository.load_challengers(), repository.load_challenger_events()
    ):
        try:
            found.append(
                shadow_comparison(
                    repository,
                    item,
                    require_experiment(repository, item.experiment_id),
                    champion_spec=champion_spec,
                    config=config,
                    current=current,
                    until=until,
                )
            )
        except ConfigError:
            logger.warning(
                "không so được challenger %s",
                item.model_spec_version,
                exc_info=True,
                extra={"event": "comparison_failed"},
            )
            found.append(ShadowComparison(item.model_spec_version, item.experiment_id))
    return tuple(found)


def _shadow(
    repository: PromotionRepository,
    challenger: Challenger,
    experiment: Experiment,
    champion_spec: str,
    config: AppConfig,
    current: Promotion | None,
) -> ConditionResult:
    found = shadow_comparison(
        repository,
        challenger,
        experiment,
        champion_spec=champion_spec,
        config=config,
        current=current,
    )
    lines = [_shadow_line(name, item, found.min_sessions) for name, item in found.horizons.items()]
    lines.append(f"Cần cận dưới ≥ {-found.margin:g} ở mọi khung")
    if found.learned:
        lines.append("Chỉ đếm từ phiên đầu tiên dùng bản mô hình đã duyệt")
    if found.long_horizons:
        names = ", ".join(found.long_horizons)
        lines.append(f"Với {names}, bước shadow chỉ xác nhận “không hỏng”")
    return ConditionResult(
        name="shadow",
        passed=all(
            item.enough and item.ci is not None and item.ci[0] >= -found.margin
            for item in found.horizons.values()
        ),
        detail=". ".join(lines),
        values={
            "horizons": {name: asdict(item) for name, item in found.horizons.items()},
            "margin": found.margin,
            "min_sessions": found.min_sessions,
            "after": None if found.after is None else found.after.isoformat(),
        },
    )


def _alerts(repository: PromotionRepository) -> ConditionResult:
    found = [
        f"{item.kind} ({item.subject})"
        for item in repository.list_alerts()
        if severity_of(item.kind) == "alert"
    ]
    return ConditionResult(
        name="alerts",
        passed=not found,
        detail=f"Đang mở: {', '.join(found)}" if found else "Không có cảnh báo mức alert đang mở",
        values={"open": found},
    )


def _approver(confirm: bool, note: str) -> ConditionResult:
    missing = [
        name
        for name, given in (("--confirm", confirm), ("--note", bool(note.strip())))
        if not given
    ]
    return ConditionResult(
        name="approver",
        passed=not missing,
        detail=f"Thiếu {' và '.join(missing)}" if missing else "Có người duyệt và lý do",
    )


def assess(
    repository: PromotionRepository,
    spec: str,
    *,
    champion_spec: str,
    computed_spec: str,
    config: AppConfig,
    session: date,
    confirm: bool,
    note: str,
) -> Assessment:
    """Xét challenger `spec`, không ghi gì.

    `computed_spec` là mã mà file phủ của challenger cho ra với cấu hình và code hiện tại;
    `session` là phiên gần nhất, để biết champion hiện tại có từ bao giờ.
    """
    challenger = require_open(repository, spec)
    experiment = require_experiment(repository, challenger.experiment_id)
    if experiment.status == "closed":
        raise ConfigError(f"Thí nghiệm “{experiment.experiment_id}” đã đóng, không promotion được")
    promotions = repository.load_promotions()
    blockers = []
    if in_safe_mode(repository.load_safe_mode_events()) is not None:
        blockers.append("Đang ở safe mode; hãy thoát bằng `sa monitor resume` trước")
    if computed_spec != spec:
        blockers.append(f"Cấu hình hiện tại cho ra {computed_spec}, lệch mô hình đã đăng ký {spec}")
    blockers += [
        f"Promotion {item.new_spec} chờ có hiệu lực từ {item.effective_from}"
        for item in promotions
        if item.effective_from > session
    ]
    return Assessment(
        challenger=challenger,
        experiment=experiment,
        champion_spec=champion_spec,
        conditions=(
            _backtest(
                repository, challenger, experiment, champion_spec, tuple(config.labels.horizons)
            ),
            _shadow(
                repository,
                challenger,
                experiment,
                champion_spec,
                config,
                promotion_at(promotions, session),
            ),
            _alerts(repository),
            _approver(confirm, note),
        ),
        blockers=tuple(blockers),
    )


def effective_session(
    repository: PromotionRepository, *, clock: Clock, calendar: TradingCalendar, config: AppConfig
) -> date:
    """Phiên sau phiên muộn nhất đã có dự báo hoặc đang tới lượt chạy.

    Nhờ vậy một phiên không bao giờ có hai champion.
    """
    in_turn = target_session(
        clock.now(),
        calendar=calendar,
        first_run_time=config.schedule.first_run_time,
        timezone=config.market_rules.timezone,
    )
    forecasts = repository.load_forecasts(role=None)
    return calendar.next_trading_day(
        max(
            in_turn,
            latest_session(clock, calendar, config),
            *(item.as_of_date for item in forecasts),
        )
    )


def _decision_text(promotion: Promotion) -> str:
    conditions = "\n".join(
        f"- {item.name}: {'đạt' if item.passed else 'không đạt'}. {item.detail}"
        for item in promotion.conditions
    )
    return (
        f"Promotion {promotion.old_spec} → {promotion.new_spec}, hiệu lực từ phiên "
        f"{promotion.effective_from}. {promotion.approver} duyệt lúc {promotion.at.isoformat()}: "
        f"{promotion.note}\n{conditions}"
    )


def promote(
    repository: PromotionRepository,
    assessment: Assessment,
    *,
    approver: str,
    note: str,
    now: datetime,
    effective_from: date,
) -> Promotion:
    """Ghi promotion, quyết định của thí nghiệm và sự kiện của challenger trong một transaction."""
    if not assessment.passed:
        raise ValueError("Chưa đủ điều kiện promotion")
    challenger, experiment = assessment.challenger, assessment.experiment
    promotion = Promotion(
        old_spec=assessment.champion_spec,
        new_spec=challenger.model_spec_version,
        experiment_id=challenger.experiment_id,
        overlay=challenger.overlay,
        conditions=assessment.conditions,
        approver=approver,
        note=note,
        at=now,
        effective_from=effective_from,
    )
    text = _decision_text(promotion)
    repository.save_promotion(
        promotion,
        experiment.model_copy(
            update={
                "status": "closed",
                "decision": "accepted",
                "result": f"{experiment.result}\n\n{text}" if experiment.result else text,
            }
        ),
        ChallengerEvent(
            model_spec_version=challenger.model_spec_version,
            experiment_id=challenger.experiment_id,
            kind="promoted",
            actor=approver,
            at=now,
            note=note,
        ),
    )
    repository.resolve_alerts("challenger_failed", [challenger.model_spec_version], at=now)
    return promotion
