# Kế hoạch: Chấm điểm hằng ngày, dashboard và mở rộng kiểm định (Phase 2)

**Spec**: [spec.md](spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md) (F7.09, F9.01) · **Mô hình dữ liệu phase 1**: [data-model.md](../001-trend-forecast-poc/data-model.md)

## Ghi chú về phạm vi và spec

**Phạm vi plan này: chỉ User Story 1 (US1).** Spec (mục “Giả định – Cổng h5”) và `requirements.md` mục 11 quy định: khi backtest h5 kết luận “chưa đủ dữ liệu”, chỉ làm phần chấm điểm. Các báo cáo hiện tại đều kết luận như vậy. US2–US6 chưa có thiết kế ở đây. Khi cổng mở (h5 “tốt hơn”) hoặc chủ dự án sửa mục 11, lập plan riêng cho từng đợt theo thứ tự US2 → US6.

**Spec không mâu thuẫn, nhưng có 2 chỗ chưa rõ.** Plan chọn cách xử lý sau; chủ dự án đổi ý thì sửa plan, không cần sửa spec:

| # | Chỗ chưa rõ | Cách plan xử lý |
|---|---|---|
| 1 | Mục “Giả định – Đợt phát hành đầu tiên” nói kết quả chấm điểm xem được qua “báo cáo hằng ngày hiện có”. Thực tế **chưa có** báo cáo hằng ngày: F8.02 thuộc US3, và `sa report` hiện chỉ in báo cáo backtest. | Đợt này tự có đường xem riêng, không chờ US3: lệnh `sa evaluate`, phần tóm tắt trong kết quả `sa run daily`, và file Markdown `evaluation/<run_id>.md` cạnh các báo cáo `quality`, `adjustment`. Báo cáo hằng ngày song ngữ vẫn là việc của US3. |
| 2 | FR-001 nói chấm “mọi dự báo”, FR-003 nói chỉ dự báo thật **đầu tiên** vào thống kê chính. | Chấm **tất cả** dự báo đã đáo hạn. Việc có vào thống kê chính hay không do view `scoring_outcomes` quyết định, dựa trên view `scoring_forecasts` đã có từ phase 1. |

**Không làm trong đợt này** (thuộc US3 trở đi): scorecard, cửa sổ 60/120/250 phiên, khoảng tin cậy, dải kỳ vọng (FR-019, F11.01); chỉ báo drift và safe mode; báo cáo song ngữ; dashboard và API.

## Cách tiếp cận

Thêm bước `evaluate` vào cuối `sa run daily` và một lệnh `sa evaluate` chạy riêng. Mỗi lần chạy tìm mọi dự báo đã đủ N phiên mà chưa có kết quả, rồi tính lợi suất thực, nhãn thực (theo ngưỡng đã lưu cùng dự báo), kết quả từng phương pháp và kết quả 5 baseline cho cùng mã, cùng ngày. Kết quả ghi vào 3 bảng mới chỉ thêm, không sửa (cùng kiểu với `forecasts`); chấm lại tạo dòng mới trỏ về dòng cũ. Phần tính toán là hàm thuần trong `backtest/forward.py`; phần đọc ghi nằm ở `pipeline/evaluate.py`. **Lý do chọn:** (1) tái dùng đúng hàm nhãn và hàm baseline của backtest, nên số liệu thật và số liệu backtest cùng một định nghĩa, và sau này so sánh được; (2) giữ đúng kiến trúc hiện có (lõi thuần, adapter bao ngoài, kiểm tra bởi `tests/unit/test_architecture.py`); (3) bước `evaluate` chạy sau khi dự báo đã lưu, nên lỗi ở đây không làm mất dự báo thật. Thứ tự làm: tách hàm dùng chung khỏi engine backtest (không đổi kết quả) → model và bảng → hàm chấm thuần → use case và CLI → nối vào `run daily` → tài liệu.

**Quy tắc chấm** (chốt để tasks không phải đoán):

