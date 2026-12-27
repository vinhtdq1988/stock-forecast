# stock-analysis

Chương trình dòng lệnh `sa` dự báo **xu thế** (tăng, đi ngang, giảm) của cổ phiếu Việt Nam từ giá cuối ngày.

> Kết quả của hệ thống là thông tin tham khảo dựa trên thống kê quá khứ, không phải khuyến nghị đầu tư và không đảm bảo lợi nhuận.
>
> The results of this system are reference information based on past statistics. This is not investment advice and it does not guarantee any profit.

## Dự án làm gì

Đây là bản thử nghiệm (PoC, Phase 1) cho 5 mã: MBB, SSI, STB, VCB, VNM.

Sau mỗi phiên giao dịch, chương trình:

1. Tải file giá miễn phí của CafeF và lưu nguyên bản.
2. Kiểm tra chất lượng dữ liệu.
3. Điều chỉnh giá theo cổ tức và phát hành thêm.
4. Phân tích bằng ba phương pháp: xu hướng, động lượng, biến động và phá vỡ.
5. Lưu 10 dự báo (5 mã × 2 khung) kèm lý do. Khung `h5` nhìn trước 5 phiên, `h20` nhìn trước 20 phiên.

Lệnh `sa backtest` kiểm định mô hình trên dữ liệu quá khứ và so với năm baseline (cách đoán đơn giản, ví dụ luôn đoán theo xu thế vừa qua). Kết luận “không tìm thấy lợi thế dự báo” là kết quả hợp lệ.

## Cài đặt

Cần có:

