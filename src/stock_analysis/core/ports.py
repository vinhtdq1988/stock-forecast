"""Giao diện mà lõi cần ở bên ngoài. Adapter cài đặt chúng; lõi không biết adapter nào."""

from collections.abc import Collection, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol

import pandas as pd
from pydantic import BaseModel

from stock_analysis.core.bar_merge import BarChanges, UpsertCount
from stock_analysis.core.challenger import Challenger, ChallengerEvent, Promotion
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.extra_data import ExtraBatch, ExtraData
from stock_analysis.core.learned import (
    DriftReference,
    LearnedParams,
    LearnedState,
    MonitorEvent,
    MonitorEventKind,
    SafeModeEvent,
    StateEvent,
)
from stock_analysis.core.models import (
    ActionBatch,
    AdjustmentMismatch,
    Alert,
    AlertKind,
    BacktestRun,
    BarBatch,
    BaselineOutcome,
    Combination,
    ConfigVersion,
    CorporateAction,
    DataRequirements,
    Dataset,
    Experiment,
    FetchResult,
    Forecast,
    ForecastExplanation,
    ForecastOutcome,
    ForecastRole,
    HoldoutUsage,
    Instrument,
    Language,
    Origin,
    OutcomeBatch,
    QualityIssue,
    RawFile,
    RawFileSet,
    ReconcileResult,
    Regime,
    RunRecord,
    RunStatus,
    ScorecardSnapshot,
    ScoredForecast,
    Signal,
    SignalOutcome,
    SimulationRun,
)
from stock_analysis.core.notification import (
    NotificationKey,
    NotificationRecord,
    NotificationStatus,
)
from stock_analysis.core.regime import RegimeParams


class Clock(Protocol):
    """Cho biết “bây giờ”. Lõi không gọi trực tiếp giờ hệ thống."""

    def now(self) -> datetime:
        """Thời điểm hiện tại, có múi giờ."""
        ...


class RunRepository(Protocol):
    """Nhật ký chạy và phiên bản cấu hình."""

    def save_run(self, record: RunRecord) -> None:
        """Thêm mới, hoặc cập nhật dòng có cùng `(run_id, step, symbol)`."""
        ...

    def get_run(self, run_id: str, step: str, symbol: str) -> RunRecord | None: ...

    def list_runs(
        self,
        *,
        run_id: str | None = None,
        step: str | None = None,
        symbol: str | None = None,
        status: RunStatus | None = None,
    ) -> Sequence[RunRecord]:
        """Các dòng khớp điều kiện, cũ nhất trước."""
        ...

    def save_config_version(self, version: ConfigVersion) -> bool:
        """Lưu nếu `config_version` chưa có. Trả đúng khi vừa thêm."""
        ...

    def get_config_version(self, config_version: str) -> ConfigVersion | None: ...


class MarketDataSource(Protocol):
    """Nguồn giá. Lấy file (`fetch`, `add_file`) tách khỏi đọc, để dựng lại không cần mạng."""

    id: str

    def fetch(self, session: date) -> FetchResult:
        """Đưa file mới của phiên vào kho thô, hoặc báo chưa có."""
        ...

    def add_file(self, path: Path, *, store: bool = True) -> RawFile:
        """Nhận một file nạp tay. `store=False` chỉ kiểm tra, không chép vào kho thô."""
        ...

    def read_bars(self, files: RawFileSet, symbols: Sequence[str]) -> BarBatch: ...

    def read_adjusted_bars(self, files: RawFileSet, symbols: Sequence[str]) -> BarBatch: ...

    def read_index_bars(self, files: RawFileSet, codes: Sequence[str]) -> BarBatch: ...


class RawStore(Protocol):
    """Kho file gốc: không bao giờ ghi đè, kiểm mã băm mỗi lần đọc."""

    def add(
        self,
        *,
        source: str,
        dataset: Dataset,
        file_date: date,
        file_name: str,
        content: bytes,
        fetched_at: datetime,
        origin: Origin,
        last_modified: str | None = None,
    ) -> RawFile:
        """Lưu file; nội dung đã có thì trả lại bản cũ."""
        ...

    def describe(
        self,
        path: Path,
        *,
        source: str,
        dataset: Dataset,
        file_date: date,
        fetched_at: datetime,
    ) -> RawFile:
        """Thông tin của một file bên ngoài kho, không lưu gì."""
        ...

    def read(self, file: RawFile) -> bytes: ...

    def list(self, *, source: str | None = None, dataset: Dataset | None = None) -> list[RawFile]:
        """Các file đã lưu, theo thời điểm tải."""
        ...

    def earliest_covering(self, source: str, dataset: Dataset, session: date) -> RawFile | None:
        """File sớm nhất (theo ngày trên tên) có ngày cuối từ `session` trở đi."""
        ...

    def latest_covering(self, source: str, dataset: Dataset, session: date) -> RawFile | None: ...


