# Hợp đồng: giám sát drift và safe mode (US6)

Nguồn: [spec.md](../spec.md) FR-036, FR-037. Drift là khi dữ liệu hoặc tín hiệu hiện tại khác nhiều so với giai đoạn đã học. Safe mode là chế độ an toàn: tạm quay về trạng thái học đã duyệt trước đó.

## Số đo mỗi phiên

Mỗi số đo so `monitoring.drift.window` phiên gần nhất với phân phối tham chiếu, bằng PSI (chỉ số đo mức khác nhau giữa hai phân phối).

| Tên | Nội dung |
|---|---|
| `feature:ret_1` | Lợi suất một phiên |
| `feature:range_pct` | (cao − thấp) / đóng cửa |
| `feature:volume_ratio` | Khối lượng / trung bình 20 phiên |
| `feature:vol_20` | Độ lệch chuẩn lợi suất 20 phiên |
| `signal:<phương pháp>:<khung>` | Tỷ lệ tăng, đi ngang, giảm và im lặng của một phương pháp |
| `forecast:<khung>` | Tỷ lệ nhãn dự báo. Đây là số đo “dự báo bất thường” |

- **Chỉ dùng đặc trưng dạng tỷ lệ**, vì giá tuyệt đối luôn trôi theo thời gian.
- Đặc trưng được chia thành 10 khoảng theo phân vị của dữ liệu tham chiếu. Tín hiệu và nhãn chia theo loại.
- `PSI = Σ (a − b) · ln(a / b)`. Tỷ lệ dưới 0,0001 được nâng lên 0,0001, nên khoảng rỗng không sinh vô cực.
- Dưới 20 phiên dữ liệu thì không tính số đo đó.
- Mỗi (mã, khung, ngày) chỉ lấy dự báo được tạo sớm nhất.
- Chạy bù (`sa rerun`) không kiểm drift, vì số đo phải theo đúng thứ tự phiên.

## Ngưỡng

`sa monitor calibrate` tính ngưỡng từ **dữ liệu phát triển** (các cửa sổ không khóa): trượt một cửa sổ cùng độ dài, tính PSI từng vị trí, rồi lấy phân vị `quantile`. Mỗi lần hiệu chỉnh thêm một bản tham chiếu mới, bản cũ còn nguyên.

Tham chiếu của `forecast:<khung>` dựng theo trạng thái học đang dùng. Vì vậy **nên chạy lại `sa monitor calibrate` sau khi duyệt hoặc khôi phục trạng thái học**.

Chưa có tham chiếu của `model_spec_version` hiện hành thì chỉ ghi số quan sát được, **không cảnh báo**.

Một số đo được coi là drift khi vượt ngưỡng đủ `consecutive_sessions` phiên liên tiếp. Đứt một phiên thì đếm lại từ đầu.

## Nguồn sửa giá quá khứ

Một phiên bị coi là “nguồn đã sửa” khi lịch sử giá có dòng thay thế vì `source_revision` và giá đóng cửa cũ lệch giá hiện tại quá `evaluation.revision_tolerance`. Dòng suy ra (`derived`) được thay bằng giá thật thì không tính.

- **Mỗi phiên:** xét các lần sửa trong `revision_lookback` phiên gần nhất. Lần sửa mới có cảnh báo `data_revised`.
- **Khi chấm điểm:** dự báo có ngày bị sửa trong `[ngày dự báo, ngày đáo hạn]`, sau khi dự báo được tạo, thì kết quả là “nghi vấn”. Kết quả đã chấm được thay bằng bản mới trỏ về bản cũ.

## Safe mode

Safe mode chỉ hoạt động khi `learning.enabled` và `monitoring.safe_mode.enabled` cùng bật. Tắt thì vẫn có cảnh báo.

| Tình huống | Bật? | Khóa sự kiện |
|---|---|---|
| Nguồn sửa giá quá khứ vượt ngưỡng | Có | `data_revised:<mã>:<ngày>:<giờ thay>` |
| Drift kéo dài **và** `forecast:*` vượt ngưỡng trong phiên | Có | `drift_anomaly:<phiên bắt đầu chuỗi drift>` |
| Một hoặc mọi số đo drift, không kèm dự báo bất thường | Không, chỉ cảnh báo | — |

- **Khóa `drift_anomaly`** được ghi cho từng ngày bắt đầu chuỗi drift, không chỉ chuỗi sớm nhất. Chuỗi vượt ngưỡng của chính `forecast:*` không được tính là drift đầu vào.
- **Bắt đầu áp dụng** từ phiên kế tiếp.
- **Trạng thái dự phòng:** `previous_state` là bản được duyệt ngay trước bản đang dùng, xét tại **thời điểm bật** safe mode. Duyệt bản mới trong lúc safe mode không đổi bản dự phòng. Không có, hoặc chọn `equal_weights`, thì dùng trọng số khởi tạo và không hiệu chỉnh. Với `meta_model`, trường hợp này bỏ phiếu bằng trọng số khởi tạo thay cho mô hình đã học.
- **Dự báo** mang cờ `safe_mode` và `uncertain`; câu giải thích nêu rõ safe mode thay cho câu “các phương pháp chưa thống nhất”.
- **Báo cáo ngày, gói tháng và dải cảnh báo của dashboard** nêu lý do và lệnh thoát.
- **Không tự thoát.** Chỉ `sa monitor resume --reason` mới thoát, có ghi người và lý do.
- **Sự kiện cũ không bật lại.** Mọi khóa sự kiện thấy trước lúc thoát coi như đã được xem xét. Khóa mới thì bật lại.
- Tái học vẫn tạo được bản chờ duyệt, nhưng không tự áp dụng.

