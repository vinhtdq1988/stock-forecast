# Nghiên cứu: PoC dự báo xu thế cho 5 mã cổ phiếu

**Ngày**: 2026-12-19 | **Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

Mỗi mục gồm quyết định, lý do và phương án đã loại. Các con số đo trên bộ file CafeF ngày 18/12/2026. Phép đo nhãn (R9, R10) chỉ dùng dữ liệu đến hết 2024, để không chạm vào các cửa sổ khóa.

## Tóm tắt

| Mục | Câu hỏi | Quyết định |
|---|---|---|
| R1 | Tải CafeF tự động được không? | Được. Mặc định bật, tự kiểm tra và tải sau mỗi phiên |
| R2 | Chạy lúc mấy giờ? | Từ 21:45, thử lại mỗi 30 phút tới 09:00 phiên kế tiếp |
| R3 | Dùng ngôn ngữ, thư viện nào? | Python 3.13, `uv`, pandas; chỉ báo tự viết |
| R4 | Lưu dữ liệu ở đâu? | SQLite, và file gốc giữ nguyên trên đĩa |
| R5 | Làm sao để không dùng sự kiện tương lai? | Tính lại chuỗi giá cho từng đoạn giữa hai sự kiện |
| R6 | Thiếu thông tin sự kiện thì sao? | Không chặn. Dùng hệ số suy ra từ CafeF và đánh dấu “chưa xác minh” |
| R7 | Quy đổi ngược phiên thiếu thế nào? | Dùng file điều chỉnh sớm nhất có phiên đó |
| R8 | Lên lịch thế nào? | Windows Task Scheduler gọi một lệnh ngắn nhiều lần |
| R9 | Tính khoảng tin cậy thế nào? | Block bootstrap theo ngày chung của 5 mã, khối dài 4N phiên |
| R10 | Dữ liệu đủ để kết luận không? | h5: thấy được lợi thế từ khoảng 2,6 điểm %. h20: khoảng 6 điểm % |
| R11 | Làm sao để mô hình dự báo được “đi ngang”? | Phương pháp xu hướng phát tín hiệu đi ngang có cường độ |
| R12 | Ngưỡng mặc định là bao nhiêu? | Xem bảng ở R12 |
| R13 | Lịch nghỉ lấy từ đâu? | File cấu hình, theo lịch nghỉ lễ của Nhà nước; đã có đủ năm 2027 |

---

## R1. Tải file CafeF tự động

**Đã kiểm tra:**

