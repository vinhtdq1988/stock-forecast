# Hợp đồng: dashboard chỉ đọc và API (FR-015…FR-019)

Dashboard cho người dùng xem dự báo, giải thích và hiệu quả thực tế. Nó **chỉ đọc**: duyệt, khôi phục và promotion làm bằng dòng lệnh.

## Trạng thái

| Phần | Trạng thái | Nơi |
|---|---|---|
| Xác thực: băm mật khẩu, token phiên, giới hạn đăng nhập sai | Xong, có test | `web/auth.py` |
| Chọn ngôn ngữ và `t()` | Xong, có test | `web/i18n.py` |
| View, banner sức khỏe, payload của API | Xong, có test | `web/views.py`, `web/banner.py` |
| Trang HTML (template) | Xong, có test | `web/render.py`, `web/templates/` |
| Kho mở chỉ đọc | Xong, có test | `adapters/storage/sqlite/connection.py` |
| Route HTTP, API | Xong, có test | `web/app.py`, `web/api.py` |
| `sa serve`, `sa auth` | Xong, có test | `cli/commands/serve.py`, `cli/commands/auth.py` |
| Service `web` và `proxy`, công cụ triển khai | Xong, có test; chưa nghiệm thu trên máy chủ thật | `docker-compose.yml`, `deploy/Caddyfile`, `ops/deploy/` |

## Route

| Route | Xác thực | Nội dung |
|---|---|---|
| `GET /healthz` | Không | Chỉ “còn sống”, không có dữ liệu |
| `GET /login`, `POST /login`, `POST /logout` | — | Đây là hai route `POST` duy nhất |
| `GET /?q=&trend=&pinned=` | Phiên | Tổng quan 5 mã × 2 khung, lọc theo mã hoặc tên, trạng thái dự báo và mã đã ghim |
| `GET /?pin=` và `GET /?unpin=` | Phiên | Ghim hoặc bỏ ghim một mã trong cookie, rồi chuyển về trang tổng quan và giữ bộ lọc |
| `GET /symbols/{mã}` | Phiên | Giải thích, lý do ngược chiều, vùng giá, đóng góp từng phương pháp, biểu đồ |
| `GET /performance` | Phiên | Bảng điểm, baseline, dải kỳ vọng |
| `GET /approvals` | Phiên | Trạng thái học chờ duyệt và challenger đủ điều kiện promotion; chỉ xem, không có nút hay form duyệt |
| `GET /history?symbol=&from=&to=&page=` | Phiên | Dự báo thật của champion cạnh kết quả thực, lọc theo mã và khoảng ngày |
| `GET /comparison` | Phiên | Champion và các challenger đang chạy |
| `GET /weights` | Phiên | Trọng số qua các mốc học, của champion và challenger |
| `GET /reports?type=weekly\|review&date=` | Phiên | Báo cáo tuần hoặc gói xem xét tháng chứa ngày đã chọn; không có ngày thì lấy kỳ mới nhất |
| `GET /backtests?page=`, `GET /backtests/{run_id}` | Phiên | Danh sách và chi tiết backtest |
| `GET /figures/{ngày}/{mã}.svg` | Phiên | Hình đã vẽ sẵn; kiểm ngày và mã theo danh sách cấu hình |
| `GET /api/...` | Phiên hoặc khóa API | JSON, xem dưới |

Mọi route khác ngoài `/healthz` và `/login` yêu cầu đăng nhập; chưa đăng nhập thì trang trả màn hình đăng nhập và API trả JSON, đều với mã 401. `/docs` và `/openapi.json` bị tắt. Trang chưa đăng nhập vẫn có chân trang miễn trừ.

## API

Tiền tố `/api`. Mọi phản hồi có `lang` và `disclaimer` (cả hai ngôn ngữ). Ngôn ngữ chọn theo thứ tự: tham số `lang`, cookie, `delivery.language`; giá trị lạ bị bỏ qua.

