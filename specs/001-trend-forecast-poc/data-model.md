# Mô hình dữ liệu: PoC dự báo xu thế

**Spec**: [spec.md](./spec.md) | **Nghiên cứu**: [research.md](./research.md)

Tài liệu này nêu các bảng của Phase 1, quy tắc kiểm tra và vòng đời. Kiểu dữ liệu trong bộ nhớ (`DailyBar`, `Signal`, `Forecast`…) đã đặc tả ở [features.md](../../docs/features.md) mục F0.07; ở đây chỉ ghi phần bổ sung.

## Quy ước chung

- Giá tính bằng **đồng**. File CafeF dùng nghìn đồng nên adapter nhân 1.000. Chỉ số VNINDEX giữ nguyên đơn vị điểm.
- Ngày là ngày giao dịch tại Việt Nam. Thời điểm lưu kèm múi giờ `Asia/Ho_Chi_Minh`.
- Mọi `run_id` là UUID.

## Quan hệ chính

```text
raw_files ──< daily_bars ──< daily_bars_history
    └──────< source_adjusted_bars
corporate_actions + daily_bars ──> adjusted_bars
pipeline_runs ──< signals >──< forecasts
config_versions ──< forecasts, backtest_runs
experiments ──< backtest_runs
experiments ──< holdout_usage
```

## Dữ liệu giá

### `raw_files` – file gốc đã nhận

| Cột | Ghi chú |
|---|---|
| `file_id` (khóa) | `{source}:{dataset}:{16 ký tự đầu của sha256}`. Tính từ nội dung file, nên dựng lại cơ sở dữ liệu cho cùng giá trị |
| `source`, `dataset` | `csv_cafef`; `raw`, `adjusted` hoặc `index` |
| `file_date` | Ngày cuối ghi trên tên file |
| `sha256` | Duy nhất theo `(source, dataset, sha256)`: nạp lại cùng nội dung không tạo file mới |
| `path` | `{storage.raw_dir}/{source}/{yyyymmdd}/{16 ký tự đầu của sha256}_{tên file gốc}`, với `yyyymmdd` là `file_date`. Giữ nguyên dạng zip |
| `size_bytes`, `fetched_at` | `fetched_at` là lúc tải xong, hoặc lúc nạp tay |
| `origin` | `download` hoặc `manual` |

File trên đĩa không bao giờ bị ghi đè. Mã băm được kiểm tra mỗi lần đọc. Thông tin này cũng nằm trong file `.meta.json` cạnh file gốc, nên dựng lại được khi mất cơ sở dữ liệu.

### `instruments` – mã cổ phiếu

`symbol` (khóa), `exchange`, `name`, `sector`, `is_vn30`, `suspended_from`, `status` (`active`, `suspended`). Nạp từ `universe.symbols` trong cấu hình.

`status` là `suspended` khi `suspended_from` có giá trị. Mã chỉ bị bỏ qua với ngày phân tích ≥ `suspended_from`, nên backtest vẫn dùng được các ngày trước đó. Khi mã giao dịch lại thì xóa khóa này; các ngày đã ngừng vẫn bị bỏ qua vì không có giá.

### `daily_bars` – giá gốc

| Cột | Ghi chú |
|---|---|
| `symbol`, `date` (khóa) | |
| `open`, `high`, `low`, `close`, `volume` | Giữ đúng giá trị của nguồn, kể cả khi bốn mức giá không hợp lệ |
| `derived` | Đúng khi giá gốc được quy đổi từ giá điều chỉnh |
| `file_id` | File nguồn của dòng này. Phiên quy đổi trỏ tới file điều chỉnh sớm nhất có phiên đó |
| `ingested_at` | Bằng `raw_files.fetched_at`, để dựng lại cho kết quả giống hệt |

Khi nạp, mỗi mã là một transaction:

| Tình huống | Xử lý |
|---|---|
| Phiên chưa có | Thêm mới |
| Giá trị giống hệt | Không làm gì |
| Giá trị khác | Chép bản cũ vào `daily_bars_history`, lưu bản mới, cảnh báo |
| Bản cũ là giá quy đổi, file mới có giá thật | Thay thế và lưu lịch sử, không tính là nguồn sửa dữ liệu |
| File mới thiếu phiên đã lưu | Cảnh báo, không xóa |
| Phiên chưa tới giờ chốt dữ liệu | Không lưu. Xét theo `raw_files.fetched_at`, không theo giờ hiện tại, để dựng lại cho cùng kết quả |

### `daily_bars_history`

Các cột giá trị cũ của `daily_bars`, cộng `replaced_at`, `replaced_by_file_id` và `reason` (`source_revision`, `derived_replaced`, `derived_recomputed`).

### `source_adjusted_bars` – giá điều chỉnh của CafeF

Khóa `(symbol, date, source)`; bốn mức giá, `volume`, `file_id`. Luôn phản ánh file mới nhất. Chỉ dùng để so sánh và quy đổi, không đưa vào phân tích.

### `corporate_actions` – sự kiện doanh nghiệp

Khóa `(symbol, ex_date, type, seq)`; `ratio`, `amount`, `price`, `factor`, `source` (`manual` hoặc `csv_cafef`), `source_ref`, `verified`.

| Loại | Bắt buộc có |
|---|---|
| `cash_dividend` | `amount` > 0 |
| `stock_dividend`, `bonus_share`, `split` | `ratio` > 0 |
| `rights_issue` | `ratio` > 0 và `price` > 0 |
| `inferred` – sự kiện suy ra | `factor` > 0, do hệ thống tạo từ giá của CafeF. Người dùng không nhập loại này |

`ex_date` phải là ngày giao dịch. `verified` chỉ đúng khi sự kiện được nhập tay và có `source_ref` (công bố dùng để tra). `ratio` là số cổ phiếu nhận thêm trên mỗi cổ phiếu đang có, ví dụ chia tách 1 thành 2 có `ratio` = 1.

**Thiếu thông tin không làm dừng chương trình:**

| Tình huống | Xử lý |
|---|---|
| CafeF có điều chỉnh, người dùng chưa nhập | Tạo sự kiện `inferred`, ghi `Q_INFERRED_ACTION` |
| Mục nhập tay thiếu `ratio`, `amount` hoặc `price`, hoặc giá trị không hợp lệ | Cảnh báo, bỏ qua **mọi** mục nhập tay của mã trong ngày đó và dùng hệ số suy ra nếu có |
| Mục nhập tay thiếu `source_ref` | Vẫn dùng, `verified` = sai |
| Có mục nhập tay hợp lệ | Dùng mục nhập tay, không tạo `inferred` cho ngày đó |
| File sự kiện không có hoặc rỗng | Mọi sự kiện đều là `inferred` |

Cách suy ra hệ số và giới hạn của nó ở [research.md](./research.md) R6. Sự kiện `inferred` có `vol_factor` = 1, vì không biết số cổ phiếu có đổi hay không.

### `adjusted_bars` – giá tự điều chỉnh

Khóa `(symbol, date)`; `adj_factor`, `vol_factor`, bốn mức giá và khối lượng điều chỉnh. Tính bằng **mọi** sự kiện đến ngày dữ liệu mới nhất.

Bảng này chỉ dùng để so với CafeF và kiểm tra lại nhảy giá. Phân tích và backtest **không** đọc bảng này ([research.md](./research.md) R5):

- Phân tích tự điều chỉnh theo sự kiện đã biết tại ngày *t*.
- Nhãn của backtest dùng chuỗi giá điều chỉnh đến ngày cắt dữ liệu, nên sự kiện mới không làm đổi kết quả cũ.

### `adjustment_mismatches` – chỗ lệch so với CafeF

| Cột | Ghi chú |
|---|---|
| `symbol`, `change_date` | Ngày tỷ số giữa hai giá thay đổi |
| `kind` | `missing_day`, `price_mismatch`, hoặc `inferred` (ngày dùng hệ số suy ra, chưa xác minh) |
| `own_factor`, `source_factor`, `affected_sessions` | |
| `explanation` | Dòng `inferred` được điền tự động. Dòng khác do người dùng ghi trong `config/mismatch_notes.yaml`; để trống thì báo cáo ghi “chưa giải thích”, không chặn bước nào |