- Trang [Dữ liệu cho phần mềm phân tích kỹ thuật](https://cafef.vn/du-lieu/du-lieu-download.chn) công khai, không cần đăng nhập, và dẫn tới các file theo mẫu địa chỉ:
  `https://cafef1.mediacdn.vn/data/ami_data/{yyyymmdd}/CafeF.SolieuGD.Raw.Upto{ddmmyyyy}.zip`
- Mẫu này đúng cho cả 20 phiên từ 20/11 đến 18/12/2026, và cho cả file tháng 8/2025. Ngày không giao dịch trả về lỗi 404.
- [robots.txt](https://cafef.vn/robots.txt) của cafef.vn không cấm đường dẫn nào. Chưa kiểm tra riêng máy chủ `cafef1.mediacdn.vn`.
- **Không tìm thấy điều khoản sử dụng** trên trang chủ, trang dữ liệu và trang tải. Trang tải chỉ ghi dữ liệu “có giá trị tham khảo” và không chịu trách nhiệm về rủi ro. Không tìm thấy không có nghĩa là được phép.

**Quyết định:**

- Mặc định bật (`auto_download: true`): hệ thống tự kiểm tra và tải file mới sau mỗi phiên. Chủ dự án chốt ngày 2026-12-19, sau khi đã biết là chưa tìm thấy điều khoản, và không cần hỏi CafeF trước.
- Mỗi phiên tải ba file một lần, tổng khoảng 87 MB. Lần thử lại chỉ hỏi phần đầu của phản hồi (header), và chỉ tải khi file mới xuất hiện hoặc đổi dung lượng.
- Dữ liệu chỉ dùng cá nhân, không phân phối lại. Khi CafeF từ chối (403, 429), lần gọi đó dừng và báo lỗi, không tìm cách vượt qua.
- Muốn tắt thì đặt `auto_download: false`, tải bằng trình duyệt rồi nạp bằng `sa ingest --file`. Phần còn lại vẫn chạy như cũ.

**Đã loại:** dùng file theo từng ngày (`CafeF.SolieuGD.{ddmmyyyy}.zip`). File này nhẹ hơn nhưng không cho phép so lại toàn bộ lịch sử như FR-005 yêu cầu.

## R2. Giờ phát hành file

**Đã đo** thời điểm sửa cuối (`Last-Modified`) của file giá gốc trong 20 phiên từ 20/11 đến 18/12/2026:

| Trường hợp | Số phiên |
|---|---|
| Cùng ngày, trong khoảng 21:33–22:16 | 15 |
| Sau đó, gồm 3 phiên rơi vào ngay sau 09:00 sáng phiên kế tiếp hoặc muộn hơn (25, 26 và 30/11), và 1 phiên vào trưa thứ Bảy (11/12) | 4 |
| Máy chủ không trả thời điểm | 1 |

Ở 4 phiên muộn, không biết được file ra muộn hay file đã có từ tối hôm trước rồi được đăng lại.

**Quyết định:** lần chạy đầu lúc 21:45, thử lại mỗi 30 phút, dừng khi phiên kế tiếp mở cửa lúc 09:00. Mốc 17:30 trong ví dụ của `features.md` v0.6 (F9.02) quá sớm; v0.7 đã đổi thành 21:45.

**Hệ quả:**

- Nếu file thực sự ra sau 09:00 thì phiên đó không có dự báo thật. SC-011 vẫn đạt nếu lý do được ghi lại.
- File có thể được đăng lại với nội dung khác, nên kho thô nhận diện file theo mã băm SHA-256, không theo tên.

## R3. Ngôn ngữ và thư viện

**Quyết định:** Python 3.13, quản lý bằng `uv`, có lockfile. Đã thử giải phụ thuộc cho Python 3.13 và mọi gói dưới đây đều có bản dựng sẵn.

| Việc | Chọn | Lý do |
|---|---|---|
| Tính toán | `numpy` 2.5, `pandas` 3.1 | Theo `requirements.md` mục 10 |
| Cấu hình | `pydantic` 2.14, `pyyaml` | Kiểm tra kiểu và miền giá trị khi khởi động |
| Dòng lệnh | `typer` | Theo F8.01 |
| Tải file | `httpx` | Có sẵn timeout và tải theo luồng |
| Báo cáo | `jinja2`, `matplotlib` | Báo cáo Markdown kèm ảnh PNG, xem được khi không có mạng |
| Kết quả backtest | `pyarrow` | F7.01 yêu cầu file Parquet |
| Múi giờ | `tzdata` | Windows không có sẵn dữ liệu múi giờ |
| Kiểm thử | `pytest`, `pytest-cov`, `pytest-socket`, `pytest-xdist`, `TA-Lib` | `TA-Lib` chỉ dùng trong test, làm nguồn tham chiếu độc lập cho chỉ báo |
| Đo bộ nhớ | `psutil` | Chỉ ở nhóm phát triển, dùng cho phép đo tốc độ ở R14 |
| Chất lượng mã | `ruff`, `mypy`, `pre-commit`, `detect-secrets` | Theo constitution và F0.06 |

Chỉ báo được tự viết, vì công thức đơn giản và bớt được một thư viện khi chạy. Lệnh kiểm tra chung là `uv run python scripts/check.py`, vì Windows không có `make`. CI trên GitHub Actions gọi đúng lệnh này, trên cả Windows và Linux.

**Đã loại:** Python 3.15 đang cài mặc định (quá mới so với một số thư viện); `pandas-ta` (gần như ngừng phát triển, xem [review.md](../../docs/review.md) L2).

## R4. Lưu trữ

**Quyết định:**

- Dữ liệu đã xử lý nằm trong **SQLite**, dùng module `sqlite3` có sẵn. Cấu trúc bảng nâng cấp bằng các file SQL đánh số.
- Bảng `forecasts` và `signals` có trigger chặn sửa và xóa, nên quy tắc “không ghi đè” được chính cơ sở dữ liệu bảo vệ.
- File gốc lưu nguyên dạng zip. Mỗi phiên tốn khoảng 87 MB, tức khoảng 22 GB mỗi năm. Phase 1 chấp nhận mức này. `sa health` hiển thị dung lượng để theo dõi.

**Đã đo:** lọc 5 mã từ hai file lớn (mỗi file khoảng 1,5 triệu dòng) mất 6 giây. Vì vậy không cần chuyển file gốc sang định dạng khác, và mục tiêu 5 phút của SC-004 chủ yếu phụ thuộc tốc độ mạng.

**Đã loại:** DuckDB (mạnh về truy vấn lớn, nhưng ở đây chỉ có khoảng 23.000 dòng giá); SQLAlchemy (thêm một lớp mà Phase 1 chưa cần).

## R5. Giá điều chỉnh đúng thời điểm

**Vấn đề:** nếu tính chỉ báo một lần trên chuỗi đã điều chỉnh bằng mọi sự kiện, vùng hỗ trợ và kháng cự trong quá khứ sẽ mang thông tin của tương lai. Test cắt dữ liệu không bắt được lỗi này (review H7).

**Quyết định:** chia lịch sử mỗi mã thành các **đoạn** nằm giữa hai ngày sự kiện liên tiếp. Trong một đoạn, tập sự kiện có ngày không hưởng quyền ≤ *t* không đổi. Với mỗi đoạn:

1. Điều chỉnh giá bằng đúng tập sự kiện đó.
2. Tính chỉ báo một lần trên chuỗi này.
3. Phân tích mọi ngày *t* trong đoạn.

Backtest và lệnh chạy hằng ngày dùng chung đoạn code này, nên cùng một ngày cho cùng kết quả. Mã nhiều sự kiện nhất là VNM, với 31 ngày từ năm 2015, nên tính lại khoảng 32 lần là chấp nhận được.

**Đã loại:** tính một lần rồi nhân lại hệ số. Cách này nhanh hơn, nhưng sai số làm tròn có thể đổi kết quả ở sát ngưỡng, nên khó bảo đảm “không đổi” tuyệt đối.

**Nhãn** là dữ liệu chấm điểm, không phải đầu vào của dự báo, nên được dùng sự kiện sau ngày *t*. Backtest tính nhãn trên chuỗi điều chỉnh bằng mọi sự kiện đến **ngày cắt dữ liệu**, không đọc bảng `adjusted_bars`. Bảng đó dùng mọi sự kiện đến nay: mỗi sự kiện mới đổi thang giá, và sai số làm tròn có thể làm đổi kết quả của backtest cũ.

## R6. Danh sách sự kiện doanh nghiệp

**Đã đo:** tỷ số giữa giá điều chỉnh và giá gốc của CafeF chỉ đổi vào ngày có sự kiện. Giữa hai sự kiện, tỷ số gần như đứng yên (sai số làm tròn tối đa 0,004%). Số ngày tỷ số đổi quá 0,4% từ năm 2015:

| MBB | SSI | STB | VCB | VNM | Tổng |
|---|---|---|---|---|---|
| 18 | 16 | 1 | 11 | 31 | **77** |

**Quyết định:** thiếu thông tin sự kiện **không chặn** bước nào. Chủ dự án chốt ngày 2026-12-19.

- Ngày nào CafeF có điều chỉnh mà người dùng chưa nhập, hệ thống tự tạo một **sự kiện suy ra** (`inferred`) với đúng hệ số của CafeF. Không bỏ trống, vì khi đó một đợt chia cổ phiếu sẽ trông như giá rơi mạnh và tạo dự báo sai.
- Mọi sự kiện suy ra đều mang dấu “chưa xác minh” và có trong báo cáo.
- Việc nhập tay trở thành tùy chọn. Sự kiện nhập tay luôn được ưu tiên và thay thế sự kiện suy ra của cùng ngày. `sa adjust --suggest` liệt kê các ngày chưa xác minh.

**Đã thử** với 5 mã từ năm 2015, không nhập sự kiện nào: tìm đủ 77 ngày, và chuỗi giá dựng lại lệch tối đa 0,008% so với CafeF. Ngưỡng nhận ra sự kiện từ 0,2% đến 0,5% cho cùng kết quả, nên mặc định là 0,2%.

**Cách suy ra:**

1. Với hai phiên liền nhau có ở cả hai file, tính tỷ số giá điều chỉnh / giá gốc. Hệ số của ngày sau bằng tỷ số phiên trước chia cho tỷ số phiên sau.
2. Hệ số lệch khỏi 1 quá `inferred_min_change` thì ngày sau là ngày sự kiện.
3. Lấy hệ số từ file sớm nhất trong kho thô có thể hiện thay đổi này, để file về sau không làm đổi kết quả cũ (cùng lý do với R7).
4. Nếu một sự kiện nhập tay không trùng ngày thay đổi nào của CafeF, thì không suy ra thêm ở các ngày lệch trong vòng 5 phiên quanh nó. Trường hợp này thường là nhập lệch ngày; suy ra thêm sẽ điều chỉnh hai lần. Báo cáo nêu rõ chỗ lệch.

**Giới hạn phải chấp nhận:**

- Phép so ở FR-015 không kiểm được sự kiện suy ra, vì hai bên dùng cùng một hệ số. CafeF sai thì hệ thống sai theo. Phép so vẫn kiểm được sự kiện nhập tay.
- Hệ số không cho biết loại sự kiện, nên **khối lượng không được điều chỉnh** ở ngày suy ra. Chỉ báo khối lượng có thể lệch trong các phiên quanh một đợt chia cổ phiếu lớn. Muốn đúng thì nhập tay sự kiện đó.

**Cách báo cáo:**

- Báo cáo so sánh nhóm chỗ lệch theo **ngày tỷ số thay đổi**. Một sự kiện sai làm lệch mọi phiên trước đó, nên liệt kê từng phiên sẽ ra hàng nghìn dòng có cùng nguyên nhân.

**Công thức gộp** của F3.03 khớp với CafeF ở bốn ngày thử. Tỷ lệ trong bảng là giá trị nhớ lại, **phải đối chiếu công bố chính thức** trước khi dùng cho SC-003:

| Mã, ngày | Sự kiện (cần xác nhận) | Công thức | CafeF |
|---|---|---|---|
| SSI 08/09/2021 | Thưởng 1/3 và quyền mua 1/6 giá 10.000 | 0,6851 | 0,6851 |
| MBB 12/07/2021 | Cổ tức cổ phiếu 35% | 0,7407 | 0,7407 |
| VCB 12/03/2025 | Cổ tức cổ phiếu 49,5% | 0,6689 | 0,6689 |
| VNM 24/09/2024 | Hai khoản cổ tức tiền 1.500 và 950 đồng | 0,9664 | 0,9664 |

Với SSI, nhân hai hệ số riêng lẻ cho 0,6606, lệch 3,6%. Điều này xác nhận phải tính gộp.

## R7. Quy đổi ngược phiên thiếu ở file giá gốc

**Vấn đề:** file điều chỉnh đổi sau mỗi sự kiện mới và chỉ có hai chữ số thập phân. Nếu luôn quy đổi từ file mới nhất, giá gốc suy ra có thể xê dịch một bước giá, làm đổi dự báo cũ.

**Quyết định:** quy đổi từ **file điều chỉnh sớm nhất trong kho thô có phiên đó**, với hệ số tính từ các sự kiện (nhập tay hoặc suy ra) đến ngày cuối của chính file đó. Nhờ vậy sự kiện xảy ra sau này không ảnh hưởng. Dựng lại từ kho thô cũng cho kết quả giống hệt.

Để dựng lại giống hệt, `ingested_at` lấy theo thời điểm tải file gốc, không lấy theo lúc xử lý.

## R8. Lên lịch trên máy cá nhân

**Quyết định:** Windows Task Scheduler gọi `sa run auto` mỗi 30 phút và khi đăng nhập. Mỗi lần gọi, lệnh tự xét lịch giao dịch, đồng hồ và cơ sở dữ liệu để chọn một việc:

| Tình huống | Hành động |
|---|---|
| Chưa tới giờ chạy, hoặc phiên gần nhất đã xong | Thoát ngay |
| File chưa có | Ghi “đang chờ nguồn”, thoát; lần gọi sau thử lại |
| File đã có | Chạy đủ các bước và lưu dự báo |
| Có mã thiếu dữ liệu phiên đó | Lưu các mã còn lại; chỉ tải lại khi file đổi, và chỉ phân tích lại mã còn thiếu |
| Phiên kế tiếp đã mở cửa mà chưa xong | Ghi phiên bị lỡ kèm lý do |

“Đã xong” được định nghĩa ở [data-model.md](./data-model.md), mục “Khi nào một phiên đã xong”. Mã tạm ngừng giao dịch không làm phiên bị treo.

“Phiên gần nhất” là phiên giao dịch gần nhất đã tới giờ chạy đầu. Cuối tuần và ngày lễ không tạo phiên mới, nhưng bảng trên vẫn áp dụng cho phiên trước đó. Ví dụ: sáng thứ Bảy, phiên gần nhất là thứ Sáu và hạn cuối là 09:00 thứ Hai. File ngày 11/12 (thứ Sáu) có thời điểm sửa vào trưa thứ Bảy (R2), nên tình huống này có thể xảy ra thật.

Cách này không cần tiến trình chạy liên tục. Máy tắt rồi bật lại thì lần gọi kế tiếp tự chạy bù. Toàn bộ quyết định kiểm thử được bằng đồng hồ giả.

`sa schedule install` tạo tác vụ từ cấu hình. Đánh thức máy đang ngủ là tùy chọn, mặc định tắt.

**Đã loại:** APScheduler (cần một tiến trình chạy suốt và tự quản lý khi máy khởi động lại).

## R9. Khoảng tin cậy và số mẫu hiệu dụng

**Quyết định:**

- Dùng **block bootstrap**: lấy mẫu lại từng khối ngày liên tiếp, có hoàn lại. Mỗi khối lấy chung cho cả 5 mã, vì các mã tương quan cao.
- Độ dài khối là **4N phiên**: 20 cho h5 và 80 cho h20. Lấy mẫu 2.000 lần, seed cố định.
- Mô hình và baseline dùng chung từng lần lấy mẫu. Tỷ lệ nền được tính lại trong mỗi lần.
- Số mẫu hiệu dụng = `p(1 − p) / SE²`, với `p` là độ chính xác và `SE` là sai số chuẩn từ bootstrap. Báo cáo ghi thêm số phiên / N để tham khảo.

**Đã đo** với một bộ dự báo giả không có kỹ năng, đổi hướng chậm như tín hiệu xu hướng, trên 16 cửa sổ 2017–2024 (400 lần lấy mẫu):

| Khung | Độ dài khối | Nửa độ rộng khoảng tin cậy: độ chính xác cân bằng | Nửa độ rộng: đúng hướng trừ tỷ lệ nền | Số mẫu hiệu dụng / tổng |
|---|---|---|---|---|
| h5 | 5 (N) | ±1,6 điểm % | ±1,3 | 4.152 / 9.963 |
| h5 | **20 (4N)** | **±1,8** | **±1,6** | **2.557 / 9.963** |
| h5 | 40 (8N) | ±2,1 | ±1,7 | 2.297 / 9.963 |
| h20 | 20 (N) | ±3,3 | ±2,9 | 1.153 / 9.888 |
| h20 | **80 (4N)** | **±4,2** | **±3,8** | **961 / 9.888** |
| h20 | 160 (8N) | ±3,9 | ±3,4 | 1.056 / 9.888 |

Khối dài N cho khoảng hẹp hơn thực tế. Từ 4N trở đi, kết quả gần như ổn định.

**Baseline ngẫu nhiên** lấy trung bình của 200 lượt đoán với seed cố định, để một lượt may mắn không làm đổi kết luận.

## R10. Tỷ lệ nhãn và khả năng kết luận

**Đã đo** trên 2017–2024, 5 mã gộp, bằng giá điều chỉnh của CafeF:

| Khung | Tăng | Đi ngang | Giảm | Số nhãn |
|---|---|---|---|---|
| h5 | 25,2% | 54,8% | 20,0% | 9.963 |
| h20 | 29,1% | 52,0% | 18,9% | 9.888 |

Kết quả gần với mô phỏng trong review (khoảng 24/52/24), nhưng lệch về phía tăng. Vì vậy tỷ lệ nền phải tính riêng cho từng hướng, như FR-030 yêu cầu.

**Lợi thế nhỏ nhất có thể phát hiện** (xác suất phát hiện 80%, bằng khoảng 1,43 lần nửa độ rộng ở R9):

- **h5:** khoảng 2,6 điểm % độ chính xác cân bằng và 2,3 điểm % tỷ lệ đúng hướng.
- **h20:** khoảng 6 và 5,4 điểm %.

Lợi thế nhỏ hơn mức này nhiều khả năng cho kết luận “chưa đủ dữ liệu”. Đây là kết quả bình thường, không phải lỗi. Con số thật phụ thuộc mô hình, nên báo cáo phải tự tính lại.

## R11. Dự báo “đi ngang”

**Vấn đề:** theo F5.02 của `features.md` v0.6, cường độ bằng `|score|`. Khi phương pháp thấy thị trường đi ngang, `score` gần 0 nên cường độ cũng gần 0. Tín hiệu đó bị coi là rỗng, và mô hình hầu như không bao giờ dự báo “đi ngang”, dù nhãn này chiếm hơn một nửa (review H2).

**Quyết định:** phương pháp `trend` dùng hai công thức:

- Có hướng: `strength = |score|`.
- Không có hướng và ADX thấp (dưới 20): `strength = 1 − |score| / dead_zone`. Đây là độ mạnh của nhận định “đi ngang”.
- Không có hướng nhưng ADX không thấp: `strength = 0`, tức không có ý kiến.

Hai phương pháp còn lại chỉ phát tín hiệu có hướng hoặc tín hiệu rỗng. Chủ dự án đã duyệt cách này ngày 2026-12-19, và F5.02 trong `features.md` v0.7 đã được sửa theo. Công thức độ tin cậy ở R15.

## R12. Ngưỡng mặc định

Các giá trị dưới đây được chọn trước khi chạy backtest, và phải có trong sổ thí nghiệm trước backtest đầu tiên (FR-036). Danh sách đầy đủ ở [contracts/config.md](./contracts/config.md).

| Ngưỡng | Giá trị | Lý do |
|---|---|---|
| `aggregator.p_min` | 0,40 | Cao hơn mức không có thông tin (0,333) một khoảng rõ |
| `aggregator.agreement_min` | 0,40 | Hai phương pháp ngang sức trái hướng cho 0,37, bị đánh dấu. Tỷ lệ 2–1 cho 0,42, không bị đánh dấu |
| `aggregator.min_signals` | 2 | Tối thiểu hai trong ba phương pháp có ý kiến |
| `trend.dead_zone` | 0,20 | Một thành phần có trọng số 1 đứng một mình cho tối đa 1/6 ≈ 0,17, chưa đủ để có hướng |
| `quality.min_history_sessions` | 250 | Đủ cho SMA200 và chỉ báo cần khởi động |
| `quality.price_jump_tolerance` | 0,005 | Cộng vào biên độ 7%, bù làm tròn bước giá |
| `quality.max_zero_volume_streak` | 5 | Một tuần không giao dịch |
| `backtest.min_train_sessions` | **400** | Xem bên dưới |

**`min_train_sessions`:** `features.md` v0.6 (F7.01) ghi 500, nhưng từ 01/01/2015 đến hết 2016 chỉ có **499 phiên**. Trừ phần chờ nhãn và khoảng cách an toàn, h20 chỉ còn khoảng 445 nhãn dùng được khi cửa sổ đầu tiên bắt đầu. Ở Phase 1, số này chỉ ảnh hưởng tới baseline theo tần suất, nên 400 là đủ. `features.md` v0.7 đã dùng số này.

## R13. Lịch giao dịch

**Quyết định:**

- Dùng **lịch nghỉ lễ của Nhà nước**, gồm cả ngày nghỉ bù và ngày hoán đổi dành cho công chức. Không chờ thông báo riêng của HOSE.
- Dựng `config/holidays_vn.yaml` cho 2006–2026 từ các ngày trong tuần không có VNINDEX. Lịch phải phủ từ 2006 vì VNM có giá từ 19/01/2006. Dữ liệu cho 10–14 ngày mỗi năm. Các ngày này cho thấy HOSE nghỉ theo lịch Nhà nước, kể cả ngày hoán đổi 02/01 và 31/08/2026, và ngày nghỉ mới 24/11/2026.
- Năm 2027 lấy từ bảng bên dưới, `valid_through: 2027-12-31`.
- Ngày 23 và 24/01/2018 sàn HOSE ngừng giao dịch vì sự cố, nên được ghi riêng là `unscheduled`.
- File lịch khai báo `valid_from` và `valid_through`. Khi cần một ngày ngoài khoảng này, hệ thống báo lỗi thay vì đoán.

**Ngày nghỉ năm 2027** (chỉ tính thứ Hai đến thứ Sáu, tổng 13 ngày):

| Dịp | Ngày không giao dịch | Căn cứ |
|---|---|---|
| Tết Dương lịch | 01/01 (thứ Sáu) | Bộ luật Lao động |
| Tết Nguyên đán | 04, 05, 08, 09, 10/02 | [Thông báo 11483/TB-BNV ngày 09/10/2026](https://xaydungchinhsach.chinhphu.vn/de-xuat-2-phuong-an-nghi-tet-nguyen-dan-2027-tet-dinh-mui-11926080513033257.htm) |
| Giỗ Tổ Hùng Vương | 16/04 (thứ Sáu) | Mùng 10 tháng 3 âm lịch |
| 30/4 và 1/5 | 30/04 (thứ Sáu), 03/05 (thứ Hai) | 01/05 là thứ Bảy nên nghỉ bù thứ Hai |
| Ngày Thương binh, liệt sĩ | 27/07 (thứ Ba) | **Ngày nghỉ mới**, [luật được Quốc hội thông qua ngày 21/11/2026](https://www.vietnamplus.vn/quoc-hoi-chinh-thuc-bo-sung-2-ngay-nghi-le-tet-huong-nguyen-luong-post1149825.vnp), hiệu lực 01/03/2027 |
| Quốc khánh | 02/09 (thứ Năm), 03/09 (thứ Sáu) | Thông báo 11483/TB-BNV |
| Ngày Văn hóa Việt Nam | 24/11 (thứ Tư) | Cùng luật với ngày 27/07 |

Tết và Quốc khánh đã có thông báo của Bộ Nội vụ. Các ngày khác tính theo luật và có thể đổi nếu Nhà nước công bố ngày hoán đổi. Khi đó chỉ cần sửa file lịch; phép so với VNINDEX (FR-012) sẽ cảnh báo nếu quên. Lịch 2028 được thêm theo cùng cách, khi Nhà nước công bố vào cuối năm 2027.

## R14. Tính lặp lại và tốc độ của backtest

**Quyết định:**

- Mỗi mã là một đơn vị công việc độc lập, chạy song song theo số nhân CPU. Kết quả được sắp theo `(symbol, horizon, as_of_date)` trước khi ghi.
- Kiểm tra “giống hệt” so mã băm của nội dung dự báo và chỉ số. Những gì đổi theo lần chạy hoặc theo sổ thí nghiệm không nằm trong phép so; danh sách ở [contracts/backtest-report.md](./contracts/backtest-report.md).
- Một phép đo tốc độ chạy riêng, không nằm trong `check.py`, để kiểm SC-005. Phép đo dùng dữ liệu 2015–2024, đúng 10 năm và không chạm cửa sổ khóa.

Khối lượng công việc: 5 mã × khoảng 2.500 phiên × 3 phương pháp ≈ 37.500 lần gọi, mỗi lần trả cả hai khung. Với giới hạn 15 phút, mỗi lần gọi có khoảng 24 ms trên một nhân.

## R15. Cường độ và độ tin cậy của tín hiệu

**Vấn đề:** hai số này quyết định điểm của từng lớp (F6.03), nhưng `features.md` v0.7 chỉ mô tả phần lớn bằng lời. Nếu để đến lúc viết code mới chọn, công thức dễ bị chỉnh theo kết quả backtest.

**Quyết định:** chốt công thức trước khi có kết quả nào. Công thức đầy đủ và ví dụ tính tay ở [features.md](../../docs/features.md) F5.02–F5.04; tham số ở [contracts/config.md](./contracts/config.md).

| Nguyên tắc | Lý do |
|---|---|
| Mỗi số là một phép tính đơn giản, cho kết quả từ 0 đến 1 | Tính tay được, nên viết test trước được |
| Cường độ của `momentum` khi đi ngang và của `volatility_breakout` ít nhất là `min_strength` = 0,5 nếu đã có hướng | Nếu bắt đầu từ 0, RSI = 28 chỉ cho 0,07 và gần như bị bỏ qua |
| Phá vỡ sau khi nén có độ tin cậy 0,75, không phải 1 | Chưa có bằng chứng để coi là chắc chắn |
| `trend`: độ tin cậy của “đi ngang” giảm khi ADX tăng | ADX cao nghĩa là có xu hướng, ngược với nhận định “đi ngang” |
| `momentum` và `volatility_breakout` dùng cùng tín hiệu cho h5 và h20 | Chưa có căn cứ để tách; tránh thêm tham số |

Các giá trị này là **lựa chọn ban đầu, chưa được kiểm chứng bằng dữ liệu**. Đổi công thức hoặc tham số sẽ làm đổi `model_spec_version`, nên được đếm là một biến thể mới.

**Hệ quả:** khi cả năm thành phần của `trend` cùng chiều, ADX cao và hai phương pháp kia im lặng, một lớp có thể nhận điểm 1 và hai lớp còn lại nhận 0. Vì vậy log-loss chặn điểm trong khoảng từ 10⁻⁶ đến 1 − 10⁻⁶ để không ra vô cực.

## Còn mở

Không còn mục NEEDS CLARIFICATION nào chặn thiết kế. Hai việc sau cần con người làm:

1. Đối chiếu công bố chính thức cho ít nhất 3 sự kiện, để nghiệm thu SC-003 (R6). Việc này không chặn viết code hay chạy backtest.
2. Đối chiếu 5 mã với danh sách VN30 của HOSE, **trước khi** cắt dữ liệu mẫu (T315), theo `requirements.md` mục 12.2. [review.md](../../docs/review.md) M10 đã xác nhận cả 5 mã còn trong rổ, dựa trên báo chí.
