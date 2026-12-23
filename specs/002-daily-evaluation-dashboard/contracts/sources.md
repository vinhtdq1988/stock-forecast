# Hợp đồng: nguồn dữ liệu thứ hai (đợt US4)

Áp dụng cho `sa reconcile`, các cảnh báo mới, trạng thái `blocked` và file JSON gộp của nguồn API. Mô hình dữ liệu ở [data-model.md](../data-model.md); cách dùng ở [quickstart.md](../quickstart.md).

## `sa reconcile`

Đối chiếu **giá gốc và khối lượng gốc** của cùng một mã giữa hai nguồn. Không so giá điều chỉnh, vì mỗi nguồn có thể điều chỉnh theo quy ước riêng.

| Tùy chọn | Ý nghĩa |
|---|---|
| `--symbols` | Danh sách mã cách nhau bằng dấu phẩy, hoặc `all` (mặc định) |
| `--sources` | Danh sách nguồn cách nhau bằng dấu phẩy; nguồn đầu là nguồn tham chiếu. Mặc định: nguồn chính rồi các nguồn dự phòng |
| `--from`, `--to` | Khoảng ngày `YYYY-MM-DD`. Mặc định: `reconcile.window_sessions` phiên cuối |
| `--fetch` | Nhờ mỗi nguồn lấy phiên gần nhất trước khi so. **Có gọi mạng**, mỗi nguồn một lần cho cả danh sách mã. Không có tùy chọn này thì chỉ đọc kho thô, không gọi mạng |
| `--json` | In kết quả dạng JSON |

Lệnh đọc file `raw` mới nhất phủ từng ngày trong kho thô của mỗi nguồn. Lệnh **không đọc `daily_bars`**, vì bảng đó mỗi ngày chỉ giữ một dòng.

### Kết luận

| `verdict` | Điều kiện |
|---|---|
| `NO_DATA` | Hai nguồn không có ngày chung nào |
| `FAIL` | `mismatch_rate > max_mismatch_rate` hoặc `missing_rate > max_missing_rate` |
| `PASS` | Còn lại |

Đúng ngưỡng thì không tính là lệch. Một ngày chỉ có ở một nguồn mà nằm ngoài khoảng ngày của nguồn kia thì **không** tính là thiếu.

### Mã thoát

| Mã | Khi nào |
|---|---|
| 0 | Mọi cặp `PASS` hoặc `NO_DATA`, không có lỗi |
| 1 | Có cặp `FAIL`, hoặc có lỗi nhưng vẫn có kết quả (`status = partial`) |
| 2 | Cấu hình hoặc tham số sai, ví dụ chưa đủ hai nguồn để so |
| 3 | Có lỗi mà không có kết quả nào (`status = failed`) |

Lỗi của một mã hoặc một nguồn không làm hỏng mã khác: nó được ghi vào `errors` và các mã còn lại vẫn được so.

### JSON (`--json`)

Khung chung của mọi lệnh `sa`: `run_id`, `status`, `items`, `errors`. Mỗi phần tử của `items` là một cặp `(mã, nguồn A, nguồn B)`:

| Khóa | Kiểu | Ý nghĩa |
|---|---|---|
| `symbol`, `source_a`, `source_b` | chuỗi | Mã và hai nguồn |
| `date_from`, `date_to` | chuỗi ngày hoặc `null` | Khoảng đã so |
| `sessions`, `compared` | số nguyên | Số phiên trong khoảng; số ngày có ở cả hai nguồn |
| `only_a`, `only_b` | số nguyên | Số ngày chỉ có ở một nguồn |
| `close_mismatch`, `volume_mismatch` | số nguyên | Số ngày lệch giá đóng cửa; lệch khối lượng |
| `missing_rate`, `mismatch_rate` | số | Tỷ lệ thiếu ngày; tỷ lệ lệch |
| `median_ratio` | số hoặc `null` | Trung vị của `close_a / close_b` |
| `verdict` | chuỗi | `PASS`, `FAIL` hoặc `NO_DATA` |

### Báo cáo

`data/artifacts/reports/reconcile/<run_id>.md` có: số ngày so, số ngày thiếu mỗi bên, số dòng lệch, tỷ lệ, kết luận, tối đa 20 dòng lệch lớn nhất, tỷ số trung vị và **tuyên bố miễn trừ** (kết quả đối chiếu chỉ là tín hiệu để người xem xét, không chứng minh nguồn nào đúng).

Tỷ số trung vị gần 1 là bình thường. Gần 1000 hoặc 0,001 thường là một nguồn dùng đơn vị nghìn đồng.

## Bước phụ `reconcile`

- Chạy sau `evaluate` và trước `monitor`, để `monitor` đọc kết quả mới. Dùng được qua `sa run daily --steps` và `sa rerun`.
- **Chỉ bật** khi `reconcile.enabled = true` **và** có ít nhất một nguồn trong `data_source.fallback`.
- Lỗi của bước này **không** làm mất dự báo đã lưu và không đổi trạng thái của `sa run daily`.
- Chạy bù (`notify = False`) không gọi mạng.

## Cảnh báo mới

Mỗi tình huống một cảnh báo (ràng buộc `alerts_one_open`); chạy lại không sinh trùng; cả ba **tự đóng** khi tình huống hết.