### `index_bars`

Khóa `(index_code, date)`; bốn mức giá, `volume`, `file_id`. Phase 1 chỉ có VNINDEX.

### `data_quality_issues`

`issue_id` (khóa), `run_id`, `symbol`, `date`, `rule`, `severity`, `value`, `message`. Danh sách quy tắc ở F3.02.

- `(run_id, symbol, date, rule)` là duy nhất. Ghi lại cùng một vấn đề trong một lần chạy thì giữ dòng đầu.
- `date` không được trống. Vấn đề của cả chuỗi giá (`Q_STALE`, `Q_INSUFFICIENT`) dùng ngày dữ liệu mới nhất của mã.
- Mỗi lần chạy có bộ vấn đề riêng theo `run_id`. Báo cáo chỉ đọc vấn đề của lần chạy đó, nên chạy lại không bị cộng dồn.
- `Q_DERIVED` và `Q_INFERRED_ACTION` do bước `quality` ghi.

Vi phạm về bốn mức giá được ghi mức `ERROR` nhưng **không** chặn phân tích ở Phase 1. Mã chỉ bị bỏ qua khi có một trong các lý do:

- Chưa đủ lịch sử.
- Đang tạm ngừng giao dịch.
- Không có giá tại ngày phân tích.
- Dữ liệu chưa kiểm tra: lần `quality` hoặc `adjust` `ok` gần nhất của mã cũ hơn lần nạp `ok` gần nhất (`ingest` hoặc `reprocess`), xét theo `pipeline_runs`.
- Sự kiện chưa cập nhật: `actions_hash` của lần `quality` hoặc `adjust` `ok` gần nhất khác giá trị tính từ cấu hình hiện tại. Ví dụ: vừa sửa `corporate_actions.yaml` mà chưa chạy lại `sa quality` và `sa adjust`.

Hai lý do cuối luôn kèm lệnh cần chạy.

## Phân tích và dự báo

### `signals`

Các trường ở F0.07 (c), cộng `signal_id` (khóa) và `run_id`. Chỉ thêm, không sửa, không xóa.

| Trường | Quy tắc |
|---|---|
| `direction` | −1, 0 hoặc 1 |
| `strength`, `confidence` | Từ 0 đến 1 |
| `probs` | Nếu có: không âm, tổng bằng 1 |
| `rationale` | Không rỗng khi `direction` khác 0 |

Tín hiệu có `strength` hoặc `confidence` bằng 0 là tín hiệu **rỗng**. Nó vẫn được lưu nhưng không ảnh hưởng kết quả tổng hợp.

### `forecasts`

Các trường ở F0.07 (d), cộng `forecast_id` (khóa), `input_hash` và `raw_files_until`. Chỉ thêm, không sửa, không xóa. Quan hệ với tín hiệu nằm trong bảng `forecast_signals` (`forecast_id`, `signal_id`).

| Trường | Giá trị ở Phase 1 |
|---|---|
| `p_up`, `p_side`, `p_down` | Tổng bằng 1. Hiển thị là “điểm tin cậy”, không gọi là “xác suất” |
| `label` | Lớp có điểm cao nhất. Bằng điểm thì là `SIDEWAYS` và `uncertain` = đúng |
| `confidence` | Bằng điểm của lớp cao nhất. Khi `uncertain` đúng thì lấy số nhỏ hơn giữa điểm đó và `aggregator.p_min` |
| `calibrated` | Sai ở Phase 1. Từ US6: đúng khi xác suất đã qua bộ hiệu chỉnh của trạng thái học; chỉ khi đó mới gọi là “xác suất” |
| `safe_mode` | Sai ở Phase 1. Từ US6: đúng khi dự báo được tạo trong safe mode; khi đó `uncertain` cũng đúng |
| `role` | Luôn là `champion` |
| `learned_state_version` | Trống ở Phase 1. Từ US6: mã trạng thái học đã dùng; trống khi dùng trọng số khởi tạo |
| `data_cutoff` | Ngày mới nhất thực có trong dữ liệu đầu vào |
| `live_eligible` | Tính khi lưu, xem bên dưới |
| `input_hash` | Bắt buộc. Mã băm dữ liệu đầu vào, xem “Dấu vân tay dữ liệu” |
| `raw_files_until` | Bắt buộc. `raw_files.fetched_at` lớn nhất tại lúc phân tích. Mọi file có `fetched_at` ≤ mốc này là nguồn của dự báo |

