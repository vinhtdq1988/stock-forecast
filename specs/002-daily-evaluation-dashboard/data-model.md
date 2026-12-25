# Mô hình dữ liệu: chấm điểm hằng ngày (đợt US1) và cảnh báo (đợt US2)

Hai migration:

| Migration | Phiên bản schema | Nội dung |
|---|---|---|
| `0006_outcomes.sql` | 6 | Đợt US1: ba bảng kết quả chấm, chỉ thêm, không sửa, không xóa; hai view đọc từ chúng |
| `0007_alerts.sql` | 7 | Đợt US2: bảng `alerts` (**được sửa**), xem mục cuối file |

Bảng `forecasts` và `signals` của spec 001 giữ nguyên.

## Bảng

### `forecast_outcomes` — kết quả của một dự báo

| Cột | Ý nghĩa |
|---|---|
| `outcome_id` | Khóa chính (UUID) |
| `forecast_id` | Dự báo được chấm |
| `status` | `ok`, `unevaluable` hoặc `suspect` (xem “Trạng thái”) |
| `reason` | Lý do khi `status` khác `ok` |
| `target_date` | Phiên thứ N sau ngày dự báo, N = `horizon_sessions` của khung |
| `period_return` | `adj_close[target] / adj_close[t] - 1`, giá điều chỉnh theo cùng một bộ sự kiện |
| `thr` | Ngưỡng nhãn đã lưu cùng dự báo (không đọc lại từ cấu hình) |
| `actual` | Nhãn thực `UP`, `SIDEWAYS`, `DOWN` |
| `hit` | 1 nếu nhãn dự báo trùng `actual` |
| `directional_hit` | Đúng hướng; `NULL` khi dự báo là `SIDEWAYS` |
| `brier` | Tổng bình phương sai số ba lớp |
| `supersedes` | `outcome_id` của dòng bị thay thế; `NULL` nếu là dòng gốc |
| `data_snapshot` | JSON: giá và hệ số điều chỉnh đã dùng, `data_fingerprint`, `events` |
| `run_id`, `code_version`, `code_dirty`, `evaluated_at` | Truy ngược lần chạy và code |

### `signal_outcomes` — kết quả từng phương pháp

Khóa `(outcome_id, signal_id)`. Gồm `analyzer_id`, `direction` (-1, 0, 1), `hit`, `directional_hit`, `brier`, `informative` (phương pháp có chọn hướng hay không).

### `baseline_outcomes` — kết quả từng baseline

Khóa `(outcome_id, baseline)`. Năm baseline: `random`, `majority`, `persistence`, `buy_hold`, `climatology`.

- `p_up`, `p_side`, `p_down` cộng lại bằng 1. Với `climatology`, đây là tần suất từng lớp trong dữ liệu huấn luyện. Với `random`, đây là tỉ lệ chia đều của lần bốc ngẫu nhiên.
- `hit` và `directional_hit` là số thực trong 0..1, vì `random` ghi xác suất đoán trúng kỳ vọng.
- Baseline chỉ dùng dữ liệu đến ngày dự báo (FR-005). Cấu hình nhãn lấy từ snapshot cấu hình của dự báo.

## View

| View | Nội dung |
|---|---|
| `current_outcomes` | Dòng chưa bị thay thế (không có dòng nào có `supersedes` trỏ tới) |
| `scoring_outcomes` | Dòng `current_outcomes` có `status = 'ok'` của dự báo thật đầu tiên mỗi khóa (qua view `scoring_forecasts`). Đây là thống kê chính. |

## Trạng thái

| Trạng thái | Khi nào | Vào thống kê chính |
|---|---|---|
| `ok` | Đủ dữ liệu, giá nhất quán | Có |
| `unevaluable` | Mã tạm ngừng, thiếu `thr`, thiếu giá ngày đích trong khi đã có giá sau đó, hoặc quá ít nhãn huấn luyện để tính baseline | Không |
| `suspect` | Giá gốc ngày dự báo lệch `ref_close` quá `evaluation.revision_tolerance`; có `Q_PRICE_JUMP` trong `(t, target]`; hoặc có `price_mismatch` trong khoảng đó | Không |

Chưa đáo hạn, hoặc chưa có giá từ ngày đích trở đi: **chờ dữ liệu**. Không ghi dòng nào, lần sau chấm tiếp.

## Chạy lại không sinh dòng trùng

Ràng buộc nằm ở database, không chỉ ở code:

| Cơ chế | Tác dụng |
|---|---|
| Unique index `forecast_outcomes_one_root` | Mỗi dự báo có đúng một dòng gốc |
| Unique index `forecast_outcomes_one_successor` | Mỗi dòng bị thay thế tối đa một lần |
| Trigger chặn `UPDATE` và `DELETE` | Dòng đã ghi không đổi |
| Trigger `BEFORE INSERT` | Chặn ghi đè cùng khóa (kể cả `INSERT OR REPLACE`), dòng gốc thứ hai, người kế nhiệm thứ hai, và dòng thay thế khác dự báo |

Chấm lại (`sa evaluate --rescore`) chỉ ghi dòng mới, có `supersedes`, khi kết quả thật sự đổi (trạng thái, nhãn, ngưỡng, lợi suất, Brier hoặc `data_fingerprint`). Nếu không đổi thì không ghi gì.

## Cấu hình

| Khóa | Mặc định | Ý nghĩa |
|---|---|---|
| `evaluation.revision_tolerance` | `0.005` (0,5%) | Độ lệch tối đa giữa giá gốc hiện tại và `ref_close` lúc dự báo trước khi coi là `suspect` |

Khóa có giá trị mặc định trong schema (`EvaluationConfig`), nên `config/default.yaml` chưa cần chứa nó. Xem “Ghi chú” trong `tasks.md` (T016).

## Ghi chú

- Ngày dữ liệu mới nhất có thể sớm hơn ngày lịch hiện tại vì ngày lễ (ví dụ 30/04/2020 nghỉ, nên ngày cuối là 29/04/2020).
- Chấm điểm dùng giá điều chỉnh tại ngày đích (`adjust_series(as_of=target)`), cùng bộ sự kiện cho cả hai mức giá. Cổ tức hay chia tách trong khoảng chờ không làm nhãn thành “giảm”.

---

# Đợt US2: cảnh báo vận hành

## Bảng `alerts`

Khác `forecasts` và `forecast_outcomes`, bảng này **được sửa**: phát hiện lại cùng điều kiện thì cập nhật, hết điều kiện thì đóng. Nó chỉ chứa thông tin vận hành, không dùng để tính thống kê. Sự kiện gốc vẫn nằm ở `pipeline_runs` (chỉ thêm).

| Cột | Ý nghĩa |
|---|---|
| `alert_id` | Khóa chính, tự tăng |
| `kind` | Một trong 5 loại ở bảng quy tắc dưới đây (có `CHECK`) |
| `subject` | Đối tượng: một phiên (`2026-12-18`), `<phiên>:<bước>`, `data`, `disk` hoặc `backup` |
| `message` | Nội dung cho người đọc |
| `first_seen_at`, `last_seen_at` | Lần đầu và lần cuối thấy điều kiện |
| `occurrences` | Số lần phát hiện (mỗi lần `monitor` thấy lại thì cộng 1) |
| `status` | `open` hoặc `resolved` |
| `resolved_at`, `resolution` | Thời điểm đóng; `auto` (hết điều kiện) hoặc `ack` (người dùng xác nhận). Cả hai `NULL` khi còn mở, và chỉ khi còn mở (`CHECK`) |

### Gom trùng bằng ràng buộc dữ liệu

Index duy nhất `alerts_one_open` trên `(kind, subject)` **chỉ cho dòng `status = 'open'`**. Phát hiện lại cùng điều kiện là `INSERT ... ON CONFLICT DO UPDATE`: cập nhật `last_seen_at`, `message` và `occurrences`, không sinh dòng mới. Sau khi đóng, cùng `(kind, subject)` xuất hiện lại thì sinh dòng mới, vì dòng cũ không còn nằm trong index.

## Quy tắc cảnh báo của bước `monitor`

`monitor` chạy mỗi chu kỳ của `sa run loop`, mỗi lần `run_daily` cho phiên gần nhất, và khi gọi `sa alerts check`.