class BarRepository(Protocol):
    """Danh sách mã, file gốc đã nạp và các bảng giá."""

    def save_instruments(self, instruments: Sequence[Instrument]) -> None: ...

    def load_instruments(self) -> list[Instrument]: ...

    def save_raw_file(self, file: RawFile) -> None:
        """Ghi nhận file gốc; file đã có thì giữ nguyên."""
        ...

    def load_raw_files(self) -> list[RawFile]: ...

    def load_bars(self, symbol: str) -> pd.DataFrame:
        """Giá gốc theo schema chuẩn kèm `file_id`, xếp theo ngày."""
        ...

    def save_symbol_prices(
        self, symbol: str, changes: BarChanges, adjusted: pd.DataFrame | None
    ) -> None:
        """Ghi giá gốc và giá điều chỉnh của nguồn cho một mã, trong một transaction."""
        ...

    def load_bar_history(self, symbol: str) -> pd.DataFrame: ...

    def load_source_adjusted(self, symbol: str, source: str) -> pd.DataFrame: ...

    def save_index_bars(self, code: str, bars: pd.DataFrame) -> UpsertCount: ...

    def load_index_bars(self, code: str) -> pd.DataFrame: ...


class IngestRepository(RunRepository, BarRepository, Protocol):
    """Những gì bước nạp và dựng lại dữ liệu cần: bảng giá và nhật ký chạy."""


class CorporateActionSource(Protocol):
    """Nguồn sự kiện doanh nghiệp: nhập tay, hoặc suy ra từ giá điều chỉnh của nguồn giá."""

    id: str

    def load(self, symbols: Sequence[str]) -> ActionBatch:
        """Sự kiện của các mã được hỏi. Mục hỏng được trả riêng, không làm dừng."""
        ...


class ActionRepository(Protocol):
    """Sự kiện doanh nghiệp, giá tự điều chỉnh và chỗ lệch so với nguồn."""

    def save_symbol_actions(
        self,
        symbol: str,
        actions: Sequence[CorporateAction],
        derived: BarChanges | None = None,
    ) -> None:
        """Thay toàn bộ sự kiện của mã và ghi phiên quy đổi, trong một transaction."""
        ...

    def load_actions(self, symbol: str) -> list[CorporateAction]: ...

    def save_symbol_adjustment(
        self,
        symbol: str,
        adjusted: pd.DataFrame,
        mismatches: Sequence[AdjustmentMismatch],
    ) -> None:
        """Thay giá điều chỉnh và chỗ lệch của mã, trong một transaction."""
        ...

    def load_adjusted_bars(self, symbol: str) -> pd.DataFrame: ...

    def load_mismatches(self, symbol: str) -> list[AdjustmentMismatch]: ...


class QualityRepository(Protocol):
    """Vấn đề chất lượng dữ liệu, mỗi lần chạy một bộ riêng."""

    def save_issues(self, issues: Sequence[QualityIssue]) -> None:
        """Lưu; `(run_id, symbol, date, rule)` đã có thì giữ dòng đầu."""
        ...

    def load_issues(
        self, *, run_id: str | None = None, symbol: str | None = None
    ) -> list[QualityIssue]: ...


class ActionsRepository(IngestRepository, ActionRepository, Protocol):
    """Những gì bước xử lý sự kiện và điều chỉnh giá cần."""


class QualityRunRepository(ActionsRepository, QualityRepository, Protocol):
    """Những gì bước kiểm tra chất lượng cần."""


class Analyzer(Protocol):
    """Phương pháp phân tích: hàm thuần của `AnalysisContext`."""

    id: str
    version: str
    # Model tham số, dùng khi tạo plugin.
    Params: type[BaseModel]
    requires: DataRequirements

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        """Tối đa một tín hiệu cho mỗi khung. Vùng giá đặt trong `metadata["key_levels"]`."""
        ...


