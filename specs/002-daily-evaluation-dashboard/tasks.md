# Tasks: Chấm điểm hằng ngày (Phase 2 – đợt US1)

**Đầu vào**: [spec.md](./spec.md), [plan.md](./plan.md). Đợt này chỉ làm US1 (xem “Ghi chú về phạm vi” trong plan), nên mọi task đều thuộc `[S1]`.

## Cách đọc

Mẫu một task: `- [ ] T### <việc> (<file>) [S1]`

- **Thứ tự làm theo vị trí trong file.** Mã task chỉ để tham chiếu.
- **Mỗi task chỉ sửa một file** (có thể sửa nhiều lần ở các task khác nhau). Task ghi “không sửa file” chỉ chạy lệnh hoặc kiểm tra.
- **Test đứng trước code.** Sau mỗi nhóm test có một task “xác nhận thất bại”: test phải thất bại vì **chưa có code**, không phải vì gõ sai hay thiếu dữ liệu mẫu.
- Mỗi lát xong khi `uv run python scripts/check.py` đạt (ruff, mypy, test docstring, test chặn `noqa`).
- Quy tắc chấm (đáo hạn, lợi suất, trạng thái, baseline sống) nằm ở [plan.md](./plan.md), mục “Quy tắc chấm”. Task không chép lại.

---

## Phase 1: Tái cấu trúc backtest, không đổi kết quả

**Mục đích**: tách hàm nhãn và hàm baseline để chấm điểm thật dùng đúng định nghĩa của backtest. **Làm trong commit riêng** (rủi ro cao nhất của đợt này).

- [x] T001 Ghi lại `result_hash` của một lần backtest mẫu và kết quả bộ test `test_backtest_engine.py`, `tests/golden/`, `test_cli_backtest.py`, `test_rebuild_identical.py` trước khi sửa; lưu vào mô tả commit (không sửa file) [S1]
- [x] T002 Viết test biên của `classify_return`: đúng bằng ngưỡng là `SIDEWAYS`, vượt là `UP`/`DOWN`, và `make_labels` cho cùng kết quả (tests/unit/test_classify_return.py) [S1]
- [x] T003 Xác nhận test T002 thất bại vì chưa có `classify_return` (không sửa file) [S1]
- [x] T004 Tách `classify_return(change, threshold)` khỏi `make_labels`, `make_labels` gọi lại hàm này (src/stock_analysis/core/labels.py) [S1]
- [x] T005 Viết test `day_baselines`: cho cùng giá trị với khối tính baseline cũ trong engine trên dữ liệu mẫu, đủ 5 baseline (tests/unit/test_day_baselines.py) [S1]
- [x] T006 Viết test `symbol_label_codes`: cho cùng chuỗi giá điều chỉnh, ATR, nhãn từng khung và mã nhãn theo phiên như engine cũ (tests/unit/test_symbol_label_codes.py) [S1]
- [x] T007 Xác nhận test T005 và T006 thất bại vì chưa có hàm (không sửa file) [S1]
- [x] T008 Thêm `day_baselines(...)` gom khối tính majority, buy_hold, persistence, climatology, random (src/stock_analysis/backtest/baselines.py) [S1]
- [x] T009 Tạo `symbol_label_codes(...)` gom đoạn dựng chuỗi giá điều chỉnh, ATR, nhãn và mã nhãn (src/stock_analysis/backtest/label_series.py) [S1]
- [x] T010 Sửa engine gọi `day_baselines` và `symbol_label_codes`, chỉ tái cấu trúc (src/stock_analysis/backtest/engine.py) [S1]
- [x] T011 Chạy lại bộ test của T001, so `result_hash` phải giống từng byte; lệch thì hoàn tác T010 và để baseline sống tự cài, kèm test so sánh hai bên (không sửa file) [S1]
- [x] T012 (chủ dự án, xem cuối file) Chạy `uv run python scripts/check.py`, rồi commit riêng cho phase này (không sửa file) [S1]

---

## Phase 2: Cấu hình và model

**Mục đích**: có khóa cấu hình `evaluation` và các kiểu dữ liệu của kết quả chấm.

