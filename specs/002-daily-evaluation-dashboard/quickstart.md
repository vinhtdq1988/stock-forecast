# Quickstart: chấm điểm dự báo thật

## Mỗi ngày

Không cần làm gì thêm. `sa run daily` và `sa run auto` tự chấm sau khi lưu dự báo mới. Dòng cuối của kết quả cho biết đã chấm bao nhiêu:

```
Đã chấm 8 dự báo, chờ dữ liệu 12, không chấm được 0, nghi vấn 0, thay thế 0.
```

Bước chấm điểm lỗi thì dự báo mới vẫn được lưu và mã thoát không đổi; chỉ có cảnh báo. Chạy `sa evaluate` để chấm lại.

## Lần đầu: chấm dự báo đã tích lũy từ Phase 1

1. Commit code trước. Cây làm việc bẩn thì mọi kết quả mang `code_dirty = 1` và không truy ngược được về code đã chạy.
2. Chạy:
   ```
   sa evaluate
   ```
   Lệnh chấm mọi dự báo đã đáo hạn. Dự báo chưa đáo hạn được liệt kê ở mục “Chờ dữ liệu” và sẽ được chấm ở các lần sau.
3. Chạy lần hai. Kỳ vọng `scored = 0`: không sinh dòng trùng.

## Đọc kết quả

Mở báo cáo ở đường dẫn in cuối lệnh (`data/artifacts/reports/evaluation/<run_id>.md`):

| Mục | Cách đọc |
|---|---|
| Kết quả theo mã và khung | Mô hình chỉ đáng tin khi “Đúng nhãn” hơn các cột baseline. Điểm của mô hình là điểm tin cậy, chưa hiệu chỉnh. |
| Không đưa vào thống kê chính | `unevaluable` là không đủ dữ liệu để chấm. `suspect` là giá có dấu hiệu bị sửa hoặc nhảy bất thường; kiểm tra dữ liệu rồi chấm lại. |
| Chờ dữ liệu | Chưa đủ 5 hoặc 20 phiên, hoặc chưa có giá ngày đích. |

Xem trực tiếp trong database (đường dẫn `data/db/stock_analysis.sqlite`):

```sql
SELECT f.symbol, f.horizon, f.as_of_date, o.actual, o.hit, o.brier
FROM scoring_outcomes o JOIN forecasts f USING (forecast_id)
ORDER BY f.as_of_date;
```

`scoring_outcomes` chỉ có kết quả `ok` của dự báo thật đầu tiên mỗi khóa; `current_outcomes` có cả `unevaluable` và `suspect`.

## Sau khi sửa file sự kiện hoặc nguồn sửa giá

Giá điều chỉnh đổi nên kết quả cũ có thể sai. Chấm lại:

```
sa evaluate --rescore
```

Chỉ kết quả thật sự đổi mới được ghi thành dòng mới trỏ về dòng cũ; dòng cũ còn nguyên. Số “thay thế” trong dòng tóm tắt cho biết có bao nhiêu dòng đã đổi.

## Xử lý sự cố

| Hiện tượng | Việc cần làm |
|---|---|
| Mã thoát 3, “đang bị khóa” | Chờ lệnh `sa run` đang chạy xong |
| Mã thoát 1 | Xem `errors` trong `--json`; mã khác vẫn được chấm |
| Nhiều `suspect` cùng một mã | Chạy `sa quality` rồi kiểm tra giá gốc của mã đó |
| Dự báo cũ nằm mãi ở “Chờ dữ liệu” | Dữ liệu giá chưa tới ngày đích; chạy `sa run daily` để nạp |
