# Tasks: Học máy, tổng hợp nâng cao và promotion mô hình (Phase 3)

**Đầu vào**: [spec.md](./spec.md), [plan.md](./plan.md). Tính năng gốc: [features.md](../../docs/features.md).

## Cách đọc

Mẫu một task: `- [ ] T### <việc> (<file>) [S#]`. `S1`–`S6` là User Story 1–6 của spec.

- **Thứ tự làm theo vị trí trong file.** Mã task chỉ để tham chiếu.
- **Mỗi task chỉ sửa một file** (một file có thể được sửa ở nhiều task). Task ghi “không sửa file” chỉ chạy lệnh hoặc kiểm tra.
- **Test đứng trước code.** Sau mỗi nhóm test có task “xác nhận thất bại”: test phải thất bại vì **chưa có code**, không phải vì gõ sai hay thiếu dữ liệu mẫu.
- Mỗi phase xong khi `uv run python scripts/check.py` đạt (ruff, mypy, test docstring, test chặn `noqa`, độ phủ ≥ 80%).
- “Phase N” trong file này là nhóm task. Phase 2 của dự án (spec 002) luôn viết là “spec 002”.
- Tên file và đường dẫn do spec 002 tạo (`<web>`, `learning/`, hàm tái học, nơi đăng ký thí nghiệm) là **dự kiến**. Task “Đối chiếu bảng giao diện” ở Phase 0 chốt tên thật; nếu khác, sửa đường dẫn trong file này trước khi làm tiếp. Trong file này, `<web>` viết đầy đủ là `src/stock_analysis/adapters/web/`.
- Task đổi cấu hình luôn đi theo bộ bốn: test → `schema.py` → `config/default.yaml` → `contracts/config.md`. Hai file này phải khớp từng khóa (test `test_default_yaml_is_valid_and_matches_the_contract`), nên chạy kiểm tra sau khi xong cả bộ, không chạy giữa chừng.
- Task ⏳ là việc của chủ dự án (ghi vào cơ sở dữ liệu thật, gửi tin thật, chọn tham số, chờ thời gian thật). Xem “Việc chờ chủ dự án” cuối file.
- Quyết định kỹ thuật (#1–#11), bảng dữ liệu và cấu hình nằm ở [plan.md](./plan.md). Task không chép lại.

**Nếu cổng ở Phase 0 chưa đạt: dừng, không tick task nào sau đó.**

---

## Phase 0: Kiểm tra cổng bắt đầu

**Mục đích**: không viết mã trên giao diện đoán sai. Chưa xong Phase 0 thì chưa làm Phase 1.

- [ ] T001 Kiểm điều kiện a–f ở `requirements.md` mục 12.1 với `implement-report.md` và `tasks.md` của spec 002; ghi kết luận “đạt/chưa đạt” và dừng nếu chưa đạt (không sửa file) [S1]
- [ ] T002 Đối chiếu từng dòng bảng “Giao diện của Phase 2 mà plan này giả định” với code đã có; sửa tên, đường dẫn thật vào plan, dòng nào khác giả định thì ghi rõ (specs/003-ml-ensemble-promotion/plan.md) [S1]
- [ ] T003 Ghi số migration kế tiếp `NN` và xem Phase 2 đã dựng lại bảng `forecasts` chưa; nếu rồi thì ghi cách gộp vào một lần dựng lại (specs/003-ml-ensemble-promotion/plan.md) [S1]
- [ ] T004 Chạy `uv run python scripts/check.py` trên nhánh hiện tại, ghi kết quả gốc (số test, độ phủ) để so sau mỗi phase (không sửa file) [S1]

---

## Phase 1: Nền chung cho challenger — kiểu dữ liệu và bảng `forecasts`

**Mục đích**: `forecasts` nhận `role = 'challenger'` mà không làm hỏng dự báo thật (không tạo lại được). **Rủi ro cao nhất của spec này; làm trong commit riêng.**

- [ ] T005 Viết test kiểu dữ liệu: `Forecast.role` nhận `challenger`, `challenger` bắt buộc có `experiment_id`, `champion` không có; `regime` tùy chọn; `ChallengerSpec`, `ChallengerSnapshot`, `PromotionCheck`, `Promotion` bất biến (tests/unit/test_models_phase3.py) [S1]
- [ ] T006 Xác nhận test T005 thất bại vì chưa có kiểu (không sửa file) [S1]
- [ ] T007 Sửa `Forecast`: `role` nhận `challenger`, thêm `experiment_id`, `regime` (src/stock_analysis/core/models.py) [S1]
- [ ] T008 Thêm `ChallengerSpec`, `ChallengerSnapshot`, `PromotionCheck`, `Promotion` (src/stock_analysis/core/models.py) [S1]
- [ ] T009 Sao lưu file DB thật sang thư mục ngoài repo, rồi tạo một **bản sao** để thử migration (không sửa file) [S1]
- [ ] T010 Viết test migration `forecasts`: dựng DB có dự báo thật, migrate, so số dòng, thứ tự `rowid`, kết quả view `scoring_forecasts` trước và sau; trigger bất biến còn hiệu lực; `challenger` không có `experiment_id` bị từ chối (tests/contract/test_forecast_roles_migration.py) [S1]
- [ ] T011 Xác nhận test T010 thất bại vì chưa có migration (không sửa file) [S1]
- [ ] T012 Viết migration dựng lại `forecasts` (thêm `role = 'challenger'`, `experiment_id`, `regime`), dựng lại index, trigger bất biến, view `scoring_forecasts`; copy nguyên dữ liệu giữ thứ tự `rowid` (src/stock_analysis/adapters/storage/sqlite/migrations/00NN_forecast_roles.sql) [S1]
- [ ] T013 Cập nhật số phiên bản schema mong đợi (tests/unit/test_migrator.py) [S1]
- [ ] T014 Chạy migration trên bản sao DB thật, so số dòng, `rowid` và view với bản gốc; lệch thì dừng và sửa SQL (không sửa file) [S1]
- [ ] T015 Viết test: mọi hàm đọc của repository dự báo có tham số `role` mặc định `champion`; dự báo challenger không xuất hiện trong truy vấn mặc định; tín hiệu challenger chỉ đọc qua `forecast_signals` (tests/contract/test_forecast_role_filter.py) [S1]
- [ ] T016 Xác nhận test T015 thất bại (không sửa file) [S1]
- [ ] T017 Thêm tham số `role` (mặc định `champion`) vào mọi hàm đọc, ghi `experiment_id` và `regime` (src/stock_analysis/adapters/storage/sqlite/forecasts.py) [S1]
- [ ] T018 Chạy bộ test cũ của dự báo, báo cáo, scorecard để chắc hành vi champion không đổi (không sửa file) [S1]

---

## Phase 2: US1 – Challenger, so sánh và promotion (đợt A)

**Mục đích**: thử mô hình mới an toàn; promotion qua bốn điều kiện và người duyệt.

### Cấu hình

- [ ] T019 Viết test: `champion_challenger` (`max_challengers` 3, `min_shadow_sessions` 60, `margin` 0, `approver`) có mặc định, từ chối giá trị sai, khóa lạ bị từ chối; `model_spec_version` không đổi khi chỉ đổi mục này (tests/unit/test_config_schema.py) [S1]
- [ ] T020 Thêm `ChampionChallengerConfig` (src/stock_analysis/config/schema.py) [S1]
- [ ] T021 Thêm mục `champion_challenger` (config/default.yaml) [S1]
- [ ] T022 Thêm cùng mục vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S1]

### Phần ghi đè cấu hình (overlay)

- [ ] T023 Viết test overlay: gộp dict theo khóa, list thay cả danh sách; chỉ nhận `analyzers`, `aggregator`, `indicators`; ghi đè `labels`, `universe`, `analysis`, `quality`, `data_source`, `corporate_actions`, `backtest` bị từ chối; champion hiện hành = cấu hình gốc ⊕ promotion có `effective_session` ≤ phiên đang chạy; `config_version` tính trên cấu hình đã gộp (tests/unit/test_overlay.py) [S1]
- [ ] T024 Xác nhận test T023 thất bại vì chưa có code (không sửa file) [S1]
- [ ] T025 Viết `merge_overlay`, `forbidden_keys`, `effective_config(base, promotions, session)` (src/stock_analysis/core/overlay.py) [S1]

### Bảng và repository của challenger