| `kind` | Điều kiện | `subject` | Đóng khi |
|---|---|---|---|
| `pipeline_missed` | `build_health` báo phiên `missed` (quá hạn mà không có lần chạy nào) | `<phiên>` | **Chỉ** bằng `sa alerts ack`, vì phiên lỡ không tự lành |
| `pipeline_failed` | Phiên chưa đủ dự báo thật nhưng có lần chạy; hoặc dòng bước phụ (`evaluate`, `monitor`, `learn`, `report`) của phiên gần nhất ở trạng thái `failed` | `<phiên>` hoặc `<phiên>:<bước>` | Có dòng `ok` mới hơn cho cùng phiên hoặc bước |
| `data_stale` | Ngày dữ liệu mới nhất cách phiên đích hơn `monitoring.data_stale_sessions` phiên (mặc định 1) | `data` | Hết cách |
| `disk_high` | Đĩa chứa `data/` đã dùng quá `monitoring.disk_percent_max` (mặc định 80%); đúng 80% chưa báo | `disk` | Xuống dưới ngưỡng |
| `backup_failed` | Dòng `backup` gần nhất `failed`, hoặc không có dòng `ok` nào trong `backup.max_age_hours` giờ (chỉ khi `backup.enabled`) | `backup` | Có dòng `backup` `ok` mới hơn |

Dòng `pipeline_runs` của bước `monitor` cố ý **không có `target_session`**. Nếu có, lần `monitor` đầu tiên làm phiên đang bị lỡ trông như “đã có lần chạy”, và cảnh báo `pipeline_missed` mất.

## Bước phụ trong `pipeline_runs`

Từ đợt này, mỗi bước phụ (`evaluate`, `monitor`, `learn`, `report`) ghi một dòng `pipeline_runs`, `ok` hoặc `failed`. Bước nào chưa có nội dung (`learn`, `report`) thì **không ghi dòng `ok` giả**. Dòng sao lưu có `step = 'backup'`; dòng đầu tiên của `sa run loop` trên Linux có `step = 'schedule_install'` (mốc bắt đầu đếm phiên lỡ của `sa health`, xem `pipeline/install_marker.py`).

## Cấu hình

Đều có mặc định trong schema, nên file cấu hình cũ vẫn hợp lệ. `config_version` đổi, `model_spec_version` không đổi.

| Khóa | Mặc định | Ý nghĩa |
|---|---|---|
| `monitoring.disk_percent_max` | `80` | Ngưỡng đĩa đầy, trong `(0, 100]` |
| `monitoring.data_stale_sessions` | `1` | Số phiên dữ liệu được phép cũ |
| `backup.enabled` | `false` | Bật sao lưu tự động trong `sa run loop` |
| `backup.every_hours` | `24` | Khoảng cách giữa hai lần sao lưu tự động |
| `backup.max_age_hours` | `36` | Quá ngần này giờ chưa có bản `ok` thì cảnh báo; không nhỏ hơn `every_hours` |
| `backup.keep_daily`, `keep_weekly`, `keep_monthly` | `7`, `4`, `6` | Chính sách giữ bản (mỗi giá trị ≥ 1) |

Địa chỉ kho và mật khẩu kho **không** nằm trong cấu hình (schema từ chối khóa như vậy); chúng chỉ nằm ở biến môi trường `RESTIC_REPOSITORY`, `RESTIC_PASSWORD`.

---

# Đợt US3: giải thích, bảng điểm và dashboard

## Bảng `forecast_explanations`

Giải thích bằng câu văn của một dự báo, lưu **bất biến** cùng dự báo (FR-012). Sửa mẫu câu về sau không đổi bản đã lưu.

| Cột | Ý nghĩa |
|---|---|
| `forecast_id`, `lang` | Khóa chính. `lang` là `vi` hoặc `en`; mỗi dự báo có một dòng cho mỗi ngôn ngữ |
| `text` | Câu giải thích, không rỗng |
| `template_version` | Phiên bản mẫu câu đã dùng |
| `backfilled` | `1` khi dự báo có từ trước và được bù muộn |
| `created_at` | Chỉ để truy vết, không dùng để tính |

Trigger chặn sửa, xóa và ghi đè (kể cả `INSERT OR REPLACE`), cùng kiểu với bảng `forecasts`.

## Bảng `scorecard_snapshots`

Bảng điểm chụp mỗi ngày cho từng `model_spec_version`. Khác `forecasts`, đây là **dữ liệu dẫn xuất**: tính lại được từ dự báo và kết quả vốn bất biến.

| Cột | Ý nghĩa |
|---|---|
| `data_day`, `model_spec_version` | Duy nhất theo cặp: mỗi ngày mỗi model spec một dòng |
| `backtest_run_id` | Backtest dùng để dựng dải kỳ vọng; trống khi chưa có |
| `outcomes_digest` | Dấu vân tay của các kết quả đầu vào. Cùng digest thì không ghi lại; khác digest thì thay dòng của ngày đó |
| `payload` | JSON, khung ở [contracts/dashboard.md](./contracts/dashboard.md) |
| `run_id`, `code_version`, `created_at` | Truy vết |

