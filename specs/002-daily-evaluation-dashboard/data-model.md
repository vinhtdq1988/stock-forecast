# Mô hình dữ liệu: chấm điểm hằng ngày (đợt US1)

Migration: `0006_outcomes.sql` (phiên bản schema 6). Ba bảng mới chỉ thêm, không sửa, không xóa; hai view đọc từ chúng. Bảng `forecasts` và `signals` của spec 001 giữ nguyên.

## Bảng

### `forecast_outcomes` — kết quả của một dự báo

| Cột | Ý nghĩa |
|---|---|
| `outcome_id` | Khóa chính (UUID) |
| `forecast_id` | Dự báo được chấm |
| `status` | `ok`, `unevaluable` hoặc `suspect` (xem “Trạng thái”) |
| `reason` | Lý do khi `status` khác `ok` |
| `target_date` | Phiên thứ N sau ngày dự báo, N = `horizon_sessions` của khung |
| `period_return` | `adj_close[target] / adj_close[t] - 1`, giá điều chỉnh theo cùng một bộ sự kiện |
| `thr` | Ngưỡng nhãn đã lưu cùng dự báo (không đọc lại từ cấu hình) |
| `actual` | Nhãn thực `UP`, `SIDEWAYS`, `DOWN` |
| `hit` | 1 nếu nhãn dự báo trùng `actual` |
| `directional_hit` | Đúng hướng; `NULL` khi dự báo là `SIDEWAYS` |
| `brier` | Tổng bình phương sai số ba lớp |
| `supersedes` | `outcome_id` của dòng bị thay thế; `NULL` nếu là dòng gốc |
| `data_snapshot` | JSON: giá và hệ số điều chỉnh đã dùng, `data_fingerprint`, `events` |
| `run_id`, `code_version`, `code_dirty`, `evaluated_at` | Truy ngược lần chạy và code |

### `signal_outcomes` — kết quả từng phương pháp

Khóa `(outcome_id, signal_id)`. Gồm `analyzer_id`, `direction` (-1, 0, 1), `hit`, `directional_hit`, `brier`, `informative` (phương pháp có chọn hướng hay không).

### `baseline_outcomes` — kết quả từng baseline

Khóa `(outcome_id, baseline)`. Năm baseline: `random`, `majority`, `persistence`, `buy_hold`, `climatology`.

- `p_up`, `p_side`, `p_down` cộng lại bằng 1. Với `climatology`, đây là tần suất từng lớp trong dữ liệu huấn luyện. Với `random`, đây là tỉ lệ chia đều của lần bốc ngẫu nhiên.
- `hit` và `directional_hit` là số thực trong 0..1, vì `random` ghi xác suất đoán trúng kỳ vọng.
- Baseline chỉ dùng dữ liệu đến ngày dự báo (FR-005). Cấu hình nhãn lấy từ snapshot cấu hình của dự báo.

## View

| View | Nội dung |
|---|---|
| `current_outcomes` | Dòng chưa bị thay thế (không có dòng nào có `supersedes` trỏ tới) |
| `scoring_outcomes` | Dòng `current_outcomes` có `status = 'ok'` của dự báo thật đầu tiên mỗi khóa (qua view `scoring_forecasts`). Đây là thống kê chính. |

## Trạng thái

| Trạng thái | Khi nào | Vào thống kê chính |
|---|---|---|
| `ok` | Đủ dữ liệu, giá nhất quán | Có |
| `unevaluable` | Mã tạm ngừng, thiếu `thr`, thiếu giá ngày đích trong khi đã có giá sau đó, hoặc quá ít nhãn huấn luyện để tính baseline | Không |
| `suspect` | Giá gốc ngày dự báo lệch `ref_close` quá `evaluation.revision_tolerance`; có `Q_PRICE_JUMP` trong `(t, target]`; hoặc có `price_mismatch` trong khoảng đó | Không |

Chưa đáo hạn, hoặc chưa có giá từ ngày đích trở đi: **chờ dữ liệu**. Không ghi dòng nào, lần sau chấm tiếp.

## Chạy lại không sinh dòng trùng

Ràng buộc nằm ở database, không chỉ ở code:

| Cơ chế | Tác dụng |
|---|---|
| Unique index `forecast_outcomes_one_root` | Mỗi dự báo có đúng một dòng gốc |
| Unique index `forecast_outcomes_one_successor` | Mỗi dòng bị thay thế tối đa một lần |
| Trigger chặn `UPDATE` và `DELETE` | Dòng đã ghi không đổi |
| Trigger `BEFORE INSERT` | Chặn ghi đè cùng khóa (kể cả `INSERT OR REPLACE`), dòng gốc thứ hai, người kế nhiệm thứ hai, và dòng thay thế khác dự báo |

Chấm lại (`sa evaluate --rescore`) chỉ ghi dòng mới, có `supersedes`, khi kết quả thật sự đổi (trạng thái, nhãn, ngưỡng, lợi suất, Brier hoặc `data_fingerprint`). Nếu không đổi thì không ghi gì.

## Cấu hình

| Khóa | Mặc định | Ý nghĩa |
|---|---|---|
| `evaluation.revision_tolerance` | `0.005` (0,5%) | Độ lệch tối đa giữa giá gốc hiện tại và `ref_close` lúc dự báo trước khi coi là `suspect` |

Khóa có giá trị mặc định trong schema (`EvaluationConfig`), nên `config/default.yaml` chưa cần chứa nó. Xem “Ghi chú” trong `tasks.md` (T016).

## Ghi chú

- Ngày dữ liệu mới nhất có thể sớm hơn ngày lịch hiện tại vì ngày lễ (ví dụ 30/04/2020 nghỉ, nên ngày cuối là 29/04/2020).
- Chấm điểm dùng giá điều chỉnh tại ngày đích (`adjust_series(as_of=target)`), cùng bộ sự kiện cho cả hai mức giá. Cổ tức hay chia tách trong khoảng chờ không làm nhãn thành “giảm”.
