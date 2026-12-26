# Hợp đồng dòng lệnh `sa`

Các lệnh của Phase 1. Danh sách cho mọi phase nằm ở [features.md](../../../docs/features.md) mục F8.01.

## Quy ước chung

- `--symbols` nhận danh sách cách nhau bằng dấu phẩy, hoặc `all` (mặc định).
- `--config` chỉ định file cấu hình ghi đè. `--json` in kết quả cho máy đọc.
- Mọi lệnh in `run_id` để tra nhật ký.
- Ngày theo dạng `YYYY-MM-DD`.

| Mã thoát | Ý nghĩa |
|---|---|
| 0 | Thành công, hoặc không có việc cần làm |
| 1 | Thành công một phần |
| 2 | Sai cấu hình hoặc sai tham số |
| 3 | Thất bại |

Khi `--json`, mọi lệnh trả về cùng một khung:

```json
{"run_id": "…", "status": "ok|partial|failed", "items": [], "errors": [{"symbol": "…", "date": "…", "step": "…", "message": "…"}]}
```

Khi có cảnh báo không làm đổi trạng thái, khung có thêm khóa `warnings`: danh sách chuỗi. Không có cảnh báo thì không có khóa này. Hiện chỉ `sa analyze`, `sa run daily` và `sa run auto` dùng: cảnh báo “code chưa commit, dự báo này không truy ngược được” khi có dự báo thật được tạo từ cây làm việc chưa commit (constitution V).

## Dữ liệu

| Lệnh | Việc làm | Tham số riêng |
|---|---|---|
| `sa db migrate` / `status` | Tạo, nâng cấp hoặc xem phiên bản cấu trúc bảng | |
| `sa ingest` | Nạp giá. Không có `--file` thì tự tải từ CafeF (mặc định bật; tắt bằng `auto_download: false`) | `--file` (lặp lại được), `--mode backfill\|incremental`, `--from`, `--to`, `--dry-run` |
| `sa reprocess` | Dựng lại dữ liệu từ kho thô, không gọi mạng | `--source` |
| `sa quality` | Nạp và suy ra sự kiện, quy đổi phiên thiếu, kiểm tra chất lượng và ghi báo cáo | `--from`, `--to` |
| `sa adjust` | Nạp sự kiện nhập tay, suy ra sự kiện còn thiếu, quy đổi phiên thiếu, điều chỉnh giá, so với CafeF | `--suggest`: chỉ liệt kê ngày đang dùng sự kiện suy ra hoặc chưa có nguồn tra cứu, không ghi dữ liệu |

`sa ingest` in theo từng mã: số dòng mới, cập nhật, không đổi; ngày đầu; ngày cuối; file nguồn; lỗi.

Báo cáo được ghi trong `storage.artifacts_dir`, là thư mục không đưa vào git:

| Báo cáo | Đường dẫn |
|---|---|
| Chất lượng | `data/artifacts/reports/quality/<run_id>.md` |
| Đối chiếu sự kiện | `data/artifacts/reports/adjustment/<run_id>.md` |

`sa adjust` in số sự kiện đã xác minh và chưa xác minh theo từng mã. Có sự kiện chưa xác minh vẫn là thành công (mã 0).

## Phân tích và kiểm định

| Lệnh | Việc làm | Tham số riêng |
|---|---|---|
| `sa analyze` | Tạo và lưu tín hiệu, dự báo cho một ngày | `--date` (mặc định: phiên gần nhất), `--horizons`, `--analyzers` |
| `sa experiment new` | Đăng ký thí nghiệm. `--id` đã có thì bị từ chối (mã 2) | `--id`, `--hypothesis`, `--criteria`, `--spec-diff`, `--data-region` (mặc định: các cửa sổ đang không khóa) |
| `sa experiment list` / `show` / `edit` / `close` | Xem, sửa hoặc đóng. `edit` bị từ chối (mã 2) sau khi có kết quả | `--decision accepted\|rejected\|inconclusive` |
| `sa backtest` | Chạy kiểm định và ghi báo cáo | `--experiment` (mặc định `exploration`), `--from`, `--to`, `--open-holdout` |
| `sa report` | In lại báo cáo của một lần backtest | `--run-id` |

