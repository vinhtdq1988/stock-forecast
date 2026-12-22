# Kế hoạch: Chấm điểm hằng ngày, dashboard và mở rộng kiểm định (Phase 2) — đợt US3

**Spec**: [spec.md](spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md) (F6.05, F8.01 phần trợ giúp tiếng Anh, F8.02, F8.03, F8.05, F11.01) · **Constitution**: [constitution.md](../../.specify/memory/constitution.md)

## Ghi chú về phạm vi và spec

**Phạm vi plan này: chỉ User Story 3 (US3) — xem kết quả mỗi ngày trên dashboard.** US1 và US2 đã xong. Plan của US2 nằm trong lịch sử git: `git show d9d6511:specs/002-daily-evaluation-dashboard/plan.md`. US4–US6 lập plan riêng, theo thứ tự US4 → US6.

**Spec không mâu thuẫn với constitution, `requirements.md` hay `features.md` ở mức chặn việc lập plan.** Có 9 chỗ chưa rõ hoặc phụ thuộc môi trường và đợt sau. Plan chọn cách xử lý dưới đây. Chủ dự án đổi ý thì sửa plan, không cần sửa spec.

| # | Chỗ chưa rõ | Cách plan xử lý |
|---|---|---|
| 1 | **Chưa có thư viện web.** `fastapi` và `uvicorn` chưa nằm trong `pyproject.toml`, `uv.lock` và `.venv`; agent không chạy được `uv add` hay `uv lock`. | Lát A–E không cần thư viện mới. **Lát F và G bị chặn** đến khi chủ dự án thêm hai thư viện và khóa lại (xem “Việc chờ chủ dự án”). Để lát F mỏng, mọi logic bảo mật, đa ngôn ngữ, view và HTML nằm ở lát E, kiểm được không cần framework. Chữ ký phiên đăng nhập và đọc form tự viết bằng thư viện chuẩn, nên không cần thêm `itsdangerous` hay `python-multipart`. |
| 2 | **`run_auto` không truyền `post_steps` cho `run_daily`** (`pipeline/auto.py`, lệnh `sa run auto` và `sa run loop`). Báo cáo của US2 đã nêu điều này. Nếu không sửa, bước `report` và scorecard **không bao giờ chạy** trên máy chủ, nên SC-002, SC-005 và SC-006 không đạt. | Plan thêm `pipeline/auto.py` và `cli/commands/run.py` vào danh sách file được sửa (lát C), kèm test chạy qua `run_auto` và `sa run loop --once`. |
| 3 | F8.05 ghi biểu đồ bằng **Plotly**. | Dùng **matplotlib** (đã là phụ thuộc, đã có `reporting/figures.py`). Hình được vẽ sẵn thành SVG và PNG ở bước `report`, lúc xem chỉ đọc file. Lý do: không thêm thư viện nặng, máy chủ chỉ có khoảng 2 GiB RAM, trang tải nhanh, báo cáo offline và dashboard dùng chung một hình. Muốn biểu đồ tương tác thì đổi sau, hàm vẽ nằm riêng ở `price_chart.py`. Ghi ở Complexity Tracking. |
| 4 | Truy cập từ ngoài bằng kết nối mã hóa (FR-017), nhưng spec chưa nói tên miền hay cổng. Máy chủ đang dùng chung cổng 80 với phần mềm khác (`deploy/requirements.yaml`). | Container `web` chỉ lắng nghe `127.0.0.1` trên máy chủ. Thêm service `proxy` (Caddy) ở cổng 8443 với chứng chỉ tự ký (`tls internal`). Nếu có tên miền và cổng 443 trống, đặt `DASHBOARD_DOMAIN` để Caddy tự xin chứng chỉ. Cách luôn dùng được và không mở cổng nào: đường hầm SSH. Chủ dự án chọn cách. |
| 5 | Trạng thái học chờ duyệt, safe mode và chỉ báo drift thuộc US6, chưa có dữ liệu. | Trang “Chờ duyệt” và mục safe mode hiện trạng thái rỗng (“chưa có trạng thái học nào chờ duyệt”). View `ApprovalView` đã có sẵn chỗ để US6 cắm dữ liệu. `GET /api/monitor` trả `safe_mode: null` (chưa hỗ trợ), không trả `false` giả. Tiêu chí US6 số 10 kiểm ở đợt US6. |
| 6 | FR-012 bảo đảm giải thích lưu cùng dự báo, nhưng dự báo đã lưu từ trước không có giải thích. Bảng `forecasts` không được sửa. | Giải thích nằm ở bảng riêng, chỉ-thêm. Dự báo cũ được bù bằng `sa explain --backfill` (bước `report` cũng gọi). Mỗi bản ghi giữ `template_version` và cờ `backfilled`, để biết bản nào sinh muộn bằng mẫu câu hiện tại. |
| 7 | F8.03 liệt kê `/health`, `/symbols`, `/approvals`, trùng đường dẫn với trang HTML. | API đặt dưới tiền tố `/api` (ví dụ `/api/health`). Trang HTML giữ `/`, `/symbols/{mã}`, `/performance`, `/approvals`. |
| 8 | FR-018 yêu cầu trợ giúp dòng lệnh có tiếng Anh, spec chưa nói định dạng. | Mỗi mô tả lệnh và tùy chọn có dạng “tiếng Việt — EN: English”. Một test duyệt cả cây lệnh và báo lệnh nào thiếu. |
| 9 | Báo cáo tuần và gói xem xét tháng (F11.06) thuộc US6. | Báo cáo ngày của đợt này chỉ gồm scorecard và cảnh báo vận hành. Mục “trạng thái giám sát” của F8.02 chỉ có cảnh báo của US2. |

**Việc chờ chủ dự án** (chặn lát F, G và nghiệm thu; không chặn lát A–E):

1. Chạy `uv add fastapi uvicorn`, rồi `uv lock`, rồi commit `pyproject.toml` cùng `uv.lock`. Việc tồn đọng của US2 (nhóm phụ thuộc `deploy` với `paramiko`) nên làm cùng lần `uv lock` này, vì `uv sync --locked` ở CI hỏng nếu hai file lệch nhau.
2. Chọn cách truy cập từ ngoài (dòng 4 ở bảng trên).
3. Tạo mật khẩu dashboard và khóa API bằng `sa auth hash-password` và `sa auth new-api-key`, đặt kết quả (chỉ bản băm) vào biến môi trường của máy chủ để `scripts/deploy.py` ghi vào `.env`.
4. Nghiệm thu thủ công trên VPS (mục cuối phần kiểm thử).