Ba trường `calibrated`, `safe_mode`, `learned_state_version` và năm loại cảnh báo của US6 (`refit_rejected`, `approval_overdue`, `data_revised`, `drift`, `safe_mode`) được mở bằng migration `0011`; xem [data-model.md của spec 002](../002-daily-evaluation-dashboard/data-model.md#tự-học-và-giám-sát-us6).

**Dự báo thật:** `live_eligible` đúng khi cả hai điều kiện cùng đạt:

1. `created_at` trước giờ mở cửa phiên kế tiếp của `as_of_date`.
2. `data_cutoff` ≤ `as_of_date`.

View `scoring_forecasts` trả về, với mỗi `(symbol, as_of_date, horizon, model_spec_version, role)`, dự báo thật có `created_at` sớm nhất.

Dự báo của backtest **không** lưu ở bảng này. Chúng nằm trong file Parquet của lần backtest.

### Dấu vân tay dữ liệu

SHA-256 trên JSON đã sắp thứ tự, gồm mọi dữ liệu mà phép tính được đọc:

- Giá gốc từ `analysis.history_start`: mã, ngày, bốn mức giá, khối lượng, `derived`.
- Sự kiện doanh nghiệp đã dùng: ngày, loại, `seq`, `ratio`, `amount`, `price`, `factor`.
- VNINDEX trong cùng khoảng.

`forecasts.input_hash` tính cho một mã, với dữ liệu đến `as_of_date`. `backtest_runs.data_hash` tính cho mọi mã, sau khi cắt tại ngày cuối của cửa sổ cuối cùng được chạy.

Mã băm không gồm `file_id` và `ingested_at`, nên dựng lại cơ sở dữ liệu cho cùng mã băm.

### `config_versions`

`config_version` (khóa), `model_spec_version`, `snapshot` (JSON đã bỏ bí mật), `first_seen_at`. `snapshot` gồm cả nội dung file lịch và file sự kiện nhập tay tại lúc chạy. Cách tính hai phiên bản ở [contracts/config.md](./contracts/config.md).

## Thí nghiệm và backtest

### `experiments`

| Cột | Ghi chú |
|---|---|
| `experiment_id` (khóa), `registered_at` | |
| `hypothesis`, `spec_diff`, `success_criteria`, `data_region` | Khóa lại sau backtest đầu tiên của thí nghiệm |
| `registered_thresholds` | Bản chụp các khóa ở mục “Ngưỡng phải đăng ký” của [contracts/config.md](./contracts/config.md), `backtest.seed`, và quy tắc chuyển phase. Không sửa được sau khi đăng ký |
| `status`, `result`, `decision` | |

`data_region` là danh sách `window_id`, chỉ gồm cửa sổ không khóa. Người dùng không nhập thì hệ thống tự điền các cửa sổ đang không khóa lúc đăng ký.

Backtest của thí nghiệm có tên mặc định chạy đúng danh sách này. Nhờ vậy, mở thêm một cửa sổ khóa không làm đổi phạm vi đã đăng ký. `exploration` để trống, nghĩa là mọi cửa sổ không khóa tại lúc chạy.

Thí nghiệm `exploration` có sẵn.

**Số biến thể** là số `model_spec_version` khác nhau đã chạy, nên đổi tham số hay đổi logic đều được đếm, còn đổi mức nhật ký thì không. Có hai số, đều đếm thẳng từ `backtest_runs`:

- `n_variants`: trong thí nghiệm này.
- `n_variants_total`: trong toàn dự án. Khối cảnh báo nêu cả số này, để việc chia nhỏ thành nhiều thí nghiệm không giấu được số lần đã thử.

```text
registered ──(backtest đầu tiên có kết quả)──> locked ──(đóng)──> closed
                                                   accepted | rejected | inconclusive
```

### `backtest_runs`

`run_id` (khóa), `experiment_id`, `config_version`, `model_spec_version`, `code_version`, `seed`, `data_hash`, `raw_files_until`, `period`, `windows`, `status` (`ok`, `partial`, `failed`), `result_hash`, `metrics` (JSON), `artifacts_path`, `created_at`.

### Cửa sổ kiểm tra

Cửa sổ được **tính từ cấu hình**, không lưu thành bảng: `window_id` (ví dụ `2025H1`), `start`, `end`, `actual_sessions`, `status`. `status` suy ra như sau:

| `status` | Điều kiện |
|---|---|
| `reusable` | Bắt đầu trước `locked_from` |
| `locked` | Bắt đầu từ `locked_from` trở đi và chưa có trong `holdout_usage` |
| `consumed` | Có trong `holdout_usage`; từ đó được dùng lại như `reusable` |

### `holdout_usage`

`usage_id` (khóa), `window_id` (duy nhất), `experiment_id`, `run_id`, `config_version`, `opened_at`.

Dòng này được ghi **trước khi** đọc dữ liệu của cửa sổ. Nếu backtest bị ngắt giữa chừng, cửa sổ vẫn tính là đã mở.

## Vận hành

### `pipeline_runs`

Khóa `(run_id, step, symbol)`; `target_session`, `trigger` (`manual`, `auto`), `status`, `started_at`, `finished_at`, `message`, `actions_hash`. Bước không theo mã dùng `symbol` = `*`.

`actions_hash` chỉ có ở bước `quality` và `adjust`. Đó là SHA-256 của các đầu vào quyết định danh sách sự kiện của mã:

- Các mục nhập tay của mã, đúng như đọc từ file, đã sắp thứ tự.
- Mọi khóa trong `corporate_actions` của cấu hình, trừ `file`.
- Phiên bản của cách điều chỉnh giá (`adjustment@…`).

| `status` | Ý nghĩa |
|---|---|
| `ok` | Xong |
| `skipped` | Bỏ qua có lý do, ví dụ mã chưa đủ dữ liệu |
| `waiting` | Nguồn chưa có dữ liệu, sẽ thử lại |
| `failed` | Lỗi, có lý do |

Trạng thái của một **phiên** không lưu riêng mà được suy ra khi xem:

```text
đang chờ ──> đủ dự báo thật
   ├───────> thiếu một phần (có lý do từng dự báo)
   └───────> thất bại hoặc bị lỡ (quá giờ mở cửa phiên kế tiếp)
```

**Khi nào một phiên đã xong.** Một phiên xong khi **mỗi mã** đạt một trong hai điều kiện:

1. Có dự báo thật cho mọi khung, cùng `model_spec_version` của cấu hình.
2. Bị bỏ qua vì lý do không đổi trong phiên đó: đang tạm ngừng, hoặc chưa đủ lịch sử.

Mã thiếu giá hoặc gặp lỗi thì chưa xong. Lần gọi sau chỉ phân tích lại các mã chưa xong, nên không tạo dự báo lặp cho mã đã xong.

- `sa run auto` xét theo `model_spec_version` của cấu hình hiện tại. Dự báo tạo bằng `--analyzers` có phiên bản khác nên không được tính.
- `sa health` xét theo phiên bản của lần `sa run` gần nhất cho phiên đó, tra từ dòng có `step` = `daily`. Không có lần nào thì dùng phiên bản hiện tại.

Phiên không có dòng nào, ví dụ khi máy tắt cả ngày, vẫn được liệt kê là “bị lỡ: không có lần chạy nào”. Mốc bắt đầu tính là `schedule.active_from` trong cấu hình. Nếu để trống thì là ngày chạy `sa schedule install` lần đầu, lấy từ dòng `schedule_install` trong bảng này.