class Aggregator(Protocol):
    """Cách tổng hợp tín hiệu. Nhãn, đồng thuận và đóng góp do khung chung tính.

    Cách tổng hợp cần chế độ thị trường hoặc tham số đã học thì cài thêm `ExtrasAggregator`.
    """

    id: str
    version: str
    Params: type[BaseModel]

    def combine(self, signals: Sequence[Signal], weights: Mapping[str, float]) -> Combination:
        """`weights` là trọng số trong cấu hình, theo `id` phương pháp."""
        ...


@dataclass(frozen=True)
class AggregatorExtras:
    """Ngữ cảnh cho cách tổng hợp khai báo `needs_extras`: chế độ thị trường của ngày dự báo và tham
    số đã học của khung đó. Phần nào chưa có thì trống."""

    regime: Regime | None = None
    params: LearnedParams | None = None


class ExtrasAggregator(Protocol):
    """Cách tổng hợp cần ngữ cảnh (spec 003, US3). `needs_extras` phải là `True`.

    `regime_params` là cách nhận diện chế độ của cách tổng hợp này.
    """

    id: str
    version: str
    Params: type[BaseModel]
    needs_extras: bool
    regime_params: RegimeParams

    def combine(
        self,
        signals: Sequence[Signal],
        weights: Mapping[str, float],
        extras: AggregatorExtras | None = None,
    ) -> Combination: ...

    def weights_for(
        self, weights: Mapping[str, float], extras: AggregatorExtras
    ) -> Mapping[str, float]:
        """Trọng số thật sự dùng, để ghi vào phần đóng góp của dự báo."""
        ...

    def missing(self, extras: AggregatorExtras) -> str | None:
        """Lý do chưa tổng hợp được, ví dụ chưa có mô hình được duyệt; dùng được thì `None`."""
        ...

    def before_learning(self) -> Aggregator:
        """Cách tổng hợp dùng trong backtest khi chưa học được gì."""
        ...


class ForecastRepository(Protocol):
    """Tín hiệu và dự báo. Chỉ thêm: không có hàm sửa hoặc xóa."""

    def save_forecasts(
        self,
        run_id: str,
        signals: Sequence[Signal],
        forecasts: Sequence[Forecast],
        explanations: Sequence[ForecastExplanation] = (),
    ) -> None:
        """Lưu một lần chạy trong một transaction; lỗi thì không lưu gì.

        Mọi tín hiệu và dự báo phải có `signal_id`, `forecast_id` và đủ nguồn gốc.
        `Forecast.signals_ref` nối dự báo với các tín hiệu đã dùng. `explanations` được ghi cùng
        transaction: giải thích lỗi thì dự báo cũng không được lưu.
        """
        ...

    def save_explanations(self, explanations: Sequence[ForecastExplanation]) -> None:
        """Bù giải thích cho dự báo đã có, trong một transaction.

        Chỉ thêm: `(forecast_id, lang)` đã có thì cơ sở dữ liệu từ chối, bản cũ giữ nguyên.
        """
        ...

    def load_explanations(self, forecast_ids: Sequence[str]) -> list[ForecastExplanation]:
        """Giải thích của các dự báo được hỏi (cả hai ngôn ngữ), theo thứ tự đã lưu."""
        ...

    def load_signals(
        self,
        *,
        symbol: str | None = None,
        as_of: date | None = None,
        run_id: str | None = None,
        signal_ids: Sequence[str] | None = None,
    ) -> list[Signal]:
        """Các tín hiệu khớp điều kiện, cũ nhất trước."""
        ...

    def load_forecasts(
        self,
        *,
        forecast_id: str | None = None,
        symbol: str | None = None,
        as_of: date | None = None,
        run_id: str | None = None,
        role: ForecastRole | None = "champion",
    ) -> list[Forecast]:
        """Các dự báo khớp điều kiện, tạo sớm nhất trước.

        Mọi hàm đọc dự báo và kết quả mặc định chỉ trả champion, để đầu ra chính không lẫn
        challenger. Cần challenger thì ghi rõ `role`; `None` là cả hai vai trò.
        """
        ...

    def scoring_forecasts(
        self,
        *,
        model_spec_version: str | None = None,
        symbol: str | None = None,
        as_of: date | None = None,
        role: ForecastRole | None = "champion",
    ) -> list[Forecast]:
        """Với mỗi (mã, ngày, khung, phiên bản mô hình, vai trò): dự báo thật tạo sớm nhất."""
        ...

    def forecast_sources(self, forecast_id: str) -> list[RawFile]:
        """Các file gốc đã có tại lúc phân tích: `fetched_at` không sau `raw_files_until`."""
        ...


