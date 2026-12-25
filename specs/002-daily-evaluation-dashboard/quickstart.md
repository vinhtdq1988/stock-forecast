# Quickstart: chấm điểm dự báo thật và chạy trên máy chủ

Phần đầu (chấm điểm) là đợt US1. Ba mục “Triển khai lần đầu”, “Chạy bù” và “Khôi phục” ở cuối file là đợt US2; chi tiết từng bước nằm ở [docs/operations.md](../../docs/operations.md).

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

---

## Triển khai lần đầu lên máy chủ (US2)

Cần một VPS Ubuntu Server 24.04 (2 vCPU, 4 GB RAM, trống 20 GiB đĩa). Làm ở máy của bạn, sau khi commit:

1. Đặt `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` bằng biến môi trường (không ghi vào file).
2. Kiểm tra máy chủ mà chưa cài gì:
   ```
   uv run python scripts/deploy.py --dry-run
   ```
3. Cài (thêm `--install-docker` nếu máy chưa có Docker):
   ```
   uv run python scripts/deploy.py --install-docker
   ```
4. Gia cố (tùy chọn nhưng nên làm):
   ```
   uv run python scripts/deploy.py --harden
   ```
5. Kiểm tra hệ thống đã tự chạy: sau lượt đầu (tối đa `schedule.retry_minutes` phút), trên máy chủ
   ```
   docker compose exec app sa health
   docker compose exec app sa alerts list
   ```
   Lượt đầu ghi mốc bắt đầu đếm phiên lỡ, nên phiên nào bị bỏ sau đó đều hiện ở `sa health` và thành cảnh báo `pipeline_missed`.

Cài lại bằng đúng lệnh trên: `data/` giữ nguyên, `config/` chỉ được chép thêm file còn thiếu.

## Chạy bù một khoảng ngày (US2)

Dùng khi muốn có dự báo cho các phiên đã lỡ, hoặc chạy lại sau khi sửa dữ liệu:

```
sa rerun --from 2026-12-01 --to 2026-12-18
sa rerun --from 2026-12-01 --to 2026-12-18 --steps ingest,analyze --symbols MBB,VCB
```

| Điều cần biết | Chi tiết |
|---|---|
| Dự báo bù không là dự báo thật | Không vào thống kê chính; `sa health` vẫn coi các phiên đó là lỡ |
| Không gửi thông báo | Cờ `notify` luôn tắt khi chạy bù |
| Thiếu file CafeF của một ngày | Ngày đó báo lỗi rõ, các ngày khác vẫn chạy, mã thoát 1 (`partial`). Có thể bỏ bước `ingest` bằng `--steps` |
| `--to` sau phiên gần nhất | Báo lỗi cấu hình (mã thoát 2) |

## Khôi phục từ bản sao lưu (US2)

Cần `RESTIC_REPOSITORY` và `RESTIC_PASSWORD` đúng với kho đã sao lưu. Trên máy chủ mới đã cài xong:

```
cd /opt/stock-analysis/release
docker compose stop app
mkdir -p /opt/stock-analysis/restore && chown 10001:10001 /opt/stock-analysis/restore
docker compose run --rm -v /opt/stock-analysis/restore:/restore app sa backup restore --to /restore/out
```

Lệnh đối chiếu từng file với `manifest.json` và từ chối thư mục đích đã có nội dung. Sau đó chép `db/`, `raw/`, `artifacts/` về `data/` như mục “Khôi phục lên máy chủ sạch” ở [docs/operations.md](../../docs/operations.md), khởi động lại `docker compose up -d` và kiểm `sa health`.

Kiểm kho còn đọc được: `sa backup verify`. Xem các bản đang có: `sa backup list`.

---

## Xem giải thích, bảng điểm và báo cáo ngày (US3)

Mỗi ngày, `sa run daily` và `sa run auto` tự lưu giải thích, chụp bảng điểm và viết báo cáo (bước phụ `report`). Không cần làm gì thêm. Các lệnh dưới đây để xem lại hoặc chạy bù.

| Việc | Lệnh | Ghi chú |
|---|---|---|
| Bù giải thích cho dự báo cũ | `sa explain --backfill` | Bản đã có không bao giờ bị ghi đè; bản bù có cờ `backfilled` |
| Xem bảng điểm | `sa scorecard` | Thêm `--window 60`, `--horizon h5`, `--by symbol` hoặc `--by analyzer` để lọc và nhóm |
| Xem báo cáo ngày đã lưu | `sa report --type daily --date 2026-05-08 --lang vi` | Có file đã viết thì in lại đúng file; chưa có thì dựng ngay từ dữ liệu đã lưu |
| Đổi dạng | `--format html` | Mặc định `md` |
| Báo cáo backtest | `sa report --run-id <id>` | Không đổi so với trước |

Báo cáo nằm ở `data/artifacts/reports/daily/<ngày>/<vi|en>/report.{md,html}`, hình ở `.../figures/`.

Cách đọc bảng điểm:

| Thấy | Nghĩa là |
|---|---|
| “chưa có dự báo đáo hạn” | Chưa có dự báo thật nào đủ 5 hoặc 20 phiên để chấm |
| “chưa đủ mẫu” | Có số và khoảng tin cậy nhưng ít mẫu, **chưa kết luận tốt hay xấu** |
| “điểm tin cậy” | Con số chưa hiệu chỉnh nên **không phải xác suất** |

Mọi trợ giúp (`sa <lệnh> --help`) có cả tiếng Việt và tiếng Anh.

### Mở dashboard

