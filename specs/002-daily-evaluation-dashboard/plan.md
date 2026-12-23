# Kế hoạch: Chấm điểm hằng ngày, dashboard và mở rộng kiểm định (Phase 2) — đợt US4

**Spec**: [spec.md](spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md) (F1.01, F1.03 phần dự phòng, F1.05 phần API, F1.06, F3.04) · **Constitution**: [constitution.md](../../.specify/memory/constitution.md)

## Ghi chú về phạm vi và spec

**Phạm vi plan này: chỉ User Story 4 (US4) — có nguồn dữ liệu thứ hai (FR-020 đến FR-024).** US5 và US6 lập plan riêng, theo thứ tự US5 → US6.

**Trạng thái các đợt trước**

| Đợt | Trạng thái |
|---|---|
| US1, US2 | Xong |
| US3 lát A–E (giải thích, scorecard, báo cáo ngày, trợ giúp tiếng Anh, lớp web không cần framework) | Xong |
| US3 lát F–G (FastAPI, `sa serve`, container `web`, `proxy`) | **Vẫn bị chặn**: `fastapi` và `uvicorn` chưa có trong `pyproject.toml` và `uv.lock` (đã kiểm ngày 2026-12-23). Plan đầy đủ của lát F–G: `git show 633a7ac:specs/002-daily-evaluation-dashboard/plan.md` |

US4 **không phụ thuộc** lát F–G, nên làm tiếp được. Khi lát F làm xong, `GET /api/data-status` đọc bảng `reconciliation_results` của đợt này; đợt này chỉ bảo đảm dữ liệu đã nằm trong bảng đó.

**Spec không mâu thuẫn với constitution, `requirements.md` hay `features.md` ở mức chặn việc lập plan.** Có 9 chỗ spec chưa rõ hoặc phụ thuộc quyết định bên ngoài. Plan chọn cách xử lý dưới đây. Chủ dự án đổi ý thì sửa plan, không cần sửa spec.

| # | Chỗ chưa rõ | Cách plan xử lý |
|---|---|---|
| 1 | **Nguồn thứ hai chưa được chọn.** Spec giao việc này cho một khảo sát ngắn và cần chủ dự án xác nhận trước khi bắt đầu US4. Step plan không có mạng để khảo sát. | Plan **không chọn nguồn**. Lát A–D làm bằng nguồn giả, kiểm được hoàn toàn trên máy phát triển. Lát E1 (hạ tầng HTTP dùng chung) làm được. **Lát E2 (adapter cụ thể) bị chặn** đến khi khảo sát xong và chủ dự án xác nhận (xem “Việc chờ chủ dự án”). |
| 2 | Spec nói “ngưỡng chất lượng” (FR-024) nhưng không có số. | Đặt mặc định trong cấu hình `quality.gate`: xét 20 phiên gần nhất, không có lỗi mức `ERROR`, tỷ lệ phiên thiếu tối đa 10%. Đây là giá trị khởi điểm, chưa hiệu chỉnh; đổi qua cấu hình, không đổi `model_spec_version`. |
| 3 | Spec cho ngưỡng lệch 0,5% (giá) và 5% (khối lượng) nhưng không nói bao nhiêu dòng lệch thì “không đạt”. | Thêm `max_mismatch_rate` (mặc định 2% số ngày so sánh) và `max_missing_rate` (mặc định 5% số phiên trong khoảng chung), theo `features.md` F1.06. |
| 4 | Spec không nói đối chiếu “không đạt” có chặn phân tích không. | **Không chặn**: chỉ cảnh báo và ghi vào báo cáo. Đối chiếu cho biết hai nguồn lệch nhau, không cho biết bên nào sai; nếu chặn thì một nguồn phụ lỗi sẽ làm mất dự báo vốn dựa trên nguồn chính tốt. Chỉ cổng chất lượng (FR-024) mới chặn. |
| 5 | “Nguồn chính lỗi sau khi thử lại” (FR-021) có gồm trường hợp nguồn chưa phát hành file không? | **Không.** Chỉ trạng thái `failed` mới chuyển sang nguồn dự phòng. `not_published` vẫn là `waiting` như hiện nay, vì CafeF phát hành muộn là chuyện bình thường. |
| 6 | Nguồn dự phòng có thể thiếu file giá điều chỉnh, chỉ số VN30 hoặc sự kiện (tiêu chí 5). Hệ thống hiện đọc ba loại file này từ cùng một nguồn. | Phiên lấy từ nguồn dự phòng chỉ có phần dữ liệu nguồn đó cung cấp. Phần thiếu được ghi vào `IngestReport.notes` và dòng `pipeline_runs` của bước `ingest`; không dừng. Quy tắc `Q_FILE_DATE_GAP` có thể báo WARN cho phiên đó đến khi CafeF phát hành file đầy đủ lịch sử (file CafeF chứa toàn bộ lịch sử nên tự lấp chỗ trống). |
| 7 | Khi CafeF phát hành lại, giá của phiên đã lấy từ nguồn dự phòng có thể bị thay. Hiện `merge_bars` coi đó là “nguồn sửa giá” (`source_revision`). Đợt US6 (FR-036) dùng đúng loại này để đánh dấu kết quả “nghi vấn”, nên đổi nguồn không được lẫn vào đó. | Thêm lý do `source_switch` cho trường hợp dòng cũ và dòng mới đến từ hai nguồn khác nhau. Cần sửa ràng buộc `CHECK` của `daily_bars_history` (xem phần Dữ liệu). |
| 8 | FR-022 chỉ yêu cầu “nên” lấy sự kiện doanh nghiệp từ nguồn mới. | Làm phần dùng chung ở lát D, kiểm bằng nguồn giả: ưu tiên nhập tay, rồi nguồn ngoài, rồi suy ra; xung đột được báo cáo. Chỉ bật cho nguồn thật nếu khảo sát cho thấy nguồn đó có sự kiện. |
| 9 | Hợp đồng plugin `datasource` (`docs/plugins.md`) cố định các tham số khởi tạo. Adapter API cần danh sách mã mà `fetch(session)` không truyền. | `symbols` là phụ thuộc **tùy chọn**: `AppContext.data_source` chỉ truyền nó cho adapter nào khai báo tham số này. Plugin hiện có không phải sửa. |