| Loại | Chủ thể | Mở khi | Tự đóng khi |
|---|---|---|---|
| `quality_blocked` | mã | Dòng `analyze` mới nhất của mã là `blocked` | Dòng `analyze` mới nhất không còn `blocked` |
| `reconcile_failed` | mã | Kết quả đối chiếu mới nhất của mã là `FAIL` | Kết quả mới nhất là `PASS` |
| `source_fallback` | hệ thống | Phiên gần nhất chỉ có file thô từ nguồn không phải nguồn chính | Sang phiên mới mà nguồn chính phục hồi |

## Trạng thái `blocked`

Mã bị cổng chất lượng chặn (xem [data-model.md](../data-model.md), mục “Cổng chất lượng”):

- Không có dự báo mới. Dòng `pipeline_runs` của bước `analyze` có `status = blocked` và `message` nêu quy tắc, ngày và số liệu.
- `sa run daily` in lý do trong danh sách mã không có dự báo; báo cáo ngày hiện lý do ở mục “mã không có dự báo” (cả `vi` và `en`).
- Các mã khác vẫn chạy bình thường. Kết quả chung là `partial` (mã thoát 1), như mã bị bỏ qua vì dữ liệu cũ.
- `sa run loop` coi mã bị chặn là đã xong trong phiên, nên không chạy lại cả ngày và không sinh `pipeline_failed`.
- **Chưa có:** `sa analyze` chưa in lý do bị chặn ra màn hình hay `--json`; lý do chỉ có ở `pipeline_runs`, báo cáo ngày và cảnh báo. Cần sửa `cli/commands/analyze.py` (ngoài danh sách file của đợt này).

## Nguồn dự phòng

- `data_source.fallback` là danh sách nguồn thử theo thứ tự khi nguồn chính trả `failed`. Nguồn chính trả `not_published` thì **không** chuyển, vẫn chờ.
- Mỗi dòng `daily_bars` ghi đúng nguồn đã trả file (cột `source`). Đổi nguồn ghi `daily_bars_history.reason = 'source_switch'`.
- Nguồn dự phòng thiếu chỉ số hoặc giá điều chỉnh: phần thiếu được ghi vào `IngestReport.notes` và `message` của dòng `ingest`; không phải lỗi.
- `sa ingest --source ID` ép dùng đúng một nguồn, không chuyển dự phòng.
- `sa reprocess` không chọn `--source` thì dựng lại từ file của mọi nguồn đang bật, theo thứ tự thời điểm tải, mỗi file đọc bằng đúng nguồn của nó.

## Sự kiện doanh nghiệp từ nguồn ngoài

Thứ tự ưu tiên: **nhập tay, rồi nguồn ngoài, rồi suy ra**.

- Cùng `(mã, ngày, loại, số thứ tự)` mà khác số liệu: dùng bản nhập tay, báo xung đột nêu cả hai giá trị. Báo cáo điều chỉnh có mục “Xung đột nguồn” (chỉ hiện khi có).
- Sự kiện nguồn ngoài thay sự kiện suy ra cùng ngày.
- `actions_hash` tính cả sự kiện nguồn ngoài của mã. Không có nguồn ngoài thì mã băm không đổi so với trước.
- Adapter khai báo có sự kiện bằng phương thức `external_actions()` trả về một `CorporateActionSource`. Không nguồn nào khai báo thì `external = None` và hệ thống ghi chú “nguồn không có sự kiện”.
- **Giới hạn hiện tại:** `sa analyze` và `sa backtest` tính `actions_hash` chỉ từ file nhập tay. Khi một nguồn thật khai báo có sự kiện (lát E2), hai nơi này cần truyền thêm nguồn ngoài, nếu không mã băm của chúng sẽ lệch với bước `quality` và `adjust`.

## File JSON gộp của nguồn API

Mỗi lần gọi API (một mã, một khoảng ngày) được quy về một file JSON rồi lưu vào kho thô. Nội dung **xác định**: không có thời điểm tải, cùng dữ liệu thì cùng mã băm nên kho thô không lưu trùng. Thời điểm tải nằm ở `RawFile.fetched_at`.

```json
{
 "bars": [
  {"close": 70500.0, "date": "2024-06-03", "high": 71000.0, "low": 69500.0,
   "open": 70000.0, "volume": 1200000}
 ],
 "format": "stock-analysis-api-bars@1",
 "from": "2024-06-03",
 "symbol": "VNM",
 "to": "2024-06-07",
 "unit": {"price": "dong", "volume": "shares"}
}
```

- Giá đã quy về **đồng**, khối lượng về **cổ phiếu**; adapter tự đổi đơn vị của nguồn trước khi ghi.
- Khóa xếp theo thứ tự chữ cái; các dòng giá xếp theo ngày.
- Định dạng lạ, đơn vị sai, ngày ngoài `from`–`to`, ngày trùng hoặc thiếu cột giá thì đọc lỗi (`SourceDataError`) và **không** tạo `BarBatch`.

### Giới hạn gọi API

Dùng chung cho mọi nguồn API (`RateLimitedClient`): giới hạn `requests_per_minute`, thử lại tối đa `max_attempts` lần với lỗi tạm thời (hết giờ, lỗi mạng, 429, 5xx) và thời gian chờ tăng dần cộng nhiễu. 4xx khác không thử lại; 403 dừng ngay. `User-Agent` là `stock-analysis`. Log và thông báo lỗi không chứa địa chỉ đầy đủ hay tham số, nên không lộ khóa API.