## Cách tiếp cận

Chia US3 thành 7 lát, theo thứ tự ưu tiên. Lát A–E làm và kiểm được hoàn toàn trên máy phát triển; dừng ở lát E vẫn có giải thích song ngữ, scorecard, báo cáo hằng ngày và logic web đã kiểm.

| Lát | Nội dung | Yêu cầu | Thư viện mới |
|---|---|---|---|
| A | Giải thích song ngữ, lưu cùng dự báo | FR-012 | Không |
| B | Scorecard và dải kỳ vọng, chụp mỗi ngày | FR-019 | Không |
| C | Báo cáo hằng ngày song ngữ, biểu đồ, kênh xuất dạng plugin, nối `report` và `monitor` vào `sa run auto` | FR-013, FR-014 | Không |
| D | Trợ giúp dòng lệnh tiếng Anh | FR-018 (phần CLI) | Không |
| E | Lớp web không phụ thuộc framework: xác thực, đa ngôn ngữ, view, banner sức khỏe, HTML, kho chỉ đọc | FR-015, 016, 017, 018 (logic) | Không |
| F | FastAPI: API chỉ đọc, các trang dashboard, `sa serve`, `sa auth` | FR-015, 016, 017 | `fastapi`, `uvicorn` |
| G | Triển khai: service `web` và `proxy`, công cụ deploy, tài liệu | FR-017 | Như F |

Lát A đứng đầu vì mỗi ngày trôi qua mà chưa lưu giải thích cùng dự báo là thêm một ngày dự báo thật phải bù muộn.

**Các quyết định chính và lý do**

| Việc | Chọn | Lý do |
|---|---|---|
| Nơi lưu giải thích | Bảng `forecast_explanations`, chỉ-thêm, ghi cùng transaction với dự báo | `forecasts` bất biến (constitution V). Nội dung không đổi khi mẫu câu được sửa về sau (F6.05) |
| Mẫu câu | `src/stock_analysis/locales/{vi,en}.yaml` (F6.05 ghi `locales/` ở gốc, nhưng `Dockerfile` chỉ chép `src` và `config`). Mỗi phương pháp khai báo `REASON_CODES` | Dùng đúng `Reason.values` hiện có, **không đổi đầu ra của phương pháp**, nên không tăng version và `model_spec_version` giữ nguyên |
| Chỉ số scorecard | Dùng lại `backtest.evaluate()` trên dự báo thật | Cùng một công thức với backtest nên “khớp F7.02” là hiển nhiên; tránh hai bản tính lệch nhau |
| Dải kỳ vọng | Block bootstrap trên dự báo backtest của **cùng `model_spec_version`**, lấy đúng số phiên của cửa sổ, cắt phân vị 5–95% | Theo F11.01. Không có backtest cùng model spec thì không vẽ dải và nói rõ lý do |
| Khi nào tính scorecard | Trong bước phụ `monitor`, sau `run_monitor` | Theo F9.01 (bước 8 gồm scorecard và giám sát); `report` đứng sau nên đọc được kết quả mới |
| Báo cáo | Jinja2 sinh Markdown và HTML cho cả `vi` và `en`; kênh xuất là plugin loại `exporter` | FR-014: thêm kênh không sửa lõi |
| Dashboard | Gói `web/` ngoài lõi; render phía máy chủ, **không JavaScript**; chỉ đọc dữ liệu đã tính sẵn | Trang dưới 2 giây trên máy yếu; bề mặt tấn công nhỏ |
| Xác thực | Một người dùng; mật khẩu và khóa API lưu bản băm `scrypt` trong biến môi trường; cookie phiên ký HMAC-SHA256, có hạn; giới hạn số lần đăng nhập sai; không có chế độ không xác thực | NFR-07, FR-017. `sa serve` từ chối khởi động nếu thiếu biến |
| Chỉ đọc | Kho mở với `PRAGMA query_only = ON`; ngoài `/login` và `/logout` chỉ có `GET`; test duyệt mọi route | Không chỉ dựa vào “không viết route ghi”: cơ sở dữ liệu cũng từ chối ghi |
| Sức khỏe tính lúc xem | `collect_health(since = phiên hoàn tất gần nhất)` gọi mỗi lần tải trang | F8.05: báo được cả khi pipeline chết, vì không phụ thuộc tiến trình nào cập nhật |
| Chạy web | Service `web` riêng trong compose, cùng image với `app` | Cài lại không đụng `data/`; `app` lỗi không kéo `web` chết |

## File sẽ thêm／sửa

**Lát A — giải thích song ngữ (FR-012)**

- `src/stock_analysis/locales/vi.yaml`, `en.yaml` — thêm: mục `explain` (mẫu câu theo `Reason.code`, khung câu tóm tắt, tên nhãn, “điểm tin cậy”/“xác suất”). Lát C thêm mục `report`, lát E thêm mục `ui`.
- `src/stock_analysis/reporting/locales.py` — thêm: nạp hai file, từ chối khi hai bản lệch khóa, tra mẫu theo ngôn ngữ.
- `src/stock_analysis/analyzers/trend.py`, `momentum.py`, `volatility_breakout.py` — sửa: khai báo `REASON_CODES`. Không đổi đầu ra, không đổi `version`.
- `src/stock_analysis/core/explain.py` — thêm: hàm thuần `explain(forecast, signals, templates, settings, lang)`. Chọn tối đa K lý do cùng hướng với nhãn (xếp theo `effective_contribution`) và M lý do ngược hướng (“Tuy nhiên: …”); ghép xu thế, điểm, độ tin cậy, vùng giá, ghi chú `uncertain`. Câu mở đầu chỉ lấy từ `label`. Thiếu mẫu thì dùng `Reason.text` và ghi log cảnh báo.
- `src/stock_analysis/core/models.py` — sửa: thêm `ForecastExplanation` (`forecast_id`, `lang`, `text`, `template_version`, `backfilled`).
- `src/stock_analysis/core/ports.py` — sửa: `save_forecasts(..., explanations=())` (ghi cùng transaction), `save_explanations(...)` cho bước bù, `load_explanations(forecast_ids)`.
- `src/stock_analysis/adapters/storage/sqlite/migrations/0008_explanations_scorecards.sql` — thêm: bảng `forecast_explanations` với trigger chặn sửa, xóa, ghi đè (cùng kiểu `forecasts`). Lát B thêm bảng `scorecard_snapshots` vào cùng file.
- `src/stock_analysis/adapters/storage/sqlite/forecasts.py` — sửa: ghi và đọc giải thích.
- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `specs/001-trend-forecast-poc/contracts/config.md` — sửa: `ExplanationConfig` (`max_same_direction: 3`, `max_opposing: 2`) và `DeliveryConfig` (`language: vi`). Test `test_default_yaml_is_valid_and_matches_the_contract` đòi ba nơi khớp từng khóa.
- `src/stock_analysis/pipeline/analyze.py` — sửa: `AnalysisSetup` có `templates`; sinh giải thích cả hai ngôn ngữ cho từng dự báo và lưu cùng dự báo.
- `src/stock_analysis/pipeline/explain.py` — thêm: `ensure_explanations(...)` bù cho dự báo chưa có, đánh dấu `backfilled`.
- `src/stock_analysis/cli/commands/explain.py` — thêm: `sa explain --backfill [--symbols] [--json]`.
- `src/stock_analysis/reporting/forecast_view.py`, `src/stock_analysis/cli/commands/analyze.py` — sửa: in giải thích theo `delivery.language`; `--json` có `explanation: {vi, en}`.
- `src/stock_analysis/cli/composition.py` — sửa: nạp mẫu câu vào `AnalysisSetup`.
- `docs/plugins.md` — sửa: phương pháp mới phải khai báo `REASON_CODES` và có mẫu câu ở cả hai ngôn ngữ.

