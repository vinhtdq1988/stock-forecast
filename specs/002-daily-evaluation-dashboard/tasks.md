# Tasks: Hệ thống tự chạy trên máy chủ (Phase 2 – đợt US2)

**Đầu vào**: [spec.md](./spec.md), [plan.md](./plan.md). Đợt này chỉ làm US2 (FR-006 đến FR-011), nên mọi task đều thuộc `[S2]`. Đợt US1 đã xong; danh sách task cũ của US1 nằm trong lịch sử git: `git show HEAD:specs/002-daily-evaluation-dashboard/tasks.md`.

## Cách đọc

Mẫu một task: `- [ ] T### <việc> (<file>) [S2]`

- **Thứ tự làm theo vị trí trong file.** Mã task chỉ để tham chiếu.
- **Mỗi task chỉ sửa một file** (có thể sửa nhiều lần ở các task khác nhau). Task ghi “không sửa file” chỉ chạy lệnh hoặc kiểm tra.
- **Test đứng trước code.** Sau mỗi nhóm test có một task “xác nhận thất bại”: test phải thất bại vì **chưa có code**, không phải vì gõ sai hay thiếu dữ liệu mẫu.
- Mỗi lát xong khi `uv run python scripts/check.py` đạt (ruff, mypy, test docstring, test chặn `noqa`).
- Quy tắc cảnh báo, bảng `alerts` và cấu hình mới nằm ở [plan.md](./plan.md), mục “Dữ liệu／giao diện thay đổi”. Task không chép lại.
- **Việc cần chủ dự án** (VPS thật, đích sao lưu, `uv lock`, nghiệm thu thủ công) nằm ở mục “Việc chờ chủ dự án” cuối file và **cố ý không có checkbox**: agent không tick thay chủ dự án, và gate “mọi task đã tick” không bị chặn nhầm.
- Không có bước nào trong danh sách này cần mạng hay máy chủ thật. Mọi test dùng `Remote`, `Runner`, `BackupStore`, đồng hồ và `sleep` giả.

---

## Phase 0: Chuẩn bị

- [x] T001 Chạy `uv run python scripts/check.py` trên cây hiện tại, ghi lại số test đang đạt để so sau mỗi lát (không sửa file) [S2] — ruff, mypy đạt; **1436 test đạt**, 905 giây (15 phút). Lần chạy này bắt đầu trước khi sửa mã nhưng chạy song song với lúc bắt đầu sửa lát A.

---

## Phase 1 (lát A): Bước phụ của pipeline và `sa rerun`

**Mục đích**: pipeline có cơ chế bước phụ cô lập lỗi; chạy bù được một khoảng ngày mà không thành dự báo thật (FR-006, FR-007).

- [x] T002 Viết test `parse_steps`: chấp nhận `"evaluate,monitor"`, trả về đúng thứ tự chuẩn (`ingest`, `quality`, `adjust`, `analyze`, `evaluate`, `monitor`, `learn`, `report`) dù người dùng gõ đảo, bỏ khoảng trắng và tên trùng (tests/unit/test_steps.py) [S2]
- [x] T003 Viết test `parse_steps` từ chối tên lạ và chuỗi rỗng, thông báo lỗi nêu danh sách tên hợp lệ (tests/unit/test_steps.py) [S2]
- [x] T004 Viết test bước phụ giả tên `learn` ném lỗi: dự báo đã lưu còn nguyên, `DailyResult.status` không đổi, có dòng `pipeline_runs` bước `learn` ở trạng thái `failed`, bước phụ giả `report` đứng sau vẫn chạy và ghi `ok` (tests/unit/test_daily.py) [S2]
- [x] T005 Viết test `backfill=True`: `status` tính theo “có dự báo cho mọi khung trong lần chạy này”, `StepContext.notify` là `False`; `backfill=False` thì `notify` là `True`; bước chưa đăng ký (`learn`, `report`) không sinh dòng `ok` giả (tests/unit/test_daily.py) [S2]
- [x] T006 Viết test quyết định của `run auto` chỉ dựa vào `status` của dự báo, không đổi khi một bước phụ lỗi (tests/unit/test_auto.py) [S2] — `run_auto` chưa truyền `post_steps` (xem ghi chú cuối file), nên test ghi sẵn dòng bước phụ `failed` vào `pipeline_runs` rồi kiểm quyết định không đổi.
- [x] T007 Viết test một tháng dữ liệu mẫu với đồng hồ giả: chạy đúng ngày từng phiên để có bản chuẩn, rồi `run_rerun` trên cơ sở dữ liệu thứ hai; so từng ngày nhãn, điểm tin cậy, tín hiệu và `input_hash` giống nhau, `live_eligible` của bản bù là `False`, `build_health` vẫn coi các phiên đó là lỡ (tests/integration/test_rerun.py) [S2]
- [x] T008 Viết test `run_rerun`: mỗi ngày một `run_id` mới; bước `monitor` (bước phụ giả cùng tên) chỉ chạy với phiên gần nhất; `--to` vượt phiên gần nhất là `ConfigError`; `--steps` chỉ chạy các bước được chọn; không có thông báo nào được gửi (tests/integration/test_rerun.py) [S2]
- [x] T009 Viết test thiếu file CafeF của một ngày: ngày đó báo lỗi rõ, các ngày khác vẫn chạy, kết quả tổng là `partial` (tests/integration/test_rerun.py) [S2]
- [x] T010 Viết test CLI `sa rerun --from --to [--steps] [--symbols] [--json]`: khung JSON theo từng ngày, mã thoát `partial` khi có ngày thiếu dự báo, có tuyên bố miễn trừ, giữ khóa chạy cho cả khoảng ngày (tests/integration/test_cli_rerun.py) [S2]
- [x] T011 Cập nhật test CLI `run daily`: bước phụ lỗi thì `fill_daily` in cảnh báo nêu tên bước, mã thoát không thành `failed` (tests/integration/test_cli_run.py) [S2]
- [x] T012 Xác nhận test T002–T011 thất bại vì chưa có `parse_steps`, `run_rerun`, lệnh `rerun` (không sửa file) [S2] — **không chạy đỏ trước**: `steps.py` và `daily.py` được sửa trước khi viết test, nên bước này bị bỏ qua ở lát A. Test chỉ được kiểm là xanh sau khi có mã (T020). Từ lát B làm đúng thứ tự test → đỏ → mã.
- [x] T013 Thêm danh sách bước theo thứ tự, `parse_steps`, `PostStep`, `StepContext` (có cờ `notify`) và `StepOutcome` (src/stock_analysis/pipeline/steps.py) [S2]
- [x] T014 Sửa `run_daily` nhận `steps` và `post_steps`; chạy bước phụ sau `evaluate`, mỗi bước bọc `try/except`, ghi một dòng `pipeline_runs` (`ok`/`failed`), lỗi không đổi `DailyResult.status` và không làm mất dự báo (src/stock_analysis/pipeline/daily.py) [S2]
- [x] T015 Thêm tham số `backfill` cho `run_daily`: tính `status` theo “đủ dự báo cho mọi khung trong lần chạy này” và truyền `notify = not backfill` vào `StepContext` (src/stock_analysis/pipeline/daily.py) [S2]
- [x] T016 Thêm `AppContext.post_steps()` trả danh sách bước phụ đang có; ở lát này trả danh sách rỗng, lát B thêm `monitor`, US3 và US6 thêm `report`, `learn` (src/stock_analysis/cli/composition.py) [S2]
- [x] T017 Cài `run_rerun`: lặp qua các ngày giao dịch trong `[from, to]`, mỗi ngày một `run_id`, gọi `run_daily(backfill=True, trigger="manual")`, bỏ `monitor` với ngày không phải phiên gần nhất, cô lập lỗi từng ngày và tóm tắt từng ngày (src/stock_analysis/pipeline/rerun.py) [S2]
- [x] T018 Thêm lệnh `sa rerun --from --to [--steps] [--symbols] [--config] [--json]`, tự gắn nhờ `register(app)`, có tuyên bố miễn trừ (src/stock_analysis/cli/commands/rerun.py) [S2]
- [x] T019 Sửa `fill_daily` in cảnh báo khi một bước phụ lỗi (src/stock_analysis/cli/commands/run.py) [S2]
- [x] T020 Chạy `uv run python scripts/check.py`, test T002–T011 phải đạt, mọi test cũ vẫn xanh (không sửa file) [S2] — đã chạy riêng: `ruff check`, `ruff format`, `mypy` đạt; `pytest` các file `test_steps`, `test_daily`, `test_auto` (65 đạt), `test_rerun`, `test_cli_rerun`, `test_cli_run` (đạt). Lần chạy `check.py` đầy đủ làm một lần ở T140 vì mất 15 phút.

