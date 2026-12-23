# Tasks: Thêm phương pháp và đo phương pháp nào có ích (Phase 2 – đợt US5)

**Đầu vào**: [spec.md](./spec.md), [plan.md](./plan.md). Đợt này chỉ làm US5 (FR-025 đến FR-030), nên mọi task đều thuộc `[S5]`. Các đợt US1–US4 đã xong (trừ lát F–G của US3 và lát E2 của US4, vẫn chờ chủ dự án). Danh sách task của đợt US4 nằm trong lịch sử git: `git show de763ce:specs/002-daily-evaluation-dashboard/tasks.md`.

## Cách đọc

Mẫu một task: `- [ ] T### <việc> (<file>) [S5]`

- **Thứ tự làm theo vị trí trong file**, không theo số mã. Mã task chỉ để tham chiếu. Thứ tự các lát: A, B, C, E, F, G, rồi D (xem plan, “Thứ tự làm”).
- **Mỗi task chỉ sửa một file** (có thể sửa lại ở task khác). Task ghi “không sửa file” chỉ chạy lệnh hoặc kiểm tra.
- **Test đứng trước code.** Sau mỗi nhóm test có một task “xác nhận thất bại”: test phải thất bại vì **chưa có code**, không phải vì gõ sai hay thiếu dữ liệu mẫu.
- Cuối mỗi lát có một task kiểm: chạy `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` và `uv run pytest` trên các file test của lát cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`. Bộ kiểm đầy đủ `scripts/check.py` mất khoảng 27 phút nên do chủ dự án chạy (không có checkbox, xem “Việc không có checkbox”).
- Quy tắc kiểm định, cấu hình mới, bảng tín hiệu và `metrics.json` nằm ở [plan.md](./plan.md), mục “Dữ liệu／giao diện thay đổi”. Task không chép lại.
- Giá trị tham chiếu trong test lấy từ phép tính tay hoặc `numpy.corrcoef`, **không chép từ đầu ra của chính code** (constitution III).
- Mọi lệnh và tùy chọn CLI mới (`--ablation`, `--analyzers`, `sa sensitivity`, `sa experiment new --analyzers`) phải có trợ giúp tiếng Anh theo `bilingual()` (FR-018).
- Mọi ngưỡng, cửa sổ, số lần lấy mẫu nằm trong cấu hình (constitution IV). Chuỗi hiển thị song ngữ nằm trong `locales/*.yaml` hoặc template.
- Không task nào cần mạng. Các lệnh `--ablation` và `sa sensitivity` **không có** `--open-holdout`.
- **`model_spec_version`**: các lát A, B, C, E, F, G **không** làm đổi mã này; **chỉ lát D đổi một lần** (chỗ #10 của plan). Vì vậy lát D làm cuối và là nhóm commit riêng.
- Plan ghi `thresholds_snapshot` thêm `significance.*` và `sensitivity.*` ở lát A, nhưng mục `sensitivity` chỉ có từ lát F. Tasks tách đúng theo thời điểm khóa cấu hình xuất hiện: `significance.*` ở lát A, `sensitivity.*` ở lát F.
- Quy trình golden (lát C, D, E): task “tạo lại `expected.json`” gọi `uv run python -m tests.golden.test_golden`. Nếu lệnh này bị từ chối vì không nằm trong danh sách cho phép, **dừng ở task đó**, ghi rõ vào `implement-report.md` và để chủ dự án chạy; không sửa tay `expected.json`.

### Việc không có checkbox

Các việc dưới đây **cố ý không có checkbox** để cổng “mọi task đã tick” không bị chặn nhầm:

- **Mốc ban đầu (T000)**: chủ dự án chạy `uv run python scripts/check.py` trên cây hiện tại để có số test trước khi bắt đầu. Step implement không chạy được lệnh này vì vượt giới hạn 10 phút mỗi lệnh. Thay đổi chưa commit ở `scripts/check.py` là của chủ dự án; không sửa file đó.
- **Nghiệm thu thủ công** (a) đến (e) trong plan: đăng ký thí nghiệm, chạy ablation trên dữ liệu thật, đọc `ablation.md`, chạy `sa sensitivity` cho `trend`, đóng thí nghiệm, bật phương pháp nếu `accepted`. Cần dữ liệu CafeF thật; chủ dự án làm.
- **Bộ kiểm đầy đủ** `scripts/check.py` sau cùng và so số test với mốc cuối đợt US4.
- **Chấp nhận việc tách model spec ở lát D** (plan, “Việc chờ chủ dự án” #1) và **triển khai lát D vào ngày nghỉ**: việc của chủ dự án.
- **Tồn đọng đợt trước**: lát E2 của US4, lát F–G của US3.
- **Tùy chọn**: `uv add arch` rồi `uv lock` nếu muốn GARCH thật (plan, “Việc chờ chủ dự án” #5).
- **Không làm trong đợt này** (plan, #3): đặc trưng mùa vụ và kiểm định Diebold–Mariano. `implement-report.md` ghi là phần chưa làm.

---

## Phase 1: Hợp đồng ba phương pháp (làm trước mọi test của phương pháp)

**Mục đích**: ngưỡng và quy tắc tín hiệu phải được viết ra **trước** khi viết test, để không chỉnh số theo kết quả (plan, chỗ #4).

- [ ] T001 Viết `contracts/analysis-methods.md`: với `volume_wyckoff`, `quant`, `patterns`, ghi quy tắc tín hiệu, giá trị mặc định cấu hình được (ngưỡng spike khối lượng, biên độ “đi ngang”, tỷ lệ thân và bóng nến, độ chênh hai đỉnh, cửa sổ Hurst ≥ 100, ngưỡng Hurst 0,55 và 0,45, z ±2, độ mạnh và độ tin cậy hằng số của `patterns`), danh sách mã lý do, định nghĩa các đặc trưng F4.06 và ADF (giá trị tới hạn MacKinnon 1%, 5%, 10%, không có p-value), giới hạn đã biết. Khai báo `metadata["events"]` của `patterns` (specs/002-daily-evaluation-dashboard/contracts/analysis-methods.md) [S5]

---

## Phase 2 (lát A): Kiểm định ý nghĩa thống kê (FR-028)

**Mục đích**: có hàm thuần tính p-value đúng, có hiệu chỉnh Holm, kiểm được bằng mô phỏng. Độc lập, chưa đụng đường dự báo.

### A1. Test

- [ ] T002 Viết test: `AppConfig.significance` mặc định `alpha = 0.05`, `correction = "holm"`, `min_occurrences = 30`, `permutations = 2000`; từ chối `alpha` ngoài `(0, 1)`, `correction` lạ, số âm hoặc bằng 0, khóa lạ; file cấu hình cũ không có mục `significance` vẫn hợp lệ; `model_spec_version` không đổi khi đổi mục `significance` (tests/unit/test_config_schema.py) [S5]
- [ ] T003 Viết test: `config/default.yaml` có mục `significance` với đủ bốn khóa và khớp hợp đồng cấu hình (mở rộng `test_default_yaml_is_valid_and_matches_the_contract`) (tests/unit/test_config_loader.py) [S5]
- [ ] T004 Viết test: `significance.alpha` đổi sau khi đăng ký thí nghiệm thì `compare_thresholds` báo đã đổi; thí nghiệm đăng ký trước đợt này (snapshot không có khóa `significance.*`) không bị từ chối oan (hằng `LATE_KEYS`) (tests/unit/test_experiments.py) [S5]
- [ ] T005 Viết test cho `holm`: ví dụ tính tay (ví dụ `[0.01, 0.04, 0.03]` với `m = 3`), giữ thứ tự đầu vào, p đã hiệu chỉnh không giảm theo thứ hạng và bị chặn ở 1, danh sách rỗng trả danh sách rỗng (tests/unit/test_significance.py) [S5]
- [ ] T006 Viết test cho `paired_bootstrap_p`: p tính là `(1 + đếm) / (B + 1)` (kiểm trên ví dụ nhỏ tính tay); cùng seed cho cùng p; hiệu số ≈ 0 ngẫu nhiên thì tỷ lệ dương tính giả quanh `alpha` (mô phỏng nhiều lần, seed cố định, khoảng cho phép rộng có giải thích); hiệu số dương rõ thì phát hiện ở tỷ lệ cao; cùng một bộ trọng số ngày dùng cho mọi biến thể (tests/unit/test_significance.py) [S5]
- [ ] T007 Viết test cho `block_permutation_p`: dự đoán ngẫu nhiên với **nhãn chồng lấn** (nhãn h20 của hai ngày liền kề dùng chung 19 phiên) vẫn cho tỷ lệ dương tính giả quanh `alpha`; dự đoán có tín hiệu cài sẵn được phát hiện ở tỷ lệ cao; mọi mã dùng cùng một ánh xạ ngày hoán vị; khối không ngắn hơn khung; cùng seed cho cùng p (tests/unit/test_significance.py) [S5]
- [ ] T008 Viết test kiến trúc: `backtest/significance.py`, `backtest/ablation.py`, `backtest/sensitivity.py`, `backtest/pattern_stats.py` không import `adapters`, `reporting` hay `pipeline`; phương pháp mới không import phương pháp khác (chỉ module trợ giúp như `swings`, `divergence`, `levels`) (tests/unit/test_architecture.py) [S5]
- [ ] T009 Xác nhận test thất bại vì chưa có `SignificanceConfig` và `backtest/significance.py` (không sửa file; chạy `uv run pytest` trên T002 đến T008) [S5]

### A2. Code

- [ ] T010 Thêm `SignificanceConfig` (`alpha`, `correction`, `min_occurrences`, `permutations`, có kiểm tra giá trị) và `AppConfig.significance` có mặc định, để file cấu hình cũ vẫn hợp lệ (src/stock_analysis/config/schema.py) [S5]
- [ ] T011 Thêm mục `significance` với giá trị mặc định của plan (config/default.yaml) [S5]
- [ ] T012 Thêm mục `significance` vào hợp đồng cấu hình, khớp từng khóa với `default.yaml` (specs/001-trend-forecast-poc/contracts/config.md) [S5]
- [ ] T013 Thêm `paired_bootstrap_p` (H0: hiệu số ≤ 0), `block_permutation_p`, `holm`; hàm thuần, chỉ dùng `numpy`, seed truyền vào, tái dùng `DayResampler` và `block_weights` cho bootstrap; có docstring (src/stock_analysis/backtest/significance.py) [S5]
- [ ] T014 Thêm hằng `LATE_KEYS` và các khóa `significance.*` vào `thresholds_snapshot`; `compare_thresholds` bỏ qua khóa **mới** vắng trong bản đã đăng ký từ trước (src/stock_analysis/pipeline/experiments.py) [S5]
- [ ] T015 Kiểm lát A: chạy ruff, mypy và `uv run pytest` trên T002 đến T008 cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py` (không sửa file) [S5]

---

## Phase 3 (lát B): Ablation — bỏ từng phương pháp rồi đo (FR-027, đếm biến thể của FR-030)

**Mục đích**: `sa backtest --ablation` đo được ba phương pháp hiện có. Engine ghi tín hiệu một lần, mỗi biến thể được gộp lại bằng chính bộ tổng hợp đang cấu hình.

### B1. Test

- [ ] T016 Viết test: `SymbolLabels.returns` là lợi suất tương lai theo phiên và khung, `NaN` khi chưa có; dấu và ngưỡng khớp `make_labels` (tests/unit/test_label_series_returns.py) [S5]
- [ ] T017 Viết test: `decide_label` trả đúng `label`, `uncertain`, `confidence`, `agreement` như `build_forecast` trên các ca hiện có; `FRAME_VERSION` không đổi (tests/unit/test_forecast_frame.py) [S5]
- [ ] T018 Viết test engine: `run_engine(record_signals=True)` trả `EngineResult.signals` đủ cột (`symbol`, `horizon`, `as_of_date`, `analyzer_id`, `direction`, `strength`, `confidence`, `p_up`, `p_side`, `p_down`, `tags`, `fwd_return`); `tags` lấy từ `metadata["events"]`; mặc định `False` thì không có bảng và dự báo không đổi; `run_signals` chỉ chạy phương pháp, không tính nhãn và baseline; phương pháp lỗi bị cô lập, `analyzer_errors` ghi đúng (tests/unit/test_backtest_engine.py) [S5]
- [ ] T019 Viết test `replay_signals` và `recombine`: gộp **đủ bộ** phương pháp từ bảng tín hiệu trùng từng cột với dự báo của engine (sai số ≤ 1e-12), `signal_probs` trả đúng giá trị cũ; gọi `aggregator.combine` thật, không có bản viết lại (tests/unit/test_ablation.py) [S5]
- [ ] T020 Viết test `contributions` trên ví dụ 2 phương pháp × vài ngày **tính tay**: Δ của Brier (đã đổi dấu để Δ dương là có ích), độ chính xác cân bằng, đúng hướng; khoảng tin cậy; `p` và `p_adj` của độ chính xác cân bằng; phương pháp luôn nói ngược nhãn có `negative` và `clearly_negative`; phương pháp có ích thì không (tests/unit/test_ablation.py) [S5]
- [ ] T021 Viết test `signal_correlation` (so với `numpy.corrcoef`), `rank` (xếp hạng riêng lẻ) và ablation bỏ qua phương pháp lỗi kèm lý do; `m` bằng số kiểm định thật sự có `p` (tests/unit/test_ablation.py) [S5]
- [ ] T022 Viết test báo cáo `ablation.md`: có bảng xếp hạng, bảng Δ với khoảng tin cậy, tương quan, `m` và `n_variants_total`, cảnh báo “5 mã không độc lập”, nhãn “âm rõ”; có khối cảnh báo bắt buộc và tuyên bố miễn trừ (thiếu thì thất bại); nêu rõ “chỉ là đề xuất, không tự tắt” (tests/unit/test_ablation_report.py) [S5]
- [ ] T023 Viết test kho file: `save_backtest` nhận thêm `signals` và `extra_reports`, ghi `signals.parquet`, `ablation.md` và hình kèm theo kiểu thư mục tạm rồi đổi tên; không có `signals` thì không có file; `result_hash` không đổi (tests/contract/test_artifact_store.py) [S5]
- [ ] T024 Viết test `count_variants`: lấy hợp `model_spec_version` và `metrics.variant_specs` của mọi lần chạy; cùng một biến thể đo hai lần không đếm đôi; tham số `adding` không đếm đôi biến thể đã có (tests/contract/test_experiment_variants.py) [S5]
- [ ] T025 Thêm helper hai test double đăng ký vào `Registry` riêng của test: phương pháp **ngẫu nhiên** (seed cố định) và phương pháp **tín hiệu cài sẵn** (biết trước nhãn tương lai chỉ trong dữ liệu mô phỏng). Không đưa vào sản phẩm (tests/helpers/ablation_world.py) [S5]
- [ ] T026 Viết test use case: `run_backtest` với `ablation` ghi `metrics.ablation` và `metrics.variant_specs`; từ chối `ablation` dưới thí nghiệm `exploration` và với `open_holdout`; `result_hash` của lần chạy **không** có `ablation` giống bản cũ; `holdout_usage` không đổi (tests/integration/test_backtest_usecase.py) [S5]
- [ ] T027 Viết test điều khiển: hai test double chạy qua engine thật, báo cáo đánh dấu phương pháp có tín hiệu là có ý nghĩa, phương pháp ngẫu nhiên thì không (tiêu chí 2) (tests/integration/test_ablation_controls.py) [S5]
- [ ] T028 Viết test CLI: `sa backtest --ablation [--analyzers a,b]` trên dữ liệu mẫu in tóm tắt, tạo `ablation.md`; hai lần chạy cùng dữ liệu, cấu hình và seed cho cùng `metrics.ablation`; `--analyzers` chứa id lạ thì thoát mã 2 (tests/integration/test_backtest_ablation.py) [S5]
- [ ] T029 Viết test trợ giúp: `--ablation` và `--analyzers` thiếu phần “EN:” thì thất bại (tests/unit/test_cli_help.py) [S5]
- [ ] T030 Xác nhận test thất bại vì chưa có code của lát B (không sửa file; chạy `uv run pytest` trên T016 đến T029) [S5]

### B2. Code

- [ ] T031 Thêm `SymbolLabels.returns` (lợi suất tương lai, `NaN` khi chưa có); không đụng `core/labels.py` (src/stock_analysis/backtest/label_series.py) [S5]
- [ ] T032 Tách `decide_label` từ `build_forecast`, không đổi hành vi và không đổi `FRAME_VERSION` (src/stock_analysis/aggregators/frame.py) [S5]
- [ ] T033 Thêm `run_engine(..., record_signals=False)`, `EngineResult.signals` (cột `tags` từ `metadata["events"]`, `fwd_return` chỉ để chấm điểm) và `run_signals` (src/stock_analysis/backtest/engine.py) [S5]
- [ ] T034 Thêm `replay_signals` (dựng lại `Signal` một lần) và `recombine` (một biến thể, gọi `aggregator.combine` thật). Không đọc kho, không ghi file (src/stock_analysis/backtest/ablation.py) [S5]
- [ ] T035 Thêm `contributions`: Δ có khoảng tin cậy và p-value, dùng `significance.py`, mọi biến thể dùng cùng bộ trọng số ngày, Holm trên mọi `p` của lần chạy, `negative`, `clearly_negative`, `solo` (src/stock_analysis/backtest/ablation.py) [S5]
- [ ] T036 Thêm `signal_correlation` và `rank` (src/stock_analysis/backtest/ablation.py) [S5]
- [ ] T037 Thêm `signals` và `extra_reports` vào `ArtifactStore.save_backtest`; thêm `ExperimentRepository.count_variants(experiment_id, adding)` (src/stock_analysis/core/ports.py) [S5]
- [ ] T038 Ghi `signals.parquet`, `ablation.md` và hình kèm, theo kiểu thư mục tạm rồi đổi tên như hiện nay (src/stock_analysis/adapters/storage/artifacts.py) [S5]
- [ ] T039 Cài `count_variants`: hợp `model_spec_version` và `metrics.variant_specs` của mọi lần chạy (src/stock_analysis/adapters/storage/sqlite/experiments.py) [S5]
- [ ] T040 Thêm heatmap tương quan giữa các phương pháp (src/stock_analysis/reporting/figures.py) [S5]
- [ ] T041 Thêm template báo cáo ablation: bảng xếp hạng, bảng Δ, tương quan, khối cảnh báo và tuyên bố miễn trừ có sẵn; mọi chuỗi hiển thị nằm trong template (src/stock_analysis/reporting/templates/ablation_report.md.j2) [S5]
- [ ] T042 Thêm hàm dựng `ablation.md` từ `metrics.ablation` (src/stock_analysis/reporting/ablation_report.py) [S5]
- [ ] T043 Thêm `backtest_setup(analyzers=None)` (giống `analysis_setup`) và `variant_spec` trả `model_spec_version` của một cấu trúc ứng viên (src/stock_analysis/cli/composition.py) [S5]
- [ ] T044 Thêm phần việc sau engine của ablation: replay một lần, tính từng biến thể, kiểm định, ghi `variant_specs`; để `backtest.py` không phình thêm (src/stock_analysis/pipeline/backtest_extras.py) [S5]
- [ ] T045 Thêm `ablation` và `analyzers` vào `BacktestRequest`, `variant_spec(analyzers)` vào `BacktestSetup`; từ chối `ablation` với `exploration` và `--open-holdout`; ghi `metrics.ablation` và `metrics.variant_specs` (ngoài `_HASHED_KEYS`); `_summary` nêu kết luận ablation (src/stock_analysis/pipeline/backtest.py) [S5]
- [ ] T046 Thêm `--ablation`, `--analyzers`, in tóm tắt và dòng dẫn tới `ablation.md`; trợ giúp có tiếng Anh (src/stock_analysis/cli/commands/backtest.py) [S5]
- [ ] T047 Cập nhật bản giả của `ArtifactStore` và `ExperimentRepository` trong helper (nếu có) theo chữ ký mới; tìm bằng `rg "save_backtest|count_variants" tests` (tests/helpers/backtest_world.py) [S5]
- [ ] T048 Kiểm lát B: chạy ruff, mypy và `uv run pytest` trên T016 đến T029 cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`; chạy lại `test_cli_run.py`, `test_rerun.py`, `test_report_step.py`, `test_cli_run_loop.py` (lát này đụng `pipeline/backtest.py` và `composition.py`); đo thời gian `--ablation` trên dữ liệu mẫu 5 mã và ghi vào `implement-report.md` (không sửa file mã) [S5]

---

## Phase 4 (lát C): `volume_wyckoff` — giá và khối lượng (FR-025, FR-026, F5.05)

**Mục đích**: phương pháp đầu tiên thêm vào, mặc định **tắt**, đo được bằng ablation. Chỉ đăng ký phương pháp (không phải chỉ báo) nên không đổi `model_spec_version`.

### C1. Test

- [ ] T049 Viết test: `VolumeWyckoffParams` có mặc định khớp `contracts/analysis-methods.md`, từ chối giá trị sai, có trong `BUILTIN_ANALYZER_PARAMS` (tests/unit/test_config_schema.py) [S5]
- [ ] T050 Viết test `volume_wyckoff` — khối lượng và phá vỡ: khối lượng ≥ 2 lần trung bình 20 phiên cùng phá vỡ Donchian thì cùng hướng với độ tin cậy cao; phá vỡ **không** có khối lượng thì không có ý kiến và `metadata.weak_breakout = true`; kịch bản dựng sẵn, mỗi ca tính tay (tests/unit/test_volume_wyckoff.py) [S5]
- [ ] T051 Viết test `volume_wyckoff` — phân kỳ và tích lũy: phân kỳ OBV hoặc A/D với giá (dùng lại `find_divergence`); giá đi ngang (ADX thấp, biên độ hẹp) cùng OBV và A/D tăng thì nghiêng tích lũy, giảm thì nghiêng phân phối (tests/unit/test_volume_wyckoff.py) [S5]
- [ ] T052 Viết test `volume_wyckoff` — MFI và cô lập: MFI quá mua hoặc quá bán chỉ giảm độ tin cậy khi **ngược** hướng, không đổi hướng; chưa đủ phiên (`min_sessions` ≤ 250) thì không có ý kiến; lỗi bên trong bị cô lập, các phương pháp khác vẫn ra tín hiệu (tests/unit/test_volume_wyckoff.py) [S5]
- [ ] T053 Tạo test mã model spec: cấu hình mặc định **có** và **không có** mục `volume_wyckoff` tắt, **cùng registry**, cho cùng `component_versions` và `model_spec_version`; bật phương pháp thì mã khác; mục mới có `enabled: false`; test này sẽ được mở rộng ở lát E và D (tests/unit/test_default_config.py) [S5]
- [ ] T054 Cập nhật danh sách phương pháp và cờ `enabled` cho `test_plugins_list_shows_every_plugin_with_its_columns` (dòng 63–68) và `test_plugins_that_are_not_used_are_listed_as_off` (dòng 99–104); xác nhận `test_plugin_extension.py` vẫn xanh (tests/integration/test_cli_plugins.py) [S5]
- [ ] T055 Sửa `_model(data, *, enabled_only)`: `_analyzers` dùng `False` (ghi golden cho từng phương pháp, kể cả đang tắt), `_aggregator` và `_forecast` dùng `True`; thêm test golden cho `analyzer:volume_wyckoff` (tests/golden/test_golden.py) [S5]
- [ ] T056 Xác nhận test thất bại vì chưa có `volume_wyckoff` (không sửa file; chạy `uv run pytest` trên T049 đến T055, kể cả `tests/lookahead/test_analyzers.py` và `test_locales.py`) [S5]

### C2. Code

- [ ] T057 Thêm `VolumeWyckoffParams` và đưa vào `BUILTIN_ANALYZER_PARAMS` (src/stock_analysis/config/schema.py) [S5]
- [ ] T058 Thêm phương pháp `volume_wyckoff` dùng chỉ báo có sẵn (`volume_ratio`, `obv`, `chaikin_ad`, `mfi`, `donchian`, `adx`), tái dùng `find_divergence` và `swings`; không gọi phương pháp khác (nguyên tắc VI); khai báo `REASON_CODES` (src/stock_analysis/analyzers/volume_wyckoff.py) [S5]
- [ ] T059 Thêm mẫu câu tiếng Việt cho mọi mã lý do của `volume_wyckoff` (src/stock_analysis/locales/vi.yaml) [S5]
- [ ] T060 Thêm mẫu câu tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S5]
- [ ] T061 Thêm `{id: volume_wyckoff, enabled: false, weight: 1.0, ...}` (config/default.yaml) [S5]
- [ ] T062 Thêm mục `volume_wyckoff` vào hợp đồng cấu hình (specs/001-trend-forecast-poc/contracts/config.md) [S5]
- [ ] T063 Tạo lại bản lưu golden bằng `uv run python -m tests.golden.test_golden`; thêm khóa `analyzer:volume_wyckoff`, `forecast.version` đổi (tests/golden/expected.json) [S5]
- [ ] T064 So `values` của `forecast` và ba `analyzer:` cũ giữa `git show HEAD:tests/golden/expected.json` và bản mới bằng `differences()`; kết quả **phải rỗng** (vì `forecast.version` đổi nên test thường không tự so giá trị chỗ này). Ghi kết quả so vào `implement-report.md` (không sửa file mã) [S5]
- [ ] T065 Kiểm lát C: chạy ruff, mypy (strict cho `analyzers`) và `uv run pytest` trên T049 đến T055 cùng `tests/lookahead`, `test_locales.py`, `test_architecture.py`, `test_docstrings.py`; xác nhận golden của `trend`, `momentum`, `volatility_breakout` không đổi (không sửa file) [S5]

---

## Phase 5 (lát E): `patterns` — nến, mô hình giá và bảng thống kê (FR-025, FR-026, FR-028, F5.06)

**Mục đích**: mô hình nến và mô hình giá phải qua kiểm định ý nghĩa mới được bật. Mặc định tắt (tiêu chí 3).

### E1. Test

- [ ] T066 Viết test: `PatternsParams` có mặc định khớp hợp đồng, từ chối giá trị sai, có trong `BUILTIN_ANALYZER_PARAMS` (tests/unit/test_config_schema.py) [S5]
- [ ] T067 Viết test nến đảo chiều hai nến: engulfing tăng và giảm, harami, mỗi mô hình một ca trên nến **tính tay**, kèm ca gần ngưỡng nhưng không đủ (tests/unit/test_candles.py) [S5]
- [ ] T068 Viết test nến một nến: hammer, shooting star, doji theo tỷ lệ thân và bóng trong tham số (tests/unit/test_candles.py) [S5]
- [ ] T069 Viết test nến ba nến: morning star, evening star; hàm chỉ dùng nến đến `t` (đổi nến sau `t` thì kết quả không đổi) (tests/unit/test_candles.py) [S5]
- [ ] T070 Viết test `price_patterns`: double top và double bottom chỉ tính sau khi **phá đường cổ**; swing chưa xác nhận không được dùng; độ chênh hai đỉnh nằm trong tham số (tests/unit/test_price_patterns.py) [S5]
- [ ] T071 Viết test phương pháp `patterns`: mô hình nến chỉ có nghĩa khi hợp xu hướng ngữ cảnh (hammer sau xu hướng giảm, shooting star sau xu hướng tăng); mọi mã mô hình xuất hiện tại `t` ghi vào `metadata["events"]` **kể cả khi tín hiệu rỗng**; độ mạnh và độ tin cậy là hằng số trong tham số; lỗi được cô lập (tests/unit/test_patterns_analyzer.py) [S5]
- [ ] T072 Viết test `pattern_stats` — số liệu: với mỗi (mã mô hình, khung) có số lần xuất hiện, tỷ lệ đúng hướng, lợi suất theo hướng trung bình, mức chênh so với nền (mọi ngày), khoảng tin cậy; ví dụ tính tay (tests/unit/test_pattern_stats.py) [S5]
- [ ] T073 Viết test `pattern_stats` — ý nghĩa: mô hình xuất hiện ngẫu nhiên không qua Holm và báo cáo “chưa đủ bằng chứng”; mô hình có lợi thế cài sẵn thì qua; dưới `min_occurrences` ghi “chưa đủ mẫu” và **không** tính vào `m`; “đủ bằng chứng để cân nhắc bật” chỉ khi có ít nhất một mã mô hình qua Holm (tests/unit/test_pattern_stats.py) [S5]
- [ ] T074 Mở rộng test báo cáo: `ablation.md` có bảng thống kê từng mô hình nến khi có `patterns`, và không có bảng đó khi không có (tests/unit/test_ablation_report.py) [S5]
- [ ] T075 Mở rộng test tích hợp: `sa backtest --ablation` với `patterns` bật trong cấu hình thử ghi `metrics.pattern_stats`; không có `patterns` thì không có khóa này (tests/integration/test_backtest_ablation.py) [S5]
- [ ] T076 Mở rộng test mã model spec: có và không có mục `patterns` tắt thì cùng `model_spec_version`; bật `patterns` thì khác; ba phương pháp mới đều `enabled: false` (tiêu chí 3) (tests/unit/test_default_config.py) [S5]
- [ ] T077 Cập nhật danh sách phương pháp và cờ `enabled` cho hai test của `plugins list` (tests/integration/test_cli_plugins.py) [S5]
- [ ] T078 Thêm test golden cho `analyzer:patterns` (tests/golden/test_golden.py) [S5]
- [ ] T079 Xác nhận test thất bại vì chưa có `patterns` và `pattern_stats` (không sửa file; chạy `uv run pytest` trên T066 đến T078) [S5]

### E2. Code

- [ ] T080 Thêm `PatternsParams` và đưa vào `BUILTIN_ANALYZER_PARAMS` (src/stock_analysis/config/schema.py) [S5]
- [ ] T081 Thêm nhận diện engulfing, hammer, shooting star, doji, morning star, evening star, harami; hàm thuần theo mảng, chỉ dùng nến đến `t` (src/stock_analysis/analyzers/candles.py) [S5]
- [ ] T082 Thêm double top và double bottom từ swing **đã xác nhận** (dùng `swings.py`); chỉ tính khi đã phá đường cổ (src/stock_analysis/analyzers/price_patterns.py) [S5]
- [ ] T083 Thêm phương pháp `patterns` ghép `candles` và `price_patterns`, ghi `metadata["events"]`, khai báo `REASON_CODES`; không gọi phương pháp khác (src/stock_analysis/analyzers/patterns.py) [S5]
- [ ] T084 Thêm mẫu câu tiếng Việt cho mọi mã lý do của `patterns` (src/stock_analysis/locales/vi.yaml) [S5]
- [ ] T085 Thêm mẫu câu tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S5]
- [ ] T086 Thêm `{id: patterns, enabled: false, weight: 1.0, ...}` (config/default.yaml) [S5]
- [ ] T087 Thêm mục `patterns` vào hợp đồng cấu hình (specs/001-trend-forecast-poc/contracts/config.md) [S5]
- [ ] T088 Thêm thống kê từng (mã mô hình, khung): số lần, tỷ lệ đúng hướng, lợi suất theo hướng, mức chênh so với nền, khoảng tin cậy, p hoán vị khối (dùng `significance.py`), p đã hiệu chỉnh Holm; dưới `min_occurrences` thì “chưa đủ mẫu” (src/stock_analysis/backtest/pattern_stats.py) [S5]
- [ ] T089 Thêm bảng thống kê mô hình nến vào template, chỉ hiện khi có `pattern_stats` (src/stock_analysis/reporting/templates/ablation_report.md.j2) [S5]
- [ ] T090 Đưa `pattern_stats` vào dữ liệu của báo cáo ablation (src/stock_analysis/reporting/ablation_report.py) [S5]
- [ ] T091 Gọi `pattern_stats` khi cấu trúc đang đo có `patterns` và ghi `metrics.pattern_stats`; `m` của Holm gồm cả kiểm định mô hình nến đủ mẫu (src/stock_analysis/pipeline/backtest_extras.py) [S5]
- [ ] T092 Ghi quy ước `metadata["events"]` (danh sách mã sự kiện của phương pháp) để thống kê mô hình dùng được cho plugin khác (docs/plugins.md) [S5]
- [ ] T093 Tạo lại bản lưu golden; thêm khóa `analyzer:patterns` (tests/golden/expected.json) [S5]
- [ ] T094 So `values` của `forecast` và các `analyzer:` cũ giữa `git show HEAD:tests/golden/expected.json` và bản mới bằng `differences()`; kết quả **phải rỗng**; ghi vào `implement-report.md` (không sửa file mã) [S5]
- [ ] T095 Kiểm lát E: chạy ruff, mypy (strict cho `analyzers`, `backtest`) và `uv run pytest` trên T066 đến T078 cùng `tests/lookahead`, `test_locales.py`, `test_architecture.py`, `test_docstrings.py` (không sửa file) [S5]

---

## Phase 6 (lát F): Độ nhạy tham số (FR-029, FR-030)

**Mục đích**: `sa sensitivity` chạy lưới tham số, đếm đủ điểm, không dùng cửa sổ khóa, cảnh báo overfitting, từ chối `k`.

### F1. Test

- [ ] T096 Viết test: `AppConfig.sensitivity` mặc định (`oos_windows = 2`, `max_is_oos_gap = 0.05`, `stable_band = 0.01`, `min_stable_share = 0.25`, `max_param_ratio = 0.01`); từ chối giá trị sai; file cấu hình cũ vẫn hợp lệ; `model_spec_version` không đổi khi đổi mục này (tests/unit/test_config_schema.py) [S5]
- [ ] T097 Viết test: `default.yaml` có mục `sensitivity` khớp hợp đồng (tests/unit/test_config_loader.py) [S5]
- [ ] T098 Viết test: `sensitivity.*` đổi sau khi đăng ký thì bị từ chối; thí nghiệm cũ không có khóa này không bị từ chối oan (tests/unit/test_experiments.py) [S5]
- [ ] T099 Viết test kiểm lưới: từ chối `labels.k`, `k` và mọi khóa `labels.*` **trước khi chạy gì**, thông báo nêu lý do (đổi `k` là đổi định nghĩa nhãn); từ chối khóa không thuộc `Params` của phương pháp, giá trị trùng, lưới rỗng (tests/unit/test_sensitivity.py) [S5]
- [ ] T100 Viết test đếm biến thể: lưới 3×2 cho đúng 6 điểm trong `variant_specs`; điểm trùng cấu hình hiện tại hoặc đã đo trước đó không đếm đôi (tests/unit/test_sensitivity.py) [S5]
- [ ] T101 Viết test độ ổn định và overfitting: chuỗi có đỉnh nhọn đơn lẻ và chuỗi phẳng cho `stable_share` và cảnh báo đúng; điểm tốt trong mẫu mà kém ngoài mẫu có cảnh báo “trong mẫu hơn hẳn ngoài mẫu”; số tham số so với số mẫu vượt `max_param_ratio` có cảnh báo; **không** cửa sổ khóa nào được dùng (tests/unit/test_sensitivity.py) [S5]
- [ ] T102 Viết test báo cáo `sensitivity.md`: bảng và cảnh báo theo tham số, số biến thể, khối cảnh báo và tuyên bố miễn trừ (thiếu thì thất bại) (tests/unit/test_sensitivity_report.py) [S5]
- [ ] T103 Viết test CLI `sa sensitivity --experiment ID --grid FILE`: `holdout_usage` không đổi, mọi cửa sổ dùng đều không khóa, `n_variants` của thí nghiệm tăng đúng bằng số điểm lưới có cấu trúc chưa từng đo; từ chối `exploration`; lưới có `k` thì thoát mã 2 và **không ghi gì** vào kho; `--json` hợp lệ (tests/integration/test_cli_sensitivity.py) [S5]
- [ ] T104 Viết test trợ giúp: `sa sensitivity` và các tùy chọn thiếu “EN:” thì thất bại (tests/unit/test_cli_help.py) [S5]
- [ ] T105 Xác nhận test thất bại vì chưa có code của lát F (không sửa file; chạy `uv run pytest` trên T096 đến T104) [S5]

### F2. Code

- [ ] T106 Thêm `SensitivityConfig` và `AppConfig.sensitivity` có mặc định (src/stock_analysis/config/schema.py) [S5]
- [ ] T107 Thêm mục `sensitivity` với giá trị khởi điểm của plan (config/default.yaml) [S5]
- [ ] T108 Thêm mục `sensitivity` vào hợp đồng cấu hình, ghi rõ giá trị là khởi điểm, chưa hiệu chỉnh (specs/001-trend-forecast-poc/contracts/config.md) [S5]
- [ ] T109 Thêm các khóa `sensitivity.*` vào `thresholds_snapshot` và `LATE_KEYS` (src/stock_analysis/pipeline/experiments.py) [S5]
- [ ] T110 Cho `variant_spec` nhận thêm ghi đè tham số của một phương pháp, để tính `model_spec_version` cho từng điểm lưới (src/stock_analysis/cli/composition.py) [S5]
- [ ] T111 Thêm đọc và kiểm tra lưới; chạy từng điểm bằng `run_signals` cho đúng phương pháp bị đổi và gộp với tín hiệu đã ghi của các phương pháp khác; chỉ số trong mẫu và ngoài mẫu; `stable_share`; cảnh báo. Không import adapter (src/stock_analysis/backtest/sensitivity.py) [S5]
- [ ] T112 Thêm heatmap theo tham số (src/stock_analysis/reporting/figures.py) [S5]
- [ ] T113 Thêm template báo cáo độ nhạy (src/stock_analysis/reporting/templates/sensitivity_report.md.j2) [S5]
- [ ] T114 Thêm hàm dựng `sensitivity.md` (src/stock_analysis/reporting/sensitivity_report.py) [S5]
- [ ] T115 Thêm nhánh lưới: chạy `sensitivity`, ghi `metrics.variant_specs` và `metrics.sensitivity` (src/stock_analysis/pipeline/backtest_extras.py) [S5]
- [ ] T116 Thêm đầu vào lưới vào `BacktestRequest` và nhánh lưới của `run_backtest`; từ chối `exploration` và `--open-holdout` (src/stock_analysis/pipeline/backtest.py) [S5]
- [ ] T117 Thêm lệnh `sa sensitivity --experiment ID --grid FILE [--metric] [--json]`, trợ giúp có tiếng Anh, mã thoát theo `contracts/cli.md` (src/stock_analysis/cli/commands/sensitivity.py) [S5]
- [ ] T118 Đăng ký lệnh `sensitivity` (src/stock_analysis/cli/app.py) [S5]
- [ ] T119 Thêm lưới mẫu cho `trend` (`fast`, `slow`) (config/sensitivity.example.yaml) [S5]
- [ ] T120 Kiểm lát F: chạy ruff, mypy và `uv run pytest` trên T096 đến T104 cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`; đo `sa sensitivity` lưới 6 điểm trên dữ liệu mẫu 5 mã và ghi thời gian vào `implement-report.md` (không sửa file mã) [S5]

---

## Phase 7 (lát G): Gắn thí nghiệm với cấu trúc và tài liệu (FR-030)

**Mục đích**: mỗi thay đổi cấu trúc gắn với một thí nghiệm đăng ký trước; đổi cấu trúc sau khi đăng ký thì bị từ chối.

### G1. Test

- [ ] T121 Viết test migration `0010`: nâng từ phiên bản 9 có thí nghiệm, mọi dòng còn nguyên, `registered_spec` rỗng; trigger chặn sửa cột này sau khi đã đăng ký; thí nghiệm `exploration` còn nguyên (tests/contract/test_migrator_0010.py) [S5]
- [ ] T122 Cập nhật số phiên bản schema từ 9 lên 10; tìm bằng `rg "\b9\b"` (tests/unit/test_migrator.py) [S5]
- [ ] T123 Cập nhật số phiên bản schema từ 9 lên 10 (tests/integration/test_cli_config_db.py) [S5]
- [ ] T124 Viết test kho thí nghiệm: `registered_spec` được lưu và đọc lại; sửa sau khi đăng ký bị chặn (tests/contract/test_repository_experiments.py) [S5]
- [ ] T125 Viết test `register_experiment(..., spec_version)` và `require_same_structure`: cấu trúc đang dùng khác `registered_spec` thì bị từ chối và nêu **cả hai mã**; thí nghiệm cũ (cột rỗng) không bị kiểm; `ablation` và `sa sensitivity` từ chối `exploration` (tests/unit/test_experiments.py) [S5]
- [ ] T126 Viết test CLI: `sa experiment new --analyzers a,b,c` đăng ký cấu trúc ứng viên mà không sửa cấu hình; id lạ thì thoát mã 2; `sa experiment show` in `registered_spec` và số biến thể (tests/integration/test_cli_experiment.py) [S5]
- [ ] T127 Viết test trợ giúp: `sa experiment new --analyzers` thiếu “EN:” thì thất bại (tests/unit/test_cli_help.py) [S5]
- [ ] T128 Xác nhận test thất bại vì chưa có migration `0010` và `registered_spec` (không sửa file; chạy `uv run pytest` trên T121 đến T127) [S5]

### G2. Code

- [ ] T129 Thêm cột `experiments.registered_spec TEXT` (cho phép rỗng) và trigger không cho sửa sau khi đăng ký (src/stock_analysis/adapters/storage/sqlite/migrations/0010_experiment_spec.sql) [S5]
- [ ] T130 Thêm `Experiment.registered_spec` (src/stock_analysis/core/models.py) [S5]
- [ ] T131 Lưu và đọc `registered_spec` (src/stock_analysis/adapters/storage/sqlite/experiments.py) [S5]
- [ ] T132 Thêm `spec_version` vào `register_experiment` và hàm `require_same_structure` (src/stock_analysis/pipeline/experiments.py) [S5]
- [ ] T133 Gọi `require_same_structure` ở `run_backtest`, cùng kiểu với kiểm ngưỡng (src/stock_analysis/pipeline/backtest.py) [S5]
- [ ] T134 Thêm `sa experiment new --analyzers`; `sa experiment show` in `registered_spec` và số biến thể; trợ giúp có tiếng Anh (src/stock_analysis/cli/commands/experiment.py) [S5]
- [ ] T135 Rà `contracts/analysis-methods.md` so với mã thật của `volume_wyckoff` và `patterns` (mặc định, mã lý do) và sửa chỗ lệch; phần `quant` bổ sung ở lát D (specs/002-daily-evaluation-dashboard/contracts/analysis-methods.md) [S5]
- [ ] T136 Viết `contracts/validation.md`: khung JSON và báo cáo của `--ablation` và `sa sensitivity`, mã thoát, quy tắc kiểm định (specs/002-daily-evaluation-dashboard/contracts/validation.md) [S5]
- [ ] T137 Cập nhật thực thể mới: `registered_spec`, `signals.parquet`, các khóa mới của `metrics.json` (specs/002-daily-evaluation-dashboard/data-model.md) [S5]
- [ ] T138 Thêm kịch bản chạy ablation và độ nhạy (specs/002-daily-evaluation-dashboard/quickstart.md) [S5]
- [ ] T139 Ghi các thay đổi của đợt (phần về `model_spec_version` của lát D viết ở lát D, không ghi trùng) (CHANGELOG.md) [S5]
- [ ] T140 Thêm mục “Đánh giá phương pháp”: đăng ký thí nghiệm, chạy ablation, đọc báo cáo, bật phương pháp sau khi `accepted` (docs/operations.md) [S5]
- [ ] T141 Kiểm lát G: chạy ruff, mypy và `uv run pytest` trên T121 đến T127 cùng `test_architecture.py`, `test_docstrings.py`; chạy lại `test_cli_run.py`, `test_rerun.py`, `test_report_step.py`, `test_cli_run_loop.py` (lát này đụng cấu hình và `pipeline/backtest.py`) (không sửa file) [S5]

---

## Phase 8 (lát D): Đặc trưng thống kê và `quant` — **đổi `model_spec_version` một lần** (FR-025, FR-026, F4.06, F5.07)

**Mục đích**: thêm phương pháp `quant` (tắt) cùng 7 chỉ báo thống kê. Đăng ký 7 chỉ báo làm đổi `model_spec_version` của cấu hình mặc định (chỗ #10 của plan). Dự báo thật trước lát này vẫn được chấm riêng, scorecard tách làm hai. **Chỉ nhập lát này vào nhánh đang chạy trên máy chủ sau khi chủ dự án chấp nhận việc tách.**

### D1. Test

- [ ] T142 Viết test chỉ báo `log_return`, `moments` (skew, kurt cuốn), `acf` (một độ trễ mỗi lần gọi), `zscore`, `ewma_vol`: giá trị tham chiếu tính tay trên chuỗi nhỏ; chưa đủ phiên thì không trả giá trị (tests/unit/test_stat_features.py) [S5]
- [ ] T143 Viết test `linreg` (độ dốc, R², t của độ dốc; so với `numpy.polyfit` hoặc phép tính tay) và `hurst` (R/S, cửa sổ ≥ 100): bước ngẫu nhiên quanh 0,5, chuỗi xu hướng trên 0,5, chuỗi hồi quy về trung bình dưới 0,5, trong dung sai (tests/unit/test_stat_features.py) [S5]
- [ ] T144 Viết test `adf_statistic` và bảng giá trị tới hạn MacKinnon: giá trị tính tay; phân biệt được bước ngẫu nhiên với AR(1) dừng (vượt hay không vượt giá trị tới hạn 5%); số độ trễ cố định theo tham số (tests/unit/test_stationarity.py) [S5]
- [ ] T145 Viết test hàm hai chuỗi: `align_on_common_days` chỉ lấy ngày chung và không điền; `relative_strength`, `rolling_beta`, `rolling_corr` so với `numpy.corrcoef` và phép tính tay; **test cắt riêng**: đổi dữ liệu sau `t` thì kết quả tại `t` không đổi (tests/unit/test_relative.py) [S5]
- [ ] T146 Viết test: `QuantParams` có mặc định khớp hợp đồng, từ chối giá trị sai, có trong `BUILTIN_ANALYZER_PARAMS` (tests/unit/test_config_schema.py) [S5]
- [ ] T147 Viết test `quant` — chế độ: Hurst > 0,55 theo dấu độ dốc hồi quy với độ mạnh theo R²; Hurst < 0,45 **và** chuỗi dừng thì z ≤ −2 là tăng, z ≥ 2 là giảm; còn lại không có ý kiến (tests/unit/test_quant_analyzer.py) [S5]
- [ ] T148 Viết test `quant` — phụ trợ và cô lập: biến động EWMA cao hơn mức thường lệ thì giảm độ tin cậy, không đổi hướng; RS so với VNINDEX chỉ là chứng cứ phụ; thiếu VNINDEX thì không lỗi và ghi rõ; lỗi được cô lập (tests/unit/test_quant_analyzer.py) [S5]
- [ ] T149 Mở rộng test mã model spec: (i) có và không có mục `quant` tắt, cùng registry, cùng `model_spec_version`; (ii) lấy `component_versions` mặc định rồi tính lại với bản sao registry đã bỏ đúng 7 chỉ báo (dùng `monkeypatch`, hoàn lại registry theo cách `tests/helpers/plugins.py`): phần chênh phải **đúng bằng 7 mục `id@version`** đó và `model_spec_version` hai bên khác nhau (tests/unit/test_default_config.py) [S5]
- [ ] T150 Viết test đổi model spec (tiêu chí 5): lưu và chấm dự báo dưới spec A, bật `volume_wyckoff` (spec B), chạy tiếp; kết quả của A vẫn được chấm; scorecard của A và B tách riêng (`scoring_rows(model_spec_version=…)`); `n_variants` tăng (tests/integration/test_spec_change_scoring.py) [S5]
- [ ] T151 Mở rộng test đổi model spec cho lát D: (i) spec đổi chỉ vì đăng ký chỉ báo vẫn cho scorecard tách riêng, spec mới chưa có dải kỳ vọng và scorecard vẫn tạo được; (ii) `SessionState.facts(phiên, spec_mới)` cho phiên đã có dự báo dưới spec cũ thì coi là chưa xong, và `decide` trước hạn trả `run` (ghim hành vi mà quy trình “triển khai vào ngày nghỉ” dựa vào) (tests/integration/test_spec_change_scoring.py) [S5]
- [ ] T152 Cập nhật danh sách phương pháp, cờ `enabled` và số chỉ báo cho các test của `plugins list` (tests/integration/test_cli_plugins.py) [S5]
- [ ] T153 Thêm test golden cho `analyzer:quant` và 7 khóa `indicator:*` (tests/golden/test_golden.py) [S5]
- [ ] T154 Xác nhận test thất bại vì chưa có 7 chỉ báo và `quant` (không sửa file; chạy `uv run pytest` trên T142 đến T153, kể cả `tests/lookahead/test_indicators.py`) [S5]

### D2. Code

- [ ] T155 Thêm và đăng ký chỉ báo `log_return`, `moments`, `acf`, `hurst`, `zscore`, `linreg`, `ewma_vol`: tính cuốn, chỉ dùng dữ liệu đến dòng hiện tại (src/stock_analysis/indicators/stat_features.py) [S5]
- [ ] T156 Thêm `adf_statistic` (hồi quy `numpy`, độ trễ cố định theo tham số) và bảng giá trị tới hạn MacKinnon 1%, 5%, 10%; không có p-value (src/stock_analysis/indicators/stationarity.py) [S5]
- [ ] T157 Thêm hàm thuần hai chuỗi `align_on_common_days`, `relative_strength`, `rolling_beta`, `rolling_corr`; **không** đăng ký như chỉ báo (src/stock_analysis/indicators/relative.py) [S5]
- [ ] T158 Thêm `QuantParams` và đưa vào `BUILTIN_ANALYZER_PARAMS` (src/stock_analysis/config/schema.py) [S5]
- [ ] T159 Thêm phương pháp `quant`: chế độ theo Hurst và ADF, EWMA thay GARCH, RS so với VNINDEX là chứng cứ phụ; khai báo `REASON_CODES` (src/stock_analysis/analyzers/quant.py) [S5]
- [ ] T160 Thêm mẫu câu tiếng Việt cho mọi mã lý do của `quant` (src/stock_analysis/locales/vi.yaml) [S5]
- [ ] T161 Thêm mẫu câu tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S5]
- [ ] T162 Thêm `{id: quant, enabled: false, weight: 1.0, ...}` (config/default.yaml) [S5]
- [ ] T163 Thêm mục `quant` vào hợp đồng cấu hình (specs/001-trend-forecast-poc/contracts/config.md) [S5]
- [ ] T164 Bổ sung phần `quant` vào hợp đồng phương pháp theo mã thật: định nghĩa đặc trưng, ADF, giới hạn đã biết so với `statsmodels` (specs/002-daily-evaluation-dashboard/contracts/analysis-methods.md) [S5]
- [ ] T165 Tạo lại bản lưu golden; thêm `analyzer:quant` và 7 khóa `indicator:*`, `forecast.version` đổi (tests/golden/expected.json) [S5]
- [ ] T166 So `values` của `forecast` và bốn `analyzer:` cũ giữa `git show HEAD:tests/golden/expected.json` và bản mới bằng `differences()`; kết quả **phải rỗng**; ghi vào `implement-report.md` (không sửa file mã) [S5]
- [ ] T167 Ghi vào `CHANGELOG.md`: từ lát D, `model_spec_version` đổi một lần có chủ đích; dự báo thật trước đó vẫn được chấm riêng; scorecard tách làm hai; spec mới chưa có dải kỳ vọng đến lần `sa backtest` đầu; không gộp thống kê hai spec (CHANGELOG.md) [S5]
- [ ] T168 Ghi vào `docs/operations.md` quy trình triển khai lát D: vào ngày nghỉ, trước giờ mở cửa phiên kế tiếp, chạy `sa run auto` một lần rồi kiểm tra; nêu rủi ro dự báo thứ hai cho cùng phiên hoặc “Bị lỡ” oan nếu triển khai giữa phiên; chạy `sa backtest` dưới spec mới để có dải kỳ vọng (docs/operations.md) [S5]
- [ ] T169 Kiểm lát D: chạy ruff, mypy (strict cho `analyzers`, `indicators`) và `uv run pytest` trên T142 đến T153 cùng `tests/lookahead`, `test_locales.py`, `test_architecture.py`, `test_docstrings.py`; đo một lần chạy hằng ngày cho 5 mã với **cả ba phương pháp mới bật**, theo cách `test_evaluate_performance.py`: phải dưới 5 phút (SC-008); ghi thời gian vào `implement-report.md` (không sửa file mã) [S5]

---

## Phase 9: Hoàn thiện

- [ ] T170 Rà phần chưa làm của đợt và ghi vào báo cáo: mùa vụ, Diebold–Mariano, GARCH; các lệch so với `features.md` (ADF tự cài, EWMA thay GARCH) cần chủ dự án duyệt (specs/002-daily-evaluation-dashboard/implement-report.md) [S5]
- [ ] T171 Chạy ruff, mypy và `uv run pytest` trên mọi file test của đợt cùng `tests/unit/test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`; xác nhận mọi test hiện có xanh khi ba phương pháp mới đang tắt và `uv.lock` không đổi (không sửa file) [S5]

---

## Phụ thuộc giữa các lát

| Lát | Cần xong trước | Ghi chú |
|---|---|---|
| Phase 1 (T001) | — | Làm trước mọi test của phương pháp |
| A | — | Hàm thuần, độc lập |
| B | A | Dùng `significance.py` cho p-value |
| C | B, T001 | Đo bằng ablation |
| E | B, C | Dùng `pattern_stats` và `significance.py`; cùng quy trình golden với C |
| F | B | Dùng `run_signals` và `variant_specs` |
| G | B, F | `require_same_structure` cần `run_backtest` đã có nhánh ablation và lưới |
| D | Tất cả lát trên | **Đổi `model_spec_version`**; nhóm commit riêng; bỏ riêng được |