**Việc chờ chủ dự án** (chặn lát E2 và nghiệm thu; không chặn lát A–D, E1)

1. Chạy khảo sát nguồn theo mục “Lát E2” rồi **xác nhận nguồn được chọn**. Nếu nguồn cần tài khoản hoặc khóa API, chủ dự án tự tạo và đặt vào `.env` trên máy chủ (biến `SA_DATA_SOURCE__<ID>__API_KEY`); khóa không được đưa vào mã, cấu hình, log hay tài liệu (FR-009).
2. Nghiệm thu thủ công trên dữ liệu thật (mục cuối phần kiểm thử).
3. Chạy `uv run python scripts/check.py` (khoảng 27 phút, vượt giới hạn của step implement) và so số test với mốc cuối của đợt US3. Thay đổi chưa commit ở `scripts/check.py` (thêm `-n auto`) là của chủ dự án, plan này không đụng vào.
4. (Tồn đọng của US3) `uv add fastapi uvicorn` và `uv lock`, nếu muốn mở khóa lát F–G.

## Cách tiếp cận

Chia US4 thành 5 lát theo thứ tự giá trị độc lập. Mọi điểm cắm vào hệ thống hiện có (điều phối nạp dữ liệu, kiểm tra chất lượng, cảnh báo) làm trước bằng nguồn giả, để khi chủ dự án chọn xong nguồn thật thì chỉ còn viết một adapter. Cách này tránh để toàn bộ đợt chờ một quyết định bên ngoài.

| Lát | Nội dung | Yêu cầu | Dùng được khi nào |
|---|---|---|---|
| A | Cổng chất lượng chặn phân tích, trạng thái `blocked`, cảnh báo | FR-024 | **Ngay**, không cần nguồn thứ hai: bảo vệ dự báo khỏi dữ liệu xấu của chính CafeF |
| B | Điều phối dự phòng: thử lần lượt các nguồn, ghi nguồn từng dòng, dựng lại từ nhiều nguồn | FR-021 | Khi có nguồn thật (lát E2) |
| C | Đối chiếu giữa các nguồn: `sa reconcile`, bước phụ `reconcile`, báo cáo, cảnh báo | FR-023 | Khi có nguồn thật |
| D | Hợp nhất sự kiện doanh nghiệp từ nguồn ngoài, báo cáo xung đột | FR-022 | Khi có nguồn thật có sự kiện |
| E | E1: hạ tầng HTTP dùng chung (giới hạn tần suất, thử lại, gói phản hồi thành file thô). E2: adapter cụ thể sau khảo sát | FR-020 | E1 ngay; E2 sau khi chủ dự án xác nhận |

**Các quyết định chính và lý do**

| Việc | Chọn | Lý do |
|---|---|---|
| Dữ liệu API đi qua hệ thống thế nào | Mỗi phiên, mỗi loại dữ liệu (`raw`, `index`) là **một file JSON gộp** lưu vào kho thô, đúng như file CafeF | Giữ nguyên `RawStore`, `RawFileSet` và bộ nạp hiện có. Kho thô nằm trong phạm vi sao lưu (US2) nên dựng lại không cần mạng (FR-109) |
| Nơi chuyển sang dự phòng | Hàm `fetch_with_fallback` ở tầng điều phối (`pipeline/ingest.py`), không phải adapter bọc adapter | Phải biết nguồn nào đã trả file để chọn đúng bộ đọc và ghi đúng `source` cho từng dòng (tiêu chí 1) |
| Đối chiếu đọc từ đâu | Từ **kho thô** của từng nguồn, chỉ loại `raw` (giá gốc); không đọc `daily_bars` | `daily_bars` mỗi ngày chỉ giữ một nguồn. Chỉ so giá gốc nên khác quy ước điều chỉnh không gây lệch giả (tiêu chí 6) |
| Đối chiếu chạy khi nào | Bước phụ `reconcile` mỗi ngày, trước `monitor`; so 20 phiên gần nhất | Nhờ kho thô nhớ phần đã tải, mỗi ngày chỉ gọi thêm phần mới (FR-020). `monitor` đọc kết quả để cảnh báo |
| Cổng chất lượng đặt ở đâu | Lúc phân tích (`pipeline/analyze.py`), tính bằng hàm thuần từ `data_quality_issues` của lần `quality` gần nhất | Tái dùng quy tắc F3.02 sẵn có; không thêm bước mới. Chỉ áp cho dự báo hằng ngày, **không áp cho backtest** (xem Rủi ro) |
| Phiên bị chặn có tính là “đã xong”? | Có (coi như bỏ qua vì lý do không đổi trong phiên) | Lý do (lỗi nằm trong 20 phiên gần nhất) không mất đi khi thử lại. Nếu không, vòng lặp 30 phút chạy lại cả ngày và sinh thêm cảnh báo `pipeline_failed` trùng với `quality_blocked` |
| Số migration | Một file `0009` cho mọi thay đổi bảng của đợt | Một lần nâng phiên bản schema (8 thành 9) |

## File sẽ thêm／sửa

**Lát A — cổng chất lượng (FR-024)**