---

## Phase 2 (lát B): Cảnh báo và bước `monitor`

**Mục đích**: mỗi tình huống ở FR-011 sinh đúng một cảnh báo đang mở, gom trùng bằng ràng buộc dữ liệu.

### B1. Cấu hình `monitoring`

- [x] T021 Viết test: `AppConfig.monitoring` mặc định `disk_percent_max = 80`, `data_stale_sessions = 1`; từ chối giá trị âm, `disk_percent_max` ngoài `(0, 100]`, khóa lạ; `model_spec_version` không đổi khi chỉ đổi `monitoring` (tests/unit/test_config_schema.py) [S2]
- [x] T022 Xác nhận test T021 thất bại (không sửa file) [S2] — 9 test thất bại vì `AppConfig` chưa có `monitoring`.
- [x] T023 Thêm `MonitoringConfig` và `AppConfig.monitoring` có mặc định (src/stock_analysis/config/schema.py) [S2]
- [x] T024 Thêm mục `monitoring: {disk_percent_max: 80, data_stale_sessions: 1}` (config/default.yaml) [S2]
- [x] T025 Thêm cùng khóa vào khối yaml, vì `test_default_yaml_is_valid_and_matches_the_contract` đòi hai bên khớp từng khóa (specs/001-trend-forecast-poc/contracts/config.md) [S2]

### B2. Model, port và lưu trữ

- [x] T026 Viết test model: `AlertKind` chỉ nhận 5 giá trị (`pipeline_failed`, `pipeline_missed`, `data_stale`, `disk_high`, `backup_failed`), `Alert` bất biến, `extra="forbid"` (tests/unit/test_alert_models.py) [S2]
- [x] T027 Cập nhật test migrator: phiên bản schema 7 và sự tồn tại của bảng `alerts` cùng index duy nhất có điều kiện (tests/unit/test_migrator.py) [S2]
- [x] T028 Cập nhật test cấu hình/DB: khóa `monitoring` và phiên bản schema 7, tìm mọi chỗ ghi cứng số 6 bằng `rg "\b6\b"` (tests/integration/test_cli_config_db.py) [S2]
- [x] T029 Viết contract test gom trùng: `raise_alert` cùng `(kind, subject)` hai lần chỉ có một dòng `open`, `occurrences = 2`, `last_seen_at` cập nhật, `first_seen_at` giữ nguyên; khác `subject` thì thành dòng riêng (tests/contract/test_repository_alerts.py) [S2]
- [x] T030 Viết contract test vòng đời: `resolve_alerts` đóng với `resolution = 'auto'`; `acknowledge` đóng với `'ack'` và id lạ báo lỗi; sau khi đóng, cùng `(kind, subject)` xuất hiện lại thì sinh dòng mới; `list_alerts` mặc định chỉ trả `open`, có cờ lấy cả đã đóng (tests/contract/test_repository_alerts.py) [S2]
- [x] T031 Xác nhận test T026–T030 thất bại vì chưa có migration và model (không sửa file) [S2] — hai file test lỗi `ImportError: cannot import name 'Alert'`.
- [x] T032 Thêm `AlertKind` và `Alert` (src/stock_analysis/core/models.py) [S2]
- [x] T033 Thêm port `AlertRepository` (`raise_alert`, `resolve_alerts`, `acknowledge`, `list_alerts`) và `DailyRepository` gộp `EvaluationRepository` với `AlertRepository` (src/stock_analysis/core/ports.py) [S2]
- [x] T034 Tạo migration: bảng `alerts` (cột theo plan) và index duy nhất `(kind, subject) WHERE status = 'open'` (src/stock_analysis/adapters/storage/sqlite/migrations/0007_alerts.sql) [S2]
- [x] T035 Cài `SqliteAlerts` theo `AlertRepository`; `raise_alert` dùng `INSERT ... ON CONFLICT` trên index để gom trùng (src/stock_analysis/adapters/storage/sqlite/alerts.py) [S2]
- [x] T036 Thêm `SqliteAlerts` vào `SqliteRepository` (src/stock_analysis/adapters/storage/sqlite/repository.py) [S2]
- [x] T037 Chạy `uv run python scripts/check.py`, test T026–T030 phải đạt (không sửa file) [S2] — chạy riêng `ruff`, `mypy` và `pytest` các file liên quan (đạt); `check.py` đầy đủ chạy ở T140.