- **Đáo hạn**: ngày đích = phiên thứ `N` sau `as_of` theo lịch giao dịch, với `N = forecast.label_rule.horizon_sessions` (giá trị đã lưu, không đọc lại cấu hình). Chấm khi ngày đích ≤ ngày dữ liệu mới nhất.
- **Lợi suất**: `adj_close[đích] / adj_close[t] − 1`. Cả hai giá lấy từ `adjust_series(bars, actions, as_of=ngày đích)`, tức cùng một bộ sự kiện đã biết, nên cổ tức cổ phiếu trong khoảng `(t, đích]` không tạo nhãn “giảm” giả.
- **Nhãn thực**: so lợi suất với `±label_rule.thr` đã lưu. Dùng chung hàm `classify_return` với `make_labels`, không viết lại quy tắc so sánh.
- **Trạng thái kết quả**:

| Trạng thái | Khi nào | Vào thống kê chính |
|---|---|---|
| `ok` | Có đủ giá, không nghi vấn | Có (nếu là dự báo thật đầu tiên) |
| `unevaluable` | Mã tạm ngừng (`suspended_from` ≤ ngày đích); mã có giá sau ngày đích nhưng thiếu giá đúng ngày đích; dự báo không có `thr`; không dựng được baseline vì thiếu nhãn học | Không |
| `suspect` | `close` thô ngày `t` hiện tại lệch `ref_close` quá `evaluation.revision_tolerance` (nguồn đã sửa dữ liệu quá khứ); hoặc trong `(t, đích]` có `Q_PRICE_JUMP` ở lần `quality` gần nhất, hoặc chỗ lệch `price_mismatch` (nghi thiếu sự kiện) | Không |

- **Chưa có giá**: mã chưa có giá nào từ ngày đích trở đi (chưa nạp, hoặc nạp lỗi) thì **chưa chấm**, không ghi kết quả; lần chạy sau tự chấm. Danh sách “chờ dữ liệu” kèm lý do nằm trong kết quả lệnh, để mọi dự báo đáo hạn đều có kết quả hoặc có lý do chưa chấm (SC-001). Sự kiện suy ra (`inferred`) không bị coi là nghi vấn, theo FR-303.
- **Baseline sống**: tính lại tại `t` chỉ từ dữ liệu ≤ `t`, bằng đúng quy trình của engine backtest: chuỗi giá điều chỉnh bằng sự kiện có `ex_date` ≤ `t`, nhãn học theo `LabelsConfig` lấy từ bản chụp cấu hình của `forecast.config_version` (để đổi `labels.k` về sau không đổi baseline cũ), mốc học và khoảng cách an toàn (`embargo`) theo `backtest.*`, seed theo `backtest.seed` và khóa `mã|khung|ngày`. Năm baseline: `random`, `majority`, `persistence`, `buy_hold`, `climatology`.
- **Chấm từng phương pháp**: với mỗi tín hiệu của dự báo, `hit` = hướng đúng nhãn thực (tăng ↔ `UP`, đi ngang ↔ `SIDEWAYS`, giảm ↔ `DOWN`), kèm Brier của vector `q_i` từ `signal_probs`. Tín hiệu rỗng (`is_empty`) vẫn ghi, đánh dấu `informative = 0` để thống kê sau này loại ra (F6.03).
- **Chấm lại** (`sa evaluate --rescore`): tính lại cho dự báo đã có kết quả; nếu nội dung giống kết quả hiện hành thì không ghi gì, nếu khác (dữ liệu hoặc sự kiện đã đổi) thì ghi dòng mới có `supersedes` trỏ về dòng cũ.

## File sẽ thêm／sửa

**Lõi và backtest** (thuần, không I/O)