## Quy tắc của bảng điểm

| Quy tắc | Giá trị |
|---|---|
| Cửa sổ | Lũy kế (`all`) và các cửa sổ `monitoring.scorecard_windows` (mặc định 60, 120, 250 phiên có kết quả) |
| Đủ mẫu | Mẫu hiệu dụng ≥ `monitoring.min_effective_samples` (mặc định 30). Ngược lại `status = insufficient` |
| Lý do chưa đủ | `window_not_full` (chưa đủ phiên cho cửa sổ) hoặc `low_effective_samples` |
| Dải kỳ vọng | Hai phân vị `monitoring.scorecard_band` (mặc định 0,05–0,95) của backtest. Không có backtest hoặc backtest ngắn hơn cửa sổ thì không có dải |
| Nhãn tốt/xấu | Chỉ ô đủ mẫu **và** có dải. Ô chưa đủ mẫu vẫn hiện giá trị và khoảng tin cậy nhưng `quality = none` |

## Cấu hình mới của đợt này

Đều có mặc định trong schema nên file cấu hình cũ vẫn hợp lệ. `config_version` đổi, `model_spec_version` không đổi.

| Khóa | Mặc định | Ý nghĩa |
|---|---|---|
| `monitoring.scorecard_windows` | `[60, 120, 250]` | Các cửa sổ của bảng điểm |
| `monitoring.scorecard_band` | `[0.05, 0.95]` | Hai phân vị của dải kỳ vọng |
| `monitoring.min_effective_samples` | `30` | Dưới mức này ghi “chưa đủ mẫu” |
| `explanation.max_same_direction` | `3` | Số lý do cùng hướng với nhãn |
| `explanation.max_opposing` | `2` | Số lý do ngược hướng |
| `delivery.dashboard.session_hours` | `12` | Hạn của phiên đăng nhập |
| `delivery.dashboard.cookie_secure` | `true` | Cờ `Secure` của cookie phiên |
| `delivery.dashboard.login_max_attempts` | `5` | Số lần đăng nhập sai tối đa trong một cửa sổ |
| `delivery.dashboard.login_window_minutes` | `10` | Độ dài cửa sổ đếm lần sai |
| `delivery.dashboard.page_size` | `50` | Số dòng mỗi trang của API |

Mật khẩu, bản băm, khóa ký phiên và khóa API **không** nằm trong cấu hình (schema từ chối khóa như vậy). Chúng chỉ nằm ở biến môi trường của máy chủ.

## Kho mở chỉ đọc

`SqliteRepository(path, read_only=True)` mở file với `PRAGMA query_only = ON`. Kho chỉ đọc không chạy migration, không tạo file mới và báo lỗi rõ khi cơ sở dữ liệu thiếu hoặc sai phiên bản. Dashboard luôn mở kho theo cách này.

---

# Đợt US4: nguồn dữ liệu thứ hai

Migration `0009_sources.sql` đưa schema lên **phiên bản 9**. Tất cả trong một transaction; dòng cũ giữ nguyên.

## Thay đổi bảng

SQLite không sửa được ràng buộc `CHECK` tại chỗ, nên ba bảng dưới đây được dựng lại: tạo bảng mới, chép dữ liệu, xóa bảng cũ, đổi tên, tạo lại mọi index (gồm `alerts_one_open` và `daily_bars_history_by_symbol`).

| Bảng | Giá trị mới | Dùng để |
|---|---|---|
| `pipeline_runs` | `status = 'blocked'` | Mã bị cổng chất lượng chặn ở bước `analyze` (lý do nằm ở `message`) |
| `alerts` | `kind` thêm `quality_blocked`, `source_fallback`, `reconcile_failed` | Ba cảnh báo mới của giám sát |
| `daily_bars_history` | `reason = 'source_switch'` | Dòng giá cũ bị thay vì **đổi nguồn** (khác `source_revision`: cùng nguồn sửa giá) |

### Bảng mới `reconciliation_results`

Mỗi lần `sa reconcile` hoặc bước phụ `reconcile` ghi một dòng cho mỗi cặp `(mã, nguồn A, nguồn B)`. Bảng chỉ thêm: trigger chặn `UPDATE` và `DELETE`.