- `--open-holdout` yêu cầu `--experiment` khác `exploration`. Nó mở đúng một cửa sổ khóa sớm nhất, và hỏi xác nhận trừ khi có `--yes`. Lần chạy này **chỉ gồm cửa sổ vừa mở**, không gộp với các cửa sổ cũ, để kết quả xác nhận không bị pha loãng.
- Không có `--from`, `--to` và `--open-holdout` thì thí nghiệm có tên chạy đúng các cửa sổ trong `data_region` đã đăng ký; `exploration` chạy mọi cửa sổ không khóa.
- Với thí nghiệm có tên, `--from`, `--to` chỉ được chọn cửa sổ trong `data_region` hoặc cửa sổ do chính thí nghiệm đó mở. Ngoài phạm vi này thì bị từ chối với mã 2, kèm gợi ý đăng ký thí nghiệm mới.
- `--data-region` nhận danh sách `window_id` cách nhau bằng dấu phẩy. Có cửa sổ đang khóa thì bị từ chối với mã 2.
- `--from` phải là ngày đầu và `--to` phải là ngày cuối của một cửa sổ. Ba trường hợp sau bị từ chối với mã 2, kèm danh sách mốc hợp lệ: mốc nằm giữa cửa sổ; khoảng có chứa cửa sổ khóa; dùng cùng `--open-holdout`.
- `sa analyze` và `sa backtest` bỏ qua mã có dữ liệu mới nạp, hoặc có sự kiện vừa sửa, mà chưa qua `sa quality` và `sa adjust`, và in lệnh cần chạy ([data-model.md](../data-model.md)). Có mã bị bỏ qua thì trả mã 1; mọi mã đều bị bỏ qua thì trả mã 3.
- `sa analyze` với `--analyzers` tạo một `model_spec_version` khác, nên không thay thế dự báo thật của cấu hình chính.

`sa backtest` so ngưỡng đang dùng với bản đã đăng ký (FR-036). Danh sách ngưỡng ở [config.md](./config.md).

| Trường hợp | Xử lý |
|---|---|
| Chưa có thí nghiệm nào ghi `registered_thresholds` | Từ chối, mã 2 |
| Thí nghiệm có tên, ngưỡng khác bản đã đăng ký | Từ chối, mã 2; liệt kê từng khóa khác và gợi ý đăng ký thí nghiệm mới |
| `exploration`, ngưỡng khác bản đăng ký gần nhất | Vẫn chạy; báo cáo liệt kê từng khóa khác |
| `seed` khác bản đã đăng ký | Vẫn chạy; báo cáo nêu cả hai giá trị |

## Thử mô hình mới (Phase 3)

Champion là mô hình tạo dự báo chính. Challenger là mô hình ứng viên, chạy song song nhưng không ảnh hưởng đầu ra chính (gọi là chạy shadow). File phủ là file YAML chỉ ghi phần cấu hình khác với cấu hình gốc.

| Lệnh | Việc làm | Tham số riêng |
|---|---|---|
| `sa experiment new --overlay <file>` | Đăng ký thí nghiệm cho mô hình tạo từ file phủ | Như `sa experiment new` |
| `sa backtest --overlay <file>` | Đo mô hình mới cạnh champion hiện tại trên cùng dữ liệu | Như `sa backtest` |
| `sa challenger add` | Bật một challenger. Nội dung file phủ được lưu vào cơ sở dữ liệu | `--experiment`, `--overlay`, `--by` |
| `sa challenger list` | Liệt kê challenger, trạng thái và lịch sử mở đóng | |
| `sa challenger close <spec>` | Đóng một challenger; dự báo đã lưu giữ nguyên | `--note`, `--by` |
| `sa promote --spec <spec>` | Kiểm bốn điều kiện rồi đổi champion từ phiên kế tiếp | `--dry-run`, `--confirm`, `--note`, `--by` |