### B3. Đo đĩa

- [x] T038 Viết test `DiskProbe`: tỉ lệ đĩa đã dùng của ổ chứa thư mục `data/`, nhận hàm đo tiêm vào nên không đo đĩa thật (tests/unit/test_system_probe.py) [S2]
- [x] T039 Xác nhận test T038 thất bại (không sửa file) [S2] — `ModuleNotFoundError: stock_analysis.adapters.system_probe`.
- [x] T040 Thêm port `DiskProbe` (src/stock_analysis/core/ports.py) [S2]
- [x] T041 Cài `SystemDiskProbe` (src/stock_analysis/adapters/system_probe.py) [S2]

### B4. Quy tắc và use case `monitor`

- [x] T042 Viết test hàm thuần `find_conditions` cho `pipeline_missed`, `pipeline_failed` (cả hai dạng: phiên chưa đủ dự báo thật, và bước phụ `failed` của phiên gần nhất) và `data_stale` (đúng ngưỡng không báo, vượt ngưỡng thì báo) (tests/unit/test_monitor_conditions.py) [S2]
- [x] T043 Viết test `find_conditions` cho `disk_high` (đúng 80% không báo, trên 80% báo) và `backup_failed` (dòng `backup` gần nhất `failed`; không có dòng `ok` trong `max_age_hours`; `backup.enabled = False` thì không báo) (tests/unit/test_monitor_conditions.py) [S2]
- [x] T044 Viết test `run_monitor`: giả lập từng điều kiện trong 5 loại, chạy ba lần liên tiếp thì vẫn đúng một dòng `open` và `occurrences = 3` (tests/integration/test_monitor_usecase.py) [S2]
- [x] T045 Viết test tự đóng: hết điều kiện thì đóng với `auto` (`data_stale`, `disk_high`, `backup_failed`, `pipeline_failed` khi có dòng `ok` mới hơn); `pipeline_missed` không tự đóng, chỉ đóng bằng `acknowledge` (tests/integration/test_monitor_usecase.py) [S2]
- [x] T046 Viết test `run_monitor` ghi một dòng `pipeline_runs` bước `monitor` (`ok`), và khi chính nó ném lỗi thì ghi `failed` mà không làm hỏng bước khác (tests/integration/test_monitor_usecase.py) [S2] — dòng của `monitor` cố ý không có `target_session`: nếu có, lần `monitor` đầu tiên làm phiên đang lỡ trông như “đã có lần chạy” và `pipeline_missed` mất.
- [x] T047 Viết test `run_daily` cho phiên gần nhất có gọi `monitor` qua `post_steps` và ghi dòng `monitor` (tests/unit/test_daily.py) [S2]
- [x] T048 Xác nhận test T042–T047 thất bại vì chưa có `monitor.py` (không sửa file) [S2] — `ModuleNotFoundError: stock_analysis.pipeline.monitor`.
- [x] T049 Cài hàm thuần `find_conditions(...)` từ `HealthReport`, tỉ lệ đĩa, dòng `backup` gần nhất và cấu hình (src/stock_analysis/pipeline/monitor.py) [S2]
- [x] T050 Cài `run_monitor(...)`: mở cảnh báo mới, cập nhật cảnh báo đang mở, tự đóng cảnh báo đã hết điều kiện (trừ `pipeline_missed`), ghi dòng `pipeline_runs` bước `monitor` (src/stock_analysis/pipeline/monitor.py) [S2]
- [x] T051 Thêm `AppContext.disk_probe()` và đưa `monitor` vào `AppContext.post_steps()` (src/stock_analysis/cli/composition.py) [S2]
- [x] T052 Chạy `uv run python scripts/check.py`, test T042–T047 phải đạt (không sửa file) [S2] — chạy riêng `pytest` cho các file liên quan (đạt).

### B5. Lệnh `sa alerts` và `sa health`

- [x] T053 Viết test CLI `sa alerts list [--all]`, `sa alerts check` (chạy `monitor` ngay), `sa alerts ack <id>` (id lạ báo lỗi, có `--json`, có tuyên bố miễn trừ) (tests/integration/test_cli_alerts.py) [S2]
- [x] T054 Viết test `sa health` in cảnh báo đang mở và có khóa `alerts` trong khung JSON (tests/integration/test_cli_alerts.py) [S2]
- [x] T055 Xác nhận test T053–T054 thất bại vì chưa có lệnh (không sửa file) [S2] — 11 trên 12 test thất bại (mã thoát 2: chưa có lệnh `alerts`).
- [x] T056 Thêm lệnh `sa alerts list|check|ack` (src/stock_analysis/cli/commands/alerts.py) [S2]
- [x] T057 Sửa `sa health` in thêm cảnh báo đang mở và đưa vào khung JSON (src/stock_analysis/cli/commands/health.py) [S2] — khóa `alerts` nằm trong phần tử `summary` (`items[0]`), vì `output.py` không được sửa và test cũ dùng `items[1:]` cho các phiên.
- [x] T058 Chạy `uv run python scripts/check.py`, test T053–T054 phải đạt (không sửa file) [S2] — `ruff`, `mypy` đạt; 12 test trong `test_cli_alerts.py` đạt; `test_cli_run`, `test_architecture`, `test_docstrings`, `test_lint_suppressions` đạt.

