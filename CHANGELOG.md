# Lịch sử thay đổi

Số phiên bản theo `version` trong `pyproject.toml`.

## Chưa phát hành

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