**Lát B — scorecard (FR-019)**

- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `contracts/config.md` — sửa: `MonitoringConfig` thêm `scorecard_windows: [60, 120, 250]`, `scorecard_band: [0.05, 0.95]`, `min_effective_samples: 30` (đúng tên khóa `monitoring.*` của F11.01).
- `src/stock_analysis/backtest/evaluate.py` — sửa: đổi tên `_Scored` thành `ScoredFrame` và `_Resampler` thành `DayResampler` (công khai, không đổi hành vi) để scorecard dùng lại.
- `src/stock_analysis/backtest/bootstrap.py` — sửa: thêm `window_weights(n_days, window, block, samples, seed)`: mỗi mẫu có đúng `window` ngày lấy từ `n_days` ngày, theo khối.
- `src/stock_analysis/backtest/scorecard.py` — thêm: lõi tính (hàm thuần). Với từng khung và cửa sổ: chỉ số của dự báo thật qua `evaluate()`, chênh lệch so với từng baseline sống, khoảng tin cậy, số mẫu hiệu dụng, dải kỳ vọng và vị trí so với dải (`within`, `below`, `above`, `none`), trạng thái `ok` hoặc `insufficient` kèm lý do.
- `src/stock_analysis/core/models.py` — sửa: thêm `ScoredForecast` (dự báo, kết quả, baseline, kết quả từng phương pháp của một dòng thống kê chính) và `ScorecardSnapshot`.
- `src/stock_analysis/core/ports.py` — sửa: `OutcomeRepository.scoring_rows(model_spec_version=)` (một truy vấn nối, tránh N+1) và `ScorecardRepository` (`save_snapshot`, `latest_snapshot`, `list_snapshots`).
- `src/stock_analysis/adapters/storage/sqlite/scorecards.py` — thêm: `SqliteScorecards`; `outcomes.py` — sửa: cài `scoring_rows`; `repository.py` — sửa: ghép `SqliteScorecards`.
- `src/stock_analysis/pipeline/scorecard.py` — thêm: `run_scorecard(...)`. Chạy riêng cho **từng `model_spec_version` có dự báo thật** (thống kê hai bên không gộp), tìm lần backtest cùng model spec, tính, lưu. Hạt giống bootstrap lấy từ `backtest.seed` và ngày dữ liệu, nên cùng dữ liệu cho cùng kết quả.
- `src/stock_analysis/reporting/scorecard_report.py` — thêm: dựng bảng Markdown và dữ liệu cho HTML từ một snapshot.
- `src/stock_analysis/cli/commands/scorecard.py` — thêm: `sa scorecard [--window] [--horizon] [--by symbol|analyzer|spec] [--json]`.
- `src/stock_analysis/cli/composition.py` — sửa: bước phụ `monitor` gọi `run_monitor`, rồi `run_scorecard`. Mỗi phần cô lập lỗi.

**Lát C — báo cáo hằng ngày (FR-013, FR-014)**

- `src/stock_analysis/registry.py` — sửa: thêm loại plugin `exporter` và `register_exporter`.
- `src/stock_analysis/core/ports.py` — sửa: thêm port `Exporter`.
- `src/stock_analysis/reporting/disclaimer.py` — sửa: thêm `add_to_html`.
- `src/stock_analysis/reporting/price_chart.py` — thêm: biểu đồ giá 6–12 tháng cùng MA, Bollinger, khối lượng, RSI và các mức hỗ trợ, kháng cự, xuất SVG và PNG. Chỉ dùng dữ liệu đến ngày `D`, giá điều chỉnh theo sự kiện đã biết tại `D`.
- `src/stock_analysis/reporting/daily_report.py` — thêm: `DailyReportData` (tổng quan 5 mã × 2 khung kèm thay đổi so với hôm trước, từng mã, trạng thái dữ liệu, mã không có dự báo kèm lý do, scorecard, cảnh báo mở). Template không đọc cơ sở dữ liệu.
- `src/stock_analysis/reporting/templates/daily.md.j2`, `daily.html.j2` — thêm. HTML tự đủ để mở offline (hình SVG nhúng trong trang), có `viewport` cho điện thoại.
- `src/stock_analysis/reporting/exporters/{__init__,markdown,html}.py` — thêm: hai exporter có sẵn, đăng ký bằng `register_exporter`.
- `src/stock_analysis/pipeline/report.py` — thêm: `run_report(...)` bù giải thích còn thiếu, dựng dữ liệu, vẽ hình, gọi mọi exporter đang bật, ghi nguyên tử vào `reports/daily/<ngày>/{vi,en}/report.{md,html}` và `reports/daily/<ngày>/figures/<mã>.{svg,png}`. Chạy lại cùng ngày thì tạo lại.
- `src/stock_analysis/cli/composition.py` — sửa: thêm bước phụ `report`; thêm `stock_analysis.reporting.exporters` vào `BUILTIN_PLUGIN_PACKAGES`.
- `src/stock_analysis/pipeline/auto.py` — sửa: `run_auto` nhận `post_steps` và truyền xuống `run_daily` (sửa chỗ 2 ở bảng đầu file).
- `src/stock_analysis/cli/commands/run.py` — sửa: `sa run auto` và `sa run loop` truyền `context.post_steps()`.
- `src/stock_analysis/cli/commands/report.py` — sửa: thêm `--type daily|backtest`, `--date`, `--format md|html`, `--lang vi|en`. Giữ tương thích: có `--run-id` mà không có `--type` thì là `backtest`.
- `src/stock_analysis/cli/commands/plugins.py` — sửa nếu danh sách loại plugin được ghi cứng.
- `docs/plugins.md` — sửa: cách viết exporter.

