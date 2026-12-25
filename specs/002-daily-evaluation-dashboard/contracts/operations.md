# Hợp đồng vận hành (đợt US2)

Các lệnh, biến môi trường và khóa cấu hình của việc chạy tự động trên máy chủ. Cách dùng từng bước xem [docs/operations.md](../../../docs/operations.md); bảng `alerts` và quy tắc cảnh báo xem [data-model.md](../data-model.md).

## Quy ước chung

Mọi lệnh `sa` dùng chung quy ước của lệnh hiện có:

- `--config <file>` chọn file cấu hình; `--json` in đúng một đối tượng JSON.
- Khung JSON: `{"run_id", "status", "items": [...], "errors": [...]}`, thêm `"warnings"` khi có.
- Lệnh sinh dự báo hoặc báo cáo in kèm tuyên bố miễn trừ (không phải lời khuyên đầu tư).

| Mã thoát | `status` | Nghĩa |
|---|---|---|
| 0 | `ok` | Xong |
| 1 | `partial` | Xong một phần: một số ngày, mã hoặc phần của chu kỳ lỗi |
| 2 | — | Tham số hoặc cấu hình sai (`ConfigError`) |
| 3 | `failed` | Lỗi (kể cả đang bị khóa bởi lệnh khác) |

## Lệnh `sa`

| Lệnh | Việc làm | `items` trong JSON |
|---|---|---|
| `sa rerun --from D --to D [--steps a,b] [--symbols X,Y\|all]` | Chạy lại các phiên trong khoảng, mỗi ngày một `run_id`. Giữ khóa chạy cho cả khoảng. Dự báo bù **không là dự báo thật**, không gửi thông báo (`notify = false`) | Một phần tử mỗi ngày: `session`, `run_id`, `status`, `forecasts`, `reason`, `post_steps` |
| `sa alerts list [--all]` | Cảnh báo đang mở; `--all` thêm cảnh báo đã đóng | Mỗi cảnh báo: `alert_id`, `kind`, `subject`, `message`, `first_seen_at`, `last_seen_at`, `occurrences`, `status`, `resolved_at`, `resolution` |
| `sa alerts check` | Chạy bước `monitor` ngay, rồi in cảnh báo đang mở | Như `list` |
| `sa alerts ack <số>` | Đóng một cảnh báo với `resolution = ack`; số lạ báo lỗi | Cảnh báo vừa đóng |
| `sa backup run` | Sao lưu ngay, kể cả khi `backup.enabled = false` | `snapshot_id`, `files` |
| `sa backup list` | Các snapshot trong kho, cũ nhất trước | `snapshot_id`, `created_at` |
| `sa backup restore --to <thư mục> [--snapshot <mã>]` | Lấy snapshot (mặc định mới nhất) về thư mục **chưa có hoặc rỗng**, rồi đối chiếu từng file với `manifest.json`. Không bao giờ ghi đè dữ liệu đang dùng | `snapshot_id`, `files`, `target` |
| `sa backup verify` | Kiểm kho toàn vẹn (`restic check`) | `snapshots` |
| `sa run loop [--once]` | Vòng lặp cho máy chủ: mỗi chu kỳ `auto` → `monitor` → sao lưu nếu đến hạn. `--once` chạy đúng một chu kỳ rồi thoát. Dừng gọn bằng `SIGTERM` sau chu kỳ đang chạy | Một phần tử `kind = "cycle"` của chu kỳ cuối: `run_id`, `auto`, `monitor`, `backup`, `failures` |
| `sa health` | Như cũ, thêm cảnh báo đang mở | Phần tử `summary` (`items[0]`) có thêm khóa `alerts` |
| `sa run daily` | Như cũ; bước phụ lỗi chỉ thành cảnh báo, mã thoát không đổi | Như cũ |

Trong `sa run loop`: chu kỳ có phần lỗi (`failures` không rỗng) thì `status = partial`; vòng lặp bắt được lỗi cả chu kỳ thì `status = failed` và lỗi ghi ở `errors`. Lệnh luôn **mở lại cấu hình mỗi chu kỳ**, nên sửa `config/local.yaml` có hiệu lực ở chu kỳ sau mà không cần khởi động lại.

### Bước của pipeline

`--steps` nhận tên bước cách nhau bằng dấu phẩy, theo thứ tự chuẩn (gõ đảo, trùng hay thừa khoảng trắng đều được chuẩn hóa):

`ingest`, `quality`, `adjust`, `analyze`, `evaluate`, `monitor`, `learn`, `report`

