# Hợp đồng: tự học trọng số và hiệu chỉnh xác suất (US6)

Nguồn: [spec.md](../spec.md) FR-031 đến FR-035. Giá trị mặc định nằm ở [plan.md](../plan.md), mục “Dữ liệu／giao diện thay đổi”.

Tự học **mặc định tắt** (`learning.enabled: false`). Khi tắt, dự báo và `model_spec_version` giống hệt trước đây.

## Mốc học và mẫu hợp lệ

Mốc `T` lấy từ `TrainingSchedule`: các mốc cách nhau `learning.refit_every` phiên, đếm từ `backtest.test_windows.first`. Lỡ đúng ngày mốc thì phiên sau học bù với cùng `T`.

Một mẫu là (mã, khung, ngày dự báo). Mẫu chỉ hợp lệ khi có đủ ba điều kiện:

1. Ngày đáo hạn không sau `T` trừ `embargo` phiên (cùng khoảng cách an toàn với backtest).
2. Khoảng `[ngày dự báo, ngày đáo hạn]` không chạm cửa sổ còn khóa.
3. Kết quả đã chấm (nếu có) không phải “nghi vấn” hoặc “không chấm được”.

Chỉ `backtest/refit.py` chọn mẫu. Backtest và vận hành đều gọi hàm này.

Số mẫu hiệu dụng của một khung = số ngày dự báo khác nhau / số phiên của khung. Năm mã cùng ngày chỉ tính là một, vì chúng tương quan cao.

## Tính trọng số

Tính riêng cho từng khung.

1. **Chia mẫu theo thời gian.** Nửa đầu số ngày để ước lượng, nửa sau để chấm. Mẫu ước lượng có ngày đáo hạn từ ngày chấm đầu tiên trở đi bị bỏ (purge).
2. **Xác suất của phương pháp.** Tần suất từng nhãn theo hướng tín hiệu, `p(c|d) = (n_dc + 10·q_c) / (n_d + 10)`. `q` là tần suất nhãn chung (climatology) của phần ước lượng. Số 10 giữ cho hướng hiếm gặp không cho xác suất cực đoan.
3. **`skill = 1 − Brier(phương pháp) / Brier(climatology)`**, chấm trên cùng các mẫu.
4. **Trọng số thô** tỷ lệ với `max(0, skill)`.
5. **Co về đều:** `(1 − shrinkage) · thô + shrinkage · đều`.
6. **Đưa về vùng thỏa giới hạn.** Tìm một số `λ` để `Σ clip(w + λ, thấp, cao)` đúng bằng tổng cần có. `thấp`, `cao` là phần giao của `weight_bounds` và `trọng số cha ± max_weight_delta`. Không có nghiệm thì báo lỗi.

Chưa có trạng thái cha thì so với trọng số trong cấu hình, đã chia cho tổng.

| Ca riêng | Cách xử lý |
|---|---|
| Mọi `skill` ≤ 0 | Trọng số bằng nhau, bỏ qua giới hạn mức thay đổi |
| Phương pháp có dưới `min_samples` tín hiệu không rỗng | Giữ trọng số cũ, ghi lý do; các phương pháp khác chia phần còn lại |
| Chỉ có một phương pháp | Trọng số bằng 1 |

## Hiệu chỉnh xác suất (`bias_temperature`)

`p' = softmax(log p / nhiệt_độ + b)`, với `b` của lớp đi ngang luôn bằng 0. Khớp bằng cách giảm log-loss trên đầu ra của **đúng bộ trọng số vừa học**. Nhiệt độ nằm trong `[0,05; 20]`. Xác suất dưới `1e-6` được nâng lên `1e-6` trước khi lấy log.

Hiệu chỉnh áp **trước** khi chọn nhãn. Dưới `calibration.min_samples` mẫu thì không hiệu chỉnh (`calibration: null`) và ghi lý do.

ECE: chia theo xác suất của lớp cao nhất, nhóm rộng 0,1 (cùng hàm với báo cáo backtest).

## Rào chắn

Phần kiểm tra là `noninferiority_window` ngày hợp lệ cuối cùng. Hệ thống học thử trên phần trước đó (có purge), so với trạng thái cha trên phần kiểm tra, rồi mới học lại đến `T`.