- [ ] T026 Thêm cổng `ChallengerRepository` (spec, snapshot, promotion; chỉ thêm) (src/stock_analysis/core/ports.py) [S1]
- [ ] T027 Viết test contract: `challenger_specs` chỉ sửa `stopped_at`, `stop_reason` một lần; overlay không đổi được; `challenger_snapshots` và `model_promotions` chỉ thêm, trigger chặn sửa xóa; thêm challenger với thí nghiệm `exploration`, đã đóng hoặc không có bị từ chối; challenger thứ 4 khi đang có 3 bị từ chối, dừng một cái rồi bật được (tests/contract/test_repository_challengers.py) [S1]
- [ ] T028 Xác nhận test T027 thất bại vì chưa có bảng (không sửa file) [S1]
- [ ] T029 Viết migration `challenger_specs`, `challenger_snapshots`, `model_promotions` kèm trigger (src/stock_analysis/adapters/storage/sqlite/migrations/00NN_champion_challenger.sql) [S1]
- [ ] T030 Viết repository challenger (src/stock_analysis/adapters/storage/sqlite/challengers.py) [S1]
- [ ] T031 Gắn repository challenger vào repository chung (src/stock_analysis/adapters/storage/sqlite/repository.py) [S1]
- [ ] T032 Cập nhật số phiên bản schema mong đợi (tests/unit/test_migrator.py) [S1]

### So sánh cặp và kiểm tra không kém hơn

- [ ] T033 Viết test `paired`: chênh Brier theo cặp (mã, ngày dự báo, khung) cho từng khung; khoảng tin cậy block bootstrap lấy từ `backtest.bootstrap.confidence`; chỉ tính dự báo `live_eligible = 1` và `created_at ≥ registered_at`; dự báo trước đăng ký, dự báo chạy bù, dự báo `live_eligible = 0` không vào; không kém hơn khi cận dưới ≥ −δ (tests/unit/test_paired_compare.py) [S1]
- [ ] T034 Xác nhận test T033 thất bại (không sửa file) [S1]
- [ ] T035 Viết `paired_improvement`, `non_inferior` (src/stock_analysis/backtest/paired.py) [S1]

### Bốn điều kiện promotion

- [ ] T036 Viết test bảng chân trị bốn điều kiện: thiếu một điều kiện thì từ chối và nêu đúng điều kiện nào thiếu; có `alert` đang mở thì thiếu (c), `warn`/`info` thì không; cùng dữ liệu, `n_variants` tăng thì ngưỡng ý nghĩa giảm theo α / `n_variants`; cửa sổ khóa không bao giờ dùng ở (a); (b) cần ≥ `min_shadow_sessions` phiên (tests/unit/test_promotion_rules.py) [S1]
- [ ] T037 Xác nhận test T036 thất bại (không sửa file) [S1]
- [ ] T038 Viết `evaluate_conditions(...)` trả bốn điều kiện (đạt/thiếu, số liệu, lý do) và kết luận chung (src/stock_analysis/core/promotion.py) [S1]

### Chạy shadow trong pipeline

- [ ] T039 Viết helper dữ liệu mẫu nhiều tháng và challenger đã chạy shadow (tests/helpers/challenger_world.py) [S1]
- [ ] T040 Viết test tích hợp shadow: challenger ném lỗi thì champion vẫn lưu, báo cáo chính giống từng byte lần chạy không có challenger, có dòng `shadow` `failed`; dự báo challenger lưu `role = 'challenger'`, không vào báo cáo chính; bật challenger chưa gắn thí nghiệm đã đăng ký bị từ chối; bật challenger với thí nghiệm đăng ký trước khi có `champion_challenger.margin` (không có khóa này trong `registered_thresholds`) bị từ chối, thông báo bảo đăng ký thí nghiệm mới, vì δ của thí nghiệm đó chưa được khóa (tests/integration/test_shadow_pipeline.py) [S1]
- [ ] T041 Xác nhận test T040 thất bại vì chưa có code (không sửa file) [S1]
- [ ] T042 Viết bật/tắt challenger (kiểm thí nghiệm, tối đa 3; từ chối thí nghiệm thiếu `champion_challenger.margin` trong `registered_thresholds`), dựng mô hình từ overlay, chạy shadow một mã (src/stock_analysis/pipeline/challengers.py) [S1]
- [ ] T043 Sau khi champion lưu xong, chạy từng challenger trong `try/except` riêng; lỗi chỉ ghi dòng `shadow` của mã đó (src/stock_analysis/pipeline/analyze.py) [S1]
- [ ] T044 Viết test bảo vệ: có challenger đang chạy thì `sa report`, `SessionState`, scorecard và nội dung thông báo cho kết quả giống hệt khi không có challenger; test này phải xanh ngay sau T043 (tests/integration/test_champion_isolation.py) [S1]

### Chấm điểm và chụp so sánh hằng ngày

- [ ] T045 Viết test: bước `evaluate` chấm cả dự báo challenger, ghi `challenger_snapshots` mỗi ngày và mỗi khung (chênh lệch, khoảng tin cậy, số phiên); chạy lại cùng ngày không sinh dòng trùng (tests/integration/test_challenger_snapshots.py) [S1]
- [ ] T046 Xác nhận test T045 thất bại (không sửa file) [S1]
- [ ] T047 Chấm dự báo challenger và ghi `challenger_snapshots` (src/stock_analysis/pipeline/evaluate.py) [S1]

### Đăng ký thí nghiệm có δ

δ chỉ được khóa khi nó nằm trong `registered_thresholds`. Nơi điền trường này là `thresholds_snapshot(config)` ở `pipeline/experiments.py` (`register_experiment` gọi hàm đó); lệnh CLI chỉ in ra nên không cần sửa. Khi thêm khóa mới vào snapshot, mọi thí nghiệm đăng ký trước đây không có khóa đó, và `compare_thresholds` đang coi khóa thiếu là khác biệt (backtest bị từ chối ở `pipeline/backtest.py`, hàm `_threshold_difference`). Vì vậy nhóm này gồm cả quy tắc tương thích ngược.

- [ ] T048 Viết test δ trong sổ thí nghiệm: (a) `thresholds_snapshot` có `champion_challenger.margin` và `champion_challenger.min_shadow_sessions`, và `register_experiment` lưu cả hai vào `registered_thresholds`; (b) sửa δ của thí nghiệm đã đăng ký (cập nhật `registered_thresholds`) bị trigger ở `0005_experiments.sql` chặn; (c) đổi δ trong cấu hình rồi chạy backtest của thí nghiệm đó thì `_threshold_difference` (`pipeline/backtest.py`) từ chối bằng `ConfigError` nêu `champion_challenger.margin`. Rà test cũ `test_the_snapshot_holds_every_threshold_and_the_phase_rule` xem có liệt kê tròn bộ khóa không, có thì thêm hai khóa mới (tests/unit/test_experiments.py) [S1]
- [ ] T049 Viết test tương thích ngược: dựng `registered` của một thí nghiệm cũ bằng dict **không có** hai khóa `champion_challenger.*`, dựng `current` bằng dict có sẵn hai khóa đó (không dựa vào `thresholds_snapshot`, để test thất bại khi chưa có quy tắc). Kiểm: (1) `compare_thresholds` không coi khóa mới thiếu ở bản đã đăng ký là khác biệt; (2) thí nghiệm cũ và `exploration` so với bản đăng ký cũ nhất vẫn qua `_threshold_difference`; (3) khóa cũ thiếu hoặc khác vẫn là khác biệt; (4) khóa mới có ở cả hai bên mà giá trị khác vẫn là khác biệt; (5) khóa lạ không thuộc danh sách khóa mới vẫn là khác biệt khi thiếu (tests/unit/test_experiments.py) [S1]
- [ ] T050 Xác nhận T048 và T049 thất bại vì chưa có code: ca (a), (c) và cả năm ca tương thích ngược phải đỏ. Ca (b) kiểm trigger có sẵn ở `0005_experiments.sql` nên có thể xanh ngay; đó là test bảo vệ, không phải lỗi (không sửa file) [S1]
- [ ] T051 Thêm `champion_challenger.margin` và `champion_challenger.min_shadow_sessions` vào `thresholds_snapshot` (src/stock_analysis/pipeline/experiments.py) [S1]
- [ ] T052 Sửa mục “Ngưỡng phải đăng ký trước backtest”: liệt kê thêm `champion_challenger.margin`, `champion_challenger.min_shadow_sessions`; ghi quy tắc tương thích ngược ở T053 (specs/001-trend-forecast-poc/contracts/config.md) [S1]
- [ ] T053 Quy tắc tương thích ngược: thêm hằng `ADDED_THRESHOLD_KEYS` (hai khóa trên) và sửa `compare_thresholds` để khóa thuộc danh sách này mà bản đã đăng ký không có thì **bỏ qua khi so**; không suy ra bằng mặc định, vì suy ra sẽ làm như δ đã được khóa. Mọi khóa khác giữ cách so cũ. Thí nghiệm cũ vẫn chạy backtest được nhưng không dùng được cho challenger (T042) (src/stock_analysis/pipeline/experiments.py) [S1]

