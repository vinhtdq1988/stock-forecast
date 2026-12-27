"""Kiểu dữ liệu dùng chung giữa lõi và adapter. Mọi model bất biến."""

import datetime as dt
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Annotated, Any, Literal, Self

import pandas as pd
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

Trigger = Literal["manual", "auto"]
# `blocked`: mã bị cổng chất lượng chặn, không có dự báo (FR-024).
RunStatus = Literal["ok", "skipped", "waiting", "failed", "blocked"]
# `symbol` của các bước không theo mã.
ALL_SYMBOLS = "*"
# Chỉ hai bước này xử lý danh sách sự kiện nên mới có `actions_hash`.
STEPS_WITH_ACTIONS_HASH = ("quality", "adjust")

Dataset = Literal["raw", "adjusted", "index"]
Origin = Literal["download", "manual"]
InstrumentStatus = Literal["active", "suspended"]

Severity = Literal["ERROR", "WARN", "INFO"]
# Danh sách quy tắc ở `features.md` F3.02.
QualityRule = Literal[
    "Q_OHLC_ORDER",
    "Q_NON_NEGATIVE",
    "Q_DUPLICATE",
    "Q_ORDER",
    "Q_MISSING_DAY",
    "Q_FILE_DATE_GAP",
    "Q_DERIVED",
    "Q_INFERRED_ACTION",
    "Q_EXTRA_DAY",
    "Q_PRICE_JUMP",
    "Q_ZERO_VOLUME",
    "Q_STALE",
    "Q_INSUFFICIENT",
]

ActionType = Literal[
    "cash_dividend", "stock_dividend", "bonus_share", "split", "rights_issue", "inferred"
]
# Các trường số mỗi loại sự kiện phải có; trường số khác phải để trống.
ACTION_FIELDS: dict[str, tuple[str, ...]] = {
    "cash_dividend": ("amount",),
    "stock_dividend": ("ratio",),
    "bonus_share": ("ratio",),
    "split": ("ratio",),
    "rights_issue": ("ratio", "price"),
    "inferred": ("factor",),
}
# Nguồn của sự kiện người dùng nhập; các nguồn khác là id của nguồn giá.
MANUAL_SOURCE = "manual"
MismatchKind = Literal["missing_day", "price_mismatch", "inferred"]
# Hướng của một phương pháp: tăng, không có hướng, giảm.
Direction = Literal[-1, 0, 1]
ForecastLabel = Literal["UP", "SIDEWAYS", "DOWN"]
# `champion`: mô hình của đầu ra chính; `challenger`: mô hình chạy shadow để so.
ForecastRole = Literal["champion", "challenger"]
# Chế độ thị trường (spec 003, FR-011).
Regime = Literal["trending_up", "trending_down", "ranging", "high_vol"]
REGIMES: tuple[Regime, ...] = ("trending_up", "trending_down", "ranging", "high_vol")
ExperimentStatus = Literal["registered", "locked", "closed"]
Decision = Literal["accepted", "rejected", "inconclusive"]
BacktestStatus = Literal["ok", "partial", "failed"]
# Thí nghiệm có sẵn cho backtest không gắn thí nghiệm nào.
EXPLORATION = "exploration"
# Quy tắc chuyển phase (`requirements.md` mục 11), được chụp lại khi đăng ký thí nghiệm.
PHASE_RULE: dict[str, str] = {
    "horizon": "h5",
    "better": "phase_2_full",
    "not_better": "revise_analyzers",
    "inconclusive": "collect_live_forecasts",
}
# Sai số cho phép khi ba xác suất phải cộng thành 1.
PROB_TOLERANCE = 1e-6
_Score = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
_NonNegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
_Price = Annotated[float, Field(gt=0, allow_inf_nan=False)]
# `strict` để chuỗi và đúng/sai không tự đổi thành số.
_Positive = Annotated[float, Field(gt=0, strict=True, allow_inf_nan=False)]