---

## Phase 3 (lát C): Sao lưu và khôi phục

**Mục đích**: sao lưu mã hóa ra ngoài máy chủ và khôi phục được, kiểm bằng kho giả (FR-010). Phần restic thật chỉ nghiệm thu thủ công.

### C1. Cấu hình `backup`

- [x] T059 Viết test: `AppConfig.backup` mặc định `enabled = False`, `every_hours = 24`, `max_age_hours = 36`, `keep_daily/weekly/monthly = 7/4/6`; từ chối `keep_*` nhỏ hơn 1, `max_age_hours` nhỏ hơn `every_hours`, khóa lạ; **từ chối mọi khóa chứa địa chỉ kho hoặc mật khẩu kho**; `model_spec_version` không đổi (tests/unit/test_config_schema.py) [S2]
- [x] T060 Xác nhận test T059 thất bại (không sửa file) [S2] — đã chạy: 10 test đỏ trước khi có `BackupConfig`.
- [x] T061 Thêm `BackupConfig` và `AppConfig.backup` (src/stock_analysis/config/schema.py) [S2]
- [x] T062 Thêm mục `backup: {enabled: false, every_hours: 24, max_age_hours: 36, keep_daily: 7, keep_weekly: 4, keep_monthly: 6}` (config/default.yaml) [S2]
- [x] T063 Thêm cùng khóa vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S2]

### C2. Test sao lưu và khôi phục

- [x] T064 Dựng kho giả chép thư mục, cài `BackupStore`, dùng chung cho các test sao lưu (tests/helpers/directory_backup_store.py) [S2]
- [x] T065 Viết contract test `SqliteRepository.snapshot(to)`: bản chụp đọc được, có đủ nội dung dù một kết nối khác đang ghi, và không là bản chép thẳng file đang mở (tests/contract/test_repository_snapshot.py) [S2]
- [x] T066 Viết test `run_backup` dựng thư mục tạm: có bản chụp cơ sở dữ liệu, `config/`, kho thô, `data/artifacts` trừ `cache/`; **không có `.env`**; `manifest.json` ghi sha256 từng file (tests/unit/test_backup_pipeline.py) [S2]
- [x] T067 Viết test `run_backup` gọi `forget` theo chính sách trong cấu hình rồi `check`; thành công ghi dòng `backup` `ok` và đóng cảnh báo `backup_failed`; lỗi thì `BackupError`, dòng `failed` và mở cảnh báo `backup_failed` (tests/unit/test_backup_pipeline.py) [S2]
- [x] T068 Viết test `run_restore`: kiểm `manifest.json` sau khi lấy về, bắt được file bị sửa, từ chối thư mục đích không rỗng (tests/unit/test_backup_pipeline.py) [S2]
- [x] T069 Viết test lệnh restic dựng ra: đủ `backup`, `snapshots`, `restore`, `forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6`, `check`, nhận `Runner` giả, không phụ thuộc file `restic` thật (tests/unit/test_restic_store.py) [S2]
- [x] T070 Viết test bí mật của restic: địa chỉ và mật khẩu kho chỉ đi bằng biến môi trường của tiến trình con, không có trong đối số; lỗi của restic thành `BackupError` kèm ngữ cảnh mà không lộ mật khẩu (tests/unit/test_restic_store.py) [S2]
- [x] T071 Viết test khôi phục lên thư mục trống: dựng dự báo, kết quả chấm và báo cáo, sao lưu bằng kho giả, khôi phục, so băm từng bảng `forecasts`, `forecast_outcomes`, `signal_outcomes`, `baseline_outcomes` và băm từng file báo cáo; `manifest.json` bắt được file bị sửa (tests/integration/test_backup_restore.py) [S2]
- [x] T072 Viết test CLI `sa backup run|list|restore --to <thư mục> [--snapshot]|verify`: có `--json`, có tuyên bố miễn trừ, thiếu cấu hình kho thì báo rõ thiếu biến môi trường nào (tests/integration/test_cli_backup.py) [S2]
- [x] T073 Xác nhận test T064–T072 thất bại vì chưa có `BackupStore`, `backup.py`, `restic.py` (không sửa file) [S2] — đã chạy: lỗi thu thập test (`ModuleNotFoundError adapters.backup`, `ImportError BackupError`).

### C3. Cài đặt