**Lát D — trợ giúp tiếng Anh (FR-018)**

- `src/stock_analysis/cli/help_text.py` — thêm: `bilingual(vi, en)` trả “tiếng Việt — EN: English”.
- `src/stock_analysis/cli/output.py` — sửa: ba tùy chọn dùng chung (`--symbols`, `--config`, `--json`) có tiếng Anh.
- `src/stock_analysis/cli/app.py` và mọi file trong `src/stock_analysis/cli/commands/` — sửa: mô tả lệnh và `help=` của tùy chọn dùng `bilingual`.

**Lát E — lớp web không phụ thuộc framework (FR-015…018)**

- `src/stock_analysis/web/__init__.py` — thêm.
- `src/stock_analysis/web/auth.py` — thêm: băm và kiểm mật khẩu bằng `hashlib.scrypt` (so sánh hằng thời gian), tạo và kiểm token phiên ký HMAC-SHA256 có hạn, bộ giới hạn đăng nhập sai (đồng hồ tiêm vào), kiểm khóa API theo bản băm.
- `src/stock_analysis/web/i18n.py` — thêm: `Translator.t(khóa, **giá trị)` báo lỗi khi thiếu khóa; chọn ngôn ngữ theo thứ tự tham số `lang`, cookie, `delivery.language`.
- `src/stock_analysis/web/views.py` — thêm: view-model từ các port, chỉ đọc, không biết FastAPI: tổng quan, chi tiết mã, hiệu quả thực tế, chờ duyệt (`ApprovalView` rỗng cho đến US6), và payload của API.
- `src/stock_analysis/web/banner.py` — thêm: banner sức khỏe tính lúc xem (độ tươi dữ liệu theo đồng hồ hiện tại, phiên bị lỡ qua `collect_health`, cảnh báo đang mở, số mục chờ duyệt).
- `src/stock_analysis/web/render.py` và `src/stock_analysis/web/templates/{base,login,overview,symbol,performance,approvals,error}.html.j2` — thêm: Jinja2 với autoescape. Mọi chuỗi qua `t()`. Chân trang luôn có tuyên bố miễn trừ song ngữ, kể cả trang đăng nhập và trang lỗi. CSS nhúng trong `base`, không có `<script>`.
- `src/stock_analysis/adapters/storage/sqlite/connection.py`, `repository.py` — sửa: tham số `read_only` (bật `query_only`, không migrate).
- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `contracts/config.md` — sửa: `DeliveryConfig.dashboard` (`session_hours: 12`, `cookie_secure: true`, `login_max_attempts: 5`, `login_window_minutes: 10`, `page_size: 50`).
- `src/stock_analysis/locales/vi.yaml`, `en.yaml` — sửa: thêm mục `ui`.

**Lát F — FastAPI (cần thư viện mới)**

- `pyproject.toml`, `uv.lock` — sửa (**chủ dự án**): thêm `fastapi`, `uvicorn`.
- `src/stock_analysis/web/app.py` — thêm: `create_app(...)` nhận các port, đồng hồ và thiết lập đã đọc từ môi trường. Các route HTML, middleware đặt tiêu đề bảo mật (CSP `script-src 'none'`), đăng nhập, đăng xuất, kiểm quyền cho mọi route. Tắt `/docs` và `/openapi.json` mặc định.
- `src/stock_analysis/web/api.py` — thêm: router `/api` và model phản hồi pydantic. Mọi phản hồi có `disclaimer`; `lang=vi|en`.
- `src/stock_analysis/cli/commands/serve.py` — thêm: `sa serve [--host 127.0.0.1] [--port]`. Thiếu biến môi trường thì dừng và nêu **tên** biến.
- `src/stock_analysis/cli/commands/auth.py` — thêm: `sa auth hash-password` (nhập ẩn, không nhận mật khẩu qua đối số) và `sa auth new-api-key` (in khóa một lần, chỉ lưu bản băm).
- `src/stock_analysis/cli/composition.py` — sửa: `open_app(..., read_only=True)` cho `sa serve`; đọc biến môi trường của web.

**Lát G — triển khai và tài liệu**

- `docker-compose.yml` — sửa: thêm service `web` (cùng image, `sa serve --host 0.0.0.0`, chỉ publish `127.0.0.1:8000`, `mem_limit` nhỏ, `healthcheck` gọi `/healthz`) và `proxy` (Caddy bản cố định, chỉ service này mở cổng ra ngoài).
- `deploy/Caddyfile` — thêm: hai chế độ (`tls internal` cổng 8443, hoặc tên miền qua `DASHBOARD_DOMAIN`), `reverse_proxy web:8000`.
- `deploy/requirements.yaml` — sửa: `ports_free` thêm cổng của dashboard.
- `deploy/server.env.example` — sửa: thêm **tên** các biến `DASHBOARD_USER`, `DASHBOARD_PASSWORD_HASH`, `DASHBOARD_SESSION_SECRET`, `API_KEY_HASH`, `DASHBOARD_DOMAIN`, `DASHBOARD_PORT`; không có giá trị.
- `src/stock_analysis/ops/deploy/flow.py`, `settings.py` — sửa: ghi các biến trên vào `.env` mode 600; tạo `DASHBOARD_SESSION_SECRET` nếu chưa có và giữ nguyên khi cài lại; chép `Caddyfile`.
- `docs/operations.md` — sửa: mục Dashboard (truy cập, đường hầm SSH, chứng chỉ, đổi mật khẩu, xoay khóa API), sửa dòng “Cổng”, thêm mục nghiệm thu.
- `specs/002-daily-evaluation-dashboard/data-model.md` — sửa: hai bảng mới, quy tắc scorecard.
- `specs/002-daily-evaluation-dashboard/contracts/dashboard.md` — thêm: route, API, cookie, tiêu đề bảo mật, biến môi trường, khung snapshot scorecard.
- `specs/002-daily-evaluation-dashboard/quickstart.md`, `CHANGELOG.md` — sửa.