- `src/stock_analysis/adapters/storage/sqlite/migrations/0009_sources.sql` — thêm: dựng lại `pipeline_runs` (thêm trạng thái `blocked`) và `alerts` (thêm ba loại cảnh báo) bằng cách tạo bảng mới, chép dữ liệu, xóa bảng cũ, đổi tên, tạo lại index. Các lát sau thêm phần của mình vào cùng file.
- `src/stock_analysis/core/models.py` — sửa: `RunStatus` thêm `blocked`; `AlertKind` thêm `quality_blocked`, `source_fallback`, `reconcile_failed`.
- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `specs/001-trend-forecast-poc/contracts/config.md` — sửa: `QualityConfig.gate` (`enabled`, `lookback_sessions`, `max_error_issues`, `max_missing_rate`). Test `test_default_yaml_is_valid_and_matches_the_contract` đòi ba nơi khớp từng khóa.
- `src/stock_analysis/core/quality/gate.py` — thêm: hàm thuần `gate_reasons(issues, sessions, as_of, settings)` trả danh sách lý do (rỗng nghĩa là được qua). Chỉ xét vấn đề có ngày không sau `as_of`.
- `src/stock_analysis/pipeline/analyze.py` — sửa: sau khi `freshness` đạt, gọi cổng; không đạt thì mã có `status = blocked`, không sinh dự báo, dòng `pipeline_runs` bước `analyze` ghi `blocked` kèm lý do. Các mã khác vẫn chạy.
- `src/stock_analysis/pipeline/session_state.py` — sửa: mã có dòng `analyze` là `blocked` trong phiên thì tính là đã xong (`settled_skip`).
- `src/stock_analysis/pipeline/monitor.py` — sửa: thêm điều kiện `quality_blocked` (mỗi mã một cảnh báo), tự đóng khi mã hết bị chặn; thêm ba loại mới vào `AUTO_CLOSE_KINDS`.
- `src/stock_analysis/reporting/daily_report.py` — kiểm tra lý do bị chặn có hiện ở mục “mã không có dự báo”; sửa nếu chưa (FR-013, tiêu chí 3).

**Lát B — điều phối dự phòng (FR-021)**

- `src/stock_analysis/core/bar_merge.py` — sửa: `merge_bars` ghi lý do `source_switch` khi nguồn của dòng cũ khác nguồn của dòng mới, kèm cảnh báo riêng (“Đổi nguồn”), không lẫn với “Nguồn sửa giá”.
- `src/stock_analysis/pipeline/ingest.py` — sửa: thêm `fetch_with_fallback(sources, session)` trả nguồn đã dùng, kết quả và danh sách lần thử (nguồn, trạng thái, lý do). `IngestReport` thêm `source_id`, `attempts`, `notes`. `load_file_sets` nhận thêm `readers` (nguồn theo `id`) để mỗi bộ file được đọc bằng đúng bộ đọc của nguồn đã tạo ra nó. `record_runs` ghi nguồn đã dùng và phần thiếu vào `message`.
- `src/stock_analysis/pipeline/daily.py`, `pipeline/auto.py`, `pipeline/rerun.py` — sửa: nhận thêm `fallbacks: Sequence[MarketDataSource] = ()` (giữ `source` là nguồn chính, nên không đổi chữ ký cũ).
- `src/stock_analysis/pipeline/reprocess.py` — sửa: không chọn `--source` thì dựng lại từ file của **mọi nguồn**, theo thứ tự thời điểm tải, mỗi file đọc bằng đúng nguồn của nó. Kết quả phải giống lần nạp ban đầu.
- `src/stock_analysis/cli/composition.py` — sửa: thêm `AppContext.fallback_sources()`; `data_source()` chỉ truyền `symbols` cho adapter khai báo tham số này (bảng, dòng 9); kiểm tra `data_source.fallback` trỏ tới plugin có thật (đã có sẵn).
- `src/stock_analysis/cli/commands/ingest.py`, `run.py`, `rerun.py`, `reprocess.py` — sửa: truyền nguồn dự phòng; `sa ingest --source ID` ép dùng một nguồn; bản tóm tắt in nguồn đã dùng và phần thiếu.
- `src/stock_analysis/adapters/datasource/csv_cafef.py` — không sửa chức năng; `tests/helpers/scripted_source.py` — thêm nguồn giả có thể giả lập `failed`, `not_published`, thiếu chỉ số, thiếu file giá điều chỉnh.
- `docs/plugins.md` — sửa: tham số tùy chọn `symbols` của adapter nguồn giá.

**Lát C — đối chiếu giữa các nguồn (FR-023)**

- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `contracts/config.md` — sửa: mục `reconcile` (`enabled`, `window_sessions`, `close_rel_tol`, `volume_rel_tol`, `max_mismatch_rate`, `max_missing_rate`).
- `src/stock_analysis/core/models.py` — sửa: thêm `ReconcileResult` (bất biến) và `ReconcileRow`.
- `src/stock_analysis/core/reconcile.py` — thêm: hàm thuần `compare(a, b, sessions, settings)`. Chỉ so trong khoảng hai nguồn cùng có dữ liệu. Tách riêng “ngày chỉ có ở một nguồn” với “giá đóng cửa lệch” và “khối lượng lệch”; kết luận `PASS`, `FAIL`, hoặc `NO_DATA` (không có ngày chung); giữ 20 dòng lệch lớn nhất.
- `src/stock_analysis/core/ports.py` — sửa: thêm `ReconcileRepository` (`save_results`, `latest_results`).
- `src/stock_analysis/adapters/storage/sqlite/reconciliations.py` — thêm: `SqliteReconciliations`; `repository.py` — sửa: ghép vào kho.
- `src/stock_analysis/adapters/storage/sqlite/migrations/0009_sources.sql` — sửa: thêm bảng `reconciliation_results`.
- `src/stock_analysis/pipeline/reconcile.py` — thêm: `run_reconcile(...)`: (tùy chọn) nhờ từng nguồn bảo đảm kho thô có dữ liệu, đọc file `raw` mới nhất phủ từng ngày, so, lưu kết quả, ghi báo cáo. Lỗi của một mã hoặc một nguồn không làm hỏng mã khác.
- `src/stock_analysis/reporting/reconcile_report.py` — thêm: báo cáo `reports/reconcile/<run_id>.md` (số ngày so, số ngày thiếu mỗi bên, số dòng lệch, tỷ lệ, kết luận, 20 dòng lệch lớn nhất); có tuyên bố miễn trừ.
- `src/stock_analysis/cli/commands/reconcile.py` — thêm: `sa reconcile [--symbols] [--sources a,b] [--from] [--to] [--fetch] [--json]`, có trợ giúp tiếng Anh. Không có `--fetch` thì chỉ đọc kho thô, không gọi mạng.
- `src/stock_analysis/pipeline/steps.py` — sửa: thêm bước phụ `reconcile` vào `STEP_ORDER` và `POST_STEP_NAMES`, đứng trước `monitor`.
- `src/stock_analysis/cli/composition.py` — sửa: `post_steps()` thêm `reconcile` khi `reconcile.enabled` và có ít nhất một nguồn dự phòng. Chạy bù (`notify = False`) chỉ so dữ liệu đã có trong kho thô, không gọi mạng.
- `src/stock_analysis/pipeline/monitor.py` — sửa: điều kiện `reconcile_failed` (mỗi mã một cảnh báo, theo kết quả mới nhất) và `source_fallback` (phiên gần nhất có file thô từ nguồn không phải nguồn chính).