| Cột | Ý nghĩa |
|---|---|
| `run_id`, `symbol`, `source_a`, `source_b` | Khóa chính. Ghi trùng bị từ chối |
| `date_from`, `date_to` | Khoảng ngày đã so |
| `sessions`, `compared` | Số phiên trong khoảng; số ngày có ở cả hai nguồn |
| `only_a`, `only_b` | Số ngày chỉ có ở một nguồn (tách riêng với “lệch giá”) |
| `close_mismatch`, `volume_mismatch` | Số ngày lệch giá đóng cửa gốc; số ngày lệch khối lượng |
| `missing_rate`, `mismatch_rate` | Tỷ lệ thiếu ngày; tỷ lệ lệch (giá hoặc khối lượng) |
| `verdict` | `PASS`, `FAIL` hoặc `NO_DATA` |
| `median_ratio` | Trung vị của `close_a / close_b`, để lộ lệch đơn vị (ví dụ gấp 1000 lần). Rỗng khi không có ngày chung |
| `worst` | JSON: tối đa 20 dòng lệch lớn nhất |
| `thresholds` | JSON: ngưỡng đã dùng lúc so, để đọc lại đúng kết luận về sau |

Đối chiếu chỉ so **giá gốc và khối lượng gốc** (không so giá điều chỉnh), vì mỗi nguồn có thể điều chỉnh theo quy ước riêng.

## Cổng chất lượng (`quality.gate`)

Chạy ở bước `analyze`, **sau** `freshness`, bằng hàm thuần `gate_reasons` từ các vấn đề dữ liệu đã lưu:

- Chỉ xét `lookback_sessions` (20) phiên cuối tính đến ngày phân tích; vấn đề có ngày sau ngày phân tích bị bỏ qua.
- Chặn khi số vấn đề mức `ERROR` vượt `max_error_issues` (0), hoặc tỷ lệ phiên thiếu (`Q_MISSING_DAY`) vượt `max_missing_rate` (0,10). Đúng ngưỡng thì qua.
- Mã bị chặn không có dự báo; dòng `analyze` là `blocked` kèm lý do. Các mã khác chạy bình thường.
- `quality.gate.enabled = false` thì cổng không chạy.
- **Cổng không áp cho backtest.** Backtest chạy trên lịch sử và đã có kiểm tra độ mới. Áp cổng theo từng ngày lịch sử cần dữ liệu chất lượng tại đúng thời điểm đó, mà hiện không có. Dùng chất lượng hiện tại cho cả quá khứ là nhìn trước tương lai (nguyên tắc I). Vì vậy điều kiện của dự báo hằng ngày và của backtest khác nhau; đừng dùng cổng để diễn giải kết quả backtest.

## Cấu hình mới

| Khóa | Mặc định | Nghĩa |
|---|---|---|
| `quality.gate.enabled` | `true` | Bật cổng |
| `quality.gate.lookback_sessions` | `20` | Số phiên cuối được xét |
| `quality.gate.max_error_issues` | `0` | Số vấn đề `ERROR` tối đa |
| `quality.gate.max_missing_rate` | `0.10` | Tỷ lệ phiên thiếu tối đa |
| `data_source.refetch_sessions` | `5` | Số phiên gần nhất luôn lấy lại từ nguồn API |
| `reconcile.enabled` | `true` | Bật bước phụ `reconcile` (chỉ chạy khi có nguồn dự phòng) |
| `reconcile.window_sessions` | `20` | Số phiên cuối được so |
| `reconcile.close_rel_tol` | `0.005` | Sai lệch tương đối tối đa của giá đóng cửa |
| `reconcile.volume_rel_tol` | `0.05` | Sai lệch tương đối tối đa của khối lượng |
| `reconcile.max_mismatch_rate` | `0.02` | Tỷ lệ lệch tối đa để `PASS` |
| `reconcile.max_missing_rate` | `0.05` | Tỷ lệ thiếu ngày tối đa để `PASS` |

Giới hạn gọi API dùng chung (`requests_per_minute` = 30, `timeout_seconds` = 15, `max_attempts` = 3, `backoff_base_seconds` = 1) là mặc định của lớp `ApiClientConfig`. Mỗi nguồn API có mục cấu hình riêng kế thừa lớp này. Khóa API **không** nằm trong cấu hình, chỉ ở biến môi trường `SA_DATA_SOURCE__<ID>__API_KEY`.