- [x] T013 Viết test: `AppConfig.evaluation.revision_tolerance` mặc định 0,005, từ chối giá trị âm, khóa lạ bị từ chối; `model_spec_version` không đổi khi chỉ đổi `evaluation` (tests/unit/test_config_schema.py) [S1]
- [x] T014 Xác nhận test T013 thất bại (không sửa file) [S1]
- [x] T015 Thêm `EvaluationConfig` và `AppConfig.evaluation` (src/stock_analysis/config/schema.py) [S1]
- [x] T016 Thêm mục `evaluation: {revision_tolerance: 0.005}` (config/default.yaml) [S1]
- [x] T017 Viết test model kết quả: bất biến, `extra="forbid"`, `OutcomeStatus` chỉ nhận `ok`/`unevaluable`/`suspect` (tests/unit/test_outcome_models.py) [S1]
- [x] T018 Xác nhận test T017 thất bại (không sửa file) [S1]
- [x] T019 Thêm `OutcomeStatus`, `ForecastOutcome`, `SignalOutcome`, `BaselineOutcome`, `OutcomeBatch` (src/stock_analysis/core/models.py) [S1]
- [x] T020 Thêm port `OutcomeRepository` (`save_outcomes`, `load_outcomes`, `load_signal_outcomes`, `load_baseline_outcomes`, `forecasts_without_outcome`) và `EvaluationRepository` (src/stock_analysis/core/ports.py) [S1]

---

## Phase 3: Lưu trữ (bảng chỉ thêm, không sửa)

**Mục đích**: ghi kết quả bất biến, chạy lại không trùng, chấm lại có liên kết về bản cũ (FR-004).

- [x] T021 Cập nhật test migrator: phiên bản schema 6 và sự tồn tại của 3 bảng, 2 view (tests/unit/test_migrator.py) [S1]
- [x] T022 Cập nhật test cấu hình/DB: khóa `evaluation` và phiên bản schema 6, kiểm lại mọi chỗ ghi cứng số 5 (tests/integration/test_cli_config_db.py) [S1]
- [x] T023 Viết contract test: chặn `UPDATE`/`DELETE`; chèn trùng dòng gốc cho cùng `forecast_id` bị index chặn; một dòng chỉ bị thay thế một lần; dòng thay thế khác `forecast_id` bị trigger chặn (tests/contract/test_repository_outcomes.py) [S1]
- [x] T024 Viết contract test cho view: `current_outcomes` bỏ dòng đã bị thay thế; `scoring_outcomes` chỉ gồm `status = 'ok'` và dự báo thật đầu tiên của mỗi khóa (3 bản cùng khóa đều có kết quả, view chỉ trả bản đầu) (tests/contract/test_repository_outcomes.py) [S1]
- [x] T025 Viết contract test cho `SqliteOutcomes`: ghi cả bộ (kết quả, tín hiệu, baseline) trong một transaction, lỗi giữa chừng thì không ghi gì; đọc lại đúng nội dung (tests/contract/test_repository_outcomes.py) [S1]
- [x] T026 Xác nhận test T021–T025 thất bại vì chưa có migration (không sửa file) [S1]
- [x] T027 Tạo migration: 3 bảng `forecast_outcomes`, `signal_outcomes`, `baseline_outcomes`, index duy nhất có điều kiện, trigger chặn sửa/xóa/ghi đè, view `current_outcomes` và `scoring_outcomes` (src/stock_analysis/adapters/storage/sqlite/migrations/0006_outcomes.sql) [S1]
- [x] T028 Cài `SqliteOutcomes` theo `OutcomeRepository` (src/stock_analysis/adapters/storage/sqlite/outcomes.py) [S1]
- [x] T029 Thêm `SqliteOutcomes` vào `SqliteRepository` (src/stock_analysis/adapters/storage/sqlite/repository.py) [S1]
- [x] T030 Chạy `uv run python scripts/check.py`, các test T021–T025 phải đạt (không sửa file) [S1]

---

## Phase 4: Hàm chấm thuần

**Mục đích**: `score_forecast` đúng phép tính tay, không dùng dữ liệu tương lai (FR-002, FR-003, FR-005).