### Promotion và báo cáo quyết định

- [ ] T054 Viết test báo cáo quyết định: có đủ bốn điều kiện, người duyệt, phiên hiệu lực; có đoạn cảnh báo h20 (60 phiên shadow chỉ khoảng 3 mẫu độc lập mỗi mã, bước shadow chỉ xác nhận “không hỏng”); ghi trọn file hoặc không ghi (tests/unit/test_promotion_report.py) [S1]
- [ ] T055 Xác nhận test T054 thất bại (không sửa file) [S1]
- [ ] T056 Tạo mẫu báo cáo quyết định promotion tiếng Việt (src/stock_analysis/reporting/templates/comparison_report.md.j2) [S1]
- [ ] T057 Viết `render_promotion_report` (src/stock_analysis/reporting/comparison_report.py) [S1]
- [ ] T058 Viết test tích hợp `sa promote`: không `--confirm` chỉ in bốn điều kiện; thiếu điều kiện thì từ chối, nêu đúng điều kiện; đủ điều kiện và `--confirm --note` ghi `model_promotions` đủ trường, thí nghiệm đóng `accepted`, ghi `result`; dự báo cũ không đổi; phiên cùng ngày vẫn champion cũ, phiên kế tiếp là champion mới; safe mode thì từ chối và không ghi gì; có `alert` mở thì từ chối ở (c) (tests/integration/test_promote_cli.py) [S1]
- [ ] T059 Xác nhận test T058 thất bại (không sửa file) [S1]
- [ ] T060 Viết `check_promotion` (bốn điều kiện, lấy `count_variants`) và `apply_promotion` (ghi `model_promotions`, đóng thí nghiệm, ghi báo cáo `reports/promotion/<promotion_id>.md`) (src/stock_analysis/pipeline/promote.py) [S1]
- [ ] T061 Viết lệnh `sa challenger start|stop|list|compare`, in so sánh kèm khoảng tin cậy và số phiên (src/stock_analysis/cli/commands/challenger.py) [S1]
- [ ] T062 Viết lệnh `sa promote --spec <id>` và `--confirm --note`; in đoạn YAML để đưa vào `config/local.yaml` (src/stock_analysis/cli/commands/promote.py) [S1]
- [ ] T063 Viết test `sa config show --effective [--date]` in cấu hình đã gộp overlay đúng theo ngày, không lộ khóa `token`/`password` (tests/integration/test_cli_config_db.py) [S1]
- [ ] T064 Thêm tùy chọn `--effective [--date]` (src/stock_analysis/cli/commands/config.py) [S1]
- [ ] T065 Dựng cấu hình theo phiên (champion ⊕ promotion) và danh sách challenger khi lắp ráp, đăng ký lệnh mới (src/stock_analysis/cli/composition.py) [S1]
- [ ] T066 Chạy toàn bộ test US1, `uv run python scripts/check.py`, rồi xem lại tiêu chí 1–10 của US1 (không sửa file) [S1]

---

## Phase 3: US2 – Phương pháp học máy `ml_classifier` (đợt B)

**Mục đích**: thêm một phương pháp học máy đã hiệu chỉnh, không rò rỉ, tái lập được. Cần hàm tái học, `learned_states` và calibrator của spec 002.

### Thư viện và ranh giới kiến trúc

- [ ] T067 Thêm `scikit-learn`; thêm `sklearn.*`, `scipy.*` vào `ignore_missing_imports` của mypy; thêm `learning.*` vào danh sách mypy chặt (pyproject.toml) [S2]
- [ ] T068 Chạy `uv sync` và kiểm tra `import sklearn` chạy được trên máy này (không sửa file) [S2]
- [ ] T069 Viết test kiến trúc: `core`, `analyzers`, `aggregators`, `backtest` không import `sklearn`, `httpx`, `smtplib`; `learning/` được import `sklearn` (tests/unit/test_architecture.py) [S2]

### Lưu mô hình (`.npz` + `.json`)

- [ ] T070 Viết test artifact: ghi rồi đọc lại cho cùng hệ số; băm hệ số làm tròn 10 chữ số ổn định; metadata có dữ liệu, tham số, seed, chỉ số, phiên bản thư viện (tests/unit/test_ml_artifact.py) [S2]
- [ ] T071 Xác nhận test T070 thất bại (không sửa file) [S2]
- [ ] T072 Viết đọc ghi `.npz` + `.json` và băm ổn định (src/stock_analysis/learning/ml_artifact.py) [S2]
- [ ] T073 Viết test model store: đường dẫn `data/artifacts/models/{analyzer_id}/{symbol}/{horizon}/{train_end}_{hash}.npz`, ghi trọn file hoặc không ghi, không ghi đè (tests/unit/test_model_store.py) [S2]
- [ ] T074 Viết `model_store` (src/stock_analysis/adapters/storage/model_store.py) [S2]

### Dựng mẫu học không rò rỉ

- [ ] T075 Viết helper dữ liệu mẫu cho ML: giá nhiều năm, nhãn, đủ ba lớp (tests/helpers/ml_world.py) [S2]
- [ ] T076 Viết test rò rỉ: với mọi mốc T, mọi mẫu train có `as_of + N ≤ T − embargo`; **đổi nhãn sau mốc T** thì băm mô hình không đổi; không dùng cửa sổ khóa (tests/lookahead/test_ml_leakage.py) [S2]
- [ ] T077 Xác nhận test T076 thất bại (không sửa file) [S2]
- [ ] T078 Viết dựng ma trận đặc trưng đúng thời điểm theo `split_segments`, nhãn từ `symbol_label_codes`, cắt mẫu bằng `last_training_position` (src/stock_analysis/learning/ml_dataset.py) [S2]

### Huấn luyện và hiệu chỉnh

- [ ] T079 Viết test trainer: hai lần huấn luyện cùng dữ liệu, cấu hình, seed cho cùng băm; xác suất ba lớp có tổng bằng 1; Brier sau hiệu chỉnh không tệ hơn trước trên đoạn validation; không hội tụ hoặc thiếu mẫu (< 400) thì trả kết quả “bỏ qua” kèm lý do, không ném lỗi (tests/unit/test_ml_trainer.py) [S2]
- [ ] T080 Xác nhận test T079 thất bại (không sửa file) [S2]
- [ ] T081 Viết huấn luyện logistic đa lớp L2, seed cố định, một luồng, temperature scaling trên đoạn sau đoạn huấn luyện, ghi chỉ số (src/stock_analysis/learning/ml_trainer.py) [S2]

### Suy luận tại `as_of`

- [ ] T082 Viết test cutoff: mô hình huấn luyện sau `as_of` bị từ chối (chạy bù ngày cũ không dùng mô hình mới); mô hình dùng được khi mốc huấn luyện `T ≤ as_of` (tests/lookahead/test_ml_inference_cutoff.py) [S2]
- [ ] T083 Xác nhận test T082 thất bại (không sửa file) [S2]
- [ ] T084 Thêm nguồn chỉ đọc mô hình đã học vào `AnalysisContext`, cắt tại `as_of` (src/stock_analysis/core/context.py) [S2]
- [ ] T085 Viết test bộ chung cho analyzer học máy: không nhìn tương lai, tín hiệu hợp lệ, xác suất ba lớp đã hiệu chỉnh kèm đặc trưng đóng góp nhiều nhất trong `rationale`, không có mô hình dùng được thì bỏ qua kèm lý do (tests/lookahead/test_ml_analyzer_common.py) [S2]
- [ ] T086 Xác nhận test T085 thất bại (không sửa file) [S2]
- [ ] T087 Viết plugin `ml_classifier` (src/stock_analysis/analyzers/ml_classifier.py) [S2]
- [ ] T088 Truyền nguồn mô hình đã học vào `build_forecast` (src/stock_analysis/core/forecasting.py) [S2]

