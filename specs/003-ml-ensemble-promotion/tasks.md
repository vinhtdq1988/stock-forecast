# Tasks: Học máy, tổng hợp nâng cao và promotion mô hình (Phase 3)

**Đầu vào**: [spec.md](./spec.md), [plan.md](./plan.md). Tiêu chí gốc: [features.md](../../docs/features.md) mục 3.

Bản này thay hoàn toàn bản cũ, vốn viết theo cấu trúc code trước khi spec 002 xong. Bản cũ xem bằng `git show f63f4f0:specs/003-ml-ensemble-promotion/tasks.md`.

**Cổng Phase 2 chỉ chặn việc trên dữ liệu thật, không chặn việc viết code** ([requirements.md](../../docs/requirements.md) mục 11 và 22). Khi dòng C1 ở cuối file còn “Chưa xác nhận” thì không triển khai code Phase 3, không chạy trên cơ sở dữ liệu thật và không promotion.

## Cách đọc

Mẫu một task: `- [ ] T### <việc> (<file>) [S#]`. `S1`–`S6` là User Story 1–6 của spec.

- **Làm theo vị trí trong file, không theo số.** Các task T282–T312 được thêm sau khi rà lại code nên số lớn hơn, nhưng đã nằm đúng chỗ phụ thuộc. Thứ tự story là US1 → US6 → US2 → US3 → US5 → US4, theo mục “Thứ tự giao” của plan.
- **Mỗi task chỉ sửa một file.** Một file có thể được sửa lại ở task khác. Task ghi “không sửa file” chỉ chạy lệnh.
- **Test đứng trước code.** Task “xác nhận thất bại” nghĩa là test mới phải đỏ vì **chưa có code**, không phải vì gõ sai hay thiếu dữ liệu mẫu. Test ghi “bảo vệ” được phép xanh ngay.
- **“Kiểm story”** là chạy `uv run python scripts/check.py`. Nếu lệnh này vượt giới hạn thời gian, chạy đủ từng phần của nó (`ruff check`, `ruff format --check`, `mypy`, `pytest` theo từng thư mục test); khi đó độ phủ chưa được đo, phải ghi rõ trong báo cáo.
- Quyết định, công thức, bảng dữ liệu và cấu hình nằm ở [plan.md](./plan.md). Task không chép lại.
- Test không gọi mạng, không dùng giờ hệ thống. Giá trị tham chiếu lấy từ phép tính tay hoặc dữ liệu sinh từ tham số biết trước, không chép từ đầu ra của chính code.
- Lệnh CLI mới có trợ giúp hai ngôn ngữ qua `bilingual()`. Mã lý do mới của phương pháp phân tích cần mẫu câu ở cả hai file `locales/`.

### Điều phải giữ đúng

1. **Champion không đổi.** `model_spec_version`, `state_id`, `FRAME_VERSION` và các dòng có sẵn trong `tests/golden/expected.json` giữ nguyên. File golden chỉ được **thêm** thành phần mới. Ngoại lệ duy nhất là chuỗi `forecast.version`: chuỗi này liệt kê mọi thành phần nên sẽ dài thêm, còn `forecast.values` phải giữ nguyên.
2. **Dữ liệu đã lưu không bị sửa.** Thay đổi luôn là dòng mới.
3. **Hàm đọc dự báo mặc định chỉ trả champion.** Nơi cần challenger phải ghi rõ.
4. **Không task nào chạm cơ sở dữ liệu thật hay gửi tin thật.** Test dùng kho tạm. Việc trên dữ liệu thật nằm ở bảng cuối file.
5. **Không đăng ký chỉ báo mới, không tăng phiên bản chỉ báo cũ.** Cũng không thêm trường vào các lớp cấu hình `analysis`, `aggregator`, `labels`, `corporate_actions`, `learning`, kể cả trường có giá trị mặc định. Cả hai việc đều làm đổi `model_spec_version` của champion. Tham số mới nằm trong `params` của plugin.
6. **Biến môi trường của kênh gửi không bắt đầu bằng `SA_`**, vì chương trình đọc mọi biến `SA_` thành khóa cấu hình.

Lý do của từng điều nằm ở mục “Ràng buộc từ code hiện có” của [plan.md](./plan.md).

---

## Phase 0: Cổng bắt đầu

- [x] T001 Kiểm cổng Phase 2: đối chiếu từng điều kiện ở `requirements.md` mục 12.1 và ba bằng chứng nêu ở đầu plan, đọc dòng C1 trong bảng “Việc của chủ dự án”; ghi kết luận và bằng chứng từng điều kiện. Tick khi đã ghi xong; tick không có nghĩa là Phase 2 đã đạt (specs/003-ml-ensemble-promotion/implement-report.md) [S1]
- [x] T002 Chạy lại Kiểm story trên code hiện tại, lúc máy rảnh, để có mốc so sánh. Lần trước có 2 test ở `test_web_performance.py` vượt giới hạn 2,0 giây. Vẫn đỏ thì tìm nguyên nhân, thêm task sửa đúng file đó ngay dưới dòng này rồi làm. Chỉ tick khi cả bộ xanh. Ngày 2026-12-26 chủ dự án quyết định: chạy riêng file này ở bước cuối và nới giới hạn của test lên 5 giây (scripts/check.py, tests/unit/test_check_script.py, tests/integration/test_web_performance.py) [S1]

---

## Phase 1: Nền tảng (chặn mọi story)

**Mục đích**: kho nhận được dự báo challenger mà mọi đầu ra hiện có không đổi.

### 1A. Migration `0012`

- [x] T003 Viết test nâng từ `0011` có dữ liệu: số dòng, nội dung, `rowid` của `forecasts`, view, trigger, chỉ mục, cảnh báo đang mở giữ nguyên; `PRAGMA foreign_key_check` rỗng; mọi dòng cũ là `champion` (tests/contract/test_migrator_0012.py) [S1]
- [x] T004 Viết test cấu trúc mới: `role` chỉ nhận `champion`, `challenger`; challenger bắt buộc có `experiment_id`, champion thì không có; ba bảng `challengers`, `challenger_events`, `promotions` chặn sửa, xóa, ghi đè; nhận mọi loại cảnh báo mới trong bảng mức của plan, từ chối loại lạ; lỗi giữa chừng thì hoàn tác hết (tests/contract/test_migrator_0012.py) [S1]
- [x] T005 Đổi số phiên bản schema đang ghim thành 12; đây là nơi duy nhất còn ghim số (tests/unit/test_migrator.py) [S1]
- [x] T006 Bỏ số 11 ghim cứng, chỉ so với `latest_version()` (tests/contract/test_migrator_0009.py) [S1]
- [x] T007 Bỏ số 11 ghim cứng, chỉ so với `latest_version()` (tests/contract/test_migrator_0010.py) [S1]
- [x] T008 Bỏ số 11 ghim cứng, chỉ so với `latest_version()` (tests/contract/test_migrator_0011.py) [S1]
- [x] T009 Bỏ số 11 ghim cứng, chỉ so với `latest_version` mà lệnh trả về (tests/integration/test_cli_config_db.py) [S1]
- [x] T010 Thêm các loại cảnh báo mới của plan vào danh sách được nhận (tests/unit/test_alert_models.py) [S1]
- [x] T011 Cập nhật danh sách đầy đủ các loại cảnh báo (tests/unit/test_blocked_status_models.py) [S1]
- [x] T012 Viết test `Forecast`: `role` mặc định `champion`, nhận `challenger`; ràng buộc `experiment_id` như T004 (tests/unit/test_model_forecast.py) [S1]
- [x] T013 Xác nhận T003, T004, T005, T010, T011, T012 thất bại (không sửa file) [S1]
- [x] T014 Viết migration theo cách của `0011_learning.sql`: bỏ view và chỉ mục, bỏ rồi thêm lại `role`, thêm `experiment_id`, tạo lại; thêm ba bảng kèm trigger; dựng lại `alerts` với mọi loại mới (src/stock_analysis/adapters/storage/sqlite/migrations/0012_challengers.sql) [S1]
- [x] T015 Mở `Forecast.role`, thêm `experiment_id`, thêm loại vào `AlertKind` (src/stock_analysis/core/models.py) [S1]
- [x] T016 Chạy lại T003 đến T012 cùng các test contract của kho; phải xanh trước khi làm tiếp (không sửa file) [S1]

### 1B. Mức cảnh báo, kho challenger và lọc vai trò

- [x] T017 Viết test mức cảnh báo: đúng bảng của plan; mọi `AlertKind` đều có mức, thiếu một loại là đỏ (tests/unit/test_severity.py) [S1]
- [x] T018 Viết test chọn champion theo phiên: chưa có promotion thì là cấu hình gốc; promotion có hiệu lực đúng từ phiên hiệu lực; phiên trước đó vẫn ra champion cũ; nhiều promotion thì lấy bản gần nhất. Test cách suy ra challenger đang mở từ nhật ký sự kiện (tests/unit/test_challenger.py) [S1]
- [x] T019 Viết test kho challenger và promotion: lưu, đọc đủ trường; sự kiện giữ thứ tự; ghi promotion và cập nhật thí nghiệm nằm trong một transaction, lỗi thì không ghi gì (tests/contract/test_repository_challengers.py) [S1]
- [x] T020 Viết test lọc vai trò của `load_forecasts` và `scoring_forecasts` trên kho có cả hai vai trò: mặc định chỉ trả champion; `role` ghi rõ thì trả đúng vai trò; `experiment_id` ghi và đọc lại đúng (tests/contract/test_repository_forecasts.py) [S1]
- [x] T021 Viết test lọc vai trò của `load_outcomes`, `forecasts_without_outcome`, `scoring_rows`: mặc định chỉ champion (tests/contract/test_repository_outcomes.py) [S1]
- [x] T022 Xác nhận T017 đến T021 thất bại (không sửa file) [S1]
- [x] T023 Viết bảng ánh xạ loại cảnh báo sang mức và hàm so mức (src/stock_analysis/core/severity.py) [S1]
- [x] T024 Viết `Challenger`, `ChallengerEvent`, `Promotion` và các hàm thuần ở T018 (src/stock_analysis/core/challenger.py) [S1]
- [x] T025 Thêm cổng đọc, ghi challenger và promotion; thêm tham số `role` cho các hàm ở T020, T021 (src/stock_analysis/core/ports.py) [S1]
- [x] T026 Viết kho challenger và promotion (src/stock_analysis/adapters/storage/sqlite/challengers.py) [S1]
- [x] T027 Ghép kho trên vào `SqliteRepository` (src/stock_analysis/adapters/storage/sqlite/repository.py) [S1]
- [x] T028 Lọc theo `role`, ghi và đọc `experiment_id` (src/stock_analysis/adapters/storage/sqlite/forecasts.py) [S1]
- [x] T029 Lọc theo `role` cho kết quả chấm (src/stock_analysis/adapters/storage/sqlite/outcomes.py) [S1]
- [x] T030 Chạy lại T017 đến T021 cùng `tests/contract` và `tests/golden` (không sửa file) [S1]

