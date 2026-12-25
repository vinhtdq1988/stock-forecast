"""Tái học tại một mốc `T`: chọn mẫu, học, chạy rào chắn, tính mã trạng thái (FR-033, FR-034).

Backtest và bước `learn` hằng ngày cùng gọi `refit`; đây là nơi duy nhất chọn mẫu học, nên quy tắc
“không dùng nhãn tương lai hay nhãn còn khóa” chỉ nằm ở một chỗ. File không đọc kho và không ghi gì.
Quy tắc ở `contracts/learning.md`.

Bảng nhãn có các cột `symbol`, `horizon`, `as_of_date`, `target_date`, `actual`, `status`. `status`
là trạng thái của kết quả đã chấm; mẫu chưa từng được chấm thì ghi `ok`.
"""

import hashlib
import json
import math
from bisect import bisect_left
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

import numpy as np
import pandas as pd

from stock_analysis.backtest.ablation import Key, recombine, replay_signals
from stock_analysis.backtest.calibration import calibrate_points, fit_calibration, points_ece
from stock_analysis.backtest.learning import learn_weights, method_skill, normalized
from stock_analysis.backtest.metrics_probability import brier_rows
from stock_analysis.backtest.training import CLASSES, outside_locked
from stock_analysis.config.schema import AggregatorConfig, LearningConfig
from stock_analysis.core.learned import GuardResult, GuardStatus, LearnedParams, LearnedState
from stock_analysis.core.models import Signal
from stock_analysis.core.ports import Aggregator

RefitOutcome = Literal["candidate", "rejected", "no_new_labels", "insufficient"]
Span = tuple[date, date]

_KEY = ["horizon", "as_of_date", "symbol"]
_NUMBERS = ["direction", "strength", "confidence", "p_up", "p_side", "p_down"]
_TOLERANCE = 1e-9
_DIGITS = 10
_CODES = {label: code for code, label in enumerate(CLASSES)}


@dataclass(frozen=True)
class RefitResult:
    """`state` có khi ứng viên đạt hoặc bị từ chối. `trial` là tham số học thử của từng khung."""

    outcome: RefitOutcome
    state: LearnedState | None
    guards: tuple[GuardResult, ...]
    detail: str
    data_fingerprint: str = ""
    trial: dict[str, LearnedParams] = field(default_factory=dict)


def known_until(sessions: Sequence[date], cutoff: date, *, embargo: int) -> date | None:
    """Ngày đáo hạn muộn nhất được dùng tại mốc `cutoff`: lùi `embargo` phiên."""
    position = bisect_left(sessions, cutoff) - embargo
    return sessions[position] if position >= 0 else None


def select_samples(
    labels: pd.DataFrame, *, known_until: date | None, locked: Sequence[Span]
) -> pd.DataFrame:
    """Các mẫu có đủ ba điều kiện, xếp theo (khung, ngày, mã).

    Nhãn đã biết tại mốc học; khoảng chờ không chạm cửa sổ khóa; kết quả đã chấm không phải
    “nghi vấn” hoặc “không chấm được”.
    """
    found = labels.assign(
        as_of_date=pd.to_datetime(labels["as_of_date"]).dt.date,
        target_date=pd.to_datetime(labels["target_date"]).dt.date,
    )
    if known_until is None or found.empty:
        return found.iloc[0:0]
    kept = found["actual"].isin(CLASSES) & (found["status"] == "ok")
    found = found[kept & found["target_date"].notna()]
    found = found[found["target_date"] <= known_until]
    found = found[
        outside_locked(found["as_of_date"].tolist(), found["target_date"].tolist(), locked)
    ]
    return found.sort_values(_KEY, kind="stable").reset_index(drop=True)


def _data_fingerprint(samples: pd.DataFrame, signals: pd.DataFrame) -> str:
    """Dấu vân tay của mẫu và tín hiệu dùng để học; không phụ thuộc thứ tự dòng đầu vào."""
    digest = hashlib.sha256()
    ordered = signals.sort_values([*_KEY, "analyzer_id"], kind="stable")
    for table, texts, numbers in (
        (samples, ["symbol", "horizon", "actual"], []),
        (ordered, ["symbol", "horizon", "analyzer_id"], _NUMBERS),
    ):
        plain = pd.DataFrame({name: table[name].astype(str).astype(object) for name in texts})
        for name in ("as_of_date", "target_date"):
            if name in table:
                plain[name] = np.array(table[name].tolist(), dtype="datetime64[D]").astype(np.int64)
        for name in numbers:
            plain[name] = table[name].astype(float).round(_DIGITS) + 0.0
        digest.update(pd.util.hash_pandas_object(plain, index=False).to_numpy().tobytes())
    return digest.hexdigest()