- Windows 10 trở lên hoặc Linux. Chạy tự động hiện chỉ có trên Windows.
- [`uv`](https://docs.astral.sh/uv/) và `git`. Mỗi dự báo ghi lại commit đã tạo ra nó, nên hãy lấy dự án bằng `git clone`.

Chạy từ thư mục gốc của dự án:

```powershell
uv sync
uv run sa config validate
uv run sa db migrate
```

`uv sync` tự cài đúng phiên bản Python. Mọi lệnh `sa` đều phải chạy từ thư mục gốc.

## Chạy lần đầu

```powershell
uv run sa ingest --mode backfill   # tải toàn bộ lịch sử giá từ CafeF
uv run sa adjust                   # điều chỉnh giá
uv run sa quality                  # kiểm tra và ghi báo cáo chất lượng
uv run sa analyze                  # dự báo cho phiên gần nhất
```

Nạp bằng file đã tải tay: thêm `--file <đường dẫn>` cho từng file, gồm ba file CafeF của cùng một ngày (giá gốc, giá điều chỉnh, chỉ số). Tên file theo [cafef-files.md](specs/001-trend-forecast-poc/contracts/cafef-files.md).

Không cần nhập cổ tức hay phát hành thêm trước. Chỗ nào chưa nhập, chương trình dùng hệ số suy ra từ CafeF và ghi là “chưa xác minh”. Muốn nhập, sửa `config/corporate_actions.yaml`, rồi chạy lại `sa adjust` và `sa quality`.

## Các lệnh chính

Đầu mỗi lệnh dưới đây là `uv run`. Thêm `--help` để xem tham số, thêm `--json` để in kết quả cho máy đọc.

| Lệnh | Việc làm |
|---|---|
| `sa ingest` | Nạp giá |
| `sa reprocess` | Dựng lại bảng giá từ file gốc đã lưu, không gọi mạng |
| `sa quality` | Kiểm tra chất lượng dữ liệu, ghi báo cáo |
| `sa adjust` | Điều chỉnh giá và so với CafeF. `--suggest` chỉ liệt kê ngày chưa xác minh |
| `sa analyze` | Tạo dự báo cho một ngày (`--date`) |
| `sa run daily` | Chạy đủ các bước trên cho một phiên |
| `sa health` | Xem phiên nào bị lỡ hoặc thất bại, và vì sao |
| `sa experiment` | Đăng ký và xem thí nghiệm backtest |
| `sa backtest` | Kiểm định trên quá khứ và ghi báo cáo |
| `sa report --run-id <mã>` | In lại báo cáo của một lần backtest |
| `sa simulate init`, `run`, `report`, `decide` | Mô phỏng mua bán theo dự báo trên bản sao dữ liệu. Luôn thêm `--config config/simulation.yaml`; hướng dẫn ở [docs/operations.md](docs/operations.md#mô-phỏng-chiến-lược) |
| `sa challenger add`, `list`, `close` | Chạy thử mô hình mới song song với mô hình chính |
| `sa promote --spec <mã>` | Đưa mô hình thử lên làm mô hình chính khi đủ bằng chứng; `--dry-run` chỉ kiểm |
| `sa monitor status`, `calibrate` | Xem và đặt ngưỡng cảnh báo mô hình kém dần. Hướng dẫn ở [docs/operations.md](docs/operations.md#thử-mô-hình-mới-và-promotion) |
| `sa serve` | Chạy dashboard chỉ đọc; cách bật xem [docs/operations.md](docs/operations.md#dashboard) |
| `sa plugins list`, `sa indicators list` | Xem phương pháp, chỉ báo và nguồn dữ liệu đang có |
| `sa config show` | Xem cấu hình đang dùng |

Mã thoát: `0` thành công, `1` thành công một phần, `2` sai cấu hình hoặc tham số, `3` thất bại. Chi tiết ở [cli.md](specs/001-trend-forecast-poc/contracts/cli.md).

Báo cáo nằm trong `data/artifacts/`.

## Chạy tự động

Chỉ có trên Windows (Windows Task Scheduler).

```powershell
uv run sa schedule install   # bật
uv run sa schedule status    # xem
uv run sa schedule remove    # tắt
uv run sa health             # kiểm tra kết quả
```

- Tác vụ gọi chương trình mỗi 30 phút. Lần chạy đầu của một phiên là 21:45, khi CafeF thường đã có file.
- Mỗi phiên tải khoảng 90 MB, vì mỗi file CafeF chứa toàn bộ lịch sử.
- Máy phải đang bật và đã đăng nhập. Máy tắt rồi bật lại trước 09:00 phiên sau thì vẫn chạy bù kịp.
- Chuyển dự án sang thư mục khác thì phải chạy lại `sa schedule install`.
- Muốn giữ lịch nhưng không tải file, đặt `data_source.csv_cafef.auto_download: false` trong `config/local.yaml`.

## Backtest

Phải đăng ký thí nghiệm trước, để tiêu chí được ghi lại trước khi có kết quả:

```powershell
uv run sa experiment new --id <tên> --hypothesis "<giả thuyết>" --criteria "<tiêu chí>"
uv run sa backtest --experiment <tên>
```

Một phần dữ liệu gần đây được **khóa** để kiểm định lần cuối. Đừng dùng `--open-holdout` để thử: mỗi lần mở là mất một cửa sổ, không khóa lại được.

## Cấu hình

Giá trị mặc định ở `config/default.yaml`. Đừng sửa file này. Ghi đè trên máy bạn bằng `config/local.yaml` (không đưa vào git), chỉ cần ghi khóa muốn đổi. Ý nghĩa từng khóa ở [config.md](specs/001-trend-forecast-poc/contracts/config.md).

Cơ sở dữ liệu nằm ở `data/db/`, file giá gốc ở `data/raw/`. Cả hai không đưa vào git. Dự báo đã lưu và sổ thí nghiệm **chỉ có trong cơ sở dữ liệu**, nên hãy tự sao lưu.

## Phát triển

```powershell
uv run python scripts/check.py        # định dạng, lint, kiểu, test và độ phủ
uv run python scripts/check.py unit   # chỉ chạy một phần
```

Lệnh đầu chạy hơn một giờ. Khi đang viết code, chỉ cần chạy phần liên quan. Danh sách các phần và cách chọn: xem [Quy tắc chạy test](CLAUDE.md#quy-tắc-chạy-test).

| Muốn biết | Đọc |
|---|---|
| Thêm phương pháp, chỉ báo hoặc nguồn giá | [docs/plugins.md](docs/plugins.md) |
| Yêu cầu và tính năng | [docs/requirements.md](docs/requirements.md), [docs/features.md](docs/features.md) |
| Thiết kế của Phase 1 | [specs/001-trend-forecast-poc/](specs/001-trend-forecast-poc/plan.md) |
| Chạy kiểm chứng từ đầu đến cuối | [quickstart.md](specs/001-trend-forecast-poc/quickstart.md) |
| Kết quả nghiệm thu | [acceptance.md](specs/001-trend-forecast-poc/checklists/acceptance.md) |
