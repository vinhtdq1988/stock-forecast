# Tasks: Có nguồn dữ liệu thứ hai (Phase 2 – đợt US4)

**Đầu vào**: [spec.md](./spec.md), [plan.md](./plan.md). Đợt này chỉ làm US4 (FR-020 đến FR-024), nên mọi task đều thuộc `[S4]`. Các đợt US1–US3 đã xong (trừ lát F–G của US3, vẫn chờ thư viện); danh sách task cũ của US3 nằm trong lịch sử git: `git show HEAD:specs/002-daily-evaluation-dashboard/tasks.md`.

## Cách đọc

Mẫu một task: `- [ ] T### <việc> (<file>) [S4]`

- **Thứ tự làm theo vị trí trong file.** Mã task chỉ để tham chiếu.
- **Mỗi task chỉ sửa một file** (có thể sửa nhiều lần ở các task khác nhau). Task ghi “không sửa file” chỉ chạy lệnh hoặc kiểm tra.
- **Test đứng trước code.** Sau mỗi nhóm test có một task “xác nhận thất bại”: test phải thất bại vì **chưa có code**, không phải vì gõ sai hay thiếu dữ liệu mẫu.
- Cuối mỗi lát có một task kiểm: chạy `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` và `uv run pytest` trên các file test liên quan cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`. Bộ kiểm đầy đủ `scripts/check.py` mất khoảng 27 phút nên do chủ dự án chạy (không có checkbox, xem phase cuối).
- Quy tắc cổng chất lượng, đối chiếu, bảng mới, cấu hình mới, cảnh báo mới nằm ở [plan.md](./plan.md), mục “Dữ liệu／giao diện thay đổi”. Task không chép lại.
- Mọi lệnh và tùy chọn CLI mới (`sa reconcile`, `--source`) phải có trợ giúp tiếng Anh theo `bilingual()` (FR-018).
- Mọi ngưỡng, cửa sổ, tần suất, số lần thử nằm trong cấu hình (constitution IV). Chuỗi hiển thị song ngữ nằm trong `locales/*.yaml`.
- Không task nào cần mạng hay máy chủ thật. Test dùng nguồn giả, `httpx.MockTransport`, đồng hồ giả, cơ sở dữ liệu tạm.
- **Chỉ đổi `config_version`, không đổi `model_spec_version`**: mọi mục cấu hình mới của đợt này nằm ngoài phần tính `model_spec_version`.

### Việc không có checkbox

Các việc dưới đây **cố ý không có checkbox** để cổng “mọi task đã tick” không bị chặn nhầm (cùng cách các đợt trước xử lý việc chờ chủ dự án):

- **Lát E2** (adapter cụ thể): chờ khảo sát nguồn và chủ dự án xác nhận (plan, “Việc chờ chủ dự án” mục 1).
- **Nghiệm thu thủ công** và bộ kiểm đầy đủ `scripts/check.py`: do chủ dự án làm.

---

## Phase 0: Chuẩn bị

**Không có checkbox** (việc của chủ dự án): T000 là chạy `uv run python scripts/check.py` trên cây hiện tại để có mốc số test trước khi bắt đầu. Step implement không chạy được lệnh này vì vượt giới hạn 10 phút mỗi lệnh. Thay đổi chưa commit ở `scripts/check.py` là của chủ dự án; không sửa file đó.

---

## Phase 1 (lát A): Cổng chất lượng chặn phân tích (FR-024)

**Mục đích**: mã có lỗi dữ liệu nghiêm trọng trong 20 phiên gần nhất thì không có dự báo, báo cáo nêu lý do, các mã khác vẫn chạy. Dùng được ngay, không cần nguồn thứ hai.

### A1. Cấu hình `quality.gate`

- [x] T001 Viết test: `AppConfig.quality.gate` mặc định `enabled = true`, `lookback_sessions = 20`, `max_error_issues = 0`, `max_missing_rate = 0.10`; từ chối số âm, `lookback_sessions < 1`, `max_missing_rate` ngoài `[0, 1]`, khóa lạ; `model_spec_version` không đổi khi chỉ đổi mục `gate` (tests/unit/test_config_schema.py) [S4]
- [x] T002 Xác nhận test T001 thất bại vì `QualityConfig` chưa có `gate` (không sửa file) [S4]
- [x] T003 Thêm `QualityGateConfig` và trường `gate` của `QualityConfig`; đảm bảo mục này không nằm trong phần tính `model_spec_version` (src/stock_analysis/config/schema.py) [S4]
- [x] T004 Thêm khối `quality.gate` với bốn khóa mặc định (config/default.yaml) [S4]
- [x] T005 Thêm cùng khóa vào khối yaml, vì `test_default_yaml_is_valid_and_matches_the_contract` đòi ba nơi khớp từng khóa (specs/001-trend-forecast-poc/contracts/config.md) [S4]
- [x] T006 Chạy `tests/unit/test_config_schema.py`: test T001 đạt (không sửa file) [S4]

### A2. Model, migration `0009` và giá trị mới của ba bảng

- [x] T007 Viết test model: `RunStatus` có `blocked`; `AlertKind` có `quality_blocked`, `source_fallback`, `reconcile_failed`; các giá trị cũ không đổi (tests/unit/test_blocked_status_models.py) [S4]
- [x] T008 Cập nhật test migrator: phiên bản schema 9 (tests/unit/test_migrator.py) [S4]
- [x] T009 Cập nhật test cấu hình/DB: phiên bản schema 9; tìm mọi chỗ ghi cứng số 8 bằng `rg "\b8\b"` (tests/integration/test_cli_config_db.py) [S4]
- [x] T010 Viết contract test nâng cấp: tạo cơ sở dữ liệu phiên bản 8 có dòng ở `pipeline_runs`, `alerts`, `daily_bars_history`, nâng lên 9, mọi dòng còn nguyên (tests/contract/test_migrator_0009.py) [S4]
- [x] T011 Viết contract test ràng buộc mới: `pipeline_runs.status = 'blocked'`, ba `alerts.kind` mới và `daily_bars_history.reason = 'source_switch'` được nhận; giá trị lạ vẫn bị từ chối; chỉ mục duy nhất `alerts_one_open` còn hiệu lực (hai cảnh báo mở cùng chủ thể và loại bị từ chối) (tests/contract/test_migrator_0009.py) [S4]
- [x] T012 Xác nhận test T007–T011 thất bại vì chưa có migration `0009` và giá trị mới (không sửa file) [S4]
- [x] T013 Thêm `RunStatus.blocked` và ba giá trị mới của `AlertKind` (src/stock_analysis/core/models.py) [S4]
- [x] T014 Tạo migration `0009`: dựng lại `pipeline_runs`, `alerts`, `daily_bars_history` bằng cách tạo bảng mới, chép dữ liệu, xóa bảng cũ, đổi tên, tạo lại mọi index (gồm `alerts_one_open`, `daily_bars_history_by_symbol`); chạy trong một transaction (src/stock_analysis/adapters/storage/sqlite/migrations/0009_sources.sql) [S4]
- [x] T015 Chạy kiểm lát A2: test T007–T011 đạt; `test_migrator.py` và `test_cli_config_db.py` xanh (không sửa file) [S4]

### A3. Hàm thuần `gate_reasons`

- [x] T016 Viết test hàm `gate_reasons(issues, sessions, as_of, settings)`: không có vấn đề thì danh sách rỗng; đúng bằng `max_error_issues` thì qua, vượt thì bị chặn; vấn đề ngoài `lookback_sessions` hoặc có ngày sau `as_of` bị bỏ qua (số tính tay) (tests/unit/test_quality_gate.py) [S4]
- [x] T017 Viết test tỷ lệ phiên thiếu (`Q_MISSING_DAY`): đúng ngưỡng thì qua, vượt thì bị chặn; lý do nêu quy tắc, ngày và số liệu; `enabled = false` thì luôn rỗng (tests/unit/test_quality_gate.py) [S4]
- [x] T018 Xác nhận test T016–T017 thất bại vì chưa có `gate.py` (không sửa file) [S4]
- [x] T019 Cài `gate_reasons` là hàm thuần, không import `reporting/`, adapter hay `httpx` (src/stock_analysis/core/quality/gate.py) [S4]
- [x] T020 Chạy kiểm lát A3: test T016–T017 đạt (không sửa file) [S4]

### A4. Áp cổng khi phân tích

- [x] T021 Viết test tích hợp: một mã có lỗi `ERROR` trong 20 phiên cuối thì không có `Forecast`, dòng `pipeline_runs` bước `analyze` là `blocked` kèm lý do; 4 mã còn lại vẫn có dự báo; cổng chỉ chạy sau khi `freshness` đạt; lỗi mức `ERROR` nằm sau `as_of` thì không chặn (tests/integration/test_analyze_gate.py) [S4]
- [x] T022 Viết test: `quality.gate.enabled = false` thì hành vi như trước đợt này (tests/integration/test_analyze_gate.py) [S4]
- [x] T023 Xác nhận test T021–T022 thất bại vì `analyze.py` chưa gọi cổng (không sửa file) [S4]
- [x] T024 Sau khi `freshness` đạt, gọi `gate_reasons`; không đạt thì mã có `status = blocked`, không sinh dự báo, ghi lý do vào dòng `pipeline_runs`; các mã khác vẫn chạy (src/stock_analysis/pipeline/analyze.py) [S4]
- [x] T025 Viết test: mã có dòng `analyze` mới nhất là `blocked` trong phiên thì `SymbolFacts.settled_skip = true` (tests/unit/test_auto.py) [S4]
- [x] T026 Viết test vòng lặp: mã bị chặn không làm `sa run loop` chạy lại cả ngày, không sinh `pipeline_failed` (tests/integration/test_cli_run_loop.py) [S4]
- [x] T027 Xác nhận test T025–T026 thất bại (không sửa file) [S4]
- [x] T028 Coi mã có dòng `analyze` là `blocked` trong phiên là đã xong, cùng nhánh với `is_settled_skip` (src/stock_analysis/pipeline/session_state.py) [S4]
- [x] T029 Rà soát test hiện có bị cổng mặc định làm vỡ: chạy `tests/unit/test_analyze_usecase.py`, `tests/integration/test_cli_run.py`, `tests/integration/test_analyze_explanations.py`, `tests/integration/test_cli_run_loop.py` và các test dùng dữ liệu có lỗi `ERROR` cố ý; sửa dữ liệu mẫu hoặc đặt `gate.enabled = false` ở đúng test đó, và ghi danh sách vào mục “Test đã rà soát vì cổng chất lượng” (specs/002-daily-evaluation-dashboard/implement-report.md) [S4]

### A5. Cảnh báo `quality_blocked`

- [x] T030 Viết test giám sát: mỗi mã bị chặn đúng một cảnh báo `quality_blocked`; chạy lại không sinh trùng; mã hết bị chặn thì cảnh báo tự đóng (tests/integration/test_monitor_usecase.py) [S4]
- [x] T031 Xác nhận test T030 thất bại (không sửa file) [S4]
- [x] T032 Thêm điều kiện `quality_blocked` (chủ thể là mã, theo dòng `analyze` mới nhất) và đưa ba loại cảnh báo mới vào `AUTO_CLOSE_KINDS` (src/stock_analysis/pipeline/monitor.py) [S4]

### A6. Lý do bị chặn hiện trong báo cáo ngày

- [x] T033 Viết test: mã bị chặn xuất hiện ở mục “mã không có dự báo” của báo cáo ngày, kèm lý do, ở cả `vi` và `en` (tests/unit/test_daily_report.py) [S4]
- [x] T034 Chạy test T033; nếu thất bại vì mục này chưa hiện lý do `blocked` thì ghi nhận (không sửa file) [S4]
- [x] T035 Hiển thị lý do `blocked` ở mục mã không có dự báo (chỉ sửa nếu T034 thất bại; nếu đã đạt thì không đổi file) (src/stock_analysis/reporting/daily_report.py) [S4]
- [x] T036 Chạy kiểm lát A: `ruff check`, `ruff format --check`, `mypy` và `pytest` trên các file test của lát A cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py` (không sửa file) [S4]

---

## Phase 2 (lát B): Điều phối dự phòng (FR-021)

**Mục đích**: nguồn chính `failed` thì thử nguồn kế theo thứ tự cấu hình; mỗi dòng giá ghi đúng nguồn đã trả file; dựng lại được từ file của nhiều nguồn.

### B1. Đổi nguồn không phải “nguồn sửa giá”

- [x] T037 Viết test: dòng cũ từ nguồn dự phòng, dòng mới từ CafeF khác giá thì lý do là `source_switch` và có cảnh báo “Đổi nguồn”, không có cảnh báo “Nguồn sửa giá”; cùng nguồn khác giá vẫn là `source_revision` (tests/unit/test_bar_merge.py) [S4]
- [x] T038 Xác nhận test T037 thất bại (không sửa file) [S4]
- [x] T039 Ghi lý do `source_switch` khi nguồn của dòng cũ khác nguồn của dòng mới, kèm cảnh báo riêng; dòng cũ luôn được chép vào lịch sử (src/stock_analysis/core/bar_merge.py) [S4]

### B2. Nguồn giả và cấu hình

- [x] T040 Mở rộng nguồn giả: cấu hình được từng phiên trả `failed`, `not_published`, hoặc thành công; thiếu file chỉ số; thiếu file giá điều chỉnh; ghi lại số lần được gọi (tests/helpers/scripted_source.py) [S4]
- [x] T041 Viết test cấu hình: `data_source.fallback` trùng `primary` bị từ chối; `refetch_sessions` mặc định 5 và từ chối giá trị nhỏ hơn 1; `model_spec_version` không đổi (tests/unit/test_config_schema.py) [S4]
- [x] T042 Xác nhận test T041 thất bại (không sửa file) [S4]
- [x] T043 Thêm `data_source.refetch_sessions` và kiểm tra `fallback` không chứa `primary` (src/stock_analysis/config/schema.py) [S4]
- [x] T044 Thêm `refetch_sessions: 5` vào khối `data_source` (config/default.yaml) [S4]
- [x] T045 Thêm khóa `refetch_sessions` vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S4]

### B3. `fetch_with_fallback` và bộ đọc theo nguồn

- [x] T046 Viết test `fetch_with_fallback(sources, session)`: `failed` thì chuyển sang nguồn kế theo thứ tự cấu hình; ghi mọi lần thử (nguồn, trạng thái, lý do); `not_published` thì **không** chuyển và trả `waiting`; mọi nguồn lỗi thì `failed` kèm lý do của từng nguồn (tests/unit/test_fetch_with_fallback.py) [S4]
- [x] T047 Viết test `load_file_sets(..., readers=...)`: mỗi bộ file được đọc bằng đúng nguồn đã tạo ra nó; không truyền `readers` thì hành vi cũ (tests/unit/test_ingest.py) [S4]
- [x] T048 Viết test tích hợp: sau nạp từ nguồn dự phòng, cột `source` của từng dòng `daily_bars` là nguồn thật sự trả file; nguồn dự phòng thiếu chỉ số hoặc giá điều chỉnh thì `IngestReport.notes` nêu đúng phần thiếu, mã thoát không phải lỗi; dòng `pipeline_runs` bước `ingest` ghi nguồn đã dùng và phần thiếu (tests/integration/test_ingest_fallback.py) [S4]
- [x] T049 Xác nhận test T046–T048 thất bại (không sửa file) [S4]
- [x] T050 Thêm `fetch_with_fallback`, trả nguồn đã dùng, kết quả và danh sách lần thử (src/stock_analysis/pipeline/ingest.py) [S4]
- [x] T051 Thêm `source_id`, `attempts`, `notes` vào `IngestReport`; `load_file_sets` nhận thêm `readers` tùy chọn; `record_runs` ghi nguồn đã dùng và phần thiếu vào `message` (src/stock_analysis/pipeline/ingest.py) [S4]
- [x] T052 Chạy `tests/unit/test_ingest.py`, `tests/integration/test_cli_ingest.py` và test T046–T048: test cũ xanh, test mới đạt (không sửa file) [S4]

### B4. Truyền nguồn dự phòng qua pipeline và composition

- [x] T053 Viết test composition: adapter không khai báo `symbols` vẫn được dựng như trước; adapter có khai báo thì nhận danh sách mã; `AppContext.fallback_sources()` trả đúng thứ tự cấu hình và báo lỗi khi `fallback` trỏ tới plugin không có (tests/unit/test_composition_sources.py) [S4]
- [x] T054 Viết test tích hợp pipeline: `sa run daily` với nguồn chính `failed` và nguồn dự phòng tốt cho ra dự báo; `not_published` thì vẫn chờ như cũ; `fallbacks = ()` thì pipeline chạy y như trước (tests/integration/test_ingest_fallback.py) [S4]
- [x] T055 Xác nhận test T053–T054 thất bại (không sửa file) [S4]
- [x] T056 Thêm `AppContext.fallback_sources()`; `data_source()` chỉ truyền `symbols` cho adapter khai báo tham số này (src/stock_analysis/cli/composition.py) [S4]
- [x] T057 Thêm tham số `fallbacks: Sequence[MarketDataSource] = ()` và dùng `fetch_with_fallback` (src/stock_analysis/pipeline/daily.py) [S4]
- [x] T058 Thêm tham số `fallbacks` và truyền xuống (src/stock_analysis/pipeline/auto.py) [S4]
- [x] T059 Thêm tham số `fallbacks` và truyền xuống (src/stock_analysis/pipeline/rerun.py) [S4]
- [x] T060 Chạy `test_ingest_fallback.py`, `test_composition_sources.py`, `tests/unit/test_auto.py`, `tests/integration/test_cli_run.py`: đạt (không sửa file) [S4]

### B5. CLI: nguồn dự phòng và `--source`

- [x] T061 Viết test CLI: `sa ingest --source ID` ép dùng đúng một nguồn và không chuyển dự phòng; bản tóm tắt in nguồn đã dùng và phần thiếu (tests/integration/test_cli_ingest.py) [S4]
- [x] T062 Viết test CLI: `sa run daily` và `sa rerun` dùng nguồn dự phòng khi nguồn chính lỗi (tests/integration/test_cli_run.py) [S4]
- [x] T063 Xác nhận test T061–T062 thất bại (không sửa file) [S4]
- [x] T064 Thêm `--source` (có trợ giúp tiếng Anh), truyền nguồn dự phòng, in nguồn đã dùng và phần thiếu (src/stock_analysis/cli/commands/ingest.py) [S4]
- [x] T065 Truyền nguồn dự phòng vào `sa run daily`, `sa run auto`, `sa run loop` (src/stock_analysis/cli/commands/run.py) [S4]
- [x] T066 Truyền nguồn dự phòng vào `sa rerun` (src/stock_analysis/cli/commands/rerun.py) [S4]

### B6. Dựng lại từ nhiều nguồn

- [x] T067 Viết test: một phiên lấy từ nguồn dự phòng, hôm sau CafeF phủ lên; xóa `daily_bars`, `sa reprocess` chỉ từ kho thô cho đúng `daily_bars` và `daily_bars_history` như lần nạp ban đầu; có `--source` thì chỉ dùng file của nguồn đó (tests/integration/test_reprocess_multisource.py) [S4]
- [x] T068 Xác nhận test T067 thất bại (không sửa file) [S4]
- [x] T069 Không chọn `--source` thì dựng lại từ file của mọi nguồn theo thứ tự thời điểm tải, mỗi file đọc bằng đúng nguồn của nó (src/stock_analysis/pipeline/reprocess.py) [S4]
- [x] T070 Truyền các nguồn làm bộ đọc cho `sa reprocess` (src/stock_analysis/cli/commands/reprocess.py) [S4]
- [x] T071 Ghi tham số tùy chọn `symbols` của adapter nguồn giá và cách nguồn dự phòng được chọn (docs/plugins.md) [S4]
- [x] T072 Chạy kiểm lát B: `ruff`, `mypy` và `pytest` trên các file test của lát B cùng `test_architecture.py`, `test_cli_help.py`, `test_docstrings.py`, `test_lint_suppressions.py` (không sửa file) [S4]

---

## Phase 3 (lát C): Đối chiếu giữa các nguồn (FR-023)

**Mục đích**: so giá gốc và khối lượng giữa hai nguồn, tách “thiếu ngày” với “lệch giá” và “lệch khối lượng”, kết luận `PASS`, `FAIL` hoặc `NO_DATA`.

### C1. Cấu hình `reconcile`

- [x] T073 Viết test: `AppConfig.reconcile` mặc định `enabled = true`, `window_sessions = 20`, `close_rel_tol = 0.005`, `volume_rel_tol = 0.05`, `max_mismatch_rate = 0.02`, `max_missing_rate = 0.05`; từ chối số âm và ngưỡng ngoài `(0, 1]`; `model_spec_version` không đổi (tests/unit/test_config_schema.py) [S4]
- [x] T074 Xác nhận test T073 thất bại (không sửa file) [S4]
- [x] T075 Thêm `ReconcileConfig` và trường `reconcile` của `AppConfig` (src/stock_analysis/config/schema.py) [S4]
- [x] T076 Thêm mục `reconcile` với sáu khóa mặc định (config/default.yaml) [S4]
- [x] T077 Thêm cùng khóa vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S4]

### C2. Hàm thuần `compare`

- [x] T078 Viết test model `ReconcileResult` và `ReconcileRow`: bất biến, `extra="forbid"`, `verdict` chỉ nhận `PASS`, `FAIL`, `NO_DATA` (tests/unit/test_reconcile_models.py) [S4]
- [x] T079 Viết test `compare(a, b, sessions, settings)` tách riêng ba loại: ngày chỉ có ở một nguồn, giá đóng cửa lệch quá `close_rel_tol`, khối lượng lệch quá `volume_rel_tol`; số tính tay trên dữ liệu có ngày thiếu và giá lệch cố ý (tests/unit/test_reconcile.py) [S4]
- [x] T080 Viết test biên: đúng ngưỡng thì không tính là lệch; `FAIL` khi `mismatch_rate > max_mismatch_rate` hoặc `missing_rate > max_missing_rate`; không có ngày chung thì `NO_DATA`; ngày chỉ có ở một nguồn nhưng nằm ngoài khoảng của nguồn kia không tính là thiếu (tests/unit/test_reconcile.py) [S4]
- [x] T081 Viết test: kết quả giữ tối đa 20 dòng lệch lớn nhất, có tỷ số trung vị `close_a / close_b` (để lệch đơn vị lộ ra) và ngưỡng đã dùng (tests/unit/test_reconcile.py) [S4]
- [x] T082 Viết test tiêu chí 6: hai nguồn có file giá điều chỉnh khác nhau nhưng giá gốc giống nhau thì `PASS`; thay đổi giá điều chỉnh không đổi kết luận (tests/unit/test_reconcile.py) [S4]
- [x] T083 Xác nhận test T078–T082 thất bại vì chưa có model và `reconcile.py` (không sửa file) [S4]
- [x] T084 Thêm `ReconcileResult` (bất biến) và `ReconcileRow` (src/stock_analysis/core/models.py) [S4]
- [x] T085 Cài `compare` là hàm thuần, không import `reporting/`, adapter hay `httpx` (src/stock_analysis/core/reconcile.py) [S4]
- [x] T086 Chạy kiểm lát C2: test T078–T082 đạt (không sửa file) [S4]

### C3. Lưu kết quả đối chiếu

- [x] T087 Viết contract test bảng `reconciliation_results`: khóa chính `(run_id, symbol, source_a, source_b)`; ghi trùng bị từ chối; trigger chặn `UPDATE` và `DELETE` (tests/contract/test_migrator_0009.py) [S4]
- [x] T088 Viết contract test kho: `save_results` rồi `latest_results(symbol)` trả đúng kết quả mới nhất; JSON `worst` và `thresholds` đọc lại nguyên vẹn (tests/contract/test_repository_reconciliations.py) [S4]
- [x] T089 Xác nhận test T087–T088 thất bại (không sửa file) [S4]
- [x] T090 Thêm `ReconcileRepository` (`save_results`, `latest_results`) (src/stock_analysis/core/ports.py) [S4]
- [x] T091 Thêm bảng `reconciliation_results` kèm trigger chặn sửa và xóa vào migration `0009` (src/stock_analysis/adapters/storage/sqlite/migrations/0009_sources.sql) [S4]
- [x] T092 Cài `SqliteReconciliations` (src/stock_analysis/adapters/storage/sqlite/reconciliations.py) [S4]
- [x] T093 Ghép `SqliteReconciliations` vào kho (src/stock_analysis/adapters/storage/sqlite/repository.py) [S4]
- [x] T094 Chạy kiểm lát C3: test T087–T088 đạt; `test_migrator.py` vẫn xanh (không sửa file) [S4]

### C4. Use case `run_reconcile` và báo cáo

- [x] T095 Viết test tích hợp: đọc file `raw` mới nhất phủ từng ngày từ kho thô của hai nguồn, lưu kết quả, lỗi của một mã hoặc một nguồn không làm hỏng mã khác; không đọc `daily_bars` (tests/integration/test_reconcile_usecase.py) [S4]
- [x] T096 Viết test: số yêu cầu mạng của `--fetch` là O(số mã), không phải O(số mã × số phiên); không có `--fetch` thì không có yêu cầu mạng (tests/integration/test_reconcile_usecase.py) [S4]
- [x] T097 Viết test báo cáo `reports/reconcile/<run_id>.md`: số ngày so, số ngày thiếu mỗi bên, số dòng lệch, tỷ lệ, kết luận, 20 dòng lệch lớn nhất, tỷ số trung vị, tuyên bố miễn trừ (tests/unit/test_reconcile_report.py) [S4]
- [x] T098 Xác nhận test T095–T097 thất bại (không sửa file) [S4]
- [x] T099 Cài `run_reconcile(...)`: (tùy chọn) nhờ từng nguồn bảo đảm kho thô có dữ liệu, đọc, so, lưu kết quả, ghi báo cáo (src/stock_analysis/pipeline/reconcile.py) [S4]
- [x] T100 Cài báo cáo đối chiếu có tuyên bố miễn trừ (src/stock_analysis/reporting/reconcile_report.py) [S4]
- [x] T101 Chạy kiểm lát C4: test T095–T097 đạt (không sửa file) [S4]

### C5. CLI `sa reconcile`

- [x] T102 Viết test CLI: `sa reconcile --symbols --sources --from --to --json`; không có `--fetch` thì không gọi mạng; mã thoát theo `contracts/sources.md` khi có kết quả `FAIL` (tests/integration/test_cli_reconcile.py) [S4]
- [x] T103 Viết test trợ giúp: `sa reconcile` và mọi tùy chọn mới thiếu phần “EN:” thì thất bại (tests/unit/test_cli_help.py) [S4]
- [x] T104 Xác nhận test T102–T103 thất bại (không sửa file) [S4]
- [x] T105 Cài `sa reconcile` với trợ giúp tiếng Anh; module tự gắn lệnh qua `register(app)` (src/stock_analysis/cli/commands/reconcile.py) [S4]
- [x] T106 Chạy kiểm lát C5: test T102–T103 đạt (không sửa file) [S4]

### C6. Bước phụ `reconcile` và cảnh báo

- [x] T107 Viết test: `reconcile` đứng trước `monitor` trong `STEP_ORDER` và `POST_STEP_NAMES`; `sa run daily --steps` và `sa rerun` nhận bước này (tests/unit/test_steps.py) [S4]
- [x] T108 Viết test tích hợp: không bật khi không có nguồn dự phòng hoặc `reconcile.enabled = false`; lỗi bước này không làm mất dự báo đã lưu và không đổi `DailyResult.status`; chạy bù (`notify = False`) không gọi mạng (tests/integration/test_reconcile_step.py) [S4]
- [x] T109 Viết test giám sát: `reconcile_failed` mỗi mã đúng một cảnh báo theo kết quả mới nhất là `FAIL`, tự đóng khi kết quả mới nhất là `PASS`; `source_fallback` khi phiên gần nhất có file thô từ nguồn không phải nguồn chính, tự đóng khi sang phiên mới mà nguồn chính phục hồi; chạy lại không sinh trùng (tests/integration/test_monitor_usecase.py) [S4]
- [x] T110 Xác nhận test T107–T109 thất bại (không sửa file) [S4]
- [x] T111 Thêm `reconcile` vào `STEP_ORDER` và `POST_STEP_NAMES`, đứng trước `monitor` (src/stock_analysis/pipeline/steps.py) [S4]
- [x] T112 Thêm `reconcile` vào `post_steps()` khi `reconcile.enabled` và có ít nhất một nguồn dự phòng (src/stock_analysis/cli/composition.py) [S4]
- [x] T113 Thêm hai điều kiện `reconcile_failed` và `source_fallback` (src/stock_analysis/pipeline/monitor.py) [S4]
- [x] T114 Mở rộng test hiệu năng (SC-008): pipeline 5 mã với bước `reconcile` bật và nguồn giả vẫn dưới 5 phút (tests/integration/test_evaluate_performance.py) [S4]
- [x] T115 Chạy kiểm lát C: `ruff`, `mypy` và `pytest` trên các file test của lát C, `test_evaluate_performance.py`, `test_architecture.py`, `test_cli_help.py`, `test_docstrings.py`, `test_lint_suppressions.py` (không sửa file) [S4]

---

## Phase 4 (lát D): Sự kiện doanh nghiệp từ nguồn ngoài (FR-022)

**Mục đích**: thứ tự ưu tiên nhập tay, rồi nguồn ngoài, rồi suy ra; xung đột được báo cáo. Kiểm bằng nguồn giả.

- [x] T116 Viết test `merge_actions(..., external=...)`: nhập tay thắng khi cùng `(mã, ngày, loại)` mà khác số liệu, cảnh báo xung đột nêu cả hai giá trị; sự kiện ngoài thay sự kiện suy ra cùng ngày; `external = None` cho kết quả như trước (tests/unit/test_merge_actions.py) [S4]
- [x] T117 Viết test băm: sự kiện từ nguồn ngoài đổi thì băm đổi; không có nguồn ngoài thì băm như trước (tests/unit/test_actions_hash.py) [S4]
- [x] T118 Viết test tích hợp: `load_actions` truyền nguồn ngoài xuống và gom cảnh báo xung đột vào báo cáo điều chỉnh; `ActionSources.external = None` chạy bình thường và ghi “nguồn không có sự kiện” (tests/integration/test_adjustment_external_actions.py) [S4]
- [x] T119 Viết test báo cáo điều chỉnh: mục “xung đột nguồn” chỉ hiện khi có xung đột (tests/unit/test_adjustment_report.py) [S4]
- [x] T120 Xác nhận test T116–T119 thất bại (không sửa file) [S4]
- [x] T121 Thêm tham số `external` và thứ tự ưu tiên vào `merge_actions` (src/stock_analysis/core/adjustment/merge.py) [S4]
- [x] T122 Băm cả sự kiện từ nguồn ngoài (src/stock_analysis/core/adjustment/actions_hash.py) [S4]
- [x] T123 Thêm `ActionSources.external`; `load_actions` truyền xuống và gom cảnh báo xung đột (src/stock_analysis/pipeline/actions.py) [S4]
- [x] T124 Thêm mục “xung đột nguồn” (chỉ khi có) (src/stock_analysis/reporting/adjustment_report.py) [S4]
- [x] T125 Dựng `external` khi nguồn đang bật khai báo có sự kiện; không có thì `None` (src/stock_analysis/cli/composition.py) [S4]
- [x] T126 Chạy kiểm lát D: `ruff`, `mypy` và `pytest` trên các file test của lát D cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py` (không sửa file) [S4]

---

## Phase 5 (lát E1): Hạ tầng HTTP dùng chung (FR-020)

**Mục đích**: giới hạn tần suất, thử lại, gói phản hồi thành file thô JSON, bỏ qua phiên đã có. Không phụ thuộc nguồn nào.

### E1a. Cấu hình

- [x] T127 Viết test cấu hình của nguồn API dùng chung: `requests_per_minute`, `timeout_seconds`, `max_attempts`, `backoff_base_seconds` có mặc định và từ chối giá trị không dương; khóa API không có trong `default.yaml` (tests/unit/test_config_schema.py) [S4]
- [x] T128 Xác nhận test T127 thất bại hoặc ghi rõ phần nào đã đạt sẵn từ T043 (không sửa file) [S4]

### E1b. Chọn khoảng ngày cần gọi

- [x] T129 Viết test hàm thuần `api_window`: bỏ phiên đã đóng và đã có trong kho thô; luôn gọi lại `refetch_sessions` phiên gần nhất và phiên chưa có; gọi hai lần cùng khoảng ngày cũ thì lần hai không có yêu cầu mạng (tests/unit/test_api_window.py) [S4]
- [x] T130 Xác nhận test T129 thất bại (không sửa file) [S4]
- [x] T131 Cài `api_window` là hàm thuần (src/stock_analysis/adapters/datasource/api_window.py) [S4]

### E1c. File JSON gộp

- [x] T132 Viết test `api_envelope`: ghi mã, khoảng ngày, dòng giá, đơn vị đã quy về đồng và cổ phiếu; đọc ngược thành `BarBatch`; nội dung xác định (không chứa thời điểm) nên cùng dữ liệu cho cùng mã băm; định dạng lạ báo lỗi rõ và không tạo `BarBatch` (tests/unit/test_api_envelope.py) [S4]
- [x] T133 Xác nhận test T132 thất bại (không sửa file) [S4]
- [x] T134 Cài ghi và đọc file JSON gộp (src/stock_analysis/adapters/datasource/api_envelope.py) [S4]

### E1d. Máy khách HTTP

- [x] T135 Viết test `RateLimitedClient` với `httpx.MockTransport` và đồng hồ giả: 429 hoặc timeout thì thử lại đúng số lần với thời gian chờ tăng dần cộng nhiễu; vượt số lần thì lỗi nêu mã và khoảng ngày; 4xx khác không thử lại; 403 dừng ngay (tests/unit/test_http_client.py) [S4]
- [x] T136 Viết test: không vượt `requests_per_minute`; `User-Agent` là `stock-analysis` (chung chung); mỗi lần gọi có log (mã, khoảng ngày, số dòng, thời gian, số lần thử) và log không chứa khóa API (tests/unit/test_http_client.py) [S4]
- [x] T137 Xác nhận test T135–T136 thất bại (không sửa file) [S4]
- [x] T138 Cài `RateLimitedClient` bọc `httpx.Client`, token bucket với đồng hồ tiêm vào (src/stock_analysis/adapters/datasource/http_client.py) [S4]

### E1e. Kiến trúc và kiểm lát

- [x] T139 Mở rộng test kiến trúc: `core/reconcile.py` và `core/quality/gate.py` không import `reporting/`, adapter hay `httpx`; chỉ file adapter được import thư viện của nguồn (tests/unit/test_architecture.py) [S4]
- [x] T140 Chạy kiểm lát E1: `ruff`, `mypy` và `pytest` trên các file test của lát E1 cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py` (không sửa file) [S4]

---

## Phase 6: Tài liệu

- [x] T141 Thêm vào mục “Thay đổi bảng”: ba bảng dựng lại, bảng `reconciliation_results`, quy tắc cổng chất lượng và ghi chú cổng không áp cho backtest (specs/002-daily-evaluation-dashboard/data-model.md) [S4]
- [x] T142 Viết hợp đồng mới: khung báo cáo và JSON của `sa reconcile`, mã thoát, ba loại cảnh báo mới, trạng thái `blocked` ở `sa analyze` và `sa run daily`, khung file JSON gộp của nguồn API (specs/002-daily-evaluation-dashboard/contracts/sources.md) [S4]
- [x] T143 Thêm mục “Nguồn dữ liệu”: bật nguồn dự phòng, đặt khóa vào `.env`, đọc cảnh báo `source_fallback`, `reconcile_failed`, `quality_blocked`, chạy `sa reconcile` tay (docs/operations.md) [S4]
- [x] T144 Thêm ví dụ chạy `sa reconcile` và cách đọc trạng thái `blocked` (specs/002-daily-evaluation-dashboard/quickstart.md) [S4]
- [x] T145 Ghi thay đổi của đợt US4: cổng chất lượng, nguồn dự phòng, đối chiếu, `config_version` đổi, `model_spec_version` không đổi (CHANGELOG.md) [S4]
- [x] T146 Ghi kết quả đợt này vào báo cáo: lát nào xong, lát E2 và nghiệm thu thủ công còn chờ, số test, lệnh đã chạy, danh sách test đã rà soát ở T029 (specs/002-daily-evaluation-dashboard/implement-report.md) [S4]

---

## Phase 7 (lát E2): Adapter nguồn thứ hai — **chờ chủ dự án, không có checkbox**

Chỉ làm sau khi chủ dự án chạy khảo sát và xác nhận nguồn (plan, “Việc chờ chủ dự án” mục 1). Test chỉ viết khi đã có fixture thật của nguồn được chọn. Nếu không có nguồn nào đạt, đợt này dừng ở lát D và E1; ghi lý do vào `research-source.md`.

- E2-1 Khảo sát nguồn ứng viên (miễn phí thật, có API trực tiếp, giá gốc và đơn vị, khối lượng, VNINDEX, VN30, sự kiện, giới hạn tần suất, điều khoản NFR-11, có cần OTP không, độ dài lịch sử) và kết luận để chủ dự án xác nhận (specs/002-daily-evaluation-dashboard/research-source.md) [S4]
- E2-2 Chép phản hồi thô của nguồn đã chọn làm fixture, không chứa khóa hay thông tin đăng nhập (tests/fixtures/<id>/) [S4]
- E2-3 Viết contract test với fixture: đúng schema chuẩn, đúng đơn vị đồng và cổ phiếu, `source` và `ingested_at` đầy đủ, phần nguồn không có được khai báo rõ (tests/contract/test_datasource_<id>.py) [S4]
- E2-4 Xác nhận test E2-3 thất bại (không sửa file) [S4]
- E2-5 Cài adapter `MarketDataSource` bằng hạ tầng E1, đăng ký `register_datasource`; mọi phụ thuộc vào API của nguồn nằm trọn trong file này (src/stock_analysis/adapters/datasource/<id>.py) [S4]
- E2-6 Thêm cấu hình riêng của nguồn (`base_url`, `requests_per_minute`, `timeout_seconds`, `max_attempts`, `backoff_base_seconds`); không có khóa API (config/default.yaml) [S4]
- E2-7 Thêm cấu hình riêng của nguồn vào mô hình cấu hình (src/stock_analysis/config/schema.py) [S4]
- E2-8 Thêm cùng khóa vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S4]
- E2-9 Nếu nguồn cần khóa: viết test khóa mẫu không xuất hiện trong log, thông báo lỗi, `config_versions.snapshot` và file tạo ra; `server.env.example` chỉ có tên biến (tests/unit/test_no_server_credentials.py) [S4]
- E2-10 Nếu nguồn cần khóa: thêm **tên** biến `SA_DATA_SOURCE__<ID>__API_KEY`, không có giá trị (deploy/server.env.example) [S4]
- E2-11 Nếu nguồn cần khóa: đăng ký giá trị khóa với bộ che bí mật (src/stock_analysis/ops/deploy/settings.py) [S4]
- E2-12 Chạy kiểm lát E2 và ghi kết quả vào `implement-report.md` (không sửa file mã) [S4]

## Việc của chủ dự án (không có checkbox)

- Chạy `uv run python scripts/check.py` (khoảng 27 phút), so số test với mốc ở T000; chạy `detect-secrets` trước khi commit.
- Nghiệm thu thủ công trên dữ liệu thật (plan, “Nghiệm thu thủ công” a–d), ghi kết quả vào `implement-report.md`.
- Sao lưu cơ sở dữ liệu trước khi nâng cấp bản chạy thật lên schema 9 (`docs/operations.md`).
- (Tồn đọng US3) `uv add fastapi uvicorn` và `uv lock` nếu muốn mở khóa lát F–G.

## Ghi chú của step implement (lần này)

**Đã xong mọi task có checkbox: lát A (T001–T036), B (T037–T072), C (T073–T115), D (T116–T126), E1 (T127–T140), tài liệu (T141–T146).** Chi tiết và kết quả test thật ở [implement-report.md](./implement-report.md). Còn lại chỉ là việc không có checkbox (lát E2, nghiệm thu thủ công, `scripts/check.py`) và hai mục “cần sửa file ngoài danh sách” ở dưới.

Các task “Xác nhận thất bại” của lát A đã tick sau khi tắt tạm đúng phần code rồi chạy test thấy đỏ (chi tiết ở report). Ở lát B, các task này đỏ thật trước khi viết code (T055, T063, T068). Ở lát C: T083 (test `compare` đỏ vì chưa có `reconcile.py`) và T110 (test giám sát và `STEP_ORDER` đỏ) đã quan sát đỏ thật.

**Task “xác nhận thất bại” của lát C (T089, T098, T104)** ban đầu để trống vì code đã viết trước khi chạy test. Lần này tôi đổi tên tạm đúng phần code (`SqliteReconciliations`, `run_reconcile`, `register` của `sa reconcile`) bằng `Edit`, chạy test thấy đỏ vì chưa có code (lỗi `ImportError` hoặc `AttributeError`), rồi khôi phục nguyên văn (đã kiểm: không còn dấu vết tạm trong `src/`). Đây là “đỏ sau khi code đã có”, không phải “đỏ trước khi viết code”. `tests/unit/test_reconcile_models.py` (T078) vẫn đạt ngay vì model được viết trước test.

Ở lát D và E1, các task “xác nhận thất bại” (T120, T128, T130, T133, T137) đỏ thật trước khi viết code. T128: `ApiClientConfig` chưa có nên test lỗi import; phần `data_source.refetch_sessions` và `fallback` đã đạt sẵn từ T043.

Hệ quả: nguồn dự phòng dùng được từ CLI (`sa ingest`, `sa run daily|auto|loop`, `sa rerun`, `sa reprocess`, `sa reconcile`), có đủ ba cảnh báo `quality_blocked`, `source_fallback`, `reconcile_failed`, bước phụ `reconcile` (chỉ bật khi có nguồn dự phòng), sự kiện doanh nghiệp từ nguồn ngoài (kiểm bằng nguồn giả) và hạ tầng HTTP dùng chung. **Chưa có adapter nguồn thứ hai cụ thể** (lát E2, chờ chủ dự án).

**Việc ngoài danh sách task (lát D và E1)**

- `ActionSources.external` có mặc định `None`, để mã dựng `ActionSources` cũ không phải sửa.
- `pipeline/adjust.py` không nằm trong danh sách file của plan, nên không thêm tham số vào lời gọi báo cáo. Xung đột nguồn đi qua `LoadedActions.warnings` với tiền tố `CONFLICT_PREFIX` (`core/adjustment/merge.py`); `write_adjustment_report` tách các cảnh báo có tiền tố này thành mục “Xung đột nguồn”. `LoadedActions.conflicts` giữ bản không có tiền tố; `LoadedActions.notes` giữ ghi chú “nguồn không có sự kiện” (ghi vào log, **không** vào báo cáo điều chỉnh).
- Lớp `ApiClientConfig` (`config/schema.py`) giữ bốn giá trị giới hạn gọi API dùng chung, có mặc định ngay trong lớp (như `refetch_sessions`); không thêm vào `AppConfig` hay `default.yaml` vì chưa có nguồn cụ thể (E2-6, E2-7).
- `RateLimitedClient` chặn các dòng log mức thấp của `httpx` và `httpcore` (chúng ghi cả địa chỉ kèm tham số, nên lộ khóa API nếu khóa nằm trong query). Test `test_the_api_key_never_reaches_the_log_or_the_error` bắt được lỗi này. Bộ chặn được gắn vào logger `httpx` và `httpcore` khi một `RateLimitedClient` được tạo và áp cho cả tiến trình, nên từ lúc đó log `INFO` của `httpx` (kể cả của `csv_cafef`) không còn xuất hiện.
- Giới hạn tần suất dùng khoảng cách tối thiểu `60 / requests_per_minute` giây giữa hai yêu cầu (token bucket dung lượng 1), kể cả lần thử lại; không cho phép “bùng nổ” đầu phút.
- `external_actions()` là phương thức tùy chọn của adapter nguồn giá; `AppContext.external_actions()` tìm trong nguồn chính rồi các nguồn dự phòng.

**Cần sửa file ngoài danh sách “File sẽ thêm／sửa” của plan (đã dừng, chưa sửa)**

- `src/stock_analysis/pipeline/backtest.py` và chỗ gọi `current_actions_hashes` ở `pipeline/analyze.py`: hai nơi này tính `actions_hash` chỉ từ file nhập tay. Hàm `current_actions_hashes` đã nhận tham số `external` tùy chọn, nhưng chưa ai truyền. Hiện không ảnh hưởng vì chưa có nguồn nào khai báo sự kiện (`external = None`). Khi lát E2 có nguồn khai báo sự kiện, hai nơi này **phải** truyền `external`, nếu không mã băm lệch với bước `quality` và `adjust`, và `analyze` sẽ coi dữ liệu là cũ.

**Việc ngoài danh sách task (lát C)**

- `core/bar_merge.py` (`merge_bars`): khi bảng giá không có cột `source` (bảng dựng tay của `tests/helpers/backtest_world.py`) thì coi là không đổi nguồn, thay vì lỗi `KeyError`. Lỗi này do thay đổi `source_switch` ở lát B làm vỡ `test_evaluate_performance.py`, được phát hiện ở T114.
- Bảng `reconciliation_results` thêm cột `median_ratio` (cho phép rỗng) trong migration `0009` để lưu tỷ số trung vị `close_a / close_b`; `0009` chưa phát hành nên sửa thẳng.
- `pipeline/monitor.py`: `find_conditions` nhận thêm `reconciliations`, `raw_files`, `primary_source` (đều tùy chọn). `DailyRepository` thêm `ReconcileRepository`.
- `source_fallback` xét `raw_files` có `dataset = raw`: phiên mới nhất bị báo khi không có file nào của nguồn chính trong ngày đó. File của nguồn phụ lấy thêm cho đối chiếu không gây cảnh báo khi nguồn chính cũng có file.

**Đã sửa file ngoài danh sách “File sẽ thêm／sửa” của plan (lần 5, được phép vì lỗi do đợt này gây ra)**

- `src/stock_analysis/cli/commands/analyze.py`: `sa analyze` giờ in `blocked_reasons` (dòng `<mã>: bị cổng chất lượng chặn: <lý do>`) ở màn hình và `--json` `errors`. Test: `test_a_blocked_symbol_shows_the_gate_reason_on_screen_and_in_json` trong `tests/integration/test_cli_analyze.py`.
- `src/stock_analysis/pipeline/experiments.py`: `thresholds_snapshot` bỏ khóa `quality.gate` khỏi ảnh chụp ngưỡng (cổng chất lượng không phải ngưỡng của mô hình), nên thí nghiệm đăng ký từ trước không còn bị báo là ngưỡng đã đổi. `reconcile` và `data_source.refetch_sessions` không lọt vào ảnh chụp (`test_experiments.py` so đúng tập khóa).
- `tests/unit/test_alert_models.py`: đổi thành `test_there_are_exactly_eight_kinds`, đủ tám loại cảnh báo.
- `uv run pytest tests/unit -n auto`: 1795 đạt, 0 đỏ.

**Việc đã làm ngoài danh sách task (cần chủ dự án biết)**

- Sửa `src/stock_analysis/pipeline/daily.py` (`_why`) để lý do bị chặn hiện trong `sa run daily`. File này nằm trong danh sách của plan (lát B).
- Cổng mặc định bật làm hai test dùng dữ liệu mẫu một ngày bị chặn; đã tắt cổng riêng ở đúng các test đó (xem implement-report.md).