@dataclass(frozen=True)
class _Part:
    """Mẫu của một khung, đã đổi sang mảng. `directions` có một mảng cho mỗi phương pháp."""

    rows: pd.DataFrame
    days: np.ndarray
    targets: np.ndarray
    truth: np.ndarray
    directions: dict[str, np.ndarray]

    def select(self, chosen: np.ndarray) -> "_Part":
        return _Part(
            self.rows[chosen].reset_index(drop=True),
            self.days[chosen],
            self.targets[chosen],
            self.truth[chosen],
            {name: values[chosen] for name, values in self.directions.items()},
        )


def _part(samples: pd.DataFrame, signals: pd.DataFrame, names: Sequence[str]) -> _Part:
    index = pd.MultiIndex.from_frame(samples[["as_of_date", "symbol"]])
    directions = {}
    for name in names:
        own = signals[signals["analyzer_id"] == name]
        series = pd.Series(
            own["direction"].to_numpy(),
            index=pd.MultiIndex.from_frame(own[["as_of_date", "symbol"]]),
        )
        # Phương pháp không cho tín hiệu ở một ngày thì coi như không có ý kiến.
        directions[name] = series.reindex(index, fill_value=0).to_numpy().astype(np.int64)
    days = np.array(samples["as_of_date"].tolist(), dtype="datetime64[D]").astype(np.int64)
    targets = np.array(samples["target_date"].tolist(), dtype="datetime64[D]").astype(np.int64)
    truth = samples["actual"].map(_CODES).to_numpy().astype(np.int64)
    return _Part(samples, days, targets, truth, directions)


@dataclass(frozen=True)
class _Learned:
    params: LearnedParams
    uniform: bool
    kept: tuple[str, ...]
    finite: bool


@dataclass(frozen=True)
class _Learner:
    """Những gì không đổi trong một lần tái học."""

    replayed: Mapping[Key, Sequence[Signal]]
    aggregator: Aggregator
    settings: AggregatorConfig
    learning: LearningConfig

    def points(self, part: _Part, params: LearnedParams) -> np.ndarray:
        """Xác suất của các mẫu khi dùng `params`, gộp bằng đúng bộ tổng hợp đang cấu hình."""
        found = recombine(
            part.rows,
            self.replayed,
            aggregator=self.aggregator,
            weights=params.weights,
            settings=self.settings,
            analyzers=set(params.weights),
        )
        raw = found[["p_up", "p_side", "p_down"]].to_numpy(dtype=float)
        return calibrate_points(raw, params.calibration)

    def learn(self, part: _Part, old: Mapping[str, float], sessions: int) -> _Learned:
        """Học trọng số rồi khớp bộ hiệu chỉnh trên đầu ra của đúng bộ trọng số đó."""
        limit = self.learning.min_samples
        skills: dict[str, float | None] = {}
        notes = []
        for name, directions in part.directions.items():
            count = int((directions != 0).sum())
            skills[name] = (
                method_skill(part.days, part.targets, part.truth, directions)
                if count >= limit
                else None
            )
            if skills[name] is None:
                notes.append(f"{name}: giữ trọng số cũ, có {count} tín hiệu có hướng, cần {limit}")
        chosen = learn_weights(
            skills,
            old,
            shrinkage=self.learning.shrinkage,
            bounds=self.learning.weight_bounds,
            max_delta=self.learning.max_weight_delta,
        )
        if chosen.uniform:
            notes.append("Không phương pháp nào hơn climatology: dùng trọng số bằng nhau")
        plain = LearnedParams(weights=chosen.weights)
        raw = self.points(part, plain)
        calibration, note = fit_calibration(
            raw, part.truth, min_samples=self.learning.calibration.min_samples
        )
        if note:
            notes.append(note)
        params = LearnedParams(
            weights=chosen.weights,
            calibration=calibration,
            skills={
                name: None if value is None else round(value, _DIGITS)
                for name, value in skills.items()
            },
            n_samples=len(part.truth),
            n_effective=round(len(np.unique(part.days)) / sessions, _DIGITS),
            notes=tuple(notes),
        )
        finite = bool(np.isfinite(calibrate_points(raw, calibration)).all())
        return _Learned(params, chosen.uniform, chosen.kept, finite)