**Lát D — sự kiện doanh nghiệp từ nguồn ngoài (FR-022)**

- `src/stock_analysis/core/adjustment/merge.py` — sửa: `merge_actions(manual, inferred, *, external=None, ...)`. Thứ tự ưu tiên: nhập tay, rồi nguồn ngoài, rồi suy ra. Cùng `(mã, ngày, loại)` mà khác số liệu thì dùng bản nhập tay và thêm cảnh báo xung đột nêu cả hai giá trị. Sự kiện ngoài thay sự kiện suy ra cùng ngày.
- `src/stock_analysis/core/adjustment/actions_hash.py` — sửa: băm cả sự kiện từ nguồn ngoài, để sự kiện mới làm bước `quality` và `adjust` bị coi là cũ và chạy lại.
- `src/stock_analysis/pipeline/actions.py` — sửa: `ActionSources` thêm `external: CorporateActionSource | None`; `load_actions` truyền xuống `merge_actions` và gom cảnh báo xung đột vào báo cáo điều chỉnh.
- `src/stock_analysis/reporting/adjustment_report.py` — sửa: mục “xung đột nguồn” (chỉ khi có).
- `src/stock_analysis/cli/composition.py` — sửa: dựng `external` khi nguồn đang bật khai báo có sự kiện; không có thì `None` và ghi rõ “nguồn không có sự kiện” (tiêu chí 5).

**Lát E — nguồn thứ hai (FR-020)**

*E1 — hạ tầng dùng chung (không phụ thuộc nguồn nào)*

- `src/stock_analysis/adapters/datasource/http_client.py` — thêm: `RateLimitedClient` bọc `httpx.Client`: giới hạn `requests_per_minute` (token bucket, đồng hồ tiêm vào), timeout, thử lại có chờ tăng dần cộng nhiễu với lỗi tạm thời (timeout, 5xx, 429), không thử lại lỗi vĩnh viễn (4xx khác), dừng ngay khi bị từ chối (403, 429 vượt số lần), `User-Agent` chung chung `stock-analysis`, log mỗi lần gọi (mã, khoảng ngày, số dòng, thời gian, số lần thử).
- `src/stock_analysis/adapters/datasource/api_envelope.py` — thêm: định dạng file JSON gộp cho một phiên (mã, khoảng ngày, dòng giá, đơn vị đã quy về đồng và cổ phiếu) và hàm đọc ngược thành `BarBatch`; nội dung xác định (không chứa thời điểm), nên cùng dữ liệu thì cùng mã băm và kho thô không lưu trùng.
- `src/stock_analysis/adapters/datasource/api_window.py` — thêm: hàm thuần chọn khoảng ngày cần gọi cho từng mã: bỏ phiên đã đóng và đã có trong kho thô, luôn gọi lại `refetch_sessions` phiên gần nhất và phiên chưa có (FR-111, FR-902).
- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `contracts/config.md` — sửa: `data_source.refetch_sessions` (mặc định 5).

*E2 — adapter cụ thể (bị chặn đến khi chủ dự án xác nhận nguồn)*

- `specs/002-daily-evaluation-dashboard/research-source.md` — thêm: kết quả khảo sát. Mỗi nguồn ứng viên ghi: miễn phí thật không (chấp nhận tài khoản miễn phí tại công ty chứng khoán, theo `docs/review.md` mục 4 D1), có API trực tiếp không (không cài gói mã đóng lên máy chủ), có giá gốc và đơn vị gì, có khối lượng, chỉ số VNINDEX, VN30 và sự kiện doanh nghiệp không, giới hạn tần suất, điều khoản sử dụng (NFR-11), có cần OTP hay đăng nhập tương tác không (không chạy tự động được thì loại), độ dài lịch sử. Kết luận kèm lý do để chủ dự án xác nhận.
- `src/stock_analysis/adapters/datasource/<id>.py` — thêm: adapter cài `MarketDataSource` bằng E1; đăng ký `register_datasource`; mọi phụ thuộc vào thư viện hay API của nguồn nằm trọn trong file này. Khai báo rõ phần nó không có (chỉ số, giá điều chỉnh, sự kiện).
- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `contracts/config.md` — sửa: cấu hình của nguồn (`base_url`, `requests_per_minute`, `timeout_seconds`, `max_attempts`, `backoff_base_seconds`); khóa API **không** nằm trong `default.yaml`, chỉ đến từ biến môi trường `SA_DATA_SOURCE__<ID>__API_KEY`.
- `tests/fixtures/<id>/` — thêm: mẫu phản hồi thô của nguồn làm fixture cho contract test.
- `deploy/server.env.example`, `src/stock_analysis/ops/deploy/settings.py` — sửa (chỉ khi nguồn cần khóa): thêm **tên** biến, không có giá trị; đăng ký giá trị với bộ che bí mật.