class OutcomeRepository(Protocol):
    """Kết quả chấm điểm. Chỉ thêm: chấm lại tạo dòng mới trỏ về dòng cũ, không sửa dòng cũ."""

    def save_outcomes(self, batches: Sequence[OutcomeBatch]) -> None:
        """Lưu cả bộ (kết quả, tín hiệu, baseline) trong một transaction; lỗi thì không lưu gì.

        Mọi `ForecastOutcome` phải có `outcome_id`.
        """
        ...

    def load_outcomes(
        self,
        *,
        forecast_id: str | None = None,
        scoring_only: bool = False,
        history: bool = False,
        role: ForecastRole | None = "champion",
    ) -> list[ForecastOutcome]:
        """Kết quả hiện hành (chưa bị thay thế), cũ nhất trước.

        `scoring_only` chỉ lấy các dòng thuộc thống kê chính; `history` lấy cả dòng đã bị thay.
        """
        ...

    def load_signal_outcomes(self, outcome_id: str) -> list[SignalOutcome]:
        """Kết quả từng phương pháp của một dòng kết quả."""
        ...

    def load_baseline_outcomes(self, outcome_id: str) -> list[BaselineOutcome]:
        """Kết quả từng baseline của một dòng kết quả."""
        ...

    def forecasts_without_outcome(
        self, *, symbol: str | None = None, role: ForecastRole | None = "champion"
    ) -> list[Forecast]:
        """Dự báo chưa có dòng kết quả nào (kể cả `unevaluable`), tạo sớm nhất trước."""
        ...

    def scoring_rows(
        self,
        *,
        model_spec_version: str | None = None,
        role: ForecastRole | None = "champion",
    ) -> list[ScoredForecast]:
        """Các dòng thống kê chính cho scorecard, trong một truy vấn nối (không N+1).

        Chỉ kết quả `ok` hiện hành của dự báo thật đầu tiên mỗi khóa; loại `suspect`,
        `unevaluable` và bản đã bị chấm lại. `model_spec_version` lọc theo mô hình.
        """
        ...


SnapshotWrite = Literal["inserted", "unchanged", "replaced"]


class ScorecardRepository(Protocol):
    """Bảng điểm chụp mỗi ngày. Duy nhất theo `(data_day, model_spec_version)`."""

    def save_snapshot(self, snapshot: ScorecardSnapshot) -> SnapshotWrite:
        """Ghi. Cùng `outcomes_digest` với dòng đã có thì không ghi (`unchanged`); khác thì thay
        dòng của ngày đó (`replaced`)."""
        ...

    def latest_snapshot(self, model_spec_version: str | None = None) -> ScorecardSnapshot | None:
        """Snapshot của ngày dữ liệu mới nhất (của `model_spec_version` nếu có)."""
        ...

    def list_snapshots(self, *, model_spec_version: str | None = None) -> list[ScorecardSnapshot]:
        """Theo ngày dữ liệu tăng dần."""
        ...


class ReconcileRepository(Protocol):
    """Kết quả đối chiếu giữa các nguồn (FR-023). Chỉ-thêm: không có hàm sửa hay xóa."""

    def save_results(
        self, run_id: str, results: Sequence[ReconcileResult], *, at: datetime
    ) -> None:
        """Ghi các kết quả của một lần chạy trong một transaction. Trùng
        `(run_id, symbol, source_a, source_b)` thì lỗi và không ghi gì."""
        ...

    def latest_results(self, symbol: str) -> list[ReconcileResult]:
        """Các kết quả (mọi cặp nguồn) của lần chạy mới nhất có mã `symbol`; rỗng nếu chưa có."""
        ...