### Cấu hình analyzer (tắt mặc định)

- [ ] T089 Viết test: `ml_classifier` có trong `analyzers` với `enabled: false`; `model_spec_version` của champion không đổi (tests/unit/test_config_schema.py) [S2]
- [ ] T090 Thêm `ml_classifier` với `enabled: false` (config/default.yaml) [S2]
- [ ] T091 Thêm cùng mục vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S2]

### Tái học khi vận hành và trong backtest

- [ ] T092 Viết test tích hợp backtest: tại mỗi mốc học, loại `ml_model` được huấn luyện lại bằng cùng mã nguồn với vận hành (tests/integration/test_ml_backtest.py) [S2]
- [ ] T093 Viết test tái học vận hành: qua rào chắn thì `learned_states` ở trạng thái chờ duyệt và chưa được dùng; chưa duyệt thì analyzer bỏ qua; không hội tụ hoặc thiếu mẫu thì giữ mô hình cũ, có cảnh báo, pipeline không lỗi; lịch, duyệt, rollback như spec 002 (tests/integration/test_ml_retrain.py) [S2]
- [ ] T094 Xác nhận T092 và T093 thất bại (không sửa file) [S2]
- [ ] T095 Gọi huấn luyện loại `ml_model` tại mỗi mốc học (src/stock_analysis/backtest/engine.py) [S2]
- [ ] T096 Nối huấn luyện `ml_model` vào hàm tái học dùng chung của spec 002: rào chắn, `learned_states` chờ duyệt, giữ bản cũ khi lỗi (src/stock_analysis/learning/ml_retrain.py) [S2]
- [ ] T097 Lắp nguồn mô hình đã học và model store khi dựng pipeline (src/stock_analysis/cli/composition.py) [S2]
- [ ] T098 Chạy toàn bộ test US2, `uv run python scripts/check.py`, xem lại tiêu chí 1–5 của US2 (không sửa file) [S2]

---

## Phase 4: US3 – Meta-model và trọng số theo chế độ thị trường (đợt C)

**Mục đích**: so ba cách tổng hợp trên cùng giai đoạn; chỉ đổi mặc định qua cổng promotion (Phase 2). Cần Phase 3 xong.

### Chế độ thị trường

- [ ] T099 Viết test chế độ: chuỗi tổng hợp cho đúng bốn chế độ (`high_vol` xét trước); không có đường nào tính độ rộng thị trường từ 5 mã pilot, thiếu nguồn toàn sàn thì bỏ thành phần (tests/unit/test_regime.py) [S3]
- [ ] T100 Viết test đúng thời điểm: thêm dữ liệu sau ngày `as_of` không đổi chế độ đã ghi (tests/lookahead/test_regime_pit.py) [S3]
- [ ] T101 Xác nhận T099 và T100 thất bại (không sửa file) [S3]
- [ ] T102 Viết `detect_regime(index_bars, as_of, params)` (src/stock_analysis/core/regime.py) [S3]

### Cấu hình chế độ

- [ ] T103 Viết test: `regime` (`adx_trend`, `atr_window`, `high_vol_percentile`, `min_samples`) có mặc định, từ chối giá trị sai; `model_spec_version` không đổi (tests/unit/test_config_schema.py) [S3]
- [ ] T104 Thêm `RegimeConfig` (src/stock_analysis/config/schema.py) [S3]
- [ ] T105 Thêm mục `regime` (config/default.yaml) [S3]
- [ ] T106 Thêm cùng mục vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S3]

### Cổng aggregator nhận `extras`

- [ ] T107 Viết test: `combine(signals, weights, extras=None)`; `weighted_vote` cho kết quả như cũ khi không có `extras`; plugin ngoài cũ chưa có tham số `extras` vẫn chạy (tests/unit/test_aggregator_extras.py) [S3]
- [ ] T108 Xác nhận test T107 thất bại (không sửa file) [S3]
- [ ] T109 Thêm tham số `extras` mặc định `None` vào `Aggregator.combine` (src/stock_analysis/core/ports.py) [S3]
- [ ] T110 Tăng `version` của `weighted_vote` và nhận `extras` (src/stock_analysis/aggregators/weighted_vote.py) [S3]
- [ ] T111 Viết test: dự báo ghi `regime` và nêu chế độ trong lời giải thích; chế độ đi vào `extras` của aggregator (tests/unit/test_forecasting_regime.py) [S3]
- [ ] T112 Tính chế độ, đưa vào `extras` và ghi vào dự báo; tăng `FRAME_VERSION` (src/stock_analysis/core/forecasting.py) [S3]

### Meta-model (stacking)

- [ ] T113 Viết test meta-trainer: đặc trưng là hướng, độ mạnh, độ tin cậy của analyzer và chế độ one-hot; cùng kiểm soát rò rỉ và tái lập như FR-005 (đổi nhãn sau mốc thì băm không đổi) (tests/unit/test_meta_trainer.py) [S3]
- [ ] T114 Xác nhận test T113 thất bại (không sửa file) [S3]
- [ ] T115 Viết huấn luyện meta-model dùng chung bộ huấn luyện và artifact với `ml_classifier` (src/stock_analysis/learning/meta_trainer.py) [S3]
- [ ] T116 Viết test aggregator `stacking`: đọc meta-model qua `extras`, không có meta-model thì rơi về bỏ phiếu hiện có kèm lý do (tests/unit/test_stacking.py) [S3]
- [ ] T117 Xác nhận test T116 thất bại (không sửa file) [S3]
- [ ] T118 Viết aggregator `stacking` (src/stock_analysis/aggregators/stacking.py) [S3]

### Trọng số theo chế độ

- [ ] T119 Viết test học trọng số theo chế độ bằng bộ học F6.04; chế độ ít hơn `regime.min_samples` mẫu hiệu dụng dùng trọng số chung (tests/unit/test_regime_weights.py) [S3]
- [ ] T120 Xác nhận test T119 thất bại (không sửa file) [S3]
- [ ] T121 Viết học trọng số theo chế độ kèm quy tắc thiếu mẫu (src/stock_analysis/learning/regime_weights.py) [S3]
- [ ] T122 Viết test aggregator `regime_aware`: dùng trọng số của chế độ hiện tại; chế độ thiếu mẫu dùng trọng số chung (tests/unit/test_regime_aware.py) [S3]
- [ ] T123 Xác nhận test T122 thất bại (không sửa file) [S3]
- [ ] T124 Viết aggregator `regime_aware` (src/stock_analysis/aggregators/regime_aware.py) [S3]
- [ ] T125 Gọi huấn luyện loại `meta_model` và `regime_weights` tại mỗi mốc học (src/stock_analysis/backtest/engine.py) [S3]

### So sánh ba cách tổng hợp

- [ ] T126 Viết test: backtest ba cách tổng hợp trên cùng giai đoạn ra một báo cáo chung; mỗi biến thể được đếm vào `count_variants`; cách mới không tốt hơn có ý nghĩa thì cấu hình mặc định không đổi; chế độ ít mẫu dùng trọng số chung (tests/integration/test_aggregator_comparison.py) [S3]
- [ ] T127 Xác nhận test T126 thất bại (không sửa file) [S3]
- [ ] T128 Thêm `render_comparison_report` cho báo cáo so sánh cách tổng hợp (src/stock_analysis/reporting/comparison_report.py) [S3]
- [ ] T129 Thêm phần so sánh cách tổng hợp vào mẫu báo cáo (src/stock_analysis/reporting/templates/comparison_report.md.j2) [S3]
- [ ] T130 Chạy nhiều biến thể cách tổng hợp trong cùng thí nghiệm, cùng giai đoạn, ra `reports/comparison/<run_id>.md` (src/stock_analysis/pipeline/backtest.py) [S3]
- [ ] T131 Thêm tùy chọn so sánh cách tổng hợp (src/stock_analysis/cli/commands/backtest.py) [S3]
- [ ] T132 Cập nhật chữ ký mới của `Aggregator.combine` và nguồn đọc mới của `AnalysisContext` (docs/plugins.md) [S3]
- [ ] T133 Chạy toàn bộ test US3, `uv run python scripts/check.py`, xem lại tiêu chí 1–6 của US3 (không sửa file) [S3]