Chạy thử trên máy của bạn (cần có cơ sở dữ liệu, tức là đã chạy `sa run daily`):

1. Tạo bản băm: `sa auth hash-password` và `sa auth new-api-key`.
2. Đặt biến môi trường `DASHBOARD_USER`, `DASHBOARD_PASSWORD_HASH`, `API_KEY_HASH`, và `DASHBOARD_SESSION_SECRET` (chuỗi ngẫu nhiên từ 32 ký tự).
3. Chạy `sa serve`, rồi mở `http://localhost:8000`.

Gọi API bằng khóa: `curl -H "X-API-Key: <khóa>" http://localhost:8000/api/forecasts/latest?lang=vi`.

Đưa lên máy chủ: mục “Dashboard” trong [docs/operations.md](../../docs/operations.md). Danh sách route: [contracts/dashboard.md](./contracts/dashboard.md).

---

## Nguồn dữ liệu thứ hai và cổng chất lượng (US4)

Hợp đồng đầy đủ ở [contracts/sources.md](./contracts/sources.md); cách bật nguồn dự phòng ở [docs/operations.md](../../docs/operations.md), mục “Nguồn dữ liệu”.

### Đối chiếu hai nguồn bằng tay

```
sa reconcile                                   # đọc kho thô, không gọi mạng
sa reconcile --fetch                           # lấy phiên gần nhất từ mỗi nguồn rồi so
sa reconcile --symbols VNM --sources csv_cafef,<id nguồn phụ> --from 2026-11-01
sa reconcile --json                            # cho script
```

Cần ít nhất hai nguồn (nguồn chính và một nguồn trong `data_source.fallback`, hoặc `--sources`). Báo cáo nằm ở `data/artifacts/reports/reconcile/<run_id>.md`.

| Thấy | Nghĩa là |
|---|---|
| `PASS` | Số ngày thiếu và số ngày lệch nằm trong ngưỡng `reconcile.*` |
| `FAIL` | Vượt ngưỡng. Mở báo cáo, xem 20 dòng lệch lớn nhất |
| `NO_DATA` | Hai nguồn không có ngày chung; chưa kết luận được |
| Tỷ số trung vị gần 1000 hoặc 0,001 | Một nguồn dùng đơn vị khác (nghìn đồng), không phải giá lệch thật |

Mã thoát: 0 khi đạt, 1 khi có `FAIL`, 3 khi lỗi mà không có kết quả nào.

### Đọc trạng thái `blocked`

Mã bị cổng chất lượng chặn **không có dự báo hôm nay**. Biết qua ba chỗ:

1. Báo cáo ngày: mục “mã không có dự báo”, kèm lý do (ví dụ “1 lỗi `ERROR` trong 20 phiên cuối, ngưỡng 0”).
2. `sa alerts list`: cảnh báo `quality_blocked` của mã đó.
3. `sa run daily` in lý do; kết quả chung là `partial` (mã thoát 1) vì có mã không có dự báo.

Các mã khác vẫn có dự báo. Sửa dữ liệu của mã bị chặn rồi chạy lại:

```
sa quality --symbols VNM
sa analyze --symbols VNM
```

Cảnh báo `quality_blocked` tự đóng khi mã hết bị chặn.

Lưu ý: `sa analyze` hiện **chưa in** lý do bị chặn ra màn hình; xem lý do ở ba chỗ trên.

---

## Đo phương pháp (US5)

```
sa experiment new --id us5 --hypothesis "..." --criteria "..."
sa backtest --experiment us5 --ablation
sa sensitivity --experiment us5 --grid config/sensitivity.example.yaml
```

Đo cả phương pháp đang tắt thì thêm cùng một `--analyzers` vào cả lệnh đăng ký và lệnh đo. Cách đọc báo cáo: [docs/operations.md](../../docs/operations.md), mục “Đánh giá phương pháp”.

---

## Tự học và safe mode (US6)

Tự học mặc định tắt. Trước khi bật trên máy chạy thật, đọc mục “Bật tự học” ở [docs/operations.md](../../docs/operations.md).

### Một vòng đầy đủ

1. **Tái học.** Bước `learn` tự chạy khi đến mốc. Muốn học ngay:
   ```
   sa refit --dry-run        # xem thử, không ghi trạng thái
   sa refit                  # tạo bản chờ duyệt
   ```
2. **Xem bản chờ.** Bản mới chưa được dùng.
   ```
   sa state list
   sa report --type daily    # mục “Tự học” có sẵn lệnh duyệt
   ```
3. **Duyệt.**
   ```
   sa state approve <mã trạng thái> --note "đã xem rào chắn"
   ```
4. **Xem dự báo kế tiếp.** Sau lần `sa run daily` tiếp theo, báo cáo ngày ghi bản đang dùng. Dự báo đã hiệu chỉnh được gọi là “xác suất”.
5. **Khôi phục bản trước** nếu cần. Dự báo cũ không đổi.
   ```
   sa state rollback --to <mã trạng thái cũ> --note "bản mới kém hơn"
   ```

### Thoát safe mode

Hệ thống không tự thoát. Xem lý do, kiểm tra dữ liệu, rồi xác nhận:

```
sa monitor status
sa alerts list
sa monitor resume --reason "đã kiểm giá MBB, nguồn sửa đúng"
```

### Báo cáo định kỳ

```
sa report --type weekly      # tuần của phiên gần nhất
sa report --type review      # gói xem xét tháng, có đề xuất loại phương pháp
```

Đề xuất trong gói tháng không tự có hiệu lực.
