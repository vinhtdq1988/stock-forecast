# Lịch sử thay đổi

Số phiên bản theo `version` trong `pyproject.toml`.

## Chưa phát hành

### Học máy, promotion mô hình và cảnh báo suy giảm (Phase 3)

- **Chạy trên dữ liệu thật từ 27/12/2026** (commit `6ce9747`), trước khi Phase 2 nghiệm thu xong, theo quyết định của chủ dự án. Các phần ghi “đang tắt” dưới đây vẫn tắt.
- **Schema cơ sở dữ liệu lên phiên bản 15** (thêm 12 đến 15) và không đảo ngược được. `sa run` tự nâng schema, nên **sao lưu trước khi nâng cấp bản chạy thật**.
- **`model_spec_version` của cấu hình mặc định không đổi**, nên chuỗi dự báo thật không bị cắt.
- **Thử mô hình mới:** `sa challenger` chạy tối đa 3 mô hình song song với mô hình chính. `sa promote` chỉ đổi mô hình chính khi đủ bốn điều kiện và có người duyệt. `sa experiment new` và `sa backtest` có thêm `--overlay`.
- **Học máy (đang tắt):** phương pháp `ml_trend`; hai cách tổng hợp `meta_model` và `regime_weighted`. Bản học được phải chờ duyệt.
- **Dữ liệu bổ sung (đang tắt):** phương pháp `market_context` và `fundamental`, mục cấu hình `data_source.extra`. Chưa có nguồn thật nào được xác nhận, xem [research.md](specs/003-ml-ensemble-promotion/research.md).
- **Cảnh báo mô hình kém dần:** đang bật, nhưng chỉ có tác dụng sau `sa backtest` và `sa monitor calibrate`.
- **Thông báo qua Telegram và email (đang tắt):** chỉ `sa run loop` gửi; mỗi cảnh báo gửi một lần cho mỗi kênh.
- **Dashboard:** thêm trang lịch sử, so sánh mô hình, trọng số, báo cáo tuần và tháng, kết quả backtest. Vẫn chỉ đọc.
- **Trang tổng quan:** lọc theo mã hoặc tên và theo trạng thái dự báo, ghim mã lên đầu bảng (lưu trong trình duyệt). Mỗi mã có đánh giá xu hướng (tốt, xấu…), mỗi khung có hướng của từng phương pháp. Khung thiếu dự báo được lấp bằng dự báo gần nhất chưa đáo hạn, có ghi ngày. Mỗi khung còn hiện 5 kỳ dự báo trước đó. Trên mọi trang, danh sách cảnh báo có thể mở ra và thu gọn.
- **`sa health`** hiện tỷ lệ phiên chạy thành công.
- **Backtest `--overlay`** đo cả champion lẫn ứng viên bằng tham số đã học khi cách tổng hợp phải học. Cảnh báo suy giảm và dải kỳ vọng cũng dùng dự báo đã học.
- **Safe mode** không làm mất dự báo của `meta_model` khi chưa có bản dự phòng: hệ thống bỏ phiếu bằng trọng số khởi tạo.
- **Thông báo chưa gửi được** vẫn được thử lại khi cảnh báo còn mở, kể cả sau khi mất mạng lâu.
- **Cảnh báo mới:** `degradation_warn`, `degradation`, `challenger_failed`, `training_failed`, `notify_failed`, `extra_data_missing`.
- **Cấu hình mới:** `champion_challenger.*`, `monitoring.sequential.*`, `alerting.push.*`, `data_source.extra.*`.
- Cách dùng: các mục từ “Thử mô hình mới và promotion” trong [docs/operations.md](docs/operations.md).

### Máy chủ web của dashboard (Phase 2, US3 lát F–G)