**Tài liệu**

- `docs/operations.md` — sửa: mục “Nguồn dữ liệu”: bật nguồn dự phòng, đặt khóa vào `.env`, đọc cảnh báo `source_fallback`, `reconcile_failed`, `quality_blocked`, chạy `sa reconcile` tay.
- `specs/002-daily-evaluation-dashboard/data-model.md` — sửa: ba thay đổi bảng, bảng `reconciliation_results`, quy tắc cổng.
- `specs/002-daily-evaluation-dashboard/contracts/sources.md` — thêm: khung báo cáo và JSON của `sa reconcile`, mã thoát, ba loại cảnh báo mới, khung file JSON gộp của nguồn API.
- `specs/002-daily-evaluation-dashboard/quickstart.md`, `CHANGELOG.md` — sửa.

## Dữ liệu／giao diện thay đổi

**Migration `0009_sources.sql`** (phiên bản schema 8 thành 9). SQLite không sửa được ràng buộc `CHECK`, nên ba bảng sau được dựng lại và **giữ nguyên mọi dòng**.

| Bảng | Thay đổi | Ghi chú |
|---|---|---|
| `pipeline_runs` | `status` thêm `blocked` | Không bảng nào tham chiếu tới bảng này |
| `alerts` | `kind` thêm `quality_blocked`, `source_fallback`, `reconcile_failed`; tạo lại index duy nhất `alerts_one_open` | Cảnh báo trùng vẫn được gom bằng chỉ mục này |
| `daily_bars_history` | `reason` thêm `source_switch`; tạo lại `daily_bars_history_by_symbol` | Dòng cũ giữ lý do cũ |
| `reconciliation_results` (mới) | `run_id`, `symbol`, `source_a`, `source_b`, `date_from`, `date_to`, `sessions`, `compared`, `only_a`, `only_b`, `close_mismatch`, `volume_mismatch`, `missing_rate`, `mismatch_rate`, `verdict` (`PASS`, `FAIL`, `NO_DATA`), `worst` (JSON, tối đa 20 dòng), `thresholds` (JSON), `created_at`. Khóa chính `(run_id, symbol, source_a, source_b)` | Chỉ-thêm: trigger chặn sửa và xóa, giống `forecast_explanations` |

**Quy tắc cổng chất lượng**

- Với mã tại ngày `as_of`, lấy các vấn đề `data_quality_issues` của lần `quality` gần nhất, chỉ xét ngày nằm trong `lookback_sessions` phiên cuối tính đến `as_of`.
- Bị chặn khi số vấn đề mức `ERROR` vượt `max_error_issues`, hoặc tỷ lệ phiên thiếu (`Q_MISSING_DAY`) vượt `max_missing_rate`. Lý do ghi rõ quy tắc, ngày và số liệu.
- Thứ tự kiểm: lý do từ dữ liệu (tạm ngừng, thiếu lịch sử, không có giá) rồi lý do chưa kiểm tra (`freshness`) rồi cổng. Cổng chỉ chạy khi hai bước trước đã qua, vì dữ liệu `quality` phải còn mới thì mới đáng tin.
- `enabled: false` tắt cổng, trả về hành vi cũ.

**Quy tắc đối chiếu**

- Khoảng so = giao của khoảng dữ liệu hai nguồn, cắt theo `window_sessions` (hoặc `--from`, `--to`). Ngày chỉ có ở một nguồn **ngoài** khoảng của nguồn kia không bị tính là thiếu.
- Một ngày “lệch giá” khi `|close_a − close_b| / close_a > close_rel_tol`; “lệch khối lượng” khi vượt `volume_rel_tol`. Chỉ dùng giá gốc (dataset `raw`).
- `FAIL` khi `mismatch_rate > max_mismatch_rate` hoặc `missing_rate > max_missing_rate`. Mỗi lần so lưu cả ngưỡng đã dùng để kết quả cũ vẫn đọc được khi ngưỡng đổi.

**Cấu hình mới** (đều có mặc định; chỉ đổi `config_version`, **không đổi `model_spec_version`**, có test kiểm):

```yaml
data_source:
  primary: csv_cafef
  fallback: []            # ví dụ: [<id nguồn thứ hai>] sau khi chủ dự án xác nhận
  refetch_sessions: 5
quality:
  gate: {enabled: true, lookback_sessions: 20, max_error_issues: 0, max_missing_rate: 0.10}
reconcile:
  enabled: true           # chỉ chạy khi có ít nhất một nguồn dự phòng
  window_sessions: 20
  close_rel_tol: 0.005
  volume_rel_tol: 0.05
  max_mismatch_rate: 0.02
  max_missing_rate: 0.05
```

**CLI mới hoặc đổi**: `sa reconcile`; `sa ingest --source ID`; `sa run daily --steps` và `sa rerun` nhận thêm bước `reconcile`; trạng thái `blocked` xuất hiện ở `sa analyze` và `sa run daily` (`--json` và bảng). Trợ giúp mọi lệnh và tùy chọn mới có tiếng Anh (FR-018). Chi tiết ở `contracts/sources.md`.

**Cảnh báo mới** (chủ thể là gì thì gom theo đó, mỗi điều kiện một cảnh báo đang mở):

| Loại | Chủ thể | Khi nào | Tự đóng |
|---|---|---|---|
| `quality_blocked` | Mã | Dòng `analyze` mới nhất của mã là `blocked` | Khi mã không còn bị chặn |
| `source_fallback` | Phiên | Phiên gần nhất có file thô từ nguồn không phải nguồn chính | Khi sang phiên mới mà nguồn chính phục hồi |
| `reconcile_failed` | Mã | Kết quả đối chiếu mới nhất của mã là `FAIL` | Khi kết quả mới nhất là `PASS` |

## Cách kiểm thử