### 1C. Cấu hình và file phủ

- [x] T031 Viết test mục `champion_challenger`: đúng mặc định của plan; từ chối số challenger âm, số phiên bằng 0, δ âm, khóa lạ; file cấu hình cũ thiếu mục này vẫn hợp lệ (tests/unit/test_config_schema.py) [S1]
- [x] T032 Ghim `model_spec_version` của cấu hình mặc định với đúng các thành phần đã đăng ký, cả khi tự học tắt lẫn khi bật; đổi `champion_challenger` không đổi mã này (tests/unit/test_config_version.py) [S1]
- [x] T033 Viết test file phủ: chỉ nhận `analyzers`, `aggregator`, `indicators`, `learning`; mục khác bị từ chối và nêu tên mục; cấu hình sau khi phủ vẫn qua kiểm tra của `AppConfig`; phủ rỗng cho đúng cấu hình gốc (tests/unit/test_overlay.py) [S1]
- [x] T034 Xác nhận T031 và T033 thất bại; phần ghim mã ở T032 là test bảo vệ (không sửa file) [S1]
- [x] T035 Thêm `ChampionChallengerConfig` (src/stock_analysis/config/schema.py) [S1]
- [x] T036 Thêm mục `champion_challenger` (config/default.yaml) [S1]
- [x] T037 Thêm cùng mục vào hợp đồng; ghi δ, số phiên shadow và `alpha` là ngưỡng phải đăng ký (specs/001-trend-forecast-poc/contracts/config.md) [S1]
- [x] T038 Viết phần đọc file phủ và ghép vào cấu hình gốc (src/stock_analysis/config/overlay.py) [S1]
- [x] T039 Chạy lại T031 đến T033 cùng `test_config_loader.py`, `test_default_config.py` (không sửa file) [S1]

---

## Phase 2: US1 – Thử mô hình mới mà không ảnh hưởng đầu ra chính (P1)

**Kiểm độc lập**: bật một challenger mẫu, chạy một phiên, promotion; đầu ra champion không đổi cho tới phiên hiệu lực.

### 2A. Không lẫn challenger vào đầu ra chính

- [x] T040 Viết dữ liệu mẫu nhiều tháng có champion, challenger, kết quả chấm và thí nghiệm (tests/helpers/challenger_world.py) [S1]
- [x] T041 Viết test bảo vệ: báo cáo ngày và tuần, bảng điểm, drift, tái học, giải thích, `sa health` và các trang web hiện có cho cùng kết quả khi kho có hoặc không có challenger (tests/integration/test_champion_isolation.py) [S1]
- [x] T042 Chạy T041 và rà từng lần gọi `load_forecasts`, `scoring_forecasts`, `load_outcomes`, `scoring_rows`, `load_signals` ở các file “rà” của plan. Xanh thì không sửa file. Có chỗ lẫn challenger thì thêm một task sửa đúng file đó ngay dưới dòng này rồi làm (không sửa file) [S1]
- [x] T313 Không in cảnh báo `challenger_failed` trong báo cáo ngày. Phát hiện khi làm T056: báo cáo liệt kê mọi cảnh báo đang mở nên challenger lỗi làm báo cáo đổi (src/stock_analysis/reporting/daily_report.py) [S1]

### 2B. So sánh và đăng ký thí nghiệm

- [x] T043 Viết test so sánh cặp: ghép đúng mã, ngày, khung; mức cải thiện Brier khớp phép tính tay; khối dài N phiên cho shadow; ngưỡng `alpha / (số biến thể × số khung)` chặt dần khi số biến thể tăng (tiêu chí 7); số mẫu bootstrap ít nhất `20 / ngưỡng`; tính theo lô ra cùng kết quả với tính một lần, và không giữ cả bảng trọng số trong bộ nhớ; chỉ tính ngày sau lúc đăng ký (tiêu chí 3); thiếu mẫu thì trả “chưa đủ”, không lỗi (tests/unit/test_comparison.py) [S1]
- [x] T044 Viết test thí nghiệm chụp δ, số phiên shadow, `alpha`; đổi sau đăng ký thì bị phát hiện; thí nghiệm cũ không có các khóa này không bị coi là lệch (tests/unit/test_experiments.py) [S1]
- [x] T045 Viết test `sa experiment new --overlay`: lưu đúng spec của cấu trúc sau khi phủ; file phủ sai thì báo rõ (tests/integration/test_cli_experiment.py) [S1]
- [x] T046 Viết test `sa backtest --overlay`: đo cấu trúc mới và **champion hiện tại** trên cùng dữ liệu, lưu số so sánh và spec của champion; sai cấu trúc đã đăng ký thì từ chối; không chạm cửa sổ khóa (tests/integration/test_cli_backtest.py) [S1]
- [x] T047 Xác nhận T043 đến T046 thất bại (không sửa file) [S1]
- [x] T048 Viết so cặp, khoảng tin cậy và ngưỡng theo số biến thể; hàm thuần, dùng lại `bootstrap.py`, lấy mẫu theo từng lô nhỏ (src/stock_analysis/backtest/comparison.py) [S1]
- [x] T049 Chụp các khóa mới và thêm vào `LATE_KEYS` (src/stock_analysis/pipeline/experiments.py) [S1]
- [x] T050 Thêm hàm dựng mô hình, spec và `BacktestSetup` từ một file phủ (src/stock_analysis/cli/composition.py) [S1]
- [x] T051 Chạy champion hiện tại bên cạnh cấu trúc mới và lưu số so sánh (src/stock_analysis/pipeline/backtest.py) [S1]
- [x] T052 Thêm tùy chọn `--overlay` (src/stock_analysis/cli/commands/backtest.py) [S1]
- [x] T053 Thêm tùy chọn `--overlay` (src/stock_analysis/cli/commands/experiment.py) [S1]
- [x] T054 Chạy lại T043 đến T046 cùng `test_backtest_usecase.py`, `test_cli_sensitivity.py`, `test_backtest_ablation.py` (không sửa file) [S1]

### 2C. Chạy shadow

- [x] T055 Viết test chọn champion **sau khi** biết phiên, cho `sa run daily`, `auto`, `loop` và `rerun`: chạy bù phiên trước promotion ra champion cũ; spec tính được khác spec trong `promotions` thì dừng với lỗi cấu hình, thông báo nêu cả hai mã và cách xử lý; máy chủ web đang mở thấy champion mới ở yêu cầu kế tiếp, kể từ khi promotion có hiệu lực (tests/integration/test_champion_by_session.py) [S1]
- [x] T056 Viết test chạy challenger: chạy sau khi mọi dự báo champion đã lưu; một challenger lỗi thì champion và challenger khác vẫn có dự báo, báo cáo không đổi, có đúng một cảnh báo `challenger_failed` (tiêu chí 1); lần sau chạy được thì cảnh báo tự đóng, `monitor` không đóng nhầm (tests/integration/test_challenger_run.py) [S1]
  - Challenger ghi `pipeline_runs` với bước `challenger:<spec>`; các dòng `analyze` của champion giữ nguyên. Challenger bị cổng chất lượng chặn không mở `quality_blocked`.
  - Sửa file phủ sau khi thêm không đổi challenger, vì nội dung đọc từ kho. Cấu hình gốc đổi làm spec lệch bản đã đăng ký thì chỉ challenger đó dừng, có `challenger_failed`.
  - Challenger lỗi thì `sa run auto` vẫn coi phiên đã xong và không tự chạy lại.