---

## Phase 5: US4 – Khối ngoại, tự doanh, thỏa thuận và chỉ tiêu cơ bản (đợt D)

**Mục đích**: thêm bối cảnh ngoài giá và khối lượng mà không làm lỗi pipeline khi thiếu nguồn. **Làm song song được với Phase 3, 4, 6, 7; không chặn đợt khác.**

### Khảo sát nguồn

- [ ] T134 Khảo sát nguồn miễn phí cho khối ngoại, tự doanh, thỏa thuận và chỉ tiêu quý: có hay không, có `report_date` không, giới hạn tần suất; ghi kết quả và đề xuất (specs/003-ml-ensemble-promotion/research.md) [S4]
- ⏳ T135 Chủ dự án xác nhận nguồn dữ liệu bổ sung, hoặc xác nhận “chưa có nguồn” (không sửa file) [S4]

### Bảng và cổng dữ liệu bổ sung

- [ ] T136 Thêm cổng `SupplementalDataSource`, `SupplementalRepository` (src/stock_analysis/core/ports.py) [S4]
- [ ] T137 Viết test contract: `flow_daily`, `fundamentals_quarterly` chỉ thêm; dòng cơ bản thiếu `report_date` bị từ chối kèm lý do; số liệu quý bị sửa lại thì thêm dòng mới, không ghi đè; có `source`, `fetched_at` (tests/contract/test_repository_supplemental.py) [S4]
- [ ] T138 Xác nhận test T137 thất bại (không sửa file) [S4]
- [ ] T139 Viết migration hai bảng kèm trigger (src/stock_analysis/adapters/storage/sqlite/migrations/00NN_supplemental.sql) [S4]
- [ ] T140 Viết repository dữ liệu bổ sung (src/stock_analysis/adapters/storage/sqlite/supplemental.py) [S4]
- [ ] T141 Gắn repository dữ liệu bổ sung vào repository chung (src/stock_analysis/adapters/storage/sqlite/repository.py) [S4]
- [ ] T142 Cập nhật số phiên bản schema mong đợi (tests/unit/test_migrator.py) [S4]

### Đọc đúng thời điểm

- [ ] T143 Viết test đúng thời điểm: số liệu có `report_date > as_of` không xuất hiện trong `AnalysisContext`; luồng tiền cắt tại `as_of`; số liệu không có `report_date` không dùng (tests/lookahead/test_supplemental_pit.py) [S4]
- [ ] T144 Xác nhận test T143 thất bại (không sửa file) [S4]
- [ ] T145 Thêm nguồn chỉ đọc luồng tiền và số liệu cơ bản vào `AnalysisContext` (cắt `report_date ≤ as_of`) (src/stock_analysis/core/context.py) [S4]

### Analyzer bối cảnh và cơ bản

- [ ] T146 Viết test `market_context`: xu hướng chỉ số, dòng tiền khối ngoại; thiếu dữ liệu thì tự tắt kèm cảnh báo, không lỗi; không tính độ rộng từ 5 mã pilot (tests/unit/test_market_context.py) [S4]
- [ ] T147 Xác nhận test T146 thất bại (không sửa file) [S4]
- [ ] T148 Viết plugin `market_context` (src/stock_analysis/analyzers/market_context.py) [S4]
- [ ] T149 Viết test `fundamental`: không sinh tín hiệu cho h5; một mã ít dữ liệu thì chỉ mã đó bỏ phương pháp, mã khác vẫn chạy; số liệu không có ngày công bố không dùng và ghi lý do; thiếu nguồn thì tự tắt kèm cảnh báo (tests/unit/test_fundamental.py) [S4]
- [ ] T150 Xác nhận test T149 thất bại (không sửa file) [S4]
- [ ] T151 Viết plugin `fundamental`: định giá so với lịch sử, tăng trưởng lợi nhuận, hiệu quả vốn, chỉ cho h20 (src/stock_analysis/analyzers/fundamental.py) [S4]
- [ ] T152 Thêm `market_context` và `fundamental` vào bộ test chung của analyzer (không nhìn tương lai, tín hiệu hợp lệ) và chạy (tests/lookahead/test_ml_analyzer_common.py) [S4]

### Cấu hình (tắt mặc định)

- [ ] T153 Viết test: `market_context`, `fundamental` có trong `analyzers` với `enabled: false`; khóa cấu hình nguồn bổ sung có mặc định; `model_spec_version` không đổi (tests/unit/test_config_schema.py) [S4]
- [ ] T154 Thêm cấu hình nguồn bổ sung (src/stock_analysis/config/schema.py) [S4]
- [ ] T155 Thêm `market_context`, `fundamental` (`enabled: false`) và cấu hình nguồn (config/default.yaml) [S4]
- [ ] T156 Thêm cùng mục vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S4]

### Nạp dữ liệu

- [ ] T157 Viết test tích hợp nạp: nguồn trống hoặc lỗi thì cảnh báo, ingest không hỏng; ghi `fetched_at`, không ghi đè (tests/integration/test_supplemental_ingest.py) [S4]
- [ ] T158 Xác nhận test T157 thất bại (không sửa file) [S4]
- [ ] T159 Viết use case nạp dữ liệu bổ sung (src/stock_analysis/pipeline/supplemental.py) [S4]
- [ ] T160 Thêm tùy chọn nạp dữ liệu bổ sung (src/stock_analysis/cli/commands/ingest.py) [S4]
- [ ] T161 Viết test adapter nguồn đã chọn bằng dữ liệu ghi sẵn (không gọi mạng): có `report_date` cho số liệu quý; làm sau T135 (tests/contract/test_supplemental_source.py) [S4]
- [ ] T162 Xác nhận test T161 thất bại (không sửa file) [S4]
- [ ] T163 Viết adapter nguồn đã chọn (src/stock_analysis/adapters/datasource/supplemental_source.py) [S4]
- [ ] T164 Lắp nguồn dữ liệu bổ sung và nguồn đọc cho `AnalysisContext` (src/stock_analysis/cli/composition.py) [S4]
- [ ] T165 Chạy toàn bộ test US4, `uv run python scripts/check.py`, xem lại tiêu chí 1–5 của US4 (không sửa file) [S4]

---

## Phase 6: US5 – Dashboard đầy đủ (đợt E)

**Mục đích**: xem lại lịch sử, so champion–challenger, trọng số, báo cáo tuần/tháng, backtest. **Chỉ làm khi spec 002 có dashboard; nên làm sau Phase 2 vì cần dữ liệu so sánh.**

- [ ] T166 Thêm vào helper dữ liệu mẫu nhiều tháng cho dashboard: dự báo, kết quả, challenger, trọng số, báo cáo, backtest (tests/helpers/challenger_world.py) [S5]
- [ ] T167 Viết test dashboard: chọn mã và khoảng ngày thì thấy dự báo cạnh kết quả thực; trang so sánh thấy chênh lệch, khoảng tin cậy, số phiên shadow; từng trang mới ở `vi` và `en` không thiếu chuỗi dịch (quét template) (tests/integration/test_dashboard_phase3.py) [S5]
- [ ] T168 Viết test mọi route lấy từ danh sách route của app có tuyên bố miễn trừ; không có `POST`, `PUT`, `DELETE`; không có trang duyệt hay promotion (tests/integration/test_dashboard_phase3.py) [S5]
- [ ] T169 Xác nhận T167 và T168 thất bại (không sửa file) [S5]
- [ ] T170 Thêm chuỗi tiếng Việt cho năm trang mới (src/stock_analysis/adapters/web/i18n/vi.yaml) [S5]
- [ ] T171 Thêm chuỗi tiếng Anh cho năm trang mới (src/stock_analysis/adapters/web/i18n/en.yaml) [S5]
- [ ] T172 Viết trang lịch sử dự báo so với thực tế (src/stock_analysis/adapters/web/routes/history.py) [S5]
- [ ] T173 Tạo giao diện trang lịch sử, dựng từ khung chung có tuyên bố miễn trừ (src/stock_analysis/adapters/web/templates/history.html) [S5]
- [ ] T174 Viết trang so sánh champion–challenger (src/stock_analysis/adapters/web/routes/challengers.py) [S5]
- [ ] T175 Tạo giao diện trang so sánh, ghi rõ cảnh báo h20 (src/stock_analysis/adapters/web/templates/challengers.html) [S5]
- [ ] T176 Viết trang diễn biến trọng số (src/stock_analysis/adapters/web/routes/weights.py) [S5]
- [ ] T177 Tạo giao diện trang trọng số (src/stock_analysis/adapters/web/templates/weights.html) [S5]
- [ ] T178 Viết trang báo cáo tuần và tháng (src/stock_analysis/adapters/web/routes/reports.py) [S5]
- [ ] T179 Tạo giao diện trang báo cáo (src/stock_analysis/adapters/web/templates/reports.html) [S5]
- [ ] T180 Viết trang kết quả backtest (src/stock_analysis/adapters/web/routes/backtests.py) [S5]
- [ ] T181 Tạo giao diện trang backtest (src/stock_analysis/adapters/web/templates/backtests.html) [S5]
- [ ] T182 Đăng ký năm route mới và liên kết điều hướng ở khung chung (src/stock_analysis/adapters/web/app.py) [S5]
- [ ] T183 Chạy toàn bộ test US5, `uv run python scripts/check.py`, xem lại tiêu chí 1–5 của US5 (không sửa file) [S5]