Test viết trước mã (constitution II), theo thứ tự lát; mỗi lát có task “xác nhận thất bại” trong `tasks.md`. Không test nào gọi mạng hay dùng giờ hệ thống: nguồn giả, `httpx.MockTransport`, đồng hồ giả.

**Ánh xạ tiêu chí chấp nhận của US4**

| Tiêu chí | Cách kiểm |
|---|---|
| 1. Nguồn chính lỗi, dùng dự phòng, từng dòng ghi đúng nguồn | `tests/unit/test_fetch_with_fallback.py`: `failed` thì chuyển sang nguồn kế, thứ tự theo cấu hình, ghi mọi lần thử; `not_published` thì **không** chuyển; mọi nguồn đều lỗi thì `failed` kèm lý do của từng nguồn. `tests/integration/test_ingest_fallback.py`: sau nạp, cột `source` của từng dòng `daily_bars` là nguồn thật sự trả file; `sa ingest --source` |
| 2. Tách “thiếu ngày” và “lệch giá”, đạt hoặc không theo ngưỡng | `tests/unit/test_reconcile.py` (hàm thuần, dữ liệu có ngày thiếu và giá lệch cố ý, số tính tay), `tests/integration/test_reconcile_usecase.py`, `tests/integration/test_cli_reconcile.py`, `tests/unit/test_reconcile_report.py` |
| 3. Mã có lỗi nghiêm trọng gần đây: không dự báo, báo cáo nêu lý do, mã khác vẫn chạy | `tests/unit/test_quality_gate.py` (biên: đúng ngưỡng, ngoài `lookback`, vấn đề sau `as_of` bị bỏ qua, `enabled: false`); `tests/integration/test_analyze_gate.py` (không có `Forecast`, dòng `blocked` kèm lý do, 4 mã còn lại có dự báo); `tests/unit/test_daily_report.py` (lý do hiện trong báo cáo ngày) |
| 4. Nhập tay và nguồn ngoài khác nhau: dùng nhập tay, báo xung đột | `tests/unit/test_merge_actions.py` mở rộng: nhập tay thắng, cảnh báo nêu cả hai số liệu; sự kiện ngoài thay sự kiện suy ra; `tests/unit/test_actions_hash.py`: sự kiện ngoài đổi thì băm đổi |
| 5. Thiếu chỉ số hoặc sự kiện: ghi phần thiếu, không dừng | `test_ingest_fallback.py` với nguồn giả không có chỉ số, không có giá điều chỉnh: `notes` nêu đúng phần thiếu, mã thoát không phải lỗi; `ActionSources.external = None` chạy bình thường |
| 6. Khác quy ước điều chỉnh: so trên giá gốc | `test_reconcile.py`: hai nguồn có file giá điều chỉnh khác nhau nhưng giá gốc giống nhau thì `PASS`; thay đổi giá điều chỉnh không đổi kết luận |

**Kiểm thêm**

- **FR-020 / F1.01** (`tests/unit/test_http_client.py`, `test_api_window.py`, `test_api_envelope.py`): 429 hoặc timeout thì thử lại đúng số lần với thời gian chờ tăng dần, vượt thì lỗi nêu mã và khoảng ngày; không vượt `requests_per_minute` (đồng hồ giả); gọi hai lần cùng khoảng ngày cũ thì lần hai không có yêu cầu mạng; phiên chưa có ở lần đầu thì lần sau vẫn gọi và lấy được; cùng dữ liệu cho cùng mã băm. Adapter cụ thể (E2): contract test với fixture thô: đúng schema chuẩn, đúng đơn vị đồng và cổ phiếu, `source` và `ingested_at` đầy đủ.
- **Bất biến dữ liệu cũ** (`tests/contract/test_migrator_0009.py`): tạo cơ sở dữ liệu ở phiên bản 8 có dòng ở ba bảng, nâng lên 9, mọi dòng còn nguyên; ràng buộc mới nhận giá trị mới và vẫn từ chối giá trị lạ; `alerts_one_open` còn hiệu lực; `reconciliation_results` chặn sửa và xóa. Sửa `test_migrator.py`, `test_cli_config_db.py` (tìm mọi chỗ ghi cứng số 8).
- **Đổi nguồn không phải “nguồn sửa giá”** (`tests/unit/test_bar_merge.py`): dòng cũ từ nguồn dự phòng, dòng mới từ CafeF khác giá thì `source_switch`, không có cảnh báo “Nguồn sửa giá”; cùng nguồn khác giá thì vẫn `source_revision`.
- **Dựng lại nhiều nguồn** (`tests/integration/test_reprocess_multisource.py`): một phiên lấy từ dự phòng, hôm sau CafeF phủ lên; xóa `daily_bars`, `reprocess` chỉ từ kho thô cho đúng `daily_bars` và `daily_bars_history` như trước.
- **Vòng lặp tự động** (`tests/unit/test_auto_decision.py`, `tests/integration/test_cli_run_loop.py`): mã bị chặn không làm `sa run loop` chạy lại cả ngày, không sinh `pipeline_failed`; vẫn đúng một cảnh báo `quality_blocked`.
- **Cảnh báo** (`tests/integration/test_monitor_usecase.py` mở rộng): mỗi tình huống mới đúng một cảnh báo, chạy lại không sinh trùng, hết điều kiện thì tự đóng.
- **Bước phụ `reconcile`** (`tests/unit/test_steps.py`, `tests/integration/test_reconcile_step.py`): đứng trước `monitor`; không bật khi không có nguồn dự phòng; lỗi bước này không làm mất dự báo đã lưu và không đổi `DailyResult.status`; chạy bù không gọi mạng.
- **Cấu hình** (`tests/unit/test_config_schema.py`): giá trị mặc định, từ chối số âm, ngưỡng ngoài `(0, 1]`, `fallback` trùng `primary`; `model_spec_version` không đổi.
- **Plugin cũ không vỡ** (`tests/unit/test_composition_sources.py`): adapter không khai báo `symbols` vẫn được dựng như trước; adapter có khai báo thì nhận danh sách mã.
- **Kiến trúc** (`test_architecture.py`): `core/reconcile.py` và `core/quality/gate.py` không import `reporting/`, adapter hay `httpx`; chỉ file adapter được import thư viện của nguồn.
- **Trợ giúp tiếng Anh** (`test_cli_help.py`): `sa reconcile` và tùy chọn mới thiếu phần “EN:” thì thất bại.
- **Bí mật** (`tests/unit/test_no_server_credentials.py`, chỉ khi E2 cần khóa): khóa mẫu không xuất hiện trong log, thông báo lỗi, `config_versions.snapshot` (bộ che `config/version.py` đã che khóa tên `api_key`), file tạo ra; `server.env.example` chỉ có tên biến.
- **Hiệu năng (SC-008)** (`tests/integration/test_evaluate_performance.py` mở rộng): pipeline 5 mã với bước `reconcile` bật và nguồn giả vẫn dưới 5 phút; số yêu cầu mạng mỗi ngày của bước `reconcile` là O(số mã), không phải O(số mã × số phiên).
- **Không đổi hành vi cũ**: `fallback: []` và không có nguồn thứ hai thì mọi test hiện có xanh, pipeline chạy y như trước. Cổng chất lượng mặc định bật nên các test dùng dữ liệu có lỗi mức `ERROR` cố ý phải được rà soát (liệt kê trong `tasks.md`).
- **Chất lượng mã**: `uv run python scripts/check.py` ở cuối mỗi lát (chủ dự án chạy bản đầy đủ).