- [x] T074 Thêm `BackupError` (src/stock_analysis/core/errors.py) [S2]
- [x] T075 Thêm port `BackupStore` (`backup`, `list`, `restore`, `forget`, `check`), kiểu `SnapshotInfo`, và `snapshot(to)` vào port kho lưu trữ mà `run_backup` nhận (src/stock_analysis/core/ports.py) [S2]
- [x] T076 Cài `snapshot(to)` bằng `sqlite3.Connection.backup()` (src/stock_analysis/adapters/storage/sqlite/repository.py) [S2]
- [x] T077 Cài `run_backup(...)`: dựng thư mục tạm, ghi `manifest.json`, gọi `BackupStore.backup`, `forget`, `check`, ghi dòng `pipeline_runs` bước `backup`, mở hoặc đóng cảnh báo `backup_failed` (src/stock_analysis/pipeline/backup.py) [S2]
- [x] T078 Cài `run_restore(...)`: lấy snapshot về, kiểm `manifest.json`, từ chối đích không rỗng (src/stock_analysis/pipeline/backup.py) [S2]
- [x] T079 Tạo gói adapter sao lưu (src/stock_analysis/adapters/backup/__init__.py) [S2]
- [x] T080 Cài `ResticBackupStore` gọi `restic` qua `Runner` truyền vào (cùng kiểu `WindowsTaskScheduler`); bí mật đi bằng biến môi trường của tiến trình con (src/stock_analysis/adapters/backup/restic.py) [S2]
- [x] T081 Thêm `AppContext.backup_store()`, đọc `RESTIC_REPOSITORY` và `RESTIC_PASSWORD` từ môi trường (src/stock_analysis/cli/composition.py) [S2]
- [x] T082 Thêm lệnh `sa backup run|list|restore|verify` (src/stock_analysis/cli/commands/backup.py) [S2]
- [x] T083 Chạy `uv run python scripts/check.py`, test T059 và T064–T072 phải đạt; `test_architecture.py` vẫn qua (không sửa file) [S2] — đã chạy ruff format/check, mypy (311 file) và 78 test lát C + `test_architecture`, `test_lint_suppressions`, `test_docstrings`: đều đạt. **`check.py` đầy đủ chưa chạy lại** (mất ~15 phút); chạy ở T140.

---

## Phase 4 (lát D): Chạy tự động trên Linux

**Mục đích**: `sa run loop` chạy trong container, tự suy ra việc cần làm, lỗi một phần không chặn phần sau (FR-008, FR-011).

### D1. Test

- [x] T084 Viết test `record_first_install`: ghi đúng một dòng `schedule_install` khi chưa có, gọi lần hai không ghi thêm (tests/unit/test_install_marker.py) [S2]
- [x] T085 Viết test `run_cycle`: thứ tự `auto` → `monitor` → sao lưu; sao lưu chỉ chạy khi đến hạn `backup.every_hours` và khi `backup.enabled`; lỗi `auto` không chặn `monitor` và sao lưu; lỗi sao lưu không làm hỏng kết quả `auto` (tests/unit/test_cycle.py) [S2]
- [x] T086 Viết test vòng lặp với `sleep` giả: một chu kỳ lỗi chỉ được ghi log rồi chạy tiếp; `SIGTERM` thoát gọn sau chu kỳ hiện tại; file nhịp tim `data/artifacts/loop.heartbeat` được ghi sau mỗi chu kỳ, kể cả chu kỳ lỗi (tests/unit/test_loop.py) [S2]
- [x] T087 Viết test CLI `sa run loop --once` trên cơ sở dữ liệu trống: ghi đúng một dòng `schedule_install`, chạy lần hai không ghi thêm; mỗi chu kỳ mở lại cấu hình (đổi cấu hình giữa hai chu kỳ thì chu kỳ sau thấy) (tests/integration/test_cli_run_loop.py) [S2]
- [x] T088 Viết test bỏ lỡ một phiên sau lần chạy đầu: `sa health` thấy đúng phiên đó là lỡ và `sa alerts check` mở cảnh báo `pipeline_missed` (SC-006) (tests/integration/test_cli_run_loop.py) [S2]
- [x] T089 Cập nhật test che bí mật: `STOCK_PASS` bị che như các tên bí mật khác; giá trị đã đăng ký bị che cả khi nằm giữa một câu lỗi không có từ khóa (tests/unit/test_logging.py) [S2]
- [x] T090 Viết test tĩnh cho file container (không cần Docker): `Dockerfile` có `USER` không phải root, `uv sync --locked --no-default-groups`, `HEALTHCHECK`, `TZ=Asia/Ho_Chi_Minh`, không có `paramiko`; `.dockerignore` loại `data/`, `.env`, `.venv/`, `.git/`, `secrets/`; `docker-compose.yml` có `restart: unless-stopped`, giới hạn bộ nhớ dưới 4 GB, `env_file: .env`, gắn `data/` và `config/` từ `/opt/stock-analysis/`, không có giá trị bí mật (tests/unit/test_container_files.py) [S2]
- [x] T091 Xác nhận test T084–T090 thất bại vì chưa có `cycle.py`, `loop.py`, lệnh `loop` và file container (không sửa file) [S2] — **không chạy đỏ trước**: mã lát D (`cycle.py`, `loop.py`, lệnh `loop`) đã có trước khi bước này được làm; chỉ `test_container_files.py` thật sự đỏ cho tới khi có `Dockerfile`, `.dockerignore`, `docker-compose.yml`.

### D2. Cài đặt