---

## Phase 7: US6 – Cảnh báo suy giảm, thông báo đẩy, tỷ lệ chạy thành công (đợt F)

**Mục đích**: biết sớm khi mô hình kém dần mà không báo động giả liên tục. **Chỉ phụ thuộc spec 002 (`monitor_events`, scorecard) và Phase 1; nên làm sớm vì SC-004 cần 30 ngày liên tục và SC-002 cần 60 phiên.**

### Cấu hình giám sát và thông báo

- [ ] T184 Viết test: `monitoring.sequential` (`arl0` 500, `detect_shift` 0,5, `min_outcomes` 30) và `alerting.push` (`enabled: false`, `min_level: alert`, `language`, `dashboard_url`, hai kênh tắt mặc định) có mặc định, từ chối giá trị sai; token và mật khẩu không có trong file, chỉ nhận qua biến môi trường; `model_spec_version` không đổi (tests/unit/test_config_schema.py) [S6]
- [ ] T185 Thêm `AlertingConfig` (có `push`) và `monitoring.sequential` (src/stock_analysis/config/schema.py) [S6]
- [ ] T186 Thêm các mục trên, mặc định `alerting.push.enabled: false` (config/default.yaml) [S6]
- [ ] T187 Thêm cùng mục vào khối yaml (specs/001-trend-forecast-poc/contracts/config.md) [S6]

### CUSUM

- [ ] T188 Viết chuỗi mô phỏng: có suy giảm cài sẵn, không suy giảm, có tự tương quan (giống nhãn h20) (tests/helpers/degrading_series.py) [S6]
- [ ] T189 Viết test CUSUM: chuỗi có suy giảm thì cảnh báo trong vài chục phiên; chuỗi không suy giảm, ≥ 400 chuỗi mô phỏng, số phiên giữa hai báo động giả ≥ 85% mục tiêu 500; làm thêm trên chuỗi tự tương quan; ngưỡng h hiệu chỉnh bằng block bootstrap; xử lý theo ngày đáo hạn; dưới `min_outcomes` thì “chưa đủ mẫu”, không cảnh báo (tests/unit/test_cusum.py) [S6]
- [ ] T190 Xác nhận test T189 thất bại (không sửa file) [S6]
- [ ] T191 Thêm kiểu `SequentialPoint` (src/stock_analysis/core/models.py) [S6]
- [ ] T192 Viết CUSUM một phía, hiệu chỉnh ngưỡng bằng mô phỏng, ước lượng số phiên giữa hai báo động giả (src/stock_analysis/backtest/cusum.py) [S6]

### Lưu và chạy giám sát

- [ ] T193 Thêm cổng lưu `sequential_calibrations`, `sequential_points` (src/stock_analysis/core/ports.py) [S6]
- [ ] T194 Viết test contract hai bảng: chỉ thêm, trigger chặn sửa xóa, ngưỡng lưu theo `model_spec_version` và khung (tests/contract/test_repository_sequential.py) [S6]
- [ ] T195 Xác nhận test T194 thất bại (không sửa file) [S6]
- [ ] T196 Viết migration hai bảng kèm trigger (src/stock_analysis/adapters/storage/sqlite/migrations/00NN_sequential.sql) [S6]
- [ ] T197 Viết repository giám sát tuần tự (src/stock_analysis/adapters/storage/sqlite/sequential.py) [S6]
- [ ] T198 Gắn repository vào repository chung (src/stock_analysis/adapters/storage/sqlite/repository.py) [S6]
- [ ] T199 Cập nhật số phiên bản schema mong đợi (tests/unit/test_migrator.py) [S6]
- [ ] T200 Viết test tích hợp giám sát: hiệu chỉnh từ backtest, cập nhật CUSUM mỗi ngày từ kết quả đáo hạn, ghi `sequential_points` hằng ngày, vượt h thì ghi `alert` vào `monitor_events`; chưa hiệu chỉnh thì ghi “chưa đủ mẫu” (tests/integration/test_sequential_monitor.py) [S6]
- [ ] T201 Xác nhận test T200 thất bại (không sửa file) [S6]
- [ ] T202 Viết hiệu chỉnh ngưỡng và cập nhật CUSUM mỗi ngày (src/stock_analysis/pipeline/sequential.py) [S6]
- [ ] T203 Thêm `sa monitor calibrate-sequential` và hiện trạng thái CUSUM (src/stock_analysis/cli/commands/monitor.py) [S6]

### Thông báo đẩy

- [ ] T204 Thêm kiểu `NotificationRecord` (src/stock_analysis/core/models.py) [S6]
- [ ] T205 Thêm cổng `Notifier`, `NotificationRepository` (src/stock_analysis/core/ports.py) [S6]
- [ ] T206 Viết test registry nhận loại plugin `notifier` (tests/unit/test_registry.py) [S6]
- [ ] T207 Thêm loại plugin `notifier` (src/stock_analysis/registry.py) [S6]
- [ ] T208 Viết test contract `notifications`: chỉ thêm; index duy nhất `(dedupe_key) WHERE status = 'sent'`; lỗi lưu đã che bí mật (tests/contract/test_repository_notifications.py) [S6]
- [ ] T209 Xác nhận T206 và T208 thất bại (không sửa file) [S6]
- [ ] T210 Viết migration `notifications` (src/stock_analysis/adapters/storage/sqlite/migrations/00NN_notifications.sql) [S6]
- [ ] T211 Viết repository thông báo (src/stock_analysis/adapters/storage/sqlite/notifications.py) [S6]
- [ ] T212 Gắn repository vào repository chung (src/stock_analysis/adapters/storage/sqlite/repository.py) [S6]
- [ ] T213 Cập nhật số phiên bản schema mong đợi (tests/unit/test_migrator.py) [S6]
- [ ] T214 Viết test nội dung thông báo: ngắn, đúng ngôn ngữ cấu hình, có tuyên bố miễn trừ, link dashboard chỉ khi có `dashboard_url`, không chứa token (tests/unit/test_notification_text.py) [S6]
- [ ] T215 Viết nội dung thông báo (src/stock_analysis/reporting/notification_text.py) [S6]
- [ ] T216 Viết test che bí mật: token giả không xuất hiện trong log, file, nội dung tin, thông báo lỗi của `httpx`, `sa config show`; URL `/bot<token>/` bị che; log `httpx`, `httpcore` ở mức `WARNING` (tests/unit/test_logging_secrets.py) [S6]
- [ ] T217 Xác nhận test T216 thất bại (không sửa file) [S6]
- [ ] T218 Che mẫu `/bot<token>/`, hạ log `httpx`, `httpcore` xuống `WARNING` (src/stock_analysis/logging_setup.py) [S6]
- [ ] T219 Viết test notifier Telegram bằng transport giả (không gọi mạng): lỗi `httpx` được viết lại không kèm URL; thử lại tối đa 3 lần (tests/unit/test_notifier_telegram.py) [S6]
- [ ] T220 Viết notifier Telegram bằng `httpx` (src/stock_analysis/adapters/notify/telegram.py) [S6]
- [ ] T221 Viết test notifier email bằng `smtplib` giả: dùng TLS, mật khẩu không lộ trong lỗi (tests/unit/test_notifier_email.py) [S6]
- [ ] T222 Viết notifier email bằng `smtplib` (TLS) (src/stock_analysis/adapters/notify/email.py) [S6]
- [ ] T223 Viết test chống trùng và lọc: khóa `ngày + loại + phạm vi + kênh`; chỉ gửi từ `min_level`; chỉ kênh đã bật (Telegram bật thì `alert` không đi email); `warn`/`info` không gửi khi `min_level = alert` (tests/unit/test_notify_dedupe.py) [S6]
- [ ] T224 Viết test luồng thông báo: tắt mặc định thì không gọi notifier; bật và chạy lại cùng ngày thì đúng một tin; chạy bù không gửi; chỉ gửi sự kiện của phiên mới nhất; kênh ném lỗi thì pipeline không đổi, `notifications` có dòng `failed`, lần chạy lại cùng ngày thử lại; mỗi tin đã gửi có một dòng đủ loại, phạm vi, ngày, kênh, kết quả (tests/integration/test_notify_flow.py) [S6]
- [ ] T225 Xác nhận T219, T221, T223 và T224 thất bại (không sửa file) [S6]
- [ ] T226 Viết use case thông báo: lọc theo mức và kênh, chống trùng, thử lại, ghi `notifications` (src/stock_analysis/pipeline/notify.py) [S6]
- [ ] T227 Viết lệnh `sa notify test --channel` gửi một tin thử (src/stock_analysis/cli/commands/notify.py) [S6]
- [ ] T228 Lắp notifier, đọc token từ biến môi trường `SA_…`; thêm `stock_analysis.adapters.notify` vào `BUILTIN_PLUGIN_PACKAGES` (src/stock_analysis/cli/composition.py) [S6]