class LearnedStateRepository(Protocol):
    """Trạng thái học và nhật ký duyệt (US6). Chỉ thêm: không có hàm sửa hoặc xóa."""

    def save_learned_state(self, state: LearnedState, events: Sequence[StateEvent]) -> bool:
        """Lưu trạng thái cùng các sự kiện trong một transaction. Mã trạng thái đã có thì không ghi
        gì và trả `False`."""
        ...

    def save_state_events(self, events: Sequence[StateEvent]) -> None:
        """Ghi thêm các sự kiện trong một transaction; lỗi thì không ghi dòng nào."""
        ...

    def load_learned_states(self, *, model_spec_version: str | None = None) -> list[LearnedState]:
        """Theo thứ tự ghi."""
        ...

    def load_state_events(self) -> list[StateEvent]:
        """Mọi sự kiện, theo thứ tự ghi."""
        ...


class MonitorRepository(Protocol):
    """Tham chiếu drift, số đo mỗi phiên và sự kiện safe mode (US6). Chỉ thêm."""

    def save_drift_reference(self, reference: DriftReference) -> None: ...

    def latest_drift_reference(self, model_spec_version: str) -> DriftReference | None: ...

    def save_monitor_events(self, events: Sequence[MonitorEvent]) -> None: ...

    def load_monitor_events(self, kind: MonitorEventKind | None = None) -> list[MonitorEvent]:
        """Theo thứ tự ghi."""
        ...

    def save_safe_mode_event(self, event: SafeModeEvent) -> None: ...

    def load_safe_mode_events(self) -> list[SafeModeEvent]:
        """Theo thứ tự ghi."""
        ...


class AlertRepository(Protocol):
    """Cảnh báo vận hành. Mỗi `(kind, subject)` chỉ có một cảnh báo đang mở."""

    def raise_alert(self, kind: AlertKind, subject: str, message: str, *, at: datetime) -> Alert:
        """Mở cảnh báo mới, hoặc cập nhật cảnh báo đang mở của cùng `(kind, subject)`.

        Cập nhật thì tăng `occurrences`, đặt `last_seen_at = at` và đổi `message`; `first_seen_at`
        giữ nguyên. Trả về cảnh báo sau khi lưu.
        """
        ...

    def resolve_alerts(
        self, kind: AlertKind, subjects: Collection[str] | None, *, at: datetime
    ) -> list[Alert]:
        """Đóng (`resolution = 'auto'`) các cảnh báo đang mở của `kind` có `subject` trong
        `subjects`; `None` là mọi `subject`. Trả về các cảnh báo vừa đóng."""
        ...

    def acknowledge(self, alert_id: int, *, at: datetime) -> Alert:
        """Đóng một cảnh báo theo yêu cầu người dùng (`resolution = 'ack'`).

        Mã lạ hoặc cảnh báo đã đóng thì báo `ConfigError`.
        """
        ...

    def list_alerts(self, *, include_resolved: bool = False) -> list[Alert]:
        """Mặc định chỉ các cảnh báo đang mở; theo thứ tự thấy lần đầu."""
        ...


class NotificationRepository(AlertRepository, Protocol):
    """Cảnh báo và nhật ký gửi thông báo (spec 003, US6). Không có hàm xóa."""

    def reserve_notification(
        self, key: NotificationKey, *, at: datetime, max_attempts: int, retry_after: timedelta
    ) -> bool:
        """Giữ chỗ trước khi gửi. Trả đúng khi được phép gửi: khóa chưa có, hoặc lần trước chắc
        chắn chưa gửi (`failed`). Đã đủ `max_attempts` lần thì phải cách lần trước ít nhất
        `retry_after`."""
        ...

    def finish_notification(
        self, key: NotificationKey, status: NotificationStatus, detail: str, *, at: datetime
    ) -> None:
        """Ghi kết quả của một chỗ đã giữ; chưa giữ chỗ thì báo `ValueError`."""
        ...

    def list_notifications(self) -> list[NotificationRecord]:
        """Theo thứ tự ghi."""
        ...


class ExtraDataSource(Protocol):
    """Nguồn dữ liệu bổ sung (spec 003, US4).

    Nguồn giá (`MarketDataSource`) khai báo có dữ liệu này bằng phương thức `extra_data()` trả về
    một `ExtraDataSource`.
    """

    id: str

    def fetch(self, symbols: Sequence[str], start: date, end: date) -> ExtraBatch:
        """Dữ liệu của `symbols` trong khoảng ngày. Số liệu quý không rõ ngày công bố thì để trống
        `report_date`, không được đoán. Dòng hỏng nằm trong `problems`. Nguồn từ chối hoặc phản hồi
        không đọc được là `SourceDataError`."""
        ...