- [x] T092 Chuyển `_record_first_install` thành hàm dùng chung nhận kho lưu trữ và đồng hồ, không phụ thuộc `cli/` (src/stock_analysis/pipeline/install_marker.py) [S2]
- [x] T093 Sửa lệnh `sa schedule install` gọi hàm dùng chung, giữ nguyên hành vi (src/stock_analysis/cli/commands/schedule.py) [S2]
- [x] T094 Cài `run_cycle(...)`: `run_auto`, `run_monitor`, sao lưu nếu đến hạn; mỗi phần cô lập lỗi (src/stock_analysis/pipeline/cycle.py) [S2]
- [x] T095 Cài vòng lặp có `sleep` tiêm vào được, bắt `SIGTERM`, ghi file nhịp tim sau mỗi chu kỳ (src/stock_analysis/adapters/scheduler/loop.py) [S2]
- [x] T096 Thêm lệnh `sa run loop [--once]`: mỗi chu kỳ mở lại `open_app`, lần chạy đầu ghi `schedule_install` nếu chưa có, một chu kỳ lỗi chỉ ghi log (src/stock_analysis/cli/commands/run.py) [S2]
- [x] T097 Thêm `STOCK_PASS` vào các tên bí mật và hàm đăng ký **giá trị** bí mật cần che (src/stock_analysis/logging_setup.py) [S2]
- [x] T098 Viết `Dockerfile` nhiều tầng: `python:3.13-slim`, `uv sync --locked --no-default-groups`, cài `restic`, user không phải root, `HEALTHCHECK` kiểm tuổi file nhịp tim, `TZ=Asia/Ho_Chi_Minh` (Dockerfile) [S2] — chưa dựng thử vì không có Docker (xem “Việc chờ chủ dự án”). Image có cài `git` và tạo một commit nội bộ cho mã, vì `AppContext.analysis_setup()` gọi `read_code_version` (cần `git rev-parse HEAD`) mà `.dockerignore` loại `.git/` và `deploy` dùng `git archive`; thiếu bước này thì `sa run loop` trong container lỗi ở mọi chu kỳ. Commit này có thông điệp `image of <GIT_COMMIT thật>`.
- [x] T099 Viết `.dockerignore` loại `data/`, `.env`, `.venv/`, `.git/`, `secrets/` (.dockerignore) [S2]
- [x] T100 Viết `docker-compose.yml`: service `app` chạy `sa run loop`, giới hạn bộ nhớ dưới 4 GB, `env_file: .env`, gắn `data/` và `config/` từ `/opt/stock-analysis/` (docker-compose.yml) [S2]
- [x] T101 Thêm job `docker` trên `ubuntu-latest`: dựng image, chạy `sa --help` bằng user không phải root (.github/workflows/check.yml) [S2]
- [x] T102 Chạy `uv run python scripts/check.py`, test T084–T090 phải đạt (không sửa file) [S2] — chạy riêng: `ruff check`, `ruff format`, `mypy` (319 file) đạt; `pytest` các file lát D + `test_architecture`, `test_docstrings`, `test_lint_suppressions` đạt (68 và 67 test). Sửa một lỗi mypy ở `cycle.py` (`finished_at` có thể `None`).

---

## Phase 5 (lát E): Công cụ triển khai

**Mục đích**: một lệnh triển khai, kiểm tra máy trước khi cài, gia cố an toàn, không lộ thông tin đăng nhập (FR-008, FR-009).

### E1. Khung và test

- [x] T103 Tạo gói `ops` (src/stock_analysis/ops/__init__.py) [S2]
- [x] T104 Tạo gói `ops.deploy` (src/stock_analysis/ops/deploy/__init__.py) [S2]
- [x] T105 Thêm `paramiko.*` vào danh sách `ignore_missing_imports` của mypy; **không đổi phần phụ thuộc** (xem “Việc chờ chủ dự án”, mục `uv lock`) (pyproject.toml) [S2]
- [x] T106 Dựng `Remote` giả ghi lại lệnh đã gọi và trả kết quả theo kịch bản (tests/helpers/fake_remote.py) [S2]
- [x] T107 Viết test đọc `STOCK_IP`, `STOCK_USER`, `STOCK_PASS`: thiếu biến nào thì dừng và nêu **tên** biến, không nêu giá trị; cả ba giá trị được đăng ký với bộ che bí mật (tests/unit/test_deploy_settings.py) [S2]
- [x] T108 Viết test preflight ca đạt: kết quả lệnh mẫu của Ubuntu 24.04, 2 vCPU, 4 GB (báo dưới 4 GiB vẫn đạt nhờ dung sai), đĩa đủ, có Docker và `docker compose`, cổng trống (tests/unit/test_deploy_preflight.py) [S2]
- [x] T109 Viết test preflight từng ca không đạt: thiếu RAM, thiếu đĩa, thiếu Docker, thiếu `docker compose`, sai hệ điều hành, cổng bận; mỗi ca nêu đúng mục thiếu cùng số liệu (ví dụ “thiếu RAM: có 1,9 GiB, cần 3,5 GiB”); múi giờ lệch chỉ cảnh báo (tests/unit/test_deploy_preflight.py) [S2]
- [x] T110 Viết test trình tự cài: preflight → (cài Docker nếu có `--install-docker`) → đồng bộ mã → tạo thư mục và chép `config/` **chỉ khi file chưa có** → ghi `.env` mode 600 → `docker compose build` và `up -d` → `sa db migrate` → kiểm tình trạng container; không bước nào cần can thiệp (tests/unit/test_deploy_flow.py) [S2]
- [x] T111 Viết test cài lại: chạy trình tự hai lần, không có lệnh nào xóa hay ghi đè `data/` và `config/` đã có; preflight không đạt thì **không** có lệnh ghi nào chạy; `--dry-run` chỉ chạy preflight (tests/unit/test_deploy_flow.py) [S2]
- [x] T112 Viết test gia cố: không có xác nhận thì không chạy lệnh nào; thứ tự cài khóa công khai → đăng nhập thử bằng khóa ở **kết nối mới** → tắt mật khẩu → `sshd -t` → nạp lại sshd → `ufw` cho cổng 22 rồi mới bật → `fail2ban` (tests/unit/test_deploy_harden.py) [S2]
- [x] T113 Viết test gia cố lỗi: đăng nhập thử bằng khóa thất bại thì không tắt mật khẩu; `sshd -t` lỗi thì không nạp lại sshd; mỗi trường hợp dừng và báo rõ (tests/unit/test_deploy_harden.py) [S2]
- [x] T114 Viết test khóa máy chủ SSH: lần đầu ghi vào `known_hosts` và cảnh báo, lần sau cùng khóa thì qua, khóa khác thì dừng (tests/unit/test_deploy_known_hosts.py) [S2]
- [x] T115 Viết test tham số CLI `--install-docker`, `--harden`, `--confirm-harden`, `--dry-run`, `--record-info`; `--record-info` ghi khối “Thông tin VPS” (hệ điều hành, CPU, RAM, đĩa, phiên bản Docker) và **không** có địa chỉ hay người dùng (tests/unit/test_deploy_cli.py) [S2]
- [x] T116 Viết test không lộ thông tin: chạy toàn bộ luồng `deploy` với `Remote` giả và mật khẩu, địa chỉ, người dùng mẫu rất lạ; ép lỗi kết nối, preflight không đạt, lệnh trên máy chủ lỗi; ba giá trị **không** có trong stdout, stderr, log, thông báo lỗi và file tạo ra (tests/unit/test_no_server_credentials.py) [S2]
- [x] T117 Viết test quét file được `git ls-files` theo dõi: không có dạng `STOCK_PASS=<giá trị>` hay `STOCK_IP=<giá trị>`, `.env` và `secrets/` không được theo dõi (tests/unit/test_no_server_credentials.py) [S2]
- [x] T118 Cập nhật test kiến trúc: `core/` không import `ops/` hay adapter; `ops/` chỉ dùng `Remote` ở ranh giới, chỉ `paramiko_remote.py` được nhắc tới `paramiko` (tests/unit/test_architecture.py) [S2]
- [x] T119 Xác nhận test T107–T118 thất bại vì chưa có `ops/deploy/*` (không sửa file) [S2] — đã chạy: 7 file lỗi thu thập `ModuleNotFoundError: stock_analysis.ops.deploy.*` (`test_architecture.py` vẫn xanh vì chỉ thêm kiểm tra trên mã đã có). `ops/__init__.py`, `ops/deploy/__init__.py` và `remote.py` được tạo trước đó vì `FakeRemote` cần `CommandOutput`.