- [x] T057 Viết test chấm điểm: dự báo challenger được chấm cùng cách với champion, chạy lại không tạo dòng trùng (tests/integration/test_evaluate_usecase.py) [S1]
- [x] T058 Viết test `sa challenger add`, `list`, `close`: từ chối khi thí nghiệm chưa đăng ký, đã đóng, là `exploration`, thiếu δ hoặc sai cấu trúc (tiêu chí 2); từ chối cái thứ 4, đóng một cái thì thêm được (tiêu chí 6); `add` lưu nội dung file phủ vào kho; `add` và `close` giữ khóa chạy chung, pipeline đang chạy thì từ chối (tests/integration/test_cli_challenger.py) [S1]
- [x] T064 Viết test bảo vệ: `challenger_failed` không nằm trong `AUTO_CLOSE_KINDS`, để `monitor` không đóng nhầm cảnh báo do phần chạy challenger quản lý (tests/unit/test_monitor_conditions.py) [S1]
- [x] T297 Đổi cách gọi `run_auto` theo chữ ký ở T067; chỉ đổi cách gọi, không nới lỏng kiểm tra (tests/unit/test_auto.py) [S1]
- [x] T298 Đổi cách gọi `run_auto` như T297 (tests/integration/test_reconcile_step.py) [S1]
- [x] T299 Đổi cách gọi `run_auto` như T297 (tests/integration/test_report_step.py) [S1]
- [x] T300 Đổi cách gọi `run_rerun` theo chữ ký ở T302; chỉ đổi cách gọi, không nới lỏng kiểm tra (tests/integration/test_rerun.py) [S1]
- [x] T301 Dựng `DashboardContext` bằng hàm `champion_version` ở T070 thay cho chuỗi `current_version`; mặc định vẫn trả `SPEC` (tests/helpers/web_world.py) [S1]
- [x] T307 Viết test các bước phụ và lệnh chạy tay sau khi một promotion có hiệu lực; promotion mẫu ghi thẳng vào kho ở T026, file phủ đổi cả `analyzers` và `learning` (tests/integration/test_champion_followups.py) [S1]
  - Drift đo dự báo của champion mới, không phải champion cũ.
  - `learn` tạo ứng viên cho spec của champion mới, theo cấu hình đã phủ của nó. Bước này bật hay tắt theo `learning.enabled` của champion của phiên; thử cả hai chiều: gốc tắt và file phủ bật, gốc bật và file phủ tắt. Khi tắt thì bước không lỗi và không tạo ứng viên.
  - `monitor` xét bản chờ duyệt theo spec của champion ở phiên gần nhất theo đồng hồ, vì bước này nói về hiện tại. Chạy bù phiên cũ không được đóng nhầm nhắc duyệt của champion mới.
  - `calibrate_drift` lưu ngưỡng cho champion mới; `sa monitor status` đọc đúng ngưỡng đó.
  - `sa analyze` không có `--analyzers` ghi dự báo bằng champion của ngày phân tích: thử một ngày trước và một ngày từ phiên hiệu lực.
  - `sa health` xét phiên chưa có lần chạy nào theo champion hiện tại, giống `monitor`.
  - Phần bảo vệ: chạy bước `learn` cho phiên trước promotion (như `sa run daily --date`) vẫn dùng champion cũ; `sa rerun` vẫn bỏ qua bước `learn`; `sa analyze --analyzers` giữ cách chọn hiện nay; chưa có promotion thì mọi kết quả như hiện nay, kể cả danh sách bước phụ và các dòng `pipeline_runs`.
  - Hai nơi không cần đổi: `cli/commands/report.py` chỉ dùng spec của cấu hình gốc khi chưa có dự báo thật nào đến ngày báo cáo, mà lúc đó cũng chưa thể có promotion; `cli/commands/config.py` in cấu hình gốc nên mã đi kèm phải là mã của chính cấu hình đó.
- [x] T059 Xác nhận T055 đến T058 và T307 thất bại; các test sẵn có đã sửa ở T297 đến T300 và các test web dùng T301 cũng phải đỏ vì chưa có chữ ký mới; T064 và “Phần bảo vệ” của T307 là test bảo vệ (không sửa file) [S1]
- [x] T060 Viết phần thêm, đóng và chạy challenger, bắt lỗi từng cái, ghi bước `challenger:<spec>`, mở và đóng cảnh báo (src/stock_analysis/pipeline/challengers.py) [S1]
- [x] T061 Cho bước phân tích nhận `role`, `experiment_id` và tên bước dùng khi ghi `pipeline_runs`; mặc định giữ như hiện nay (src/stock_analysis/pipeline/analyze.py) [S1]
- [x] T062 Gọi challenger sau khi champion của mọi mã đã lưu; lỗi không đổi trạng thái của phiên (src/stock_analysis/pipeline/daily.py) [S1]
- [x] T063 Mang kết quả challenger trong ngữ cảnh các bước phụ (src/stock_analysis/pipeline/steps.py) [S1]
- [x] T065 Chấm cả hai vai trò; cảnh báo và số tổng kết chính chỉ tính champion (src/stock_analysis/pipeline/evaluate.py) [S1]
- [x] T066 Dựng champion theo phiên, kiểm spec với `promotions`, dựng các challenger đang mở (src/stock_analysis/cli/composition.py) [S1]
- [x] T308 Cho `monitor`, `drift`, `learn`, `calibrate_drift` và `post_steps` lấy cấu hình, spec và `model_factory` của champion đúng phiên qua hàm ở T066, thay cho `self.config`, `self.model_spec_version` và `self.analysis_setup()` của cấu hình gốc. `drift` và `learn` dùng phiên được truyền vào; `monitor`, `calibrate_drift` và lời gọi không truyền phiên dùng phiên gần nhất theo đồng hồ. Việc xét `learning.enabled` chuyển vào lúc bước `learn` chạy, vì `post_steps` được gọi trước khi biết phiên. Chưa có promotion nào thì danh sách bước phụ vẫn theo cấu hình gốc; đã có promotion thì luôn có bước `learn`, và bước này báo “tự học đang tắt” khi champion của phiên không bật (src/stock_analysis/cli/composition.py) [S1]
- [x] T309 Cho `sa monitor status` đọc ngưỡng drift theo spec của champion hiện tại, cùng cách chọn với `calibrate_drift` ở T308 (src/stock_analysis/cli/commands/monitor.py) [S1]
- [x] T310 Cho `sa analyze` chọn champion theo ngày phân tích khi không có `--analyzers`; không có `--date` thì theo phiên gần nhất. Ngày không hợp lệ vẫn báo lỗi như hiện nay (src/stock_analysis/cli/commands/analyze.py) [S1]
- [x] T311 Cho `sa health` dùng spec của champion hiện tại làm giá trị dự phòng. Nếu giữ spec của cấu hình gốc, phiên chỉ có dự báo từ `sa analyze` của champion mới sẽ bị báo là lỡ, trái với kết quả của `monitor` (src/stock_analysis/cli/commands/health.py) [S1]
- [x] T067 Đổi tham số đầu của `run_auto` từ mô hình dựng sẵn thành `setup_for`, hàm nhận phiên và trả `AnalysisSetup`; thêm tham số `config` là cấu hình gốc, để đọc lịch trước khi biết phiên. Xét phiên đã xong hay chưa và ghi phiên bị lỡ đều dùng spec của đúng phiên đó. Không giữ chữ ký cũ (src/stock_analysis/pipeline/auto.py) [S1]
- [x] T068 Chọn champion sau khi biết phiên ở cả ba lệnh `sa run` (src/stock_analysis/cli/commands/run.py) [S1]
- [x] T302 Đổi tham số đầu của `run_rerun` thành `setup_for` và thêm `config`, giống T067. Gọi `setup_for` cho từng ngày trong khoảng, xong hết rồi mới chạy ngày đầu: lỗi cấu hình thì dừng cả lệnh khi chưa ghi gì, không bị nuốt thành lỗi của một ngày. Không giữ chữ ký cũ (src/stock_analysis/pipeline/rerun.py) [S1]
- [x] T069 Truyền hàm dựng mô hình theo phiên ở T066 từ lệnh `sa rerun` vào `run_rerun`, thay cho mô hình dựng sẵn (src/stock_analysis/cli/commands/rerun.py) [S1]
- [x] T070 Thay trường chuỗi `current_version` của `DashboardContext` bằng hàm `champion_version`, nhận kho của yêu cầu và trả spec của champion ở phiên gần nhất theo đồng hồ lúc xem. `banner()` gọi hàm này mỗi lần, không lưu lại kết quả (src/stock_analysis/web/context.py) [S1]
- [x] T303 Trang Chờ duyệt gọi `context.champion_version(repository)` thay vì đọc `context.current_version` (src/stock_analysis/web/app.py) [S1]
- [x] T304 Endpoint `/approvals` gọi `context.champion_version(repository)` như T303 (src/stock_analysis/web/api.py) [S1]
- [x] T305 Khi dựng `DashboardContext`, truyền hàm chọn champion ở T066 thay cho spec tính lúc khởi động. Hàm đọc promotion bằng kho của yêu cầu, không dùng kết nối mở lúc khởi động, vì kết nối SQLite chỉ dùng được trong luồng đã mở nó (src/stock_analysis/cli/composition.py) [S1]
- [x] T071 Thêm lệnh `sa challenger add`, `list`, `close`; `add` và `close` giữ khóa chạy chung như `sa state approve` (src/stock_analysis/cli/commands/challenger.py) [S1]
- [x] T072 Chạy lại T041, T055 đến T058 và T307 cùng `test_monitor_usecase.py`, `test_cli_monitor.py`, `test_monitor_conditions.py`, `test_drift.py`, `test_safe_mode.py`, `test_learn_step.py`, `test_learning_parity.py`, `test_cli_refit.py`, `test_scorecard_usecase.py`, `test_analyze_usecase.py`, `test_analyze_gate.py`, `test_cli_analyze.py`, `test_health.py`, `test_cli_alerts.py`, `test_auto.py`, `test_daily.py`, `test_rerun.py`, `test_cli_rerun.py`, `test_reconcile_step.py`, `test_report_step.py`, `test_cli_run.py`, `test_cli_run_loop.py`, `test_web_app.py`, `test_web_api.py`, `test_cli_serve.py` (không sửa file) [S1]

### 2D. Promotion