| Bước | Việc làm | Khi chạy bù |
|---|---|---|
| `monitor` | Ba phần độc lập: kiểm drift và nguồn sửa giá, cập nhật cảnh báo, chụp bảng điểm. Một phần lỗi không chặn phần sau | Chỉ với phiên gần nhất, và bỏ phần kiểm drift |
| `learn` | Đến mốc học thì tái học và tạo bản chờ duyệt. Chỉ có khi `learning.enabled: true`; xem [learning.md](./learning.md) | Không chạy |
| `report` | Viết báo cáo ngày | Chạy |

Các loại cảnh báo thêm ở đợt US6: `refit_rejected`, `approval_overdue`, `data_revised`, `drift`, `safe_mode`. Đối tượng và cách đóng ở [monitoring.md](./monitoring.md#cảnh-báo).

Các lệnh `sa refit`, `sa state` và báo cáo `sa report --type weekly|review` nằm ở [learning.md](./learning.md#lệnh-và-mã-thoát); `sa monitor` nằm ở [monitoring.md](./monitoring.md#lệnh-và-mã-thoát).

## `scripts/deploy.py`

Chạy ở máy người vận hành. Mã thoát: 0 xong, 1 lỗi khi làm việc với máy chủ (gồm kiểm tra cấu hình không đạt), 2 tham số hoặc cấu hình sai.

| Tùy chọn | Việc làm |
|---|---|
| (không có) | Kiểm tra cấu hình máy chủ, rồi cài. Không đụng `data/` và chỉ chép file `config/` còn thiếu |
| `--dry-run` | Chỉ kiểm tra cấu hình máy chủ, không ghi gì |
| `--install-docker` | Cài Docker nếu máy chưa có (chỉ sửa được lỗi thiếu Docker, không sửa lỗi khác) |
| `--harden` | Sau khi cài: khóa SSH, tắt mật khẩu, `ufw`, `fail2ban`. Hỏi xác nhận (gõ `GIA CO`) |
| `--confirm-harden` | Xác nhận `--harden` mà không hỏi. Đứng một mình thì không làm gì |
| `--public-key <file>` | Khóa công khai SSH cho `--harden`; mặc định `~/.ssh/id_ed25519.pub`. Khóa riêng là file cùng tên không có `.pub` |
| `--record-info` | Ghi phần cứng và phiên bản Docker vào mục “Thông tin VPS” của `docs/operations.md` (không có địa chỉ hay người dùng) |

Mọi thông báo chỉ gọi nơi đích là “máy chủ”. Mọi dòng in ra đều qua bộ che bí mật.

## Biến môi trường

Không bao giờ nằm trong mã, cấu hình, log hay tài liệu.

| Biến | Dùng ở | Ghi chú |
|---|---|---|
| `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` | Máy người vận hành, cho `scripts/deploy.py` | Thiếu hoặc trống thì dừng và nêu **tên** biến. Mật khẩu chỉ ở trong bộ nhớ; sau `--harden` không cần nữa |
| `RESTIC_REPOSITORY`, `RESTIC_PASSWORD` | `/opt/stock-analysis/.env` (mode 600) trên máy chủ; `deploy.py` ghi từ biến cùng tên của người vận hành | Đi vào tiến trình `restic` bằng biến môi trường, không bằng đối số dòng lệnh |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Như trên | Chỉ khi kho là S3 |

Danh sách tên biến được ghi vào `.env` nằm ở [deploy/server.env.example](../../../deploy/server.env.example). Giá trị chứa dấu nháy đơn hoặc xuống dòng bị từ chối (báo tên biến), vì không ghi an toàn được vào `.env`.

## Khóa cấu hình

Cả hai mục có mặc định, nên file cấu hình cũ vẫn hợp lệ; `model_spec_version` không đổi. Bảng đầy đủ ở [data-model.md](../data-model.md#cấu-hình).

```yaml
monitoring: {disk_percent_max: 80, data_stale_sessions: 1}
backup: {enabled: false, every_hours: 24, max_age_hours: 36, keep_daily: 7, keep_weekly: 4, keep_monthly: 6}
```

## Container

| Mục | Giá trị |
|---|---|
| Lệnh | `sa run loop` |
| Người dùng | `app` (uid 10001), không phải root |
| Nhịp tim | `data/artifacts/loop.heartbeat`, ghi sau **mỗi** chu kỳ kể cả chu kỳ lỗi; `HEALTHCHECK` báo `unhealthy` khi quá 2 giờ |
| Khởi động lại | `restart: unless-stopped` |
| Bộ nhớ | `mem_limit: 3g` |
| Gắn vào | `/opt/stock-analysis/data` → `/app/data`, `/opt/stock-analysis/config` → `/app/config` |
| Múi giờ | `TZ=Asia/Ho_Chi_Minh` |