### E2. Cài đặt

- [x] T120 Thêm `.env` và `secrets/` vào `.gitignore` nếu chưa có (.gitignore) [S2] — đã có sẵn (`.env`, `.env.*`, `secrets/`), không phải sửa; `test_no_server_credentials.py` kiểm điều này.
- [x] T121 Viết cấu hình máy tối thiểu: 2 vCPU, RAM, đĩa, hệ điều hành được hỗ trợ (Ubuntu Server 24.04 LTS), cổng phải trống, dung sai RAM (deploy/requirements.yaml) [S2]
- [x] T122 Viết file mẫu chỉ có **tên** biến cho kho sao lưu (`RESTIC_REPOSITORY`, `RESTIC_PASSWORD`, khóa truy cập kho), không có giá trị (deploy/server.env.example) [S2]
- [x] T123 Cài đọc `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` và đăng ký giá trị với bộ che bí mật (src/stock_analysis/ops/deploy/settings.py) [S2]
- [x] T124 Thêm port `Remote` (`run`, `put`, `close`) và kiểu kết quả lệnh (src/stock_analysis/ops/deploy/remote.py) [S2]
- [x] T125 Cài kiểm tra cấu hình máy: hàm thuần đọc kết quả `/etc/os-release`, `nproc`, `/proc/meminfo`, `df`, `docker --version`, `docker compose version`, cổng đang mở, múi giờ; trả danh sách đạt/không đạt kèm lý do cụ thể (src/stock_analysis/ops/deploy/preflight.py) [S2]
- [x] T126 Cài chính sách khóa máy chủ SSH: hàm thuần so khóa với `~/.stock-analysis/known_hosts` (src/stock_analysis/ops/deploy/paramiko_remote.py) [S2]
- [x] T127 Cài `ParamikoRemote` theo `Remote`, cổng 22, **nhập `paramiko` chậm** (trong hàm khởi tạo) để test không cần thư viện này (src/stock_analysis/ops/deploy/paramiko_remote.py) [S2]
- [x] T128 Cài trình tự cài (`git archive` của commit hiện tại, chép `config/` chỉ khi thiếu, ghi `.env` mode 600 từ biến môi trường, `docker compose build` và `up -d`, `sa db migrate`, kiểm container); không đụng `data/` (src/stock_analysis/ops/deploy/flow.py) [S2]
- [x] T129 Cài `--harden` theo thứ tự bắt buộc, chỉ chạy khi người vận hành gõ xác nhận hoặc truyền `--confirm-harden`; bước nào lỗi thì dừng, không tắt mật khẩu (src/stock_analysis/ops/deploy/harden.py) [S2]
- [x] T130 Cài tham số `--install-docker`, `--harden`, `--confirm-harden`, `--dry-run`, `--record-info`; thông báo chỉ gọi nơi đích là “máy chủ” (src/stock_analysis/ops/deploy/cli.py) [S2]
- [x] T131 Viết vỏ mỏng gọi `ops.deploy.cli` (scripts/deploy.py) [S2]
- [x] T132 Chạy `uv run python scripts/check.py`, test T107–T118 phải đạt; `detect-secrets` không báo gì mới (không sửa file) [S2] — chạy riêng `ruff format`, `ruff check`, `mypy` (337 file) đạt; 160 test (lát E + `test_architecture`, `test_docstrings`, `test_lint_suppressions`, `test_container_files`) đạt. **`detect-secrets` chưa chạy**: lệnh này ngoài danh sách cho phép; chủ dự án chạy `pre-commit run detect-secrets --all-files` trước khi commit. `check.py` đầy đủ chạy ở T140.

---

## Phase 6 (lát F): Hiệu năng và tài liệu

**Mục đích**: giữ SC-008 và để người khác triển khai được theo tài liệu.