- [x] T073 Viết test bốn điều kiện: thiếu lần lượt từng điều kiện thì từ chối và nêu đúng điều kiện (tiêu chí 4); `alert` đang mở thì chặn, `warn` và `info` thì không (tiêu chí 10); safe mode luôn từ chối (tiêu chí 8); điều kiện (a) cần ít nhất một khung có p dưới ngưỡng **và** khung còn lại cải thiện trung bình ≥ −δ; chỉ đếm phiên có dự báo thật và kết quả của cả hai mô hình, riêng từng khung, nên phiên challenger lỗi hoặc dự báo tạo muộn không được đếm; δ, số phiên, `alpha` lấy từ bản đăng ký; số biến thể đếm toàn dự án; bằng chứng từ code chưa commit hoặc so với champion cũ bị từ chối; đổi champion thì đếm lại phiên shadow; kết quả h20 luôn có câu chỉ xác nhận “không hỏng” (tiêu chí 9) (tests/unit/test_promotion.py) [S1]
- [x] T074 Viết test `sa promote`: `--dry-run` không ghi gì; thiếu `--confirm` hoặc `--note` thì từ chối; in kết quả cả bốn điều kiện; người duyệt lấy từ `--by` hoặc tên người dùng máy; pipeline đang giữ khóa chạy chung thì từ chối; `--json` hợp lệ (tests/integration/test_cli_promote.py) [S1]
- [x] T075 Viết test sau promotion: hiệu lực đúng phiên kế tiếp, kể cả khi phiên hiện tại đang chờ chạy; thí nghiệm có đủ kết quả từng điều kiện, người duyệt, thời điểm, phiên hiệu lực; dự báo cũ giống từng cột (tiêu chí 5) (tests/integration/test_promotion_effect.py) [S1]
- [x] T076 Viết test trợ giúp hai ngôn ngữ cho `sa challenger`, `sa promote` và `--overlay` (tests/unit/test_cli_help.py) [S1]
- [x] T077 Viết test kiến trúc (bảo vệ): `core/challenger.py`, `core/severity.py`, `backtest/comparison.py` không import `adapters`, `pipeline`, `reporting` (tests/unit/test_architecture.py) [S1]
- [x] T078 Xác nhận T073 đến T075 thất bại (không sửa file) [S1]
- [x] T079 Viết phần kiểm bốn điều kiện, tính phiên hiệu lực và ghi quyết định (src/stock_analysis/pipeline/promotion.py) [S1]
- [x] T080 Thêm lệnh `sa promote`, giữ khóa chạy chung khi ghi (src/stock_analysis/cli/commands/promote.py) [S1]
- [x] T081 Ghi các lệnh và tùy chọn mới, mã thoát (specs/001-trend-forecast-poc/contracts/cli.md) [S1]
- [x] T082 Kiểm story US1 và đối chiếu 10 tiêu chí (không sửa file) [S1]

---

## Phase 3: US6 – Phát hiện suy giảm và thông báo (P6, giao sớm)

**Kiểm độc lập**: chuỗi suy giảm mô phỏng mở cảnh báo; kênh gửi giả nhận đúng một tin.

### 3A. Giám sát suy giảm

- [x] T083 Viết test migration `0013`: nâng từ `0012` giữ nguyên `monitor_events` và trigger; nhận loại `sequential`; `notifications` có khóa duy nhất (ngày, loại, phạm vi, kênh) (tests/contract/test_migrator_0013.py) [S6]
- [x] T084 Đổi số phiên bản schema thành 13 (tests/unit/test_migrator.py) [S6]
- [x] T085 Viết test CUSUM có seed: ví dụ tính tay; chuỗi suy giảm cài sẵn bị phát hiện (tiêu chí 1); hai chuỗi không suy giảm, có tự tương quan, cho khoảng cách trung bình giữa hai báo động giả của **cả hệ thống** ≥ 500 phiên trong sai số mô phỏng, với mỗi chuỗi chỉnh ở mức 1.000 phiên (tiêu chí 2). Chọn cỡ mô phỏng để test chạy khoảng một phút mà sai số vẫn đủ nhỏ để kết luận (tests/unit/test_sequential.py) [S6]
- [x] T086 Viết test giám sát hằng ngày: chuỗi là trung bình theo ngày của Brier champion trừ Brier baseline cố định; nửa ngưỡng mở `degradation_warn`, vượt ngưỡng mở `degradation`; cảnh báo không tự đóng; sau `sa alerts ack` tính lại từ phiên kế tiếp; chưa hiệu chỉnh thì chỉ nói rõ, không cảnh báo; safe mode chỉ bật khi `trigger_safe_mode: true` (tests/integration/test_degradation.py) [S6]
- [x] T087 Viết test cấu hình `monitoring.sequential` và `alerting.push`: đúng mặc định của plan, từ chối giá trị sai và khóa lạ; không đổi `model_spec_version` (tests/unit/test_config_schema.py) [S6]
- [x] T088 Viết test `sa monitor calibrate` lưu thêm ngưỡng CUSUM kèm khoảng dữ liệu tham chiếu, và `status` hiện chuỗi (tests/integration/test_cli_monitor.py) [S6]
- [x] T089 Xác nhận T083 đến T088 thất bại (không sửa file) [S6]
- [x] T090 Viết migration bảng `notifications` và loại sự kiện `sequential` (src/stock_analysis/adapters/storage/sqlite/migrations/0013_notifications.sql) [S6]
- [x] T091 Thêm `sequential` vào `MonitorEventKind` (src/stock_analysis/core/learned.py) [S6]
- [x] T092 Thêm cấu hình `monitoring.sequential`, `alerting.push` (src/stock_analysis/config/schema.py) [S6]
- [x] T093 Thêm hai mục trên (config/default.yaml) [S6]
- [x] T094 Thêm hai mục trên vào hợp đồng (specs/001-trend-forecast-poc/contracts/config.md) [S6]
- [x] T095 Viết CUSUM và mô phỏng tìm ngưỡng bằng lấy mẫu theo khối; hàm thuần (src/stock_analysis/backtest/sequential.py) [S6]
- [x] T096 Viết phần dựng chuỗi hằng ngày, hiệu chỉnh và mở cảnh báo (src/stock_analysis/pipeline/degradation.py) [S6]
- [x] T097 Nối tình huống suy giảm vào `monitor`, giữ cảnh báo mở tới khi có người đóng (src/stock_analysis/pipeline/monitor.py) [S6]
- [x] T098 Gọi giám sát suy giảm trong bước `monitor`, cô lập lỗi như drift (src/stock_analysis/cli/composition.py) [S6]
- [x] T099 Mở rộng `calibrate` và `status` (src/stock_analysis/cli/commands/monitor.py) [S6]
- [x] T100 Chạy lại T083 đến T088 cùng `test_monitor_usecase.py`, `test_safe_mode.py` (không sửa file) [S6]

### 3B. Thông báo đẩy

- [x] T101 Viết test phần lõi: khóa chống trùng; lọc theo mức tối thiểu; nội dung song ngữ ngắn, có tuyên bố miễn trừ (tests/unit/test_notification.py) [S6]
- [x] T102 Viết test nhật ký gửi: giữ chỗ trước khi gửi; khóa trùng bị từ chối; lưu loại, phạm vi, ngày, kênh, kết quả (tiêu chí 7) (tests/contract/test_repository_notifications.py) [S6]
- [x] T103 Viết bộ test chung cho hai kênh bằng transport giả: gửi được; không kết nối được báo “chắc chắn chưa gửi”; hết giờ chờ báo “không rõ”; lỗi không chứa token, URL có token hay mật khẩu; email dùng TLS (tests/contract/test_notifier.py) [S6]
- [x] T104 Viết test che bí mật: token bot, mật khẩu SMTP và URL chứa token không có trong log (tests/unit/test_logging.py) [S6]
- [x] T105 Viết test loại plugin `notifier` (tests/unit/test_registry.py) [S6]
- [x] T282 Cập nhật test liệt kê plugin: có loại `notifier` với `telegram` và `email`, đều tắt; đổi loại lạ đang dùng làm ví dụ sai, vốn là chính `notifier`. Sửa thêm `cli/commands/plugins.py` để lệnh ghi đúng kênh đang tắt (tests/integration/test_cli_plugins.py) [S6]
- [x] T106 Viết test ranh giới: `httpx` chỉ được dùng thêm ở đúng `adapters/notifier/telegram.py`; `backtest/sequential.py` và `core/notification.py` là hàm thuần (tests/unit/test_architecture.py) [S6]
- [x] T107 Viết test luồng gửi: tắt thì không gửi (tiêu chí 3); chạy lại cùng ngày không gửi trùng (tiêu chí 4); cảnh báo còn mở sang hôm sau, hoặc đóng rồi mở lại trong cùng ngày, cũng không gửi lại; kênh lỗi thì pipeline vẫn ổn, có `notify_failed` (tiêu chí 5); lỗi chắc chắn chưa gửi thì thử lại có giới hạn; hết giờ chờ ghi `unknown` và không gửi lại; chỉ bật Telegram thì không gửi email, `warn` và `info` không gửi (tiêu chí 9); quét log, kho và nội dung tin không thấy bí mật (tiêu chí 6) (tests/integration/test_notify.py) [S6]
- [x] T108 Viết test chu kỳ: `notify` chạy sau sao lưu; `auto`, `monitor` hoặc `backup` lỗi thì `notify` vẫn chạy; `notify` lỗi không làm mất kết quả phần khác (tests/unit/test_cycle.py) [S6]
- [x] T109 Viết test `sa config`: bật kênh mà thiếu biến môi trường thì báo tên biến, không in giá trị; kênh tắt thì không đòi biến; đặt đủ mọi biến của hai kênh thì cấu hình vẫn nạp được, không báo khóa lạ (tests/integration/test_cli_config_db.py) [S6]
- [x] T312 Viết test bảo vệ: bật kênh trong cấu hình nhưng tiến trình web không có biến môi trường của kênh thì `sa serve` vẫn khởi động được (tests/integration/test_cli_serve.py) [S6]
- [x] T110 Viết test: `server.env.example` có tên các biến mới và để trống; dịch vụ web không nhận các biến này (tests/unit/test_container_files.py) [S6]
- [x] T111 Xác nhận T101 đến T110 và T282 thất bại; T312, phần “dịch vụ web” ở T110, phần hàm thuần ở T106, phần “kênh tắt” và “đặt đủ biến” ở T109 là test bảo vệ (không sửa file) [S6]
- [x] T112 Viết kiểu thông báo, khóa chống trùng, cổng `Notifier` (src/stock_analysis/core/notification.py) [S6]
- [x] T113 Thêm cổng đọc, ghi nhật ký gửi (src/stock_analysis/core/ports.py) [S6]
- [x] T114 Viết kho nhật ký gửi (src/stock_analysis/adapters/storage/sqlite/notifications.py) [S6]
- [x] T115 Ghép kho trên vào `SqliteRepository` (src/stock_analysis/adapters/storage/sqlite/repository.py) [S6]
- [x] T116 Thêm loại plugin `notifier` (src/stock_analysis/registry.py) [S6]
- [x] T117 Che token và mật khẩu SMTP, kể cả trong URL (src/stock_analysis/logging_setup.py) [S6]
- [x] T118 Tạo gói kênh gửi (src/stock_analysis/adapters/notifier/__init__.py) [S6]
- [x] T119 Viết kênh Telegram bằng `httpx` (src/stock_analysis/adapters/notifier/telegram.py) [S6]
- [x] T120 Viết kênh email bằng `smtplib` (src/stock_analysis/adapters/notifier/email.py) [S6]
- [x] T121 Thêm chuỗi tiếng Việt của thông báo (src/stock_analysis/locales/vi.yaml) [S6]
- [x] T122 Thêm chuỗi tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S6]
- [x] T123 Viết phần lọc mức, gom tin, gửi và ghi kết quả (src/stock_analysis/pipeline/notify.py) [S6]
- [x] T124 Gọi `notify` cuối chu kỳ (src/stock_analysis/pipeline/cycle.py) [S6]
- [x] T125 Nạp gói kênh gửi; chỉ đọc biến môi trường và dựng các kênh đang bật vào lúc gửi, không làm lúc mở ứng dụng (src/stock_analysis/cli/composition.py) [S6]
- [x] T126 Truyền `notify` vào `run_cycle` và hiện kết quả (src/stock_analysis/cli/commands/run.py) [S6]
- [x] T127 Kiểm biến môi trường của kênh đang bật (src/stock_analysis/cli/commands/config.py) [S6]
- [x] T128 Thêm tên biến môi trường của hai kênh, để trống giá trị (deploy/server.env.example) [S6]
- [x] T129 Chạy lại T101 đến T110, T282, T312 cùng `test_cli_run_loop.py`, `test_no_server_credentials.py` (không sửa file) [S6]