| Thứ tự | Tên | Đạt khi |
|---|---|---|
| 1 | `effective_samples` | Số mẫu hiệu dụng của phần học thử ≥ `min_effective_samples` |
| 2 | `finite` | Không có `NaN` hay vô cực |
| 3 | `weight_bounds` | Mọi trọng số trong `weight_bounds` (bỏ qua khi chỉ có một phương pháp) |
| 4 | `max_change` | Không trọng số nào đổi quá `max_weight_delta` (bỏ qua khi về trọng số đều) |
| 5 | `noninferiority` | Brier ứng viên ≤ Brier trạng thái cha + `noninferiority_margin` |
| 6 | `ece` | ECE ứng viên không cao hơn trạng thái cha (chỉ khi ứng viên có hiệu chỉnh) |

- Rào chắn 2 đến 4 kiểm **bản học lại đến `T`** (bản sẽ được dùng). Rào chắn 5 và 6 kiểm **bản học thử**, vì chỉ bản này chưa thấy phần kiểm tra.
- Rào chắn `weight_bounds` chỉ xét phương pháp có học lại; phương pháp giữ trọng số cũ được bỏ qua.
- Khi khớp hiệu chỉnh có thêm một lực kéo rất nhẹ (`1e-6`) về phía “không hiệu chỉnh”, để lời giải luôn duy nhất.

Mỗi rào chắn cho `passed`, `failed` hoặc `insufficient`. Rào chắn 1 không đủ thì cho `insufficient`, **không phải** `failed`: khung đó giữ nguyên tham số cũ. Mọi khung đều `insufficient` thì không tạo ứng viên. Có một `failed` thì cả ứng viên bị từ chối.

Với h20, 60 phiên chỉ là khoảng 3 mẫu độc lập. Rào chắn 5 là kiểm tra “không hỏng”, không phải bằng chứng tốt hơn.

Kết quả của một lần tái học: `candidate`, `rejected`, `no_new_labels` (dữ liệu học giống trạng thái cha hoặc lần học gần nhất) hoặc `insufficient`.

## Trạng thái học

Trạng thái bất biến. Khung JSON của `params`, theo từng khung dự báo:

```json
{"h5": {"weights": {"trend": 0.4, "momentum": 0.6},
        "calibration": {"temperature": 1.2, "bias_up": 0.1, "bias_down": -0.05},
        "skills": {"trend": 0.01, "momentum": 0.02},
        "n_samples": 9000, "n_effective": 360.0, "notes": []}}
```

`guards` là danh sách `{"horizon", "name", "status", "value", "limit", "detail"}`. `value` và `limit` có thể rỗng.

**Mã trạng thái** là 16 ký tự đầu của SHA-256 trên: `model_spec_version`, mã trạng thái cha, `T`, tham số, kết quả rào chắn và dấu vân tay dữ liệu học. Không gồm giờ tạo, lần chạy hay nơi gọi, nên backtest và vận hành cho cùng mã.

**Nguồn gốc** lưu kèm: `run_id`, phiên bản code, giờ tạo.

## Vòng đời

| Sự kiện | Kết quả |
|---|---|
| `created` | `pending`: chờ duyệt, chưa được dùng |
| `approved`, `restored` | `active`; bản đang dùng trước đó thành `superseded` |
| `rejected` | `rejected`, do rào chắn hoặc do người dùng |
| `superseded` | `superseded`, ví dụ có bản chờ mới hơn |

- Sự kiện chỉ ghi thêm, kèm người, thời điểm, ghi chú. “Người” là `--by`, mặc định là tên người dùng của hệ điều hành. Hệ thống tự làm thì ghi `system`.
- Khôi phục chỉ nhận bản đã từng được duyệt.
- Dự báo ngày *t* dùng bản được duyệt hoặc khôi phục gần nhất tại `min(bây giờ, giờ mở cửa phiên kế tiếp)`, có `T` không sau *t* và cùng `model_spec_version`.
- `auto_apply: true` duyệt ngay ứng viên đạt rào chắn, trừ khi đang ở safe mode.
- Backtest tự áp dụng ứng viên đạt rào chắn vì không có người duyệt.

## Lệnh và mã thoát

| Lệnh | 0 | 1 | 2 |
|---|---|---|---|
| `sa refit [--dry-run] [--json]` | Chạy xong, kể cả khi ứng viên bị từ chối hay chưa đủ mẫu | Lỗi dữ liệu | `learning.enabled: false` |
| `sa state list [--json]` | Luôn | — | — |
| `sa state approve\|reject ID --note` | Đã ghi | — | Mã lạ hoặc không còn chờ duyệt |
| `sa state rollback --to ID --note` | Đã ghi | — | Mã lạ, chưa từng được duyệt hoặc đang được dùng |

`--dry-run` không ghi trạng thái, sự kiện hay cảnh báo; chỉ ghi bộ đệm tín hiệu. `sa refit` luôn học lại mốc hiện hành, kể cả khi mốc đó đã học. `sa sensitivity` không chạy kèm tự học.