**Test** (đặt tên theo thư mục hiện có; test viết trước mã, constitution II)

- Lát A: `tests/unit/test_locales.py`, `test_explain.py`, `tests/contract/test_repository_explanations.py`, `tests/integration/test_analyze_explanations.py`, `test_cli_explain.py`. Sửa `test_config_schema.py`, `test_migrator.py`, `test_cli_config_db.py` (phiên bản schema 7 thành 8; tìm mọi chỗ ghi cứng số 7), `test_analyze*.py`, test `forecast_view`.
- Lát B: `tests/unit/test_scorecard.py`, `test_scorecard_band.py`, `tests/contract/test_repository_scorecards.py`, `tests/integration/test_scorecard_usecase.py`, `test_cli_scorecard.py`. Sửa test của `backtest/evaluate.py` theo tên mới.
- Lát C: `tests/unit/test_daily_report.py`, `test_price_chart.py`, `test_exporters.py`, `tests/integration/test_report_step.py`, `test_cli_report.py`. Sửa `test_auto.py`, `test_cli_run_loop.py`, `test_evaluate_performance.py`.
- Lát D: `tests/unit/test_cli_help.py`.
- Lát E: `tests/unit/test_web_auth.py`, `test_web_i18n.py`, `test_web_views.py`, `test_web_render.py`, `tests/contract/test_repository_read_only.py`. Sửa `test_architecture.py`.
- Lát F: `tests/integration/test_web_app.py`, `test_web_api.py`, `test_web_performance.py`, `test_cli_serve.py`, `test_cli_auth.py`.
- Lát G: sửa `tests/unit/test_container_files.py`, `test_deploy_flow.py`, `test_deploy_preflight.py`, `test_no_server_credentials.py`.

## Dữ liệu／giao diện thay đổi

**Migration `0008_explanations_scorecards.sql`** (phiên bản schema 7 thành 8).

| Bảng | Cột chính | Quy tắc |
|---|---|---|
| `forecast_explanations` | `forecast_id`, `lang` (`vi`, `en`), `text`, `template_version`, `backfilled`, `created_at`. Khóa chính `(forecast_id, lang)` | Chỉ-thêm: trigger chặn sửa, xóa, ghi đè như `forecasts` |
| `scorecard_snapshots` | `snapshot_id`, `data_day`, `model_spec_version`, `backtest_run_id` (có thể trống), `outcomes_digest`, `payload` (JSON), `run_id`, `code_version`, `created_at`. Duy nhất `(data_day, model_spec_version)` | Dữ liệu dẫn xuất, tính lại được: cùng `outcomes_digest` thì không ghi; khác thì thay dòng của ngày đó |

**Khung `payload` của snapshot** (chi tiết ở `contracts/dashboard.md`): danh sách ô, mỗi ô gồm `scope` (`all` hoặc mã), `horizon`, `window` (`60`, `120`, `250`, `all`), `n`, `n_effective`, `sessions`, `status` (`ok`, `insufficient`), `reason` (`window_not_full`, `low_effective_samples`, trống), và `metrics` gồm `balanced_accuracy`, `brier`, `directional_diff`. Mỗi chỉ số có `value`, `ci`, `baseline_diff` theo năm baseline, `band` và `position`. Hàng theo mã và theo phương pháp chỉ có giá trị, khoảng tin cậy và `n`, không có vị trí so với dải, vì số mẫu hiệu dụng chỉ tính cho tập gộp.

**Quy tắc scorecard**

- Cửa sổ 60, 120, 250 là số **phiên có kết quả**. Chưa đủ số phiên thì không tính, ghi `insufficient` (`window_not_full`). Cửa sổ “lũy kế” luôn tính.
- Số mẫu hiệu dụng dưới `min_effective_samples` (30) thì `insufficient` (`low_effective_samples`): giao diện ghi “chưa đủ mẫu”, **không tô màu tốt hay xấu**, nhưng vẫn hiện giá trị và khoảng tin cậy.
- Chỉ dòng thống kê chính (kết quả `ok` của dự báo thật đầu tiên, chưa bị chấm lại) được tính. Kết quả `suspect` và `unevaluable` bị loại.
- Dải kỳ vọng: từ lần backtest gần nhất (`ok`) có cùng `model_spec_version`. Không có thì `band = null` kèm lý do “chưa có backtest cho model spec này”.
- “Tốt” hay “xấu” của vị trí so với dải phụ thuộc chỉ số (Brier càng thấp càng tốt, các chỉ số còn lại ngược lại); bảng cực tính nằm trong mã, không viết ở template.

**Cấu hình mới** (đều có mặc định; chỉ đổi `config_version`, **không đổi `model_spec_version`**, test sẽ kiểm như ở US2):

```yaml
monitoring: {disk_percent_max: 80, data_stale_sessions: 1, scorecard_windows: [60, 120, 250], scorecard_band: [0.05, 0.95], min_effective_samples: 30}
explanation: {max_same_direction: 3, max_opposing: 2}
delivery:
  language: vi
  dashboard: {session_hours: 12, cookie_secure: true, login_max_attempts: 5, login_window_minutes: 10, page_size: 50}
```

**Biến môi trường** (chỉ nằm trong `.env` mode 600 trên máy chủ; không bao giờ vào mã, cấu hình, log hay tài liệu):

| Biến | Ghi chú |
|---|---|
| `DASHBOARD_USER`, `DASHBOARD_PASSWORD_HASH` | Bản băm `scrypt` do `sa auth hash-password` in ra |
| `DASHBOARD_SESSION_SECRET` | Khóa ký cookie; deploy tạo một lần và giữ khi cài lại |
| `API_KEY_HASH` | Bản băm của khóa API do `sa auth new-api-key` tạo |
| `DASHBOARD_DOMAIN`, `DASHBOARD_PORT` | Tùy chọn, cho service `proxy` |

**Route HTTP** (chi tiết ở `contracts/dashboard.md`):