### 3C. Tỷ lệ chạy thành công

- [x] T130 Viết test ba nhóm “thành công ngay”, “thành công sau khi thử lại”, “thất bại hoặc bị lỡ”: mẫu số gồm phiên bị lỡ, bỏ ngày nghỉ; chờ nguồn không phải một lần lỗi; chưa có phiên nào thì không chia cho 0 (tiêu chí 8) (tests/unit/test_success_rate.py) [S6]
- [x] T131 Viết test `sa health` có tỷ lệ này, tách hai loại thành công (tests/unit/test_health.py) [S6]
- [x] T132 Xác nhận T130 và T131 thất bại (không sửa file) [S6]
- [x] T133 Viết hàm tính tỷ lệ từ `pipeline_runs` và lịch giao dịch (src/stock_analysis/pipeline/success_rate.py) [S6]
- [x] T134 Đưa tỷ lệ vào kết quả tình trạng (src/stock_analysis/pipeline/health.py) [S6]
- [x] T135 Hiện tỷ lệ ở bản chữ và `--json` (src/stock_analysis/cli/commands/health.py) [S6]
- [x] T136 Kiểm story US6 và đối chiếu 9 tiêu chí (không sửa file) [S6]

---

## Phase 4: US2 – Phương pháp học máy đáng tin (P2)

**Kiểm độc lập**: backtest file phủ có `ml_trend` chạy được, không rò rỉ, học hai lần ra cùng `state_id`.

### 4A. Hàm học thuần

- [x] T137 Viết dữ liệu mẫu cho học máy: chuỗi có tín hiệu cài sẵn, chuỗi ngẫu nhiên, bản xáo nhãn (tests/helpers/ml_world.py) [S2]
- [x] T138 Viết test đặc trưng: là tỷ lệ, không đổi khi nhân cả chuỗi giá với một hằng số; thiếu lịch sử thì báo thiếu; đặc trưng lúc học bằng lúc dự báo (tests/unit/test_ml_features.py) [S2]
- [x] T139 Viết test mô hình đã lưu: đọc lại từ JSON cho cùng xác suất; tổng ba lớp bằng 1; phiên bản đặc trưng khác thì từ chối; yếu tố đóng góp nhiều nhất khớp phép tính tay (tests/unit/test_linear_model.py) [S2]
- [x] T140 Viết test khớp logistic L2: tìm lại gần đúng hệ số biết trước; hai lần cho cùng kết quả; không hội tụ thì báo rõ, không trả mô hình (tests/unit/test_softmax_fit.py) [S2]
- [x] T141 Viết test huấn luyện tại một mốc: phần hiệu chỉnh nằm sau phần huấn luyện và cách N phiên; Brier sau hiệu chỉnh không tăng trên phần đó; thiếu mẫu hoặc thiếu lớp thì giữ bản cũ kèm lý do; có hay không có bản trước thì mô hình học ra vẫn như nhau; lưu tham số, seed, khoảng ngày, chỉ số (tests/unit/test_ml_training.py) [S2]
- [x] T142 Viết test rò rỉ quét mọi mốc: 0 mẫu có ngày đáo hạn sau mốc trừ khoảng cách an toàn, 0 mẫu chạm cửa sổ khóa (tiêu chí 1); đổi dữ liệu sau mốc không đổi mô hình; test tự kiểm bằng cách đổi một nhãn hợp lệ (tests/lookahead/test_ml_training.py) [S2]
- [x] T143 Viết test: ghim `state_id` mẫu của trạng thái cũ; ba trường mới để trống thì không vào phép băm, có giá trị thì mã đổi (tests/unit/test_learned.py) [S2]
- [x] T144 Xác nhận T138 đến T143 thất bại; phần ghim mã cũ ở T143 là test bảo vệ (không sửa file) [S2]
- [x] T145 Viết hàm đặc trưng dùng chung (src/stock_analysis/core/ml_features.py) [S2]
- [x] T146 Viết kiểu mô hình đã lưu, hàm dự báo và hàm đóng góp (src/stock_analysis/core/linear_model.py) [S2]
- [x] T147 Thêm ba trường tùy chọn vào `LearnedParams`: mô hình `ml_trend`, meta-model, trọng số theo chế độ (src/stock_analysis/core/learned.py) [S2]
- [x] T148 Viết khớp logistic ba lớp bằng `numpy` (src/stock_analysis/backtest/softmax_fit.py) [S2]
- [x] T149 Viết chọn mẫu, huấn luyện, hiệu chỉnh; dùng lại `last_training_position` và `outside_locked` (src/stock_analysis/backtest/ml_training.py) [S2]
- [x] T150 Bỏ trường trống khỏi phép băm trạng thái (src/stock_analysis/backtest/refit.py) [S2]
- [x] T151 Chạy lại T138 đến T143 cùng `test_refit_guards.py` (không sửa file) [S2]

### 4B. Phương pháp `ml_trend`, backtest và vận hành

- [x] T152 Viết test `ml_trend`: chưa có mô hình được duyệt thì không cho tín hiệu; có mô hình thì cho xác suất ba lớp và yếu tố đóng góp nhiều nhất (tiêu chí 3); mã lý do có mẫu câu hai ngôn ngữ (tests/unit/test_analyzer_ml_trend.py) [S2]
- [x] T153 Viết test chống nhìn trước cho `ml_trend` **khi có mô hình**: cắt hoặc đổi dữ liệu sau ngày phân tích không đổi tín hiệu; mô hình có mốc sau ngày phân tích không được dùng (tests/lookahead/test_ml_trend.py) [S2]
- [x] T154 Viết test backtest có học máy: mỗi ngày dùng mô hình của mốc gần nhất trước đó; chuỗi có tín hiệu cài sẵn tốt hơn baseline; nhãn xáo ngẫu nhiên thì không tốt hơn có ý nghĩa; chạy 1 hay nhiều tiến trình cho cùng kết quả; tắt học máy thì `result_hash` không đổi (tests/integration/test_ml_backtest.py) [S2]
- [x] T155 Viết test tái học cho champion và challenger: bản mới chờ duyệt, chưa duyệt thì chưa dùng (tiêu chí 4); không hội tụ hoặc thiếu mẫu thì giữ bản cũ, có `training_failed`, pipeline không hỏng (tiêu chí 5); challenger lỗi không ảnh hưởng tái học của champion; cảnh báo tái học tách theo spec, nên mô hình này học được không đóng cảnh báo của mô hình kia; bộ đệm tín hiệu tách theo spec, nên các mô hình không ghi đè nhau và phiên sau không phải tính lại từ đầu; khôi phục được bản trước; phiên shadow chỉ đếm từ lúc bản đầu có hiệu lực (tests/integration/test_ml_learn_step.py) [S2]
- [x] T156 Viết test cùng mốc và dữ liệu thì backtest và vận hành cho cùng `state_id`, học hai lần cũng vậy (tiêu chí 2) (tests/integration/test_learning_parity.py) [S2]
- [x] T157 Viết test `sa state list` hiện chỉ số mô hình, khoảng ngày học và spec của bản (tests/integration/test_cli_state.py) [S2]
- [x] T158 Viết test `sa refit` cho một challenger; `--dry-run` không ghi gì (tests/integration/test_cli_refit.py) [S2]
- [x] T283 Viết test tham số của `ml_trend`: để trống hay ghi rõ giá trị mặc định cho cùng `model_spec_version`; từ chối giá trị sai và khóa lạ (tests/unit/test_config_schema.py) [S2]
- [x] T284 Thêm `ml_trend` vào các danh sách phương pháp, trạng thái tắt (tests/integration/test_cli_plugins.py) [S2]
- [x] T285 Cho bộ test chung của phương pháp phân tích cấp một mô hình mẫu cho `ml_trend`; bộ test này tự chạy với mọi phương pháp đã đăng ký và đòi tín hiệu cho mọi khung (tests/lookahead/test_analyzers.py) [S2]
- [x] T286 Cho golden test ghi cả `ml_trend` với một mô hình cố định; hiện test chỉ dựng phương pháp có trong cấu hình gốc (tests/golden/test_golden.py) [S2]
- [x] T287 Thêm các file học mới của US2 vào danh sách hàm thuần, thêm `ml_trend` vào danh sách phương pháp không được import lẫn nhau (tests/unit/test_architecture.py) [S2]
- [x] T159 Xác nhận T152 đến T158, T283, T284, T286 thất bại; T285 và T287 là test bảo vệ (không sửa file) [S2]
- [x] T288 Thêm kiểu tham số của `ml_trend` và khai báo trong `BUILTIN_ANALYZER_PARAMS` (src/stock_analysis/config/schema.py) [S2]
- [x] T160 Thêm mô hình đã duyệt vào `AnalysisContext`, tùy chọn (src/stock_analysis/core/context.py) [S2]
- [x] T161 Truyền mô hình của đúng khung tới phương pháp phân tích (src/stock_analysis/core/forecasting.py) [S2]
- [x] T162 Viết phương pháp `ml_trend` (src/stock_analysis/analyzers/ml_trend.py) [S2]
- [x] T163 Thêm mẫu câu tiếng Việt cho các mã lý do (src/stock_analysis/locales/vi.yaml) [S2]
- [x] T164 Thêm mẫu câu tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S2]
- [x] T165 Thêm đầu ra mẫu của `ml_trend`; các dòng cũ giữ nguyên (tests/golden/expected.json) [S2]
- [x] T166 Gọi huấn luyện mô hình trong hàm tái học dùng chung, qua cùng rào chắn (src/stock_analysis/backtest/refit.py) [S2]
- [x] T167 Mang mô hình của từng mốc qua phần học tuần tự (src/stock_analysis/backtest/walk_forward_learning.py) [S2]
- [x] T168 Huấn luyện mọi mốc ở tiến trình chính trước khi tạo tín hiệu, vì mô hình học chung mọi mã; sau đó mới truyền mô hình sang các tiến trình con đang chạy riêng từng mã (src/stock_analysis/backtest/engine.py) [S2]
- [x] T169 Tái học cho cả challenger, cô lập lỗi từng cái, tách đối tượng cảnh báo theo spec (hiện mọi mô hình dùng chung `refit`), mở `training_failed`; cảnh báo `refit` cũ đang mở vẫn đóng được (src/stock_analysis/pipeline/learn.py) [S2]
- [x] T306 Chỉ đếm phiên shadow từ lúc bản mô hình đầu được duyệt có hiệu lực; chưa có bản nào thì đếm là 0. Áp cho challenger bật phần cần mô hình đã học: `ml_trend`, và ở US3 là `meta_model`, `regime_weighted`. Số phiên và khoảng tin cậy của điều kiện (b) dùng cùng tập phiên này. Tách thành một hàm để trang so sánh dùng lại (src/stock_analysis/pipeline/promotion.py) [S2]
- [x] T170 Nối tiếp T308, chỉ thêm challenger: bước `learn` tái học champion của phiên như T308 đã làm, rồi tái học các challenger đang mở có bật tự học, kể cả khi champion của phiên không bật hoặc chưa có promotion nào; mỗi spec dùng một thư mục đệm tín hiệu riêng (src/stock_analysis/cli/composition.py) [S2]
- [x] T171 Cho `sa refit` chọn challenger (src/stock_analysis/cli/commands/refit.py) [S2]
- [x] T172 Hiện chỉ số mô hình (src/stock_analysis/cli/commands/state.py) [S2]
- [x] T173 Viết test hiệu năng SC-006: 5 mã, 1 champion, 3 challenger trong đó có `ml_trend`, dưới 5 phút và dưới 4 GB RAM; in số đo và báo rõ nếu vượt 3 GB, vì `docker-compose.yml` đang giới hạn dịch vụ `app` ở 3 GB (tests/integration/test_challenger_performance.py) [S2]
- [x] T174 Kiểm story US2 và đối chiếu 5 tiêu chí (không sửa file) [S2]