class ExtraDataRepository(Protocol):
    """Dữ liệu bổ sung đã lưu. Chỉ thêm: không có hàm sửa hoặc xóa."""

    def save_extra_data(self, batch: ExtraBatch, *, source: str, at: datetime) -> int:
        """Lưu trong một transaction; dòng đã có khóa thì giữ bản cũ. Trả số dòng mới.

        Số liệu quý thiếu ngày công bố là `ValueError` và không lưu gì.
        """
        ...

    def load_extra_data(self, symbol: str) -> ExtraData:
        """Mọi dữ liệu đã lưu của mã, chưa cắt theo ngày phân tích."""
        ...


class AnalysisRepository(
    QualityRunRepository,
    ForecastRepository,
    OutcomeRepository,
    LearnedStateRepository,
    MonitorRepository,
    AlertRepository,
    ExtraDataRepository,
    Protocol,
):
    """Những gì bước phân tích, chấm điểm và chạy hằng ngày cần.

    Gồm cả kết quả chấm điểm vì `sa run daily` chấm ngay sau khi phân tích; trạng thái học và safe
    mode vì chúng quyết định trọng số của dự báo; cảnh báo vì bước chấm điểm báo khi nguồn sửa giá.
    """


class EvaluationRepository(AnalysisRepository, Protocol):
    """Những gì bước chấm điểm cần: dữ liệu giá, sự kiện, chất lượng, dự báo và kết quả."""


class DailyRepository(EvaluationRepository, ReconcileRepository, Protocol):
    """Những gì `run_daily` và bước `monitor` cần: chấm điểm, cảnh báo và kết quả đối chiếu."""


@dataclass(frozen=True)
class SnapshotInfo:
    """Một bản sao lưu trong kho: mã và thời điểm tạo."""

    snapshot_id: str
    created_at: datetime


class BackupStore(Protocol):
    """Kho sao lưu ngoài máy chủ, có mã hóa và chính sách giữ bản (restic hoặc kho giả)."""

    def backup(self, directory: Path) -> SnapshotInfo:
        """Đẩy toàn bộ nội dung `directory` lên kho thành một snapshot."""
        ...

    def list(self) -> Sequence[SnapshotInfo]:
        """Các snapshot, cũ nhất trước."""
        ...

    def restore(self, snapshot_id: str | None, to: Path) -> None:
        """Lấy nội dung của snapshot (mặc định: mới nhất) về thẳng `to`, đúng như thư mục đã
        đẩy lên. Snapshot lạ hoặc kho rỗng thì báo `BackupError`."""
        ...

    def forget(self, *, keep_daily: int, keep_weekly: int, keep_monthly: int) -> None:
        """Xóa snapshot cũ theo chính sách giữ."""
        ...

    def check(self) -> None:
        """Kiểm tra kho còn nguyên vẹn và giải mã được; hỏng thì báo `BackupError`."""
        ...


class BackupRepository(RunRepository, AlertRepository, Protocol):
    """Những gì `run_backup` cần: nhật ký chạy, cảnh báo và bản chụp cơ sở dữ liệu."""

    def snapshot(self, to: Path) -> None:
        """Ghi bản chụp nhất quán của cơ sở dữ liệu vào file `to`, dù đang có kết nối khác ghi.

        Không được chép thẳng file đang mở: file SQLite sống có thể đang ghi dở.
        """
        ...


class DiskProbe(Protocol):
    """Đo đĩa chứa thư mục dữ liệu."""

    def used_percent(self) -> float:
        """Phần trăm đã dùng, từ 0 đến 100."""
        ...