## Phần mở rộng của spec 003

Ba thành phần dưới đây học tại cùng mốc `T`, cùng quy tắc chọn mẫu, rào chắn, duyệt và khôi phục như trên. Cả ba đều tắt trong cấu hình gốc và chỉ được thử qua challenger (mô hình ứng viên chạy song song).

| Thành phần | Học gì | Khi thiếu mẫu hoặc không hội tụ |
|---|---|---|
| `ml_trend` (phương pháp học máy) | Hồi quy logistic ba lớp trên các đặc trưng dạng tỷ lệ; mỗi khung một mô hình chung cho mọi mã | Giữ bản cũ và mở cảnh báo `training_failed`. Chưa có bản nào được duyệt thì phương pháp không cho tín hiệu |
| `meta_model` (cách tổng hợp) | Cách kết hợp tín hiệu của các phương pháp và chế độ thị trường | Như trên. Chưa có bản được duyệt thì khung đó không có dự báo, kèm lý do |
| `regime_weighted` (cách tổng hợp) | Trọng số riêng cho từng chế độ thị trường | Chế độ có dưới `min_regime_effective` mẫu hiệu dụng dùng trọng số chung |

- **Tín hiệu ngoài mẫu:** hai cách tổng hợp chỉ học từ tín hiệu do mô hình đã khóa trước ngày đó tạo ra.
- **Hiệu chỉnh xác suất:** dùng các phiên cuối của dữ liệu học, sau khi bỏ một khoảng bằng khung dự báo để hai phần không chồng nhau.
- **Loại mô hình kém:** Brier kém hơn việc đoán theo tần suất nhãn quá `max_brier_excess` thì không dùng.
- **Tái lập được:** mô hình tại mốc `T` chỉ phụ thuộc dữ liệu đến `T`, cấu hình và seed. Backtest và vận hành cho cùng `state_id`.
- **Nơi lưu:** hệ số nằm dạng JSON trong `params` của trạng thái học, ở các khóa `ml_trend`, `meta_model`, `regime_weights`. Khóa trống không được đưa vào phép băm, nên mã của trạng thái cũ không đổi.

**Bốn chế độ thị trường** là `high_vol`, `trending_up`, `trending_down`, `ranging`, tính từ VNINDEX đến ngày phân tích. Biến động cao được xét trước, sau đó mới đến xu hướng.

### Tái học cho challenger

- `learning` trong file phủ của challenger quyết định challenger đó có tự học hay không.
- Mỗi challenger có trạng thái học, cảnh báo và bộ đệm riêng, không ảnh hưởng champion.
- `sa refit --spec <mã>` tái học một challenger; bỏ `--spec` thì tái học champion.
- Bản học đầu tiên cũng phải được duyệt bằng `sa state approve`. Phiên shadow chỉ được đếm từ lúc bản đó có hiệu lực.
- `sa state list` hiện thêm Brier, khoảng ngày học và số mẫu của từng mô hình học máy.

## Báo cáo tuần và gói tháng

| Lệnh | File | Nội dung |
|---|---|---|
| `sa report --type weekly [--date D]` | `reports/weekly/<năm>-W<tuần>/<vi\|en>/report.md` | Từ thứ Hai đến `D`: bảng điểm, hiệu quả từng phương pháp, độ khớp xác suất, diễn biến trọng số, cảnh báo, lần nguồn sửa giá, safe mode |
| `sa report --type review [--date D]` | `reports/review/<năm>-<tháng>/<vi\|en>/report.md` | Đề xuất loại phương pháp, bản chờ duyệt, thí nghiệm chưa đóng, diễn biến trọng số, bảng điểm |

Mặc định `D` là phiên gần nhất có dự báo. Lệnh ghi cả hai ngôn ngữ, in ngôn ngữ được chọn, thay bản cũ của cùng kỳ. Chỉ có dạng `md`; `--format html` cho mã thoát 2.

**Đề xuất loại phương pháp** cần đủ cả hai điều kiện:

1. Trọng số ở cận dưới của `weight_bounds` tại **mọi** khung, trong ít nhất 3 mốc học gần nhất liên tiếp. Mỗi mốc chỉ tính bản ghi sau cùng, kể cả bản bị từ chối.
2. Lần `sa backtest --ablation` mới nhất của cùng `model_spec_version` cho thấy bỏ phương pháp không làm giảm độ chính xác cân bằng (Δ ≤ 0) ở **mọi** khung. Không tính được Δ thì không phải bằng chứng.

Chưa có ablation thì không đề xuất và nêu lý do. Hệ thống không tự tắt phương pháp nào.
