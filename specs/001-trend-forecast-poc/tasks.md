---

description: "Danh sách task cho PoC dự báo xu thế (Phase 1)"
---

# Tasks: PoC dự báo xu thế cho 5 mã cổ phiếu (Phase 1)

**Đầu vào**: các tài liệu trong `specs/001-trend-forecast-poc/`: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md). Đặc tả từng tính năng (`F1.02`, `F5.02`…) ở [features.md](../../docs/features.md).

**Test**: bắt buộc viết trước code, theo nguyên tắc II của [constitution](../../.specify/memory/constitution.md) và `test_first: true` trong `.specify/speckit-companion.json`.

## Cách đọc

Mẫu một task: `- [ ] T### [P] [US#] việc cần làm, kèm đường dẫn file`

- **Mỗi task chỉ sửa một file.** Ngoại lệ duy nhất: file `__init__.py` rỗng của một gói mới được tạo cùng task đầu tiên của gói đó.
- **[P]**: các task `[P]` đứng liền nhau làm song song được. Task không có `[P]` phải chờ mọi task phía trên trong cùng phase.
- Mã task chỉ để tham chiếu. **Thứ tự làm theo vị trí trong file**, nên T315 và T317–T329 nằm xen giữa các task khác.
- **[US#]**: thuộc User Story nào trong spec.
- “Ràng buộc: `data-model.md` `bảng.cột`” nghĩa là quy tắc của trường đó nằm ở [data-model.md](./data-model.md). Task không chép lại quy tắc.
- Mỗi phase chia thành các **lát** nhỏ: viết test → chạy để thấy test thất bại → viết code. Lát xong khi `uv run python scripts/check.py` đạt.
- Task “xác nhận thất bại” chỉ chạy lệnh, không sửa file. Test phải thất bại vì **chưa có code**, không phải vì gõ sai hay thiếu dữ liệu mẫu.

---

## Phase 1: Setup

**Mục đích**: có khung dự án cài được bằng một lệnh, và dữ liệu mẫu cho mọi test sau này.

### 1A. Cập nhật tài liệu nguồn (đã duyệt và làm xong ngày 2026-12-19)

`features.md` được ưu tiên hơn plan, nên phải sửa trước khi viết code liên quan. Lý do từng thay đổi ở [plan.md](./plan.md), mục “Điểm khác với `features.md`”.

- [x] T001 Chép `docs/features.md` v0.6 thành `docs/archive/features-v0.6.md`
- [x] T002 Sửa mục F5.02 bước 6 trong `docs/features.md`: khi nhận định đi ngang và ADX thấp thì `strength = 1 − |score| / dead_zone` (R11)
- [x] T003 Sửa mục F7.01 trong `docs/features.md`: `min_train_sessions` từ 500 thành 400 (R12)
- [x] T004 Sửa mục F9.02 trong `docs/features.md`: giờ chạy 17:30 thành 21:45, ở cả phần Input và tiêu chí chấp nhận (R2)
- [x] T005 Thêm `sa run auto`, `sa schedule`, `sa experiment edit` vào bảng lệnh F8.01, rồi nâng version lên 0.7 và ghi lịch sử thay đổi trong `docs/features.md`

### 1B. Khung dự án

- [X] T006 [P] Tạo `.python-version` ghim Python 3.13
- [X] T007 [P] Tạo `pyproject.toml`: gói `stock_analysis` theo cấu trúc `src/`, lệnh `sa`, thư viện chạy và thư viện phát triển đúng bảng R3 (`TA-Lib` chỉ ở nhóm phát triển)
- [X] T008 [P] Tạo `src/stock_analysis/__init__.py` có docstring và `__version__`
- [X] T009 [P] Bổ sung `.gitignore`: `.venv/`, `.env`, `secrets/`, `config/local.yaml`, cache của pytest, mypy, ruff và file độ phủ
- [X] T010 Thêm cấu hình công cụ vào `pyproject.toml`: ruff; mypy strict cho `core`, `indicators`, `analyzers`, `aggregators`, `backtest`; pytest (chế độ import `importlib`, chặn mạng bằng `pytest-socket`); độ phủ tối thiểu 80% cho năm gói đó
- [X] T011 Chạy `uv lock` để tạo `uv.lock`, rồi chạy `uv sync` để chắc chắn mọi gói cài được
- [X] T324 Viết `tests/unit/test_check_script.py`: nạp `scripts/check.py` theo đường dẫn file, thay phần gọi lệnh bằng hàm giả; chạy đúng thứ tự ruff format, ruff check, mypy, pytest; một bước lỗi thì dừng, không chạy bước sau và trả mã khác 0; mọi bước đạt thì trả 0
- [X] T325 Xác nhận test thất bại: `uv run pytest tests/unit/test_check_script.py`
- [X] T012 [P] Tạo `scripts/check.py`: chạy lần lượt ruff format, ruff check, mypy, pytest; dừng và trả mã khác 0 khi có bước lỗi
- [X] T013 [P] Tạo `.secrets.baseline` bằng `detect-secrets scan`
- [X] T014 [P] Tạo `.pre-commit-config.yaml` chạy ruff, mypy và `detect-secrets` (dùng `.secrets.baseline`)
- [X] T015 Tạo `.github/workflows/check.yml` chạy `uv run python scripts/check.py` trên Windows và Linux

### 1C. Dữ liệu mẫu và công cụ cho test

- [X] T315 **Việc của người**: đối chiếu 5 mã với danh sách VN30 hiện hành của HOSE, ghi kết quả và ngày tra cứu vào `specs/001-trend-forecast-poc/checklists/acceptance.md`. Phải xong trước T016, theo `requirements.md` mục 12.2. Nếu có mã đã ra khỏi rổ thì bốc lại đúng mã đó theo mục này và sửa danh sách mã trong tài liệu trước khi làm tiếp
- [X] T016 Viết `scripts/spike/extract_fixtures.py`: nhận `--dataset raw|adjusted|index`, đọc zip trong `data/raw/cafef/20261218/`, ghi một file CSV đúng định dạng CafeF. Chỉ giữ 5 mã và VNINDEX, gồm đoạn liên tục 03/01/2023–28/06/2024 và 10 phiên quanh mỗi trường hợp trong bảng “Đặc điểm đã biết” của `contracts/cafef-files.md`, cộng MBB 12/07/2021 và VCB 12/03/2025
- [X] T017 [P] Chạy script trên để tạo `tests/fixtures/cafef/raw.csv`
- [X] T018 [P] Chạy script trên để tạo `tests/fixtures/cafef/adjusted.csv`
- [X] T019 [P] Chạy script trên để tạo `tests/fixtures/cafef/index.csv`
- [X] T020 [P] Viết `tests/helpers/cafef_zip.py`: cắt dữ liệu mẫu theo khoảng ngày và đóng thành zip đúng tên file của CafeF cho một ngày `D` bất kỳ
- [X] T021 [P] Viết `tests/helpers/clock.py`: đồng hồ giả, đặt và tua thời gian được
- [X] T022 [P] Viết `tests/helpers/bars.py`: sinh chuỗi giá giả với seed cố định (tăng đều, giảm đều, đi ngang, đi ngang hẹp rồi phá vỡ, khối lượng bằng 0, giá không đổi)
- [X] T023 Viết `tests/conftest.py`: fixture thư mục tạm, cấu hình tạm và đồng hồ giả dùng chung

**Điểm kiểm tra**: `uv sync` chạy được trên bản clone mới; ba file mẫu có đủ các trường hợp đặc biệt.

---

## Phase 2: Nền tảng (chặn mọi User Story)

**Mục đích**: cấu hình, lịch, nhật ký, plugin, cơ sở dữ liệu và khung dòng lệnh.

### 2A. Cấu hình

- [X] T024 [P] Viết `tests/unit/test_config_schema.py`: khóa lạ, thiếu khóa, sai kiểu, ngoài miền giá trị và mục “Quy tắc kiểm tra thêm” của `contracts/config.md` đều báo lỗi kèm đường dẫn khóa
- [X] T025 [P] Viết `tests/unit/test_config_loader.py`: thứ tự ưu tiên default → local hoặc `--config` → biến `SA_…` → tham số dòng lệnh; `config/default.yaml` hợp lệ và khớp giá trị trong `contracts/config.md`
- [X] T026 [P] Viết `tests/unit/test_config_version.py`: đổi thứ tự khóa không đổi mã; đổi `logging`, `schedule`, `storage` hoặc danh sách mã không đổi `model_spec_version`; đổi `labels.k` hoặc version của một plugin, của cách điều chỉnh giá hoặc của khung dự báo thì đổi; bí mật không nằm trong bản chụp
- [X] T027 Xác nhận test thất bại: `uv run pytest tests/unit/test_config_schema.py tests/unit/test_config_loader.py tests/unit/test_config_version.py`
- [X] T028 Viết `src/stock_analysis/core/errors.py`: lỗi cấu hình, lỗi dữ liệu nguồn, `LookAheadError`, lỗi đang bị khóa; mỗi lỗi mang ngữ cảnh mã, ngày, bước
- [X] T029 Viết `src/stock_analysis/config/schema.py`, phần 1: `universe`, `market_rules`, `storage`, `logging`; mọi model bất biến và cấm khóa lạ; `universe.symbols` có `name`, `is_vn30`, `suspended_from` không bắt buộc
- [X] T030 Bổ sung `src/stock_analysis/config/schema.py`, phần 2: `data_source`, `corporate_actions`, `quality`, `analysis`; `data_source` gồm cả `csv_cafef.format`
- [X] T031 Bổ sung `src/stock_analysis/config/schema.py`, phần 3: `indicators`, `analyzers`, `aggregator`, `labels`
- [X] T032 Bổ sung `src/stock_analysis/config/schema.py`, phần 4: `backtest`, `schedule`, `AppConfig` và các quy tắc kiểm tra chéo (ví dụ `locked_from` trùng ngày đầu một cửa sổ)
- [X] T033 [P] Tạo `config/default.yaml` đúng khối mặc định trong `contracts/config.md`
- [X] T034 [P] Tạo `config/corporate_actions.yaml` rỗng, kèm ví dụ trong chú thích theo F1.05
- [X] T035 [P] Tạo `config/mismatch_notes.yaml` rỗng, kèm ví dụ trong chú thích
- [X] T036 [P] Viết `src/stock_analysis/config/loader.py`: đọc, hợp nhất và kiểm tra cấu hình; lỗi nêu đường dẫn khóa và lý do
- [X] T037 [P] Viết `src/stock_analysis/config/version.py`: tính `config_version` và `model_spec_version` theo `contracts/config.md`; nhận danh sách `id@version` làm tham số

### 2B. Lịch giao dịch, bảng giá chuẩn, nhật ký, plugin

- [X] T038 [P] Viết `tests/unit/test_calendar.py`: Tết, 30/4–1/5, 2/9 của vài năm và đủ 13 ngày nghỉ năm 2027 ở R13; 23–24/01/2018 là `unscheduled`; `add_sessions` bỏ qua ngày nghỉ; hỏi ngày ngoài khoảng lịch phủ thì báo lỗi
- [X] T039 [P] Viết `tests/unit/test_bars_schema.py`: bảng giá thiếu cột, sai kiểu hoặc sai tên mã bị từ chối; bốn mức giá không hợp lệ vẫn được giữ nguyên
- [X] T040 [P] Viết `tests/unit/test_logging.py`: mọi dòng có cùng `run_id`; có `step`, `symbol` khi áp dụng; file xoay vòng theo ngưỡng nhỏ; chuỗi giống token bị che
- [X] T041 [P] Viết `tests/unit/test_registry.py`: đăng ký và tạo theo `id`; trùng `id` báo lỗi; `id` lạ báo lỗi kèm danh sách hợp lệ; sai tham số báo lỗi khi khởi tạo; plugin đang tắt không được tạo
- [X] T042 Xác nhận test thất bại: `uv run pytest tests/unit/test_calendar.py tests/unit/test_bars_schema.py tests/unit/test_logging.py tests/unit/test_registry.py`
- [X] T043 [P] Tạo `config/holidays_vn.yaml`: 2006–2026 lấy từ các ngày trong tuần không có VNINDEX, 2027 lấy từ bảng R13, kèm `valid_from`, `valid_through` và nhãn `unscheduled`. R13 ghi từ 2012, nhưng VNM có giá từ 19/01/2006 nên lịch phải phủ từ năm 2006
- [X] T044 [P] Viết `src/stock_analysis/core/calendar.py`: `TradingCalendar` với `is_trading_day`, `trading_days`, `previous_trading_day`, `next_trading_day`, `add_sessions`, theo F3.01
- [X] T045 [P] Viết `src/stock_analysis/core/bars.py`: hàm kiểm tra bảng giá theo schema chung ở F0.07 (a)
- [X] T046 [P] Viết `src/stock_analysis/core/run_context.py`: tạo `run_id` dạng UUID, giữ `run_id`, `step`, `symbol` bằng `contextvars`
- [X] T047 [P] Viết `src/stock_analysis/registry.py`: `register`, `create` và các decorator `register_indicator`, `register_analyzer`, `register_aggregator`, `register_datasource`
- [X] T048 [P] Cập nhật `specs/001-trend-forecast-poc/research.md` mục R13: lịch dựng từ 2006 thay vì 2012, theo T043
- [X] T049 [P] Cập nhật `specs/001-trend-forecast-poc/contracts/config.md`: `holidays_vn.yaml` có thêm khóa `valid_from`
- [X] T050 Viết `src/stock_analysis/logging_setup.py`: log JSON mỗi dòng một bản ghi, file xoay vòng, bản dễ đọc trên màn hình, bộ lọc che bí mật
- [X] T051 Viết `tests/unit/test_architecture.py`: đọc lệnh import bằng `ast`; báo lỗi khi `core`, `indicators`, `analyzers`, `aggregators`, `backtest` dùng `adapters`, `cli`, `sqlite3` hoặc `httpx`; có một đoạn mã vi phạm mẫu để chứng minh test bắt được lỗi. Test này canh cấu trúc nên có thể đạt ngay

### 2C. Cơ sở dữ liệu và nhật ký chạy

- [X] T052 Viết `tests/contract/conftest.py`: fixture `repository` tham số hóa theo backend, dùng cơ sở dữ liệu tạm
- [X] T053 [P] Viết `tests/unit/test_migrator.py`: cơ sở dữ liệu trống được tạo đủ bảng; chạy lại không lỗi; một migration hỏng không để lại thay đổi dở dang
- [X] T054 [P] Viết `tests/contract/test_repository_runs.py`: ghi, cập nhật và đọc lần chạy theo `(run_id, step, symbol)`; bản chụp cấu hình chỉ lưu lần đầu gặp mã mới
- [X] T321 [P] Viết `tests/contract/test_clock.py`: bộ test chung cho đồng hồ thật và đồng hồ giả; thời điểm trả về có múi giờ theo cấu hình
- [X] T055 Xác nhận test thất bại: `uv run pytest tests/unit/test_migrator.py tests/contract/test_repository_runs.py tests/contract/test_clock.py`
- [X] T056 [P] Tạo `src/stock_analysis/adapters/storage/sqlite/migrations/0001_runs.sql`: bảng `pipeline_runs`, `config_versions`. Ràng buộc: `data-model.md` `pipeline_runs.run_id`, `pipeline_runs.step`, `pipeline_runs.symbol`, `pipeline_runs.trigger`, `pipeline_runs.status`, `pipeline_runs.actions_hash`, `config_versions.config_version`, `config_versions.snapshot`
- [X] T057 [P] Viết `src/stock_analysis/core/models.py`, phần bản ghi chạy: `RunRecord`, `ConfigVersion`. Ràng buộc: `data-model.md` `pipeline_runs.trigger`, `pipeline_runs.status`, `pipeline_runs.actions_hash`, `config_versions.model_spec_version`
- [X] T058 [P] Viết `src/stock_analysis/adapters/storage/sqlite/connection.py`: mở kết nối, bật WAL và khóa ngoại, hàm transaction
- [X] T059 Viết `src/stock_analysis/core/ports.py` với `Clock` và `RunRepository`, có docstring
- [X] T060 [P] Viết `src/stock_analysis/adapters/storage/sqlite/migrator.py`: chạy các file SQL đánh số, mỗi file một transaction; trả phiên bản hiện tại
- [X] T061 [P] Viết `src/stock_analysis/adapters/storage/sqlite/runs.py`: cài `RunRepository`
- [X] T062 [P] Viết `src/stock_analysis/adapters/system_clock.py`: `Clock` thật theo múi giờ trong cấu hình
- [X] T063 Viết `src/stock_analysis/adapters/storage/sqlite/repository.py`: lớp `SqliteRepository` ghép các phần, hiện mới có `runs`

### 2D. Khung dòng lệnh

- [X] T064 [P] Viết `tests/unit/test_disclaimer.py`: tuyên bố có đủ tiếng Việt và tiếng Anh; hàm chèn dùng được cho Markdown, màn hình và JSON
- [X] T065 [P] Viết `tests/integration/test_cli_config_db.py`: `sa config validate`, `sa config show`, `sa db migrate`, `sa db status`; cấu hình sai trả mã 2; khung `--json` đúng `contracts/cli.md`; mọi lệnh in `run_id`; `show` không lộ bí mật
- [X] T066 Xác nhận test thất bại: `uv run pytest tests/unit/test_disclaimer.py tests/integration/test_cli_config_db.py`
- [X] T067 [P] Viết `src/stock_analysis/reporting/disclaimer.py`: văn bản song ngữ theo `requirements.md` mục 1.4 và hàm chèn dùng chung
- [X] T068 [P] Viết `src/stock_analysis/cli/output.py`: khung kết quả `--json`, mã thoát 0–3, đổi lỗi cấu hình thành mã 2
- [X] T069 [P] Viết `src/stock_analysis/cli/composition.py`: nơi duy nhất ghép lõi với adapter, gồm nạp cấu hình, nhật ký, đồng hồ, repository và plugin có sẵn trong gói
- [X] T070 Viết `src/stock_analysis/cli/app.py`: tạo ứng dụng typer, tự nạp mọi module trong `cli/commands/` qua hàm `register(app)`. Nhờ vậy thêm lệnh mới không phải sửa file này
- [X] T071 [P] Viết `src/stock_analysis/cli/commands/config.py`: `sa config validate` và `sa config show`
- [X] T072 [P] Viết `src/stock_analysis/cli/commands/db.py`: `sa db migrate` và `sa db status`

**Điểm kiểm tra**: `uv run sa config validate` và `uv run sa db migrate` chạy được; `scripts/check.py` đạt. Từ đây làm được US1.

---

## Phase 3: User Story 1 – Có dữ liệu giá đầy đủ cho 5 mã (P1) 🎯 MVP

**Mục tiêu**: tải hoặc nạp tay file CafeF, lưu nguyên bản, đưa giá của 5 mã vào cơ sở dữ liệu và dựng lại được từ file gốc.

**Kiểm tra độc lập**: nạp dữ liệu vào kho trống, xem bảng tóm tắt số phiên, ngày đầu, ngày cuối, nguồn của từng mã. Nạp lại lần hai không có dòng mới.

### 3A. Kho thô và bảng giá

- [X] T073 [P] [US1] Viết `tests/contract/test_raw_store.py`: ghi hai nội dung khác nhau cùng tên thì có hai file; cùng nội dung không tạo file mới; phát hiện mã băm sai; bị ngắt giữa chừng không để lại file dở; tìm file sớm nhất và mới nhất có một phiên; dựng lại danh mục từ `.meta.json`; `file_id` tính từ nội dung nên dựng lại cho cùng giá trị
- [X] T074 [P] [US1] Viết `tests/contract/test_repository_bars.py`: lưu và đọc giá gốc, giá điều chỉnh của nguồn, chỉ số; lỗi giữa chừng không để lại dữ liệu dở của một mã; lưu lịch sử thay đổi
- [X] T075 [P] [US1] Viết `tests/unit/test_bar_merge.py`: đủ sáu tình huống trong bảng “Khi nạp, mỗi mã là một transaction” của `data-model.md`
- [X] T076 [US1] Xác nhận test thất bại: `uv run pytest tests/contract/test_raw_store.py tests/contract/test_repository_bars.py tests/unit/test_bar_merge.py`
- [X] T077 [P] [US1] Tạo `src/stock_analysis/adapters/storage/sqlite/migrations/0002_prices.sql`: `raw_files`, `instruments`, `daily_bars`, `daily_bars_history`, `source_adjusted_bars`, `index_bars`. Ràng buộc: `data-model.md` `raw_files.file_id`, `raw_files.dataset`, `raw_files.sha256`, `raw_files.origin`, `instruments.symbol`, `instruments.status`, `daily_bars.symbol`, `daily_bars.date`, `daily_bars.file_id`, `daily_bars_history.reason`, `source_adjusted_bars.symbol`, `source_adjusted_bars.date`, `source_adjusted_bars.source`, `index_bars.index_code`, `index_bars.date`, `instruments.suspended_from`
- [X] T078 [P] [US1] Bổ sung `src/stock_analysis/core/models.py`: `RawFile`, `RawFileSet`, `FetchResult`, `BarBatch`, `RowError`, `Instrument`. Ràng buộc: `data-model.md` `raw_files.source`, `raw_files.dataset`, `raw_files.file_date`, `raw_files.origin`, `instruments.status`, `instruments.suspended_from`
- [X] T079 [US1] Bổ sung `src/stock_analysis/core/ports.py`: `MarketDataSource`, `RawStore`, `BarRepository` theo `contracts/plugins.md`
- [X] T080 [P] [US1] Viết `src/stock_analysis/core/bar_merge.py`: hàm thuần so dữ liệu mới với dữ liệu đã lưu, trả về dòng thêm, dòng thay thế và cảnh báo. Ràng buộc: `data-model.md` `daily_bars.open`, `daily_bars.high`, `daily_bars.low`, `daily_bars.close`, `daily_bars.volume`, `daily_bars.derived`, `daily_bars_history.reason`
- [X] T081 [P] [US1] Viết `src/stock_analysis/adapters/storage/raw_store.py`: ghi file tạm rồi đổi tên, kèm `.meta.json`; kiểm mã băm mỗi lần đọc; tính `file_id`; đặt file đúng bố cục thư mục ở `data-model.md`. Ràng buộc: `data-model.md` `raw_files.file_id`, `raw_files.sha256`, `raw_files.path`, `raw_files.size_bytes`, `raw_files.fetched_at`
- [X] T082 [P] [US1] Viết `src/stock_analysis/adapters/storage/sqlite/bars.py`: cài `BarRepository`, mỗi mã một transaction. Ràng buộc: `data-model.md` `daily_bars.ingested_at`, `daily_bars_history.replaced_at`, `daily_bars_history.replaced_by_file_id`
- [X] T083 [US1] Ghép `bars` vào `src/stock_analysis/adapters/storage/sqlite/repository.py`

### 3B. Đọc và tải file CafeF

- [X] T084 [P] [US1] Viết `tests/unit/test_cafef_names.py`: tạo địa chỉ, tên zip và tên file bên trong từ ngày `D`; nhận ra `dataset` và ngày từ tên file nạp tay; tên lạ báo lỗi
- [X] T085 [P] [US1] Viết `tests/unit/test_cafef_reader.py`: giá đổi sang đồng, chỉ số giữ điểm; thiếu cột thì nêu tên cột và không trả dòng nào; dòng hỏng nêu số dòng, đúng theo `on_bad_row`; dòng trùng mã và ngày xử lý đúng mục “Dòng trùng trong file” của `contracts/cafef-files.md`; zip cắt cụt, sai tiêu đề hoặc không có dòng ngày `D` bị từ chối; đổi tên cột hoặc `price_multiplier` trong cấu hình thì đọc được file tương ứng, không sửa code
- [X] T086 [P] [US1] Viết `tests/unit/test_cafef_download.py` với máy chủ giả: đủ sáu dòng trong bảng “Quy tắc khi tải” của `contracts/cafef-files.md`, gồm trường hợp phiên liền trước cũng 404 thì báo có thể đã đổi địa chỉ; thiếu `Last-Modified` vẫn chạy; tên chương trình gửi đi chỉ là `stock-analysis`
- [X] T087 [P] [US1] Viết `tests/contract/test_market_data_source.py`: bộ test chung cho mọi nguồn giá theo `contracts/plugins.md`, chạy trên ba file mẫu; nạp tay và tải tự động cùng một file cho kết quả giống nhau
- [X] T088 [US1] Xác nhận test thất bại: `uv run pytest tests/unit/test_cafef_names.py tests/unit/test_cafef_reader.py tests/unit/test_cafef_download.py tests/contract/test_market_data_source.py`
- [X] T089 [US1] Viết `src/stock_analysis/adapters/datasource/cafef_names.py`: đổi qua lại giữa ngày, `dataset`, địa chỉ và tên file
- [X] T090 [US1] Viết `src/stock_analysis/adapters/datasource/cafef_reader.py`: mở zip, kiểm tra, đọc CSV, lọc mã, đổi đơn vị, phát hiện dòng trùng, gom lỗi theo dòng; đọc theo `csv_cafef.format`, không ghi cứng tên cột hay đơn vị
- [X] T091 [US1] Viết `src/stock_analysis/adapters/datasource/cafef_download.py`: hỏi header trước, tải theo luồng, thử lại với khoảng chờ tăng dần, trả `ready`, `not_published` hoặc `failed`; khi gặp 404 thì hỏi header file chỉ số của phiên giao dịch liền trước để nhận ra địa chỉ bị đổi
- [X] T092 [US1] Viết `src/stock_analysis/adapters/datasource/csv_cafef.py`: ghép ba phần trên thành nguồn `csv_cafef` và đăng ký với registry; phiên `D` chỉ sẵn sàng khi cả ba file hợp lệ và VNINDEX có dòng ngày `D`

### 3C. Nạp và dựng lại dữ liệu

- [X] T093 [P] [US1] Viết `tests/unit/test_ingest.py`: một mã lỗi không ảnh hưởng bốn mã còn lại; không lưu giá trước giờ chốt dữ liệu; file mới ít phiên hơn chỉ cảnh báo; giá nguồn sửa được cảnh báo; nguồn chưa có phiên `D` thì ghi `waiting`, lần gọi sau lấy được; `--from`, `--to`, `--dry-run`; mã có `suspended_from` được lưu là `suspended`
- [X] T094 [P] [US1] Viết `tests/integration/test_cli_ingest.py`: nạp vào kho trống in đủ tóm tắt từng mã; nạp lại có 0 dòng mới; nạp file mới hơn chỉ thêm phiên mới và ghi đúng file nguồn; mã thoát 0, 1, 2, 3
- [X] T095 [P] [US1] Viết `tests/integration/test_cli_reprocess.py`: xóa cơ sở dữ liệu rồi dựng lại từ kho thô cho `daily_bars` giống hệt, không gọi mạng; chạy lại lần hai không tạo dòng trùng; lỗi ở một mã không làm hỏng bốn mã còn lại và trả mã 1; giá từng bị từ chối vì tải trước giờ chốt dữ liệu vẫn bị từ chối khi dựng lại vào ngày khác
- [X] T096 [US1] Xác nhận test thất bại: `uv run pytest tests/unit/test_ingest.py tests/integration/test_cli_ingest.py tests/integration/test_cli_reprocess.py`
- [X] T097 [US1] Viết `src/stock_analysis/pipeline/ingest.py`, phần 1: nạp từ danh sách file đã có trong kho thô, gồm danh sách mã, giá gốc, giá điều chỉnh và VNINDEX; trả tóm tắt theo mã
- [X] T098 [US1] Bổ sung `src/stock_analysis/pipeline/ingest.py`, phần 2: lấy file qua `fetch` hoặc `--file`, chặn giá chưa chốt, ghi `pipeline_runs` theo mã. Ràng buộc: `data-model.md` `pipeline_runs.status`, `pipeline_runs.target_session`
- [X] T099 [US1] Viết `src/stock_analysis/pipeline/reprocess.py`: đọc mọi file trong kho thô theo thứ tự thời điểm tải và chạy lại bước nạp; xét giờ chốt dữ liệu theo `raw_files.fetched_at` của từng file, không theo giờ hiện tại; ghi `pipeline_runs` theo mã với bước `reprocess`
- [X] T100 [US1] Ghép kho thô và nguồn giá vào `src/stock_analysis/cli/composition.py`
- [X] T101 [P] [US1] Viết `src/stock_analysis/cli/commands/ingest.py`: `sa ingest` theo `contracts/cli.md`
- [X] T102 [P] [US1] Viết `src/stock_analysis/cli/commands/reprocess.py`: `sa reprocess`

**Điểm kiểm tra**: chạy bước 1 của `quickstart.md` với bộ file ngày 18/12/2026. MBB có 3.768 phiên từ 01/11/2011; lần nạp thứ hai có 0 dòng mới.

---

## Phase 4: User Story 2 – Biết dữ liệu có đáng tin không (P1)

**Mục tiêu**: phát hiện lỗi dữ liệu, điều chỉnh giá đúng theo sự kiện, tự suy ra sự kiện còn thiếu và báo mọi chỗ chưa chắc chắn.

**Kiểm tra độc lập**: đưa vào dữ liệu có lỗi cố ý và các sự kiện đã tính tay, so với đáp án. Cần US1 để có dữ liệu thật, nhưng mọi test của phần tính toán chạy được bằng dữ liệu mẫu.

### 4A. Quy tắc chất lượng

- [X] T103 [P] [US2] Viết `tests/unit/test_quality_bars.py`: `Q_OHLC_ORDER`, `Q_NON_NEGATIVE`, `Q_DUPLICATE`, `Q_ORDER`, mỗi quy tắc có dữ liệu sai cố ý và nêu đúng mã, ngày, mức. Bảng giá trong cơ sở dữ liệu không thể có dòng trùng, nên test truyền thẳng bảng dựng sẵn; dòng trùng trong file do T085 kiểm
- [X] T104 [P] [US2] Viết `tests/unit/test_quality_calendar.py`: `Q_MISSING_DAY`, `Q_EXTRA_DAY`, `Q_STALE`, `Q_FILE_DATE_GAP` nêu đúng file bị thiếu; lịch khác với ngày có VNINDEX thì cảnh báo
- [X] T105 [P] [US2] Viết `tests/unit/test_quality_series.py`: `Q_PRICE_JUMP` không báo ngày có sự kiện và có báo khi thiếu sự kiện; `Q_ZERO_VOLUME`; `Q_INSUFFICIENT`
- [X] T106 [P] [US2] Viết `tests/unit/test_eligibility.py`: mã chỉ bị bỏ qua khi chưa đủ lịch sử, tạm ngừng hoặc không có giá tại ngày phân tích; lỗi bốn mức giá không chặn; ngày trước `suspended_from` vẫn được phân tích, từ ngày đó trở đi bị bỏ qua; lần nạp `ok` gần nhất mới hơn lần `quality` hoặc `adjust` `ok` gần nhất thì bị bỏ qua và lý do nêu lệnh cần chạy; `actions_hash` của lần `quality` hoặc `adjust` đó khác giá trị hiện tại cũng bị bỏ qua như vậy
- [X] T107 [US2] Xác nhận test thất bại: `uv run pytest tests/unit/test_quality_bars.py tests/unit/test_quality_calendar.py tests/unit/test_quality_series.py tests/unit/test_eligibility.py`
- [X] T108 [US2] Bổ sung `src/stock_analysis/core/models.py`: `QualityIssue`. Ràng buộc: `data-model.md` `data_quality_issues.rule`, `data_quality_issues.severity`, `data_quality_issues.issue_id`, `data_quality_issues.date`
- [X] T109 [P] [US2] Viết `src/stock_analysis/core/quality/bars.py`: bốn quy tắc về từng dòng giá
- [X] T110 [P] [US2] Viết `src/stock_analysis/core/quality/calendar.py`: bốn quy tắc về ngày và phép so lịch với VNINDEX (FR-012, FR-016)
- [X] T111 [P] [US2] Viết `src/stock_analysis/core/quality/series.py`: ba quy tắc về chuỗi giá
- [X] T112 [P] [US2] Viết `src/stock_analysis/core/quality/eligibility.py`: xét mã có đủ điều kiện phân tích, trả lý do; nhận thời điểm của lần nạp, `quality` và `adjust` gần nhất, cùng `actions_hash` đã lưu và hiện tại, làm tham số. Ràng buộc: `data-model.md` `instruments.status`, `instruments.suspended_from`, `pipeline_runs.actions_hash`

### 4B. Sự kiện doanh nghiệp

- [X] T113 [P] [US2] Viết `tests/unit/test_model_corporate_action.py`: trường bắt buộc của từng loại sự kiện; người dùng không nhập được loại `inferred`; điều kiện của `verified`
- [X] T114 [P] [US2] Viết `tests/contract/test_corporate_action_source.py`: bộ test chung cho hai nguồn sự kiện; mục nhập tay thiếu `ratio` chỉ cảnh báo; file rỗng hoặc không có vẫn chạy; file không phải YAML báo lỗi cấu hình
- [X] T115 [P] [US2] Viết `tests/unit/test_infer_actions.py`: bỏ một cổ tức tiền trên 0,5% khỏi dữ liệu mẫu thì suy ra đúng ngày; thay đổi nhỏ hơn `inferred_min_change` bị bỏ qua; hệ số lấy từ file sớm nhất, file mới về không làm đổi
- [X] T116 [P] [US2] Viết `tests/unit/test_merge_actions.py`: nhập tay được ưu tiên; một mục nhập tay lỗi thì bỏ mọi mục nhập tay của ngày đó; nhập lệch một phiên không điều chỉnh hai lần và được báo; hai cổ tức tiền cùng ngày là hai sự kiện
- [X] T328 [P] [US2] Viết `tests/unit/test_actions_hash.py`: đổi một mục nhập tay của mã, một tham số trong `corporate_actions` hoặc phiên bản của cách điều chỉnh giá thì mã băm đổi; đổi thứ tự mục, đổi mục của mã khác hoặc đổi đường dẫn file thì không đổi
- [X] T117 [US2] Xác nhận test thất bại: `uv run pytest tests/unit/test_model_corporate_action.py tests/contract/test_corporate_action_source.py tests/unit/test_infer_actions.py tests/unit/test_merge_actions.py tests/unit/test_actions_hash.py`
- [X] T118 [US2] Bổ sung `src/stock_analysis/core/models.py`: `CorporateAction`. Ràng buộc: `data-model.md` `corporate_actions.type`, `corporate_actions.ratio`, `corporate_actions.amount`, `corporate_actions.price`, `corporate_actions.factor`, `corporate_actions.source`, `corporate_actions.source_ref`, `corporate_actions.verified`, `corporate_actions.seq`
- [X] T119 [US2] Bổ sung `src/stock_analysis/core/ports.py`: `CorporateActionSource`, `ActionRepository`, `QualityRepository`
- [X] T120 [P] [US2] Viết `src/stock_analysis/adapters/datasource/manual_corporate_actions.py`: đọc `config/corporate_actions.yaml`
- [X] T121 [P] [US2] Viết `src/stock_analysis/adapters/datasource/inferred_corporate_actions.py`: suy ra hệ số theo bước 1–3 của R6
- [X] T122 [P] [US2] Viết `src/stock_analysis/core/adjustment/merge.py`: hợp nhất hai nguồn theo bảng “Thiếu thông tin không làm dừng chương trình” và bước 4 của R6; cảnh báo ngày sự kiện không phải ngày giao dịch. Ràng buộc: `data-model.md` `corporate_actions.ex_date`, `corporate_actions.verified`
- [X] T329 [P] [US2] Viết `src/stock_analysis/core/adjustment/actions_hash.py`: hàm thuần tính mã băm đầu vào của bước xử lý sự kiện; nhận phiên bản của cách điều chỉnh giá làm tham số. Ràng buộc: `data-model.md` `pipeline_runs.actions_hash`

### 4C. Điều chỉnh giá và nhãn

- [X] T123 [P] [US2] Viết `tests/unit/test_adjustment_factors.py`: từng loại sự kiện tính tay; thưởng 20% cộng quyền mua 50% giá 10.000 với giá 40.000 cho 45.000/68.000; hai cổ tức tiền cùng ngày; sự kiện suy ra dùng thẳng hệ số
- [X] T124 [P] [US2] Viết `tests/unit/test_adjustment_series.py`: chỉ dùng sự kiện có ngày ≤ `as_of`; cổ tức tiền và sự kiện suy ra không đổi khối lượng; cổ tức cổ phiếu 20% nhân khối lượng trước đó với 1,2
- [X] T125 [P] [US2] Viết `tests/unit/test_derive_missing.py`: ẩn một phiên có thật rồi quy đổi, lệch không quá 0,5% và có dấu `derived`; phiên thiếu nằm ngay trước ngày sự kiện; luôn dùng file điều chỉnh sớm nhất có phiên đó; thiếu ở cả hai file thì để trống
- [X] T126 [P] [US2] Viết `tests/unit/test_compare_adjusted.py`: tách “thiếu ngày”, “lệch giá”, “suy ra”; gom theo ngày tỷ số đổi; bỏ qua phiên quy đổi; nhập sai tỷ lệ thì báo đúng ngày
- [X] T127 [P] [US2] Viết `tests/unit/test_labels.py`: tính tay cho `atr` và `fixed`; *N* phiên cuối không có nhãn; phiên đích thiếu giá thì không có nhãn; phiên thiếu ở giữa không làm lệch phiên đích; ngày hưởng quyền không tạo nhãn giảm giả
- [X] T128 [P] [US2] Tạo `tests/fixtures/real_events.yaml`: bốn sự kiện ở bảng cuối R6 với giá trước ngày sự kiện, phép tính tay và kết quả; `source_ref` để trống cho tới T153
- [X] T129 [US2] Viết `tests/unit/test_adjustment_real_events.py`: giá điều chỉnh của từng sự kiện trong `tests/fixtures/real_events.yaml` lệch không quá 0,1% so với tính tay (SC-003)
- [X] T130 [US2] Xác nhận test thất bại: `uv run pytest tests/unit/test_adjustment_factors.py tests/unit/test_adjustment_series.py tests/unit/test_derive_missing.py tests/unit/test_compare_adjusted.py tests/unit/test_labels.py tests/unit/test_adjustment_real_events.py`
- [X] T131 [US2] Viết `src/stock_analysis/core/adjustment/factors.py`: gộp mọi sự kiện trong một ngày thành một hệ số giá và một hệ số khối lượng theo F3.03; có hàm tính hệ số tích lũy đến một ngày; khai báo `version` của cách điều chỉnh; phiên bản này bao trùm nhóm `adjustment` trong `contracts/config.md`
- [X] T132 [P] [US2] Viết `src/stock_analysis/core/adjustment/series.py`: điều chỉnh chuỗi giá đến `as_of`. Ràng buộc: `data-model.md` `adjusted_bars.adj_factor`, `adjusted_bars.vol_factor`
- [X] T133 [P] [US2] Viết `src/stock_analysis/core/adjustment/derive.py`: quy đổi ngược phiên chỉ thiếu ở file giá gốc theo R7. Ràng buộc: `data-model.md` `daily_bars.derived`, `daily_bars.file_id`
- [X] T134 [P] [US2] Viết `src/stock_analysis/core/adjustment/compare.py`: so với giá điều chỉnh của CafeF. Ràng buộc: `data-model.md` `adjustment_mismatches.kind`, `adjustment_mismatches.change_date`, `adjustment_mismatches.explanation`
- [X] T135 [P] [US2] Viết `src/stock_analysis/core/labels.py`: `make_labels` theo F6.01, nhận chuỗi ATR14 làm tham số để lõi không phụ thuộc bộ chỉ báo; khai báo `version`

### 4D. Lưu kết quả, báo cáo và lệnh

- [X] T136 [P] [US2] Viết `tests/contract/test_repository_quality.py`: lưu và đọc sự kiện, giá điều chỉnh, chỗ lệch, vấn đề chất lượng; hai sự kiện cùng loại cùng ngày không ghi đè nhau; ghi lại không tạo trùng; hai vấn đề cùng `(run_id, symbol, date, rule)` chỉ lưu một dòng
- [X] T137 [P] [US2] Viết `tests/unit/test_adjust_usecase.py`: không nhập sự kiện nào vẫn chạy xong; `--suggest` không ghi gì; lần chạy `ok` có lưu `actions_hash`; lỗi khi điều chỉnh một mã không làm hỏng bốn mã còn lại, và mã lỗi không để lại dữ liệu dở
- [X] T322 [P] [US2] Viết `tests/unit/test_load_actions.py`: nạp và hợp nhất hai nguồn rồi lưu; chạy hai lần không tạo sự kiện trùng; phiên chỉ thiếu ở file giá gốc được quy đổi; sự kiện đổi thì tính lại phiên quy đổi và lưu lịch sử; chế độ xem trước không ghi gì; lỗi ở một mã không ảnh hưởng mã khác và không để lại dữ liệu dở; chạy `sa quality` trước `sa adjust` vẫn không báo `Q_PRICE_JUMP` ở ngày sự kiện đã khai báo
- [X] T138 [P] [US2] Viết `tests/integration/test_cli_quality.py`: `sa quality` ghi báo cáo theo mã và quy tắc vào đúng thư mục ở `contracts/cli.md`; báo cáo liệt kê phiên thiếu, phiên quy đổi (`Q_DERIVED`) và sự kiện suy ra (`Q_INFERRED_ACTION`), kể cả khi chưa từng chạy `sa adjust`; lỗi ở một mã không làm mất báo cáo của bốn mã còn lại; chạy lại cho cùng số vấn đề, báo cáo không cộng dồn lần trước; báo cáo có tuyên bố miễn trừ song ngữ và câu “dữ liệu chưa đối chiếu với nguồn độc lập” (FR-003), thiếu một trong hai là thất bại
- [X] T139 [P] [US2] Viết `tests/integration/test_cli_adjust.py`: `sa adjust` trả mã 0 khi còn sự kiện chưa xác minh; in số đã và chưa xác minh; giá tự điều chỉnh lệch không quá 0,01% so với CafeF trên đoạn dữ liệu mẫu liên tục; báo cáo nằm đúng thư mục ở `contracts/cli.md`, có tuyên bố miễn trừ và câu “dữ liệu chưa đối chiếu với nguồn độc lập” (FR-003)
- [X] T140 [P] [US2] Viết `tests/integration/test_rebuild_identical.py`: xóa cơ sở dữ liệu, chạy `reprocess` rồi `adjust`, mọi bảng giá giống hệt, kể cả phiên quy đổi
- [X] T141 [US2] Xác nhận test thất bại: `uv run pytest tests/contract/test_repository_quality.py tests/unit/test_adjust_usecase.py tests/unit/test_load_actions.py tests/integration/test_cli_quality.py tests/integration/test_cli_adjust.py tests/integration/test_rebuild_identical.py`
- [X] T142 [US2] Tạo `src/stock_analysis/adapters/storage/sqlite/migrations/0003_quality.sql`: `corporate_actions`, `adjusted_bars`, `adjustment_mismatches`, `data_quality_issues`. Ràng buộc: `data-model.md` `corporate_actions.symbol`, `corporate_actions.ex_date`, `corporate_actions.type`, `corporate_actions.seq`, `adjusted_bars.symbol`, `adjusted_bars.date`, `adjustment_mismatches.kind`, `data_quality_issues.severity`, `data_quality_issues.run_id`, `data_quality_issues.symbol`, `data_quality_issues.date`, `data_quality_issues.rule`
- [X] T143 [P] [US2] Viết `src/stock_analysis/adapters/storage/sqlite/actions.py`: cài `ActionRepository` cho sự kiện, giá điều chỉnh và chỗ lệch
- [X] T144 [P] [US2] Viết `src/stock_analysis/adapters/storage/sqlite/quality.py`: cài `QualityRepository`
- [X] T145 [P] [US2] Viết `src/stock_analysis/reporting/quality_report.py`: báo cáo chất lượng dạng Markdown, ghi ra đường dẫn được truyền vào, kèm tuyên bố miễn trừ và câu “dữ liệu chưa đối chiếu với nguồn độc lập” (FR-003)
- [X] T146 [P] [US2] Viết `src/stock_analysis/reporting/adjustment_report.py`: báo cáo đối chiếu sự kiện, ghi ra đường dẫn được truyền vào, gồm lời giải thích lấy từ `config/mismatch_notes.yaml`, kèm tuyên bố miễn trừ và câu “dữ liệu chưa đối chiếu với nguồn độc lập” (FR-003)
- [X] T147 [US2] Ghép `actions` và `quality` vào `src/stock_analysis/adapters/storage/sqlite/repository.py`
- [X] T323 [US2] Viết `src/stock_analysis/pipeline/actions.py`: nạp sự kiện nhập tay, suy ra sự kiện còn thiếu, hợp nhất, lưu, rồi quy đổi phiên chỉ thiếu ở file giá gốc; mỗi mã một transaction; trả `actions_hash` của từng mã; có chế độ xem trước không ghi, và hàm chỉ tính `actions_hash` hiện tại để `analyze.py` và `backtest.py` xét điều kiện. `quality.py` và `adjust.py` đều gọi file này ở đầu, nên chạy bước nào trước cũng thấy đủ sự kiện và phiên quy đổi. Ràng buộc: `data-model.md` `daily_bars_history.reason`, `daily_bars.derived`
- [X] T148 [P] [US2] Viết `src/stock_analysis/pipeline/quality.py`: gọi `pipeline/actions.py`, chạy mọi quy tắc cho từng mã, lưu vấn đề (gồm `Q_DERIVED`, `Q_INFERRED_ACTION`), ghi báo cáo, trả danh sách mã bị bỏ qua kèm lý do; ghi `pipeline_runs` theo mã. Ràng buộc: `data-model.md` `pipeline_runs.actions_hash`, `data_quality_issues.rule`
- [X] T149 [P] [US2] Viết `src/stock_analysis/pipeline/adjust.py`: gọi `pipeline/actions.py`, điều chỉnh giá, so với CafeF, kiểm tra lại nhảy giá, ghi báo cáo; mỗi mã một transaction; ghi `pipeline_runs` theo mã. Ràng buộc: `data-model.md` `pipeline_runs.actions_hash`, `adjustment_mismatches.explanation`
- [X] T150 [US2] Ghép hai nguồn sự kiện vào `src/stock_analysis/cli/composition.py`
- [X] T151 [P] [US2] Viết `src/stock_analysis/cli/commands/quality.py`: `sa quality`
- [X] T152 [P] [US2] Viết `src/stock_analysis/cli/commands/adjust.py`: `sa adjust` và `--suggest`
- [X] T153 [US2] **Việc của người**: tra công bố chính thức của ít nhất 3 sự kiện (gồm 1 cổ tức cổ phiếu hoặc phát hành thêm), sửa số liệu nếu sai và điền `source_ref` trong `tests/fixtures/real_events.yaml`. Không chặn US3 và US4, chỉ cần cho nghiệm thu SC-003

**Điểm kiểm tra**: chạy bước 2 của `quickstart.md`. Khi chưa nhập sự kiện nào, `--suggest` liệt kê 77 ngày từ năm 2015 và `sa adjust` trả mã 0.

---

## Phase 5: User Story 3 – Nhận dự báo xu thế kèm lý do (P2)

**Mục tiêu**: mỗi phiên có 10 dự báo (5 mã × 2 khung) kèm lý do, được lưu bất biến và tự chạy sau mỗi phiên.

**Kiểm tra độc lập**: chạy `sa analyze` cho một ngày trên dữ liệu mẫu, xem 10 dự báo với đóng góp của ba phương pháp. Cần US1 và US2.

### 5A. Chỉ báo

- [X] T154 [P] [US3] Viết `tests/lookahead/test_indicators.py`: tự áp dụng cho mọi chỉ báo đã đăng ký; dòng trước `min_lookback` là `NaN`; cắt tại *t* và sửa dữ liệu sau *t* không đổi giá trị tại *t*; báo lỗi nếu chưa có chỉ báo nào được đăng ký
- [X] T155 [P] [US3] Viết `tests/unit/test_indicator_engine.py`: gọi lặp lấy từ bộ nhớ đệm; tham số ghi đè từ cấu hình; chỉ báo lạ báo lỗi
- [X] T156 [P] [US3] Viết `tests/unit/test_indicators_trend.py`: so SMA, EMA, MACD, ADX/DMI, Parabolic SAR với TA-Lib, sai số ≤ 1e-6 hoặc ghi rõ khác biệt khi khởi động; Ichimoku so với tính tay
- [X] T157 [P] [US3] Viết `tests/unit/test_indicators_momentum.py`: so RSI, Stochastic, ROC, CCI, Williams %R với TA-Lib; đúng miền giá trị; giá không đổi không chia cho 0
- [X] T158 [P] [US3] Viết `tests/unit/test_indicators_volatility.py`: so Bollinger, ATR với TA-Lib; độ lệch chuẩn năm hóa, Keltner và Donchian (cả biến thể đến *t* − 1) so với tính tay
- [X] T159 [P] [US3] Viết `tests/unit/test_indicators_volume.py`: so OBV, MFI, Chaikin A/D với TA-Lib; VWAP và tỷ lệ khối lượng so với tính tay; khối lượng bằng 0 không gây lỗi
- [X] T160 [US3] Xác nhận test thất bại: `uv run pytest tests/lookahead/test_indicators.py tests/unit/test_indicator_engine.py tests/unit/test_indicators_trend.py tests/unit/test_indicators_momentum.py tests/unit/test_indicators_volatility.py tests/unit/test_indicators_volume.py`
- [X] T161 [US3] Viết `src/stock_analysis/indicators/smoothing.py`: EMA, làm mượt Wilder, true range và phép chia an toàn dùng chung
- [X] T162 [P] [US3] Viết `src/stock_analysis/indicators/engine.py`: gọi chỉ báo theo `id` và tham số, có bộ nhớ đệm theo mã, tham số và mã băm dữ liệu
- [X] T163 [P] [US3] Viết `src/stock_analysis/indicators/trend_moving_average.py`: SMA, EMA, MACD
- [X] T164 [P] [US3] Viết `src/stock_analysis/indicators/trend_parabolic_sar.py`: Parabolic SAR
- [X] T165 [P] [US3] Viết `src/stock_analysis/indicators/trend_ichimoku.py`: Ichimoku, không dịch mây về tương lai và không dùng đường chikou
- [X] T166 [P] [US3] Viết `src/stock_analysis/indicators/trend_adx.py`: ADX, +DI, −DI
- [X] T167 [P] [US3] Viết `src/stock_analysis/indicators/momentum_rsi.py`: RSI theo Wilder
- [X] T168 [P] [US3] Viết `src/stock_analysis/indicators/momentum_range.py`: Stochastic, Williams %R, CCI và ROC
- [X] T169 [P] [US3] Viết `src/stock_analysis/indicators/volatility_atr.py`: ATR và Keltner
- [X] T170 [P] [US3] Viết `src/stock_analysis/indicators/volatility_bands.py`: Bollinger (kèm bandwidth, %B), Donchian, độ lệch chuẩn lợi suất
- [X] T171 [P] [US3] Viết `src/stock_analysis/indicators/volume_flow.py`: OBV, MFI, Chaikin A/D
- [X] T172 [P] [US3] Viết `src/stock_analysis/indicators/volume_ratio.py`: VWAP theo kỳ và tỷ lệ khối lượng

### 5B. Khung phân tích đúng thời điểm

- [X] T173 [P] [US3] Viết `tests/unit/test_model_signal.py`: `Signal` ngoài miền giá trị bị từ chối; có hướng thì phải có lý do; nhận ra tín hiệu rỗng
- [X] T319 [P] [US3] Viết `tests/unit/test_model_forecast.py`: `Forecast` có điểm âm, tổng ba lớp khác 1, `confidence` hoặc `agreement` ngoài 0–1 bị từ chối; `role`, `calibrated`, `safe_mode` đúng giá trị của Phase 1
- [X] T174 [P] [US3] Viết `tests/unit/test_context.py`: đọc ngày sau `as_of` gây `LookAheadError`; giá chỉ điều chỉnh bằng sự kiện ≤ `as_of`
- [X] T175 [P] [US3] Viết `tests/unit/test_segments.py`: lịch sử được chia tại từng ngày sự kiện; kết quả từng đoạn trùng với cách tính riêng từng ngày; sự kiện sau *t* không đổi gì tại *t*
- [X] T176 [P] [US3] Viết `tests/unit/test_analyzer_runner.py`: một phương pháp lỗi thì các phương pháp khác vẫn ra tín hiệu và lỗi được ghi; chưa đủ dữ liệu thì không có tín hiệu kèm lý do; hai tín hiệu cùng khung bị từ chối
- [X] T177 [P] [US3] Viết `tests/unit/test_swings.py`: đỉnh, đáy chỉ dùng được sau `swing_window` phiên xác nhận
- [X] T178 [US3] Xác nhận test thất bại: `uv run pytest tests/unit/test_model_signal.py tests/unit/test_model_forecast.py tests/unit/test_context.py tests/unit/test_segments.py tests/unit/test_analyzer_runner.py tests/unit/test_swings.py`
- [X] T179 [US3] Bổ sung `src/stock_analysis/core/models.py`: `Reason`, `Signal`, `DataRequirements`. Ràng buộc: `data-model.md` `signals.direction`, `signals.strength`, `signals.confidence`, `signals.probs`, `signals.rationale`
- [X] T180 [US3] Bổ sung `src/stock_analysis/core/models.py`: `KeyLevels`, `Contribution`, `Combination`, `Forecast`. Ràng buộc: `data-model.md` `forecasts.p_up`, `forecasts.p_side`, `forecasts.p_down`, `forecasts.label`, `forecasts.calibrated`, `forecasts.safe_mode`, `forecasts.role`, `forecasts.learned_state_version`, `forecasts.data_cutoff`, `forecasts.uncertain`, `forecasts.input_hash`, `forecasts.raw_files_until`
- [X] T181 [P] [US3] Viết `src/stock_analysis/core/context.py`: `AnalysisContext` chỉ đọc, theo `contracts/plugins.md`
- [X] T182 [P] [US3] Viết `src/stock_analysis/core/segments.py`: chia đoạn theo ngày sự kiện, điều chỉnh giá riêng cho từng đoạn (R5)
- [X] T183 [P] [US3] Viết `src/stock_analysis/analyzers/swings.py`: tìm đỉnh, đáy đã xác nhận
- [X] T184 [US3] Bổ sung `src/stock_analysis/core/ports.py`: `Analyzer`, `Aggregator`
- [X] T185 [US3] Viết `src/stock_analysis/core/analyzer.py`: chạy các phương pháp cho một mã và một ngày, kiểm tra tín hiệu, cô lập lỗi

### 5C. Ba phương pháp phân tích

- [X] T186 [P] [US3] Viết `tests/lookahead/test_analyzers.py`: test 1–6 trong `contracts/plugins.md`, tự áp dụng cho mọi phương pháp đã đăng ký; báo lỗi nếu chưa có phương pháp nào
- [X] T187 [P] [US3] Viết `tests/unit/test_analyzer_trend.py`: tăng đều cho +1, giảm đều cho −1; đi ngang với ADX thấp cho hướng 0 và cường độ lớn hơn 0 (R11); không rõ hướng với ADX cao cho cường độ 0; cường độ và độ tin cậy khớp hai ví dụ tính tay ở F5.02; trọng số h5 và h20 khác nhau cho điểm khác nhau; `adx_flat` ≥ `adx_trend` bị từ chối
- [X] T188 [P] [US3] Viết `tests/unit/test_analyzer_momentum.py`: đi ngang và RSI dưới 30 cho +1; xu hướng tăng mạnh và RSI trên 70 không cho −1; tìm được phân kỳ trên chuỗi dựng sẵn; cường độ và độ tin cậy khớp hai ví dụ tính tay ở F5.03; đủ ba cách ghép phân kỳ: trạng thái không cho ý kiến, cùng hướng, ngược hướng
- [X] T189 [P] [US3] Viết `tests/unit/test_analyzer_breakout.py`: nén rồi vượt đỉnh cho +1; đang nén thì chưa có hướng; hỗ trợ < giá < kháng cự, hoặc ghi rõ khi giá vừa vượt; cường độ và độ tin cậy khớp ví dụ tính tay ở F5.04, có nén và không có nén; ATR bằng 0 thì không có ý kiến
- [X] T190 [US3] Xác nhận test thất bại: `uv run pytest tests/lookahead/test_analyzers.py tests/unit/test_analyzer_trend.py tests/unit/test_analyzer_momentum.py tests/unit/test_analyzer_breakout.py`
- [X] T191 [P] [US3] Viết `src/stock_analysis/analyzers/trend_components.py`: điểm của năm thành phần ở F5.02 (đường trung bình, MACD, ADX/DMI, Ichimoku, lý thuyết Dow), mỗi điểm từ −1 đến 1
- [X] T192 [P] [US3] Viết `src/stock_analysis/analyzers/divergence.py`: tìm phân kỳ giữa giá và RSI trên đỉnh, đáy đã xác nhận
- [X] T193 [P] [US3] Viết `src/stock_analysis/analyzers/levels.py`: vùng hỗ trợ, kháng cự từ pivot, đỉnh đáy gần nhất và Donchian
- [X] T194 [US3] Viết `src/stock_analysis/analyzers/trend.py`: gộp năm thành phần theo `component_weights` của từng khung, tính cường độ và độ tin cậy theo F5.02, đăng ký `trend`
- [X] T195 [P] [US3] Viết `src/stock_analysis/analyzers/volatility_breakout.py`: phương pháp biến động và phá vỡ, cường độ và độ tin cậy theo F5.04, đăng ký `volatility_breakout`
- [X] T196 [P] [US3] Viết `src/stock_analysis/analyzers/momentum.py`: phương pháp động lượng, gồm cường độ, độ tin cậy và cách ghép phân kỳ theo F5.03, đăng ký `momentum`

### 5D. Tổng hợp thành dự báo

- [X] T197 [P] [US3] Viết `tests/unit/test_weighted_vote.py`: ba tín hiệu tính tay; trọng số 0 và tín hiệu rỗng không đổi kết quả; mọi tín hiệu rỗng cho điểm đều nhau, không chia cho 0
- [X] T198 [P] [US3] Viết `tests/unit/test_forecast_frame.py`: mâu thuẫn mạnh thì “không chắc chắn” nhưng giữ lớp có điểm cao nhất; bằng điểm thì đi ngang và không chắc chắn; thiếu tín hiệu không lỗi; chỉ một phương pháp có ý kiến, hai phương pháp kia im lặng, thì không chắc chắn, kể cả khi kết quả là đi ngang; phương pháp có trọng số 0 không được đếm; không chắc chắn vì bất kỳ lý do nào thì `confidence` ≤ `p_min` và điểm từng lớp không đổi; chắc chắn thì `confidence` bằng điểm cao nhất; tổng đóng góp khớp điểm lớp được chọn
- [X] T199 [P] [US3] Viết `tests/unit/test_key_levels.py`: gộp các mức gần nhau theo `key_level_merge_pct`, lấy tối đa `max_key_levels` mỗi phía, xếp theo khoảng cách tới giá
- [X] T200 [P] [US3] Viết `tests/unit/test_forecasting.py`: cùng một ngày, chạy riêng một ngày và chạy cả khoảng cho kết quả giống nhau; mỗi ngày đủ hai khung; mã bị bỏ qua có lý do
- [X] T201 [US3] Xác nhận test thất bại: `uv run pytest tests/unit/test_weighted_vote.py tests/unit/test_forecast_frame.py tests/unit/test_key_levels.py tests/unit/test_forecasting.py`
- [X] T202 [P] [US3] Viết `src/stock_analysis/aggregators/weighted_vote.py`: theo F6.03, đăng ký `weighted_vote`
- [X] T203 [P] [US3] Viết `src/stock_analysis/aggregators/key_levels.py`: hợp nhất vùng giá từ các tín hiệu
- [X] T204 [US3] Viết `src/stock_analysis/aggregators/frame.py`: nhãn, mức đồng thuận, “không chắc chắn”, độ tin cậy, đóng góp, theo F6.02; khai báo `version` của khung dự báo. Ràng buộc: `data-model.md` `forecasts.label`, `forecasts.p_up`, `forecasts.p_side`, `forecasts.p_down`, `forecasts.uncertain`, `forecasts.confidence`
- [X] T205 [US3] Viết `src/stock_analysis/core/forecasting.py`: đường tính toán chung từ đoạn giá đến dự báo, cho một ngày hoặc một khoảng ngày. Chạy hằng ngày và backtest đều gọi file này
- [X] T206 [US3] Viết `tests/golden/test_golden.py`: so đầu ra của mọi chỉ báo và phương pháp đã đăng ký, cách tổng hợp, hàm nhãn, chuỗi giá sau điều chỉnh (gồm sự kiện suy ra và phiên quy đổi), và dự báo hoàn chỉnh từ `core/forecasting.py` với `tests/golden/expected.json`; khác nhau mà `version` tương ứng không đổi thì thất bại. Số thực được lệch tối đa 1e-9 (tương đối), vì test chạy trên cả Windows và Linux; nhãn, hướng và ngày phải trùng hẳn
- [X] T207 [US3] Chạy `tests/golden/test_golden.py`, xác nhận thất bại vì chưa có bản đã lưu
- [X] T208 [US3] Tạo `tests/golden/expected.json` từ dữ liệu mẫu, sau khi tự kiểm tra vài giá trị bằng tay

### 5E. Lưu dự báo và lệnh `sa analyze`

- [X] T209 [P] [US3] Viết `tests/unit/test_live_eligible.py`: dự báo cho thứ Hai tạo lúc 07:00 thứ Ba là thật, lúc 10:00 thì không; `data_cutoff` sau ngày dự báo thì không; xét đúng qua cuối tuần và ngày lễ
- [X] T210 [P] [US3] Viết `tests/contract/test_repository_forecasts.py`: sửa hoặc xóa dự báo, tín hiệu bị cơ sở dữ liệu từ chối; chạy lại lưu bản mới; `scoring_forecasts` lấy dự báo thật sớm nhất; từ một dự báo tra được tín hiệu, cấu hình và lần chạy; từ một dự báo tra được danh sách file gốc; tính lại `input_hash` từ dữ liệu đã lưu cho cùng giá trị
- [X] T211 [P] [US3] Viết `tests/unit/test_analyze_usecase.py`: mã chưa đủ lịch sử hoặc tạm ngừng bị bỏ qua kèm lý do; đổi cấu hình thì lưu thêm, bản cũ giữ nguyên; `--analyzers` tạo `model_spec_version` khác; một mã gây lỗi bất ngờ khi phân tích thì bốn mã kia vẫn có đủ dự báo, kết quả là `partial` và lỗi được ghi kèm mã, bước; mã có dữ liệu mới nạp chưa qua `quality` và `adjust` bị bỏ qua, lý do nêu lệnh cần chạy; sửa `config/corporate_actions.yaml` mà chưa chạy lại hai bước đó cũng bị bỏ qua
- [X] T212 [P] [US3] Viết `tests/integration/test_cli_analyze.py`: có 10 dự báo cho ngày 28/06/2024, mỗi dự báo có đóng góp từng phương pháp; chạy được khi chưa nhập sự kiện nào; gọi là “điểm tin cậy”, không gọi “xác suất”; có tuyên bố miễn trừ; một mã lỗi hoặc bị bỏ qua thì trả mã 1, mọi mã đều bị bỏ qua thì trả mã 3
- [X] T213 [P] [US3] Viết `tests/integration/test_point_in_time.py`: sửa giá và thêm sự kiện sau ngày *t*, phân tích lại ngày *t* cho tín hiệu, dự báo và vùng giá không đổi
- [X] T317 [P] [US3] Viết `tests/unit/test_fingerprint.py`: cùng dữ liệu khác thứ tự dòng cho cùng mã băm; đổi một giá, một dấu `derived`, một dòng VNINDEX hoặc một sự kiện trong khoảng thì đổi; đổi `file_id`, `ingested_at` hoặc dữ liệu sau `as_of` thì không đổi
- [X] T320 [P] [US3] Viết `tests/unit/test_code_version.py` với kho git tạm: trả đúng commit; có thay đổi chưa commit thì bật cờ; không có git hoặc không phải kho git thì báo lỗi rõ ràng
- [X] T214 [US3] Xác nhận test thất bại: `uv run pytest tests/unit/test_live_eligible.py tests/contract/test_repository_forecasts.py tests/unit/test_analyze_usecase.py tests/integration/test_cli_analyze.py tests/integration/test_point_in_time.py tests/unit/test_fingerprint.py tests/unit/test_code_version.py`
- [X] T318 [P] [US3] Viết `src/stock_analysis/core/fingerprint.py`: tính dấu vân tay dữ liệu theo mục cùng tên trong `data-model.md`
- [X] T215 [P] [US3] Tạo `src/stock_analysis/adapters/storage/sqlite/migrations/0004_forecasts.sql`: `signals`, `forecasts`, `forecast_signals`, trigger chặn sửa và xóa, view `scoring_forecasts`. Ràng buộc: `data-model.md` `signals.signal_id`, `signals.run_id`, `forecasts.forecast_id`, `forecasts.role`, `forecasts.live_eligible`, `forecast_signals.forecast_id`, `forecast_signals.signal_id`, `forecasts.created_at`, `forecasts.input_hash`, `forecasts.raw_files_until`
- [X] T216 [P] [US3] Viết `src/stock_analysis/core/live.py`: xét dự báo thật. Ràng buộc: `data-model.md` `forecasts.live_eligible`, `forecasts.data_cutoff`, `forecasts.created_at`
- [X] T217 [P] [US3] Viết `src/stock_analysis/adapters/code_version.py`: git commit và cờ có thay đổi chưa commit
- [X] T218 [US3] Bổ sung `src/stock_analysis/core/ports.py`: `ForecastRepository`, không có hàm sửa hoặc xóa
- [X] T219 [P] [US3] Viết `src/stock_analysis/adapters/storage/sqlite/forecasts.py`: cài `ForecastRepository`
- [X] T220 [P] [US3] Viết `src/stock_analysis/reporting/forecast_view.py`: trình bày dự báo, vùng giá, đóng góp và lý do cho màn hình và JSON
- [X] T221 [US3] Ghép `forecasts` vào `src/stock_analysis/adapters/storage/sqlite/repository.py`
- [X] T222 [US3] Viết `src/stock_analysis/pipeline/analyze.py`: xét điều kiện từng mã, gọi đường tính toán chung, cô lập lỗi theo từng mã, gắn các mã phiên bản, quy tắc nhãn và `data_cutoff`, rồi lưu. Ràng buộc: `data-model.md` `forecasts.data_cutoff`, `forecasts.live_eligible`, `forecasts.input_hash`, `forecasts.raw_files_until`
- [X] T223 [US3] Ghép engine chỉ báo, phương pháp, cách tổng hợp và phiên bản mã nguồn vào `src/stock_analysis/cli/composition.py`; lập danh sách `id@version` đầy đủ để tính `model_spec_version`
- [X] T224 [US3] Viết `src/stock_analysis/cli/commands/analyze.py`: `sa analyze`

### 5F. Chạy tự động

- [X] T225 [P] [US3] Viết `tests/unit/test_daily.py`: đủ các bước nạp, chất lượng, điều chỉnh, phân tích, đúng thứ tự; ngày sự kiện đã khai báo không bị báo nhảy giá; một mã lỗi ở bước nạp thì bốn mã còn lại vẫn có dự báo; chỉ phân tích các mã được yêu cầu; chạy lại cùng ngày không tạo giá trùng
- [X] T226 [P] [US3] Viết `tests/unit/test_auto.py` với đồng hồ giả: đủ năm tình huống trong bảng R8; cuối tuần và ngày lễ không tạo phiên mới, thoát ngay khi phiên trước đã xong; file của thứ Sáu ra trưa thứ Bảy thì vẫn chạy bù trong cuối tuần và ra dự báo thật; nguồn có dữ liệu ở lần gọi sau thì lấy được; máy tắt rồi bật lại trước 09:00 vẫn ra dự báo thật; mã tạm ngừng hoặc chưa đủ lịch sử không làm phiên bị coi là chưa xong; mã thiếu giá thì chỉ mã đó được chạy lại khi file đổi, không tạo thêm dự báo cho các mã đã xong; dự báo của `--analyzers` không được tính là xong
- [X] T227 [P] [US3] Viết `tests/contract/test_run_lock.py`: lần chạy thứ hai bị từ chối; khóa của tiến trình đã chết được giải phóng
- [X] T228 [P] [US3] Viết `tests/unit/test_health.py`: bốn trạng thái phiên trong `data-model.md`; phiên không có dòng nào là bị lỡ; lý do cho từng dự báo thiếu; mốc tính từ `schedule.active_from` hoặc lần cài lịch đầu tiên; đổi cấu hình hôm nay không làm phiên cũ thành thiếu dự báo
- [X] T229 [P] [US3] Viết `tests/contract/test_job_scheduler.py`: cài, xem, gỡ tác vụ với lệnh hệ thống giả; chạy mỗi `retry_minutes` phút, kể cả cuối tuần, và khi đăng nhập; `wake_to_run` theo cấu hình; tác vụ có thư mục làm việc là gốc dự án và gọi chương trình bằng đường dẫn tuyệt đối, kể cả khi đường dẫn có dấu cách; cài từ thư mục không có `config/default.yaml` thì bị từ chối
- [X] T230 [P] [US3] Viết `tests/integration/test_cli_run.py`: `sa run daily`, `sa run auto`, `sa schedule`, `sa health` với nguồn giả; chạy xong trước 09:00 thì có 10 dự báo thật; mã thoát đúng `contracts/cli.md`
- [X] T231 [US3] Xác nhận test thất bại: `uv run pytest tests/unit/test_daily.py tests/unit/test_auto.py tests/contract/test_run_lock.py tests/unit/test_health.py tests/contract/test_job_scheduler.py tests/integration/test_cli_run.py`
- [X] T232 [US3] Bổ sung `src/stock_analysis/core/ports.py`: `JobScheduler`, `RunLock`
- [X] T233 [P] [US3] Viết `src/stock_analysis/adapters/storage/run_lock.py`: khóa bằng file, chạy được trên Windows và Linux
- [X] T234 [P] [US3] Viết `src/stock_analysis/adapters/scheduler/windows_task.py`: cài, gỡ, xem tác vụ của Windows Task Scheduler; đặt thư mục làm việc và đường dẫn chương trình theo `contracts/cli.md`
- [X] T235 [P] [US3] Viết `src/stock_analysis/pipeline/daily.py`: chạy đủ các bước cho một phiên, ghi từng bước, từng mã và dòng tổng `daily`; nhận danh sách mã cần phân tích. Ràng buộc: `data-model.md` `pipeline_runs.step`, `pipeline_runs.status`, `pipeline_runs.symbol`
- [X] T236 [P] [US3] Viết `src/stock_analysis/pipeline/auto_decision.py`: hàm thuần chọn phiên đích và việc cần làm từ lịch, đồng hồ và trạng thái đã lưu (R8); ngày nghỉ không tạo phiên mới nhưng vẫn chạy bù phiên chưa xong; trả danh sách mã chưa xong theo mục “Khi nào một phiên đã xong” của `data-model.md`
- [X] T237 [P] [US3] Viết `src/stock_analysis/pipeline/health.py`: trạng thái từng phiên theo mục “Khi nào một phiên đã xong” của `data-model.md`, ngày dữ liệu mới nhất, dung lượng kho thô
- [X] T238 [US3] Viết `src/stock_analysis/pipeline/auto.py`: lấy quyết định, giữ khóa, gọi `daily`, ghi lý do khi chờ, lỗi hoặc lỡ phiên. Ràng buộc: `data-model.md` `pipeline_runs.trigger`, `pipeline_runs.target_session`, `pipeline_runs.message`
- [X] T239 [US3] Ghép khóa và bộ lập lịch vào `src/stock_analysis/cli/composition.py`
- [X] T240 [P] [US3] Viết `src/stock_analysis/cli/commands/run.py`: `sa run daily` và `sa run auto`
- [X] T241 [P] [US3] Viết `src/stock_analysis/cli/commands/schedule.py`: `sa schedule install`, `remove`, `status`; lần cài đầu ghi dòng `schedule_install`
- [X] T242 [P] [US3] Viết `src/stock_analysis/cli/commands/health.py`: `sa health` và `--since`

**Điểm kiểm tra**: chạy bước 3 và bước 6 của `quickstart.md`. Nên cài lịch ngay tại đây để dự báo thật bắt đầu tích lũy trong lúc làm US4.

---

## Phase 6: User Story 4 – Biết dự báo có tốt hơn đoán mò không (P2)

**Mục tiêu**: backtest nhiều năm, lặp lại được, so với năm baseline và ra một trong ba kết luận.

**Kiểm tra độc lập**: chạy cùng một backtest hai lần trên dữ liệu giả, so `result_hash`, kiểm tra báo cáo có đủ bảng so sánh và khối cảnh báo. Cần lát 5A–5E của US3, không cần lát 5F.

**Lưu ý**: không chạy `--open-holdout` trên dữ liệu thật khi phát triển. Hành vi này chỉ kiểm bằng dữ liệu giả.

### 6A. Sổ thí nghiệm

- [X] T243 [P] [US4] Viết `tests/contract/test_repository_experiments.py`: có sẵn `exploration`; đếm biến thể theo `model_spec_version` khác nhau, trả cả số của từng thí nghiệm và số của toàn dự án; một cửa sổ khóa chỉ mở được một lần
- [X] T244 [P] [US4] Viết `tests/unit/test_experiments.py`: sửa giả thuyết hoặc tiêu chí sau khi có kết quả bị từ chối; đăng ký chụp lại mọi ngưỡng và quy tắc chuyển phase; đóng cần một quyết định hợp lệ; so ngưỡng trả đúng danh sách khóa khác nhau; đổi `workers` không tính là khác; đổi `seed` không bị từ chối nhưng được trả riêng để báo cáo nêu; đổi `dead_zone` của `trend` tính là khác
- [X] T245 [P] [US4] Viết `tests/integration/test_cli_experiment.py`: `new`, `list`, `show`, `edit`, `close`; `edit` sau khi có kết quả trả mã 2; không ghi `--data-region` thì tự điền các cửa sổ đang không khóa; `--data-region` có cửa sổ đang khóa hoặc `--id` đã tồn tại thì trả mã 2 và không đổi gì
- [X] T246 [US4] Xác nhận test thất bại: `uv run pytest tests/contract/test_repository_experiments.py tests/unit/test_experiments.py tests/integration/test_cli_experiment.py`
- [X] T247 [P] [US4] Tạo `src/stock_analysis/adapters/storage/sqlite/migrations/0005_experiments.sql`: `experiments` (kèm dòng `exploration`), `backtest_runs`, `holdout_usage`. Ràng buộc: `data-model.md` `experiments.experiment_id`, `experiments.status`, `experiments.decision`, `backtest_runs.run_id`, `backtest_runs.status`, `backtest_runs.experiment_id`, `holdout_usage.usage_id`, `holdout_usage.window_id`, `backtest_runs.data_hash`, `backtest_runs.raw_files_until`
- [X] T248 [P] [US4] Bổ sung `src/stock_analysis/core/models.py`: `Experiment`, `BacktestRun`, `HoldoutUsage`. Ràng buộc: `data-model.md` `experiments.hypothesis`, `experiments.spec_diff`, `experiments.success_criteria`, `experiments.data_region`, `experiments.registered_thresholds`, `backtest_runs.status`, `backtest_runs.result_hash`, `backtest_runs.data_hash`, `backtest_runs.raw_files_until`
- [X] T249 [US4] Bổ sung `src/stock_analysis/core/ports.py`: `ExperimentRepository`
- [X] T250 [US4] Viết `src/stock_analysis/adapters/storage/sqlite/experiments.py`: cài `ExperimentRepository`
- [X] T251 [US4] Ghép `experiments` vào `src/stock_analysis/adapters/storage/sqlite/repository.py`
- [X] T252 [US4] Viết `src/stock_analysis/pipeline/experiments.py`: đăng ký, sửa, khóa, đóng; tự điền vùng dữ liệu khi không nhập; có hàm so ngưỡng đang dùng với bản đã đăng ký. Ràng buộc: `data-model.md` `experiments.data_region`, `experiments.registered_thresholds`, `experiments.status`, `experiments.decision`
- [X] T253 [US4] Viết `src/stock_analysis/cli/commands/experiment.py`: các lệnh `sa experiment`

### 6B. Cửa sổ, baseline và engine

- [X] T254 [P] [US4] Viết `tests/unit/test_windows.py`: cấu hình mặc định cho 16 cửa sổ dùng lại và 4 cửa sổ khóa; không chồng nhau; cửa sổ cuối thiếu ngày ghi độ dài thực; chọn cửa sổ theo `--from`, `--to`: mốc trùng biên được nhận, mốc giữa cửa sổ hoặc khoảng chứa cửa sổ khóa bị từ chối kèm danh sách mốc hợp lệ
- [X] T255 [P] [US4] Viết `tests/unit/test_holdout.py`: dữ liệu bị cắt tại ngày cuối của cửa sổ cuối cùng được chạy, trước khi vào engine, kể cả khi tính nhãn; mở đúng cửa sổ khóa sớm nhất; lần mở được ghi trước khi đọc dữ liệu; báo số còn lại; thêm một sự kiện doanh nghiệp sau ngày cắt thì dữ liệu đưa vào engine và nhãn không đổi
- [X] T256 [P] [US4] Viết `tests/unit/test_training.py`: chỉ dùng nhãn có phiên đích ≤ mốc học trừ `embargo`; mốc học lại mỗi `refit_every` phiên; thiếu `min_train_sessions` thì báo rõ
- [X] T257 [P] [US4] Viết `tests/unit/test_baselines.py`: năm baseline tính tay; `persistence` và `climatology` không dùng nhãn chưa biết tại *t*; `random` lặp lại được theo seed
- [X] T258 [P] [US4] Viết `tests/unit/test_backtest_engine.py`: dự báo tại một ngày trùng với `sa analyze` cùng ngày; kết quả không đổi theo số tiến trình; một mã lỗi thì các mã khác vẫn xong và lần chạy là `partial`
- [X] T259 [US4] Xác nhận test thất bại: `uv run pytest tests/unit/test_windows.py tests/unit/test_holdout.py tests/unit/test_training.py tests/unit/test_baselines.py tests/unit/test_backtest_engine.py`
- [X] T260 [P] [US4] Viết `src/stock_analysis/backtest/windows.py`: `EvaluationWindow` và hàm tính các cửa sổ cùng trạng thái của chúng từ cấu hình và `holdout_usage`; hàm chọn cửa sổ theo `--from`, `--to`. Ràng buộc: `data-model.md` `Cửa sổ kiểm tra.window_id`, `Cửa sổ kiểm tra.start`, `Cửa sổ kiểm tra.end`, `Cửa sổ kiểm tra.actual_sessions`, `Cửa sổ kiểm tra.status`
- [X] T261 [P] [US4] Viết `src/stock_analysis/backtest/training.py`: chọn mốc học và nhãn được phép dùng
- [X] T262 [US4] Viết `src/stock_analysis/backtest/holdout.py`: cắt dữ liệu và mở một cửa sổ khóa. Ràng buộc: `data-model.md` `holdout_usage.window_id`, `holdout_usage.opened_at`
- [X] T263 [US4] Viết `src/stock_analysis/backtest/baselines.py`, phần 1: `majority`, `buy_hold`, `climatology`
- [X] T264 [US4] Bổ sung `src/stock_analysis/backtest/baselines.py`, phần 2: `persistence` và `random` (trung bình `random_baseline_draws` lượt)
- [X] T265 [US4] Viết `src/stock_analysis/backtest/engine.py`, phần 1: chạy một mã qua các cửa sổ bằng `core/forecasting.py`, ghép nhãn và baseline; chuỗi giá để tính nhãn do `core/adjustment/series.py` điều chỉnh đến ngày cắt, không đọc bảng `adjusted_bars`
- [X] T266 [US4] Bổ sung `src/stock_analysis/backtest/engine.py`, phần 2: chạy song song theo mã, sắp theo `(symbol, horizon, as_of_date)`, gom lỗi từng mã

### 6C. Chỉ số và kết luận

- [X] T267 [P] [US4] Viết `tests/unit/test_metrics_classification.py`: độ chính xác ba lớp, độ chính xác cân bằng, precision, recall, F1, bảng nhầm lẫn, so với tính tay
- [X] T268 [P] [US4] Viết `tests/unit/test_metrics_directional.py`: tỷ lệ nền theo ví dụ F7.02 cho 23,8%; giá tăng chưa vượt ngưỡng là sai; không có dự báo có hướng thì “không tính được”
- [X] T269 [P] [US4] Viết `tests/unit/test_metrics_probability.py`: Brier, log-loss, ECE, dữ liệu biểu đồ độ tin cậy, tỷ lệ đúng theo mức tin cậy, so với tính tay; chia nhóm theo điểm của lớp cao nhất, nên dự báo “không chắc chắn” có điểm 0,51 nằm ở nhóm 0,5–0,6; lớp đúng có điểm 0 thì log-loss vẫn hữu hạn (R15)
- [X] T270 [P] [US4] Viết `tests/unit/test_bootstrap.py`: khối dài 4N lấy chung cho mọi mã; lặp lại được theo seed; số mẫu hiệu dụng đúng công thức R9; chuỗi phụ thuộc mạnh cho khoảng rộng hơn chuỗi độc lập
- [X] T271 [P] [US4] Viết `tests/unit/test_verdict.py`: ba loại kết luận với khoảng tin cậy cho trước; một chỉ số tốt còn chỉ số kia chưa rõ thì chưa đủ dữ liệu; kết luận chung và `next_step` theo h5; thiếu mã hoặc thiếu một cửa sổ trước `locked_from` thì `next_step` để trống kèm lý do
- [X] T272 [P] [US4] Viết `tests/unit/test_evaluate.py`: kết quả đúng khung `metrics.json`, có theo cửa sổ, theo năm, theo mã, gộp, nhóm chắc chắn và không chắc chắn, số cửa sổ tốt hơn; độ chính xác ba lớp và Brier có khoảng tin cậy theo từng mã và gộp; `label_distribution` theo mã và năm của từng khung khớp với ví dụ đếm tay, tổng bằng số nhãn đã chấm
- [X] T273 [US4] Xác nhận test thất bại: `uv run pytest tests/unit/test_metrics_classification.py tests/unit/test_metrics_directional.py tests/unit/test_metrics_probability.py tests/unit/test_bootstrap.py tests/unit/test_verdict.py tests/unit/test_evaluate.py`
- [X] T274 [P] [US4] Viết `src/stock_analysis/backtest/metrics_classification.py`: các chỉ số phân lớp
- [X] T275 [P] [US4] Viết `src/stock_analysis/backtest/metrics_directional.py`: tỷ lệ đúng hướng, độ phủ, tỷ lệ nền
- [X] T276 [P] [US4] Viết `src/stock_analysis/backtest/metrics_probability.py`: Brier, log-loss (chặn điểm theo R15), ECE, biểu đồ độ tin cậy, nhóm theo mức tin cậy; dùng điểm của lớp cao nhất, không dùng `forecasts.confidence` đã bị chặn trên
- [X] T277 [P] [US4] Viết `src/stock_analysis/backtest/bootstrap.py`: block bootstrap theo ngày chung và số mẫu hiệu dụng
- [X] T278 [P] [US4] Viết `src/stock_analysis/backtest/verdict.py`: kết luận và bước tiếp theo theo `contracts/backtest-report.md`
- [X] T279 [US4] Viết `src/stock_analysis/backtest/evaluate.py`: ghép các chỉ số thành khung `metrics.json`, gồm kết quả theo năm và khoảng tin cậy theo mã, kèm phân phối nhãn theo mã, khung và năm (F6.01 bước 5)

### 6D. Báo cáo và lệnh

- [X] T280 [P] [US4] Viết `tests/unit/test_backtest_warnings.py`: khối cảnh báo có đủ chín ý trong `contracts/backtest-report.md` và không tắt được bằng cấu hình
- [X] T281 [P] [US4] Viết `tests/unit/test_backtest_report.py`: thiếu bất kỳ mục nào trong chín mục bắt buộc là thất bại; tỷ lệ đúng hướng luôn kèm độ phủ và tỷ lệ nền; hình là file đi kèm, xem được khi không có mạng; mục chạy lại có `data_hash` và `raw_files_until`; lệnh chạy lại có `--from`, `--to` và không bao giờ có `--open-holdout`, kể cả khi lần gốc đã mở cửa sổ khóa
- [X] T282 [P] [US4] Viết `tests/contract/test_artifact_store.py`: ghi và đọc lại Parquet, JSON; `result_hash` không đổi khi chỉ khác `run_id`, thời điểm, đường dẫn, thí nghiệm, `n_variants`, `n_variants_total`, `next_step_reason`, `warnings` hoặc trạng thái cửa sổ; đổi một dự báo hoặc một chỉ số thì đổi
- [X] T283 [P] [US4] Viết `tests/integration/test_backtest_usecase.py` trên dữ liệu giả: hai lần chạy cùng `result_hash`, kể cả khi giữa hai lần có chạy một biến thể khác; chạy đúng lệnh chạy lại của một báo cáo đã mở holdout cho cùng `result_hash` và không mở thêm cửa sổ nào; chưa nhập sự kiện nào vẫn chạy xong và báo cáo nêu số sự kiện chưa xác minh; mã chưa qua `quality` và `adjust` sau lần nạp gần nhất bị bỏ qua kèm lý do; không mở holdout thì chỉ dùng cửa sổ không khóa; không gắn thí nghiệm thì ghi vào `exploration`; mở holdout mỗi lần một cửa sổ, và kết quả chỉ gồm cửa sổ vừa mở; sau khi mở, chạy lại thí nghiệm không có `--from`, `--to` vẫn đúng các cửa sổ trong `data_region`; thêm một sự kiện sau ngày cắt thì `result_hash` không đổi; ngắt giữa chừng thì cửa sổ vẫn tính là đã mở; sửa một giá trong khoảng kiểm tra thì `data_hash` đổi; một mã bị bỏ qua thì lần chạy là `partial`, `next_step` để trống và có cảnh báo nêu mã
- [X] T284 [P] [US4] Viết `tests/integration/test_cli_backtest.py`: chưa đăng ký ngưỡng trả mã 2; `--open-holdout` với `exploration` bị từ chối và hỏi xác nhận khi không có `--yes`; `sa report` in lại báo cáo; đổi `p_min` sau khi đăng ký thì thí nghiệm có tên trả mã 2, còn `exploration` vẫn chạy và báo cáo nêu khóa khác; `--from`, `--to` sai biên, chạm cửa sổ khóa hoặc đi cùng `--open-holdout` trả mã 2; khoảng nằm ngoài `data_region` của thí nghiệm có tên trả mã 2
- [X] T285 [US4] Xác nhận test thất bại: `uv run pytest tests/unit/test_backtest_warnings.py tests/unit/test_backtest_report.py tests/contract/test_artifact_store.py tests/integration/test_backtest_usecase.py tests/integration/test_cli_backtest.py`
- [X] T286 [P] [US4] Viết `src/stock_analysis/reporting/backtest_warnings.py`: khối cảnh báo bắt buộc
- [X] T287 [P] [US4] Viết `src/stock_analysis/reporting/figures.py`: biểu đồ độ tin cậy, kết quả theo cửa sổ và theo năm dạng PNG
- [X] T288 [P] [US4] Tạo `src/stock_analysis/reporting/templates/backtest_report.md.j2`: đủ chín mục bắt buộc, viết dễ hiểu cho người đọc lần đầu
- [X] T289 [US4] Bổ sung `src/stock_analysis/core/ports.py`: `ArtifactStore`
- [X] T290 [P] [US4] Viết `src/stock_analysis/reporting/backtest_report.py`: ghép dữ liệu vào mẫu, gồm phần dữ liệu thiếu (VN30) và thông tin chạy lại; tạo lệnh chạy lại theo `contracts/backtest-report.md`
- [X] T291 [P] [US4] Viết `src/stock_analysis/adapters/storage/artifacts.py`: ghi `forecasts.parquet`, `metrics.json`, `config.yaml`, báo cáo và tính `result_hash` từ đúng các phần liệt kê trong `contracts/backtest-report.md`. Ràng buộc: `data-model.md` `backtest_runs.result_hash`, `backtest_runs.artifacts_path`
- [X] T292 [US4] Viết `src/stock_analysis/pipeline/backtest.py`: so ngưỡng và chọn cửa sổ theo `data_region` như `contracts/cli.md`, xét điều kiện từng mã bằng `core/quality/eligibility.py`, xử lý holdout, gọi engine, chỉ số, báo cáo, lưu lần chạy và khóa thí nghiệm. Ràng buộc: `data-model.md` `backtest_runs.status`, `backtest_runs.windows`, `backtest_runs.metrics`, `experiments.status`, `backtest_runs.data_hash`, `backtest_runs.raw_files_until`
- [X] T293 [US4] Ghép kho kết quả vào `src/stock_analysis/cli/composition.py`
- [X] T294 [P] [US4] Viết `src/stock_analysis/cli/commands/backtest.py`: `sa backtest`
- [X] T295 [P] [US4] Viết `src/stock_analysis/cli/commands/report.py`: `sa report`
- [X] T326 [US4] Viết `tests/unit/test_benchmark_script.py`: nạp `scripts/benchmark_backtest.py` theo đường dẫn file, dùng backtest giả; cộng bộ nhớ của mọi tiến trình; so đúng với mốc 15 phút và 4 GB; vượt một trong hai mốc thì trả mã khác 0; chỉ dùng thí nghiệm `exploration` và không bao giờ mở cửa sổ khóa
- [X] T327 [US4] Xác nhận test thất bại: `uv run pytest tests/unit/test_benchmark_script.py`
- [X] T296 [US4] Viết `scripts/benchmark_backtest.py`: đo thời gian và bộ nhớ lớn nhất (cộng mọi tiến trình) của backtest mặc định, gắn vào thí nghiệm `exploration`. Dữ liệu từ 2015 đến hết 2024 là đúng 10 năm và không chạm cửa sổ khóa. Nhận số tiến trình, in kết quả so với mốc 15 phút và 4 GB

**Điểm kiểm tra**: chạy bước 4 của `quickstart.md`. Báo cáo có 16 cửa sổ và ghi 4 cửa sổ khóa chưa mở. Cả ba loại kết luận đều hợp lệ.

---

## Phase 7: User Story 5 – Thêm nguồn hoặc phương pháp mới dễ dàng (P3)

**Mục tiêu**: thêm plugin bằng một module và một đoạn cấu hình, không sửa lõi.

**Kiểm tra độc lập**: thêm một phương pháp giả, khai báo trong cấu hình và thấy nó tham gia dự báo. Cần lát 5A–5E của US3.

- [X] T297 [P] [US5] Tạo `tests/fixtures/plugins/dummy_analyzer.py`: phương pháp giả hợp lệ, luôn cho tín hiệu tăng kèm lý do
- [X] T298 [P] [US5] Tạo `tests/fixtures/plugins/cheating_analyzer.py`: phương pháp cố tình dùng giá của phiên kế tiếp
- [X] T299 [US5] Viết `tests/unit/test_plugin_discovery.py`: tìm plugin trong `plugins/` và qua entry point; trùng `id` giữa các nguồn báo lỗi khi khởi động
- [X] T300 [P] [US5] Viết `tests/integration/test_plugin_extension.py`: chép phương pháp giả vào thư mục plugin tạm, thêm một đoạn cấu hình, thấy nó trong `sa plugins list` và trong phần đóng góp của dự báo; không file nào trong `core/` bị sửa (SC-010)
- [X] T301 [P] [US5] Viết `tests/lookahead/test_cheater_detected.py`: bộ test chung bắt được phương pháp gian lận mà không cần test riêng
- [X] T302 [P] [US5] Viết `tests/integration/test_cli_plugins.py`: `sa plugins list` (gồm `--kind`) và `sa indicators list` đủ cột theo `contracts/cli.md`; `id` lạ hoặc sai tham số plugin dừng ngay với mã 2, nêu mục sai và lý do
- [X] T303 [US5] Xác nhận test thất bại: `uv run pytest tests/unit/test_plugin_discovery.py tests/integration/test_plugin_extension.py tests/lookahead/test_cheater_detected.py tests/integration/test_cli_plugins.py`. `test_cheater_detected.py` có thể đạt ngay, vì bộ test chung đã có từ lát 5C
- [X] T304 [US5] Viết `src/stock_analysis/plugin_discovery.py`: nạp plugin từ thư mục `plugins/` và entry point `stock_analysis.<loại>`
- [X] T305 [US5] Gọi phần tìm plugin khi khởi động và kiểm tra tham số từng plugin trong `src/stock_analysis/cli/composition.py`
- [X] T306 [P] [US5] Viết `src/stock_analysis/cli/commands/plugins.py`: `sa plugins list` và `--kind`
- [X] T307 [P] [US5] Viết `src/stock_analysis/cli/commands/indicators.py`: `sa indicators list`
- [X] T308 [P] [US5] Viết `docs/plugins.md`: hướng dẫn thêm phương pháp, chỉ báo và nguồn dữ liệu, kèm ví dụ ngắn chạy được

**Điểm kiểm tra**: chạy bước 5 của `quickstart.md`.

---

## Phase 8: Hoàn thiện và nghiệm thu

**Mục đích**: tài liệu cho người mới, và bằng chứng cho từng tiêu chí thành công. Kết quả nghiệm thu ghi chung vào `specs/001-trend-forecast-poc/checklists/acceptance.md`.

- [X] T309 [P] Viết `README.md`: dự án làm gì, cài đặt, các lệnh chính, cách bật và tắt chạy tự động, tuyên bố miễn trừ
- [X] T310 [P] Tạo `CHANGELOG.md` với phiên bản đầu tiên
- [ ] T311 Chạy `scripts/check.py` trên Windows và Linux, ghi kết quả và độ phủ vào `specs/001-trend-forecast-poc/checklists/acceptance.md`
- [ ] T312 Chạy bước 1–3 và 5 của `quickstart.md` trên dữ liệu thật, ghi bằng chứng cho SC-001, SC-002, SC-003, SC-007, SC-008, SC-010 vào `specs/001-trend-forecast-poc/checklists/acceptance.md`. SC-003 cần T153. Thử dựng lại trên cơ sở dữ liệu riêng theo cuối bước 2; không đổi tên hay xóa file đang dùng
- [X] T313 Chạy `sa backtest --experiment phase1-baseline` hai lần theo bước 4 của `quickstart.md`, dùng lại thí nghiệm đã đăng ký ở điểm kiểm tra của Phase 6, ghi `result_hash`, kết luận và `next_step` (SC-006, SC-009) vào `specs/001-trend-forecast-poc/checklists/acceptance.md`
- [X] T314 Chạy T296 với 2 tiến trình và đo một lần `sa run daily`, ghi thời gian và bộ nhớ (SC-004, SC-005) vào `specs/001-trend-forecast-poc/checklists/acceptance.md`
- [ ] T316 Sau 10 phiên chạy tự động liên tiếp, chạy `sa health --since <ngày bắt đầu>` và ghi kết quả (SC-011) vào `specs/001-trend-forecast-poc/checklists/acceptance.md`

---

## Thứ tự và phụ thuộc

```text
Phase 1 Setup ─> Phase 2 Nền tảng ─> US1 ─> US2 ─> US3 (5A–5E) ─┬─> US3 (5F, chạy tự động)
                                                                ├─> US4
                                                                └─> US5
                                            mọi phần trên ──────────> Phase 8 Hoàn thiện
```

| Phần | Cần có trước | Ghi chú |
|---|---|---|
| US1 | Phase 2 | Dùng được ngay như một kho giá |
| US2 | US1 | Lát 4A, 4B, 4C chạy test được bằng dữ liệu mẫu |
| US3, lát 5A–5E | US2 | Lát 5A chỉ cần Phase 2, nên có thể làm sớm |
| US3, lát 5F | 5A–5E | Nên làm trước US4 để dự báo thật tích lũy sớm ([plan.md](./plan.md), “Thứ tự triển khai”) |
| US4 | 5A–5E | Không cần 5F |
| US5 | 5A–5E | Không cần US4 |

Các story không hoàn toàn độc lập, vì dự báo cần giá đã kiểm tra. Mỗi story vẫn kiểm tra được riêng bằng dữ liệu mẫu.

**Khi nhiều story làm song song**, bốn file sau có nhiều story cùng sửa, nên cần ghép lần lượt: `src/stock_analysis/core/models.py`, `src/stock_analysis/core/ports.py`, `src/stock_analysis/adapters/storage/sqlite/repository.py`, `src/stock_analysis/cli/composition.py`.

## Ví dụ làm song song

| Story | Làm cùng lúc được |
|---|---|
| US1 | Ba file test của lát 3A; sau đó `bar_merge.py`, `raw_store.py`, `sqlite/bars.py` |
| US2 | Bốn file quy tắc trong `core/quality/`; sau đó `series.py`, `derive.py`, `compare.py`, `labels.py` |
| US3 | Engine và các file chỉ báo của lát 5A, sau khi có `smoothing.py`; bốn file test của lát 5C |
| US4 | Năm file chỉ số, bootstrap và kết luận của lát 6C |
| US5 | Hai lệnh `plugins`, `indicators` và tài liệu `docs/plugins.md` |

## Cách triển khai

1. **MVP**: Phase 1, Phase 2, rồi US1. Dừng lại, chạy bước 1 của `quickstart.md` với dữ liệu thật.
2. **Dữ liệu đáng tin**: thêm US2. Từ đây mới nên tin vào kết quả phân tích.
3. **Dự báo hằng ngày**: thêm US3, cài lịch chạy tự động ngay để bắt đầu đếm 10 phiên của SC-011.
4. **Bằng chứng**: thêm US4. Kết luận của h5 quyết định bước tiếp theo, theo `requirements.md` mục 11.
5. **Mở rộng**: thêm US5, rồi nghiệm thu ở Phase 8.

Commit sau mỗi lát. Không gộp test và code của lát khác nhau vào một commit.

## Tiêu chí chấp nhận và task kiểm tra

Constitution yêu cầu mỗi tiêu chí chấp nhận có task tương ứng.

| Kịch bản trong spec | Task test |
|---|---|
| US1-1, US1-2, US1-3 | T094 |
| US1-4 | T093 |
| US1-5 | T075, T093 |
| US1-6 | T095, T140 |
| US1-7 | T093, T226 |
| US2-1 | T103 |
| US2-2, US2-3 | T105, T322 |
| US2-4 | T123, T129 |
| US2-5 | T126, T139 |
| US2-6 | T125, T138, T322 |
| US2-7 | T127 |
| US2-8 | T106, T211 |
| US2-9 | T139, T212, T283 |
| US3-1 | T212 |
| US3-2 | T198 |
| US3-3 | T176 |
| US3-4 | T210, T211 |
| US3-5 | T213, T186 |
| US3-6 | T226, T230 |
| US3-7 | T210 |
| US3-8 | T209 |
| US4-1, US4-2, US4-6 | T283 |
| US4-3 | T255, T283 |
| US4-4 | T281, T280 |
| US4-5 | T244 |
| US5-1 | T300 |
| US5-2 | T301 |
| US5-3 | T302 |

---

## Phase 9: Convergence

Việc còn lại do `/speckit-converge` phát hiện ngày 2026-12-21, sau khi `scripts/check.py` đạt (1270 test, độ phủ 98,19%). Các task `T311`, `T312`, `T316` ở Phase 8 vẫn mở và không lặp lại ở đây.

Quy ước như phần đầu file, trừ một ngoại lệ: các task bổ sung lý do hoặc docstring sửa nhiều file cùng nhóm, vì mỗi chỗ chỉ thêm một dòng chữ.

### 9A. CRITICAL: vi phạm constitution IV (tắt cảnh báo không kèm lý do)

- [X] T330 [P] CRITICAL: Viết `tests/unit/test_lint_suppressions.py`: quét `src/`, `scripts/`, `tests/`; mọi `# noqa` và `# type: ignore` phải có lý do cùng dòng; kèm đoạn mã mẫu vi phạm để chứng minh test bắt được per Constitution IV (missing)
- [X] T331 Xác nhận test thất bại: `uv run pytest tests/unit/test_lint_suppressions.py`. Hiện có 3 chỗ trong `src/` và khoảng 17 dòng trong `tests/` thiếu lý do
- [X] T332 [P] CRITICAL: Thêm lý do cùng dòng cho `# noqa: DTZ007` ở `src/stock_analysis/adapters/datasource/cafef_names.py:37` và `cafef_reader.py:80` (chỉ lấy ngày, không cần múi giờ); với `# type: ignore[misc]` ở `src/stock_analysis/pipeline/actions.py:131` thì bỏ hẳn bằng cách thay lambda bằng hàm phụ, hoặc ghi lý do per Constitution IV (contradicts)
- [X] T333 [P] CRITICAL: Thêm lý do cùng dòng cho các `# noqa` và `# type: ignore` còn thiếu trong `tests/contract/test_clock.py`, `tests/integration/test_cli_reprocess.py`, `tests/integration/test_rebuild_identical.py`, `tests/unit/test_ingest.py`, `tests/integration/test_backtest_usecase.py`, `tests/integration/test_cli_run.py`, `tests/unit/test_forecast_frame.py`, `tests/unit/test_forecasting.py`, `tests/unit/test_holdout.py`, `tests/unit/test_verdict.py`, `tests/unit/test_windows.py` per Constitution IV (contradicts)

### 9B. CRITICAL: vi phạm constitution IV (lớp công khai thiếu docstring)

Quét bằng `ast` thấy 66 lớp công khai thiếu docstring ở 41 file; chưa có công cụ nào chặn.

- [X] T334 [P] CRITICAL: Viết `tests/unit/test_docstrings.py`: mọi lớp có tên không bắt đầu bằng `_` trong `src/stock_analysis/`, và mọi port trong `core/ports.py`, phải có docstring; kèm đoạn mã mẫu vi phạm per Constitution IV (missing)
- [X] T335 Xác nhận test thất bại: `uv run pytest tests/unit/test_docstrings.py`
- [X] T336 [P] CRITICAL: Thêm docstring cho lớp công khai trong `src/stock_analysis/core/context.py`, `core/models.py` (`Model`), `core/ports.py` (`JobStatus`), `core/run_context.py`, `core/adjustment/merge.py`, `indicators/engine.py`, `analyzers/momentum.py`, `analyzers/trend.py`, `analyzers/volatility_breakout.py`, `aggregators/weighted_vote.py`, `registry.py` per Constitution IV (missing)
- [X] T337 [P] CRITICAL: Thêm docstring cho 22 lớp cấu hình thiếu trong `src/stock_analysis/config/schema.py` per Constitution IV (missing)
- [X] T338 [P] CRITICAL: Thêm docstring cho lớp kết quả và yêu cầu thiếu trong `src/stock_analysis/pipeline/` (`actions.py`, `adjust.py`, `analyze.py`, `auto.py`, `auto_decision.py`, `backtest.py`, `daily.py`, `health.py`, `ingest.py`, `quality.py`) per Constitution IV (missing)
- [X] T339 [P] CRITICAL: Thêm docstring cho `ErrorItem` trong `src/stock_analysis/cli/output.py`, `Mode` trong `cli/commands/ingest.py`, `JsonFormatter` và `TextFormatter` trong `logging_setup.py` per Constitution IV (missing)
- [X] T340 [P] CRITICAL: Thêm docstring cho lớp adapter nguồn dữ liệu và hệ thống: `adapters/datasource/cafef_download.py`, `cafef_reader.py`, `inferred_corporate_actions.py`, `manual_corporate_actions.py`, `adapters/scheduler/windows_task.py`, `adapters/system_clock.py`, `adapters/code_version.py` per Constitution IV (missing)
- [X] T341 [P] CRITICAL: Thêm docstring cho lớp adapter lưu trữ: `adapters/storage/artifacts.py`, `raw_store.py`, `run_lock.py`, và `adapters/storage/sqlite/` (`actions.py`, `bars.py`, `experiments.py`, `forecasts.py`, `quality.py`, `runs.py`) per Constitution IV (missing)

### 9C. CRITICAL: dự báo đã lưu không truy ngược được về code (constitution V)

Cả 30 dự báo trong cơ sở dữ liệu (10 dự báo thật của phiên 18/12/2026 và 20 dự báo thăm dò ngày 28/06/2024) ghi commit `6424898` kèm cờ `code_dirty = 1`, nên không dựng lại được đúng code đã chạy. Dự báo bất biến nên không sửa được. Việc cần làm là chặn tái diễn và ghi nhận.

- [X] T342 [P] CRITICAL: Bổ sung `tests/unit/test_analyze_usecase.py`: khi `code_dirty` là true, dự báo đủ điều kiện là dự báo thật vẫn được lưu nhưng kết quả có cảnh báo “code chưa commit, dự báo này không truy ngược được”; khi sạch thì không có cảnh báo per Constitution V (partial)
- [X] T343 Xác nhận test thất bại: `uv run pytest tests/unit/test_analyze_usecase.py`
- [X] T344 CRITICAL: Sửa `src/stock_analysis/pipeline/analyze.py`: thêm cảnh báo nêu trên vào kết quả, để `sa analyze`, `sa run daily` và `sa run auto` đều hiển thị per Constitution V (partial)
- [X] T345 Ghi vào `specs/001-trend-forecast-poc/checklists/acceptance.md`, mục SC-008: 30 dự báo hiện có không truy ngược được về code (kèm lý do); dự báo thật từ phiên kế tiếp phải tạo trên cây làm việc đã commit per SC-008 (partial)

### 9D. HIGH: SC-003 chưa có bằng chứng thật

T153 đã đánh dấu xong, nhưng cả 4 sự kiện trong `tests/fixtures/real_events.yaml` còn `source_ref` trống và ghi “CHƯA đối chiếu công bố chính thức”. Test hiện đạt vì chỉ so với phép tính tay, không kiểm nguồn.

- [X] T346 [P] Bổ sung `tests/unit/test_adjustment_real_events.py`: ít nhất 3 sự kiện có `source_ref` không rỗng, trong đó ít nhất 1 sự kiện loại `stock_dividend`, `bonus_share` hoặc `rights_issue` per SC-003 (partial)
- [X] T347 Xác nhận test thất bại: `uv run pytest tests/unit/test_adjustment_real_events.py`
- [X] T348 **Việc của người** (đã đối chiếu ngày 2026-12-21: MBB, VNM đủ; SSI một phần; VCB chưa có công bố gốc): tra công bố chính thức của ít nhất 3 sự kiện (gồm 1 cổ tức cổ phiếu hoặc phát hành thêm), sửa tỷ lệ và số tiền nếu sai, điền `source_ref` trong `tests/fixtures/real_events.yaml`. Làm lại T153 per SC-003 (partial)
- [X] T349 Chạy `uv run pytest tests/unit/test_adjustment_real_events.py`; nếu đạt thì cập nhật dòng SC-003 và xóa câu “T153 đã được đánh dấu xong” trong `specs/001-trend-forecast-poc/checklists/acceptance.md`. Sau đó hoàn tất T312 per SC-003 (partial)

### 9E. MEDIUM: lý do của phương pháp `momentum` dễ hiểu nhầm

Tín hiệu quá bán hoặc quá mua có thể do RSI, Stochastic hoặc CCI, nhưng lý do luôn in `RSI=…`. Ví dụ “Động lượng quá bán (RSI=40)” trong khi ngưỡng quá bán của RSI là 30.

- [X] T350 [P] Bổ sung `tests/unit/test_analyzer_momentum.py`: khi quá bán hoặc quá mua chỉ do Stochastic hoặc CCI, lý do nêu đúng chỉ báo đã vượt ngưỡng và không nêu RSI như nguyên nhân per FR-019 (partial)
- [X] T351 Xác nhận test thất bại: `uv run pytest tests/unit/test_analyzer_momentum.py`
- [X] T352 Sửa `src/stock_analysis/analyzers/momentum.py`: lý do liệt kê các chỉ báo đã vượt ngưỡng kèm giá trị; tăng `version` từ `"1"` lên `"2"` vì đầu ra đổi (constitution III). Lưu ý: `model_spec_version` đổi, nên dự báo thật sau thay đổi này thuộc phiên bản mô hình khác (FR-026) per FR-019 (partial)
- [X] T353 Cập nhật `tests/golden/expected.json` cho đầu ra mới của `momentum`, sau khi tự kiểm vài giá trị bằng tay per Constitution III (partial)

### 9F. LOW: kết nối SQLite không được đóng trong test

`scripts/check.py` báo 34 cảnh báo, phần lớn là `ResourceWarning: unclosed database`. Trên Windows, kết nối mở làm file cơ sở dữ liệu tạm khó xóa.

- [X] T354 [P] Đóng repository ở cuối fixture, bằng `yield` rồi `close()`, trong `tests/unit/test_daily.py` (`world`), `tests/unit/test_experiments.py` và `tests/unit/test_load_actions.py`; chạy lại `uv run python scripts/check.py` để chắc số `ResourceWarning` về 0 per Constitution IV (partial)
