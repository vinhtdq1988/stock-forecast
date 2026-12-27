"""Sổ thí nghiệm: đăng ký, sửa, khóa, đóng, và so ngưỡng đang dùng với bản đã đăng ký.

Ngưỡng được chụp lại lúc đăng ký và không sửa được. Giả thuyết, tiêu chí và vùng dữ liệu bị
khóa sau khi thí nghiệm có kết quả đầu tiên (FR-035, FR-036).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, get_args

from stock_analysis.backtest.simulation_decision import DECISION_RULE
from stock_analysis.backtest.windows import evaluation_windows
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import EXPLORATION, PHASE_RULE, Decision, Experiment
from stock_analysis.core.ports import ExperimentRepository

# `seed` được chụp lại nhưng đổi nó không làm backtest bị từ chối.
SEED_KEY = "backtest.seed"
# Khóa thêm sau khi có thí nghiệm đăng ký. Thí nghiệm cũ không có khóa này nên vắng mặt ở bản
# đã đăng ký không phải là thay đổi (đã xảy ra với `quality.gate` ở đợt US4).
LATE_KEYS: tuple[str, ...] = (
    "significance.alpha",
    "significance.correction",
    "significance.min_occurrences",
    "significance.permutations",
    "sensitivity.oos_windows",
    "sensitivity.max_is_oos_gap",
    "sensitivity.stable_band",
    "sensitivity.min_stable_share",
    "sensitivity.max_param_ratio",
    "learning.refit_every",
    "learning.min_samples",
    "learning.min_effective_samples",
    "learning.shrinkage",
    "learning.weight_bounds",
    "learning.max_weight_delta",
    "learning.noninferiority_window",
    "learning.noninferiority_margin",
    "learning.calibration",
    "champion_challenger.min_shadow_sessions",
    "champion_challenger.non_inferiority_margin",
)
# Quy tắc mua bán và quy tắc quyết định của mô phỏng (spec 004). Thí nghiệm cũ không có các khóa
# này: vẫn chạy backtest được, nhưng không dùng để mô phỏng.
SIMULATION_PREFIX = "simulation."
SYMBOLS_KEY = "universe.symbols"
# Thí nghiệm đăng ký trước khi có `universe.symbols` đều dùng 5 mã này.
PILOT_SYMBOLS = ("MBB", "SSI", "STB", "VCB", "VNM")
# Cách vận hành, không phải ngưỡng: bật tự học đã làm đổi cấu trúc mô hình đã đăng ký.
_LEARNING_OPERATION = ("enabled", "auto_apply", "approval_reminder_sessions")


@dataclass(frozen=True)
class ThresholdDiff:
    """`keys` là các ngưỡng khác bản đã đăng ký; `seed` là (đã đăng ký, đang dùng) nếu khác."""

    keys: tuple[str, ...] = ()
    seed: tuple[Any, Any] | None = None


def thresholds_snapshot(config: AppConfig) -> dict[str, Any]:
    """Các khóa ở mục “Ngưỡng phải đăng ký” của `contracts/config.md`, dạng `mục.khóa`."""
    data = config.model_dump(mode="json")
    # `quality.gate` là cấu hình vận hành (FR-024), không phải ngưỡng phải đăng ký.
    found: dict[str, Any] = {
        f"quality.{key}": value for key, value in data["quality"].items() if key != "gate"
    }
    found["analysis.history_start"] = data["analysis"]["history_start"]
    for key in ("min_signals", "p_min", "agreement_min"):
        found[f"aggregator.{key}"] = data["aggregator"][key]
    for analyzer in data["analyzers"]:
        if analyzer["id"] == "trend":
            found["analyzers.trend.dead_zone"] = analyzer["params"]["dead_zone"]
    found |= {f"labels.{key}": value for key, value in data["labels"].items()}
    found |= {
        f"backtest.{key}": value for key, value in data["backtest"].items() if key != "workers"
    }
    found |= {f"significance.{key}": value for key, value in data["significance"].items()}
    found |= {f"sensitivity.{key}": value for key, value in data["sensitivity"].items()}
    found |= {
        f"learning.{key}": value
        for key, value in data["learning"].items()
        if key not in _LEARNING_OPERATION
    }
    # `max_challengers` là cách vận hành, không phải ngưỡng của cổng promotion.
    for key in ("min_shadow_sessions", "non_inferiority_margin"):
        found[f"champion_challenger.{key}"] = data["champion_challenger"][key]
    found |= {
        f"{SIMULATION_PREFIX}{key}": value
        for key, value in data["simulation"].items()
        if key != "trading_rules_file"
    }
    found[f"{SIMULATION_PREFIX}decision_rule"] = dict(DECISION_RULE)
    found[SYMBOLS_KEY] = sorted(item["symbol"] for item in data["universe"]["symbols"])
    found["phase_rule"] = dict(PHASE_RULE)
    return found


def _differs(key: str, current: Mapping[str, Any], registered: Mapping[str, Any]) -> bool:
    if key == SYMBOLS_KEY:
        return bool(current.get(key) != registered.get(key, list(PILOT_SYMBOLS)))
    if key not in registered and (key in LATE_KEYS or key.startswith(SIMULATION_PREFIX)):
        return False
    return key not in current or key not in registered or current[key] != registered[key]


def compare_thresholds(current: Mapping[str, Any], registered: Mapping[str, Any]) -> ThresholdDiff:
    keys = sorted(
        key
        for key in (set(current) | set(registered)) - {SEED_KEY}
        if _differs(key, current, registered)
    )
    seeds = (registered.get(SEED_KEY), current.get(SEED_KEY))
    return ThresholdDiff(tuple(keys), seeds if seeds[0] != seeds[1] else None)


def require_experiment(repository: ExperimentRepository, experiment_id: str) -> Experiment:
    found = repository.get_experiment(experiment_id)
    if found is None:
        known = ", ".join(item.experiment_id for item in repository.list_experiments())
        raise ConfigError(f"Không có thí nghiệm “{experiment_id}”. Đang có: {known}")
    return found


def require_same_structure(experiment: Experiment, spec_version: str) -> None:
    """Cấu trúc đang dùng phải là cấu trúc đã đăng ký; thí nghiệm cũ không có thì không kiểm."""
    registered = experiment.registered_spec
    if registered is not None and registered != spec_version:
        raise ConfigError(
            f"Cấu trúc mô hình đã đăng ký của “{experiment.experiment_id}” là {registered}, "
            f"cấu trúc đang dùng là {spec_version}. Hãy dùng đúng cấu trúc đó (`--analyzers` "
            "hoặc `--overlay`), "
            "hoặc đăng ký thí nghiệm mới bằng `sa experiment new`."
        )


def latest_registered(repository: ExperimentRepository) -> Experiment | None:
    """Thí nghiệm đăng ký ngưỡng gần nhất; là mốc so sánh cho `exploration`."""
    registered = [
        item for item in repository.list_experiments() if item.registered_thresholds is not None
    ]
    return registered[-1] if registered else None


def _text(value: str, name: str) -> str:
    if not value.strip():
        raise ConfigError(f"{name} không được để trống")
    return value.strip()


def _region(
    repository: ExperimentRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    chosen: Sequence[str] | None,
) -> tuple[str, ...]:
    """Vùng dữ liệu hợp lệ, theo thứ tự thời gian. Không chọn thì mọi cửa sổ không khóa."""
    windows = evaluation_windows(
        config.backtest.test_windows,
        calendar=calendar,
        opened=[usage.window_id for usage in repository.list_holdout_usage()],
    )
    unlocked = [w.window_id for w in windows if w.status != "locked"]
    if chosen is None:
        return tuple(unlocked)
    valid = ", ".join(unlocked)
    if not chosen:
        raise ConfigError(f"Cần ít nhất một cửa sổ. Các cửa sổ chọn được: {valid}")
    locked = {w.window_id for w in windows if w.status == "locked"}
    wanted = set(chosen)
    if wanted & locked:
        names = ", ".join(sorted(wanted & locked))
        raise ConfigError(f"Cửa sổ đang khóa: {names}. Các cửa sổ chọn được: {valid}")
    unknown = wanted - set(unlocked)
    if unknown:
        names = ", ".join(sorted(unknown))
        raise ConfigError(f"Không có cửa sổ {names}. Các cửa sổ chọn được: {valid}")
    return tuple(name for name in unlocked if name in wanted)


def register_experiment(
    repository: ExperimentRepository,
    *,
    config: AppConfig,
    calendar: TradingCalendar,
    experiment_id: str,
    hypothesis: str,
    criteria: str,
    now: datetime,
    spec_diff: str = "",
    data_region: Sequence[str] | None = None,
    spec_version: str | None = None,
) -> Experiment:
    """`spec_version` là `model_spec_version` của cấu trúc sẽ được đo (FR-030)."""
    name = _text(experiment_id, "--id")
    if repository.get_experiment(name) is not None:
        raise ConfigError(f"Thí nghiệm “{name}” đã có; hãy chọn --id khác")
    experiment = Experiment(
        experiment_id=name,
        registered_at=now,
        hypothesis=_text(hypothesis, "--hypothesis"),
        spec_diff=spec_diff,
        success_criteria=_text(criteria, "--criteria"),
        data_region=_region(repository, config, calendar, data_region),
        registered_thresholds=thresholds_snapshot(config),
        registered_spec=spec_version,
    )
    repository.create_experiment(experiment)
    return experiment


def edit_experiment(
    repository: ExperimentRepository,
    *,
    config: AppConfig,
    calendar: TradingCalendar,
    experiment_id: str,
    hypothesis: str | None = None,
    criteria: str | None = None,
    spec_diff: str | None = None,
    data_region: Sequence[str] | None = None,
) -> Experiment:
    """Sửa các trường được đưa vào. Chỉ được sửa khi chưa có kết quả."""
    experiment = require_experiment(repository, experiment_id)
    if experiment.experiment_id == EXPLORATION:
        raise ConfigError(f"Thí nghiệm “{EXPLORATION}” có sẵn và không sửa được")
    if experiment.status != "registered":
        raise ConfigError(
            f"Thí nghiệm “{experiment_id}” đã có kết quả nên không sửa được; "
            "hãy đăng ký thí nghiệm mới"
        )
    changes: dict[str, Any] = {}
    if hypothesis is not None:
        changes["hypothesis"] = _text(hypothesis, "--hypothesis")
    if criteria is not None:
        changes["success_criteria"] = _text(criteria, "--criteria")
    if spec_diff is not None:
        changes["spec_diff"] = spec_diff
    if data_region is not None:
        changes["data_region"] = _region(repository, config, calendar, data_region)
    if not changes:
        raise ConfigError("Không có gì để sửa")
    updated = experiment.model_copy(update=changes)
    repository.update_experiment(updated)
    return updated


def lock_experiment(repository: ExperimentRepository, experiment_id: str, *, result: str) -> None:
    """Ghi kết quả của một lần backtest và khóa nội dung. `exploration` không bao giờ bị khóa."""
    experiment = require_experiment(repository, experiment_id)
    if experiment.experiment_id == EXPLORATION or experiment.status == "closed":
        return
    repository.update_experiment(
        experiment.model_copy(update={"status": "locked", "result": result})
    )


def close_experiment(
    repository: ExperimentRepository, experiment_id: str, decision: str | None
) -> Experiment:
    experiment = require_experiment(repository, experiment_id)
    if experiment.experiment_id == EXPLORATION:
        raise ConfigError(f"Thí nghiệm “{EXPLORATION}” có sẵn và không đóng được")
    if experiment.status != "locked":
        reason = "đã đóng" if experiment.status == "closed" else "chưa có kết quả backtest"
        raise ConfigError(f"Không đóng được thí nghiệm “{experiment_id}”: {reason}")
    if decision not in get_args(Decision):
        raise ConfigError(f"--decision phải là một trong: {', '.join(get_args(Decision))}")
    closed = experiment.model_copy(update={"status": "closed", "decision": decision})
    repository.update_experiment(closed)
    return closed