`config_version` đổi, `model_spec_version` **không đổi**: các mục trên nằm ngoài phần tính `model_spec_version`.

---

## Đo phương pháp (US5)

### Cột mới `experiments.registered_spec` (migration `0010`)

`model_spec_version` của cấu trúc đăng ký cùng thí nghiệm. Cho phép rỗng (thí nghiệm cũ); trigger không cho sửa.

### File `signals.parquet` (trong thư mục lần chạy)

Chỉ có khi chạy `--ablation` hoặc `sa sensitivity`. Mỗi dòng là tín hiệu của một phương pháp tại (mã, ngày, khung): `symbol`, `horizon`, `as_of_date`, `analyzer_id`, `direction`, `strength`, `confidence`, `p_up`, `p_side`, `p_down`, `tags` (mã sự kiện, ngăn bằng dấu phẩy), `fwd_return` (chỉ để chấm điểm).

### Khóa mới của `metrics.json`

Nằm ngoài phần tính `result_hash`.

| Khóa | Nội dung |
|---|---|
| `variant_specs` | Các `model_spec_version` đã đo; dùng để đếm biến thể |
| `ablation` | Theo khung: `full`, `solo`, `drop`, `negative`, `clearly_negative`, `correlation`; chung: `m`, `alpha`, `skipped` |
| `pattern_stats` | Theo khung và mã mô hình; chỉ có khi đo `patterns` |
| `sensitivity` | `analyzer`, `metric`, `grid`, `in_sample`, `out_of_sample`; theo khung: `points`, `best`, `stable_share`, `warnings` |

---

## Tự học và giám sát (US6)

Migration `0011_learning.sql` đưa schema lên **phiên bản 11**. Ba cột của `forecasts` (`calibrated`, `safe_mode`, `learned_state_version`) được mở để nhận giá trị thật; dòng cũ giữ nguyên. Bảng `alerts` được dựng lại để nhận năm loại mới.

### Năm bảng mới

Mọi bảng chỉ thêm: trigger chặn sửa và xóa.

| Bảng | Mỗi dòng là | Cột chính |
|---|---|---|
| `learned_states` | Một trạng thái học, bất biến | `state_id`, `model_spec_version`, `parent_id`, `cutoff` (mốc `T`), `params`, `guards`, `data_fingerprint`, `n_samples`, `run_id`, `code_version` |
| `learned_state_events` | Một sự kiện của trạng thái học | `state_id`, `kind`, `actor`, `at`, `note` |
| `drift_references` | Một lần `sa monitor calibrate` | `model_spec_version`, `date_from`, `date_to`, `payload` (khoảng chia, tỷ lệ tham chiếu, ngưỡng) |
| `monitor_events` | Một số đo hoặc sự kiện của phiên | `kind` (`measure`, `data_revised`, `drift_anomaly`, `learn_checked`), `key`, `session`, `payload` |
| `safe_mode_events` | Một lần bật hoặc thoát safe mode | `kind` (`enter`, `exit`), `actor`, `reason`, `effective_from`, `keys` (các sự kiện đã xem xét) |

### Vòng đời trạng thái học

```
created ──► pending ──► active ──► superseded
               │           ▲            │
               │           └─ restored ─┘
               ├──► rejected     (rào chắn hoặc người dùng)
               └──► superseded   (có bản chờ mới hơn)
```

Tình trạng hiện tại không được lưu thành cột mà suy ra từ sự kiện mới nhất. Nhờ vậy biết được bản nào có hiệu lực ở một thời điểm cũ. Quy tắc đầy đủ ở [contracts/learning.md](./contracts/learning.md).

### Khóa `learning` của `metrics.json`

Chỉ có khi `learning.enabled: true`. Nằm ngoài phần tính `result_hash`.

| Khóa | Nội dung |
|---|---|
| `horizons` | Theo khung: `n_days`, `n_effective`, `brier_equal`, `brier_learned_raw`, `brier_learned`, `gain`, `gain_weights`, `ece_before`, `ece_after` |
| `steps` | Mỗi mốc học: `cutoff`, `outcome`, `applied`, `detail`, `state_id`, `weights` |

### Cấu hình mới

Mục `learning`, `monitoring.drift`, `monitoring.safe_mode`: xem [contracts/config.md](../001-trend-forecast-poc/contracts/config.md). `learning.enabled` mặc định `false`, khi đó `model_spec_version` không đổi. Bật lên thì `model_spec_version` đổi một lần.