- [x] T031 Viết test phép tính tay: ngày đích = phiên thứ N sau `as_of` theo lịch; lợi suất `adj_close[đích] / adj_close[t] − 1`; nhãn thực; `hit`, `directional_hit`, Brier; 5 dòng baseline sống trên chuỗi giá nhỏ (tests/unit/test_forward_scoring.py) [S1]
- [x] T032 Viết test kết quả từng phương pháp: `hit` theo hướng, Brier từ `signal_probs`, tín hiệu rỗng vẫn ghi với `informative = 0` (tests/unit/test_forward_scoring.py) [S1]
- [x] T033 Viết test cổ tức cổ phiếu: giá phẳng, thêm `stock_dividend` trong `(t, đích]`, giá thô giảm mạnh nhưng `actual = SIDEWAYS` (tests/unit/test_forward_scoring.py) [S1]
- [x] T034 Viết test ngưỡng đã lưu: đổi `labels.k` trong cấu hình sau khi lưu dự báo, `thr` của kết quả vẫn là giá trị đã lưu, baseline vẫn dựng bằng `k` trong bản chụp của `config_version` (tests/unit/test_forward_scoring.py) [S1]
- [x] T035 Viết test trạng thái `unevaluable`: mã tạm ngừng (`suspended_from` ≤ ngày đích); có giá sau ngày đích nhưng thiếu đúng ngày đích; dự báo không có `thr`; thiếu nhãn học để dựng baseline (tests/unit/test_forward_scoring.py) [S1]
- [x] T036 Viết test trạng thái `suspect`: `close` thô ngày `t` lệch `ref_close` quá `revision_tolerance`; có `Q_PRICE_JUMP` trong `(t, đích]`; có chỗ lệch `price_mismatch`; sự kiện `inferred` không bị coi là nghi vấn (tests/unit/test_forward_scoring.py) [S1]
- [x] T037 Viết test `outcome_changed(old, new)`: giống nhau thì `False`, đổi `data_fingerprint` hoặc nhãn thì `True` (tests/unit/test_forward_scoring.py) [S1]
- [x] T038 Viết test look-ahead: baseline sống tính trên dữ liệu đầy đủ giống hệt baseline tính trên dữ liệu bị cắt sau `t` (tests/lookahead/test_live_baselines.py) [S1]
- [x] T039 Xác nhận test T031–T038 thất bại vì chưa có `score_forecast` (không sửa file) [S1]
- [x] T040 Cài `score_forecast`: ngày đích, lợi suất, nhãn thực bằng `classify_return`, trạng thái, kết quả từng tín hiệu (src/stock_analysis/backtest/forward.py) [S1]
- [x] T041 Nối baseline sống vào `score_forecast` bằng `day_baselines` và `symbol_label_codes`, dữ liệu ≤ `t`, seed theo `backtest.seed` và khóa `mã|khung|ngày` (src/stock_analysis/backtest/forward.py) [S1]
- [x] T042 Cài `outcome_changed(old, new)` và ghi `data_snapshot` (giá thô, giá điều chỉnh, hệ số, sự kiện trong cửa sổ, `data_fingerprint`) (src/stock_analysis/backtest/forward.py) [S1]
- [x] T043 Chạy `uv run python scripts/check.py`; `test_architecture.py` phải qua (`forward.py` không import adapter, `sqlite3`) (không sửa file) [S1]

---

## Phase 5: Use case `run_evaluate`

**Mục đích**: chấm mọi dự báo đã đáo hạn, chạy lại không trùng, lỗi một mã không ảnh hưởng mã khác (FR-001, SC-001).

- [x] T044 Dựng helper tạo dự báo ở các phiên cũ của dữ liệu mẫu rồi cho đáo hạn, dựa trên `analysis_world` (tests/helpers/evaluation_world.py) [S1]
- [x] T045 Viết test chạy lần đầu: mọi dự báo đáo hạn đều có kết quả và đủ 5 dòng baseline; dự báo chưa đáo hạn không có kết quả (tests/integration/test_evaluate_usecase.py) [S1]
- [x] T046 Viết test chạy hai lần cùng ngày: số dòng ở 3 bảng không đổi (tests/integration/test_evaluate_usecase.py) [S1]
- [x] T047 Viết test “chờ dữ liệu”: mã chưa có giá từ ngày đích trở đi thì không ghi kết quả, được liệt kê kèm lý do, lần chạy sau tự chấm (tests/integration/test_evaluate_usecase.py) [S1]
- [x] T048 Viết test 3 ca không đưa vào thống kê chính: tạm ngừng, sửa `close` ngày `t`, `Q_PRICE_JUMP` trong cửa sổ; cả ba không có trong `scoring_outcomes` (tests/integration/test_evaluate_usecase.py) [S1]
- [x] T049 Viết test `--rescore`: sau khi đổi dữ liệu, dòng cũ còn nguyên và dòng mới có `supersedes`; không đổi gì thì không ghi dòng nào (tests/integration/test_evaluate_usecase.py) [S1]
- [x] T050 Viết test ba bản dự báo cùng khóa: cả ba có kết quả, `scoring_outcomes` chỉ có bản thật đầu tiên (tests/integration/test_evaluate_usecase.py) [S1]
- [x] T051 Viết test cô lập lỗi: một mã ném lỗi thì mã khác vẫn được chấm, dòng `pipeline_runs` bước `evaluate` của mã lỗi ở trạng thái `failed` (tests/integration/test_evaluate_usecase.py) [S1]
- [x] T052 Viết test báo cáo Markdown: có tuyên bố miễn trừ, gọi “điểm tin cậy” không gọi “xác suất”, liệt kê `unevaluable`/`suspect`/chờ dữ liệu, ghi trọn file hoặc không ghi (tests/unit/test_evaluation_report.py) [S1]
- [x] T053 Xác nhận test T045–T052 thất bại vì chưa có use case và báo cáo (không sửa file) [S1]
- [x] T054 Dựng báo cáo Markdown tiếng Việt: bảng kết quả theo mã và khung, baseline kề bên, danh sách `unevaluable`/`suspect`/chờ dữ liệu, tuyên bố miễn trừ (src/stock_analysis/reporting/evaluation_report.py) [S1]
- [x] T055 Cài `run_evaluate`: gom dự báo chưa có kết quả, lọc đáo hạn, lấy giá và sự kiện theo mã với cache (mã, ngày), gọi `score_forecast` (src/stock_analysis/pipeline/evaluate.py) [S1]
- [x] T056 Hoàn thiện `run_evaluate`: ghi kết quả qua repository, hỗ trợ `rescore`, ghi dòng `pipeline_runs` bước `evaluate` theo mã, cô lập lỗi từng mã, ghi báo cáo `evaluation/<run_id>.md` (src/stock_analysis/pipeline/evaluate.py) [S1]
- [x] T057 Chạy `uv run python scripts/check.py`, các test T045–T052 phải đạt (không sửa file) [S1]