| Endpoint | Nội dung chính |
|---|---|
| `GET /api/health` | `healthy`, `latest_data`, `expected_session`, `sessions_behind`, `stale`, `missed_sessions`, `open_alerts`, `pending_approvals` |
| `GET /api/symbols` | Mỗi mã: `symbol`, `last_bar`, `suspended` |
| `GET /api/forecasts`, `/api/forecasts/latest` | Dự báo thật, mới nhất trước, chia trang. Có `page`, `page_size`, `total`, `items` |
| `GET /api/forecasts/{id}` | Một dự báo kèm `explanation` (`vi`, `en`) |
| `GET /api/scorecard` | Snapshot mới nhất của từng model spec |
| `GET /api/monitor` | `safe_mode`, `alerts`, `missed_sessions`. `safe_mode` là `null` khi không ở safe mode, ngược lại là `{"effective_from", "reason", "entered_at"}` |
| `GET /api/approvals` | `items`: các trạng thái học chờ duyệt, xem khung bên dưới |
| `GET /api/experiments` | Sổ thí nghiệm |
| `GET /api/backtests`, `/api/backtests/{run_id}` | Các lần backtest |
| `GET /api/history` | Lọc bằng `symbol`, `from`, `to`; chia trang bằng `page`. Có `start`, `end`, `page`, `page_size`, `total`, `items`. Mỗi mục có dự báo và kết quả: `status`, `target_date`, `actual`, `period_return`, `hit` |
| `GET /api/comparison` | `champion_spec` và `items`: các challenger đang chạy, chia trang bằng `page`, xem khung bên dưới |
| `GET /api/data-status` | Tình trạng dữ liệu từng mã: `last_bar`, `quality_checked`, `adjusted`, `stale` |

Một mục của `/api/approvals`:

| Trường | Nội dung |
|---|---|
| `state_id`, `cutoff`, `created_at` | Mã trạng thái, mốc học `T`, lúc tạo |
| `waiting_sessions` | Số phiên đã chờ, không tính ngày tạo |
| `weights` | Danh sách `{"horizon", "analyzer_id", "before", "after", "change"}`. `before` là bản đang dùng; chưa có bản nào thì là trọng số trong cấu hình, chia cho tổng |
| `guards` | Kết quả rào chắn, khung ở [learning.md](./learning.md) |
| `command` | Lệnh `sa state approve` để chép |

Một mục của `/api/comparison`:

| Trường | Nội dung |
|---|---|
| `model_spec_version`, `experiment_id` | Mã challenger và thí nghiệm của nó |
| `after` | Chỉ tính các phiên sau ngày này |
| `min_sessions`, `margin` | Số phiên shadow cần có và δ, lấy từ bản đã đăng ký |
| `horizons` | Mỗi khung: `sessions` (phiên đã đếm), `pairs`, `enough`, `improvement` (Brier của champion trừ Brier của challenger), `ci`, `p`, `significant`, `block`, `samples`. Rỗng khi không so được |

Số phiên dùng chung hàm đếm với cổng promotion, nên luôn bằng số mà `sa promote --dry-run` in ra.

Chỉ có bản chờ của `model_spec_version` hiện hành. Champion hiện tại (gồm cả file phủ của lần promotion đang có hiệu lực) không bật tự học thì `items` rỗng, `pending_approvals` là 0 và `safe_mode` là `null`.

Giá trị ngày trong payload là kiểu `date`; lớp HTTP chuyển thành chuỗi ISO khi trả JSON. Mã hoặc id không có thì trả 404, tham số sai thì 422. Phản hồi lỗi là `{"lang", "error", "disclaimer"}`.

## Phiên và cookie

| Mục | Quy định |
|---|---|
| Cookie phiên | `HttpOnly`, `SameSite=Strict`, `Secure` (theo `delivery.dashboard.cookie_secure`, mặc định bật) |
| Cookie mã ghim `sa_pins` | Cùng thuộc tính với cookie phiên, hạn 365 ngày. Riêng cho từng trình duyệt, không ghi vào kho; mã không có trong cấu hình bị bỏ qua |
| Token | `<thân base64url>.<chữ ký HMAC-SHA256>`; thân chỉ có tên người dùng và hạn |
| Hạn | `delivery.dashboard.session_hours` (mặc định 12) |
| Đăng nhập sai | Quá `login_max_attempts` (5) lần trong `login_window_minutes` (10) thì bị chặn; đăng nhập đúng không bị tính. Thông báo không nói sai tên hay sai mật khẩu |
| Mật khẩu | Băm `scrypt`, định dạng `scrypt$n$r$p$muối$băm`, so sánh hằng thời gian |
| Khóa API | Gửi trong tiêu đề `X-API-Key`; máy chủ chỉ giữ bản băm. Khóa chỉ mở `/api`, không mở trang. Khóa sai cũng tính vào giới hạn đăng nhập sai |
| Địa chỉ khách | Giới hạn tính theo địa chỉ máy gửi. Sau proxy thì dùng `sa serve --behind-proxy` để lấy địa chỉ do proxy báo |