- `src/stock_analysis/core/models.py` — sửa: thêm `OutcomeStatus`, `ForecastOutcome`, `SignalOutcome`, `BaselineOutcome`, `OutcomeBatch` (đều bất biến, `extra="forbid"` như các model khác).
- `src/stock_analysis/core/labels.py` — sửa: tách `classify_return(change, threshold)` từ `make_labels`; `make_labels` gọi lại hàm này. Kết quả không đổi.
- `src/stock_analysis/core/ports.py` — sửa: thêm `OutcomeRepository` (`save_outcomes`, `load_outcomes`, `load_signal_outcomes`, `load_baseline_outcomes`, `forecasts_without_outcome`) và `EvaluationRepository` gộp với `AnalysisRepository`.
- `src/stock_analysis/backtest/baselines.py` — sửa: thêm `day_baselines(...)`, gom khối tính 5 baseline đang nằm trong `engine._symbol_rows` (majority, buy_hold, persistence, climatology, random).
- `src/stock_analysis/backtest/label_series.py` — thêm: `symbol_label_codes(...)`, gom đoạn dựng chuỗi giá điều chỉnh, ATR, nhãn từng khung và mã số nhãn theo phiên đang nằm trong engine.
- `src/stock_analysis/backtest/engine.py` — sửa: gọi `day_baselines` và `symbol_label_codes`. **Chỉ tái cấu trúc**, kết quả backtest phải giữ nguyên từng byte (xem phần kiểm thử).
- `src/stock_analysis/backtest/forward.py` — thêm: `score_forecast(...)` (ngày đích, lợi suất, nhãn thực, trạng thái, kết quả từng tín hiệu, baseline sống) và `outcome_changed(old, new)` cho `--rescore`.
- `src/stock_analysis/config/schema.py` — sửa: thêm `EvaluationConfig` (`revision_tolerance`) và `AppConfig.evaluation`.
- `config/default.yaml` — sửa: thêm mục `evaluation: {revision_tolerance: 0.005}`. Mục này đổi `config_version`, không đổi `model_spec_version` (hàm `model_spec_version` chỉ chọn các mục ảnh hưởng dự báo).

**Adapter lưu trữ**

- `src/stock_analysis/adapters/storage/sqlite/migrations/0006_outcomes.sql` — thêm: 3 bảng, index, trigger chặn sửa/xóa/ghi đè, 2 view (xem phần dữ liệu).
- `src/stock_analysis/adapters/storage/sqlite/outcomes.py` — thêm: `SqliteOutcomes`, cài `OutcomeRepository`; ghi cả bộ (kết quả dự báo, tín hiệu, baseline) trong một transaction.
- `src/stock_analysis/adapters/storage/sqlite/repository.py` — sửa: thêm `SqliteOutcomes` vào `SqliteRepository`.

**Use case, báo cáo, CLI**

- `src/stock_analysis/pipeline/evaluate.py` — thêm: `run_evaluate(setup, *, repository, calendar, clock, reports_dir, data_day, symbols, rescore, trigger)`; gom dự báo chưa có kết quả, lọc đáo hạn, lấy giá và sự kiện theo mã (cache theo mã và ngày), gọi `score_forecast`, ghi kết quả, ghi dòng `pipeline_runs` bước `evaluate` theo mã, lỗi một mã không làm hỏng mã khác.
- `src/stock_analysis/pipeline/daily.py` — sửa: gọi `run_evaluate` sau `_analyze` khi nguồn đã có file. Bọc `try/except`: lỗi chỉ ghi dòng `evaluate` ở trạng thái `failed` và thêm cảnh báo vào `DailyResult.evaluation`, **không đổi** `DailyResult.status` (vì `status` đo việc có đủ dự báo hay chưa, và `sa run auto` dựa vào đó để quyết định chạy lại).
- `src/stock_analysis/reporting/evaluation_report.py` — thêm: dựng báo cáo Markdown (bảng kết quả theo mã và khung, baseline kề bên, danh sách `unevaluable`/`suspect`/chờ dữ liệu, tuyên bố miễn trừ). Chỉ tiếng Việt; song ngữ thuộc US3. Điểm tin cậy chưa hiệu chỉnh nên gọi là “điểm tin cậy”, không gọi là “xác suất”.
- `src/stock_analysis/cli/commands/evaluate.py` — thêm: `sa evaluate [--date] [--symbols] [--rescore] [--config] [--json]`. `--date` là ngày dữ liệu dùng để xét đáo hạn (mặc định: phiên gần nhất có giá). Giữ khóa chạy như `sa run daily`. Tự được gắn nhờ cơ chế `register(app)` hiện có.
- `src/stock_analysis/cli/commands/run.py` — sửa: `fill_daily` thêm dòng tóm tắt chấm điểm (đã chấm, chờ dữ liệu, nghi vấn) và cảnh báo khi bước `evaluate` lỗi.
- `src/stock_analysis/cli/commands/analyze.py` — sửa nếu cần: dùng chung hàm in tóm tắt; chỉ làm nếu tránh được lặp code.