| Route | Xác thực | Nội dung |
|---|---|---|
| `GET /healthz` | Không | Chỉ “còn sống”, không có dữ liệu; cho `healthcheck` của Docker |
| `GET /login`, `POST /login`, `POST /logout` | — | Đăng nhập, đăng xuất. Hai route `POST` là route duy nhất không phải `GET` |
| `GET /` | Phiên | Tổng quan 5 mã × 2 khung: xu thế, điểm hoặc xác suất, độ tin cậy, thay đổi so với hôm trước |
| `GET /symbols/{mã}` | Phiên | Giải thích, lý do ngược chiều, vùng giá, đóng góp từng phương pháp, biểu đồ |
| `GET /performance` | Phiên | Scorecard, baseline sống, dải kỳ vọng; “chưa có dự báo đáo hạn” khi chưa có |
| `GET /approvals` | Phiên | Rỗng cho đến US6, kèm lệnh CLI duyệt |
| `GET /figures/{ngày}/{mã}.svg` | Phiên | Hình đã vẽ sẵn; kiểm ngày và mã theo danh sách cấu hình, chặn đi ra ngoài thư mục |
| `GET /api/health`, `symbols`, `forecasts/latest`, `forecasts`, `forecasts/{id}`, `scorecard`, `monitor`, `approvals`, `experiments`, `backtests`, `backtests/{run_id}`, `data-status` | Phiên hoặc khóa API | JSON theo F8.03, có `disclaimer`, `lang` |

Mọi trang có banner sức khỏe và nút chuyển `vi`/`en` (đổi bằng `?lang=` và cookie, không cần JavaScript). Biểu đồ được nhúng bằng thẻ ảnh trỏ vào `/figures/...`, nên trình duyệt coi SVG là ảnh và không chạy mã bên trong.

**CLI mới hoặc đổi**: `sa explain`, `sa scorecard`, `sa serve`, `sa auth hash-password|new-api-key`; `sa report` thêm tham số; trợ giúp mọi lệnh có tiếng Anh. Mã thoát theo quy ước `run_command`.

**Tệp trên máy chủ**: `data/artifacts/reports/daily/<ngày>/{vi,en}/report.{md,html}` và `.../figures/`. Thư mục này nằm trong `data/artifacts` nên đã được sao lưu (US2).

## Cách kiểm thử

Test viết trước mã (constitution II). Làm đúng thứ tự lát. Ánh xạ tiêu chí chấp nhận của US3 (và FR-012…FR-019):

| Tiêu chí | Cách kiểm |
|---|---|
| 1. Tổng quan 5 mã × 2 khung | `test_web_views.py`: 10 ô có xu thế, độ tin cậy và thay đổi so với hôm trước (đổi nhãn, giữ nguyên, chưa có hôm trước). `test_web_app.py`: trang trả đủ sau khi đăng nhập |
| 2. Chi tiết mã | `test_web_views.py`, `test_web_render.py`: có giải thích, lý do ngược chiều khi có, vùng giá, đóng góp từng phương pháp, thẻ ảnh biểu đồ; thiếu hình thì trang vẫn tải và nói “chưa có biểu đồ” |
| 3. Lỡ 3 phiên liên tiếp | `test_web_views.py` (banner) với đồng hồ giả và lịch có cuối tuần, ngày lễ: banner nêu đúng 3 phiên, không có ngày nghỉ. `test_web_app.py`: banner có ở **mọi** trang |
| 4. Chưa đăng nhập | `test_web_app.py`: mọi route trong `app.routes` (trừ `/healthz`, `/login`) trả trang đăng nhập hoặc 401 nếu là API; `/openapi.json` cũng bị chặn |
| 5. Chưa đủ mẫu hiệu dụng | `test_scorecard.py`: dưới 30 thì `insufficient`. `test_web_render.py`: hiện “chưa đủ mẫu”, **không có lớp CSS tốt hay xấu**, vẫn có giá trị và khoảng tin cậy |
| 6. Xác suất chưa hiệu chỉnh | `test_explain.py`, `test_daily_report.py`, `test_web_render.py`: `calibrated = false` thì chữ là “điểm tin cậy” (en: “confidence score”), không có “xác suất” (en: “probability”). Hàm chọn từ có test riêng cho `calibrated = true` vì `Forecast` hiện chỉ cho `false` |
| 7. Chưa có dự báo đáo hạn | `test_scorecard_usecase.py`, `test_web_views.py`: mục hiệu quả thực tế hiện “chưa có dự báo đáo hạn” |
| 8. Thiếu bản dịch, thiếu tuyên bố miễn trừ | `test_locales.py`: hai file cùng bộ khóa; mọi `REASON_CODES` có mẫu ở cả hai file; mã do phương pháp thật phát ra thuộc `REASON_CODES`. `test_web_i18n.py`: quét AST mọi template, mỗi khóa `t('…')` phải có. `test_web_app.py`: duyệt `app.routes`, route nào thiếu cả hai câu miễn trừ thì thất bại (kể cả đăng nhập, lỗi 404). Trang `en` không được có ký tự có dấu tiếng Việt ngoài dữ liệu nguồn |
| 9. Pipeline chết hẳn | `test_web_views.py`, `test_web_api.py`: đồng hồ giả tiến lên, không tiến trình nào ghi gì, banner và `/api/health` vẫn báo dữ liệu cũ |
| 10. Dưới 2 giây, đọc được trên điện thoại | `test_web_performance.py`: dữ liệu mẫu 5 mã nhiều năm; kiểm số truy vấn cơ sở dữ liệu và không vẽ hình lúc xem; một phép đo thời gian với ngưỡng 2 giây (có biên rộng). `test_web_render.py`: có `viewport`, bảng cuộn ngang. **Thủ công** trên VPS và điện thoại thật |

Kiểm thêm:

- **FR-012 nhất quán**: `test_explain.py` với nhãn `UP`, `DOWN`, `SIDEWAYS`: câu mở đầu chỉ có từ của đúng nhãn; giới hạn K và M; xác định (chạy hai lần cho cùng văn bản); sửa mẫu câu sau đó **không** đổi bản đã lưu (`test_analyze_explanations.py`); lưu giải thích lỗi thì dự báo cũng không được lưu (cùng transaction).
- **FR-019 khớp F7.02**: `test_scorecard.py` dựng cùng một bộ dự báo, chạy `evaluate()` và scorecard, so từng số; một ví dụ tính tay làm nguồn độc lập. Mô phỏng một predictor ổn định với hạt giống cố định: chỉ số nằm trong dải của chính nó ở khoảng 90% số cửa sổ (F11.01).
- **Model spec không gộp**: `test_scorecard_usecase.py` hai model spec có dự báo thật thì ra hai snapshot riêng; kết quả `suspect`, đã bị thay thế bị loại.
- **Báo cáo**: `test_daily_report.py`: bốn đầu ra (`vi`/`en` × `md`/`html`) đều có tuyên bố miễn trừ song ngữ; mã không có dự báo vẫn xuất hiện kèm lý do; HTML không tải tài nguyên ngoài. `test_price_chart.py`: dữ liệu vẽ tại ngày `D` giống hệt khi thêm dữ liệu sau `D` (constitution I).
- **FR-014**: `test_exporters.py` đăng ký một exporter giả từ thư mục `plugins/` giả, bước `report` gọi nó mà không sửa lõi.
- **Vòng lặp thật**: `test_auto.py` và `test_cli_run_loop.py` chứng minh `run_auto` và `sa run loop --once` chạy `monitor` (kèm scorecard) và `report` (sửa chỗ 2 ở bảng đầu file). `test_report_step.py`: bước `report` lỗi thì dự báo đã lưu còn nguyên và `DailyResult.status` không đổi.
- **Chỉ đọc** (FR-017): `test_repository_read_only.py` mọi lệnh ghi bị từ chối; `test_web_app.py` duyệt `app.routes`, ngoài `/login` và `/logout` không có phương thức nào khác `GET`.
- **Bảo mật**: `test_web_auth.py` (token bị sửa, hết hạn, đổi khóa ký; đăng nhập sai quá số lần thì bị chặn rồi mở lại sau cửa sổ; so sánh hằng thời gian). `test_web_app.py`: cookie có `HttpOnly`, `SameSite=Strict`, `Secure`; tiêu đề `Content-Security-Policy` có `script-src 'none'`; văn bản lý do chứa `<script>` được thoát đúng; `/figures/..%2f` bị từ chối. `test_cli_serve.py`: thiếu biến thì dừng và chỉ nêu tên biến, không in giá trị. `test_no_server_credentials.py` mở rộng cho các biến mới. `test_cli_auth.py`: mật khẩu không xuất hiện trong đầu ra, log hay đối số.
- **API**: `test_web_api.py` gọi từng endpoint; không khóa thì 401; schema phản hồi khớp `app.openapi()`; `lang=en` trả tiếng Anh; phân trang; không có endpoint ghi.
- **Trợ giúp tiếng Anh**: `test_cli_help.py` duyệt cây lệnh `click`, lệnh hoặc tùy chọn nào thiếu phần “EN:” thì thất bại.
- **Kiến trúc**: `test_architecture.py`: `core/` không import `web/`, `reporting/` hay adapter; chỉ `web/app.py` và `web/api.py` được import `fastapi`; chỉ `web/auth.py` biết cách băm.
- **Hiệu năng (SC-008, F8.02)**: `test_evaluate_performance.py`: `report` cộng scorecard cho 5 mã nhiều năm dưới 1 phút, cả pipeline vẫn dưới 5 phút.
- **Container**: `test_container_files.py`: `web` chỉ publish `127.0.0.1`, có `mem_limit`, không có giá trị bí mật; chỉ `proxy` mở cổng ra ngoài; `Caddyfile` có `tls` và `reverse_proxy`.
- **Không đổi hành vi cũ**: toàn bộ test hiện có vẫn xanh; `config_version` đổi nhưng `model_spec_version` không đổi.
- **Chất lượng mã**: `uv run python scripts/check.py` ở cuối mỗi lát.

**Nghiệm thu thủ công trên VPS** (ghi kết quả vào `implement-report.md`, không tick thay chủ dự án): tiêu chí 10 (thời gian tải và hiển thị trên điện thoại thật), kết nối mã hóa từ ngoài, dừng container `app` rồi xem banner sau một phiên, SC-005 và SC-006 trên máy chủ thật, SC-002 (14 phiên liên tiếp có chấm điểm và scorecard mỗi ngày), mức RAM của `web` và `proxy` bằng `docker stats`.

## Rủi ro

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| Chủ dự án chưa thêm `fastapi`, `uvicorn` nên lát F và G không làm được | Cao (về tiến độ) | Dồn logic vào lát E, kiểm được ngay. Lát A–E tự có giá trị: giải thích, scorecard, báo cáo offline. Việc cần làm ghi rõ ở đầu file |
| Báo cáo và scorecard không chạy trên máy chủ vì `run_auto` không truyền `post_steps` | Cao | Sửa ở lát C; test chạy qua `run_auto` và `sa run loop --once`; test trong `test_cli_run_loop.py` kiểm có dòng `pipeline_runs` bước `report` |
| Mật khẩu, khóa API hay khóa ký lọt vào log, mã, tài liệu | Cao | Chỉ lưu bản băm; nhập mật khẩu ẩn; test quét mở rộng; `detect-secrets`; `.env` mode 600 và nằm trong `.gitignore`, `.dockerignore` |
| Chữ ký phiên tự viết có lỗi | Trung bình | Dùng đúng HMAC-SHA256 và `hmac.compare_digest`; token chỉ chứa tên người dùng và hạn; test giả mạo, hết hạn, đổi khóa. Một người dùng, bề mặt nhỏ |
| Trang chậm hơn 2 giây vì banner `collect_health` đọc cả lịch sử giá để tìm ngày mới nhất | Trung bình | Chỉ xét từ phiên hoàn tất gần nhất; đo số truy vấn; nếu vượt ngân sách thì thêm truy vấn `MAX(date)` cho từng mã thay vì nạp cả bảng giá |
| RAM máy chủ dùng chung chỉ khoảng 2,4 GiB, thêm `web` và `proxy` làm hết bộ nhớ | Trung bình | Không vẽ hình lúc xem; `mem_limit` nhỏ cho hai service; đo `docker stats` lúc nghiệm thu; Caddy bản cố định, nhẹ |
| Chứng chỉ tự ký làm trình duyệt điện thoại báo không tin cậy | Trung bình | Tài liệu nêu rõ; có tên miền thì dùng chế độ tự xin chứng chỉ; đường hầm SSH luôn dùng được |
| Dải kỳ vọng sai vì backtest khác model spec hoặc quá cũ | Trung bình | Chỉ vẽ khi `model_spec_version` trùng; ghi `backtest_run_id` vào snapshot; không có thì nói rõ, không đoán |
| Người đọc hiểu scorecard nhầm khi mẫu nhỏ | Trung bình | Dưới 30 mẫu hiệu dụng thì “chưa đủ mẫu” và không tô màu; luôn hiện khoảng tin cậy và chênh lệch so với baseline |
| Giải thích tiếng Việt và tiếng Anh lệch nhau hoặc lệch nhãn | Trung bình | Câu mở đầu chỉ lấy từ `label`; test nhất quán theo cả ba nhãn; hai file mẫu bị kiểm cùng bộ khóa |
| Giải thích bù cho dự báo cũ dùng mẫu câu mới | Thấp | Ghi `backfilled` và `template_version`; hiển thị không phân biệt, nhưng truy ngược được |
| Báo cáo ngày và snapshot scorecard bị tạo lại, ghi đè bản cũ | Thấp | Cả hai là dữ liệu dẫn xuất, tính lại được từ dự báo và kết quả vốn bất biến; ghi ở Complexity Tracking |
| Số `7` của phiên bản schema nằm rải rác trong test | Thấp | Tìm theo `rg "\b7\b"` ở `test_migrator.py`, `test_cli_config_db.py` như đã làm ở US1 và US2 |
| Đổi tên `_Scored`, `_Resampler` làm vỡ test backtest | Thấp | Chỉ đổi tên, không đổi hành vi; chạy toàn bộ test backtest ngay sau khi đổi |
| Biểu đồ matplotlib không tương tác được như Plotly | Thấp | Chấp nhận ở đợt này; hàm vẽ tách riêng để đổi sau |