def _status(passed: bool) -> GuardStatus:
    return "passed" if passed else "failed"


def _rounded(value: float | None) -> float | None:
    return None if value is None or not math.isfinite(value) else round(value, _DIGITS)


def _limit_guards(
    horizon: str, found: _Learned, old: Mapping[str, float], learning: LearningConfig
) -> list[GuardResult]:
    """Rào chắn trên chính tham số sẽ được dùng: giới hạn trọng số và mức thay đổi."""
    low, high = learning.weight_bounds
    weights = found.params.weights
    alone = len(weights) == 1
    learned = [value for name, value in weights.items() if name not in found.kept]
    inside = alone or all(low - _TOLERANCE <= value <= high + _TOLERANCE for value in learned)
    change = max(abs(weights[name] - old[name]) for name in weights)
    skip = alone or found.uniform
    return [
        GuardResult(
            horizon=horizon,
            name="weight_bounds",
            status=_status(inside),
            value=_rounded(max(weights.values())),
            limit=high,
            detail="bỏ qua: chỉ có một phương pháp" if alone else f"giới hạn [{low}; {high}]",
        ),
        GuardResult(
            horizon=horizon,
            name="max_change",
            status=_status(skip or change <= learning.max_weight_delta + _TOLERANCE),
            value=_rounded(change),
            limit=learning.max_weight_delta,
            detail="bỏ qua: về trọng số bằng nhau" if found.uniform else "",
        ),
    ]


def _comparison_guards(
    horizon: str,
    truth: np.ndarray,
    ours: np.ndarray,
    theirs: np.ndarray,
    *,
    margin: float,
    calibrated: bool,
) -> list[GuardResult]:
    """So ứng viên học thử với trạng thái cha trên phần kiểm tra."""
    brier, before = (float(brier_rows(truth, points).mean()) for points in (ours, theirs))
    usable = math.isfinite(brier)
    found = [
        GuardResult(
            horizon=horizon,
            name="noninferiority",
            status=_status(usable and brier <= before + margin + _TOLERANCE),
            value=_rounded(brier),
            limit=_rounded(before + margin),
            detail=f"Brier của trạng thái cha: {before:.4f}",
        )
    ]
    if calibrated:
        error = points_ece(truth, ours) if usable else None
        old = points_ece(truth, theirs)
        found.append(
            GuardResult(
                horizon=horizon,
                name="ece",
                status=_status(error is not None and old is not None and error <= old + _TOLERANCE),
                value=_rounded(error),
                limit=_rounded(old),
            )
        )
    return found