- **`sa serve`** chạy dashboard chỉ đọc và API `/api`; mọi trang cần đăng nhập. **`sa auth hash-password`** và **`sa auth new-api-key`** tạo thông tin đăng nhập.
- **Trên máy chủ:** service `web` chỉ nghe nội bộ, xem qua đường hầm SSH. Đặt `DASHBOARD_PORT` thì có thêm `proxy` (Caddy) mở cổng HTTPS. Không đặt biến nào thì dashboard tắt, `app` chạy như cũ.
- **Dùng chung nginx của dự án khác:** service `web` vào thêm mạng Docker `edge` với tên `stock-web`, để có `https://stock.aidd-solution.com` và `https://stock-api.aidd-solution.com` mà không mở thêm cổng. `scripts/deploy.py` tự tạo mạng này.
- **`DASHBOARD_NO_LOGIN=1`** cho xem không cần mật khẩu qua đường hầm SSH. Không dùng được khi mở cổng ra ngoài.
- **`scripts/deploy.py` không còn ghi đè cả file `.env`:** chỉ thay biến được đặt lần đó, giữ nguyên phần còn lại.
- **Phụ thuộc mới:** `fastapi`, `uvicorn`; nhóm `deploy` có `paramiko`.
- Cách bật: mục “Dashboard” trong [docs/operations.md](docs/operations.md).

### Tự học có người duyệt, drift và safe mode (Phase 2, US6)

- **Tự học mặc định tắt** (`learning.enabled: false`). Khi tắt, dự báo và `model_spec_version` không đổi. Bật lên thì `model_spec_version` đổi một lần.
- **Tái học theo lịch:** học trọng số và bộ hiệu chỉnh xác suất mỗi 20 phiên, qua sáu rào chắn, rồi **chờ người duyệt**. Lệnh mới: `sa refit`, `sa state list|approve|reject|rollback`. Backtest dùng cùng cách học và viết `learning_report.md`.
- **Nguồn sửa giá quá khứ:** có cảnh báo, và kết quả chấm liên quan được thay bằng bản “nghi vấn”.
- **Drift:** mỗi phiên đo dữ liệu, tín hiệu và nhãn dự báo so với giai đoạn phát triển. Đặt ngưỡng bằng `sa monitor calibrate`.
- **Safe mode:** tạm quay về trạng thái học đã duyệt trước đó khi dữ liệu bất thường; chỉ thoát bằng `sa monitor resume`.
- **Báo cáo:** thêm `sa report --type weekly` và `--type review`; báo cáo ngày và trang chờ duyệt nêu bản đang dùng, bản chờ và safe mode.
- **Cảnh báo mới:** `refit_rejected`, `approval_overdue`, `data_revised`, `drift`, `safe_mode`.
- **Cấu hình mới:** `learning.*`, `monitoring.drift.*`, `monitoring.safe_mode.*`.
- **Schema cơ sở dữ liệu lên phiên bản 11:** sao lưu trước khi nâng cấp bản chạy thật.
- Chi tiết: [contracts/learning.md](specs/002-daily-evaluation-dashboard/contracts/learning.md), [contracts/monitoring.md](specs/002-daily-evaluation-dashboard/contracts/monitoring.md), mục “Tự học” trong [docs/operations.md](docs/operations.md).

### Thêm phương pháp phân tích (Phase 2, US5)

- Thêm ba phương pháp `volume_wyckoff`, `patterns`, `quant`, đều **đang tắt**.
- **Đo phương pháp:** `sa backtest --ablation` (bỏ từng phương pháp, kiểm định có hiệu chỉnh Holm, thống kê từng mô hình nến) và `sa sensitivity` (lưới tham số, cảnh báo overfitting). Không lệnh nào dùng cửa sổ khóa.
- **Thí nghiệm gắn với cấu trúc:** `sa experiment new` ghi `registered_spec`; `--analyzers` đăng ký cấu trúc ứng viên. Chạy backtest bằng cấu trúc khác bản đăng ký thì bị từ chối.
- **Schema cơ sở dữ liệu lên phiên bản 10:** sao lưu trước khi nâng cấp bản chạy thật.
- **Cấu hình mới:** `significance.*`, `sensitivity.*`.
- **`model_spec_version` của cấu hình mặc định đổi một lần, có chủ đích**, vì đăng ký 7 chỉ báo thống kê mới. Dự báo thật trước đó vẫn được chấm riêng; scorecard tách làm hai, không gộp thống kê. Model spec mới chưa có dải kỳ vọng cho đến lần `sa backtest` đầu.
- Trước khi đưa lên máy chủ, đọc mục “Triển khai bản đổi model spec” trong `docs/operations.md`.