## Kiểm tra constitution và ngoại lệ

| Nguyên tắc | Đánh giá |
|---|---|
| I. Đúng thời điểm | Biểu đồ và giải thích chỉ dùng dữ liệu đến ngày `D`, có test cắt dữ liệu. Scorecard chỉ dùng kết quả đã đáo hạn. Không có học trọng số ở đợt này |
| II. Test trước | Mỗi lát bắt đầu bằng test và bước “xác nhận thất bại” trong `tasks.md`. Lát F chỉ viết test khi thư viện đã có, để không có test lỗi `ImportError` hay bị bỏ qua |
| III. Kiểm theo loại thành phần | Chỉ số scorecard so với `evaluate()` và ví dụ tính tay; adapter mới (`scorecards`, `forecasts`) có contract test; CLI và pipeline có test tích hợp với cơ sở dữ liệu tạm; không gọi mạng và không dùng giờ hệ thống |
| IV. Chất lượng mã | Ngưỡng, số cửa sổ, số mẫu tối thiểu, thời hạn phiên, số lần đăng nhập sai đều nằm trong cấu hình. Chuỗi hiển thị nằm trong file ngôn ngữ |
| V. Bằng chứng trung thực | Dự báo và kết quả chấm không đổi. Giải thích lưu bất biến. Ngoại lệ ở dưới |
| VI. Lõi độc lập | `core/explain.py` là hàm thuần nhận mẫu câu làm tham số; `web/`, `reporting/` và exporter nằm ngoài lõi; `Exporter` là port |
| Bí mật | Chỉ bản băm trong `.env`; test quét và test đường lỗi |
| Tuyên bố miễn trừ | Mọi trang, báo cáo và phản hồi có song ngữ; test duyệt `app.routes` |

**Complexity Tracking** (ngoại lệ cần chủ dự án duyệt)

| Phức tạp thêm hoặc lệch | Vì sao cần | Phương án đơn giản hơn đã cân nhắc |
|---|---|---|
| Dùng matplotlib thay Plotly (lệch chữ của F8.05) | Không thêm thư viện nặng; vẽ sẵn nên trang nhanh; báo cáo offline và dashboard dùng chung hình | Plotly: thêm phụ thuộc lớn và JavaScript, trái mục tiêu “ít JavaScript, nhẹ cho VPS” |
| `scorecard_snapshots` được thay khi dữ liệu đổi (không chỉ-thêm) | Là số liệu dẫn xuất; một snapshot mỗi ngày mỗi model spec, không phình bảng | Chỉ-thêm mỗi lần chạy: mỗi chu kỳ 30 phút sinh một dòng, khó truy “snapshot của ngày” |
| Tự viết chữ ký phiên và đọc form | Tránh thêm `itsdangerous` và `python-multipart`; logic bảo mật nằm ở lát E, kiểm được không cần framework | Dùng `SessionMiddleware` của Starlette: thêm hai thư viện, và phần xác thực khó kiểm khi chưa có framework |
| Service `proxy` (Caddy) | NFR-07 yêu cầu reverse proxy và TLS; Caddy cấu hình ngắn và tự xin chứng chỉ | Để uvicorn tự phục vụ TLS: không có tự gia hạn, không đúng chuẩn “sau reverse proxy” |
| Trợ giúp tiếng Anh viết ngay trong từng lệnh | Typer không có cơ chế dịch trợ giúp; mỗi lệnh tự nêu | Bảng dịch tập trung và vá cây lệnh `click` lúc chạy: ẩn, khó kiểm với `CliRunner` |
| Kho chỉ đọc bằng `query_only` | “Chỉ đọc” được bảo đảm cả ở tầng dữ liệu, không chỉ ở route | Chỉ dựa vào việc không viết route ghi |

---

## Phụ lục: các đợt đã xong

- **US1** (chấm điểm hằng ngày): xong, `check.py` đạt. Quy tắc chấm (đáo hạn, lợi suất theo cùng bộ sự kiện, nhãn theo ngưỡng đã lưu, ba trạng thái `ok`, `unevaluable`, `suspect`, baseline sống, chấm lại có `supersedes`) nằm trong [data-model.md](data-model.md) và [contracts/evaluation.md](contracts/evaluation.md). Bản plan đầy đủ nằm trong lịch sử git: `git log -- specs/002-daily-evaluation-dashboard/plan.md`.
- **US2** (chạy trên máy chủ): mã và test xong, `check.py` đạt (1850 test). Còn các việc chờ chủ dự án ở [tasks.md](tasks.md) và [implement-report.md](implement-report.md): nhóm phụ thuộc `deploy` với `uv lock`, nghiệm thu trên VPS thật, đích sao lưu. Plan: `git show d9d6511:specs/002-daily-evaluation-dashboard/plan.md`.