---

## Phase 5: US3 – Kết hợp tín hiệu thông minh hơn (P3)

**Kiểm độc lập**: một lần backtest cho báo cáo chung của ba cách tổng hợp.

- [x] T175 Viết test migration `0014`: cột `regime` nhận bốn chế độ hoặc rỗng; dữ liệu cũ giữ nguyên; `scoring_forecasts` trả cột mới (tests/contract/test_migrator_0014.py) [S3]
- [x] T176 Đổi số phiên bản schema thành 14 (tests/unit/test_migrator.py) [S3]
- [x] T177 Viết test nhận diện chế độ trên chuỗi tổng hợp: đúng cả bốn chế độ, biến động cao được xét trước; thiếu lịch sử thì báo thiếu; không có nguồn toàn sàn thì bỏ độ rộng, không bao giờ tính từ 5 mã pilot (tiêu chí 6) (tests/unit/test_regime.py) [S3]
- [x] T178 Viết test: thêm hoặc đổi dữ liệu sau ngày D không đổi chế độ của D (tiêu chí 5) (tests/lookahead/test_regime.py) [S3]
- [x] T179 Viết test ghi và đọc lại `regime` của dự báo (tests/contract/test_repository_forecasts.py) [S3]
- [x] T180 Viết test meta-model: ví dụ tính tay; `params` có giá trị sai hoặc khóa lạ bị từ chối; chưa có tham số được duyệt thì không cho dự báo giả, nêu lý do (tests/unit/test_meta_model.py) [S3]
- [x] T181 Viết test tổng hợp theo chế độ: ví dụ tính tay; `params` có giá trị sai hoặc khóa lạ bị từ chối; chế độ thiếu mẫu cho đúng kết quả của trọng số chung (tiêu chí 3) (tests/unit/test_regime_weighted.py) [S3]
- [x] T182 Viết test học meta-model: tín hiệu trong mẫu bị từ chối; cùng quy tắc chọn mẫu và hiệu chỉnh như T141, T142; không hội tụ thì giữ bản cũ (tests/unit/test_meta_learning.py) [S3]
- [x] T183 Viết test học trọng số theo chế độ: chỉ dùng tín hiệu ngoài mẫu; chế độ dưới ngưỡng mẫu được đánh dấu dùng trọng số chung (tests/unit/test_regime_learning.py) [S3]
- [x] T184 Viết test truyền ngữ cảnh: chỉ cách tổng hợp khai báo `needs_extras = True` nhận thêm chế độ và tham số; `weighted_vote` và plugin cũ chạy như trước, `regime` để trống (tests/unit/test_forecasting.py) [S3]
- [x] T185 Viết test giải thích: có chế độ thì nêu tên chế độ ở hai ngôn ngữ (tiêu chí 4); không có thì giữ nguyên văn cũ (tests/unit/test_explain.py) [S3]
- [x] T186 Viết test báo cáo chung: ba cách tổng hợp dùng cùng tập ngày và cùng tín hiệu (tiêu chí 1); mỗi cách được tính vào số biến thể đã thử; cách mới không tốt hơn thì cấu hình gốc không đổi (tiêu chí 2); có tuyên bố miễn trừ (tests/integration/test_aggregator_comparison.py) [S3]
- [x] T289 Thêm `meta_model` và `regime_weighted` vào danh sách cách tổng hợp, trạng thái tắt (tests/integration/test_cli_plugins.py) [S3]
- [x] T290 Cho golden test ghi cả hai cách tổng hợp mới với tham số cố định; hiện test chỉ ghi cách đang bật (tests/golden/test_golden.py) [S3]
- [x] T291 Thêm `core/regime.py`, `backtest/meta_learning.py`, `backtest/regime_learning.py` vào danh sách hàm thuần (tests/unit/test_architecture.py) [S3]
- [x] T187 Xác nhận T175 đến T186, T289, T290 thất bại; T291 là test bảo vệ (không sửa file) [S3]
- [x] T188 Viết migration cột `regime` (src/stock_analysis/adapters/storage/sqlite/migrations/0014_regime.sql) [S3]
- [x] T189 Thêm trường `regime` vào `Forecast` (src/stock_analysis/core/models.py) [S3]
- [x] T190 Ghi và đọc `regime` (src/stock_analysis/adapters/storage/sqlite/forecasts.py) [S3]
- [x] T191 Viết hàm nhận diện chế độ (src/stock_analysis/core/regime.py) [S3]
- [x] T192 Mô tả `needs_extras` trong cổng `Aggregator` (src/stock_analysis/core/ports.py) [S3]
- [x] T193 Tính chế độ và truyền ngữ cảnh cho cách tổng hợp nào cần (src/stock_analysis/core/forecasting.py) [S3]
- [x] T194 Viết cách tổng hợp `meta_model` (src/stock_analysis/aggregators/meta_model.py) [S3]
- [x] T195 Viết cách tổng hợp `regime_weighted` (src/stock_analysis/aggregators/regime_weighted.py) [S3]
- [x] T196 Viết học meta-model từ tín hiệu ngoài mẫu (src/stock_analysis/backtest/meta_learning.py) [S3]
- [x] T197 Viết học trọng số theo chế độ (src/stock_analysis/backtest/regime_learning.py) [S3]
- [x] T198 Gọi hai phần học trên trong hàm tái học dùng chung (src/stock_analysis/backtest/refit.py) [S3]
- [x] T199 Truyền ngữ cảnh khi tổng hợp lại tín hiệu bằng `recombine` (src/stock_analysis/backtest/ablation.py) [S3]
- [x] T200 Thêm tên chế độ và chuỗi báo cáo tiếng Việt (src/stock_analysis/locales/vi.yaml) [S3]
- [x] T201 Thêm chuỗi tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S3]
- [x] T202 Nêu chế độ trong giải thích khi có (src/stock_analysis/core/explain.py) [S3]
- [x] T203 Thêm đầu ra mẫu của hai cách tổng hợp mới; các dòng cũ giữ nguyên (tests/golden/expected.json) [S3]
- [x] T204 Viết báo cáo chung cho ba cách tổng hợp (src/stock_analysis/reporting/aggregator_report.py) [S3]
- [x] T205 Khi file phủ dùng cách tổng hợp mới, tổng hợp lại cùng bộ tín hiệu bằng cả ba cách, ghi báo cáo chung và số biến thể (src/stock_analysis/pipeline/backtest_extras.py) [S3]
- [x] T206 Kiểm story US3 và đối chiếu 6 tiêu chí (không sửa file) [S3]

---

## Phase 6: US5 – Dashboard đầy đủ (P5)

**Kiểm độc lập**: mở từng trang mới ở hai ngôn ngữ với dữ liệu mẫu nhiều tháng.

