# Tasks: Hệ thống tự học lại nhưng người dùng quyết định (Phase 2 – đợt US6)

**Đầu vào**: [spec.md](./spec.md), [plan.md](./plan.md). Đợt này chỉ làm US6 (FR-031 đến FR-038), nên mọi task đều thuộc `[S6]`.

Danh sách task của đợt US5 nằm ở `git show fe3e849:specs/002-daily-evaluation-dashboard/tasks.md` (bản chưa tick). US5 đã làm xong; kết quả và các điểm chờ duyệt nằm ở [implement-report.md](./implement-report.md).

## Cách đọc

Mẫu một task: `- [ ] T### <việc> (<file>) [S6]`

- **Làm theo thứ tự trong file.** Các lát đi theo thứ tự A → B → C → D → E → F → G.
- **Mỗi task chỉ sửa một file.** Một file có thể được sửa lại ở task khác. Task ghi “không sửa file” chỉ chạy lệnh kiểm.
- **Test đứng trước code.** Sau mỗi nhóm test có task “xác nhận thất bại”: test phải đỏ vì **chưa có code**, không phải vì gõ sai hay thiếu dữ liệu mẫu.
- **“Kiểm lát”** nghĩa là chạy `uv run ruff check src tests scripts`, `uv run ruff format --check src tests scripts`, `uv run mypy`, rồi `uv run pytest` trên các file test của lát cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`.
- Công thức, giá trị mặc định và vòng đời trạng thái nằm ở [plan.md](./plan.md), mục “Dữ liệu／giao diện thay đổi”. Task không chép lại.
- Giá trị tham chiếu trong test lấy từ phép tính tay hoặc dữ liệu sinh từ tham số biết trước, **không chép từ đầu ra của chính code**.
- Test không gọi mạng và không dùng giờ hệ thống.
- Lệnh và tùy chọn CLI mới có trợ giúp hai ngôn ngữ qua `bilingual()`. Chuỗi hiển thị nằm trong `locales/*.yaml` hoặc template.

### Điều phải giữ đúng trong cả đợt

1. **`learning.enabled` mặc định là `false`.** Khi tắt, `model_spec_version`, `result_hash`, `FRAME_VERSION` và `tests/golden/expected.json` **không đổi**. Golden đỏ nghĩa là code sai; không tạo lại file golden.
2. **Chỉ có một hàm chọn mẫu học** (`backtest/refit.py`), dùng cho cả backtest và vận hành.
3. **Dự báo, kết quả chấm và trạng thái học đã lưu không bị sửa.** Thay đổi luôn là dòng mới.
4. **Trọng số học theo từng khung** (`h5`, `h20`), trong khi `ForecastModel.weights` hiện chỉ có một bộ chung cho mọi khung.

### Việc không có checkbox

Các việc dưới đây do chủ dự án làm, nên **cố ý không có checkbox** để không chặn cổng “mọi task đã tick”:

- **Commit phần US5 trước khi chạy bước implement.** Bước implement sẽ ghi đè `implement-report.md`, mà bản hiện tại chưa có trong git.
- Duyệt các ngoại lệ ở “Complexity Tracking” của plan.
- Chạy `uv run python scripts/check.py` trước khi bắt đầu và ở cuối đợt. Lệnh này vượt giới hạn thời gian của bước implement.
- Nghiệm thu với dữ liệu thật: `sa monitor calibrate` → đăng ký thí nghiệm → backtest có tự học → bật `learning` → duyệt ứng viên đầu tiên → xem dự báo kế tiếp → khôi phục (SC-004).
- Tồn đọng đợt trước: lát F–G của US3 (máy chủ web), lát E2 của US4 (chọn nguồn thứ hai).

---

## Phase 1: Hợp đồng (làm trước mọi test)

**Mục đích**: chốt công thức, rào chắn và quy tắc bằng chữ trước khi viết test, để không chỉnh số theo kết quả.

- [x] T001 Viết hợp đồng tự học: ba điều kiện của mẫu hợp lệ; công thức `skill`, trọng số, co về đều, đưa về vùng thỏa giới hạn; hiệu chỉnh `bias_temperature`; thứ tự và kết quả từng rào chắn; khung JSON của tham số, kết quả rào chắn và nguồn gốc; cách tính mã trạng thái (chỉ từ nội dung học, không gồm giờ tạo hay nơi gọi); mốc `T` lấy từ `TrainingSchedule`; vòng đời `pending`, `active`, `superseded`, `rejected`; “người duyệt” lấy từ đâu; mã thoát của `sa refit` và `sa state` (specs/002-daily-evaluation-dashboard/contracts/learning.md) [S6]
- [x] T002 Viết hợp đồng giám sát: danh sách đặc trưng dạng tỷ lệ dùng tính PSI, cách chia khoảng, số đo phân phối tín hiệu và dự báo bất thường, cách đặt ngưỡng theo phân vị, cách đếm phiên vượt liên tiếp; bảng điều kiện bật safe mode, trạng thái dự phòng, phiên bắt đầu áp dụng; sau khi `resume`, **cùng một sự kiện cũ không bật lại** safe mode; cảnh báo loại nào tự đóng, loại nào chờ người đóng; mã thoát của `sa monitor` (specs/002-daily-evaluation-dashboard/contracts/monitoring.md) [S6]

---

## Phase 2 (lát A): Lưu trữ và áp dụng trạng thái vào dự báo (FR-032, FR-034)

**Mục đích**: dự báo dùng được một trạng thái học đã duyệt và ghi rõ đã dùng bản nào. Chưa có phần học.

### A1. Migration `0011` (làm trước tiên vì cách bỏ cột chưa được chạy thử)

- [x] T003 Viết test nâng cấp từ phiên bản 10 có sẵn dự báo, tín hiệu, kết quả chấm, giải thích và cảnh báo đang mở: mọi dòng còn nguyên giá trị; `rowid` của `forecasts` không đổi; `PRAGMA foreign_key_check` rỗng; trigger chặn sửa, xóa, ghi đè vẫn chạy; view `scoring_forecasts` trả đúng các dòng cũ; `alert_id` và ràng buộc “một cảnh báo đang mở” còn nguyên (tests/contract/test_migrator_0011.py) [S6]
- [x] T004 Viết test cấu trúc mới: `calibrated`, `safe_mode` chỉ nhận 0 hoặc 1; `learned_state_version` nhận chuỗi hoặc rỗng; năm loại cảnh báo mới được nhận, loại lạ bị từ chối; năm bảng mới có trigger chặn sửa và xóa; migration lỗi giữa chừng thì hoàn tác hết (tests/contract/test_migrator_0011.py) [S6]
- [x] T005 Đổi số phiên bản schema từ 10 thành 11 ở dòng 47 (tests/unit/test_migrator.py) [S6]
- [x] T006 Đổi số phiên bản schema từ 10 thành 11 ở dòng 72 (tests/contract/test_migrator_0009.py) [S6]
- [x] T007 Đổi số phiên bản schema từ 10 thành 11 ở dòng 47 (tests/contract/test_migrator_0010.py) [S6]
- [x] T008 Đổi số phiên bản schema từ 10 thành 11 ở dòng 167 (tests/integration/test_cli_config_db.py) [S6]
- [x] T009 Xác nhận T003 đến T008 thất bại vì chưa có migration `0011` (không sửa file) [S6]
- [x] T010 Viết migration: bỏ view `scoring_forecasts`, bỏ rồi thêm lại ba cột của `forecasts`, tạo lại view; thêm `learned_states`, `learned_state_events`, `drift_references`, `monitor_events`, `safe_mode_events` cùng trigger; dựng lại `alerts` theo cách của `0009_sources.sql`. Nếu bỏ cột không chạy được thì dùng bảng phụ bất biến `forecast_learning` nối theo `forecast_id`, sửa lại T004 cho khớp và ghi lý do vào `implement-report.md` ở T138 (src/stock_analysis/adapters/storage/sqlite/migrations/0011_learning.sql) [S6]
- [x] T011 Chạy lại T003 đến T008 cùng `test_repository_forecasts.py`, `test_repository_outcomes.py`, `test_repository_alerts.py`; tất cả phải xanh trước khi làm tiếp (không sửa file) [S6]

### A2. Test

- [x] T012 Sửa test đang đòi từ chối ba trường (dòng 35–52): `Forecast` nhận `calibrated`, `safe_mode`, `learned_state_version`; mặc định vẫn là `False`, `False`, `None`; từ chối `calibrated = True` khi không có `learned_state_version`; từ chối `safe_mode = True` khi `uncertain = False` (tests/unit/test_model_forecast.py) [S6]
- [x] T013 Thêm năm loại cảnh báo `refit_rejected`, `approval_overdue`, `data_revised`, `drift`, `safe_mode` vào danh sách được nhận (tests/unit/test_alert_models.py) [S6]
- [x] T014 Viết test cho hàm áp bộ hiệu chỉnh: nhiệt độ 1 và độ lệch 0 thì xác suất không đổi; một ví dụ tính tay; tổng luôn bằng 1; xác suất bằng 0 không sinh `NaN` (tests/unit/test_learned.py) [S6]
- [x] T015 Viết test cho hàm chọn trạng thái hiện hành từ nhật ký sự kiện: chưa duyệt thì không chọn; duyệt rồi thì chọn; khôi phục thì chọn bản được khôi phục; hỏi tại thời điểm cũ thì ra bản có hiệu lực lúc đó; bỏ qua bản có `T` sau ngày dự báo; bỏ qua bản của `model_spec_version` khác (tests/unit/test_learned.py) [S6]
- [x] T016 Viết test kho trạng thái học: lưu và đọc lại đủ trường; ghi trùng mã trạng thái không tạo dòng thứ hai; sự kiện chỉ ghi thêm và giữ thứ tự; duyệt một bản và thay bản cũ nằm trong một transaction, lỗi thì không ghi dòng nào (tests/contract/test_repository_learned_states.py) [S6]
- [x] T017 Viết test kho giám sát: lưu và đọc phân phối tham chiếu, số đo mỗi phiên, sự kiện bật và thoát safe mode (tests/contract/test_repository_monitoring.py) [S6]
- [x] T018 Viết test: ba cột mới của dự báo được ghi và đọc lại đúng (tests/contract/test_repository_forecasts.py) [S6]
- [x] T019 Viết test cấu hình `learning`, `monitoring.drift`, `monitoring.safe_mode`: đúng mặc định của plan; từ chối `shrinkage` ngoài `[0, 1]`, `weight_bounds` đảo ngược, số âm, `fallback` lạ, khóa lạ; file cấu hình cũ thiếu các mục này vẫn hợp lệ (tests/unit/test_config_schema.py) [S6]
- [x] T020 Viết test: `config/default.yaml` có đủ các khóa mới và khớp hợp đồng cấu hình (tests/unit/test_config_loader.py) [S6]
- [x] T021 Viết test `model_spec_version`: `learning.enabled: false` cho đúng mã như khi không có mục `learning`, dù đổi số bên trong; bật thì mã đổi; khi đã bật, đổi `approval_reminder_sessions` hoặc mục `monitoring` không đổi mã (tests/unit/test_config_version.py) [S6]
- [x] T022 Viết test `build_forecast`: hiệu chỉnh áp **trước** `decide_label`, có ca nhãn đổi sau hiệu chỉnh; không có bộ hiệu chỉnh thì kết quả giống hệt cũ; `FRAME_VERSION` không đổi (tests/unit/test_forecast_frame.py) [S6]
- [x] T023 Viết test `forecast_days`: `h5` và `h20` dùng hai bộ trọng số khác nhau; phần đóng góp ghi đúng trọng số đã học; không có trạng thái học thì dùng trọng số cấu hình (tests/unit/test_forecasting.py) [S6]
- [x] T024 Viết test bước phân tích: dự báo dùng trạng thái đang duyệt và ghi `learned_state_version`; chạy với `--horizons` vẫn giữ trạng thái học; `learning.enabled: false` thì bỏ qua trạng thái có trong kho; chạy bù chọn trạng thái tại `min(bây giờ, giờ mở cửa phiên kế tiếp)` nên không dùng bản duyệt sau đó (tests/unit/test_analyze_usecase.py) [S6]
- [x] T025 Viết test kiến trúc: `core/learned.py` và các file `learning`, `calibration`, `refit`, `drift`, `walk_forward_learning` trong `backtest/` không import `adapters`, `reporting`, `pipeline`; file chưa có thì bỏ qua (tests/unit/test_architecture.py) [S6]
- [x] T026 Xác nhận T012 đến T024 thất bại vì chưa có code (không sửa file) [S6]

### A3. Code

- [x] T027 Thêm `LearningConfig`, phần `drift` và `safe_mode` trong `MonitoringConfig`, có mặc định và kiểm tra giá trị (src/stock_analysis/config/schema.py) [S6]
- [x] T028 Thêm các khóa mới với giá trị của plan, `learning.enabled: false` (config/default.yaml) [S6]
- [x] T029 Thêm các khóa mới vào hợp đồng cấu hình, ghi rõ đây là giá trị khởi điểm chưa hiệu chỉnh (specs/001-trend-forecast-poc/contracts/config.md) [S6]
- [x] T030 Chỉ băm mục `learning` khi đang bật, trừ `approval_reminder_sessions` vì khóa này không ảnh hưởng dự báo (src/stock_analysis/config/version.py) [S6]
- [x] T031 Mở ba trường của `Forecast` kèm ràng buộc ở T012; thêm năm loại vào `AlertKind` (src/stock_analysis/core/models.py) [S6]
- [x] T032 Thêm `LearnedParams`, `LearnedState`, sự kiện trạng thái, hàm áp bộ hiệu chỉnh và hàm chọn trạng thái hiện hành; tất cả là hàm thuần (src/stock_analysis/core/learned.py) [S6]
- [x] T033 Thêm `LearnedStateRepository`, `MonitorRepository` và nối chúng vào các port ghép (`AnalysisRepository`, `DailyRepository`) ở nơi cần dùng (src/stock_analysis/core/ports.py) [S6]
- [x] T034 Viết phần đọc và ghi trạng thái học, sự kiện (src/stock_analysis/adapters/storage/sqlite/learned.py) [S6]
- [x] T035 Viết phần đọc và ghi tham chiếu drift, số đo, sự kiện safe mode (src/stock_analysis/adapters/storage/sqlite/monitoring.py) [S6]
- [x] T036 Ghép hai phần trên vào `SqliteRepository` (src/stock_analysis/adapters/storage/sqlite/repository.py) [S6]
- [x] T037 Ghi và đọc ba cột mới của dự báo (src/stock_analysis/adapters/storage/sqlite/forecasts.py) [S6]
- [x] T038 Cho `build_forecast` nhận bộ hiệu chỉnh tùy chọn, áp trước `decide_label` (src/stock_analysis/aggregators/frame.py) [S6]
- [x] T039 Cho `ForecastModel` nhận tham số đã học tùy chọn; `_forecast_day` lấy trọng số và bộ hiệu chỉnh theo khung (src/stock_analysis/core/forecasting.py) [S6]
- [x] T040 Chọn trạng thái học khi `learning.enabled`, chuyển tiếp qua `_model_for`, ghi nguồn gốc vào dự báo trong `_with_provenance` (src/stock_analysis/pipeline/analyze.py) [S6]
- [x] T041 Kiểm lát A, chạy thêm `tests/golden`, `tests/lookahead`, `test_default_config.py`, `test_cli_analyze.py`, `test_rerun.py`; golden phải xanh mà không sửa `expected.json` (không sửa file) [S6]

---

## Phase 3 (lát B): Hàm học thuần (FR-031 đến FR-034)

**Mục đích**: từ bảng tín hiệu, nhãn, mốc `T` và trạng thái cha, ra ứng viên kèm kết quả từng rào chắn. Không đọc kho.

### B1. Test

- [x] T042 Viết test hàm loại mẫu chạm cửa sổ còn khóa: dự báo `h20` cuối tháng 12/2024 đáo hạn sang 2025 bị loại; mẫu nằm trọn trong cửa sổ đã mở được giữ; mẫu có khoảng chờ vắt qua một cửa sổ khóa bị loại (tests/unit/test_training.py) [S6]
- [x] T043 Viết test tính `skill`: Brier của phương pháp và của climatology khớp phép tính tay; phần dùng để chấm nằm sau phần dùng để ước lượng, mẫu có khoảng chờ chồng lấn bị bỏ; phương pháp có tín hiệu cài sẵn có `skill` dương, phương pháp ngẫu nhiên quanh 0 (tests/unit/test_learning.py) [S6]
- [x] T044 Viết test tính trọng số: ví dụ tính tay cho co về đều; tổng luôn bằng 1 và mọi trọng số trong `weight_bounds`; mức thay đổi so với trạng thái cha không quá `max_weight_delta`; chỉ có một phương pháp thì trọng số bằng 1; giới hạn không thỏa được cùng lúc thì báo lỗi rõ (tests/unit/test_learning.py) [S6]
- [x] T045 Viết test ca biên: mọi `skill` ≤ 0 thì trọng số bằng nhau, bỏ qua giới hạn mức thay đổi, không `NaN`, không chia cho 0; phương pháp thiếu mẫu giữ trọng số cũ và có câu nêu lý do; phương pháp ngẫu nhiên không tăng dần trọng số qua nhiều lần học (tests/unit/test_learning.py) [S6]
- [x] T046 Viết test khớp bộ hiệu chỉnh: dữ liệu sinh từ nhiệt độ và độ lệch biết trước thì tìm lại gần đúng; dịch được tỷ lệ từng lớp; độ lệch của lớp đi ngang luôn bằng 0; dưới `min_samples` thì trả “chưa hiệu chỉnh” kèm lý do; ECE khớp phép tính tay (tests/unit/test_calibration.py) [S6]
- [x] T047 Viết test chọn mẫu và mã trạng thái: loại mẫu “nghi vấn” và “không chấm được”; cùng đầu vào cho cùng mã, đổi thứ tự dòng không đổi mã; dữ liệu học không đổi so với trạng thái cha thì trả “không có nhãn mới”, không tạo ứng viên (tests/unit/test_refit_guards.py) [S6]
- [x] T048 Viết test từng rào chắn, mỗi rào chắn một ca đạt và một ca không đạt: số mẫu hiệu dụng, giới hạn trọng số, mức thay đổi, “không kém hơn” về Brier, ECE không tăng, không có `NaN`; học trên phần trước 60 phiên cuối, so trên 60 phiên đó, đạt mới học lại đến `T`; thiếu mẫu không phải là “không đạt” (tests/unit/test_refit_guards.py) [S6]
- [x] T049 Viết test không nhìn trước tương lai: đổi hoặc cắt dữ liệu sau `T` thì mã trạng thái không đổi; đổi mọi nhãn trong cửa sổ khóa thì mã không đổi, có ca đáo hạn vắt sang 2025; test tự kiểm bằng cách đổi một nhãn hợp lệ và thấy mã **có** đổi (tests/lookahead/test_learning.py) [S6]
- [x] T050 Xác nhận T042 đến T049 thất bại vì chưa có code (không sửa file) [S6]

### B2. Code

- [x] T051 Thêm hàm loại mẫu có khoảng `[ngày dự báo, ngày đáo hạn]` chạm cửa sổ còn khóa (src/stock_analysis/backtest/training.py) [S6]
- [x] T052 Viết phần tính `skill`, trọng số, co về đều và đưa về vùng thỏa giới hạn; chỉ dùng `numpy` (src/stock_analysis/backtest/learning.py) [S6]
- [x] T053 Viết phần khớp nhiệt độ và độ lệch từng lớp, tính ECE; cùng đầu vào cho cùng kết quả (src/stock_analysis/backtest/calibration.py) [S6]
- [x] T054 Viết phần chọn mẫu hợp lệ theo ba điều kiện, tính dấu vân tay dữ liệu học và mã trạng thái (src/stock_analysis/backtest/refit.py) [S6]
- [x] T055 Viết hàm tái học: học thử, chạy từng rào chắn, học lại đến `T`, trả ứng viên kèm nguồn gốc và câu lý do (src/stock_analysis/backtest/refit.py) [S6]
- [x] T056 Kiểm lát B, chạy thêm `tests/lookahead` (không sửa file) [S6]

---

## Phase 4 (lát C): Backtest có tự học (FR-034)

**Mục đích**: đo được tự học có tốt hơn trọng số đều hay không, bằng đúng hàm tái học của lát B.

### C1. Test

- [x] T057 Viết test tái học tuần tự: mốc `T` trùng `TrainingSchedule`; dự báo tại một ngày chỉ dùng trạng thái có `T` không sau ngày đó; ứng viên bị từ chối thì giữ trạng thái trước; mỗi khung dùng trọng số riêng; không mẫu nào bị mất khi gộp lại bằng `recombine` (tests/unit/test_walk_forward_learning.py) [S6]
- [x] T058 Viết test báo cáo: có so sánh trọng số học với trọng số đều kèm khoảng tin cậy, ECE trước và sau, diễn biến trọng số, số mẫu hiệu dụng, câu “ứng viên đạt rào chắn được tự áp dụng vì backtest không có người duyệt”; thiếu tuyên bố miễn trừ thì thất bại (tests/unit/test_learning_report.py) [S6]
- [x] T059 Viết test thí nghiệm: các số của rào chắn nằm trong bản chụp ngưỡng; đổi sau khi đăng ký thì bị từ chối; thí nghiệm cũ không có các khóa này không bị từ chối oan (tests/unit/test_experiments.py) [S6]
- [x] T060 Viết test `run_backtest`: `learning.enabled` thì có `metrics.learning` và `learning_report.md`; tắt thì không có và `result_hash` giống bản cũ; không cửa sổ khóa nào bị dùng, `holdout_usage` không đổi (tests/integration/test_backtest_usecase.py) [S6]
- [x] T061 Xác nhận T057 đến T060 thất bại vì chưa có code (không sửa file) [S6]

### C2. Code

- [x] T062 Viết phần tái học tuần tự theo mốc rồi gộp lại bằng `recombine`, gọi riêng cho từng khung. `recombine` chưa nhận bộ hiệu chỉnh, nên bọc bộ tổng hợp để `combine` trả xác suất đã hiệu chỉnh; không sửa `ablation.py` (src/stock_analysis/backtest/walk_forward_learning.py) [S6]
- [x] T063 Thêm các khóa số của rào chắn vào `thresholds_snapshot` và `LATE_KEYS` (src/stock_analysis/pipeline/experiments.py) [S6]
- [x] T064 Thêm template báo cáo tự học (src/stock_analysis/reporting/templates/learning_report.md.j2) [S6]
- [x] T065 Thêm hàm dựng `learning_report.md` từ `metrics.learning` (src/stock_analysis/reporting/learning_report.py) [S6]
- [x] T066 Thêm phần việc chạy tự học sau engine và gom kết quả, báo cáo (src/stock_analysis/pipeline/backtest_extras.py) [S6]
- [x] T067 Bật ghi tín hiệu của engine và gọi phần trên khi `learning.enabled`; ghi `metrics.learning` (src/stock_analysis/pipeline/backtest.py) [S6]
- [x] T068 Kiểm lát C, chạy thêm `test_cli_backtest.py`, `test_backtest_ablation.py`, `test_cli_sensitivity.py`, `test_cli_experiment.py` (không sửa file) [S6]

---

## Phase 5 (lát D): Tái học hằng ngày, duyệt và khôi phục (FR-034, FR-035)

**Mục đích**: hệ thống tự tạo ứng viên đúng lịch; người dùng duyệt, từ chối hoặc khôi phục bằng lệnh.

### D1. Test

- [x] T069 Viết test bộ đệm tín hiệu: có đệm và không đệm cho cùng kết quả; ngày mới chỉ tính thêm ngày mới; giá hoặc sự kiện quá khứ đổi thì tính lại; đổi phiên bản hoặc tham số phương pháp thì tính lại; file đệm hỏng thì tính lại, không dừng (tests/contract/test_signal_cache.py) [S6]
- [x] T070 Viết test bước `learn`: chưa đến mốc thì không làm gì và nói rõ; đến mốc và đạt rào chắn thì có bản `pending`, dự báo phiên sau **vẫn dùng trạng thái cũ** (tiêu chí 1); lỡ đúng ngày mốc thì phiên sau học bù với cùng `T`; đã học mốc này rồi thì không học lại (tests/integration/test_learn_step.py) [S6]
- [x] T071 Viết test bước `learn`, các ca còn lại: ứng viên bị từ chối thì giữ trạng thái cũ và có đúng một cảnh báo `refit_rejected` (tiêu chí 3); bản chờ mới thay bản chờ cũ (tiêu chí 10); `auto_apply: true` thì tự áp dụng và ghi sự kiện; không có nhãn mới thì không tạo bản mới (tests/integration/test_learn_step.py) [S6]
- [x] T072 Viết test khớp giữa backtest và vận hành: cùng `T`, dữ liệu và trạng thái cha thì hai đường cho cùng mã trạng thái (tests/integration/test_learning_parity.py) [S6]
- [x] T073 Viết test cảnh báo: bản chờ quá `approval_reminder_sessions` phiên thì có đúng một `approval_overdue`; duyệt, từ chối hoặc bị thay thì tự đóng; `refit_rejected` do bước `learn` mở không bị `monitor` mở trùng hoặc đóng nhầm (tests/unit/test_monitor_conditions.py) [S6]
- [x] T074 Viết test cô lập lỗi: bước `learn` thật ném lỗi thì trạng thái cũ còn nguyên, bước `report` vẫn chạy, có cảnh báo; thứ tự là `monitor`, `learn`, `report` (tests/unit/test_daily.py) [S6]
- [x] T075 Viết test chạy bù: `learn` không chạy, kể cả khi người dùng chọn `--steps learn` (phải nói rõ là bỏ qua); dự báo bù giống chạy đúng ngày dù có trạng thái được duyệt sau đó (tests/integration/test_rerun.py) [S6]
- [x] T076 Viết test `sa refit`: tạo bản chờ và in kết quả từng rào chắn; `--dry-run` không ghi trạng thái, sự kiện hay cảnh báo; `learning.enabled: false` thì báo rõ và thoát theo hợp đồng; `--json` hợp lệ (tests/integration/test_cli_refit.py) [S6]
- [x] T077 Viết test `sa state approve` và `reject`: lần duyệt ghi người, thời điểm, ghi chú; dự báo tạo sau đó có `learned_state_version` mới (tiêu chí 2); `model_spec_version` không đổi; mã không tồn tại hoặc không còn ở trạng thái chờ thì bị từ chối (tests/integration/test_cli_state.py) [S6]
- [x] T078 Viết test `sa state rollback` và `list`: dự báo sau dùng bản trước, dự báo cũ giống từng cột (tiêu chí 4); không khôi phục được bản chờ bị thay thế hoặc bản bị từ chối; `list` in đủ lịch sử (tests/integration/test_cli_state.py) [S6]
- [x] T079 Viết test trợ giúp: `sa refit`, `sa state` và các tùy chọn thiếu tiếng Anh thì thất bại (tests/unit/test_cli_help.py) [S6]
- [x] T080 Xác nhận T069 đến T079 thất bại vì chưa có code (không sửa file) [S6]

### D2. Code

- [x] T081 Thêm port cho bộ đệm tín hiệu và port ghép cho bước `learn` (cần cả `list_holdout_usage` để biết cửa sổ nào còn khóa) (src/stock_analysis/core/ports.py) [S6]
- [x] T082 Viết bộ đệm tín hiệu trong `artifacts/cache/`, có dấu vân tay dữ liệu; ghi file tạm rồi đổi tên (src/stock_analysis/adapters/storage/signal_cache.py) [S6]
- [x] T083 Viết bước `learn`: kiểm lịch, dựng bảng tín hiệu và nhãn, gọi hàm tái học, lưu ứng viên, thay bản chờ cũ, mở cảnh báo khi bị từ chối (src/stock_analysis/pipeline/learn.py) [S6]
- [x] T084 Viết phần duyệt, từ chối, khôi phục, kèm kiểm tra điều kiện của từng việc (src/stock_analysis/pipeline/learned_state.py) [S6]
- [x] T085 Thêm điều kiện `approval_overdue` và cách tự đóng `refit_rejected`, `approval_overdue` (src/stock_analysis/pipeline/monitor.py) [S6]
- [x] T086 Không chạy `learn` khi `backfill`; nêu rõ trong kết quả (src/stock_analysis/pipeline/daily.py) [S6]
- [x] T087 Bỏ `learn` khỏi các bước chạy bù (src/stock_analysis/pipeline/rerun.py) [S6]
- [x] T088 Nối kho, bộ đệm và bước `learn`; chỉ thêm bước này vào `post_steps` khi `learning.enabled` (src/stock_analysis/cli/composition.py) [S6]
- [x] T089 Thêm lệnh `sa refit [--dry-run] [--json]` (src/stock_analysis/cli/commands/refit.py) [S6]
- [x] T090 Thêm nhóm lệnh `sa state list`, `approve`, `reject`, `rollback` (src/stock_analysis/cli/commands/state.py) [S6]
- [x] T091 Thêm test hiệu năng: ngày có tái học với 5 mã, chưa có đệm, chạy dưới 5 phút (SC-008); in thời gian có đệm và không đệm. Nếu không có đệm vẫn đủ nhanh, ghi đề xuất bỏ bộ đệm vào `implement-report.md` ở T138 (tests/integration/test_learning_performance.py) [S6]
- [x] T092 Kiểm lát D, chạy thêm `test_cli_run.py`, `test_cli_run_loop.py`, `test_monitor_usecase.py`, `test_report_step.py`, `test_steps.py`, `test_backup_pipeline.py` (không sửa file) [S6]

---

## Phase 6 (lát E): Nguồn sửa dữ liệu, drift và safe mode (FR-036, FR-037)

**Mục đích**: phát hiện sớm bất thường và chỉ phản ứng theo hướng giảm rủi ro.

### E1. Test

- [x] T093 Viết test phát hiện giá bị nguồn sửa trong `[ngày dự báo, ngày đáo hạn]`: sửa ngày dự báo, ngày giữa và ngày đáo hạn đều ra “nghi vấn”; sửa ngoài khoảng hoặc dưới `revision_tolerance` thì không; dòng suy ra (`derived`) được thay bằng giá thật không bị coi là nguồn sửa (tests/unit/test_forward_scoring.py) [S6]
- [x] T094 Viết test bước chấm điểm khi nguồn sửa giá quá khứ (tiêu chí 5): kết quả đã chấm được thay bằng bản “nghi vấn” trỏ về bản cũ, bản cũ còn nguyên; có đúng một cảnh báo `data_revised`; chạy lại không tạo thêm bản; kết quả này không vào thống kê chính và không vào dữ liệu học (tests/integration/test_data_revision.py) [S6]
- [x] T095 Viết test hàm drift: PSI khớp phép tính tay; hai mẫu cùng phân phối cho số nhỏ, mẫu bị dịch cho số lớn; khoảng rỗng không sinh `NaN` hay vô cực; phân phối tín hiệu và dự báo bất thường khớp ví dụ tính tay; phương pháp luôn im lặng bị phát hiện (tests/unit/test_drift.py) [S6]
- [x] T096 Viết test ngưỡng: ngưỡng là phân vị trên dữ liệu phát triển; chỉ cảnh báo khi vượt đủ `consecutive_sessions` phiên liên tiếp, đứt một phiên thì đếm lại; chưa hiệu chỉnh thì chỉ ghi số, không cảnh báo; dữ liệu cửa sổ khóa không ảnh hưởng ngưỡng (tests/unit/test_drift.py) [S6]
- [x] T097 Viết test quy tắc bật safe mode (tiêu chí 7): một chỉ báo drift thì không bật; mọi chỉ báo drift cùng vượt cũng không bật; drift kéo dài kèm dự báo bất thường thì bật; nguồn sửa giá thì bật; `safe_mode.enabled: false` thì không bật nhưng vẫn cảnh báo (tests/unit/test_safe_mode_rules.py) [S6]
- [x] T098 Viết test dùng safe mode: áp dụng từ phiên kế tiếp; dự báo mang `safe_mode` và `uncertain`; dùng trạng thái được duyệt trước đó, hoặc trọng số khởi tạo chưa hiệu chỉnh nếu không có hay khi `fallback: equal_weights`; chạy bù ngày trước khi bật thì không mang cờ (tests/integration/test_safe_mode.py) [S6]
- [x] T099 Viết test thoát safe mode (tiêu chí 6): hết bất thường nhiều phiên vẫn còn safe mode; `resume` mới thoát, có ghi người và lý do; sau khi thoát, cùng sự kiện cũ không bật lại, sự kiện mới thì bật; trong safe mode tái học vẫn tạo bản chờ nhưng không tự áp dụng dù `auto_apply: true` (tests/integration/test_safe_mode.py) [S6]
- [x] T100 Viết test CLI `sa monitor status`, `calibrate`, `resume`: in số đo kèm ngưỡng; `calibrate` chỉ dùng dữ liệu phát triển và lưu tham chiếu mới, giữ bản cũ; `resume` thiếu `--reason` hoặc không ở safe mode thì báo lỗi (tests/integration/test_cli_monitor.py) [S6]
- [x] T101 Viết test trợ giúp: `sa monitor` và các tùy chọn thiếu tiếng Anh thì thất bại (tests/unit/test_cli_help.py) [S6]
- [x] T102 Xác nhận T093 đến T101 thất bại vì chưa có code (không sửa file) [S6]

### E2. Code

- [x] T103 Thêm hàm thuần tìm giá bị nguồn sửa trong một khoảng ngày và đưa vào lý do “nghi vấn” (src/stock_analysis/backtest/forward.py) [S6]
- [x] T104 Chấm lại dự báo đã có kết quả khi giá trong khoảng của nó bị nguồn sửa; tạo kết quả mới có `supersedes`; mở cảnh báo `data_revised` (src/stock_analysis/pipeline/evaluate.py) [S6]
- [x] T105 Viết PSI, phân phối tín hiệu, dự báo bất thường, ngưỡng theo phân vị và đếm phiên vượt liên tiếp (src/stock_analysis/backtest/drift.py) [S6]
- [x] T106 Viết phần kiểm drift mỗi phiên và `calibrate`: đọc dữ liệu, ghi số đo, trả tình huống cần cảnh báo (src/stock_analysis/pipeline/drift.py) [S6]
- [x] T107 Viết phần safe mode: điều kiện bật, chọn trạng thái dự phòng, kiểm tra có hiệu lực tại một phiên, thoát (src/stock_analysis/pipeline/safe_mode.py) [S6]
- [x] T108 Dùng trạng thái dự phòng và gắn cờ `safe_mode`, `uncertain` khi safe mode có hiệu lực (src/stock_analysis/pipeline/analyze.py) [S6]
- [x] T109 Không tự áp dụng ứng viên khi đang ở safe mode (src/stock_analysis/pipeline/learn.py) [S6]
- [x] T110 Đưa `drift`, `data_revised`, `safe_mode` vào danh sách cảnh báo, đóng theo quy tắc ở `contracts/monitoring.md` (src/stock_analysis/pipeline/monitor.py) [S6]
- [x] T111 Nối phần drift và safe mode vào bước `monitor`, mỗi phần cô lập lỗi như scorecard hiện nay (src/stock_analysis/cli/composition.py) [S6]
- [x] T112 Thêm nhóm lệnh `sa monitor status`, `calibrate`, `resume` (src/stock_analysis/cli/commands/monitor.py) [S6]
- [x] T113 Kiểm lát E, chạy thêm `test_evaluate_usecase.py`, `test_cli_evaluate.py`, `test_evaluate_performance.py`, `test_monitor_usecase.py`, `test_cli_run.py`, `test_learn_step.py`, `tests/golden` (không sửa file) [S6]

---

## Phase 7 (lát F): Báo cáo tuần, gói tháng và hiển thị (FR-038)

**Mục đích**: người dùng thấy việc chờ duyệt, safe mode và đề xuất mà không phải tự đi tìm.

### F1. Test

- [x] T114 Viết test báo cáo tuần: hiệu quả từng phương pháp, độ khớp xác suất của dự báo thật, diễn biến trọng số, cảnh báo và sự kiện dữ liệu trong tuần, số mẫu hiệu dụng; đủ hai ngôn ngữ; chưa có dữ liệu thì nói rõ; thiếu tuyên bố miễn trừ thì thất bại (tests/unit/test_periodic_report.py) [S6]
- [x] T115 Viết test gói tháng: đề xuất loại phương pháp chỉ khi **cả hai** điều kiện của plan đúng (trọng số tối thiểu ít nhất 3 lần tái học liên tiếp và ablation cho thấy không có ích); chưa có kết quả ablation thì không đề xuất và nêu lý do; nêu thí nghiệm mở và việc chờ duyệt; dựng báo cáo không làm đổi cấu hình hay kho (tests/unit/test_periodic_report.py) [S6]
- [x] T116 Viết test CLI: `sa report --type weekly` và `--type review` ghi file vào `reports/weekly/` và `reports/review/`; hai loại cũ không đổi; loại lạ bị từ chối (tests/integration/test_cli_report.py) [S6]
- [x] T117 Viết test báo cáo ngày: nêu trạng thái học đang dùng, số bản chờ duyệt kèm lệnh duyệt, safe mode kèm lý do và lệnh thoát; dự báo đã hiệu chỉnh gọi là “xác suất”, chưa hiệu chỉnh gọi là “điểm tin cậy” (tests/unit/test_daily_report.py) [S6]
- [x] T118 Viết test câu giải thích: dự báo ở safe mode có câu nêu rõ bằng cả hai ngôn ngữ; dự báo thường không có câu này và giữ nguyên văn cũ (tests/unit/test_explain.py) [S6]
- [x] T119 Sửa test trang chờ duyệt đang đòi luôn rỗng (dòng 340–400): có bản chờ thì có mục kèm mốc `T`, thay đổi trọng số, kết quả rào chắn, số phiên đã chờ; không có thì vẫn rỗng; `monitor_payload` có `safe_mode` thật (tests/unit/test_web_views.py) [S6]
- [x] T120 Viết test dải cảnh báo: safe mode đang bật thì hiện ở mọi trang và `healthy` là sai; số bản chờ lấy từ kho (tests/unit/test_web_banner.py) [S6]
- [x] T121 Sửa test dựng trang chờ duyệt (dòng 285–290) và thêm ca có bản chờ, có safe mode: đủ hai ngôn ngữ, có lệnh `sa state approve`, không có nút hay form duyệt, nội dung được thoát ký tự HTML (tests/unit/test_web_render.py) [S6]
- [x] T122 Xác nhận T114 đến T121 thất bại vì chưa có code (không sửa file) [S6]

### F2. Code

- [x] T123 Thêm chuỗi tiếng Việt cho báo cáo tuần, gói tháng, trạng thái học, chờ duyệt, safe mode (src/stock_analysis/locales/vi.yaml) [S6]
- [x] T124 Thêm chuỗi tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S6]
- [x] T125 Thêm câu safe mode vào giải thích (src/stock_analysis/core/explain.py) [S6]
- [x] T126 Thêm template báo cáo tuần (src/stock_analysis/reporting/templates/weekly_report.md.j2) [S6]
- [x] T127 Thêm template gói xem xét tháng (src/stock_analysis/reporting/templates/review_pack.md.j2) [S6]
- [x] T128 Viết hàm dựng hai báo cáo và hàm tìm đề xuất loại phương pháp (src/stock_analysis/reporting/periodic_report.py) [S6]
- [x] T129 Thêm trạng thái học, việc chờ duyệt và safe mode vào dữ liệu báo cáo ngày (src/stock_analysis/reporting/daily_report.py) [S6]
- [x] T130 Hiện các mục trên trong bản Markdown; file này không có trong danh sách của plan nhưng cần để nội dung ra tới người đọc (src/stock_analysis/reporting/templates/daily.md.j2) [S6]
- [x] T131 Hiện các mục trên trong bản HTML, cùng lý do với T130 (src/stock_analysis/reporting/templates/daily.html.j2) [S6]
- [x] T132 Đọc dữ liệu và ghi báo cáo `weekly`, `review`; cấp dữ liệu mới cho báo cáo ngày (src/stock_analysis/pipeline/report.py) [S6]
- [x] T133 Thêm hai loại `weekly`, `review` vào `sa report --type` (src/stock_analysis/cli/commands/report.py) [S6]
- [x] T134 Dựng danh sách chờ duyệt và `safe_mode` thật cho trang và API (src/stock_analysis/web/views.py) [S6]
- [x] T135 Thêm safe mode vào dải cảnh báo; hiện bằng cơ chế cảnh báo có sẵn, nếu phải sửa `web/templates/banner.html.j2` thì ghi vào `implement-report.md` ở T138 (src/stock_analysis/web/banner.py) [S6]
- [x] T136 Hiện từng bản chờ kèm lệnh duyệt để chép (src/stock_analysis/web/templates/approvals.html.j2) [S6]
- [x] T137 Kiểm lát F, chạy thêm `test_locales.py`, `test_web_i18n.py`, `test_disclaimer.py`, `test_exporters.py`, `test_report_step.py`, `test_cli_explain.py`, `test_analyze_explanations.py` (không sửa file) [S6]

---

## Phase 8 (lát G): Tài liệu và nghiệm thu

- [x] T138 Viết báo cáo đợt US6: kết quả từng lát, các lệch so với plan, số đo thời gian, bảng tiêu chí chấp nhận 1–11 kèm test tương ứng, phần chưa nghiệm thu được (tiêu chí 10 trên dashboard thật, SC-004). **Chép sang các mục “Cần người duyệt” của US5 còn mở** trước khi thay nội dung cũ (specs/002-daily-evaluation-dashboard/implement-report.md) [S6]
- [x] T139 Đối chiếu công thức, khung JSON, mã thoát với code thật và sửa chỗ lệch (specs/002-daily-evaluation-dashboard/contracts/learning.md) [S6]
- [x] T140 Đối chiếu quy tắc drift, safe mode, mã thoát với code thật và sửa chỗ lệch (specs/002-daily-evaluation-dashboard/contracts/monitoring.md) [S6]
- [x] T141 Cập nhật trang chờ duyệt, dải cảnh báo và payload `safe_mode` (specs/002-daily-evaluation-dashboard/contracts/dashboard.md) [S6]
- [x] T142 Cập nhật bước `learn`, các loại cảnh báo mới và quy tắc chạy bù (specs/002-daily-evaluation-dashboard/contracts/operations.md) [S6]
- [x] T143 Thêm năm bảng mới, vòng đời trạng thái học và `metrics.learning` (specs/002-daily-evaluation-dashboard/data-model.md) [S6]
- [x] T144 Cập nhật ba trường của `Forecast` và các loại cảnh báo (specs/001-trend-forecast-poc/data-model.md) [S6]
- [x] T145 Thêm kịch bản: tái học, duyệt, xem dự báo kế tiếp, khôi phục, thoát safe mode (specs/002-daily-evaluation-dashboard/quickstart.md) [S6]
- [x] T146 Thêm hướng dẫn vận hành: sao lưu trước khi nâng schema lên 11, hiệu chỉnh ngưỡng drift, cách bật tự học vào ngày nghỉ (bật làm đổi `model_spec_version` một lần), chạy `sa refit --dry-run` trước để tạo bộ đệm, duyệt, khôi phục, thoát safe mode, cách tính số phiên của SC-004 (docs/operations.md) [S6]
- [x] T147 Ghi thay đổi của đợt; nêu rõ tự học mặc định tắt và schema lên 11 (CHANGELOG.md) [S6]
- [x] T148 Chạy ruff, mypy và lần lượt `uv run pytest tests/unit`, `tests/contract`, `tests/lookahead`, `tests/golden`, `tests/integration`; xác nhận `tests/golden/expected.json` và `uv.lock` không đổi (không sửa file) [S6]
- [x] T149 Ghi kết quả cuối cùng của T148 và danh sách việc chủ dự án cần làm (specs/002-daily-evaluation-dashboard/implement-report.md) [S6]

---

## Phụ thuộc giữa các lát

| Lát | Cần xong trước | Ghi chú |
|---|---|---|
| Phase 1 (hợp đồng) | — | Khung JSON và bảng của lát A dựa vào đây |
| A | Phase 1 | Migration (A1) phải xanh trước khi làm A2 |
| B | A | Dùng `LearnedState` và cấu hình `learning` |
| C | B | Gọi hàm tái học của lát B |
| D | B, C | T072 so hai đường backtest và vận hành |
| E | A, D | Safe mode chặn `auto_apply` của bước `learn` |
| F | D, E | Hiển thị bản chờ và safe mode |
| G | Tất cả | |

## Tiêu chí chấp nhận của US6 nằm ở task nào

| Tiêu chí | Task test |
|---|---|
| 1. Đạt rào chắn thì chờ duyệt, chưa dùng | T070 |
| 2. Duyệt xong thì dự báo sau dùng | T077 |
| 3. Ứng viên kém thì bị từ chối | T048, T071 |
| 4. Khôi phục | T078 |
| 5. Nguồn sửa giá quá khứ | T093, T094 |
| 6. Không tự thoát safe mode | T099 |
| 7. Drift đơn lẻ không bật safe mode | T097 |
| 8. Không phương pháp nào hơn mốc | T045 |
| 9. Chưa đủ mẫu | T045, T046 |
| 10. Bản chờ bị bỏ quên | T071, T073, T119, T120 |
| 11. Dùng nhãn còn khóa | T042, T049 |

## Trạng thái ngày 2026-12-25

**Mọi task đã xong.** T148 được đóng sau khi sửa `tests/unit/test_blocked_status_models.py`: test cũ ghim 8 loại cảnh báo, nay kiểm đúng 13 loại. File này không có trong danh sách file của `plan.md`. Kết quả kiểm và cách đối chiếu `expected.json`, `uv.lock` nằm ở [implement-report.md](./implement-report.md).
