# Kế hoạch

Kế hoạch cho [spec 003](spec.md). Tiêu chí chi tiết của từng tính năng nằm ở [features.md](../../docs/features.md) mục 3.

**Cổng Phase 2: được viết code và chạy test ngay, nhưng chưa được triển khai, chạy trên dữ liệu thật hay promotion cho tới khi Phase 2 đạt nghiệm thu** ([requirements.md](../../docs/requirements.md) mục 11, 12.1 và 22). Tại ngày 2026-12-25, code của spec 002 đã có đủ US1–US6, nhưng Phase 2 **chưa đạt**. Ba bằng chứng cần thời gian và dữ liệu thật, theo [implement-report.md](implement-report.md):

| Bằng chứng | Tình trạng |
|---|---|
| Pipeline tự chạy ít nhất 14 phiên liên tục, có chấm điểm mỗi phiên | Mới có 3 phiên |
| Ít nhất một chu kỳ tái học tự chạy, được duyệt và áp dụng | Chưa có, tự học đang tắt trên máy chủ |
| Kết quả ablation (đo đóng góp của từng phương pháp) trên dữ liệu thật | Đã chạy, chờ chủ dự án xác nhận |

Chủ dự án xác nhận Phase 2 đạt ở dòng C1 của `tasks.md`. Việc đầu tiên trong `tasks.md` là ghi lại tình trạng cổng; chưa đạt thì vẫn viết code, nhưng mọi việc trên dữ liệu thật phải chờ.

**Spec không có mâu thuẫn chặn kế hoạch.** Những điểm spec để mở hoặc dễ hiểu theo hai cách được chốt như sau:

| Điểm | Cách hiểu trong kế hoạch |
|---|---|
| FR-002 chỉ so các ngày sau lúc đăng ký, nhưng FR-003 (a) dùng backtest quá khứ | FR-002 áp cho so sánh trên dự báo thật. Backtest là bằng chứng riêng và phải chạy sau khi đăng ký thí nghiệm. |
| “60 phiên shadow” với h20 | Đếm phiên **đã có kết quả của cả hai mô hình**, tính riêng từng khung. Vì vậy h20 cần khoảng 80 phiên lịch. |
| δ mặc định: spec ghi 0, `features.md` mục E11 đề xuất 0,005 | Dùng 0 theo spec, vì đây là yêu cầu riêng của phase này và chặt hơn. Cận dưới ≥ 0 nghĩa là gần như phải tốt hơn rõ rệt, nên h20 rất khó đạt. Chủ dự án có thể chọn δ > 0, nhưng phải chọn **trước khi** đăng ký thí nghiệm. |
| Tên trong `features.md` khác tên trong kế hoạch | `ml_classifier` → `ml_trend`; `stacking` → `meta_model`; `regime_aware` → `regime_weighted`; `cusum_arl0` → `sequential.arl0_sessions`. Danh sách kênh gửi thành công tắc riêng cho từng kênh, theo FR-019. |
| Cảnh báo suy giảm cũng là mức `alert`, nên chặn luôn việc thay mô hình đang kém | Giữ đúng spec. Chủ dự án xem xét rồi đóng bằng `sa alerts ack` trước khi promotion. |
| Cảnh báo hiện chưa có mức `info`, `warn`, `alert` | Thêm bảng ánh xạ từ loại cảnh báo sang mức. |
| `tasks.md` hiện có | Viết trước lần sửa kế hoạch này. Phải cập nhật theo mục [Ràng buộc từ code hiện có](#ràng-buộc-từ-code-hiện-có) và danh sách file. |

## Cách tiếp cận

Phase 3 mở rộng đường chạy hiện có, không dựng hệ thống thứ hai. Champion và challenger dùng cùng hàm `forecast_days`, cùng dữ liệu và cùng cách chấm điểm, chỉ khác phần cấu hình. Mô hình học máy, meta-model và trọng số theo chế độ là plugin mới, học bằng đúng cơ chế tái học, duyệt và khôi phục của spec 002. Lý do chọn: một đường code thì so sánh mới công bằng, backtest mới phản ánh cách vận hành thật, và champion ít bị ảnh hưởng nhất.

### Quyết định chính

| # | Quyết định | Lý do |
|---|---|---|
| 1 | Challenger là một file cấu hình phủ lên cấu hình gốc. Chỉ được thay các mục `analyzers`, `aggregator`, `indicators`, `learning`. | Nhãn, khung và dữ liệu giống nhau thì hai mô hình mới so được. |
| 2 | Champion của một phiên = cấu hình gốc + promotion gần nhất có hiệu lực không muộn hơn phiên đó. | Chạy bù phiên cũ vẫn dùng đúng champion của phiên đó. |
| 3 | Challenger chạy sau khi mọi dự báo champion đã lưu, mỗi challenger bắt lỗi riêng. | Challenger lỗi không thể ảnh hưởng champion. |
| 4 | Các hàm đọc dự báo mặc định chỉ trả `role = 'champion'`. Nơi cần challenger phải ghi rõ. | Quên lọc thì kết quả vẫn an toàn. |
| 5 | Mô hình phân loại là hồi quy logistic ba lớp có phạt L2, viết bằng `numpy`. | Nhẹ, cho kết quả lặp lại được, dễ giải thích. `backtest/calibration.py` đã dùng cách giải tương tự nên không cần thêm thư viện. |
| 6 | Hệ số mô hình lưu dạng JSON trong `learned_states.params`, không dùng file `.pkl` như gợi ý ở F5.08. | Trọng số và mô hình được duyệt, khôi phục, sao lưu cùng nhau. Đọc file pickle có thể chạy mã lạ. |
| 7 | Không làm đổi `model_spec_version` của champion. Các thay đổi bị cấm nằm ở mục ngay dưới. | Đổi mã là cắt chuỗi dự báo thật đang tích lũy cho SC-002. |
| 8 | Mô hình học tại một mốc chỉ phụ thuộc dữ liệu đến mốc đó, cấu hình và seed. Nó không phụ thuộc bản trước hay việc bản trước có được duyệt không. | Backtest và vận hành ra cùng mô hình, và tính lại được tín hiệu ngoài mẫu của mọi mốc cũ. |

### Ràng buộc từ code hiện có

Các điểm này dễ bỏ sót vì vi phạm thường không gây lỗi ngay.

| Code hiện tại | Phải làm |
|---|---|
| `component_versions` đưa **mọi** chỉ báo đã đăng ký vào mã mô hình, kể cả chỉ báo không dùng | Không đăng ký chỉ báo mới, không tăng phiên bản chỉ báo cũ. Đặc trưng học máy và chế độ thị trường là hàm thuần trong `core/`. |
| `model_spec_version` băm toàn bộ các mục `analysis`, `aggregator`, `labels`, `corporate_actions`, và cả `learning` khi bật tự học | Không thêm trường vào các lớp cấu hình này, kể cả trường có giá trị mặc định. Tham số mới nằm trong `params` của plugin. |
| `pipeline_runs` có khóa (`run_id`, `step`, `symbol`) và ghi đè khi trùng. `sa run auto` và `monitor` đọc dòng `analyze` mới nhất | Challenger ghi bước riêng tên `challenger:<spec>`. Dùng lại tên `analyze` sẽ ghi đè kết quả của champion, và mở nhầm cảnh báo `quality_blocked`. |
| `run_learn` dùng chung một đối tượng cảnh báo `refit`; bộ đệm tín hiệu có một file cho mỗi mã | Tách cả hai theo spec. Nếu không, challenger đóng nhầm cảnh báo của champion, và các mô hình xóa bộ đệm của nhau. |
| Mọi biến môi trường bắt đầu bằng `SA_` được đọc thành khóa cấu hình | Tên biến của kênh gửi **không** dùng tiền tố `SA_`. Không theo gợi ý `SA_TELEGRAM_TOKEN` ở F0.06, vì chương trình sẽ báo khóa lạ. |
| Dịch vụ `web` chỉ nhận các biến của dashboard | Kiểm biến của kênh gửi trong `sa config` và lúc gửi, không kiểm lúc mở ứng dụng. Nếu không, bật Telegram làm dashboard không khởi động được. |
| Backtest chạy mỗi mã trong một tiến trình riêng, còn `ml_trend` học chung mọi mã | Huấn luyện mọi mốc ở tiến trình chính, rồi mới truyền mô hình sang tiến trình con. |
| `safe_mode_enabled` chỉ đúng khi `learning.enabled` | CUSUM bật safe mode cũng chỉ có tác dụng khi champion bật tự học. Tài liệu phải ghi rõ. |

### Challenger chạy hằng ngày

- **File phủ** ghép theo quy tắc của `config/loader.py`: từ điển ghép theo khóa, danh sách thay cả. Vì vậy mục `analyzers` trong file phủ phải ghi đủ mọi phương pháp muốn dùng.
- **Nội dung file phủ được lưu vào cơ sở dữ liệu** khi thêm challenger. Sửa file sau đó không đổi challenger đang chạy.
- **Cấu hình gốc đổi làm spec của challenger lệch bản đã đăng ký:** chỉ challenger đó dừng, kèm cảnh báo `challenger_failed`.
- **Challenger lỗi trong một phiên không được tự chạy lại**, vì `sa run auto` xét phiên đã xong theo champion. Phiên đó không được đếm vào shadow.
- **Chỉ đếm dự báo thật** (tạo trước giờ mở cửa phiên kế tiếp) của cả hai mô hình.
- `sa promote`, `sa challenger add` và `sa challenger close` giữ khóa chạy chung như `sa state approve`, để không đổi mô hình giữa lúc pipeline đang chạy.

### Cổng promotion

`sa promote --spec <mã>` kiểm tra bốn điều kiện và in kết quả từng điều kiện. Thiếu một điều kiện là từ chối.

| Điều kiện | Cách kiểm |
|---|---|
| (a) Backtest | So Brier (sai số xác suất, thấp hơn là tốt hơn) theo cặp cùng mã, ngày, khung trên vùng phát triển. Ít nhất một khung có p < `alpha / (số biến thể × số khung)`; khung còn lại có mức cải thiện trung bình ≥ −δ. Số biến thể đếm trên toàn dự án. |
| (b) Shadow | Mỗi khung có ≥ 60 phiên đã chấm của cả hai mô hình và cận dưới của mức cải thiện ≥ −δ. |
| (c) Cảnh báo | Không có cảnh báo mức `alert` đang mở. |
| (d) Người duyệt | Có `--confirm` và `--note`; người duyệt lấy từ `--by` hoặc tên người dùng máy, như `sa state approve`. |

Quy tắc đi kèm:

- Đang ở safe mode thì luôn từ chối.
- δ, số phiên tối thiểu và `alpha` lấy từ bản đã đăng ký, không lấy từ cấu hình hiện tại.
- Bằng chứng (a) phải là backtest chạy từ code đã commit và so với **champion hiện tại**. Đổi champion thì các challenger còn lại phải có bằng chứng mới và đếm lại phiên shadow.
- Số mẫu bootstrap (lấy mẫu lại) phải đủ cho ngưỡng nhỏ: ít nhất `20 / ngưỡng`.
- Khoảng tin cậy của (b) dùng khối dài N phiên. Khối dài `4 × N` như backtest sẽ là 80 phiên với h20, dài hơn cả chuỗi shadow.
- Với h20, báo cáo luôn ghi bước shadow chỉ xác nhận “không hỏng”.
- Hiệu lực từ phiên giao dịch sau phiên muộn nhất đã có dự báo hoặc đang tới lượt chạy.
- `--dry-run` chỉ in kết quả, không ghi gì.

### Học không rò rỉ (US2, US3)

1. Tại mốc học T, chỉ dùng mẫu có ngày đáo hạn ≤ T trừ khoảng cách an toàn, và không chạm cửa sổ khóa. Dùng lại `last_training_position` và `outside_locked`.
2. Phần cuối của mẫu dành cho hiệu chỉnh xác suất. Bỏ N phiên ở giữa phần huấn luyện và phần hiệu chỉnh để hai phần không chồng nhau.
3. Mỗi khung có một mô hình chung cho mọi mã. Đặc trưng là tỷ lệ, không phải giá tuyệt đối. Một hàm duy nhất tính đặc trưng cho cả lúc học và lúc dự báo.
4. Meta-model và trọng số theo chế độ chỉ học từ tín hiệu **ngoài mẫu**, tức tín hiệu do mô hình đã khóa trước ngày đó tạo ra.
5. Không hội tụ hoặc thiếu mẫu thì giữ bản cũ và mở cảnh báo. Chưa có bản nào được duyệt thì phương pháp học máy không cho tín hiệu.

Challenger dùng học máy cũng cần duyệt bản đầu bằng `sa state approve`. Phiên shadow chỉ được đếm từ lúc bản đó có hiệu lực.

**Chế độ thị trường** tính từ chỉ số chung đến ngày phân tích: biến động cao so với lịch sử thì là `high_vol`, còn lại xét xu hướng để ra `trending_up`, `trending_down` hoặc `ranging`. Độ rộng thị trường (tỷ lệ mã tăng so với mã giảm) chỉ dùng khi có nguồn toàn sàn. Chế độ thiếu mẫu dùng trọng số chung.

### Cảnh báo suy giảm (US6)

- Mỗi khung có một chuỗi: trung bình theo ngày của (Brier champion − Brier baseline). Baseline là baseline tốt nhất trong backtest tham chiếu và được cố định, để không chọn lại sau khi đã thấy kết quả.
- Dùng CUSUM (cộng dồn phần kém hơn mức tham chiếu, về 0 khi tốt trở lại). Ngưỡng tìm bằng mô phỏng lấy mẫu theo khối từ backtest, vì sai số các ngày gần nhau có liên quan.
- Mức 500 phiên áp cho **cả hệ thống**. Có hai khung nên mỗi chuỗi được chỉnh ở mức 1.000 phiên.
- Nửa ngưỡng mở `degradation_warn` (mức `warn`). Vượt ngưỡng mở `degradation` (mức `alert`).
- Sau `sa alerts ack`, chuỗi tính lại từ phiên kế tiếp.
- CUSUM bật safe mode là tùy chọn, mặc định tắt.

### Đối chiếu constitution

Đối chiếu với [constitution.md](../../.specify/memory/constitution.md). Không có ngoại lệ nào cần duyệt.

| Nguyên tắc | Kế hoạch đáp ứng ở đâu |
|---|---|
| I. Đúng thời điểm | Mục “Học không rò rỉ”; dữ liệu cơ bản chỉ dùng từ ngày công bố |
| II. Test trước, code sau | Mục [Cách kiểm thử](#cách-kiểm-thử); trong `tasks.md`, task test đứng trước task code |
| III. Kiểm thử theo loại thành phần | Dòng “Thành phần mới” ở mục Cách kiểm thử |
| IV. Chất lượng mã | Mỗi story phải đạt `scripts/check.py`; ngưỡng nằm trong cấu hình |
| V. Bằng chứng trung thực | Thí nghiệm đăng ký trước, promotion cần người duyệt, dự báo cũ không đổi |
| VI. Lõi độc lập | Kênh gửi và nguồn dữ liệu nằm sau adapter; test kiến trúc kiểm tự động |

### Thứ tự giao

| Bước | Nội dung | Lý do thứ tự |
|---|---|---|
| 0 | Ghi tình trạng cổng Phase 2; chạy bộ kiểm cho tới khi xanh để có mốc so sánh | Bắt buộc. Lần chạy gần nhất còn 2 test đỏ, xem mục [Rủi ro](#rủi-ro). Sao lưu cơ sở dữ liệu là việc C3 của chủ dự án, làm trước khi chạy trên dữ liệu thật |
| 1 | Nền tảng và US1 | Mọi cải tiến khác phải qua cổng này |
| 2 | US6 | SC-004 cần 30 ngày chạy thật, nên bật sớm |
| 3 | US2 | Tạo challenger thật đầu tiên |
| 4 | US3 | Cần tín hiệu ngoài mẫu của US2 |
| 5 | US5 | Đủ dữ liệu để hiển thị |
| Song song | US4 | Không phần nào phụ thuộc vào nó |

US4 bắt đầu bằng khảo sát nguồn miễn phí. Không có nguồn, hoặc nguồn không có ngày công bố, thì ghi lý do và bỏ phần đó; việc này không chặn nghiệm thu.

## File sẽ thêm／sửa

Đường dẫn tính từ `src/stock_analysis/`, trừ khi bắt đầu bằng `config/`, `tests/`, `docs/`, `specs/`, `deploy/` hoặc là file ở gốc repo. “Thêm” là file mới.

### Nền tảng và US1

- `adapters/storage/sqlite/migrations/0012_challengers.sql` — thêm; mở cột `role`, thêm `experiment_id`, bảng challenger và promotion, loại cảnh báo mới.
- `core/models.py` — sửa; `Forecast.role`, `experiment_id`; các loại cảnh báo mới.
- `core/severity.py` — thêm; ánh xạ loại cảnh báo sang mức.
- `core/challenger.py` — thêm; kiểu `Challenger`, `ChallengerEvent`, `Promotion` và hàm thuần chọn champion theo phiên.
- `core/ports.py` — sửa; cổng đọc, ghi challenger và promotion; tham số `role` cho các hàm đọc dự báo.
- `adapters/storage/sqlite/challengers.py` — thêm; cài đặt cổng trên.
- `adapters/storage/sqlite/repository.py` — sửa; ghép kho challenger vào `SqliteRepository`. US6 và US4 cũng sửa file này để ghép kho thông báo và kho dữ liệu bổ sung.
- `adapters/storage/sqlite/forecasts.py`, `adapters/storage/sqlite/outcomes.py` — sửa; lọc theo `role`, mặc định champion.
- `src/stock_analysis/config/schema.py`, `config/default.yaml` — sửa; mục `champion_challenger`.
- `src/stock_analysis/config/overlay.py` — thêm; đọc file phủ, từ chối mục không được phép.
- `backtest/comparison.py` — thêm; so cặp hai mô hình, khoảng tin cậy, ngưỡng theo số biến thể.
- `pipeline/challengers.py` — thêm; thêm, đóng và chạy challenger, bắt lỗi từng cái.
- `pipeline/promotion.py` — thêm; kiểm bốn điều kiện và ghi quyết định.
- `pipeline/experiments.py` — sửa; đăng ký δ, số phiên shadow, `alpha`; thêm khóa vào `LATE_KEYS` để thí nghiệm cũ không bị coi là lệch.
- `pipeline/daily.py`, `pipeline/analyze.py`, `pipeline/steps.py` — sửa; chạy challenger sau champion.
- `pipeline/evaluate.py` — sửa; chấm cả challenger.
- `pipeline/scorecard.py`, `pipeline/drift.py`, `pipeline/learn.py`, `pipeline/report.py`, `pipeline/explain.py`, `pipeline/session_state.py`, `reporting/daily_report.py`, `web/views.py` — sửa; rà từng lần đọc dự báo để không lẫn challenger.
- `pipeline/backtest.py`, `cli/commands/backtest.py`, `cli/commands/experiment.py` — sửa; tùy chọn `--overlay` và so với champion hiện tại.
- `cli/commands/challenger.py`, `cli/commands/promote.py` — thêm; lệnh `sa challenger` và `sa promote`. `cli/app.py` tự nạp lệnh mới nên không phải sửa.
- `cli/composition.py` — sửa; dựng champion theo phiên và các challenger.
- `cli/commands/run.py`, `cli/commands/rerun.py`, `pipeline/auto.py`, `pipeline/rerun.py` — sửa; chọn champion **sau khi** biết phiên cần chạy.
- `cli/commands/analyze.py` — sửa; dùng champion của ngày phân tích.
- `cli/commands/monitor.py`, `cli/commands/health.py` — sửa; đọc mã của champion hiện tại thay cho mã của cấu hình gốc.
- `web/context.py`, `web/app.py`, `web/api.py` — sửa; tính champion hiện tại cho mỗi yêu cầu, không giữ giá trị từ lúc khởi động máy chủ web.

### US6

- `adapters/storage/sqlite/migrations/0013_notifications.sql` — thêm; bảng `notifications`, loại sự kiện CUSUM.
- `backtest/sequential.py` — thêm; CUSUM và mô phỏng tìm ngưỡng.
- `pipeline/degradation.py` — thêm; dựng chuỗi hằng ngày, mở cảnh báo.
- `pipeline/monitor.py`, `cli/commands/monitor.py` — sửa; gọi giám sát suy giảm; `sa monitor calibrate` lưu thêm ngưỡng CUSUM.
- `core/learned.py` — sửa; `MonitorEventKind` thêm `sequential`.
- `core/notification.py` — thêm; kiểu thông báo, khóa chống trùng, cổng `Notifier`.
- `core/ports.py` — sửa; cổng đọc, ghi nhật ký gửi.
- `adapters/notifier/__init__.py`, `adapters/notifier/telegram.py`, `adapters/notifier/email.py` — thêm; hai kênh gửi (`httpx` và `smtplib`).
- `adapters/storage/sqlite/notifications.py` — thêm; nhật ký gửi.
- `pipeline/notify.py` — thêm; lọc mức, gom tin, gửi và ghi kết quả.
- `pipeline/cycle.py` — sửa; gọi `notify` cuối chu kỳ, sau sao lưu, để cả cảnh báo “phiên bị lỡ” và “sao lưu lỗi” cũng được gửi.
- `pipeline/success_rate.py` — thêm; tỷ lệ phiên chạy thành công.
- `pipeline/health.py`, `cli/commands/health.py` — sửa; hiện tỷ lệ này.
- `registry.py`, `logging_setup.py` — sửa; loại plugin `notifier`; che token và mật khẩu SMTP.
- `cli/commands/plugins.py` — sửa; `sa plugins list` ghi đúng kênh gửi đang bật hay tắt.
- `cli/commands/config.py` — sửa; báo tên biến môi trường còn thiếu của kênh đang bật.
- `cli/commands/run.py` — sửa; truyền `notify` vào chu kỳ và hiện kết quả.
- `deploy/server.env.example` — sửa; tên biến môi trường, không có giá trị thật. `docker-compose.yml` không phải sửa: dịch vụ `app` đã đọc cả file `.env`, còn dịch vụ `web` không được nhận các biến này.

### US2

- `core/ml_features.py` — thêm; hàm đặc trưng dùng chung.
- `core/linear_model.py` — thêm; kiểu mô hình đã lưu và hàm dự báo.
- `core/learned.py`, `core/context.py`, `core/forecasting.py` — sửa; mang mô hình đã duyệt tới phương pháp phân tích.
- `backtest/softmax_fit.py` — thêm; khớp logistic L2, báo rõ khi không hội tụ.
- `backtest/ml_training.py` — thêm; chọn mẫu, huấn luyện, hiệu chỉnh tại từng mốc.
- `backtest/refit.py`, `backtest/walk_forward_learning.py`, `backtest/engine.py` — sửa; huấn luyện theo mốc trước khi tạo tín hiệu.
- `analyzers/ml_trend.py` — thêm; phương pháp `ml_trend`.
- `pipeline/learn.py`, `cli/commands/refit.py`, `cli/commands/state.py` — sửa; tái học cho cả challenger, hiện chỉ số mô hình.

### US3

- `adapters/storage/sqlite/migrations/0014_regime.sql` — thêm; cột `regime` của dự báo.
- `core/models.py`, `adapters/storage/sqlite/forecasts.py` — sửa; trường `regime` của dự báo.
- `core/regime.py` — thêm; nhận diện chế độ.
- `aggregators/meta_model.py`, `aggregators/regime_weighted.py` — thêm; hai cách tổng hợp.
- `backtest/meta_learning.py`, `backtest/regime_learning.py` — thêm; học từ tín hiệu ngoài mẫu.
- `core/ports.py`, `core/forecasting.py`, `backtest/ablation.py` — sửa; truyền ngữ cảnh cho cách tổng hợp nào khai báo cần.
- `backtest/refit.py` — sửa; gọi hai phần học trên trong hàm tái học dùng chung.
- `reporting/aggregator_report.py` — thêm; báo cáo chung cho ba cách tổng hợp.
- `pipeline/backtest_extras.py` — sửa; tổng hợp lại cùng bộ tín hiệu bằng cả ba cách và ghi báo cáo trên.
- `core/explain.py` — sửa; nêu chế độ thị trường khi có.

### US5

- `web/history.py`, `web/comparison.py`, `web/weights.py`, `web/periodic.py`, `web/backtests.py` — thêm; dữ liệu cho từng trang, tách khỏi `web/views.py` vốn đã lớn.
- `web/templates/{history,comparison,weights,periodic,backtests,backtest}.html.j2` — thêm; các trang mới.
- `web/app.py`, `web/api.py`, `web/render.py`, `web/templates/base.html.j2` — sửa; đường dẫn, menu, API chỉ đọc.
- `web/views.py`, `web/templates/approvals.html.j2` — sửa; trang Chờ duyệt hiện thêm challenger đủ điều kiện và lệnh `sa promote`.
- `reporting/figures.py` — sửa; hình SVG cho lịch sử và trọng số. Trang vẫn không có JavaScript.
- `reporting/periodic_report.py` — sửa; dùng chung dữ liệu cho file và trang web, thêm phần champion–challenger.

### US4

- `specs/003-ml-ensemble-promotion/research.md` — thêm; kết quả khảo sát nguồn miễn phí.
- `adapters/storage/sqlite/migrations/0015_extra_data.sql` — thêm; bảng dòng tiền, độ rộng, chỉ tiêu quý.
- `core/extra_data.py` — thêm; kiểu dữ liệu và hàm cắt theo ngày phân tích.
- `core/ports.py` — sửa; cổng đọc, ghi dữ liệu bổ sung và cổng nguồn dữ liệu này.
- `adapters/storage/sqlite/extra_data.py` — thêm; đọc, ghi các bảng trên.
- `adapters/datasource/<nguồn>_extra.py` — thêm; tên chốt sau khảo sát nguồn.
- `pipeline/extra_data.py` — thêm; nạp dữ liệu, thiếu thì chỉ cảnh báo.
- `analyzers/market_context.py`, `analyzers/fundamental.py` — thêm; phương pháp cơ bản chỉ cho h20.
- `core/context.py`, `core/fingerprint.py` — sửa; đưa dữ liệu vào ngữ cảnh và vào dấu vân tay khi phương pháp có dùng.
- `pipeline/analyze.py`, `backtest/engine.py` — sửa; hai nơi dựng ngữ cảnh, dùng cùng một hàm cắt dữ liệu.

### Dùng chung

- `locales/vi.yaml`, `locales/en.yaml` — sửa; mọi chuỗi mới có đủ hai ngôn ngữ.
- `src/stock_analysis/config/schema.py`, `config/default.yaml` — sửa ở từng story có khóa mới hoặc plugin có tham số mới.
- `cli/composition.py` — sửa ở từng story có thành phần mới cần nối.
- `specs/001-trend-forecast-poc/contracts/{config,cli,plugins}.md` — sửa; test hiện có bắt buộc cấu hình khớp hợp đồng.
- `specs/002-daily-evaluation-dashboard/contracts/{learning,monitoring,dashboard}.md` — sửa; ghi phần mở rộng.
- `docs/operations.md`, `docs/plugins.md`, `README.md`, `CHANGELOG.md` — sửa; cách thêm challenger, promotion, bật thông báo.
- `tests/` — thêm và sửa theo mục [Cách kiểm thử](#cách-kiểm-thử).

## Dữ liệu／giao diện thay đổi

### Cơ sở dữ liệu

Bản mới nhất hiện là `0011`. Số thứ tự dưới đây đi theo thứ tự giao. US4 xong sớm hơn thì đổi số trước khi phát hành, không sửa bản đã phát hành.

| Bản | Thay đổi |
|---|---|
| `0012` | `forecasts.role` nhận `champion` hoặc `challenger`; thêm `experiment_id`, bắt buộc có khi là challenger. Bảng `challengers`, `challenger_events`, `promotions` chỉ ghi thêm. Thêm loại cảnh báo. |
| `0013` | Bảng `notifications`; `monitor_events.kind` thêm `sequential`. SQLite không sửa được `CHECK`, nên phải dựng lại `monitor_events` cùng chỉ mục và trigger. |
| `0014` | `forecasts.regime`, để trống khi cách tổng hợp không dùng chế độ. |
| `0015` | `flow_daily`, `market_breadth_daily`, `fundamentals_quarterly` (bắt buộc có `report_date`). |

Với `forecasts`, dùng cách của `0011`: bỏ view và chỉ mục, bỏ rồi thêm lại cột, sau đó tạo lại. Không dựng lại bảng vì nhiều bảng khác tham chiếu nó. Mọi dòng cũ đều là `champion` nên giá trị mặc định giữ đúng dữ liệu.

`promotions` lưu: spec cũ và mới, thí nghiệm, nội dung file phủ, kết quả từng điều kiện, người duyệt, ghi chú, thời điểm, phiên hiệu lực. Promotion được ghi vào thí nghiệm trong cùng một transaction.

### Mức cảnh báo

| Mức | Loại |
|---|---|
| `alert` | `pipeline_failed`, `pipeline_missed`, `data_stale`, `backup_failed`, `quality_blocked`, `safe_mode`, `degradation` |
| `warn` | `disk_high`, `source_fallback`, `reconcile_failed`, `refit_rejected`, `approval_overdue`, `data_revised`, `drift`, `degradation_warn`, `challenger_failed`, `training_failed`, `notify_failed` |
| `info` | `extra_data_missing` |

### Trạng thái học

`LearnedParams` thêm ba trường tùy chọn: mô hình `ml_trend`, meta-model và trọng số theo chế độ. Mỗi mô hình ghi phiên bản đặc trưng, hệ số, phép chuẩn hóa, bộ hiệu chỉnh, khoảng ngày học, tham số, seed và chỉ số. Trường trống **không** được đưa vào phép băm, để `state_id` của trạng thái cũ không đổi.

### Giao diện code

- Cách tổng hợp cũ vẫn dùng `combine(signals, weights)`. Cách mới khai báo `needs_extras = True` và nhận thêm chế độ cùng tham số đã học. Plugin cũ không phải sửa.
- `AnalysisContext` thêm mô hình đã duyệt và dữ liệu bổ sung, đều tùy chọn và đã cắt tại ngày phân tích.

### Lệnh

| Lệnh | Việc |
|---|---|
| `sa experiment new --overlay <file>` | Đăng ký thí nghiệm cho cấu trúc mới |
| `sa backtest --experiment <mã> --overlay <file>` | Đo cấu trúc mới và champion trên cùng dữ liệu |
| `sa challenger add --experiment <mã> --overlay <file>` | Bật shadow; từ chối khi chưa đăng ký, sai cấu trúc hoặc đã đủ 3 |
| `sa challenger list`, `sa challenger close <spec>` | Xem, đóng |
| `sa promote --spec <mã> [--dry-run] [--confirm --note <lý do>]` | Kiểm điều kiện, promotion |

### Cấu hình mới

Các mục dưới đây không ảnh hưởng dự báo nên không được làm đổi `model_spec_version`.

```yaml
champion_challenger:
  max_challengers: 3
  min_shadow_sessions: 60
  non_inferiority_margin: 0.0   # δ
monitoring:
  sequential:
    enabled: true
    arl0_sessions: 500          # số phiên trung bình giữa hai báo động giả
    trigger_safe_mode: false
alerting:
  push:
    enabled: false
    min_severity: alert
    telegram: {enabled: false}
    email: {enabled: false}
```

Token, mã chat, địa chỉ email và mật khẩu SMTP chỉ lấy từ biến môi trường: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_EMAIL_FROM`, `ALERT_EMAIL_TO`. Bật kênh mà thiếu biến thì `sa config` báo lỗi rõ tên biến, không in giá trị.

Tham số của `ml_trend`, `meta_model`, `regime_weighted` nằm trong file phủ của challenger. Cấu hình gốc không bật ba phần này.

### Chống gửi trùng

Khóa duy nhất là (ngày, loại, phạm vi, kênh). “Ngày” là ngày **mở** cảnh báo theo giờ Việt Nam. Vì vậy một cảnh báo mở nhiều ngày chỉ được gửi một lần, và cảnh báo đóng rồi mở lại trong cùng ngày không bị gửi lại. Hệ thống giữ chỗ trong bảng trước khi gửi.

- Lỗi chắc chắn chưa gửi, ví dụ không kết nối được: thử lại có giới hạn.
- Không rõ đã gửi hay chưa, ví dụ hết giờ chờ phản hồi: ghi `unknown` và không gửi lại.

### Tỷ lệ chạy thành công

Mẫu số là mọi phiên giao dịch trong khoảng xem, gồm cả phiên bị lỡ. Mỗi phiên thuộc một nhóm: “thành công ngay”, “thành công sau khi thử lại”, “thất bại hoặc bị lỡ”. Chờ nguồn có dữ liệu không tính là một lần lỗi.

### Dashboard

Trang mới: `/history`, `/comparison`, `/weights`, `/reports`, `/backtests`, `/backtests/{run_id}`. API thêm endpoint đọc cho lịch sử và so sánh. Không thêm endpoint ghi.

## Cách kiểm thử

Viết test trước cho từng phần. Test không gọi mạng: kênh gửi và nguồn dữ liệu đều là bản giả. Mỗi story chỉ xong khi `uv run python scripts/check.py` đạt.

| Phần | Test phải có |
|---|---|
| Migration | Nâng từ bản `0011` có dữ liệu: số dòng, nội dung, view, trigger và khóa ngoại giữ nguyên. Cập nhật các test đang ghim số phiên bản và số loại cảnh báo. |
| Champion không đổi | Chạy có và không có challenger (kể cả challenger lỗi): dự báo và báo cáo champion giống nhau, trừ mã chạy và thời điểm. `model_spec_version` và `state_id` mẫu không đổi, cả khi tự học tắt lẫn khi bật. Các dòng `pipeline_runs` của champion không bị ghi đè; challenger bị cổng chất lượng chặn không mở `quality_blocked`. |
| Lọc vai trò | Kho có cả hai vai trò: báo cáo, bảng điểm, drift, tái học và trang cũ không đọc nhầm challenger. |
| Thành phần mới (constitution III) | Phương pháp phân tích và cách tổng hợp mới: golden test (so với đầu ra mẫu đã lưu), ví dụ tính tay cho cách tổng hợp, và test chung chống nhìn trước tương lai. Kho lưu trữ, kênh gửi và nguồn dữ liệu mới: contract test (bộ test chung cho các adapter cùng loại). |
| US1 | Đủ 10 tiêu chí của spec. Thiếu lần lượt từng điều kiện; số biến thể tăng; safe mode; challenger thứ 4; chạy bù phiên trước promotion; máy chủ web đang mở khi promotion. |
| US2 | Quét mọi mốc: 0 mẫu rò rỉ và 0 mẫu chạm cửa sổ khóa. Đổi dữ liệu tương lai không đổi tín hiệu. Học hai lần ra cùng `state_id`. Đặc trưng lúc học bằng lúc dự báo. Backtest và vận hành ra cùng mô hình. |
| US2, chống kết quả giả | Nhãn xáo ngẫu nhiên: mô hình không được tốt hơn baseline có ý nghĩa. |
| US3 | Tín hiệu trong mẫu bị từ chối khi học. Thêm dữ liệu sau ngày D không đổi chế độ của D. Chế độ thiếu mẫu cho đúng trọng số chung. Ba cách tổng hợp dùng cùng tập ngày. |
| US4 | Đủ 5 tiêu chí của spec, trên dữ liệu mẫu có và không có ngày công bố. |
| US5 | Mỗi trang ở hai ngôn ngữ với dữ liệu nhiều tháng: không thiếu bản dịch, có miễn trừ trách nhiệm, không có thao tác ghi, cần đăng nhập. |
| US6 | Mô phỏng có seed: khoảng cách trung bình giữa hai báo động giả của cả hệ thống ≥ 500 phiên, trong sai số mô phỏng; chuỗi suy giảm cài sẵn bị phát hiện. |
| US6, thông báo | Tắt thì không gửi; chỉ bật Telegram; chạy lại cùng ngày; kênh lỗi; hết giờ chờ; cảnh báo mở sang ngày hôm sau không gửi lại. Đặt đủ biến môi trường thì cấu hình vẫn nạp được; bật kênh mà dịch vụ web không có biến thì dashboard vẫn chạy. Nội dung tin có miễn trừ trách nhiệm song ngữ. Quét log, cơ sở dữ liệu và nội dung tin để chắc không lộ token. |
| Kiến trúc | Phần học mới là hàm thuần. Test ranh giới hiện chỉ cho `httpx` ở `adapters/datasource/`; mở thêm đúng `adapters/notifier/telegram.py`. |
| Hiệu năng (SC-006) | 5 mã, 1 champion, 3 challenger, trong đó có challenger học máy: dưới 5 phút và dưới 4 GB RAM. Báo rõ nếu vượt 3 GB, vì `docker-compose.yml` giới hạn dịch vụ `app` ở 3 GB. |

**Việc chỉ kiểm được trên hệ thống thật, do chủ dự án làm:** thử migration trên bản sao dữ liệu thật; SC-002 (60 phiên thật được chấm); SC-004 (30 ngày liên tục); SC-005 (challenger chạy shadow thật); gửi thử một thông báo nếu bật.

## Rủi ro

| Rủi ro | Cách giảm |
|---|---|
| Bắt đầu khi Phase 2 chưa nghiệm thu | Chủ dự án chấp nhận rủi ro phải sửa lại code. Code Phase 3 chỉ chạy trên kho tạm. Trong lúc nghiệm thu Phase 2, máy chủ chỉ nhận commit chưa có code Phase 3, vì `sa run` tự nâng schema. |
| Challenger lẫn vào báo cáo hoặc bảng điểm chính | Mặc định chỉ đọc champion, kèm test trên kho có cả hai vai trò. |
| Chuỗi dự báo thật bị cắt vì `model_spec_version` đổi ngoài ý muốn | Test ghim mã băm của cấu hình mặc định. |
| Mốc so sánh chưa xanh: lần chạy gần nhất có 2 test thời gian tải trang vượt 2,0 giây (2,26 và 2,30 giây), chạy riêng thì đạt | Chạy lại cả bộ khi máy rảnh. Vẫn đỏ thì tìm nguyên nhân và sửa trước khi viết code Phase 3. Không nới giới hạn 2 giây. |
| Sau promotion, sửa cấu hình gốc hoặc tăng phiên bản một thành phần làm champion khác với bản đã duyệt | So spec tính được với spec trong `promotions`; lệch thì dừng, không âm thầm chạy mô hình chưa duyệt. Thông báo lỗi nêu cả hai mã và cách xử lý: quay lại cấu hình hoặc commit cũ. Muốn giữ thay đổi thì đưa nó qua cổng promotion. `docs/operations.md` nhắc kiểm việc này **trước khi** triển khai, vì dừng là mất phiên. |
| Số mẫu bootstrap lớn làm hết bộ nhớ: 50 biến thể cần 40.000 mẫu, bảng trọng số 2.000 ngày chiếm khoảng 640 MB | Tính theo từng lô nhỏ và chỉ giữ hiệu số của mỗi mẫu. |
| Mô hình học máy đẹp giả | Kiểm rò rỉ ở mọi mốc, test nhãn xáo ngẫu nhiên, ngưỡng chặt theo số biến thể, bắt buộc shadow. |
| Ngưỡng (a) quá chặt vì số biến thể đếm trên toàn dự án | Chấp nhận. Không promotion được challenger nào vẫn là kết quả hợp lệ. |
| h20 gần như không đạt (b) khi δ = 0 | Nêu rõ trong báo cáo. Chủ dự án cân nhắc δ trước khi đăng ký thí nghiệm. |
| Champion mới kém hơn dự kiến sau promotion | Giữ champion cũ làm challenger để tiếp tục so. Quay lại champion cũ cũng phải qua cổng, vì spec không nêu đường tắt. |
| Backtest tham chiếu khác thị trường hiện tại làm CUSUM báo sai | Ghi rõ khoảng dữ liệu tham chiếu; chạy lại `sa monitor calibrate` khi đổi champion. |
| Cả máy chủ ngừng thì không gửi được thông báo | Ngoài khả năng của bước `notify`; ghi trong `docs/operations.md`. Banner dashboard vẫn hiện phiên bị lỡ sau khi máy chạy lại. |
| Không có nguồn miễn phí cho US4 | US4 tách riêng và tắt mặc định, không chặn nghiệm thu. |
| SC-004 không cho phép lỗi phiên nào trong khoảng 21 phiên | Giao US6 sớm để có thời gian chạy lại nếu một đợt 30 ngày không đạt. |

### Cần chủ dự án xác nhận

Chưa câu nào được chủ dự án xác nhận. Câu 1 chặn việc trên dữ liệu thật, không chặn việc viết code. Câu 2 đến 4 không chặn việc sinh `tasks.md`: tạm dùng đề xuất trong bảng cho tới khi chủ dự án chọn khác.

| # | Câu hỏi | Tạm dùng |
|---|---|---|
| 1 | Phase 2 đã đạt nghiệm thu chưa? | Coi là **chưa đạt**: viết code được, chưa dùng trên dữ liệu thật. |
| 2 | Giữ δ = 0, hay chọn một giá trị dương cho h20? | δ = 0, đúng mặc định của spec. Muốn đổi thì đổi trước khi đăng ký thí nghiệm. |
| 3 | Đếm số biến thể trên toàn dự án hay chỉ trong thí nghiệm? | Toàn dự án. Cách này chặt hơn cách đếm theo thí nghiệm ở F11.04. |
| 4 | Bảng mức cảnh báo ở trên có đúng ý không? Bảng này quyết định cảnh báo nào chặn promotion và cảnh báo nào được gửi. | Dùng bảng ở mục “Mức cảnh báo”. |