**Test**

- `tests/unit/test_classify_return.py` — thêm: biên của `classify_return` (đúng bằng ngưỡng là `SIDEWAYS`, như `make_labels`).
- `tests/unit/test_day_baselines.py` — thêm: `day_baselines` cho cùng kết quả với giá trị engine cũ trên dữ liệu mẫu.
- `tests/unit/test_forward_scoring.py` — thêm: phép tính tay cho `score_forecast`, các trạng thái, cổ tức cổ phiếu, ngưỡng đã lưu, tín hiệu rỗng.
- `tests/lookahead/test_live_baselines.py` — thêm: cắt dữ liệu sau `t` không làm đổi baseline sống.
- `tests/contract/test_repository_outcomes.py` — thêm: chặn sửa/xóa/ghi đè, chuỗi `supersedes`, `scoring_outcomes`.
- `tests/helpers/evaluation_world.py` — thêm: dựng dự báo ở các phiên cũ của dữ liệu mẫu rồi cho đáo hạn (dựa trên `analysis_world`).
- `tests/integration/test_evaluate_usecase.py` — thêm: chạy `run_evaluate` end-to-end với các kịch bản của US1.
- `tests/integration/test_cli_evaluate.py` — thêm: `sa evaluate` với `--json`, mã thoát, tuyên bố miễn trừ.
- `tests/unit/test_daily.py`, `tests/unit/test_auto.py`, `tests/integration/test_cli_run.py` — sửa: nay có thêm dòng `pipeline_runs` bước `evaluate`; thêm ca “bước `evaluate` lỗi, dự báo vẫn còn”.
- `tests/unit/test_config_schema.py`, `tests/unit/test_migrator.py`, `tests/integration/test_cli_config_db.py` — sửa: khóa `evaluation` mới và phiên bản schema 6 (kiểm lại các chỗ đang ghi cứng số 5).

**Tài liệu** (tiếng Việt có dấu, theo `CLAUDE.md`)

- `specs/002-daily-evaluation-dashboard/data-model.md` — thêm: 3 bảng, 2 view, quy tắc trạng thái.
- `specs/002-daily-evaluation-dashboard/contracts/evaluation.md` — thêm: lệnh `sa evaluate`, khung JSON, khóa cấu hình `evaluation.revision_tolerance`, đường dẫn báo cáo.
- `specs/002-daily-evaluation-dashboard/quickstart.md` — thêm: cách chạy lần đầu cho dự báo thật đã tích lũy và cách đọc kết quả.
- `CHANGELOG.md` — sửa: ghi tính năng mới.

## Dữ liệu／giao diện thay đổi

**Migration `0006_outcomes.sql`** (cùng phong cách `0004_forecasts.sql`: trigger chặn `UPDATE`, `DELETE`, ghi đè):

| Bảng | Khóa | Cột chính |
|---|---|---|
| `forecast_outcomes` | `outcome_id` | `forecast_id` (→ `forecasts`), `status` (`ok`/`unevaluable`/`suspect`), `reason`, `target_date`, `period_return`, `thr` (bản sao ngưỡng đã lưu), `actual`, `hit`, `directional_hit` (trống khi dự báo là `SIDEWAYS`), `brier`, `supersedes` (→ `outcome_id` cũ), `data_snapshot` (JSON: giá thô và giá điều chỉnh ngày `t` và ngày đích, hệ số, danh sách sự kiện trong cửa sổ, `data_fingerprint` đến ngày đích, ngày dữ liệu mới nhất), `run_id`, `code_version`, `code_dirty`, `evaluated_at` |
| `signal_outcomes` | `(outcome_id, signal_id)` | `analyzer_id`, `direction`, `hit`, `directional_hit`, `brier`, `informative` |
| `baseline_outcomes` | `(outcome_id, baseline)` | `predicted_label` (trống với `random`), `p_up`, `p_side`, `p_down`, `hit`, `directional_hit`, `brier`. Baseline chỉ có nhãn ghi xác suất dạng 0/1; `random` ghi phần của từng lớp và `hit` là xác suất đoán trúng kỳ vọng, như engine backtest |