### Nối vào pipeline hằng ngày

- [ ] T229 Viết test `daily`: thêm hai bước `monitor` và `notify` sau `evaluate`; lỗi ở hai bước chỉ ghi dòng `failed`, `DailyResult.status` và mã thoát không đổi; khung JSON có khóa `shadow`, `sequential`, `notifications` (tests/unit/test_daily.py) [S6]
- [ ] T230 Cập nhật test `auto` cho hai bước mới (tests/unit/test_auto.py) [S6]
- [ ] T231 Cập nhật test CLI `run` cho khung JSON mới (tests/integration/test_cli_run.py) [S6]
- [ ] T232 Xác nhận T229, T230 và T231 thất bại (không sửa file) [S6]
- [ ] T233 Thêm bước `monitor` (CUSUM) và `notify` sau `evaluate` (src/stock_analysis/pipeline/daily.py) [S6]

### Tỷ lệ chạy thành công

- [ ] T234 Viết test độ tin cậy: dựng chuỗi `pipeline_runs` (ok ngay, failed rồi ok, `waiting` rồi ok, failed mãi) thì số liệu “thành công ngay” và “thành công sau khi thử lại” tách riêng và đúng; `waiting` không phải lần thử (tests/unit/test_reliability.py) [S6]
- [ ] T235 Xác nhận test T234 thất bại (không sửa file) [S6]
- [ ] T236 Thêm tỷ lệ chạy thành công theo phiên (src/stock_analysis/pipeline/health.py) [S6]
- [ ] T237 Hiện tỷ lệ chạy thành công trong báo cáo `sa health` (src/stock_analysis/cli/commands/health.py) [S6]
- [ ] T238 Chạy toàn bộ test US6, `uv run python scripts/check.py`, xem lại tiêu chí 1–9 của US6 (không sửa file) [S6]

---

## Phase 8: Hiệu năng và tài liệu

### Hiệu năng (SC-006)

- [ ] T239 Viết test hiệu năng: `sa run daily` cho 5 mã với 3 challenger dưới 5 phút, bộ nhớ đỉnh dưới 4 GB (`psutil`), không GPU; ghi thời gian huấn luyện một mốc ML và backtest ML 16 cửa sổ (không có trần) (tests/integration/test_perf_challengers.py) [S1]
- [ ] T240 Nếu T239 vượt 5 phút: cho challenger dùng chung chỉ báo và dữ liệu đã nạp, cache baseline sống theo (mã, ngày, cấu hình nhãn) (src/stock_analysis/pipeline/challengers.py) [S1]

### Tài liệu (tiếng Việt có dấu, theo `CLAUDE.md`)

- [ ] T241 Mô tả các bảng mới, quan hệ `forecasts` với challenger, quy tắc “ngày sau lúc đăng ký” (specs/003-ml-ensemble-promotion/data-model.md) [S1]
- [ ] T242 Viết quy trình: đăng ký thí nghiệm → bật challenger → xem so sánh → promote; cách chọn δ; cách bật thông báo qua biến môi trường (specs/003-ml-ensemble-promotion/quickstart.md) [S1]
- [ ] T243 Mô tả lệnh `sa challenger`, `sa promote`, `sa notify test`, `sa monitor calibrate-sequential`, `sa config show --effective`, khung JSON và mã thoát (specs/003-ml-ensemble-promotion/contracts/cli.md) [S1]
- [ ] T244 Mô tả nội dung, khóa chống trùng, mức và kênh của thông báo (specs/003-ml-ensemble-promotion/contracts/notifications.md) [S6]
- [ ] T245 Thêm loại plugin `notifier` vào tài liệu plugin (docs/plugins.md) [S6]
- [ ] T246 Ghi các tính năng Phase 3 và các việc để sau (random forest, lightgbm, độ rộng thị trường, tự động promotion) (CHANGELOG.md) [S1]
- [ ] T247 Chạy `uv run python scripts/check.py` toàn bộ; đạt ruff, mypy, test docstring, test chặn `noqa`, độ phủ ≥ 80% (không sửa file) [S1]

---

## Phase 9: Nghiệm thu với dữ liệu thật (việc của chủ dự án)

Các task dưới đây ghi vào cơ sở dữ liệu thật, gửi tin thật hoặc cần thời gian chạy thật nên không tick bằng agent. Xem “Việc chờ chủ dự án”.

- ⏳ T248 Chọn δ (`champion_challenger.margin`) **trước** khi đăng ký thí nghiệm đầu tiên; δ bị khóa cùng thí nghiệm qua `registered_thresholds` (T051); thí nghiệm đăng ký trước đó không có δ nên không bật challenger được (không sửa file) [S1]
- ⏳ T249 Commit từng phase; cây làm việc sạch (không sửa file) [S1]
- ⏳ T250 Áp migration lên cơ sở dữ liệu thật sau khi đã thử trên bản sao (T014) và có bản sao lưu (T009); so số dòng và `rowid` của `forecasts` (không sửa file) [S1]
- ⏳ T251 Chạy `test_perf_challengers.py` trên dữ liệu thật, đối chiếu SC-006 (không sửa file) [S1]
- ⏳ T252 Bật thử một challenger thật gắn thí nghiệm đã đăng ký; kiểm SC-005: có `challenger_snapshots` và `sequential_points` hằng ngày (không sửa file) [S1]
- ⏳ T253 Nếu bật thông báo: chạy `sa notify test --channel` để gửi một tin thật; kiểm SC-003 (không sửa file) [S6]
- ⏳ T254 Sau ≥ 60 phiên dự báo thật đã chấm: đếm từ scorecard, nêu và giải thích mọi chỗ lệch khỏi dải kỳ vọng; không dùng để kết luận có lợi thế; kiểm SC-002 (không sửa file) [S6]
- ⏳ T255 Sau 30 ngày liên tục: báo cáo tỷ lệ chạy thành công (≥ 99%) và đối chiếu `pipeline_runs` với `monitor_events` để mọi sự cố đều có cảnh báo; kiểm SC-004 (không sửa file) [S6]

---

## Phụ thuộc