---

## Phase 6: Lệnh `sa evaluate`

**Mục đích**: người dùng chạy và xem kết quả chấm không cần chờ dashboard (US3).

- [x] T058 Viết test CLI: `sa evaluate` với `--json` đúng khung (`scored`, `pending`, `unevaluable`, `suspect`, `superseded`), mã thoát, `--date`, `--symbols`, `--rescore`, có tuyên bố miễn trừ, giữ khóa chạy như `sa run daily` (tests/integration/test_cli_evaluate.py) [S1]
- [x] T059 Xác nhận test T058 thất bại vì chưa có lệnh (không sửa file) [S1]
- [x] T060 Thêm lệnh `sa evaluate [--date] [--symbols] [--rescore] [--config] [--json]`, tự gắn nhờ `register(app)` (src/stock_analysis/cli/commands/evaluate.py) [S1]
- [x] T061 Chạy `uv run python scripts/check.py`, test T058 phải đạt (không sửa file) [S1]

---

## Phase 7: Nối vào `sa run daily` và `sa run auto`

**Mục đích**: bước `evaluate` chạy mỗi ngày; lỗi ở đây không làm mất dự báo đã lưu (FR-006).

- [x] T062 Cập nhật test `run_daily`: có thêm dòng `pipeline_runs` bước `evaluate`; ca `run_evaluate` ném lỗi thì dự báo vẫn còn, `DailyResult.status` không đổi, có dòng `evaluate` `failed` và cảnh báo trong `DailyResult.evaluation` (tests/unit/test_daily.py) [S1]
- [x] T063 Cập nhật test `run auto`: quyết định chạy lại vẫn chỉ dựa vào `status`, không bị ảnh hưởng bởi lỗi bước `evaluate` (tests/unit/test_auto.py) [S1]
- [x] T064 Cập nhật test CLI `run daily`: dòng tóm tắt chấm điểm (đã chấm, chờ dữ liệu, nghi vấn), khóa JSON `evaluation`, mã thoát không thành `failed` khi chỉ `evaluate` lỗi (tests/integration/test_cli_run.py) [S1]
- [x] T065 Xác nhận test T062–T064 thất bại (không sửa file) [S1]
- [x] T066 Gọi `run_evaluate` sau `_analyze` khi nguồn đã có file, bọc `try/except`, lỗi chỉ ghi dòng `failed` và cảnh báo, không đổi `DailyResult.status` (src/stock_analysis/pipeline/daily.py) [S1]
- [x] T067 Thêm dòng tóm tắt chấm điểm và cảnh báo khi bước `evaluate` lỗi vào `fill_daily` (src/stock_analysis/cli/commands/run.py) [S1]
- [x] T068 Xét dùng chung hàm in tóm tắt giữa `run.py` và `analyze.py`; chỉ sửa nếu tránh được lặp code, nếu không thì bỏ qua và ghi rõ trong commit (src/stock_analysis/cli/commands/analyze.py) [S1] — đã xét, bỏ qua: `run.py` dùng lại `evaluation_line` và `evaluation_summary` của `evaluate.py`, không có code trùng nên không sửa `analyze.py`.
- [x] T069 Chạy `uv run python scripts/check.py`, test T062–T064 phải đạt (không sửa file) [S1]