- `--by` mặc định là tên người dùng của máy.
- `sa challenger add`, `close` và `sa promote` trả mã 3 khi pipeline đang chạy. `sa promote --dry-run` không ghi gì nên không cần chờ.
- `sa challenger add` trả mã 2 khi thí nghiệm không hợp lệ, file phủ khác bản đã đăng ký, hoặc đã đủ số challenger tối đa.
- `sa promote` luôn in kết quả cả bốn điều kiện. Thiếu một điều kiện, kể cả thiếu `--confirm` hoặc `--note`, thì trả mã 3 và không ghi gì. Mã mô hình không phải challenger đang chạy thì trả mã 2.
- `sa promote --dry-run` trả mã 0 khi xét được, dù đạt hay không. Xem trường `passed` khi dùng `--json`.

### Phần thêm vào các lệnh có sẵn

| Lệnh | Phần thêm |
|---|---|
| `sa monitor status` | Hiện chỉ số suy giảm của từng khung cạnh ngưỡng (trường `sequential` khi dùng `--json`) |
| `sa monitor calibrate` | Đặt thêm ngưỡng suy giảm từ backtest gần nhất của champion. Chưa có backtest thì chỉ đặt ngưỡng drift và nêu lệnh cần chạy |
| `sa health` | Hiện tỷ lệ phiên chạy thành công, tách “ngay lần đầu” và “sau khi thử lại” (trường `success`) |
| `sa config validate` | Báo tên biến môi trường còn thiếu của kênh thông báo đang bật, không in giá trị |
| `sa refit --spec <spec>` | Tái học một challenger; bỏ `--spec` thì tái học champion |
| `sa state list` | Hiện thêm Brier, khoảng ngày học và số mẫu của từng mô hình học máy |

`sa monitor` và `sa health` dùng champion hiện tại, không dùng mã của cấu hình gốc. Cách tính ở [monitoring.md](../../002-daily-evaluation-dashboard/contracts/monitoring.md) và [learning.md](../../002-daily-evaluation-dashboard/contracts/learning.md).

## Chạy tự động

| Lệnh | Việc làm | Tham số riêng |
|---|---|---|
| `sa run daily` | Chạy đủ các bước cho một phiên | `--date` |
| `sa run auto` | Tự xét có việc cần làm không rồi chạy. Dành cho bộ lập lịch | |
| `sa schedule install` / `remove` / `status` | Tạo, gỡ hoặc xem tác vụ của Windows Task Scheduler | |
| `sa health` | Xem lần chạy gần nhất, ngày dữ liệu mới nhất, phiên bị lỡ hoặc thất bại kèm lý do, dung lượng kho thô | `--since` |

- `sa run auto` trả mã 0 khi chưa tới giờ, đã xong hoặc đang chờ nguồn. “Đã xong” được định nghĩa ở [data-model.md](../data-model.md), mục “Khi nào một phiên đã xong”.
- `sa schedule install` phải chạy từ thư mục gốc của dự án (nơi có `config/default.yaml`), nếu không thì trả mã 2. Tác vụ dùng thư mục này làm thư mục làm việc và gọi `sa` bằng đường dẫn tuyệt đối. Chuyển dự án sang chỗ khác thì phải cài lại lịch.
- Hai lệnh `sa run` không chạy đồng thời. Lệnh sau thoát với mã 3 và thông báo đang bị khóa.
- `sa health` trả mã 1 khi có phiên bị lỡ hoặc thất bại.

## Cấu hình

| Lệnh | Việc làm |
|---|---|
| `sa config validate` | Kiểm tra cấu hình. Lỗi nêu đường dẫn khóa và lý do |
| `sa config show` | In cấu hình đã hợp nhất, `config_version` và `model_spec_version`; che bí mật |
| `sa plugins list` | Liệt kê plugin: loại, id, version, nguồn, bật hay tắt. `--kind` lọc theo loại |
| `sa indicators list` | Liệt kê chỉ báo, tham số mặc định và số phiên tối thiểu |

Mọi đầu ra có dự báo hoặc kết quả backtest đều kèm tuyên bố miễn trừ song ngữ. Khi dùng `--json`, tuyên bố nằm ở trường `disclaimer`.