### Nguồn dữ liệu thứ hai và cổng chất lượng (Phase 2, US4)

- **Cổng chất lượng chặn phân tích:** mã có lỗi mức `ERROR` hoặc tỷ lệ phiên thiếu vượt ngưỡng trong 20 phiên cuối thì **không có dự báo**; dòng `analyze` là `blocked` kèm lý do, các mã khác vẫn chạy. Tắt bằng `quality.gate.enabled: false`. Cổng không áp cho backtest.
- **Nguồn dự phòng:** `data_source.fallback` được thử theo thứ tự khi nguồn chính `failed` (không chuyển khi `not_published`). Mỗi dòng giá ghi đúng nguồn đã trả file; đổi nguồn ghi `source_switch`, khác `source_revision`. `sa ingest --source`, `sa reprocess` dựng lại từ file của nhiều nguồn.
- **Đối chiếu giữa các nguồn:** `sa reconcile` và bước phụ `reconcile` (chỉ bật khi có nguồn dự phòng) so giá gốc và khối lượng, tách “thiếu ngày” với “lệch giá” và “lệch khối lượng”, kết luận `PASS`, `FAIL` hoặc `NO_DATA`; báo cáo ở `reports/reconcile/`. Bảng `reconciliation_results` chỉ thêm.
- **Cảnh báo mới:** `quality_blocked`, `source_fallback`, `reconcile_failed`, tự đóng khi hết tình huống.
- **Sự kiện doanh nghiệp từ nguồn ngoài:** thứ tự ưu tiên nhập tay, rồi nguồn ngoài, rồi suy ra; xung đột được báo cáo (mục “Xung đột nguồn” của báo cáo điều chỉnh) và nằm trong `actions_hash`. Chưa có nguồn thật khai báo sự kiện.
- **Hạ tầng gọi API dùng chung:** giới hạn tần suất, thử lại có chờ tăng dần, file JSON gộp xác định, chọn khoảng ngày cần gọi. Chưa có adapter nguồn thứ hai cụ thể: chờ chủ dự án khảo sát và xác nhận nguồn.
- **Cấu hình mới:** `quality.gate.*`, `reconcile.*`, `data_source.refetch_sessions`. Schema cơ sở dữ liệu lên phiên bản 9 (dựng lại `pipeline_runs`, `alerts`, `daily_bars_history`; thêm `reconciliation_results`): **sao lưu trước khi nâng cấp bản chạy thật**. `config_version` đổi, `model_spec_version` không đổi.
- Chi tiết: [data-model.md](specs/002-daily-evaluation-dashboard/data-model.md), [contracts/sources.md](specs/002-daily-evaluation-dashboard/contracts/sources.md), [quickstart.md](specs/002-daily-evaluation-dashboard/quickstart.md), [docs/operations.md](docs/operations.md).

### Giải thích, bảng điểm và dashboard (Phase 2, US3)