**Nghiệm thu thủ công** (ghi kết quả vào `implement-report.md`, không tick thay chủ dự án; cần nguồn thật nên chỉ làm được sau E2): (a) trỏ `data_source.csv_cafef.base_url` sang địa chỉ sai trên bản chạy thử, xem phiên được lấy từ nguồn dự phòng, có cảnh báo `source_fallback`, rồi khôi phục địa chỉ đúng và xem phiên hôm sau chuyển về CafeF; (b) chạy `sa reconcile` cho 5 mã trên ít nhất 60 phiên thật và xem kết luận `PASS`, `FAIL` có hợp lý với các ngưỡng mặc định không (nếu không, đề xuất ngưỡng mới vào `implement-report.md`); (c) chạy pipeline 5 phiên liên tiếp với nguồn thật để xác nhận không vượt giới hạn tần suất; (d) kiểm điều khoản sử dụng của nguồn đã chọn (NFR-11).

## Rủi ro

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| Chủ dự án chưa xác nhận nguồn nên lát E2 không làm được; lát B–D chỉ có giá trị thật khi E2 xong | Cao (về tiến độ) | Lát A có giá trị ngay. Lát B–D và E1 làm xong bằng nguồn giả, nên khi nguồn được chọn chỉ còn viết adapter. Việc cần làm ghi rõ ở đầu file |
| Không có nguồn miễn phí nào đủ tốt (có API trực tiếp, không cần OTP, đủ lịch sử, đúng điều khoản) | Trung bình | `research-source.md` ghi lý do loại từng ứng viên. Spec cho phép tài khoản miễn phí tại công ty chứng khoán; nếu vẫn không có, đây là kết luận hợp lệ và đợt này dừng ở lát A–D, báo lại chủ dự án |
| Cổng chất lượng mặc định quá chặt, chặn nhầm mã vì một lỗi cũ | Trung bình | Chỉ xét 20 phiên cuối; lý do nêu quy tắc, ngày và số liệu; ngưỡng và `enabled` đổi qua cấu hình; báo cáo ngày và cảnh báo nói rõ để chủ dự án nhận ra ngay. Hiệu chỉnh khi có dữ liệu thật |
| Cổng áp cho dự báo hằng ngày nhưng không áp cho backtest, nên điều kiện của hai bên khác nhau | Thấp | Backtest chạy trên lịch sử và đã có kiểm tra độ mới. Áp cổng theo từng ngày lịch sử cần dữ liệu chất lượng tại đúng thời điểm, hiện không có. Ghi ở `data-model.md`; không dùng cổng để diễn giải kết quả backtest |
| Khối lượng hai nguồn khác đơn vị (cổ phiếu hay lô) hoặc giá khác đơn vị (nghìn đồng) làm đối chiếu báo lệch giả | Trung bình | Adapter phải quy về đồng và cổ phiếu (F1.01 bước 5); contract test bắt buộc kiểm đơn vị; báo cáo đối chiếu in tỷ số trung vị `close_a / close_b` để lệch đơn vị lộ ra ngay |
| Dùng dữ liệu nguồn dự phòng chất lượng thấp hơn CafeF, rồi CafeF thay lại làm kết quả đã chấm đổi | Trung bình | Lý do `source_switch` ghi rõ dòng bị thay; `input_hash` của dự báo vẫn chứng minh dự báo dùng dữ liệu nào; không sửa dự báo hay kết quả đã lưu (constitution V) |
| Phiên dự phòng thiếu file giá điều chỉnh và chỉ số, nên điều chỉnh giá và sức mạnh tương đối của phiên đó yếu hơn | Thấp | Ghi `notes`; `Q_FILE_DATE_GAP` báo; CafeF phát hành lại thì tự lấp. Dự báo hôm đó vẫn mang `input_hash` nên truy ra được |
| Nguồn API đổi định dạng hoặc ngừng | Trung bình | Mọi phụ thuộc nằm trong một file adapter; kho thô giữ phản hồi gốc; lỗi định dạng báo rõ và chuyển sang nguồn khác, không lưu vào bảng giá (F1.01 bước 6) |
| Vượt giới hạn tần suất hoặc vi phạm điều khoản làm nguồn chặn | Trung bình | Token bucket, kho thô nhớ phần đã tải, chạy bù không gọi mạng, dừng ngay khi bị từ chối, `User-Agent` chung chung; kiểm điều khoản ở khảo sát (NFR-11) |
| Dựng lại bảng SQLite làm mất dòng cũ | Trung bình | Contract test nâng cấp từ phiên bản 8 có dữ liệu; migration chạy trong một transaction (đã có sẵn ở `migrator.py`), lỗi thì hoàn tác. Chủ dự án nên sao lưu cơ sở dữ liệu trước khi nâng cấp bản chạy thật (`docs/operations.md`) |
| Khóa API của nguồn lọt vào log, cấu hình hay tài liệu | Cao | Khóa chỉ đến từ biến môi trường; `config/version.py` che mọi khóa tên `api_key`; test quét mở rộng; `detect-secrets` do chủ dự án chạy trước khi commit |
| Số `8` của phiên bản schema nằm rải rác trong test | Thấp | Tìm bằng `rg "\b8\b"` ở `test_migrator.py`, `test_cli_config_db.py`, như đã làm ở US1–US3 |
| Đổi chữ ký `load_file_sets` làm vỡ test nạp hiện có | Thấp | Tham số `readers` là tùy chọn, mặc định hành vi cũ; chạy `test_ingest.py`, `test_cli_ingest.py` ngay sau khi đổi |