- [x] T207 Thêm dữ liệu mẫu nhiều tháng: challenger, trạng thái học, báo cáo, backtest (tests/helpers/web_world.py) [S5]
- [x] T208 Viết test dữ liệu trang lịch sử: lọc theo mã và khoảng ngày, dự báo cạnh kết quả thực, dòng chưa đáo hạn ghi rõ (tiêu chí 1) (tests/unit/test_web_history.py) [S5]
- [x] T209 Viết test dữ liệu trang so sánh: chênh lệch, khoảng tin cậy, số phiên shadow, câu lưu ý h20 (tiêu chí 2); số phiên shadow bằng đúng số mà cổng promotion đếm, kể cả khi challenger học máy có dự báo trước lúc bản mô hình đầu có hiệu lực (T306); chưa đủ mẫu thì nói rõ (tests/unit/test_web_comparison.py) [S5]
- [x] T210 Viết test dữ liệu trang trọng số theo từng khung và mốc học (tests/unit/test_web_weights.py) [S5]
- [x] T211 Viết test báo cáo tuần và tháng có phần champion–challenger; file và trang web dùng cùng dữ liệu (tests/unit/test_periodic_report.py) [S5]
- [x] T212 Viết test dữ liệu danh sách và chi tiết backtest; mã lạ trả “không tìm thấy”, không đọc được file ngoài thư mục báo cáo (tests/unit/test_web_backtests.py) [S5]
- [x] T213 Viết test mọi trang mới ở `vi` và `en`: không thiếu bản dịch (tiêu chí 3), có tuyên bố miễn trừ (tiêu chí 4), cần đăng nhập, không có nút, form hay đường dẫn ghi cho duyệt và promotion (tiêu chí 5) (tests/integration/test_web_app.py) [S5]
- [x] T214 Viết test API đọc lịch sử và so sánh: có phân trang, cần đăng nhập, từ chối phương thức ghi (tests/integration/test_web_api.py) [S5]
- [x] T215 Viết test trang Chờ duyệt hiện challenger đủ điều kiện kèm lệnh `sa promote` để chép (tests/unit/test_web_views.py) [S5]
- [x] T216 Xác nhận T208 đến T215 thất bại (không sửa file) [S5]
- [x] T217 Thêm chuỗi tiếng Việt cho các trang mới (src/stock_analysis/locales/vi.yaml) [S5]
- [x] T218 Thêm chuỗi tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S5]
- [x] T219 Thêm hình SVG cho lịch sử và trọng số (src/stock_analysis/reporting/figures.py) [S5]
- [x] T220 Viết dữ liệu trang lịch sử (src/stock_analysis/web/history.py) [S5]
- [x] T221 Viết dữ liệu trang so sánh, dùng lại `backtest/comparison.py` và hàm đếm phiên shadow ở T306 (src/stock_analysis/web/comparison.py) [S5]
- [x] T222 Viết dữ liệu trang trọng số (src/stock_analysis/web/weights.py) [S5]
- [x] T223 Tách dữ liệu báo cáo để dùng chung, thêm phần champion–challenger (src/stock_analysis/reporting/periodic_report.py) [S5]
- [x] T224 Viết dữ liệu trang báo cáo tuần và tháng (src/stock_analysis/web/periodic.py) [S5]
- [x] T225 Viết dữ liệu trang backtest (src/stock_analysis/web/backtests.py) [S5]
- [x] T226 Tạo trang lịch sử (src/stock_analysis/web/templates/history.html.j2) [S5]
- [x] T227 Tạo trang so sánh (src/stock_analysis/web/templates/comparison.html.j2) [S5]
- [x] T228 Tạo trang trọng số (src/stock_analysis/web/templates/weights.html.j2) [S5]
- [x] T229 Tạo trang báo cáo tuần và tháng (src/stock_analysis/web/templates/periodic.html.j2) [S5]
- [x] T230 Tạo trang danh sách backtest (src/stock_analysis/web/templates/backtests.html.j2) [S5]
- [x] T231 Tạo trang chi tiết backtest (src/stock_analysis/web/templates/backtest.html.j2) [S5]
- [x] T232 Thêm mục menu (src/stock_analysis/web/templates/base.html.j2) [S5]
- [x] T233 Thêm hàm dựng các trang mới (src/stock_analysis/web/render.py) [S5]
- [x] T234 Thêm đường dẫn các trang mới (src/stock_analysis/web/app.py) [S5]
- [x] T235 Thêm endpoint đọc lịch sử và so sánh (src/stock_analysis/web/api.py) [S5]
- [x] T236 Đưa challenger đủ điều kiện vào dữ liệu Chờ duyệt (src/stock_analysis/web/views.py) [S5]
- [x] T237 Hiện challenger đủ điều kiện và lệnh `sa promote` (src/stock_analysis/web/templates/approvals.html.j2) [S5]
- [x] T238 Ghi các trang và endpoint mới (specs/002-daily-evaluation-dashboard/contracts/dashboard.md) [S5]
- [x] T239 Kiểm story US5, gồm `test_web_performance.py`, và đối chiếu 5 tiêu chí (không sửa file) [S5]

---

## Phase 7: US4 – Bối cảnh thị trường và dữ liệu cơ bản (P4)

Không story nào phụ thuộc phase này. Có thể làm sớm hơn, ngay sau Phase 1; khi đó đổi số migration theo quy tắc ở plan.

**Kiểm độc lập**: chạy một phiên có và không có nguồn bổ sung; cả hai đều không lỗi.

- [x] T240 Khảo sát nguồn miễn phí cho khối ngoại, tự doanh, thỏa thuận, độ rộng toàn sàn và chỉ tiêu quý: có dữ liệu không, có ngày công bố không, giới hạn truy cập. Mục nào không kiểm chứng được thì ghi “chưa xác nhận” và coi như không có nguồn (specs/003-ml-ensemble-promotion/research.md) [S4]
- [x] T241 Viết test migration `0015`: ba bảng mới; `fundamentals_quarterly` bắt buộc có `report_date`; dữ liệu cũ giữ nguyên (tests/contract/test_migrator_0015.py) [S4]
- [x] T242 Đổi số phiên bản schema thành 15 (tests/unit/test_migrator.py) [S4]
- [x] T243 Viết test cắt theo ngày phân tích: số liệu công bố sau ngày đó không thấy được (tiêu chí 1); số liệu quý bị sửa sau đó không đổi phân tích của ngày cũ (tests/lookahead/test_extra_data.py) [S4]
- [x] T244 Viết test kho dữ liệu bổ sung: lưu, đọc lại, nạp lại không tạo dòng trùng (tests/contract/test_repository_extra_data.py) [S4]
- [x] T245 Viết test `market_context`: xu hướng chỉ số, độ rộng toàn sàn, khối ngoại tích lũy; thiếu phần nào bỏ phần đó, thiếu hết thì không cho tín hiệu; không tính độ rộng từ 5 mã pilot (tests/unit/test_analyzer_market_context.py) [S4]
- [x] T246 Viết test `fundamental`: không có tín hiệu h5 (tiêu chí 3); mã ít dữ liệu thì bỏ riêng mã đó (tiêu chí 4); định giá, tăng trưởng, hiệu quả vốn khớp phép tính tay (tests/unit/test_analyzer_fundamental.py) [S4]
- [x] T247 Viết test nạp dữ liệu: không có nguồn hoặc nguồn lỗi thì pipeline không lỗi, có `extra_data_missing` (tiêu chí 2); số liệu không có ngày công bố bị bỏ, ghi lý do (tiêu chí 5); mặc định tắt thì không gọi nguồn (tests/integration/test_extra_data.py) [S4]
- [x] T248 Viết test dấu vân tay: chỉ đổi khi phương pháp đang bật có dùng dữ liệu bổ sung; các trường hợp khác giữ mã cũ (tests/unit/test_fingerprint.py) [S4]
- [x] T249 Viết bộ test chung cho nguồn dữ liệu bổ sung bằng phản hồi mẫu: đọc đúng, thiếu trường, sai định dạng, bị từ chối truy cập (tests/contract/test_extra_data_source.py) [S4]
- [x] T250 Viết test cấu hình nguồn bổ sung: mặc định tắt, không đổi `model_spec_version`; tham số của `market_context` và `fundamental` có mặc định, từ chối khóa lạ (tests/unit/test_config_schema.py) [S4]
- [x] T292 Thêm `market_context` và `fundamental` vào các danh sách phương pháp, trạng thái tắt (tests/integration/test_cli_plugins.py) [S4]
- [x] T293 Cho bộ test chung cấp dữ liệu bổ sung mẫu cho hai phương pháp mới; `fundamental` chỉ phải có tín hiệu h20 (tests/lookahead/test_analyzers.py) [S4]
- [x] T294 Cho golden test ghi hai phương pháp mới với dữ liệu bổ sung cố định (tests/golden/test_golden.py) [S4]
- [x] T295 Thêm `core/extra_data.py` vào danh sách hàm thuần, thêm hai phương pháp mới vào danh sách không được import lẫn nhau (tests/unit/test_architecture.py) [S4]
- [x] T251 Xác nhận T241 đến T250, T292, T294 thất bại; T293 và T295 là test bảo vệ (không sửa file) [S4]
- [x] T252 Viết migration ba bảng (src/stock_analysis/adapters/storage/sqlite/migrations/0015_extra_data.sql) [S4]
- [x] T253 Viết kiểu dữ liệu và hàm cắt theo ngày phân tích (src/stock_analysis/core/extra_data.py) [S4]
- [x] T254 Thêm cổng kho và cổng nguồn dữ liệu bổ sung (src/stock_analysis/core/ports.py) [S4]
- [x] T255 Viết kho dữ liệu bổ sung (src/stock_analysis/adapters/storage/sqlite/extra_data.py) [S4]
- [x] T256 Ghép kho trên vào `SqliteRepository` (src/stock_analysis/adapters/storage/sqlite/repository.py) [S4]
- [x] T257 Thêm dữ liệu bổ sung đã cắt vào `AnalysisContext` (src/stock_analysis/core/context.py) [S4]
- [x] T258 Đưa dữ liệu bổ sung vào dấu vân tay khi phương pháp có dùng (src/stock_analysis/core/fingerprint.py) [S4]
- [x] T259 Đọc dữ liệu bổ sung và truyền vào ngữ cảnh khi phân tích (src/stock_analysis/pipeline/analyze.py) [S4]
- [x] T260 Truyền dữ liệu bổ sung vào ngữ cảnh khi backtest, cùng hàm cắt với vận hành (src/stock_analysis/backtest/engine.py) [S4]
- [x] T266 Thêm cấu hình nguồn bổ sung, mặc định tắt; thêm kiểu tham số của hai phương pháp mới vào `BUILTIN_ANALYZER_PARAMS` (src/stock_analysis/config/schema.py) [S4]
- [x] T261 Viết phương pháp `market_context` (src/stock_analysis/analyzers/market_context.py) [S4]
- [x] T262 Viết phương pháp `fundamental` (src/stock_analysis/analyzers/fundamental.py) [S4]
- [x] T263 Thêm mẫu câu tiếng Việt cho mã lý do của hai phương pháp (src/stock_analysis/locales/vi.yaml) [S4]
- [x] T264 Thêm mẫu câu tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S4]
- [x] T265 Thêm đầu ra mẫu của hai phương pháp; các dòng cũ giữ nguyên (tests/golden/expected.json) [S4]
- [x] T267 Thêm mục cấu hình nguồn bổ sung ở T266 (config/default.yaml) [S4]
- [x] T268 Thêm mục trên vào hợp đồng (specs/001-trend-forecast-poc/contracts/config.md) [S4]
- [x] T269 Viết phần nạp dữ liệu bổ sung; thiếu thì chỉ cảnh báo (src/stock_analysis/pipeline/extra_data.py) [S4]
- [x] T270 **(bỏ qua: chưa có nguồn được xác nhận, xem `research.md`)** Viết adapter cho nguồn chọn ở T240. Không có nguồn đạt yêu cầu thì ghi lý do vào `research.md`, không tạo file, và tick kèm chữ “bỏ qua” (src/stock_analysis/adapters/datasource/<nguồn>_extra.py) [S4]
- [x] T271 Nối nguồn và phần nạp vào pipeline (src/stock_analysis/cli/composition.py) [S4]
- [x] T272 Kiểm story US4 và đối chiếu 5 tiêu chí (không sửa file) [S4]

