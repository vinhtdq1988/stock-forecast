# Hợp đồng file CafeF

Đây là giao diện với bên ngoài, có thể đổi bất cứ lúc nào. Mọi giả định dưới đây phải được kiểm tra khi đọc file; sai khác thì báo lỗi và không lưu dòng nào vào bảng giá.

## Địa chỉ và tên file

`{base_url}/{yyyymmdd}/{tên file}`, với `D` là ngày cuối của dữ liệu.

| `dataset` | Tên file zip | File bên trong | Dung lượng |
|---|---|---|---|
| `raw` (giá gốc) | `CafeF.SolieuGD.Raw.Upto{ddmmyyyy}.zip` | `CafeF.RAW_HSX.Upto{dd.mm.yyyy}.csv` | 37 MB |
| `adjusted` (giá điều chỉnh) | `CafeF.SolieuGD.Upto{ddmmyyyy}.zip` | `CafeF.HSX.Upto{dd.mm.yyyy}.csv` | 49 MB |
| `index` (chỉ số) | `CafeF.Index.Upto{ddmmyyyy}.zip` | `CafeF.INDEX.Upto{dd.mm.yyyy}.csv` | 0,2 MB |

Các file `CCNN` (cung cầu, khối ngoại) không dùng ở Phase 1.

Người dùng nạp tay thì giữ nguyên tên file. `dataset` và ngày `D` được nhận ra từ tên.

## Nội dung

Các giá trị dưới đây là mặc định của `csv_cafef.format` trong [config.md](./config.md). Tiêu đề file phải khớp với cấu hình; không khớp thì báo lỗi.

- UTF-8 có BOM, phân cách bằng dấu phẩy, dấu thập phân là dấu chấm.
- Dòng tiêu đề: `<Ticker>,<DTYYYYMMDD>,<Open>,<High>,<Low>,<Close>,<Volume>`.
- Các dòng xếp từ ngày mới nhất về cũ nhất. Mỗi file chứa toàn bộ lịch sử.
- Giá cổ phiếu tính bằng **nghìn đồng**. Chỉ số tính bằng điểm.
- Khối lượng ở hai file giá giống nhau: CafeF không điều chỉnh khối lượng.

```text
<Ticker>,<DTYYYYMMDD>,<Open>,<High>,<Low>,<Close>,<Volume>
AAA,20261218,6.25,6.26,6.18,6.19,483500
```

## Quy tắc khi tải

| Phản hồi | Hiểu là | Xử lý |
|---|---|---|
| 404, file của phiên giao dịch liền trước vẫn có | Chưa phát hành | `waiting`, thử lại ở lần gọi sau |
| 404, file của phiên giao dịch liền trước cũng 404 | Có thể CafeF đã đổi địa chỉ | `failed`, báo lỗi nêu địa chỉ đã thử và cách nạp tay; lần gọi sau vẫn thử lại |
| 200, dung lượng hoặc `Last-Modified` khác lần tải trước | File mới hoặc được đăng lại | Tải và lưu thêm một file thô |
| 200, không đổi | Đã có | Không tải lại |
| Timeout, 5xx | Lỗi tạm thời | Thử lại với khoảng chờ tăng dần, tối đa `max_attempts` |
| 403, 429 | Bị từ chối | Báo lỗi, không thử lại trong lần gọi này |

Để phân biệt hai trường hợp 404, chương trình chỉ hỏi header của file chỉ số thuộc phiên liền trước, không tải lại file.

Chỉ chấp nhận file khi đạt đủ: số byte khớp `Content-Length`; mở được bằng zip; có file bên trong đúng tên; tiêu đề đúng; có dòng của ngày `D`. `Last-Modified` đôi khi không có, nên không được coi là bắt buộc.

Chương trình dùng tên chung `stock-analysis` khi gọi, không gửi thông tin cá nhân.

## Dòng trùng trong file

Bảng giá có khóa `(symbol, date)`, nên dòng trùng phải được phát hiện ngay khi đọc file:

| Trường hợp | Xử lý |
|---|---|
| Hai dòng cùng mã, cùng ngày, cùng giá trị | Giữ một dòng và cảnh báo |
| Cùng mã, cùng ngày, khác giá trị | Coi là dòng hỏng, nêu mọi số dòng liên quan, xử lý theo `on_bad_row`. Không tự chọn một dòng |

## Phiên đã sẵn sàng

Phiên `D` được coi là sẵn sàng khi cả ba file của ngày `D` hợp lệ và VNINDEX có dòng ngày `D`. Một mã không có dòng ngày `D` thì mã đó bị bỏ qua kèm lý do, các mã khác vẫn chạy. Ví dụ thật: VCB và VNM không có ngày 14/08/2025.

## Đặc điểm đã biết

Dữ liệu mẫu cho test phải gồm các trường hợp này:

| Trường hợp | Ví dụ |
|---|---|
| Phiên chỉ thiếu ở file giá gốc | 05–12/01/2023, cả 5 mã |
| Phiên thiếu ở cả hai file | 03/02/2025, cả 5 mã |
| Phiên thiếu ở cả hai file, chỉ vài mã | 17/04/2018 (STB); 14/08/2025 (VCB, VNM) |
| Bốn mức giá không hợp lệ | 3–7 dòng mỗi mã từ năm 2015 |
| Nhiều sự kiện trong một ngày | SSI 08/09/2021, VNM 24/09/2024 |
| Sự kiện suy ra khi không nhập tay | Mọi ngày sự kiện của 5 mã từ năm 2015 (77 ngày) |
| Cùng tên file nhưng được đăng lại | File ngày 11/12/2026 có thời điểm sửa là trưa hôm sau |