## Kiểm tra constitution và ngoại lệ

| Nguyên tắc | Đánh giá |
|---|---|
| I. Đúng thời điểm | Cổng chỉ dùng vấn đề chất lượng có ngày không sau `as_of`. Đối chiếu chỉ dùng dữ liệu đã tải; giờ chốt dữ liệu vẫn xét theo lúc tải file (`closed_sessions`), nên dựng lại cho cùng kết quả |
| II. Test trước | Mỗi lát bắt đầu bằng test và bước “xác nhận thất bại” trong `tasks.md`. Lát E2 chỉ viết test khi đã có fixture thật của nguồn được chọn |
| III. Kiểm theo loại thành phần | `compare` và `gate_reasons` là hàm thuần có test số tính tay; adapter lưu trữ và adapter nguồn có contract test; pipeline và CLI có test tích hợp với cơ sở dữ liệu tạm; không gọi mạng, không dùng giờ hệ thống |
| IV. Chất lượng mã | Mọi ngưỡng, cửa sổ, tần suất, số lần thử nằm trong cấu hình. Chuỗi hiển thị của báo cáo nằm trong file ngôn ngữ nếu báo cáo song ngữ |
| V. Bằng chứng trung thực | Dự báo, kết quả chấm và `reconciliation_results` không bị sửa. Dòng giá bị thay luôn được chép vào `daily_bars_history` kèm lý do. Ngoại lệ ở dưới |
| VI. Lõi độc lập | `core/reconcile.py` và `core/quality/gate.py` là hàm thuần; mọi thứ biết đến một nguồn cụ thể nằm trong adapter; nguồn mới thêm bằng plugin, không sửa lõi |
| Bí mật | Chỉ biến môi trường; không có khóa trong `default.yaml`; test quét và test đường lỗi |

**Complexity Tracking** (ngoại lệ cần chủ dự án duyệt)

| Phức tạp thêm hoặc lệch | Vì sao cần | Phương án đơn giản hơn đã cân nhắc |
|---|---|---|
| Dựng lại ba bảng SQLite để sửa ràng buộc `CHECK` | `blocked`, ba loại cảnh báo và `source_switch` là giá trị mới của cột có ràng buộc; SQLite không có `ALTER ... CHECK` | Tái dùng `skipped` cho bị chặn và nhét lý do vào `message`: mất khả năng phân biệt, sai với F3.04. Bỏ ràng buộc `CHECK`: yếu hơn cách hiện tại ở mọi bảng khác |
| Thêm trạng thái `blocked` | F3.04 và `features.md` mục F9.01 ghi rõ trạng thái này; cần để giám sát và vòng lặp phân biệt “bị chặn vì dữ liệu” với “bỏ qua vì lý do không đổi” | Dùng `skipped`: `monitor` không cảnh báo được đúng một lần cho mỗi mã |
| Phụ thuộc tùy chọn `symbols` của adapter nguồn giá | API cần biết danh sách mã mà `fetch(session)` không truyền; không phá plugin đang có | Đổi chữ ký `fetch(session, symbols)`: phá hợp đồng plugin đã công bố ở `docs/plugins.md` |
| Đối chiếu đọc kho thô thay vì `daily_bars` | `daily_bars` chỉ giữ một nguồn mỗi ngày nên không so được | Thêm bảng giá riêng cho từng nguồn: nhân đôi dữ liệu đã có trong kho thô và phải đồng bộ |
| Cổng chất lượng không áp cho backtest | Không có dữ liệu chất lượng theo đúng thời điểm lịch sử (xem Rủi ro) | Áp cổng bằng chất lượng hiện tại cho cả quá khứ: vi phạm nguyên tắc I |

---

## Phụ lục: các đợt đã xong hoặc đang chờ

- **US1** (chấm điểm hằng ngày): xong. Quy tắc nằm ở [data-model.md](data-model.md) và [contracts/evaluation.md](contracts/evaluation.md).
- **US2** (chạy trên máy chủ): mã và test xong. Còn việc chờ chủ dự án (nhóm phụ thuộc `deploy` với `uv lock`, nghiệm thu trên máy chủ thật, đích sao lưu) ở [tasks.md](tasks.md) cũ và [implement-report.md](implement-report.md). Plan: `git show d9d6511:specs/002-daily-evaluation-dashboard/plan.md`.
- **US3 lát A–E**: xong, `ruff` và `mypy` sạch, bộ test đầy đủ do chủ dự án chạy. **Lát F–G chờ thư viện**; plan: `git show 633a7ac:specs/002-daily-evaluation-dashboard/plan.md`. Một lệch nhỏ cần sửa trong plan đó nếu mở lại: hình biểu đồ nằm ở `reports/daily/<ngày>/<lang>/figures/`, không phải `reports/daily/<ngày>/figures/`.