- **Giải thích song ngữ:** mỗi dự báo có câu giải thích tiếng Việt và tiếng Anh, lưu bất biến cùng dự báo (bảng `forecast_explanations`). Câu mở đầu chỉ lấy từ nhãn dự báo nên không nói ngược xu thế; điểm chưa hiệu chỉnh luôn gọi là “điểm tin cậy”. Bù cho dự báo cũ bằng `sa explain --backfill`.
- **Bảng điểm:** `sa scorecard` và bảng `scorecard_snapshots`. Có cửa sổ lũy kế, 60, 120, 250 phiên, khoảng tin cậy, chênh lệch so với baseline và dải kỳ vọng từ backtest. Ô chưa đủ mẫu hiện số nhưng không có nhãn tốt hay xấu.
- **Báo cáo hằng ngày:** bước phụ `report` viết `reports/daily/<ngày>/<vi|en>/report.{md,html}` kèm biểu đồ giá. `sa report --type daily --date --format --lang` xem lại. Có kênh xuất (exporter) cắm qua plugin.
- **Trợ giúp tiếng Anh:** mọi lệnh, nhóm lệnh và tùy chọn của `sa` có cả tiếng Việt và tiếng Anh.
- **Lớp web không phụ thuộc framework:** xác thực (`scrypt`, token phiên ký HMAC-SHA256, giới hạn đăng nhập sai), view, banner sức khỏe tính lúc xem, trang HTML không có `<script>`, kho mở chỉ đọc (`read_only=True`). Route HTTP, `sa serve` và `sa auth` **chưa có**: cần `uv add fastapi uvicorn` và `uv lock` do chủ dự án làm.
- **Sửa lỗi:** `sa run auto` (Windows Task Scheduler) trước đây không chạy các bước phụ `monitor` và `report`; nay chạy.
- **Cấu hình mới:** `monitoring.scorecard_windows`, `scorecard_band`, `min_effective_samples`; `explanation.max_same_direction`, `max_opposing`; `delivery.dashboard.*`. Schema cơ sở dữ liệu lên phiên bản 8. `config_version` đổi, `model_spec_version` không đổi.
- Chi tiết: [data-model.md](specs/002-daily-evaluation-dashboard/data-model.md), [contracts/dashboard.md](specs/002-daily-evaluation-dashboard/contracts/dashboard.md), [quickstart.md](specs/002-daily-evaluation-dashboard/quickstart.md).

### Hệ thống tự chạy trên máy chủ (Phase 2, US2)

- **Chạy trên Linux:** `sa run loop` chạy trong container Docker (`Dockerfile`, `docker-compose.yml`, user không phải root). Mỗi chu kỳ: `auto` → `monitor` → sao lưu nếu đến hạn; một phần lỗi không chặn phần sau. Container tự khởi động lại và có `HEALTHCHECK` theo file nhịp tim.
- **Triển khai một lệnh:** `scripts/deploy.py` kiểm tra cấu hình máy chủ (nêu rõ mục thiếu và số liệu), cài Docker nếu cần (`--install-docker`), cài hệ thống, và gia cố SSH, tường lửa, fail2ban (`--harden`). Cài lại không đụng `data/` và `config/`. Địa chỉ, người dùng và mật khẩu máy chủ chỉ ở biến môi trường, được che ở mọi đầu ra.
- **Cảnh báo:** bảng `alerts` và bước `monitor` cho năm tình huống (pipeline lỗi, phiên bị lỡ, dữ liệu cũ, đĩa đầy, sao lưu lỗi); mỗi tình huống một cảnh báo, gom trùng bằng ràng buộc dữ liệu. Xem bằng `sa alerts list|check|ack` và `sa health`.
- **Sao lưu và khôi phục:** `sa backup run|list|restore|verify` qua `restic` (mã hóa, giữ 7 ngày, 4 tuần, 6 tháng). Khôi phục đối chiếu từng file với `manifest.json`. Mặc định tắt (`backup.enabled: false`).
- **Chạy bù:** `sa rerun --from --to` chạy lại một khoảng ngày; dự báo bù không là dự báo thật và không gửi thông báo.
- **Bước phụ của pipeline:** `evaluate`, `monitor` (và chỗ cắm cho `learn`, `report`) chạy sau khi dự báo được lưu; lỗi một bước phụ không làm mất dự báo và không đổi trạng thái ngày chạy.
- **Cấu hình mới:** `monitoring.disk_percent_max` (80), `monitoring.data_stale_sessions` (1) và `backup.*`. Schema cơ sở dữ liệu lên phiên bản 7. `model_spec_version` không đổi.
- **Giới hạn đã biết:** `sa run auto` (Windows Task Scheduler) chưa chạy bước `monitor`; restic và triển khai chỉ kiểm bằng kho giả và `Remote` giả, nên cần nghiệm thu thủ công trên VPS thật; chưa có đích sao lưu nên FR-010 và SC-007 chưa nghiệm thu.
- Chi tiết: [docs/operations.md](docs/operations.md), [contracts/operations.md](specs/002-daily-evaluation-dashboard/contracts/operations.md), [data-model.md](specs/002-daily-evaluation-dashboard/data-model.md), [quickstart.md](specs/002-daily-evaluation-dashboard/quickstart.md).