class ExperimentRepository(Protocol):
    """Sổ thí nghiệm: thí nghiệm, lần backtest và lần mở cửa sổ khóa. Không có hàm xóa."""

    def create_experiment(self, experiment: Experiment) -> None:
        """Thêm mới; `experiment_id` đã có thì lỗi."""
        ...

    def get_experiment(self, experiment_id: str) -> Experiment | None: ...

    def list_experiments(self) -> list[Experiment]:
        """Theo thời điểm đăng ký."""
        ...

    def update_experiment(self, experiment: Experiment) -> None:
        """Cập nhật nội dung và trạng thái. Ngưỡng đã đăng ký không đổi được."""
        ...

    def save_backtest_run(self, run: BacktestRun) -> None: ...

    def get_backtest_run(self, run_id: str) -> BacktestRun | None: ...

    def list_backtest_runs(self, *, experiment_id: str | None = None) -> list[BacktestRun]:
        """Cũ nhất trước."""
        ...

    def count_variants(
        self, experiment_id: str, *, adding: str | Collection[str] | None = None
    ) -> tuple[int, int]:
        """Số biến thể khác nhau đã đo: của thí nghiệm và của toàn dự án.

        Một biến thể là một `model_spec_version`: hợp của `model_spec_version` và của
        `metrics.variant_specs` (biến thể bỏ-từng-cái, điểm lưới) trên mọi lần chạy. `adding` là
        các mã của lần đang chạy, chưa được lưu; mã đã đo thì không đếm thêm.
        """
        ...

    def record_holdout(self, usage: HoldoutUsage) -> HoldoutUsage:
        """Ghi một lần mở; cửa sổ đã mở thì lỗi. Trả bản có `usage_id`."""
        ...

    def list_holdout_usage(self) -> list[HoldoutUsage]:
        """Theo thứ tự mở."""
        ...


class ChallengerRepository(Protocol):
    """Challenger, nhật ký mở đóng và promotion (spec 003, US1). Chỉ thêm."""

    def save_challenger(self, challenger: Challenger, event: ChallengerEvent) -> None:
        """Lưu challenger (đã có thì giữ nguyên) và ghi sự kiện mở, trong một transaction."""
        ...

    def save_challenger_event(self, event: ChallengerEvent) -> None: ...

    def load_challengers(self) -> list[Challenger]:
        """Theo thứ tự ghi."""
        ...

    def load_challenger_events(self) -> list[ChallengerEvent]:
        """Theo thứ tự ghi."""
        ...

    def save_promotion(
        self, promotion: Promotion, experiment: Experiment, event: ChallengerEvent
    ) -> None:
        """Ghi promotion, cập nhật thí nghiệm và ghi sự kiện trong một transaction; lỗi thì không
        ghi gì."""
        ...

    def load_promotions(self) -> list[Promotion]:
        """Theo thứ tự ghi."""
        ...


class ArtifactStore(Protocol):
    """Kết quả đầy đủ của mỗi lần backtest, mỗi lần một thư mục; không bao giờ ghi đè."""

    def result_hash(self, forecasts: pd.DataFrame, metrics: Mapping[str, Any]) -> str:
        """Mã băm của đúng các phần trong `contracts/backtest-report.md`."""
        ...

    def backtest_dir(self, run_id: str) -> Path:
        """Thư mục của một lần chạy, dù đã có hay chưa."""
        ...

    def save_backtest(
        self,
        run_id: str,
        *,
        forecasts: pd.DataFrame,
        metrics: Mapping[str, Any],
        config_yaml: str,
        report: str,
        figures: Mapping[str, bytes],
        signals: pd.DataFrame | None = None,
        extra_reports: Mapping[str, str] | None = None,
        learned_forecasts: pd.DataFrame | None = None,
    ) -> str:
        """Ghi trọn thư mục hoặc không ghi gì. Trả đường dẫn thư mục.

        `signals` (bảng tín hiệu của ablation) và `extra_reports` (`{tên file: nội dung}`, ví dụ
        `ablation.md`) chỉ có khi lần chạy cần; thiếu thì không có file tương ứng.
        `learned_forecasts` là dự báo bằng tham số đã học, chỉ có khi cách tổng hợp phải học.
        """
        ...

    def load_forecasts(self, run_id: str) -> pd.DataFrame: ...

    def load_learned_forecasts(self, run_id: str) -> pd.DataFrame | None:
        """Dự báo bằng tham số đã học; `None` khi lần chạy không lưu bảng này."""
        ...

    def load_metrics(self, run_id: str) -> dict[str, Any] | None: ...

    def load_report(self, run_id: str) -> str | None: ...


class SimulationArtifacts(Protocol):
    """File kết quả của mỗi lần mô phỏng, mỗi lần một thư mục; không bao giờ ghi đè."""

    def simulation_dir(self, run_id: str) -> Path: ...

    def save_simulation(
        self,
        run_id: str,
        *,
        tables: Mapping[str, pd.DataFrame],
        summary: Mapping[str, Any],
        reports: Mapping[str, str],
    ) -> str:
        """Ghi trọn thư mục hoặc không ghi gì; trả đường dẫn. Mỗi bảng thành một file Parquet."""
        ...

    def load_simulation_summary(self, run_id: str) -> dict[str, Any] | None: ...

    def load_simulation_table(self, run_id: str, name: str) -> pd.DataFrame: ...