---

## Phase 8: Tài liệu và kiểm cuối

- [x] T273 Ghi phần học mô hình, meta-model, trọng số theo chế độ, tái học cho challenger (specs/002-daily-evaluation-dashboard/contracts/learning.md) [S2]
- [x] T274 Ghi CUSUM, bảng mức cảnh báo, chống gửi trùng (specs/002-daily-evaluation-dashboard/contracts/monitoring.md) [S6]
- [x] T296 Ghi phần mở rộng của `sa monitor`, `sa health`, `sa config`, `sa refit`, `sa state` (specs/001-trend-forecast-poc/contracts/cli.md) [S6]
- [x] T275 Ghi `needs_extras`, loại plugin `notifier`, các trường mới của `AnalysisContext` (specs/001-trend-forecast-poc/contracts/plugins.md) [S3]
- [x] T276 Hướng dẫn viết cách tổng hợp cần ngữ cảnh và kênh gửi (docs/plugins.md) [S3]
- [x] T277 Hướng dẫn vận hành: sao lưu trước khi nâng schema; đăng ký thí nghiệm, bật challenger, promotion, quay lại champion cũ; kiểm spec của champion trước khi triển khai và cách xử lý khi lệch với bản đã duyệt; hiệu chỉnh CUSUM và làm lại khi đổi champion; CUSUM chỉ bật được safe mode khi champion bật tự học; bật thông báo, và giới hạn là chỉ `sa run loop` gửi, máy chủ ngừng thì không gửi được (docs/operations.md) [S1]
- [x] T278 Thêm các lệnh mới (README.md) [S1]
- [x] T279 Ghi thay đổi của phase; nêu schema mới và các phần mặc định tắt (CHANGELOG.md) [S1]
- [x] T280 Kiểm cuối toàn bộ; xác nhận mã ghim của champion và `uv.lock` không đổi, các dòng cũ của `expected.json` chỉ khác ở `forecast.version` (không sửa file) [S1]
- [x] T281 Ghi kết quả từng story, số đo hiệu năng, chỗ lệch so với plan, phần chưa nghiệm thu được và việc chủ dự án cần làm (specs/003-ml-ensemble-promotion/implement-report.md) [S1]

---

## Phụ thuộc

| Phần | Cần xong trước | Ghi chú |
|---|---|---|
| Phase 1 | T001, T002 | Chặn mọi story |
| US1 | Phase 1 | 2A → 2B → 2C → 2D |
| US6 | US1 | Giám sát champion theo phiên và cùng sửa `composition.py`, `run.py`; giao sớm vì SC-004 cần 30 ngày chạy thật |
| US2 | US1 | Chạy như một challenger |
| US3 | US2 | Cần tín hiệu ngoài mẫu và cách học của US2 |
| US5 | US1, US2 | Hiện so sánh, trọng số và chỉ số mô hình |
| US4 | Phase 1 | Độc lập; độ rộng toàn sàn chỉ bổ sung cho US3 khi có |
| Phase 8 | Mọi story | |

Không làm song song hai task cùng sửa một file, nhất là `composition.py`, `config/schema.py`, `ports.py`, `repository.py`, `refit.py` và hai file `locales/`.

## Tiêu chí chấp nhận nằm ở task nào

| Story | Tiêu chí → task test |
|---|---|
| US1 | 1 → T056; 2 → T058; 3 → T043; 4 → T073; 5 → T075; 6 → T058; 7 → T043; 8 → T073; 9 → T073; 10 → T073 |
| US2 | 1 → T142; 2 → T156; 3 → T152; 4 → T155; 5 → T141, T155 |
| US3 | 1 → T186; 2 → T186; 3 → T181, T183; 4 → T184, T185; 5 → T178; 6 → T177 |
| US4 | 1 → T243; 2 → T247; 3 → T246; 4 → T246; 5 → T247 |
| US5 | 1 → T208; 2 → T209; 3 → T213; 4 → T213; 5 → T213 |
| US6 | 1 → T085; 2 → T085; 3 → T107; 4 → T107; 5 → T107; 6 → T103, T104, T107; 7 → T102; 8 → T130, T131; 9 → T107 |

## File trong plan chưa có task sửa riêng

Plan ghi “rà từng lần đọc dự báo” cho các file sau: `pipeline/scorecard.py`, `pipeline/drift.py`, `pipeline/report.py`, `pipeline/explain.py`, `pipeline/session_state.py`, `reporting/daily_report.py`, và phần US1 của `pipeline/learn.py`, `web/views.py`.

Các hàm đọc mặc định chỉ trả champion (T028, T029) nên có thể không phải sửa. T042 rà cả tám file; chỉ khi có chỗ lẫn challenger mới thêm task sửa.

## Chỗ đang dừng (2026-12-26)

Mọi task đã xong. Cả bộ test xanh, không còn test nào đánh dấu `xfail`. Cách kiểm và số đo ở [implement-report.md](./implement-report.md).

T059, T078, T159 và T187 được xác nhận sau khi code đã viết: gỡ phần code tương ứng trên một bản sao rồi chạy lại test. Test đỏ vì thiếu đúng phần code đó.

Việc còn lại thuộc chủ dự án, xem bảng cuối file.

Hai điểm còn mở:

- **Trước lần promotion đầu tiên có bật tự học:** với `weighted_vote`, số so sánh của `sa backtest --overlay` vẫn dùng trọng số ban đầu, chưa tính phần tự học. Với `meta_model` và `regime_weighted`, số này đã dùng tham số học được.
- **Báo cáo backtest chính của hai cách tổng hợp mới:** engine chưa có tham số học nên `report.md` đo bằng bỏ phiếu. Kết quả thật của cách mới nằm ở `aggregators.md`, `learning_report.md` và phần so với champion. Nên thêm một dòng giải thích vào `report.md`.

## Việc của chủ dự án

Các việc này **cố ý không có checkbox**, vì agent không làm thay được và không nên chặn cổng “mọi task đã tick”.

| # | Việc | Khi nào | Trạng thái |
|---|---|---|---|
| C1 | Xác nhận Phase 2 đạt nghiệm thu, kèm bằng chứng (14 phiên liên tục, một chu kỳ tái học được duyệt, ablation trên dữ liệu thật) | Trước C3; **chặn C3–C8**, không chặn việc viết code | Chưa xác nhận |
| C2 | Trả lời câu 2–4 ở cuối plan (δ, cách đếm biến thể, bảng mức cảnh báo) | Bảng mức: trước T017. δ: trước khi đăng ký thí nghiệm đầu tiên | Tạm dùng đề xuất của plan |
| C3 | Sao lưu dữ liệu thật, thử migration trên bản sao, rồi mới chạy trên bản thật | Trước khi chạy code mới trên dữ liệu thật; `sa run` tự nâng schema khi chạy | Chưa làm |
| C4 | Chạy `sa monitor calibrate` | Sau C3, khi US6 xong | Chưa làm |
| C5 | Đăng ký thí nghiệm, chạy backtest, bật challenger thật đầu tiên, duyệt bản mô hình đầu | Sau US2 (SC-001, SC-005) | Chưa làm |
| C6 | Nếu muốn dùng thông báo: đặt biến môi trường, bật kênh, thử một tin | Sau US6 (SC-003) | Chưa làm |
| C7 | Theo dõi 30 ngày liên tục, ít nhất 99% phiên thành công | Sau C4 (SC-004) | Chưa làm |
| C8 | Xem kết quả 60 phiên thật đã chấm, giải thích chỗ lệch khỏi dải kỳ vọng; không kết luận có lợi thế | Khi đủ phiên (SC-002) | Chưa làm |
