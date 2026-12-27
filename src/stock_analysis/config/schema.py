"""Kiểu dữ liệu của cấu hình. Ý nghĩa từng khóa ở `contracts/config.md`.

Khóa lạ, thiếu khóa, sai kiểu hoặc ngoài miền giá trị đều bị từ chối. Giá trị mặc định nằm ở
`config/default.yaml`, không nằm ở đây, trừ các khóa không bắt buộc và tham số của ba phương
pháp có sẵn.
"""

import datetime as dt
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

from stock_analysis.core.errors import ConfigError, ConfigIssue


class FrozenModel(BaseModel):
    """Bất biến, cấm khóa lạ, không tự đổi kiểu."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, allow_inf_nan=False)


def _parse_time(value: Any) -> Any:
    if isinstance(value, str) and re.fullmatch(r"\d{2}:\d{2}", value):
        return dt.time.fromisoformat(value)
    if isinstance(value, dt.time):
        return value
    raise ValueError("phải có dạng “HH:MM” trong dấu nháy")


ClockTime = Annotated[
    dt.time,
    BeforeValidator(_parse_time),
    PlainSerializer(lambda value: value.strftime("%H:%M"), when_used="json"),
]
# Ghi ra JSON bằng dấu `/` trên mọi hệ điều hành, để mã phiên bản giống nhau.
ConfigPath = Annotated[
    Path, Field(strict=False), PlainSerializer(lambda value: value.as_posix(), when_used="json")
]
Name = Annotated[str, Field(min_length=1)]
Names = Annotated[tuple[Name, ...], Field(strict=False)]
PositiveInt = Annotated[int, Field(gt=0)]
NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveFloat = Annotated[float, Field(gt=0)]
NonNegativeFloat = Annotated[float, Field(ge=0)]
UnitScore = Annotated[float, Field(gt=0, le=1)]


def _require_unique(values: list[str], what: str) -> None:
    repeated = sorted({value for value in values if values.count(value) > 1})
    if repeated:
        raise ValueError(f"{what} bị trùng: {', '.join(repeated)}")


# --- universe, market_rules, storage, logging ------------------------------------------------


class SymbolConfig(FrozenModel):
    """Một mã trong danh mục theo dõi."""

    symbol: Annotated[str, Field(pattern=r"^[A-Z0-9]+$")]
    exchange: Name
    sector: Name
    name: str = ""
    is_vn30: bool = False
    suspended_from: dt.date | None = None


class UniverseConfig(FrozenModel):
    """Danh sách mã và chỉ số được theo dõi."""

    symbols: Annotated[tuple[SymbolConfig, ...], Field(strict=False, min_length=1)]
    indices: Names

    @field_validator("symbols")
    @classmethod
    def _unique_symbols(cls, value: tuple[SymbolConfig, ...]) -> tuple[SymbolConfig, ...]:
        _require_unique([item.symbol for item in value], "mã")
        return value


class ExchangeRule(FrozenModel):
    """Quy tắc của một sàn: biên độ giá và lô giao dịch."""

    price_band: Annotated[float, Field(gt=0, lt=1)]
    lot_size: PositiveInt


class MarketRulesConfig(FrozenModel):
    """Quy tắc thị trường: múi giờ, giờ mở cửa, giờ chốt dữ liệu và luật từng sàn."""

    timezone: str
    open_time: ClockTime
    data_cutoff_time: ClockTime
    exchanges: dict[str, ExchangeRule]
    calendar_file: ConfigPath

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"không có múi giờ “{value}”") from error
        return value


class StorageConfig(FrozenModel):
    """Nơi lưu cơ sở dữ liệu, kho file thô và kết quả backtest."""

    backend: Literal["sqlite"]
    db_path: ConfigPath
    raw_dir: ConfigPath
    artifacts_dir: ConfigPath


class LoggingConfig(FrozenModel):
    """Cấu hình nhật ký: mức, thư mục và cách xoay vòng file."""

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    dir: ConfigPath
    max_bytes: PositiveInt
    backup_count: NonNegativeInt


# --- data_source, corporate_actions, quality, analysis ---------------------------------------


class CsvColumns(FrozenModel):
    """Tên cột trong file CafeF cho từng trường."""

    symbol: Name
    date: Name
    open: Name
    high: Name
    low: Name
    close: Name
    volume: Name

    @model_validator(mode="after")
    def _unique_names(self) -> Self:
        _require_unique([str(value) for value in self.model_dump().values()], "tên cột")
        return self


class CsvFormat(FrozenModel):
    """Định dạng file CSV của CafeF: mã hóa, dấu phân cách, tên cột, đơn vị."""

    encoding: Name
    delimiter: Annotated[str, Field(min_length=1, max_length=1)]
    decimal: Annotated[str, Field(min_length=1, max_length=1)]
    date_format: Name
    price_multiplier: PositiveFloat
    columns: CsvColumns


class CsvCafefConfig(FrozenModel):
    """Cấu hình nguồn `csv_cafef`: tải tự động, địa chỉ, thử lại và định dạng."""

    auto_download: bool
    base_url: Name
    timeout_seconds: PositiveFloat
    max_attempts: PositiveInt
    on_bad_row: Literal["error", "skip"]
    format: CsvFormat


class ApiClientConfig(FrozenModel):
    """Giới hạn gọi API dùng chung cho mọi nguồn API (FR-020).

    Cấu hình riêng của từng nguồn (địa chỉ, v.v.) kế thừa lớp này. Khóa API không nằm ở đây:
    chỉ đến từ biến môi trường `SA_DATA_SOURCE__<ID>__API_KEY`.
    """

    requests_per_minute: PositiveInt = 30
    timeout_seconds: PositiveFloat = 15.0
    max_attempts: PositiveInt = 3
    backoff_base_seconds: PositiveFloat = 1.0


class ExtraDataConfig(FrozenModel):
    """Dữ liệu bổ sung (spec 003, US4), mặc định tắt. Không được tính vào `model_spec_version`.

    `source` là `id` của một nguồn có khai báo `extra_data()`. Mỗi phiên hỏi lại `lookback_days`
    ngày gần nhất.
    """

    enabled: bool = False
    source: Name | None = None
    lookback_days: PositiveInt = 30


class DataSourceConfig(FrozenModel):
    """Nguồn giá chính, nguồn dự phòng và cấu hình từng nguồn."""

    primary: Name
    fallback: Names
    # Số phiên gần nhất luôn được lấy lại từ nguồn API (FR-020). Không ảnh hưởng dự báo.
    refetch_sessions: PositiveInt = 5
    extra: ExtraDataConfig = ExtraDataConfig()
    csv_cafef: CsvCafefConfig

    @field_validator("fallback")
    @classmethod
    def _fallback_excludes_primary(
        cls, value: tuple[str, ...], info: ValidationInfo
    ) -> tuple[str, ...]:
        if info.data.get("primary") in value:
            raise ValueError("không được chứa nguồn chính (primary)")
        _require_unique(list(value), "nguồn dự phòng")
        return value


class CorporateActionsConfig(FrozenModel):
    """Cấu hình xử lý sự kiện doanh nghiệp: file nhập tay và việc tự suy ra."""

    file: ConfigPath
    infer_missing: bool
    inferred_min_change: PositiveFloat
    match_window_sessions: NonNegativeInt


class QualityGateConfig(FrozenModel):
    """Cổng chất lượng chặn phân tích (FR-024): xét `lookback_sessions` phiên cuối; chặn khi số
    lỗi mức `ERROR` vượt `max_error_issues` hoặc tỷ lệ phiên thiếu vượt `max_missing_rate`.
    Không nằm trong phần tính `model_spec_version`."""

    enabled: bool = True
    lookback_sessions: PositiveInt = 20
    max_error_issues: NonNegativeInt = 0
    max_missing_rate: Annotated[float, Field(ge=0, le=1)] = 0.10


class QualityConfig(FrozenModel):
    """Ngưỡng của các quy tắc kiểm tra chất lượng dữ liệu."""

    price_jump_tolerance: NonNegativeFloat
    max_zero_volume_streak: NonNegativeInt
    min_history_sessions: PositiveInt
    source_mismatch_threshold: PositiveFloat
    gate: QualityGateConfig = QualityGateConfig()


class ReconcileConfig(FrozenModel):
    """Đối chiếu giá gốc và khối lượng giữa hai nguồn (FR-023). Không ảnh hưởng dự báo."""

    enabled: bool = True
    window_sessions: PositiveInt = 20
    close_rel_tol: UnitScore = 0.005
    volume_rel_tol: UnitScore = 0.05
    max_mismatch_rate: UnitScore = 0.02
    max_missing_rate: UnitScore = 0.05


class AnalysisConfig(FrozenModel):
    """Cấu hình chung của bước phân tích."""

    history_start: dt.date


# --- indicators, analyzers, aggregator, labels -----------------------------------------------


class ComponentWeights(FrozenModel):
    """Trọng số năm thành phần của phương pháp xu hướng (F5.02)."""

    ma: NonNegativeFloat
    macd: NonNegativeFloat
    dmi: NonNegativeFloat
    ichimoku: NonNegativeFloat
    dow: NonNegativeFloat

    @model_validator(mode="after")
    def _positive_total(self) -> Self:
        if self.ma + self.macd + self.dmi + self.ichimoku + self.dow <= 0:
            raise ValueError("tổng trọng số phải lớn hơn 0")
        return self


class TrendParams(FrozenModel):
    """Tham số của phương pháp xu thế (`trend`)."""

    fast: PositiveInt = 20
    slow: PositiveInt = 50
    slope_sessions: PositiveInt = 5
    adx_trend: PositiveFloat = 25.0
    adx_flat: PositiveFloat = 20.0
    dead_zone: PositiveFloat = 0.2
    swing_window: PositiveInt = 5
    # Khung không có ở đây dùng trọng số bằng nhau.
    component_weights: dict[str, ComponentWeights] = Field(
        default_factory=lambda: {
            "h5": ComponentWeights(ma=1, macd=2, dmi=1, ichimoku=1, dow=1),
            "h20": ComponentWeights(ma=2, macd=1, dmi=1, ichimoku=1, dow=2),
        }
    )

    @model_validator(mode="after")
    def _adx_order(self) -> Self:
        if self.adx_flat >= self.adx_trend:
            raise ValueError("adx_flat phải nhỏ hơn adx_trend")
        return self


class MomentumParams(FrozenModel):
    """Tham số của phương pháp động lượng (`momentum`)."""

    rsi_low: Annotated[float, Field(gt=0, lt=50)] = 30.0
    rsi_high: Annotated[float, Field(gt=50, lt=100)] = 70.0
    stoch_low: NonNegativeFloat = 20.0
    stoch_high: NonNegativeFloat = 80.0
    cci_limit: PositiveFloat = 100.0
    adx_trend: PositiveFloat = 25.0
    swing_window: PositiveInt = 5
    divergence_window: PositiveInt = 60
    min_strength: UnitScore = 0.5
    overextension_penalty: Annotated[float, Field(ge=0, lt=1)] = 0.5
    divergence_confidence: UnitScore = 0.5

    @model_validator(mode="after")
    def _stochastic_order(self) -> Self:
        if self.stoch_low >= self.stoch_high:
            raise ValueError("stoch_low phải nhỏ hơn stoch_high")
        return self


class VolatilityBreakoutParams(FrozenModel):
    """Tham số của phương pháp biến động và phá vỡ (`volatility_breakout`)."""

    squeeze_percentile: Annotated[float, Field(gt=0, lt=1)] = 0.2
    squeeze_window: PositiveInt = 120
    squeeze_lookback: PositiveInt = 5
    breakout_atr_mult: PositiveFloat = 0.25
    swing_window: PositiveInt = 5
    min_strength: UnitScore = 0.5
    base_confidence: UnitScore = 0.5
    squeeze_confidence: UnitScore = 0.75

    @model_validator(mode="after")
    def _confidence_order(self) -> Self:
        if self.base_confidence > self.squeeze_confidence:
            raise ValueError("base_confidence không được lớn hơn squeeze_confidence")
        return self


class VolumeWyckoffParams(FrozenModel):
    """Tham số của phương pháp giá và khối lượng (`volume_wyckoff`)."""

    volume_avg_window: PositiveInt = 20
    spike_ratio: PositiveFloat = 2.0
    donchian_window: PositiveInt = 20
    range_adx_max: PositiveFloat = 20.0
    range_width_max: PositiveFloat = 0.10
    range_window: PositiveInt = 40
    flow_sessions: PositiveInt = 20
    swing_window: PositiveInt = 5
    divergence_window: PositiveInt = 60
    mfi_low: Annotated[float, Field(gt=0, lt=50)] = 20.0
    mfi_high: Annotated[float, Field(gt=50, lt=100)] = 80.0
    min_strength: UnitScore = 0.5
    base_confidence: UnitScore = 0.5
    spike_confidence: UnitScore = 0.75
    mfi_penalty: Annotated[float, Field(ge=0, lt=1)] = 0.5
    min_sessions: Annotated[int, Field(gt=0, le=250)] = 120


class PatternsParams(FrozenModel):
    """Tham số của phương pháp nến và mô hình giá (`patterns`)."""

    body_small: UnitScore = 0.3
    doji_body: UnitScore = 0.1
    shadow_long: PositiveFloat = 2.0
    shadow_short: UnitScore = 0.3
    context_sessions: PositiveInt = 10
    context_move: PositiveFloat = 0.03
    swing_window: PositiveInt = 5
    peak_tolerance: PositiveFloat = 0.03
    pattern_lookback: PositiveInt = 120
    strength: UnitScore = 0.6
    confidence: UnitScore = 0.5
    min_sessions: Annotated[int, Field(gt=0, le=250)] = 120

    @model_validator(mode="after")
    def _doji_is_smaller(self) -> Self:
        if self.doji_body > self.body_small:
            raise ValueError("doji_body không được lớn hơn body_small")
        return self


class QuantParams(FrozenModel):
    """Tham số của phương pháp thống kê định lượng (`quant`)."""

    hurst_window: Annotated[int, Field(ge=100)] = 120
    hurst_trend: Annotated[float, Field(gt=0.5, lt=1)] = 0.55
    hurst_revert: Annotated[float, Field(gt=0, lt=0.5)] = 0.45
    regression_window: Annotated[int, Field(ge=3)] = 60
    zscore_window: Annotated[int, Field(ge=2)] = 20
    z_entry: PositiveFloat = 2.0
    adf_window: Annotated[int, Field(ge=20)] = 120
    adf_lags: NonNegativeInt = 1
    vol_halflife: PositiveInt = 20
    vol_ratio_high: PositiveFloat = 1.5
    vol_penalty: UnitScore = 0.7
    base_confidence: UnitScore = 0.5
    benchmark: Name = "VNINDEX"
    rs_sessions: PositiveInt = 60
    min_sessions: Annotated[int, Field(gt=0, le=250)] = 250


class MlTrendParams(FrozenModel):
    """Tham số của phương pháp học máy (`ml_trend`), gồm cả tham số huấn luyện (spec 003, US2).

    Phần hiệu chỉnh dùng `calibration_sessions` phiên cuối. Mô hình có Brier kém hơn việc đoán theo
    tần suất quá `max_brier_excess` thì không được dùng. Chênh lệch giữa xác suất tăng và giảm dưới
    `min_edge` thì không nghiêng về hướng nào.
    """

    l2: PositiveFloat = 0.01
    max_iterations: PositiveInt = 50
    calibration_sessions: Annotated[int, Field(ge=20)] = 250
    min_train_sessions: Annotated[int, Field(ge=20)] = 500
    min_class_samples: PositiveInt = 30
    max_brier_excess: NonNegativeFloat = 0.005
    min_edge: Annotated[float, Field(ge=0, lt=1)] = 0.05
    top_features: Annotated[int, Field(ge=1, le=10)] = 3
    min_sessions: Annotated[int, Field(ge=61, le=250)] = 120


class MarketContextParams(FrozenModel):
    """Tham số của phương pháp bối cảnh thị trường (`market_context`). Giá trị khởi điểm.

    Chỉ số: giá đóng cửa lệch trung bình `trend_sessions` phiên quá `trend_band`. Độ rộng: tỷ lệ mã
    tăng trung bình `breadth_sessions` phiên lệch 0,5 quá `breadth_edge`; phiên có dưới
    `min_breadth_symbols` mã thì bỏ. Khối ngoại: giá trị ròng tích lũy `flow_sessions` phiên trên
    giá trị giao dịch quá `flow_ratio`. Dữ liệu phủ dưới `min_coverage` số phiên thì bỏ thành phần
    đó.
    """

    trend_sessions: Annotated[int, Field(ge=5)] = 50
    trend_band: Annotated[float, Field(gt=0, lt=1)] = 0.02
    breadth_sessions: PositiveInt = 5
    breadth_edge: Annotated[float, Field(gt=0, lt=0.5)] = 0.05
    min_breadth_symbols: Annotated[int, Field(ge=50)] = 100
    flow_sessions: PositiveInt = 20
    flow_ratio: PositiveFloat = 0.02
    min_coverage: UnitScore = 0.8
    min_score: UnitScore = 0.5
    base_confidence: UnitScore = 0.5
    min_sessions: Annotated[int, Field(gt=0, le=250)] = 60


class FundamentalParams(FrozenModel):
    """Tham số của phương pháp cơ bản (`fundamental`), chỉ cho h20. Giá trị khởi điểm.

    Cần `min_quarters` quý liền nhau, quý mới nhất công bố không quá `max_report_age_days` ngày.
    Định giá là thứ hạng của hôm nay trong `valuation_sessions` phiên gần nhất của chính mã.
    """

    min_quarters: Annotated[int, Field(ge=8)] = 8
    max_report_age_days: PositiveInt = 200
    valuation_sessions: PositiveInt = 750
    min_valuation_sessions: PositiveInt = 250
    cheap_rank: Annotated[float, Field(gt=0, lt=0.5)] = 0.25
    expensive_rank: Annotated[float, Field(gt=0.5, lt=1)] = 0.75
    growth_edge: PositiveFloat = 0.10
    roe_low: float = 0.08
    roe_high: float = 0.15
    min_score: UnitScore = 0.5
    base_confidence: UnitScore = 0.5
    min_sessions: Annotated[int, Field(gt=0, le=250)] = 250

    @model_validator(mode="after")
    def _roe_order(self) -> Self:
        if self.roe_low >= self.roe_high:
            raise ValueError("roe_low phải nhỏ hơn roe_high")
        return self


# Plugin ngoài tự kiểm tra `params` của mình khi được khởi tạo.
BUILTIN_ANALYZER_PARAMS: Mapping[str, type[FrozenModel]] = {
    "market_context": MarketContextParams,
    "fundamental": FundamentalParams,
    "ml_trend": MlTrendParams,
    "trend": TrendParams,
    "momentum": MomentumParams,
    "volatility_breakout": VolatilityBreakoutParams,
    "volume_wyckoff": VolumeWyckoffParams,
    "patterns": PatternsParams,
    "quant": QuantParams,
}


class AnalyzerConfig(FrozenModel):
    """Khai báo một phương pháp phân tích: `id`, bật tắt, trọng số, tham số."""

    id: Name
    enabled: bool
    weight: NonNegativeFloat
    params: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _fill_builtin_params(cls, data: Any) -> Any:
        """Kiểm tra và điền mặc định, để ghi rõ hay bỏ trống cho cùng một mô hình."""
        if not isinstance(data, dict):
            return data
        model = BUILTIN_ANALYZER_PARAMS.get(str(data.get("id")))
        if model is None:
            return data
        try:
            params = model.model_validate(data.get("params", {}))
        except ValidationError as error:
            # Giữ đường dẫn khóa chi tiết của tham số.
            raise ValidationError.from_exception_data(
                cls.__name__,
                [
                    {
                        "type": "value_error",
                        "loc": ("params", *detail["loc"]),
                        "input": detail["input"],
                        "ctx": {"error": ValueError(detail["msg"])},
                    }
                    for detail in error.errors()
                ],
            ) from error
        return {**data, "params": params.model_dump()}


class AggregatorConfig(FrozenModel):
    """Cấu hình cách tổng hợp tín hiệu thành dự báo."""

    id: Name
    params: dict[str, Any]
    min_signals: PositiveInt
    p_min: Annotated[float, Field(gt=1 / 3, le=1)]
    agreement_min: Annotated[float, Field(ge=0, le=1)]
    key_level_merge_pct: NonNegativeFloat
    max_key_levels: PositiveInt


class LabelsConfig(FrozenModel):
    """Cách gán nhãn tăng, giảm, đi ngang cho từng khung dự báo."""

    horizons: Annotated[dict[str, PositiveInt], Field(min_length=1)]
    method: Literal["atr", "fixed"]
    k: PositiveFloat
    fixed_pct: dict[str, PositiveFloat]

    @model_validator(mode="after")
    def _fixed_needs_every_horizon(self) -> Self:
        missing = sorted(set(self.horizons) - set(self.fixed_pct))
        if self.method == "fixed" and missing:
            raise ValueError(f"method “fixed” cần fixed_pct cho khung: {', '.join(missing)}")
        return self


# --- backtest, schedule ----------------------------------------------------------------------


class TestWindowsConfig(FrozenModel):
    """Các cửa sổ kiểm tra của backtest, gồm phần dữ liệu bị khóa."""

    first: dt.date
    last: dt.date
    length_months: PositiveInt
    locked_from: dt.date

    @model_validator(mode="after")
    def _locked_from_starts_a_window(self) -> Self:
        if self.first > self.last:
            raise ValueError("first phải không sau last")
        months = (self.locked_from.year - self.first.year) * 12 + (
            self.locked_from.month - self.first.month
        )
        is_start = (
            self.first <= self.locked_from <= self.last
            and self.locked_from.day == self.first.day
            and months % self.length_months == 0
        )
        if not is_start:
            raise ValueError(f"locked_from {self.locked_from} không phải ngày đầu của cửa sổ nào")
        return self


class BootstrapConfig(FrozenModel):
    """Tham số block bootstrap để tính khoảng tin cậy."""

    samples: PositiveInt
    block_multiple: PositiveInt
    confidence: Annotated[float, Field(gt=0, lt=1)]


class BacktestConfig(FrozenModel):
    """Cấu hình backtest: cửa sổ, huấn luyện, baseline và bootstrap."""

    test_windows: TestWindowsConfig
    window: Literal["expanding"]
    min_train_sessions: PositiveInt
    refit_every: PositiveInt
    embargo: Literal["auto"] | NonNegativeInt
    random_baseline_draws: PositiveInt
    bootstrap: BootstrapConfig
    workers: Literal["auto"] | PositiveInt
    seed: int


class EvaluationConfig(FrozenModel):
    """Chấm điểm hằng ngày. `revision_tolerance` là mức lệch (tỉ lệ) của `close` thô ngày dự
    báo so với `ref_close` đã lưu; vượt mức này thì nguồn đã sửa dữ liệu quá khứ."""

    revision_tolerance: Annotated[float, Field(ge=0)] = 0.005


class CalibrationConfig(FrozenModel):
    """Hiệu chỉnh xác suất: nhiệt độ, độ lệch từng lớp. Dưới `min_samples` thì không hiệu chỉnh."""

    method: Literal["bias_temperature"] = "bias_temperature"
    min_samples: PositiveInt = 500


class LearningConfig(FrozenModel):
    """Tự học trọng số và bộ hiệu chỉnh (FR-031 đến FR-035). Các số là giá trị khởi điểm.

    Khi `enabled`, mục này nằm trong `model_spec_version`, trừ `approval_reminder_sessions`.
    `shrinkage` bằng 0 là giữ trọng số học, 1 là trọng số đều.
    """

    enabled: bool = False
    refit_every: PositiveInt = 20
    auto_apply: bool = False
    approval_reminder_sessions: PositiveInt = 5
    min_samples: PositiveInt = 250
    min_effective_samples: PositiveInt = 30
    shrinkage: Annotated[float, Field(ge=0, le=1)] = 0.5
    weight_bounds: Annotated[tuple[float, float], Field(strict=False)] = (0.02, 0.6)
    max_weight_delta: UnitScore = 0.10
    noninferiority_window: PositiveInt = 60
    noninferiority_margin: NonNegativeFloat = 0.005
    calibration: CalibrationConfig = CalibrationConfig()

    @field_validator("weight_bounds")
    @classmethod
    def _increasing_bounds(cls, value: tuple[float, float]) -> tuple[float, float]:
        low, high = value
        if not 0 <= low < high <= 1:
            raise ValueError("phải có dạng [thấp, cao] với 0 ≤ thấp < cao ≤ 1")
        return value


class DriftConfig(FrozenModel):
    """Kiểm drift mỗi phiên (FR-036): so `window` phiên gần nhất với phân phối tham chiếu; ngưỡng là
    phân vị `quantile` trên dữ liệu phát triển; báo khi vượt `consecutive_sessions` phiên liên tiếp.
    `revision_lookback` là số phiên gần nhất được xét việc nguồn sửa giá."""

    window: PositiveInt = 60
    quantile: Annotated[float, Field(gt=0, lt=1)] = 0.99
    consecutive_sessions: PositiveInt = 5
    revision_lookback: PositiveInt = 5


class SafeModeConfig(FrozenModel):
    """Safe mode (FR-037). Chỉ có tác dụng khi `learning.enabled`."""

    enabled: bool = True
    fallback: Literal["previous_state", "equal_weights"] = "previous_state"


class SequentialConfig(FrozenModel):
    """Cảnh báo suy giảm bằng CUSUM (spec 003, FR-018).

    `arl0_sessions` là số phiên trung bình giữa hai báo động giả của **cả hệ thống**, tính chung mọi
    khung. `trigger_safe_mode` chỉ có tác dụng khi safe mode có tác dụng, tức khi bật tự học.
    """

    enabled: bool = True
    arl0_sessions: PositiveInt = 500
    trigger_safe_mode: bool = False


class MonitoringConfig(FrozenModel):
    """Ngưỡng của bước `monitor` (FR-011) và của scorecard (FR-019).

    `disk_percent_max` là phần trăm đĩa chứa `data/` đã dùng; `data_stale_sessions` là số phiên
    dữ liệu được phép cũ hơn phiên đích. `scorecard_windows` là số phiên có kết quả của từng cửa
    sổ (ngoài cửa sổ lũy kế); `scorecard_band` là hai phân vị của dải kỳ vọng; dưới
    `min_effective_samples` mẫu hiệu dụng thì ghi “chưa đủ mẫu”."""

    disk_percent_max: Annotated[float, Field(gt=0, le=100)] = 80
    data_stale_sessions: NonNegativeInt = 1
    scorecard_windows: Annotated[tuple[PositiveInt, ...], Field(strict=False, min_length=1)] = (
        60,
        120,
        250,
    )
    scorecard_band: Annotated[tuple[float, float], Field(strict=False)] = (0.05, 0.95)
    min_effective_samples: PositiveInt = 30
    drift: DriftConfig = DriftConfig()
    safe_mode: SafeModeConfig = SafeModeConfig()
    sequential: SequentialConfig = SequentialConfig()

    @field_validator("scorecard_band")
    @classmethod
    def _band_is_an_increasing_pair_inside_zero_and_one(
        cls, value: tuple[float, float]
    ) -> tuple[float, float]:
        low, high = value
        if not 0 < low < high < 1:
            raise ValueError("phải có dạng [thấp, cao] với 0 < thấp < cao < 1")
        return value


class ChannelConfig(FrozenModel):
    """Một kênh gửi. Token, mật khẩu và địa chỉ chỉ nằm ở biến môi trường, không nằm ở đây."""

    enabled: bool = False


class PushConfig(FrozenModel):
    """Thông báo đẩy (spec 003, FR-019). Một kênh chỉ gửi khi cả `enabled` chung và của kênh đều
    bật. `min_severity` là mức cảnh báo tối thiểu được gửi."""

    enabled: bool = False
    min_severity: Literal["info", "warn", "alert"] = "alert"
    telegram: ChannelConfig = ChannelConfig()
    email: ChannelConfig = ChannelConfig()


class AlertingConfig(FrozenModel):
    """Cách báo cảnh báo cho người vận hành."""

    push: PushConfig = PushConfig()


class ExplanationConfig(FrozenModel):
    """Giải thích bằng câu văn (FR-012): tối đa bao nhiêu lý do cùng hướng với nhãn và bao nhiêu
    lý do ngược hướng được nêu. Chỉ đổi cách viết, không đổi dự báo."""

    max_same_direction: NonNegativeInt = 3
    max_opposing: NonNegativeInt = 2


class DashboardConfig(FrozenModel):
    """Dashboard chỉ đọc (FR-015): hạn phiên, cờ `Secure` của cookie, giới hạn đăng nhập sai và
    cỡ trang của API.

    Mật khẩu, bản băm, khóa ký và khóa API **không** nằm ở đây: chúng chỉ nằm trong biến môi
    trường của máy chủ (`DASHBOARD_PASSWORD_HASH`, `DASHBOARD_SESSION_SECRET`, `API_KEY_HASH`).
    """

    session_hours: PositiveInt = 12
    cookie_secure: bool = True
    login_max_attempts: PositiveInt = 5
    login_window_minutes: PositiveInt = 10
    page_size: PositiveInt = 50


class DeliveryConfig(FrozenModel):
    """Cách trao kết quả cho người dùng. `language` là ngôn ngữ mặc định của lệnh và dashboard."""

    language: Literal["vi", "en"] = "vi"
    dashboard: DashboardConfig = DashboardConfig()


class BackupConfig(FrozenModel):
    """Sao lưu ra ngoài máy chủ (FR-010). Địa chỉ kho và mật khẩu kho **không** nằm ở đây, chỉ
    nằm trong biến môi trường `RESTIC_REPOSITORY`, `RESTIC_PASSWORD` của máy chủ.

    `every_hours`: khoảng cách giữa hai lần sao lưu; `max_age_hours`: quá tuổi này mà chưa có bản
    mới thì `monitor` báo `backup_failed`. `keep_*`: số bản giữ theo ngày, tuần, tháng.
    """

    enabled: bool = False
    every_hours: PositiveInt = 24
    max_age_hours: PositiveInt = 36
    keep_daily: PositiveInt = 7
    keep_weekly: PositiveInt = 4
    keep_monthly: PositiveInt = 6

    @field_validator("max_age_hours")
    @classmethod
    def _not_shorter_than_the_interval(cls, value: int, info: ValidationInfo) -> int:
        every = info.data.get("every_hours")
        if every is not None and value < every:
            raise ValueError(f"không được nhỏ hơn every_hours ({every})")
        return value


class ScheduleConfig(FrozenModel):
    """Cấu hình chạy tự động: ngày bắt đầu, giờ chạy, thử lại, đánh thức máy."""

    active_from: dt.date | None
    first_run_time: ClockTime
    retry_minutes: PositiveInt
    wake_to_run: bool


class SignificanceConfig(FrozenModel):
    """Kiểm định ý nghĩa thống kê (FR-028), dùng cho ablation và thống kê mô hình nến.

    `alpha` là mức sai toàn nhóm sau hiệu chỉnh; `correction` là cách hiệu chỉnh; dưới
    `min_occurrences` lần xuất hiện thì ghi “chưa đủ mẫu” và không đưa vào kiểm định;
    `permutations` là số lần hoán vị khối. Các giá trị được chụp khi đăng ký thí nghiệm.
    """

    alpha: Annotated[float, Field(gt=0, lt=1)] = 0.05
    correction: Literal["holm"] = "holm"
    min_occurrences: PositiveInt = 30
    permutations: PositiveInt = 2000


class SensitivityConfig(FrozenModel):
    """Ngưỡng cảnh báo của lưới độ nhạy (FR-029). Giá trị khởi điểm, chưa hiệu chỉnh.

    `oos_windows` là số cửa sổ cuối coi là ngoài mẫu; `max_is_oos_gap` là mức trong mẫu được hơn
    ngoài mẫu; `stable_band` là độ lệch quanh điểm tốt nhất còn coi là tương đương;
    `min_stable_share` là tỷ lệ điểm tương đương tối thiểu; `max_param_ratio` là số tham số trên
    số mẫu tối đa.
    """

    oos_windows: PositiveInt = 2
    max_is_oos_gap: NonNegativeFloat = 0.05
    stable_band: NonNegativeFloat = 0.01
    min_stable_share: Annotated[float, Field(ge=0, le=1)] = 0.25
    max_param_ratio: PositiveFloat = 0.01


class ChampionChallengerConfig(FrozenModel):
    """Chạy shadow và promotion (spec 003). Không ảnh hưởng dự báo.

    `min_shadow_sessions` là số phiên đã chấm tối thiểu của mỗi khung. `non_inferiority_margin` là
    δ, mức Brier được phép kém hơn champion. Cả hai được chụp khi đăng ký thí nghiệm.
    """

    max_challengers: NonNegativeInt = 3
    min_shadow_sessions: PositiveInt = 60
    non_inferiority_margin: NonNegativeFloat = 0.0


# --- simulation (spec 004) ---------------------------------------------------------------------

# Biến thể và mức chi phí duy nhất được dùng để quyết định (FR-016).
MAIN_VARIANT = "main"
MAIN_COST = "mid"


class SimulationRules(FrozenModel):
    """Khung dự báo được dùng, và số phiên giữ tối đa kể từ dự báo tăng gần nhất."""

    horizon: Name = "h5"
    hold_sessions: PositiveInt = 5


class LiquidityConfig(FrozenModel):
    """Mỗi lệnh tối đa `share` của giá trị giao dịch bình quân `sessions` phiên."""

    share: UnitScore = 0.05
    sessions: PositiveInt = 20


class SimulationRiskConfig(FrozenModel):
    """Cắt lỗ theo ATR và tỷ trọng tối đa. `take_profit_atr` trống là không chốt lời."""

    stop_atr: PositiveFloat = 2.0
    atr_sessions: PositiveInt = 14
    take_profit_atr: PositiveFloat | None = None
    max_symbol_weight: UnitScore = 0.2
    max_sector_weight: UnitScore = 0.4


class SimulationFilterConfig(FrozenModel):
    """Bộ lọc xu hướng chỉ số và độ rộng thị trường; chỉ chặn lệnh mua."""

    index: Name = "VNINDEX"
    index_sessions: PositiveInt = 50
    breadth_sessions: PositiveInt = 5
    breadth_min: UnitScore = 0.5


class VariantConfig(FrozenModel):
    """Một bộ quy tắc mua bán được đếm là một biến thể."""

    name: Name
    risk: bool
    index_filter: bool
    breadth_filter: bool


class CostLevel(FrozenModel):
    """Phí và trượt giá mỗi chiều. Thuế bán nằm ở bảng quy tắc theo ngày."""

    name: Name
    fee: Annotated[float, Field(ge=0, lt=1)]
    slippage: Annotated[float, Field(ge=0, lt=1)]


class SimulationConfig(FrozenModel):
    """Mô phỏng chiến lược (spec 004, US2). Không ảnh hưởng dự báo.

    Mọi khóa trừ `trading_rules_file` được chụp lại khi đăng ký thí nghiệm.
    """

    capital: PositiveFloat = 1_000_000_000
    target_weight: Literal["equal"] | UnitScore = "equal"
    # Trường của dự báo mà quy tắc đọc. Điểm tin cậy chưa hiệu chỉnh bị từ chối lúc chạy (FR-018).
    signal_fields: Annotated[tuple[Name, ...], Field(strict=False, min_length=1)] = ("label",)
    rules: SimulationRules = SimulationRules()
    liquidity: LiquidityConfig = LiquidityConfig()
    risk: SimulationRiskConfig = SimulationRiskConfig()
    filters: SimulationFilterConfig = SimulationFilterConfig()
    variants: Annotated[tuple[VariantConfig, ...], Field(strict=False)] = (
        VariantConfig(name=MAIN_VARIANT, risk=True, index_filter=False, breadth_filter=False),
        VariantConfig(name="no_risk", risk=False, index_filter=False, breadth_filter=False),
        VariantConfig(name="index_filter", risk=True, index_filter=True, breadth_filter=False),
        VariantConfig(
            name="index_breadth_filter", risk=True, index_filter=True, breadth_filter=True
        ),
    )
    costs: Annotated[tuple[CostLevel, ...], Field(strict=False, min_length=3)] = (
        CostLevel(name="low", fee=0.001, slippage=0.0005),
        CostLevel(name=MAIN_COST, fee=0.0015, slippage=0.001),
        CostLevel(name="high", fee=0.0025, slippage=0.002),
    )
    trading_rules_file: ConfigPath = Path("config/trading_rules_vn.yaml")

    @field_validator("variants")
    @classmethod
    def _main_variant_is_the_registered_one(
        cls, value: tuple[VariantConfig, ...]
    ) -> tuple[VariantConfig, ...]:
        _require_unique([item.name for item in value], "tên biến thể")
        main = next((item for item in value if item.name == MAIN_VARIANT), None)
        if main is None:
            raise ValueError(f"thiếu biến thể “{MAIN_VARIANT}”")
        if not main.risk or main.index_filter or main.breadth_filter:
            raise ValueError(f"“{MAIN_VARIANT}” phải có quản trị rủi ro và không có bộ lọc")
        return value

    @field_validator("costs")
    @classmethod
    def _has_the_main_cost(cls, value: tuple[CostLevel, ...]) -> tuple[CostLevel, ...]:
        _require_unique([item.name for item in value], "tên mức chi phí")
        if MAIN_COST not in {item.name for item in value}:
            raise ValueError(f"thiếu mức chi phí “{MAIN_COST}”")
        return value


class AppConfig(FrozenModel):
    """Toàn bộ cấu hình sau khi hợp nhất."""

    universe: UniverseConfig
    market_rules: MarketRulesConfig
    data_source: DataSourceConfig
    storage: StorageConfig
    corporate_actions: CorporateActionsConfig
    quality: QualityConfig
    reconcile: ReconcileConfig = ReconcileConfig()
    analysis: AnalysisConfig
    indicators: dict[str, dict[str, Any]]
    analyzers: Annotated[tuple[AnalyzerConfig, ...], Field(strict=False)]
    aggregator: AggregatorConfig
    labels: LabelsConfig
    backtest: BacktestConfig
    # Có mặc định để file cấu hình cũ (và hợp đồng phase 1) vẫn hợp lệ.
    evaluation: EvaluationConfig = EvaluationConfig()
    learning: LearningConfig = LearningConfig()
    monitoring: MonitoringConfig = MonitoringConfig()
    alerting: AlertingConfig = AlertingConfig()
    explanation: ExplanationConfig = ExplanationConfig()
    delivery: DeliveryConfig = DeliveryConfig()
    backup: BackupConfig = BackupConfig()
    significance: SignificanceConfig = SignificanceConfig()
    sensitivity: SensitivityConfig = SensitivityConfig()
    champion_challenger: ChampionChallengerConfig = ChampionChallengerConfig()
    simulation: SimulationConfig = SimulationConfig()
    schedule: ScheduleConfig
    logging: LoggingConfig

    @field_validator("analyzers")
    @classmethod
    def _unique_analyzers(cls, value: tuple[AnalyzerConfig, ...]) -> tuple[AnalyzerConfig, ...]:
        _require_unique([item.id for item in value], "id phương pháp")
        return value


def parse_config(data: Mapping[str, Any]) -> AppConfig:
    """Kiểm tra dữ liệu đã hợp nhất. Sai thì báo `ConfigError` kèm đường dẫn khóa và lý do."""
    try:
        return AppConfig.model_validate(dict(data))
    except ValidationError as error:
        issues = [
            ConfigIssue(
                path=".".join(str(part) for part in detail["loc"]),
                reason=detail["msg"],
            )
            for detail in error.errors()
        ]
        raise ConfigError("Cấu hình không hợp lệ:", issues) from error