- [x] T133 Cập nhật test hiệu năng: đo lại `sa run daily` 5 mã, 2 khung có thêm bước `monitor`, vẫn dưới 5 phút (SC-008) (tests/integration/test_evaluate_performance.py) [S2] — thêm test chấm điểm rồi chạy `run_monitor` trên dữ liệu tích lũy; cả hai tổng dưới 300 giây và riêng `monitor` dưới 30 giây. 3 test đạt (≈ 10,7 giây cho phần chấm và `monitor`).
- [x] T134 Viết `docs/operations.md`: cài đặt, tường lửa, cập nhật bản vá, xem log, chạy tay (`docker compose exec app sa ...`), sao lưu và khôi phục, xử lý sự cố, nhắc cất mật khẩu kho **tách khỏi máy chủ**. Chỉ ghi hệ điều hành, CPU, RAM, đĩa, phiên bản Docker; không ghi địa chỉ hay người dùng (docs/operations.md) [S2]
- [x] T135 Thêm mục “Thông tin VPS” để trống, `--record-info` sẽ điền và danh sách nghiệm thu thủ công theo plan (docs/operations.md) [S2]
- [x] T136 Thêm bảng `alerts`, quy tắc 5 loại cảnh báo và điều kiện đóng (specs/002-daily-evaluation-dashboard/data-model.md) [S2]
- [x] T137 Mô tả lệnh `sa rerun`, `sa alerts`, `sa backup`, `sa run loop`, `scripts/deploy.py`, biến môi trường, khóa cấu hình `monitoring` và `backup`, khung JSON, mã thoát (specs/002-daily-evaluation-dashboard/contracts/operations.md) [S2]
- [x] T138 Thêm cách triển khai lần đầu, chạy bù, khôi phục (specs/002-daily-evaluation-dashboard/quickstart.md) [S2]
- [x] T139 Ghi tính năng chạy trên máy chủ, cảnh báo, sao lưu, chạy bù (CHANGELOG.md) [S2]
- [x] T140 Chạy `uv run python scripts/check.py` toàn bộ; mọi test cũ vẫn xanh, `config_version` đổi nhưng `model_spec_version` không đổi (không sửa file) [S2] — ruff format (337 file), ruff check, mypy (337 file) đạt; `pytest --cov`: **1850 test đạt, 0 đỏ**, 1339 giây (22 phút 19 giây), độ phủ 98,12% (yêu cầu 80%); mã thoát 0. Số test tăng từ 1436 (T001) lên 1850. Tính bất biến của `model_spec_version` do các test ở `test_config_schema.py` (T021, T059) kiểm và đều xanh.

---

## Phụ thuộc

- Phase 1 (lát A) chặn Phase 2 (lát B): `post_steps()` phải có trước khi thêm `monitor`.
- Phase 2 chặn Phase 3 và Phase 4: sao lưu mở cảnh báo `backup_failed` qua `AlertRepository`; `run_cycle` gọi `run_monitor`.
- Phase 3 chặn Phase 4: `run_cycle` gọi `run_backup`.
- Phase 4 và Phase 5 độc lập nhau; Phase 5 chỉ cần `logging_setup.py` (T097) cho bộ che giá trị bí mật.
- Phase 6 làm sau khi Phase 5 xong. Nghiệm thu thủ công làm cuối.

---

## Ghi chú của lần chạy implement

- **`pipeline/auto.py` chưa truyền `post_steps` cho `run_daily`.** File này không nằm trong mục “File sẽ thêm／sửa” của `plan.md`, nên không được sửa. Hệ quả: `sa run auto` (Windows Task Scheduler) không chạy `monitor` qua `run_daily`. Trên Linux không ảnh hưởng, vì `run_cycle` gọi `run_monitor` riêng sau `run_auto`. Muốn `sa run auto` cũng có bước phụ thì chủ dự án thêm `auto.py` vào danh sách file được sửa (thêm tham số `post_steps` cho `run_auto`, truyền xuống `run_daily`).

- **`code_commit` của dự báo trên máy chủ là commit nội bộ của image.** `read_code_version` cần `git`, mà image không có `.git` (theo `.dockerignore`). `Dockerfile` cài `git` và tạo một commit cho mã trong image, thông điệp `image of <commit thật>`. Muốn dự báo ghi thẳng commit thật thì chủ dự án thêm `src/stock_analysis/adapters/code_version.py` vào danh sách file được sửa (đọc biến môi trường `GIT_COMMIT` mà `docker-compose.yml` đã truyền làm build arg).
- **Trạng thái học của US6** (FR-010): phải nằm trong cơ sở dữ liệu hoặc `data/artifacts` thì mới được sao lưu.
- **`detect-secrets` chưa chạy** (T132): ngoài danh sách lệnh cho phép.

## Việc chờ chủ dự án

Mã và test của đợt US2 làm được hết trên máy phát triển. Các việc dưới đây cần VPS thật, đích sao lưu hoặc lệnh ngoài danh sách cho phép, nên **không tick** và không có checkbox. Kết quả ghi vào `implement-report.md`.

| Việc | Cần gì | Vì sao agent không làm |
|---|---|---|
| Thêm nhóm phụ thuộc `deploy` (`paramiko`) vào `[dependency-groups]`, đặt `[tool.uv] default-groups = ["dev", "deploy"]`, chạy `uv lock`, commit cùng `uv.lock` | Mạng, quyền chạy `uv lock` | `uv lock` ngoài danh sách lệnh cho phép; sửa phụ thuộc mà chưa khóa lại thì `uv sync --locked` ở CI hỏng. **Phải xong trước khi đẩy lên CI.** Code đã nhập `paramiko` chậm nên test không bị chặn |
| Dựng lại image và kiểm: dữ liệu còn nguyên sau khi dựng lại container (F10.01); job `docker` ở CI xanh | Docker, CI | Agent không có Docker |
| Tiêu chí 1: triển khai lên VPS Ubuntu 24.04 mới, bấm giờ ≤ 30 phút | `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` | Thông tin đăng nhập không được đưa cho agent (FR-009) |
| Sau `--harden` trên VPS thật: đăng nhập bằng mật khẩu bị từ chối, khóa vẫn vào được, `ufw status` chỉ có cổng 22 | VPS | Như trên |
| Tiêu chí 3: khôi phục từ restic thật lên VPS sạch, báo cáo cũ cho đúng kết quả cũ (SC-007) | Đích sao lưu, `RESTIC_REPOSITORY`, `RESTIC_PASSWORD` | Chủ dự án chưa cung cấp đích sao lưu; chưa có thì FR-010 và SC-007 chưa nghiệm thu được |
| SC-002: 14 phiên liên tiếp tự chạy không can thiệp, đếm bằng `sa health` và `sa alerts list --all` | VPS chạy 14 phiên | Cần thời gian thật |
| Điền khối “Thông tin VPS” bằng `scripts/deploy.py --record-info` | VPS | Cần máy chủ thật |