class Model(BaseModel):
    """Lớp cha của mọi model: bất biến và cấm trường lạ."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class RunRecord(Model):
    """Một dòng của `pipeline_runs`: một bước, cho một mã, trong một lần chạy."""

    run_id: str
    step: str = Field(min_length=1)
    symbol: str = Field(default=ALL_SYMBOLS, min_length=1)
    target_session: date | None = None
    trigger: Trigger
    status: RunStatus
    started_at: AwareDatetime
    finished_at: AwareDatetime | None = None
    message: str | None = None
    actions_hash: str | None = None

    @field_validator("run_id")
    @classmethod
    def _is_uuid(cls, value: str) -> str:
        uuid.UUID(value)
        return value

    @model_validator(mode="after")
    def _actions_hash_only_for_action_steps(self) -> Self:
        if self.actions_hash is not None and self.step not in STEPS_WITH_ACTIONS_HASH:
            raise ValueError("actions_hash chỉ có ở bước quality và adjust")
        return self


class ConfigVersion(Model):
    """Bản chụp cấu hình, lưu lần đầu gặp `config_version`."""

    config_version: str = Field(min_length=1)
    model_spec_version: str = Field(min_length=1)
    snapshot: dict[str, Any]
    first_seen_at: AwareDatetime


class RawFile(Model):
    """Một file gốc đã nhận. Thông tin này cũng nằm trong `.meta.json` cạnh file."""

    file_id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    dataset: Dataset
    file_date: date
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    path: str = Field(min_length=1)
    size_bytes: int = Field(ge=0)
    fetched_at: AwareDatetime
    origin: Origin
    # Header `Last-Modified` của máy chủ, để biết file có được đăng lại không.
    last_modified: str | None = None


class RawFileSet(Model):
    """Các file của cùng một ngày dữ liệu. File nào không có thì để trống."""

    raw: RawFile | None = None
    adjusted: RawFile | None = None
    index: RawFile | None = None

    def files(self) -> tuple[RawFile, ...]:
        return tuple(f for f in (self.raw, self.adjusted, self.index) if f is not None)


class FetchResult(Model):
    """Kết quả lấy dữ liệu một phiên: đã sẵn sàng, chưa phát hành, hoặc lỗi kèm lý do."""

    status: Literal["ready", "not_published", "failed"]
    files: RawFileSet | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def _fields_match_status(self) -> Self:
        if self.status == "ready" and self.files is None:
            raise ValueError("kết quả ready phải có file")
        if self.status == "failed" and not self.reason:
            raise ValueError("kết quả failed phải có lý do")
        return self


class RowError(Model):
    """Một dòng hỏng trong file nguồn."""

    dataset: Dataset
    line: int = Field(ge=1)
    symbol: str | None = None
    value: str
    reason: str


@dataclass(frozen=True)
class BarBatch:
    """Giá đọc được từ một file.

    `bars` theo schema chuẩn (`core/bars.py`) kèm cột `file_id`. Mã có trong `symbol_errors`
    không có dòng nào trong `bars`.
    """

    bars: pd.DataFrame
    row_errors: tuple[RowError, ...] = ()
    symbol_errors: dict[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()


class Instrument(Model):
    """Một mã trong danh sách theo dõi."""

    symbol: str = Field(min_length=1)
    exchange: str = Field(min_length=1)
    name: str = ""
    sector: str = Field(min_length=1)
    is_vn30: bool = False
    suspended_from: date | None = None

    @property
    def status(self) -> InstrumentStatus:
        return "active" if self.suspended_from is None else "suspended"


class QualityIssue(Model):
    """Một vi phạm quy tắc chất lượng (`data_quality_issues`).

    Quy tắc trong lõi không biết lần chạy nào, nên `run_id` được điền khi lưu. `issue_id` do
    kho dữ liệu cấp.
    """

    issue_id: int | None = None
    run_id: str | None = None
    symbol: str = Field(min_length=1)
    date: dt.date
    rule: QualityRule
    severity: Severity
    value: str | None = None
    message: str = Field(min_length=1)


class CorporateAction(Model):
    """Một sự kiện doanh nghiệp. `ratio` là số cổ phiếu nhận thêm trên mỗi cổ phiếu đang có."""

    symbol: str = Field(min_length=1)
    ex_date: date
    type: ActionType
    ratio: _Positive | None = None
    amount: _Positive | None = None
    price: _Positive | None = None
    factor: _Positive | None = None
    source: str = Field(min_length=1)
    source_ref: str | None = None
    verified: bool = False
    seq: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def _fields_match_type(self) -> Self:
        needed = ACTION_FIELDS[self.type]
        for name in ("ratio", "amount", "price", "factor"):
            present = getattr(self, name) is not None
            if present != (name in needed):
                problem = "thiếu" if name in needed else "không dùng"
                raise ValueError(f"{self.type} {problem} {name}")
        if self.type == "inferred" and self.source == MANUAL_SOURCE:
            raise ValueError("người dùng không nhập loại inferred")
        if self.verified and not (self.source == MANUAL_SOURCE and self.source_ref):
            raise ValueError("chỉ sự kiện nhập tay có source_ref mới được xác minh")
        return self


class RejectedEntry(Model):
    """Một mục nhập tay không dùng được. `ex_date` trống khi không đọc ra ngày."""

    symbol: str | None = None
    ex_date: date | None = None
    reason: str


@dataclass(frozen=True)
class ActionBatch:
    """Kết quả của một nguồn sự kiện.

    `entries` là các mục nhập tay đúng như đọc từ file, kể cả mục hỏng, để tính `actions_hash`.
    """

    actions: tuple[CorporateAction, ...] = ()
    rejected: tuple[RejectedEntry, ...] = ()
    entries: tuple[Mapping[str, Any], ...] = ()
    warnings: tuple[str, ...] = ()


class AdjustmentMismatch(Model):
    """Một chỗ giá tự điều chỉnh khác giá điều chỉnh của nguồn (`adjustment_mismatches`)."""

    symbol: str = Field(min_length=1)
    change_date: date
    kind: MismatchKind
    own_factor: float | None = None
    source_factor: float | None = None
    affected_sessions: int = Field(ge=0)
    explanation: str | None = None


def _require_total_of_one(values: tuple[float, ...]) -> None:
    if abs(sum(values) - 1) > PROB_TOLERANCE:
        raise ValueError(f"ba xác suất phải cộng thành 1, nhận {sum(values):.6f}")


class Reason(Model):
    """Một lý do của tín hiệu: mã, câu giải thích và các số đã dùng."""

    code: str = Field(min_length=1)
    text: str = Field(min_length=1)
    values: dict[str, Any] = Field(default_factory=dict)


class Probs(Model):
    """Xác suất do chính phương pháp đưa ra, nếu có."""

    up: _Score
    side: _Score
    down: _Score

    @model_validator(mode="after")
    def _total(self) -> Self:
        _require_total_of_one((self.up, self.side, self.down))
        return self


class Signal(Model):
    """Ý kiến của một phương pháp cho một mã, một ngày và một khung (F0.07 (c))."""

    symbol: str = Field(min_length=1)
    as_of_date: date
    analyzer_id: str = Field(min_length=1)
    analyzer_version: str = Field(min_length=1)
    horizon: str = Field(min_length=1)
    direction: Direction
    strength: _Score
    confidence: _Score
    probs: Probs | None = None
    rationale: tuple[Reason, ...] = ()
    metadata: dict[str, Any] = Field(default_factory=dict)
    # Được cấp khi lưu.
    signal_id: str | None = None

    @model_validator(mode="after")
    def _direction_needs_a_reason(self) -> Self:
        if self.direction != 0 and not self.rationale:
            raise ValueError("tín hiệu có hướng phải có lý do")
        return self

    @property
    def is_empty(self) -> bool:
        """Tín hiệu rỗng không ảnh hưởng kết quả tổng hợp."""
        return self.strength == 0 or self.confidence == 0


class DataRequirements(Model):
    """Một phương pháp cần chỉ báo nào và ít nhất bao nhiêu phiên."""

    indicators: tuple[str, ...] = ()
    min_sessions: int = Field(default=1, ge=1)


class KeyLevels(Model):
    """Vùng hỗ trợ và kháng cự, mức gần giá nhất đứng trước."""

    supports: tuple[_Price, ...] = ()
    resistances: tuple[_Price, ...] = ()


class Contribution(Model):
    """Phần của một phương pháp trong điểm của lớp được chọn."""

    analyzer_id: str = Field(min_length=1)
    weight: _NonNegative
    direction: Direction
    effective_contribution: _NonNegative


class Combination(Model):
    """Kết quả của một cách tổng hợp: điểm ba lớp và trọng số hiệu dụng từng phương pháp."""

    p_up: _Score
    p_side: _Score
    p_down: _Score
    weights: dict[str, _NonNegative] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _total(self) -> Self:
        _require_total_of_one((self.p_up, self.p_side, self.p_down))
        return self


class LabelRule(Model):
    """Ngưỡng nhãn tại thời điểm dự báo (F6.01). `thr` trống khi chưa tính được."""

    method: Literal["atr", "fixed"]
    horizon_sessions: int = Field(ge=1)
    thr: _NonNegative | None = None


class Forecast(Model):
    """Dự báo của một mã, một ngày và một khung (F0.07 (d)).

    Phần tính toán điền các trường đầu; phần nguồn gốc (lần chạy, phiên bản, dấu vân tay dữ
    liệu) do `pipeline/analyze.py` điền trước khi lưu. `p_up`, `p_side`, `p_down` chỉ là “điểm tin
    cậy” khi `calibrated` sai; đúng thì là xác suất đã hiệu chỉnh.
    """

    symbol: str = Field(min_length=1)
    as_of_date: date
    horizon: str = Field(min_length=1)
    p_up: _Score
    p_side: _Score
    p_down: _Score
    label: ForecastLabel
    uncertain: bool
    confidence: _Score
    agreement: _Score
    key_levels: KeyLevels = KeyLevels()
    contributions: tuple[Contribution, ...] = ()
    aggregator_id: str = Field(min_length=1)
    label_rule: LabelRule
    ref_close: _Price
    data_cutoff: date
    # Ba trường của tự học (US6): mặc định như khi tự học tắt.
    calibrated: bool = False
    safe_mode: bool = False
    learned_state_version: str | None = Field(default=None, min_length=1)
    # Challenger chạy shadow luôn gắn với một thí nghiệm đã đăng ký; champion thì không.
    role: ForecastRole = "champion"
    experiment_id: str | None = Field(default=None, min_length=1)
    # Trống khi cách tổng hợp không dùng chế độ thị trường, hoặc chỉ số chưa đủ lịch sử.
    regime: Regime | None = None

    forecast_id: str | None = None
    run_id: str | None = None
    signals_ref: tuple[str, ...] = ()
    model_spec_version: str | None = None
    config_version: str | None = None
    code_version: str | None = None
    code_dirty: bool = False
    input_hash: str | None = None
    raw_files_until: AwareDatetime | None = None
    created_at: AwareDatetime | None = None
    live_eligible: bool = False

    @model_validator(mode="after")
    def _total(self) -> Self:
        _require_total_of_one((self.p_up, self.p_side, self.p_down))
        return self

    @model_validator(mode="after")
    def _only_a_challenger_has_an_experiment(self) -> Self:
        if (self.role == "challenger") != (self.experiment_id is not None):
            raise ValueError("challenger phải có experiment_id, champion thì không")
        return self

    @model_validator(mode="after")
    def _learning_fields_are_consistent(self) -> Self:
        if self.calibrated and self.learned_state_version is None:
            raise ValueError("dự báo đã hiệu chỉnh phải ghi trạng thái học đã dùng")
        if self.safe_mode and not self.uncertain:
            raise ValueError("dự báo ở safe mode luôn là không chắc chắn")
        return self


Language = Literal["vi", "en"]
LANGUAGES: tuple[Language, ...] = ("vi", "en")


class ForecastExplanation(Model):
    """Giải thích bằng câu văn của một dự báo, một ngôn ngữ (`forecast_explanations`).

    Lưu bất biến cùng dự báo (FR-012): sửa mẫu câu sau đó không đổi bản đã lưu. `backfilled` là
    đúng khi bản này được sinh muộn cho dự báo đã có từ trước, bằng mẫu câu mang
    `template_version`.
    """

    forecast_id: str = Field(min_length=1)
    lang: Language
    text: str = Field(min_length=1)
    template_version: str = Field(min_length=1)
    backfilled: bool = False


class Experiment(Model):
    """Một thí nghiệm trong sổ (`experiments`).

    `data_region` là các `window_id` không khóa; `exploration` để trống, nghĩa là mọi cửa sổ
    không khóa tại lúc chạy. `registered_thresholds` không sửa được sau khi đăng ký.
    """

    experiment_id: str = Field(min_length=1)
    registered_at: AwareDatetime
    hypothesis: str = Field(min_length=1)
    spec_diff: str = ""
    success_criteria: str = Field(min_length=1)
    data_region: tuple[str, ...] = ()
    registered_thresholds: dict[str, Any] | None = None
    # `model_spec_version` của cấu trúc được đăng ký; trống với thí nghiệm đăng ký trước đây.
    registered_spec: str | None = None
    status: ExperimentStatus = "registered"
    result: str | None = None
    decision: Decision | None = None

    @model_validator(mode="after")
    def _decision_only_when_closed(self) -> Self:
        if (self.decision is None) == (self.status == "closed"):
            raise ValueError("thí nghiệm đã đóng phải có quyết định, và chỉ khi đó")
        return self


class BacktestRun(Model):
    """Một lần backtest (`backtest_runs`). Lần `failed` không có `result_hash`."""

    run_id: str
    experiment_id: str = Field(min_length=1)
    config_version: str = Field(min_length=1)
    model_spec_version: str = Field(min_length=1)
    code_version: str = Field(min_length=1)
    seed: int
    data_hash: str = Field(min_length=1)
    raw_files_until: AwareDatetime
    period: str = Field(min_length=1)
    windows: tuple[str, ...]
    status: BacktestStatus
    result_hash: str | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    artifacts_path: str | None = None
    created_at: AwareDatetime

    @field_validator("run_id")
    @classmethod
    def _is_uuid(cls, value: str) -> str:
        uuid.UUID(value)
        return value


class SimulationRun(Model):
    """Kết quả của một biến thể ở một mức chi phí trong một lần mô phỏng (`simulation_runs`).

    Các dòng cùng `run_id` thuộc một lần chạy. `rule_hash` là mã của bộ quy tắc mua bán, không gồm
    mức chi phí, và là đơn vị đếm biến thể.
    """

    run_id: str = Field(min_length=1)
    variant: str = Field(min_length=1)
    cost_level: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    backtest_run_id: str = Field(min_length=1)
    rule_hash: str = Field(min_length=1)
    trading_rules_hash: str = Field(min_length=1)
    data_hash: str = Field(min_length=1)
    result_hash: str = Field(min_length=1)
    period: str = Field(min_length=1)
    metrics: dict[str, Any] = Field(default_factory=dict)
    artifacts_path: str = Field(min_length=1)
    code_version: str = Field(min_length=1)
    created_at: AwareDatetime


OutcomeStatus = Literal["ok", "unevaluable", "suspect"]
BaselineName = Literal["random", "majority", "persistence", "buy_hold", "climatology"]


class ForecastOutcome(Model):
    """Kết quả chấm một dự báo đã đáo hạn (`forecast_outcomes`).

    Chỉ `ok` mới vào thống kê chính. `unevaluable` và `suspect` giữ lại `reason`. Chấm lại tạo
    dòng mới có `supersedes` trỏ về dòng cũ; dòng cũ giữ nguyên. `outcome_id` do nơi gọi cấp.
    """

    outcome_id: str | None = None
    forecast_id: str = Field(min_length=1)
    status: OutcomeStatus
    reason: str | None = None
    target_date: date | None = None
    period_return: float | None = Field(default=None, allow_inf_nan=False)
    # Bản sao ngưỡng đã lưu cùng dự báo, không đọc lại từ cấu hình.
    thr: _NonNegative | None = None
    actual: ForecastLabel | None = None
    hit: bool | None = None
    # Trống khi dự báo là `SIDEWAYS` (không có hướng để đúng hay sai).
    directional_hit: bool | None = None
    brier: _NonNegative | None = None
    supersedes: str | None = None
    data_snapshot: dict[str, Any] = Field(default_factory=dict)
    run_id: str = Field(min_length=1)
    code_version: str = Field(min_length=1)
    code_dirty: bool = False
    evaluated_at: AwareDatetime


class SignalOutcome(Model):
    """Kết quả của một phương pháp (`signal_outcomes`). `informative` là 0 với tín hiệu rỗng."""

    signal_id: str = Field(min_length=1)
    analyzer_id: str = Field(min_length=1)
    direction: Direction
    hit: bool | None = None
    directional_hit: bool | None = None
    brier: _NonNegative | None = None
    informative: bool


class BaselineOutcome(Model):
    """Kết quả của một baseline (`baseline_outcomes`).

    Baseline có nhãn ghi xác suất 0/1; `random` ghi phần của từng lớp và `hit` là xác suất
    đoán trúng kỳ vọng, nên `hit` là số thực.
    """

    baseline: BaselineName
    predicted_label: ForecastLabel | None = None
    p_up: _Score
    p_side: _Score
    p_down: _Score
    hit: _Score | None = None
    directional_hit: _Score | None = None
    brier: _NonNegative | None = None

    @model_validator(mode="after")
    def _total(self) -> Self:
        _require_total_of_one((self.p_up, self.p_side, self.p_down))
        return self


class OutcomeBatch(Model):
    """Một kết quả cùng kết quả từng phương pháp và từng baseline; ghi trong một transaction."""

    outcome: ForecastOutcome
    signals: tuple[SignalOutcome, ...] = ()
    baselines: tuple[BaselineOutcome, ...] = ()


class ScoredForecast(Model):
    """Một dòng thống kê chính của scorecard: dự báo thật cùng kết quả `ok` hiện hành, kết quả
    từng baseline và từng phương pháp. `forecast.signals_ref` để trống (scorecard không cần)."""

    forecast: Forecast
    outcome: ForecastOutcome
    baselines: tuple[BaselineOutcome, ...] = ()
    signals: tuple[SignalOutcome, ...] = ()

    @model_validator(mode="after")
    def _outcome_belongs_to_the_forecast(self) -> Self:
        if self.outcome.forecast_id != self.forecast.forecast_id:
            raise ValueError("kết quả không thuộc dự báo này (forecast_id khác nhau)")
        return self


class ScorecardSnapshot(Model):
    """Bảng điểm của một ngày dữ liệu cho một `model_spec_version` (`scorecard_snapshots`).

    Là dữ liệu dẫn xuất, tính lại được: cùng `outcomes_digest` thì không ghi, khác thì thay dòng
    của ngày đó. `payload` có khóa `cells` (danh sách ô), khung ở `contracts/dashboard.md`.
    `snapshot_id` do kho dữ liệu cấp.
    """

    snapshot_id: int | None = None
    data_day: date
    model_spec_version: str = Field(min_length=1)
    backtest_run_id: str | None = None
    outcomes_digest: str = Field(min_length=1)
    payload: dict[str, Any]
    run_id: str = Field(min_length=1)
    code_version: str = Field(min_length=1)
    created_at: AwareDatetime

    @field_validator("payload")
    @classmethod
    def _payload_has_cells(cls, value: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(value.get("cells"), list):
            raise ValueError("payload phải có khóa cells là một danh sách")
        return value


class HoldoutUsage(Model):
    """Một lần mở cửa sổ khóa (`holdout_usage`). `usage_id` do kho dữ liệu cấp."""

    usage_id: int | None = None
    window_id: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    config_version: str = Field(min_length=1)
    opened_at: AwareDatetime


AlertKind = Literal[
    "pipeline_failed",
    "pipeline_missed",
    "data_stale",
    "disk_high",
    "backup_failed",
    "quality_blocked",
    "source_fallback",
    "reconcile_failed",
    "refit_rejected",
    "approval_overdue",
    "data_revised",
    "drift",
    "safe_mode",
    "degradation",
    "degradation_warn",
    "challenger_failed",
    "training_failed",
    "notify_failed",
    "extra_data_missing",
]
AlertStatus = Literal["open", "resolved"]
# `auto`: hết điều kiện; `ack`: người dùng xác nhận.
AlertResolution = Literal["auto", "ack"]


class Alert(Model):
    """Một cảnh báo vận hành (FR-011). Chỉ có một dòng `open` cho mỗi `(kind, subject)`.

    `alert_id` do kho dữ liệu cấp. Khác với dự báo, cảnh báo được phép đổi (số lần thấy, đóng)
    vì chỉ là thông tin vận hành; sự kiện gốc nằm ở `pipeline_runs`.
    """

    alert_id: int | None = None
    kind: AlertKind
    # Đối tượng của cảnh báo: một phiên, một phiên và bước, `data`, `disk` hoặc `backup`.
    subject: str = Field(min_length=1)
    message: str = Field(min_length=1)
    first_seen_at: AwareDatetime
    last_seen_at: AwareDatetime
    occurrences: int = Field(default=1, ge=1)
    status: AlertStatus = "open"
    resolved_at: AwareDatetime | None = None
    resolution: AlertResolution | None = None


ReconcileVerdict = Literal["PASS", "FAIL", "NO_DATA"]


class ReconcileRow(Model):
    """Một ngày giá gốc hoặc khối lượng của hai nguồn lệch nhau quá ngưỡng (FR-023).

    `close_rel_diff` và `volume_rel_diff` là độ lệch tương đối so với nguồn `a`.
    """

    day: date
    close_a: _NonNegative
    close_b: _NonNegative
    volume_a: _NonNegative
    volume_b: _NonNegative
    close_rel_diff: _NonNegative
    volume_rel_diff: _NonNegative


class ReconcileResult(Model):
    """Kết quả đối chiếu một mã giữa hai nguồn (`reconciliation_results`). Bất biến, chỉ-thêm.

    `only_a` và `only_b` là số ngày chỉ có ở một nguồn **trong khoảng cả hai nguồn cùng có dữ
    liệu**. `missing_rate` = (`only_a` + `only_b`) / `sessions`; `mismatch_rate` = số ngày lệch
    giá hoặc khối lượng / `compared`. `median_ratio` là trung vị của `close_a / close_b`, để lệch
    đơn vị (nghìn đồng, lô) lộ ra. `run_id` và `created_at` do bước lưu điền.
    """

    run_id: str | None = None
    symbol: str = Field(min_length=1)
    source_a: str = Field(min_length=1)
    source_b: str = Field(min_length=1)
    date_from: date | None = None
    date_to: date | None = None
    sessions: int = Field(ge=0)
    compared: int = Field(ge=0)
    only_a: int = Field(ge=0)
    only_b: int = Field(ge=0)
    close_mismatch: int = Field(ge=0)
    volume_mismatch: int = Field(ge=0)
    missing_rate: _NonNegative
    mismatch_rate: _NonNegative
    verdict: ReconcileVerdict
    median_ratio: _NonNegative | None = None
    worst: tuple[ReconcileRow, ...] = ()
    thresholds: dict[str, float]
    created_at: AwareDatetime | None = None