- **Idempotent** (chạy lại không sinh dòng trùng) nhờ hai index duy nhất có điều kiện: một dòng gốc cho mỗi `forecast_id` (`WHERE supersedes IS NULL`), và mỗi dòng bị thay thế tối đa một lần (`UNIQUE(supersedes) WHERE supersedes IS NOT NULL`). Trigger kiểm dòng thay thế cùng `forecast_id` với dòng cũ.
- **View `current_outcomes`**: dòng chưa bị thay thế. **View `scoring_outcomes`**: dòng hiện hành có `status = 'ok'` của dự báo thuộc `scoring_forecasts`. US3 sẽ đọc view này, nên thống kê chính không phải tự lọc lại.
- Không sửa bảng `forecasts`. Phân tách theo `model_spec_version` lấy qua `JOIN forecasts`, không lưu lại.

**Cấu hình**: thêm `evaluation.revision_tolerance` (mặc định 0,005 = 0,5%).

**CLI**: lệnh mới `sa evaluate` (xem trên); `sa run daily` và `sa run auto` có thêm bước `evaluate` và dòng tóm tắt. Khung JSON thêm khóa `evaluation` (`scored`, `pending`, `unevaluable`, `suspect`, `superseded`). Mã thoát: bước `evaluate` lỗi không đổi mã thoát của `run daily` về `failed`, chỉ thêm cảnh báo.

**Báo cáo**: `data/artifacts/reports/evaluation/<run_id>.md`, ghi trọn file hoặc không ghi.

**Hợp đồng ngoài**: không có API hay dashboard trong đợt này. Bảng và view mới là giao diện duy nhất cho US3.

## Cách kiểm thử

Test viết trước khi viết mã (constitution của dự án). Ánh xạ tiêu chí chấp nhận của US1:

| Tiêu chí | Cách kiểm |
|---|---|
| 1. Chấm lần đầu khớp phép tính tay, kèm baseline | `test_forward_scoring.py` (chuỗi giá nhỏ, tính tay lợi suất, nhãn, Brier, 5 baseline). `test_evaluate_usecase.py`: dựng dự báo ở các phiên cũ của dữ liệu mẫu, chạy `run_evaluate` một lần, kiểm mọi dự báo đáo hạn đều có kết quả và đủ 5 dòng baseline. |
| 2. Chạy lại không trùng | Chạy `run_evaluate` hai lần cùng ngày: số dòng không đổi. Contract test: chèn trùng bị index chặn. |
| 3. Cổ tức cổ phiếu | Fixture giá phẳng, thêm `stock_dividend` trong `(t, đích]`: giá thô giảm mạnh nhưng `actual = SIDEWAYS`. |
| 4. Đổi ngưỡng nhãn | Lưu dự báo, đổi `labels.k` trong cấu hình, chấm: `thr` của kết quả vẫn bằng ngưỡng đã lưu; baseline vẫn dựng bằng `k` trong bản chụp của `config_version`. |
| 5. Tạm ngừng, dữ liệu bị sửa | Ba ca: mã `suspended_from` ≤ ngày đích → `unevaluable`; sửa `close` ngày `t` lệch quá ngưỡng → `suspect`; có `Q_PRICE_JUMP` trong cửa sổ → `suspect`. Cả ba không có trong `scoring_outcomes`. |
| 6. Chấm lại | `--rescore` sau khi đổi dữ liệu: dòng cũ còn nguyên, dòng mới có `supersedes`. Rescore khi không có gì đổi: không ghi dòng nào. |

Kiểm thêm:

- **Không dùng dữ liệu tương lai (look-ahead)**: `tests/lookahead/test_live_baselines.py` so baseline tính trên dữ liệu đầy đủ với baseline tính trên dữ liệu bị cắt tại `t`; hai bên phải giống hệt (cùng kiểu với `test_analyzers.py`).
- **Tái cấu trúc engine không đổi kết quả**: chạy bộ test `tests/unit/test_backtest_engine.py`, `tests/golden/`, `tests/integration/test_cli_backtest.py` và `test_rebuild_identical.py` trước và sau khi sửa `engine.py`; so `result_hash` của một lần backtest mẫu. Làm bước này thành commit riêng.
- **Một dự báo thật đầu tiên mỗi khóa**: ba bản dự báo cùng khóa đều có kết quả, nhưng `scoring_outcomes` chỉ có bản thật đầu tiên.
- **Lỗi bước `evaluate` không mất dự báo**: giả lập `run_evaluate` ném lỗi trong `run_daily`: dự báo đã lưu, `DailyResult.status` không đổi, có dòng `evaluate` `failed`.
- **Kiến trúc**: `test_architecture.py` vẫn qua (`backtest/forward.py` không import adapter, `sqlite3`).
- **Hiệu năng**: chấm toàn bộ dự báo đáo hạn của 5 mã, 2 khung trên dữ liệu thật không làm `sa run daily` vượt 5 phút (SC-008).
- **Chất lượng mã**: `ruff`, `mypy`, test docstring và test chặn `noqa` có sẵn của dự án.