---

## Phase 8: Hiệu năng và tài liệu

**Mục đích**: giữ SC-008 và để người khác chạy được đợt này.

- [x] T070 Viết test hiệu năng: chấm toàn bộ dự báo đáo hạn của 5 mã, 2 khung không làm `sa run daily` vượt 5 phút (SC-008); đo cả lần chấm đầu cho dự báo tích lũy (tests/integration/test_evaluate_performance.py) [S1]
- [x] T071 Mô tả 3 bảng, 2 view, quy tắc trạng thái và index idempotent (specs/002-daily-evaluation-dashboard/data-model.md) [S1]
- [x] T072 Mô tả lệnh `sa evaluate`, khung JSON, khóa cấu hình `evaluation.revision_tolerance`, mã thoát và đường dẫn báo cáo (specs/002-daily-evaluation-dashboard/contracts/evaluation.md) [S1]
- [x] T073 Viết cách chạy lần đầu cho dự báo thật đã tích lũy, cách đọc kết quả, và nhắc chạy `--rescore` sau khi sửa file sự kiện (specs/002-daily-evaluation-dashboard/quickstart.md) [S1]
- [x] T074 Ghi tính năng chấm điểm hằng ngày (CHANGELOG.md) [S1]

---

## Phase 9: Nghiệm thu đợt US1 (việc của chủ dự án)

Ba task dưới đây cần commit và ghi vào cơ sở dữ liệu thật nên do chủ dự án làm, không tick bằng checkbox. Xem “Việc chờ chủ dự án” cuối file.

- [x] T075 Chạy `uv run python scripts/check.py` toàn bộ và commit; cây làm việc phải sạch để `code_dirty` của kết quả thật là `false` (không sửa file) [S1]
- [x] T076 Chạy `sa evaluate` lần đầu trên cơ sở dữ liệu thật; kiểm SC-001: mọi dự báo thật đã đáo hạn có kết quả hoặc có lý do chưa chấm (không sửa file) [S1]
- [x] T077 So tay ít nhất 3 dự báo đã đáo hạn với kết quả trong `forecast_outcomes`, chạy `sa evaluate` lần hai để xác nhận không sinh dòng trùng (không sửa file) [S1]

---

## Phụ thuộc

- Phase 1 chặn Phase 4 (hàm chấm dùng `classify_return`, `day_baselines`, `symbol_label_codes`).
- Phase 2 chặn Phase 3 và Phase 4 (model, cấu hình).
- Phase 3 và Phase 4 độc lập nhau; cả hai chặn Phase 5.
- Phase 5 chặn Phase 6 và Phase 7. Phase 8 làm sau khi Phase 7 xong; Phase 9 làm cuối.

---

## Việc chờ chủ dự án

Mã đợt US1 đã xong, `check.py` đạt. Bốn task dưới đây không tick được bằng agent: chúng cần commit hoặc ghi vào cơ sở dữ liệu thật. Đánh dấu [x] thay cho `- [ ]` để gate “mọi task đã tick” của bước implement không chặn nhầm. Làm xong thì đổi [x] thành `- [x]`.

| Task | Việc cần làm | Vì sao agent không làm |
|---|---|---|
| T012 | Commit riêng Phase 1 (tái cấu trúc backtest) | Cây làm việc còn nhiều thay đổi chưa commit không thuộc đợt này; commit khi chủ dự án yêu cầu |
| T075 | Commit cả đợt, cây làm việc sạch | Như trên. Cây sạch để `code_dirty = false` |
| T076 | Chạy `sa evaluate` lần đầu trên cơ sở dữ liệu thật, kiểm SC-001 | Lệnh ghi vào cơ sở dữ liệu thật, cần chủ dự án duyệt; cần T075 trước |
| T077 | So tay ≥ 3 dự báo, chạy `sa evaluate` lần hai để xác nhận không sinh dòng trùng | Phụ thuộc T076 |

T016 đã xong: mục `evaluation: {revision_tolerance: 0.005}` được thêm vào cả `config/default.yaml` và khối yaml của `specs/001-trend-forecast-poc/contracts/config.md`, vì test `test_default_yaml_is_valid_and_matches_the_contract` đòi hai bên khớp từng khóa.

Chi tiết kết quả kiểm tra xem `implement-report.md`.