### Chấm điểm hằng ngày (Phase 2, US1)

- **Chấm dự báo thật:** dự báo đã đủ 5 hoặc 20 phiên được chấm tự động, kèm kết quả từng phương pháp và năm baseline tính cho đúng mã và ngày dự báo (`sa evaluate`).
- **Tự chạy mỗi ngày:** `sa run daily` và `sa run auto` chấm sau khi lưu dự báo mới. Chấm điểm lỗi chỉ là cảnh báo, dự báo mới vẫn còn.
- **Trạng thái kết quả:** `ok`, `unevaluable` (không chấm được), `suspect` (nghi vấn). Chỉ `ok` của dự báo thật đầu tiên vào thống kê chính.
- **Không sửa kết quả cũ:** ba bảng mới `forecast_outcomes`, `signal_outcomes`, `baseline_outcomes` chỉ thêm. `sa evaluate --rescore` ghi dòng mới trỏ về dòng cũ, và chỉ khi kết quả thật sự đổi.
- **Báo cáo:** `data/artifacts/reports/evaluation/<run_id>.md`.
- **Cấu hình mới:** `evaluation.revision_tolerance` (mặc định 0,5%).
- **Nội bộ:** tách hàm `classify_return`, `day_baselines`, `symbol_label_codes` khỏi backtest để dùng chung; kết quả backtest không đổi.
- Chi tiết: [data-model.md](specs/002-daily-evaluation-dashboard/data-model.md), [contracts/evaluation.md](specs/002-daily-evaluation-dashboard/contracts/evaluation.md), [quickstart.md](specs/002-daily-evaluation-dashboard/quickstart.md).

## 0.1.0 – 2026-12-20

Bản đầu tiên: PoC dự báo xu thế cho 5 mã MBB, SSI, STB, VCB, VNM (Phase 1).

### Có gì

- **Dữ liệu:** tải hoặc nạp tay file CafeF, lưu nguyên bản, dựng lại được từ file gốc (`sa ingest`, `sa reprocess`).
- **Chất lượng:** phát hiện phiên thiếu và giá bất thường; điều chỉnh giá theo sự kiện doanh nghiệp; suy ra sự kiện còn thiếu (`sa quality`, `sa adjust`).
- **Dự báo:** 10 dự báo mỗi phiên từ ba phương pháp kỹ thuật, kèm lý do, lưu lại không sửa được (`sa analyze`).
- **Chạy tự động:** chạy sau mỗi phiên bằng Windows Task Scheduler, theo dõi phiên bị lỡ (`sa run`, `sa schedule`, `sa health`).
- **Kiểm định:** backtest so với năm baseline, có cửa sổ dữ liệu khóa và sổ thí nghiệm (`sa experiment`, `sa backtest`, `sa report`).
- **Mở rộng:** thêm phương pháp, chỉ báo hoặc nguồn giá bằng plugin, không sửa lõi (`sa plugins list`, `sa indicators list`).

### Giới hạn đã biết

- Chỉ có một nguồn dữ liệu là CafeF, chưa đối chiếu với nguồn độc lập.
- Sự kiện doanh nghiệp chưa nhập tay được suy ra từ CafeF và ghi là “chưa xác minh”.
- Chạy tự động chỉ có trên Windows.
- Trạng thái nghiệm thu từng tiêu chí ở [acceptance.md](specs/001-trend-forecast-poc/checklists/acceptance.md).