**Nghiệm thu đợt này**: SC-001 (100% dự báo thật đã đáo hạn có kết quả hoặc lý do chưa chấm). Với SC-002, đợt này chỉ bảo đảm bước chấm điểm chạy mỗi ngày; phép đếm 14 phiên liên tiếp làm khi nghiệm thu cả phase. Chạy lần đầu trên cơ sở dữ liệu thật rồi so tay ít nhất 3 dự báo đã đáo hạn.

## Rủi ro

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| Tái cấu trúc `engine.py` làm đổi kết quả backtest, phá tính tái lập của báo cáo đã có | Cao | Làm trong commit riêng, so `result_hash` trước và sau, chạy `tests/golden/`. Nếu lệch, hoàn tác và để hàm baseline sống tự cài, chấp nhận lặp code kèm test so sánh hai bên. |
| Baseline sống lệch định nghĩa với baseline backtest nên sau này so sánh sai | Cao | Cùng một hàm `day_baselines` và `symbol_label_codes` cho cả hai; test so sánh trên dữ liệu mẫu. |
| Nhầm “chưa có giá” với “không chấm được”, làm kết quả `unevaluable` oan hoặc bỏ sót | Trung bình | Chỉ ghi `unevaluable` khi mã có giá **sau** ngày đích mà thiếu đúng ngày đích, hoặc đã tạm ngừng. Còn lại là “chờ dữ liệu”, không ghi, và được liệt kê trong kết quả. |
| Ngưỡng `revision_tolerance` quá chặt làm nhiều kết quả thành `suspect`, quá lỏng thì bỏ sót dữ liệu bị sửa | Trung bình | Đặt trong cấu hình; báo cáo luôn nêu số kết quả `suspect` và lý do. Chỉnh sau khi xem dữ liệu thật; không đổi `model_spec_version`. |
| Sự kiện doanh nghiệp nhập muộn: kết quả đã ghi dùng bộ sự kiện cũ | Trung bình | Kết quả lưu `data_snapshot` gồm dấu vân tay; `--rescore` ghi bản thay thế khi khác. Chưa tự phát hiện (thuộc FR-036, US6), nên quickstart ghi rõ cần chạy `--rescore` sau khi sửa file sự kiện. |
| Dựng baseline mỗi ngày chậm (dựng lại nhãn toàn lịch sử theo từng `t`) | Thấp | Cache theo (mã, `t`, `config_version`); đo ở phần kiểm thử hiệu năng. Lần chấm đầu cho dự báo tích lũy từ phase 1 là lần nặng nhất. |
| Ngày đích vượt `valid_through` của lịch giao dịch gây `CalendarRangeError` | Thấp | Chỉ tính phiên đến ngày dữ liệu mới nhất (luôn nằm trong lịch); không gọi `add_sessions` quá ngày đó. |
| Chấm điểm chạy song song với `sa run daily` hoặc `sa run auto` | Thấp | `sa evaluate` giữ khóa chạy hiện có (`run_lock`). |
| Cây làm việc đang có nhiều thay đổi chưa commit, nên `code_version` của kết quả không truy được | Thấp | Kết quả lưu `code_version` và `code_dirty` như dự báo; commit trước khi chạy lần chấm đầu trên dữ liệu thật. |
| Mở rộng sang scorecard hoặc báo cáo song ngữ vì thấy tiện | Thấp | Ngoài phạm vi: để cho plan US3. View `scoring_outcomes` là điểm nối duy nhất. |