## Tiêu đề bảo mật

| Tiêu đề | Giá trị |
|---|---|
| `Content-Security-Policy` | `default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; script-src 'none'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `no-referrer` |
| `Cache-Control` | `no-store` cho trang và API |

Trang HTML không có thẻ `<script>`. Mọi giá trị chèn vào trang được thoát ký tự. Biểu đồ của từng mã nhúng bằng thẻ ảnh, nên trình duyệt coi SVG là ảnh và không chạy mã trong đó. Hình của trang Lịch sử và Trọng số là SVG do server tự ghép, nằm thẳng trong trang; mọi chữ trong hình đều được thoát ký tự.

## Biến môi trường

Chỉ nằm trong `.env` mode 600 trên máy chủ. Không bao giờ vào mã, cấu hình, log hay tài liệu.

| Biến | Ghi chú |
|---|---|
| `DASHBOARD_USER`, `DASHBOARD_PASSWORD_HASH` | Bản băm `scrypt` do `sa auth hash-password` in ra |
| `DASHBOARD_SESSION_SECRET` | Khóa ký phiên; ít nhất 32 ký tự; deploy tạo một lần và giữ khi cài lại |
| `API_KEY_HASH` | Bản băm của khóa API do `sa auth new-api-key` tạo |
| `DASHBOARD_DOMAIN`, `DASHBOARD_PORT` | Tùy chọn. Có `DASHBOARD_PORT` thì service `proxy` mới chạy; `DASHBOARD_DOMAIN` cần `DASHBOARD_PORT=443` |
| `DASHBOARD_NO_LOGIN` | Tùy chọn, `0` hoặc `1`. `1`: không cần đăng nhập và không cần các biến trên |

Khi nginx của dự án khác trên cùng máy chủ đứng trước dashboard thì không cần đặt thêm biến nào, xem [docs/operations.md](../../../docs/operations.md#dùng-chung-nginx-có-sẵn).

Thiếu biến thì `sa serve` dừng và chỉ nêu **tên** biến.

**Chạy không cần đăng nhập** (`DASHBOARD_NO_LOGIN=1`) chỉ dành cho lúc xem qua đường hầm SSH:

- Chỉ trả lời yêu cầu có `Host` là `localhost`, `127.0.0.1` hoặc `::1`; tên khác bị trả 403.
- `scripts/deploy.py` từ chối khi có `DASHBOARD_PORT` hoặc `DASHBOARD_DOMAIN`.
- Mọi người đăng nhập được vào máy chủ đều xem được dashboard.

## Trang

| Trang | Quy tắc hiển thị |
|---|---|
| Mọi trang | Banner sức khỏe tính **lúc xem** (không đọc cảnh báo đã lưu để biết dữ liệu cũ); nút chuyển `vi`/`en` bằng `?lang=`; chân trang miễn trừ song ngữ. Đang ở safe mode thì banner luôn có cảnh báo `safe_mode` và `healthy` là sai, kể cả khi bước `monitor` chưa ghi cảnh báo. Danh sách cảnh báo thu gọn sẵn, bấm để mở; dòng thu gọn luôn hiện số lượng và loại cảnh báo |
| Tổng quan | Điểm chưa hiệu chỉnh gọi là “điểm tin cậy” / “confidence score”, không gọi là xác suất. Mã ghim đứng đầu bảng. Lọc theo trạng thái giữ lại mã có **ít nhất một khung** khớp. Có thêm đánh giá xu hướng và dự báo kế thừa, xem bên dưới |
| Chi tiết mã | Thiếu hình thì ghi “chưa có biểu đồ”, trang vẫn hiện |
| Hiệu quả thực tế | Ô chưa đủ mẫu vẫn hiện giá trị và khoảng tin cậy, **không có lớp CSS tốt hay xấu** |
| Chờ duyệt | Mỗi bản chờ: mốc `T`, số phiên đã chờ, thay đổi trọng số, kết quả rào chắn và lệnh duyệt. Không có bản nào thì ghi rõ. Luôn nhắc duyệt bằng dòng lệnh. Challenger đã đạt ba điều kiện (a), (b), (c) của cổng promotion thì hiện kèm lệnh `sa promote` để chép |
| Lịch sử | Dòng chưa đáo hạn ghi rõ. Form chọn mã và khoảng ngày dùng `GET`, không ghi gì |
| So sánh mô hình | Khung chưa đủ phiên ghi “chưa kết luận được”. Với h20 luôn nhắc bước shadow chỉ xác nhận “không hỏng” |
| Báo cáo kỳ | Dùng cùng dữ liệu với file Markdown do `sa report` ghi |
| Chi tiết backtest | Báo cáo đã lưu hiện nguyên văn tiếng Việt, ở mọi ngôn ngữ. Chỉ đọc được `report.md` của mã có trong sổ backtest |

Tham số sai trên trang trả trang lỗi 422; mã hoặc `run_id` lạ trả 404.

### Đánh giá xu hướng ở trang tổng quan

Đánh giá tóm tắt xu thế của các khung, **không phải lời khuyên mua bán**. Dự báo bất định không được tính.

| Đánh giá | Khi nào |
|---|---|
| Tốt | Có khung tăng, không khung nào giảm |
| Xấu | Có khung giảm, không khung nào tăng |
| Trái chiều | Có cả khung tăng và khung giảm |
| Trung tính | Chỉ có khung đi ngang |
| Chưa rõ | Mọi dự báo đều bất định, hoặc chưa có dự báo. Có ghi thêm “nghiêng về tốt” hay “nghiêng về xấu” nếu các dự báo bất định cùng phía |

### Các kỳ dự báo trước ở trang tổng quan

Mỗi ô h5, h20 hiện thêm tối đa 5 kỳ dự báo trước đó của cùng `model_spec_version`, mới nhất trước, và liên kết sang trang Lịch sử. Dấu `?` là dự báo bất định. Các kỳ này không được tính vào đánh giá xu hướng. Ô chưa có dự báo vẫn hiện các kỳ cũ.

### Dự báo kế thừa ở trang tổng quan

Mỗi ô h5, h20 hiện dự báo và hướng của từng phương pháp đã góp vào dự báo đó. Phiên đang xem thiếu dự báo cho một ô thì trang dùng dự báo gần nhất trước đó, với ba điều kiện:

- Cùng `model_spec_version`.
- **Chưa đáo hạn.** Ví dụ dự báo h5 chỉ được kế thừa trong 4 phiên tiếp theo.
- Ô ghi rõ ngày của dự báo gốc.

Không có dự báo nào đạt thì ô vẫn ghi “chưa có dự báo” hoặc lý do. Việc kế thừa chỉ để hiển thị: không tạo dự báo mới, không ảnh hưởng chấm điểm.

## Khung `payload` của snapshot bảng điểm

```json
{
  "band_reason": null,
  "cells": [
    {
      "kind": "all",
      "scope": "all",
      "horizon": "h5",
      "window": "all",
      "n": 120,
      "n_effective": 96,
      "status": "ok",
      "reason": null,
      "band_reason": null,
      "metrics": {
        "balanced_accuracy": {
          "value": 0.41,
          "ci": [0.35, 0.47],
          "band": [0.33, 0.45],
          "position": "within",
          "quality": "neutral",
          "baseline_diff": {"random": {"diff": 0.08, "ci": [0.02, 0.14]}}
        }
      }
    }
  ]
}
```

| Trường | Ý nghĩa |
|---|---|
| `kind` | `all`, `symbol` hoặc `analyzer` |
| `scope` | `all`, mã hoặc tên phương pháp |
| `window` | `all` hoặc số phiên (`"60"`, `"120"`, `"250"`) |
| `status` | `ok` hoặc `insufficient` |
| `reason` | Khi `insufficient`: `window_not_full` hoặc `low_effective_samples` |
| `band_reason` | Vì sao không có dải: `no_backtest` hoặc `backtest_too_short` |
| `quality` | `good`, `bad`, `neutral` hoặc `none`; ô `insufficient` luôn là `none` |