def _state_id(
    *,
    model_spec_version: str,
    parent_id: str | None,
    cutoff: date,
    params: Mapping[str, LearnedParams],
    guards: Sequence[GuardResult],
    data_fingerprint: str,
) -> str:
    content = {
        "model_spec_version": model_spec_version,
        "parent_id": parent_id,
        "cutoff": cutoff.isoformat(),
        "params": {name: item.model_dump(mode="json") for name, item in params.items()},
        "guards": [item.model_dump(mode="json") for item in guards],
        "data_fingerprint": data_fingerprint,
    }
    text = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def refit(
    signals: pd.DataFrame,
    labels: pd.DataFrame,
    *,
    model_spec_version: str,
    cutoff: date,
    known_until: date | None,
    locked: Sequence[Span],
    parent: LearnedState | None,
    initial_weights: Mapping[str, float],
    horizons: Mapping[str, int],
    aggregator: Aggregator,
    settings: AggregatorConfig,
    learning: LearningConfig,
    run_id: str,
    code_version: str,
    created_at: datetime,
    known_fingerprints: Collection[str] = (),
    replayed: Mapping[Key, Sequence[Signal]] | None = None,
) -> RefitResult:
    """Học tại mốc `cutoff` rồi so với `parent` (không có thì so với `initial_weights`).

    `known_fingerprints` là dữ liệu các lần học trước đã dùng: trùng thì không học lại. `replayed`
    là tín hiệu đã dựng sẵn từ cùng bảng `signals`, để gọi nhiều mốc liên tiếp cho nhanh.
    """
    names = sorted(initial_weights)
    samples = select_samples(labels, known_until=known_until, locked=locked)
    samples = samples[samples["horizon"].isin(list(horizons))].reset_index(drop=True)
    if samples.empty:
        return RefitResult("insufficient", None, (), "Chưa có nhãn nào được phép dùng để học")

    own = signals[signals["analyzer_id"].isin(names)]
    own = own.assign(as_of_date=pd.to_datetime(own["as_of_date"]).dt.date)
    own = own.merge(samples[_KEY], on=_KEY, how="inner")
    fingerprint = _data_fingerprint(samples, own)
    tried = {*known_fingerprints, *([parent.data_fingerprint] if parent else [])}
    if fingerprint in tried:
        return RefitResult(
            "no_new_labels", None, (), "Không có nhãn mới so với lần học trước", fingerprint
        )

    learner = _Learner(
        replay_signals(own) if replayed is None else replayed, aggregator, settings, learning
    )
    params: dict[str, LearnedParams] = {}
    trials: dict[str, LearnedParams] = {}
    guards: list[GuardResult] = []
    for horizon in sorted(horizons):
        sessions = horizons[horizon]
        inherited = parent.params.get(horizon) if parent else None
        before = inherited or LearnedParams(weights=normalized(initial_weights))
        part = _part(samples[samples["horizon"] == horizon], own[own["horizon"] == horizon], names)
        days = np.unique(part.days)
        window = learning.noninferiority_window
        first = days[-window] if len(days) > window else None
        trial_rows = np.zeros(len(part.days), dtype=bool) if first is None else part.targets < first
        effective = len(np.unique(part.days[trial_rows])) / sessions
        enough = effective >= learning.min_effective_samples
        guards.append(
            GuardResult(
                horizon=horizon,
                name="effective_samples",
                status="passed" if enough else "insufficient",
                value=round(effective, _DIGITS),
                limit=float(learning.min_effective_samples),
                detail="" if enough else "giữ tham số cũ của khung này",
            )
        )
        if not enough:
            params[horizon] = before
            continue

        old = normalized(before.weights)
        trial = learner.learn(part.select(trial_rows), old, sessions)
        final = learner.learn(part, old, sessions)
        trials[horizon] = trial.params
        params[horizon] = final.params
        check = part.select(part.days >= first)
        ours = learner.points(check, trial.params)
        finite = trial.finite and final.finite and bool(np.isfinite(ours).all())
        guards.append(GuardResult(horizon=horizon, name="finite", status=_status(finite)))
        guards += _limit_guards(horizon, final, old, learning)
        guards += _comparison_guards(
            horizon,
            check.truth,
            ours,
            learner.points(check, before),
            margin=learning.noninferiority_margin,
            calibrated=trial.params.calibration is not None,
        )

    if all(item.status == "insufficient" for item in guards):
        return RefitResult(
            "insufficient", None, tuple(guards), "Chưa đủ số mẫu hiệu dụng", fingerprint
        )
    failed = [f"{item.name} ({item.horizon})" for item in guards if item.status == "failed"]
    state = LearnedState(
        state_id=_state_id(
            model_spec_version=model_spec_version,
            parent_id=parent.state_id if parent else None,
            cutoff=cutoff,
            params=params,
            guards=guards,
            data_fingerprint=fingerprint,
        ),
        model_spec_version=model_spec_version,
        parent_id=parent.state_id if parent else None,
        cutoff=cutoff,
        params=params,
        guards=tuple(guards),
        data_fingerprint=fingerprint,
        n_samples=len(samples),
        run_id=run_id,
        code_version=code_version,
        created_at=created_at,
    )
    detail = f"Không đạt: {', '.join(failed)}" if failed else "Đạt mọi rào chắn"
    return RefitResult(
        "rejected" if failed else "candidate", state, tuple(guards), detail, fingerprint, trials
    )