class BacktestRepository(AnalysisRepository, ExperimentRepository, Protocol):
    """Những gì một lần backtest cần."""


class SimulationRepository(BacktestRepository, Protocol):
    """Những gì một lần mô phỏng cần: dữ liệu của backtest và sổ các lần mô phỏng (chỉ thêm)."""

    def save_simulation_runs(self, runs: Sequence[SimulationRun]) -> None:
        """Lưu mọi dòng của một lần chạy trong một transaction; lỗi thì không lưu gì."""
        ...

    def load_simulation_runs(self, *, run_id: str | None = None) -> list[SimulationRun]:
        """Theo thứ tự ghi."""
        ...


class LearnRepository(BacktestRepository, Protocol):
    """Những gì bước `learn` cần; `list_holdout_usage` cho biết cửa sổ nào còn khóa."""


@dataclass(frozen=True)
class CachedSignals:
    """Tín hiệu đã tính của một mã đến ngày `until`.

    `structure` là `model_spec_version`; `spans` là các khoảng ngày đã tính; `fingerprint` là dấu
    vân tay dữ liệu đến `until`. Một trong các mục này khác đi thì phải tính lại.
    """

    structure: str
    spans: tuple[tuple[str, str], ...]
    until: date
    fingerprint: str
    signals: pd.DataFrame


class SignalCache(Protocol):
    """Bộ đệm tín hiệu theo mã, để mỗi lần tái học chỉ tính ngày mới. Mất bộ đệm không mất gì."""

    def load(self, symbol: str) -> CachedSignals | None:
        """Bản đã lưu; `None` khi chưa có hoặc file hỏng."""
        ...

    def save(self, symbol: str, found: CachedSignals) -> None:
        """Thay bản cũ của mã."""
        ...


class Exporter(Protocol):
    """Kênh xuất báo cáo hằng ngày (FR-014): Markdown, HTML, hoặc kênh thêm sau như thư, tin nhắn.

    Đăng ký bằng `register_exporter`; bước `report` gọi mọi exporter đang có, nên thêm kênh mới
    không phải sửa lõi. `id` và `version` do lớp khai báo. `report` là `DailyReportData` đã dựng
    sẵn (không đọc cơ sở dữ liệu), `figures` là biểu đồ đã vẽ theo mã.
    """

    def export(
        self, report: Any, *, lang: Language, directory: Path, figures: Mapping[str, Any]
    ) -> Sequence[Path]:
        """Ghi hoặc gửi báo cáo ngôn ngữ `lang`. Trả về các file đã ghi trong `directory`."""
        ...


class ReportRepository(DailyRepository, ScorecardRepository, Protocol):
    """Những gì báo cáo hằng ngày cần: dự báo, giải thích, giá, nhật ký, cảnh báo và scorecard."""


class ScorecardRunRepository(
    OutcomeRepository, ScorecardRepository, ExperimentRepository, Protocol
):
    """Những gì `run_scorecard` cần: dòng thống kê chính, snapshot và các lần backtest."""


class RunLock(Protocol):
    """Khóa để hai lần chạy không đồng thời."""

    def hold(self) -> AbstractContextManager[None]:
        """Giữ khóa trong khối `with`. Đang có lần chạy khác thì báo `LockedError`.

        Khóa của một tiến trình đã chết được giải phóng tự động.
        """
        ...


@dataclass(frozen=True)
class JobSpec:
    """Việc cần bộ lập lịch gọi định kỳ: chạy `program arguments` trong `working_dir`."""

    program: Path
    arguments: tuple[str, ...]
    working_dir: Path
    interval_minutes: int
    wake_to_run: bool


@dataclass(frozen=True)
class JobStatus:
    """Trạng thái của tác vụ chạy tự động: đã cài hay chưa, kèm mô tả."""

    installed: bool
    description: str = ""


class JobScheduler(Protocol):
    """Bộ lập lịch của hệ điều hành."""

    def install(self, spec: JobSpec) -> None:
        """Tạo tác vụ, hoặc thay tác vụ đã có."""
        ...

    def remove(self) -> bool:
        """Gỡ tác vụ. Trả `False` khi không có tác vụ nào để gỡ."""
        ...

    def status(self) -> JobStatus: ...