## Cảnh báo

| Loại | Đối tượng | Cách đóng |
|---|---|---|
| `drift` | Tên số đo | Tự đóng khi hết chuỗi vượt ngưỡng |
| `safe_mode` | `safe_mode` | Tự đóng sau khi người dùng `resume` |
| `approval_overdue` | Mã trạng thái | Tự đóng khi duyệt, từ chối hoặc bị thay |
| `refit_rejected` | `refit` | Tự đóng khi trạng thái học mới nhất không còn là bản bị rào chắn từ chối |
| `data_revised` | Mã cổ phiếu | Chờ người đóng bằng `sa alerts ack` |

## Phần mở rộng của spec 003

### Cảnh báo mô hình kém dần (CUSUM)

CUSUM cộng dồn phần mô hình kém hơn mức tham chiếu, và về 0 khi mô hình tốt trở lại. Nhờ vậy có thể xem mỗi ngày mà không làm tăng báo động giả.

- **Chuỗi theo dõi:** mỗi khung một chuỗi, là trung bình theo ngày của (Brier champion − Brier baseline).
- **Baseline** là cách đoán đơn giản có Brier trung bình thấp nhất trong backtest gần nhất của champion. Nó được cố định lúc hiệu chỉnh.
- **Ngưỡng** do `sa monitor calibrate` tìm bằng mô phỏng, sao cho cả hệ thống trung bình `monitoring.sequential.arl0_sessions` phiên (mặc định 500) mới có một báo động giả. Với hai khung, mỗi chuỗi được đặt ở mức 1.000 phiên.
- **Mức cảnh báo:** chạm nửa ngưỡng mở `degradation_warn`; chạm ngưỡng mở `degradation`.
- **Sau `sa alerts ack`,** chuỗi tính lại từ ngày kế tiếp ngày cuối đã xem.
- **Chưa có ngưỡng** (chưa chạy backtest hoặc chưa hiệu chỉnh) thì không cảnh báo. Đổi champion thì phải hiệu chỉnh lại.
- **Safe mode:** `trigger_safe_mode: true` cho phép CUSUM bật safe mode, nhưng chỉ có tác dụng khi champion bật tự học.

### Mức cảnh báo

Mức `alert` chặn promotion và là mức tối thiểu mặc định để gửi thông báo.

| Mức | Loại |
|---|---|
| `alert` | `pipeline_failed`, `pipeline_missed`, `data_stale`, `backup_failed`, `quality_blocked`, `safe_mode`, `degradation` |
| `warn` | `disk_high`, `source_fallback`, `reconcile_failed`, `refit_rejected`, `approval_overdue`, `data_revised`, `drift`, `degradation_warn`, `challenger_failed`, `training_failed`, `notify_failed` |
| `info` | `extra_data_missing` |

`extra_data_missing` tự đóng khi một phiên sau nạp đủ dữ liệu bổ sung.

### Gửi thông báo và chống gửi trùng

Mặc định không gửi gì. Một kênh chỉ gửi khi cả `alerting.push.enabled` và `enabled` của kênh đó đều bật. Bước gửi chạy ở cuối mỗi chu kỳ của `sa run loop`.

Mỗi tin có khóa (ngày mở cảnh báo theo giờ Việt Nam, loại, đối tượng, kênh). Hệ thống giữ chỗ trong bảng `notifications` **trước** khi gửi.

| Kết quả | Nghĩa | Gửi lại? |
|---|---|---|
| `sent` | Đã gửi | Không |
| `failed` | Chắc chắn chưa gửi, ví dụ không kết nối được | Có: 5 lần đầu mỗi chu kỳ một lần, sau đó cách nhau ít nhất 3 giờ, cho tới khi cảnh báo đóng |
| `unknown` | Không rõ, ví dụ hết giờ chờ phản hồi | Không |

Cảnh báo mở nhiều ngày chỉ gửi một lần. Kênh lỗi mở `notify_failed` và không làm hỏng pipeline. Cảnh báo `notify_failed` không được gửi đi.

## Lệnh và mã thoát

| Lệnh | 0 | 1 | 2 |
|---|---|---|---|
| `sa monitor status [--json]` | Luôn | — | — |
| `sa monitor calibrate [--json]` | Đã lưu tham chiếu | Chưa đủ dữ liệu | — |
| `sa monitor resume --reason` | Đã thoát | — | Thiếu lý do hoặc không ở safe mode |