- Phase 0 chặn mọi phase khác. Cổng chưa đạt thì dừng.
- Phase 1 chặn Phase 2 (cần `role = 'challenger'` trong `forecasts`) và Phase 7 (giám sát dùng chung trạng thái chạy).
- Phase 2 (US1) chặn Phase 6 (dashboard cần dữ liệu so sánh). Cổng promotion của Phase 2 cũng là đường duy nhất để cách tổng hợp mới của Phase 4 thành mặc định (FR-012).
- Trong Phase 2, nhóm “Đăng ký thí nghiệm có δ” (T048–T053) phải xong trước T042 chạy thật: challenger chỉ bật với thí nghiệm có δ trong `registered_thresholds`. T053 (tương thích ngược) phải xong cùng T051, nếu không backtest của mọi thí nghiệm cũ bị từ chối.
- Phase 3 (US2) chặn Phase 4 (meta-model dùng chung bộ huấn luyện).
- Phase 5 (US4) độc lập; chỉ task adapter nguồn (T161–T163) chờ T135. Các task bảng, cổng, analyzer làm được ngay, kiểm bằng dữ liệu mẫu.
- Phase 7 (US6) có thể làm ngay sau Phase 1, trước Phase 3–6, để thời gian tích lũy chạy song song (SC-002, SC-004).
- Phase 8 làm sau khi các phase còn lại xong. Phase 9 làm cuối; nhiều việc cần thời gian thật.

---

## Việc chờ chủ dự án

Các task đánh dấu ⏳ không tick được bằng agent: chúng ghi vào cơ sở dữ liệu thật, gửi tin thật, cần quyết định của chủ dự án hoặc cần thời gian chạy thật. Dùng ⏳ thay cho `- [ ]` để gate “mọi task đã tick” của bước implement không chặn nhầm. Làm xong thì đổi ⏳ thành `- [x]`.

| Task | Việc cần làm | Vì sao agent không làm |
|---|---|---|
| T135 | Xác nhận nguồn dữ liệu bổ sung (hoặc “chưa có nguồn”) | Quyết định của chủ dự án; chặn adapter nguồn thật (T161–T163) |
| T248 | Chọn δ trước khi đăng ký thí nghiệm đầu tiên | Quyết định của chủ dự án; δ bị khóa sau khi đăng ký |
| T249 | Commit từng phase, cây làm việc sạch | Commit khi chủ dự án yêu cầu |
| T250 | Áp migration lên DB thật | Ghi vào DB thật; dự báo thật không tạo lại được |
| T251 | Chạy test hiệu năng trên dữ liệu thật | Cần dữ liệu thật của chủ dự án |
| T252 | Bật thử một challenger thật, kiểm SC-005 | Ghi vào DB thật; cần vài ngày chạy hằng ngày |
| T253 | Gửi một tin thật bằng `sa notify test` | Cần token của chủ dự án; gửi ra dịch vụ ngoài |
| T254 | Kiểm SC-002 sau ≥ 60 phiên | Cần thời gian chạy thật |
| T255 | Kiểm SC-004 sau 30 ngày liên tục | Cần thời gian chạy thật |

Xem thêm “Ghi chú về cổng và spec” ở [plan.md](./plan.md): tại 2026-12-21 spec 002 chưa đạt nghiệm thu (còn T012, T075, T076, T077 của spec 002), nên T001 hiện chưa thể tick.

---

## Kết quả lần implement 2026-12-21: dừng ở T001

**Kết luận T001: cổng bắt đầu chưa đạt.** Theo quy định đầu file, không tick task nào sau T001; T001 cũng chưa tick vì điều kiện chưa đạt.

Đối chiếu `requirements.md` mục 12.1 (Phase 2) với spec 002 và code hiện tại:

| Điều kiện | Tình trạng |
|---|---|
| (a) ≥ 4 nguyên lý phân tích | Chưa đạt: spec 002 chưa có plan cho US5 (`quant`) |
| (b) ablation và ý nghĩa thống kê | Chưa đạt: chưa làm |
| (c) pipeline hằng ngày chạy ≥ 14 ngày liên tục | Chưa kiểm: cần thời gian thật |
| (d) dashboard song ngữ, cảnh báo dữ liệu cũ | Chưa đạt: không có `src/stock_analysis/adapters/web/` |
| (e) chấm điểm và scorecard mỗi ngày, mục “Hiệu quả thực tế” | Chưa đạt: mới có chấm điểm (US1 của spec 002), chưa có scorecard. Còn T012, T075, T076, T077 chờ chủ dự án |
| (f) tái học qua rào chắn, duyệt, rollback | Chưa đạt: không có `learned_states` hay thư mục `learning/` |

Code cũng chưa có `monitor_events` và safe mode (chỉ có cột `safe_mode` cố định `0` trong `forecasts`). Migration hiện có dừng ở `0006_outcomes.sql`. Vì các giao diện mà bảng “Giao diện của Phase 2 mà plan này giả định” cần chưa tồn tại, T002 cũng chưa đối chiếu được.

**Để chạy tiếp:** hoàn tất spec 002 (T012, T075–T077 và US2–US6), rồi chạy lại bước implement của spec này từ T001.

### Kiểm lại 2026-12-22

Kết luận không đổi: **cổng chưa đạt, T001 chưa tick, không làm task nào sau đó.**

- `src/stock_analysis/learning/` và `src/stock_analysis/adapters/web/`: không có file.
- `learned_states`, `monitor_events`: 0 kết quả trong `src/`.
- Migration dừng ở `0006_outcomes.sql`; số kế tiếp là `0007`.
- Spec 002: không còn `- [ ]`, chỉ còn ⏳ T012, T075, T076, T077 của chủ dự án.

Không đổi `- [ ]` sang ⏳ để qua gate: ⏳ chỉ dành cho việc chủ dự án mới làm được. Nếu muốn dừng spec 003 tại đây, cần quyết định của chủ dự án.

### Kiểm lại lần hai 2026-12-22 (sau phản hồi gate)

Gate báo các dòng `- [ ] T001…T005…` là mẫu bị cấm. Đó chính là các task chưa tick, nên gate chỉ hết lỗi khi T001 đạt và các task được làm thật. Trạng thái kiểm lại bằng Glob/Grep:

- `learning/`, `adapters/web/`: vẫn không có file.
- `learned_states`, `monitor_events`, `scorecard` trong `src/`: 0 kết quả.
- Migration vẫn dừng ở `0006_outcomes.sql`.
- Spec 002 không có task `- [ ]` nào (hai dòng khớp mẫu chỉ là câu mô tả ở dòng 7 và 168); còn ⏳ T012, T075, T076, T077.

**Kết luận không đổi: cổng chưa đạt. T001–T247 để nguyên `- [ ]`, không đổi sang ⏳, không sửa code.** Việc tiếp theo cần quyết định của chủ dự án, một trong hai:

1. Hoàn tất spec 002 (US2–US6 cần plan, tasks, code), rồi chạy lại implement của spec 003 từ T001.
2. Tạm dừng spec 003 và cho gate bỏ qua spec này cho tới khi spec 002 xong.

### Kiểm lại lần ba 2026-12-22

**Kết luận T001: cổng chưa đạt.** Không tick task nào, không sửa code.

- Có thay đổi so với lần trước: `specs/002-daily-evaluation-dashboard/tasks.md` nay đã tick T012, T075, T076, T077 (không còn việc chờ trong phần US1 của spec 002).
- Điều kiện a–f của `requirements.md` mục 12.1 vẫn chưa đạt vì code của US2–US6 spec 002 chưa có:
  - Glob `src/stock_analysis/learning/**` và `src/stock_analysis/adapters/web/**`: không có file.
  - Grep `learned_states`, `monitor_events`, `scorecard` trong `src/`: 0 kết quả.
  - Migration vẫn dừng ở `0006_outcomes.sql`; số kế tiếp là `0007`.
- Vì vậy T002 (đối chiếu bảng giao diện) cũng không làm được: các giao diện cần đối chiếu chưa tồn tại.

Quyết định cần chủ dự án vẫn như hai lựa chọn ở trên. Agent không đổi `- [ ]` sang ⏳ để qua gate.

### Kiểm lại lần bốn 2026-12-22 (sau phản hồi gate lần ba)

**Kết luận T001: cổng chưa đạt.** Gate lại báo các dòng `- [ ] T001…T005…`; đó là task chưa làm, không phải lỗi định dạng. Không tick task nào, không sửa code.

- Glob `src/stock_analysis/learning/**`, `src/stock_analysis/adapters/web/**`: không có file.
- Grep `learned_states`, `monitor_events`, `scorecard` trong `src/`: 0 kết quả.
- Migration vẫn dừng ở `0006_outcomes.sql`.
- Spec 002: không có dòng `- [ ]` nào.

Gate này chỉ hết lỗi khi spec 002 xong US2–US6 rồi T001 đạt, hoặc khi chủ dự án quyết định tạm dừng spec 003 và cho gate bỏ qua.
