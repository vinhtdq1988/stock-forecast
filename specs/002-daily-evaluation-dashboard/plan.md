# Kế hoạch: Chấm điểm hằng ngày, dashboard và mở rộng kiểm định (Phase 2) — đợt US6

**Spec**: [spec.md](spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md) (F6.04, F6.08, F11.02, F11.03, F11.06) · **Nhận xét thiết kế**: [review.md](../../docs/review.md) (H5, H6) · **Constitution**: [constitution.md](../../.specify/memory/constitution.md)

## Ghi chú về phạm vi và spec

**Phạm vi: chỉ User Story 6 (US6), từ FR-031 đến FR-038.** Hệ thống tự học lại trọng số và bộ hiệu chỉnh xác suất, nhưng chỉ dùng sau khi chủ dự án duyệt.

**Spec không có mâu thuẫn chặn việc lập plan.** Những chỗ spec để ngỏ, hoặc `features.md` cần làm khác, nằm ở bảng “Chỗ chưa rõ”.

Thuật ngữ spec chưa định nghĩa:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Mốc học `T` | Ngày cuối cùng được phép dùng để học. Nhãn biết sau `T` không được dùng |
| Brier | Sai số bình phương của xác suất so với kết quả thật. Càng nhỏ càng tốt |
| Climatology | Mốc so sánh đơn giản: luôn dự báo theo tần suất nhãn trong quá khứ |
| ECE | Độ lệch trung bình giữa xác suất đã ghi và tần suất đúng thật |
| PSI | Chỉ số đo mức khác nhau giữa hai phân phối, dùng để phát hiện drift |
| Purge | Bỏ các mẫu có khoảng chờ kết quả chồng lên phần dùng để kiểm tra |
| Trạng thái cha | Trạng thái học đang dùng khi ứng viên mới được tạo |

**Trạng thái các đợt**

| Đợt | Trạng thái | Plan cũ |
|---|---|---|
| US1, US2 | Mã xong | `git show d9d6511:specs/002-daily-evaluation-dashboard/plan.md` |
| US3 | Lát A–E xong. Lát F–G (máy chủ web) chờ thêm `fastapi`, `uvicorn` | `git show 633a7ac:…/plan.md` |
| US4 | Lát A–E1 xong. Lát E2 chờ chủ dự án chọn nguồn | `git show c8b4d62:…/plan.md` |
| US5 | Mã xong, **chưa commit** | `git show e833840:…/plan.md` |
| **US6** | **Plan này** | |

**Chỗ chưa rõ và cách xử lý**

| # | Chỗ chưa rõ | Cách plan xử lý |
|---|---|---|
| 1 | Spec không nói tự học bật hay tắt khi phát hành | `learning.enabled: false`. Bật là đổi cấu trúc mô hình, nên cần thí nghiệm và chủ dự án quyết định. Mỗi lần tái học sau đó **không** đổi `model_spec_version` (FR-035) |
| 2 | F6.04 tính hiệu quả trên xác suất thô. `review.md` H5 chỉ ra cách này gần như luôn cho kết quả âm | Tính trên xác suất đã hiệu chỉnh riêng cho từng phương pháp |
| 3 | F6.08 mặc định dùng một tham số nhiệt độ. Cách đó không dịch được tỷ lệ từng lớp như FR-032 đòi | Thêm độ lệch cho từng lớp |
| 4 | Rào chắn FR-034 chưa có số | Có mặc định ở phần Dữ liệu. Chủ dự án hiệu chỉnh trên dữ liệu phát triển và chốt khi đăng ký thí nghiệm |
| 5 | Ngưỡng PSI 0,10 và 0,25 báo giả gần như mỗi ngày (`review.md` H6) | Ngưỡng lấy từ phân vị trên dữ liệu phát triển. Chưa hiệu chỉnh thì chỉ ghi số, không cảnh báo |
| 6 | `features.md` cho duyệt riêng trọng số và bộ hiệu chỉnh | Gộp thành **một gói** duyệt cùng lúc, vì bộ hiệu chỉnh được khớp trên đầu ra của đúng bộ trọng số đó |
| 7 | Các cửa sổ 2025–2026 còn khóa nên chưa có nhãn mới để học | Lần học đầu dùng dữ liệu đến hết 2024. Khi dữ liệu học không đổi thì không tạo ứng viên mới, chỉ ghi “không có nhãn mới”. Nhờ vậy trọng số không trôi dù học lại nhiều lần trên cùng dữ liệu |
| 8 | “Không kém hơn” đo trên 60 phiên. Với h20, đó chỉ là khoảng 3 mẫu độc lập | Coi đây là kiểm tra “không hỏng”, không phải bằng chứng tốt hơn. Báo cáo ghi rõ số mẫu hiệu dụng |

**Việc chờ chủ dự án** (không chặn viết mã)

1. Commit phần US5 trước bước tasks. `tasks.md` và `implement-report.md` của US5 sẽ bị thay, và bản mới nhất chỉ có trong cây làm việc.
2. Duyệt các ngoại lệ ở “Complexity Tracking”.
3. Chạy `sa monitor calibrate` để có ngưỡng drift.
4. Đăng ký thí nghiệm, chạy backtest có tự học, rồi quyết định bật `learning`. Nên bật cùng lần triển khai lát D của US5, để dự báo thật chỉ tách model spec một lần.
5. Duyệt ứng viên đầu tiên và thử khôi phục (SC-004).
6. Chạy `uv run python scripts/check.py`.

## Cách tiếp cận

**Viết phần học thành hàm thuần, rồi cho backtest và vận hành cùng gọi.** Hàm nhận bảng tín hiệu, nhãn, mốc `T` và trạng thái cha; trả về ứng viên kèm kết quả từng rào chắn. Hàm không đọc kho và không biết ai gọi. Chọn cách này vì FR-034 đòi hai bên học giống nhau, và vì quy tắc “không dùng nhãn tương lai hay nhãn còn khóa” chỉ cần đặt ở một chỗ. Trạng thái học được lưu bất biến; việc duyệt, từ chối hay khôi phục là các sự kiện chỉ ghi thêm. Mọi thứ mặc định tắt, nên dự báo hiện tại không đổi cho đến khi chủ dự án bật.

| Lát | Nội dung | Yêu cầu | Phụ thuộc |
|---|---|---|---|
| A | Lưu trữ, mô hình dữ liệu, áp dụng trạng thái vào dự báo | FR-032, FR-034 | — |
| B | Hàm học trọng số, hiệu chỉnh, rào chắn | FR-031 đến FR-034 | A |
| C | Backtest có tự học | FR-034 | B |
| D | Bước `learn`, lệnh tái học, duyệt, khôi phục | FR-034, FR-035 | B |
| E | Nguồn sửa dữ liệu, drift, safe mode | FR-036, FR-037 | A, D |
| F | Báo cáo tuần, gói tháng, phần hiển thị dashboard | FR-038 | D, E |
| G | Tài liệu và nghiệm thu | tất cả | tất cả |

**Các quyết định chính**

| Việc | Chọn | Lý do |
|---|---|---|
| Đánh giá một phương pháp | Ước lượng tần suất nhãn theo hướng tín hiệu trên phần quá khứ, chấm Brier trên phần sau, có purge. `skill = 1 − Brier / Brier của climatology` | Đo ngoài mẫu và tránh lỗi H5 |
| Tính trọng số | Tỷ lệ với `max(0, skill)`, co về trọng số đều, rồi đưa về vùng thỏa giới hạn | Cắt rồi chia lại cho tổng có thể làm trọng số vượt giới hạn lần nữa |
| Không phương pháp nào hơn mốc | Dùng trọng số bằng nhau, bỏ qua giới hạn mức thay đổi | FR-031. Vẫn phải qua các rào chắn khác và chờ duyệt |
| Phương pháp thiếu mẫu | Giữ trọng số cũ và nói rõ | Tiêu chí 9 |
| Hiệu chỉnh | `softmax(log p / T_nhiệt + b)`, với `b` của lớp đi ngang bằng 0. Áp trước khi chọn nhãn | Dịch được tỷ lệ từng lớp. Chỉ cần `numpy` |
| Thứ tự kiểm rào chắn | Học trên phần trước 60 phiên cuối, so với trạng thái cha trên 60 phiên đó, đạt thì học lại đến `T` | Phần dùng để so không tham gia học |
| Chọn trạng thái cho một ngày | Lấy trạng thái đang duyệt tại `min(bây giờ, giờ mở cửa phiên kế tiếp)` và có `T` không sau ngày dự báo | Duyệt xong là dùng được ngay; chạy bù vẫn cho kết quả như chạy đúng ngày |
| Tốc độ | Lưu đệm tín hiệu trong `artifacts/cache/`, có dấu vân tay dữ liệu | Mỗi lần chỉ tính ngày mới. Thư mục này đã được loại khỏi sao lưu |

## File sẽ thêm／sửa

Đường dẫn bắt đầu bằng `…/` nằm trong `src/stock_analysis/`.

**Lát A — lưu trữ và áp dụng trạng thái**

- `…/adapters/storage/sqlite/migrations/0011_learning.sql` — thêm: các bảng và cột ở phần Dữ liệu.
- `…/core/learned.py` — thêm: `LearnedState`, `LearnedParams`, hàm áp bộ hiệu chỉnh, hàm chọn trạng thái hiện hành.
- `…/core/models.py` — sửa: `Forecast` nhận `calibrated`, `safe_mode`, `learned_state_version`; thêm loại cảnh báo mới.
- `…/core/ports.py` — sửa: thêm `LearnedStateRepository`, `MonitorRepository`.
- `…/adapters/storage/sqlite/learned.py`, `…/adapters/storage/sqlite/monitoring.py` — thêm: phần đọc và ghi hai port trên.
- `…/adapters/storage/sqlite/forecasts.py` — sửa: ghi và đọc ba cột.
- `…/core/forecasting.py`, `…/aggregators/frame.py` — sửa: dùng trọng số đã học và hiệu chỉnh trước `decide_label`.
- `…/pipeline/analyze.py` — sửa: `_model_for` chuyển tiếp trạng thái học; ghi nguồn gốc vào dự báo.
- `…/config/schema.py`, `config/default.yaml`, `specs/001-trend-forecast-poc/contracts/config.md` — sửa: mục `learning`, `monitoring.drift`, `monitoring.safe_mode`.
- `…/config/version.py` — sửa: chỉ băm phần `learning` khi bật.

**Lát B — hàm học thuần**

- `…/backtest/learning.py` — thêm: tính skill, trọng số, co và giới hạn.
- `…/backtest/calibration.py` — thêm: khớp nhiệt độ và độ lệch từng lớp.
- `…/backtest/refit.py` — thêm: chọn mẫu hợp lệ, chạy rào chắn, tính mã trạng thái.
- `…/backtest/training.py` — sửa: hàm loại mẫu chạm cửa sổ còn khóa.

**Lát C — backtest**

- `…/backtest/walk_forward_learning.py` — thêm: tái học tuần tự theo mốc, gộp lại bằng `recombine` của US5.
- `…/pipeline/backtest.py`, `…/pipeline/backtest_extras.py` — sửa: chạy phần học sau engine khi `learning.enabled`.
- `…/reporting/learning_report.py`, `…/reporting/templates/learning_report.md.j2` — thêm: so trọng số học với trọng số đều, ECE trước và sau, diễn biến trọng số.
- `…/pipeline/experiments.py` — sửa: chụp số của rào chắn khi đăng ký thí nghiệm, thêm vào `LATE_KEYS`.

**Lát D — vận hành và duyệt**

- `…/pipeline/learn.py` — thêm: kiểm lịch, gọi hàm học, lưu ứng viên, thay bản chờ cũ.
- `…/pipeline/learned_state.py` — thêm: duyệt, từ chối, khôi phục.
- `…/adapters/storage/signal_cache.py` — thêm: bộ đệm tín hiệu.
- `…/pipeline/daily.py`, `…/pipeline/rerun.py` — sửa: chạy `learn` sau `monitor`, trước `report`; không chạy khi chạy bù.
- `…/pipeline/monitor.py` — sửa: cảnh báo ứng viên bị từ chối và bản chờ bị bỏ quên.
- `…/cli/commands/refit.py`, `…/cli/commands/state.py` — thêm: lệnh mới (`cli/app.py` tự nạp, không phải sửa).
- `…/cli/composition.py` — sửa: nối bước `learn` và các kho mới.

**Lát E — drift và safe mode**

- `…/backtest/drift.py` — thêm: PSI, phân phối tín hiệu, dự báo bất thường, đếm số phiên vượt liên tiếp.
- `…/pipeline/drift.py` — thêm: kiểm mỗi phiên và `calibrate`.
- `…/pipeline/safe_mode.py` — thêm: điều kiện bật, chọn trạng thái dự phòng, thoát.
- `…/pipeline/evaluate.py`, `…/backtest/forward.py` — sửa: tìm giá bị nguồn sửa trong khoảng `[ngày dự báo, ngày đáo hạn]`, tạo kết quả mới “nghi vấn” trỏ về bản cũ.
- `…/cli/commands/monitor.py` — thêm: `status`, `calibrate`, `resume`.

**Lát F — báo cáo và hiển thị**

- `…/reporting/periodic_report.py`, `…/reporting/templates/weekly_report.md.j2`, `…/reporting/templates/review_pack.md.j2` — thêm.
- `…/pipeline/report.py`, `…/cli/commands/report.py` — sửa: loại `weekly` và `review`.
- `…/reporting/daily_report.py`, `…/core/explain.py`, `…/locales/vi.yaml`, `…/locales/en.yaml` — sửa: nêu safe mode, trạng thái học đang dùng và việc chờ duyệt.
- `…/web/views.py`, `…/web/banner.py`, `…/web/templates/approvals.html.j2` — sửa: danh sách chờ duyệt, cảnh báo safe mode. Phần này kiểm được mà không cần máy chủ web.

**Lát G — tài liệu**

- `contracts/learning.md`, `contracts/monitoring.md` — thêm: công thức, rào chắn, khung JSON, mã thoát. **Viết trước test của lát B và E.**
- `contracts/dashboard.md`, `contracts/operations.md`, `data-model.md`, `quickstart.md`, `../001-trend-forecast-poc/data-model.md` — sửa.
- `docs/operations.md`, `CHANGELOG.md` — sửa: cách bật tự học, duyệt, khôi phục, thoát safe mode.

## Dữ liệu／giao diện thay đổi

**Migration `0011`** (phiên bản schema 10 thành 11)

| Đối tượng | Nội dung |
|---|---|
| `forecasts` | `calibrated`, `safe_mode` nhận 0 hoặc 1; `learned_state_version` nhận chuỗi hoặc rỗng. Dòng cũ giữ nguyên giá trị |
| `learned_states` | Bất biến: mã trạng thái, `model_spec_version`, trạng thái cha, `T`, tham số theo khung, dấu vân tay dữ liệu học, số mẫu, kết quả rào chắn |
| `learned_state_events` | Chỉ ghi thêm: tạo, duyệt, từ chối, thay thế, khôi phục; kèm người, thời điểm, ghi chú |
| `drift_references`, `monitor_events` | Phân phối tham chiếu, ngưỡng và số đo mỗi phiên |
| `safe_mode_events` | Bật và thoát, kèm lý do, người, phiên bắt đầu áp dụng |
| `alerts` | Dựng lại để nhận loại mới: `refit_rejected`, `approval_overdue`, `data_revised`, `drift`, `safe_mode` |

Ba cột của `forecasts` đang bị `CHECK` khóa ở giá trị rỗng (`0004_forecasts.sql:38-41`). Dự kiến bỏ cột rồi thêm lại, để không phải dựng lại bảng đang được nhiều bảng khác tham chiếu. **Cách này chưa được chạy thử**, nên test nâng cấp là task đầu tiên của lát A. Nếu không được, dùng bảng phụ bất biến `forecast_learning` nối theo mã dự báo.

**Cấu hình mới**

```yaml
learning:
  enabled: false
  refit_every: 20                 # phiên
  auto_apply: false
  approval_reminder_sessions: 5
  min_samples: 250                # số cặp dự báo–nhãn
  min_effective_samples: 30
  shrinkage: 0.5                  # 0 = giữ trọng số học, 1 = trọng số đều
  weight_bounds: [0.02, 0.6]
  max_weight_delta: 0.10
  noninferiority_window: 60       # phiên
  noninferiority_margin: 0.005    # Brier
  calibration: {method: bias_temperature, min_samples: 500}
monitoring:
  drift: {window: 60, quantile: 0.99, consecutive_sessions: 5, revision_lookback: 5}
  safe_mode: {enabled: true, fallback: previous_state}   # hoặc equal_weights
```

Các số này là giá trị khởi điểm, chưa hiệu chỉnh trên dữ liệu thật. Đổi các số trong `monitoring` không làm đổi `model_spec_version`.

**Mẫu được phép dùng để học.** Một mẫu chỉ hợp lệ khi có đủ ba điều kiện:

1. Nhãn đã biết tại `T`, tính cả khoảng cách an toàn đang dùng trong backtest.
2. Khoảng `[ngày dự báo, ngày đáo hạn]` không chạm cửa sổ còn khóa. Ví dụ: dự báo h20 cuối tháng 12/2024 đáo hạn sang 2025 thì bị loại.
3. Kết quả không ở trạng thái “nghi vấn” hoặc “không chấm được”.

**Vòng đời trạng thái học**

- Đạt mọi rào chắn: `pending`, chưa được dùng. Người dùng duyệt thì thành `active`; bản đang dùng trước đó thành `superseded`.
- Không đạt một rào chắn: `rejected`, giữ trạng thái cũ và có cảnh báo.
- Có bản chờ mới hơn: bản chờ cũ thành `superseded`.
- Khôi phục chỉ nhận bản **đã từng được duyệt**. Bản chờ bị thay thế hoặc bản bị từ chối thì không khôi phục được.
- Thiếu mẫu: phần đó giữ nguyên hoặc đánh dấu chưa hiệu chỉnh. Đây không phải là “không đạt”.
- Backtest tự áp dụng ứng viên đạt rào chắn, vì không có người duyệt. Báo cáo ghi rõ giả định này.

**Khi nào bật safe mode**

| Tình huống | Bật? |
|---|---|
| Nguồn sửa giá quá khứ vượt ngưỡng | Có |
| Drift kéo dài **và** dự báo bất thường | Có |
| Một hoặc nhiều chỉ báo drift, không có dấu hiệu khác | Không, chỉ cảnh báo |

Safe mode áp dụng từ phiên kế tiếp. Dự báo dùng trạng thái được duyệt trước đó, hoặc trọng số khởi tạo chưa hiệu chỉnh nếu không có, và luôn mang cờ `uncertain`. Trong lúc này, tái học vẫn tạo được bản chờ nhưng không tự áp dụng, kể cả khi `auto_apply: true`.

**Lệnh mới**

| Lệnh | Việc |
|---|---|
| `sa refit [--dry-run]` | Tái học ngay; `--dry-run` không lưu trạng thái |
| `sa state list` | Liệt kê trạng thái và lịch sử duyệt |
| `sa state approve ID --note`, `sa state reject ID --note` | Duyệt hoặc từ chối |
| `sa state rollback --to ID --note` | Khôi phục. Dự báo cũ không đổi |
| `sa monitor status`, `sa monitor calibrate` | Xem số đo; đặt ngưỡng từ dữ liệu phát triển |
| `sa monitor resume --reason` | Thoát safe mode |
| `sa report --type weekly`, `sa report --type review` | Báo cáo tuần; gói xem xét tháng |

**Đề xuất loại phương pháp.** Gói tháng đề xuất loại khi phương pháp ở trọng số tối thiểu ít nhất 3 lần tái học liên tiếp và phép bỏ phương pháp của US5 cho thấy nó không có ích. Hệ thống không tự tắt phương pháp nào.

## Cách kiểm thử

Test viết trước mã (constitution II). Không test nào gọi mạng hay dùng giờ hệ thống.

**Ánh xạ tiêu chí chấp nhận của US6**

| Tiêu chí | Test |
|---|---|
| 1. Đạt rào chắn thì chờ duyệt, chưa dùng | `tests/integration/test_learn_step.py`: dự báo phiên sau vẫn dùng trạng thái cũ |
| 2. Duyệt xong thì dự báo sau dùng nó | `tests/integration/test_cli_state.py`: kiểm người, thời điểm, ghi chú và `learned_state_version` của dự báo mới |
| 3. Ứng viên kém thì bị từ chối | `tests/unit/test_refit_guards.py`: mỗi rào chắn một ca; bước `learn` tạo đúng một cảnh báo |
| 4. Khôi phục | `test_cli_state.py`: dự báo sau dùng bản trước, dự báo cũ giống từng cột |
| 5. Nguồn sửa giá quá khứ | `tests/integration/test_data_revision.py`: sửa ngày dự báo, ngày giữa và ngày đáo hạn; có cảnh báo, bản cũ còn nguyên, bản mới “nghi vấn” |
| 6. Không tự thoát safe mode | `tests/integration/test_safe_mode.py`: hết bất thường nhiều phiên vẫn còn safe mode |
| 7. Drift đơn lẻ | `tests/unit/test_safe_mode_rules.py`: một chỉ báo và mọi chỉ báo drift đều không bật safe mode |
| 8. Không phương pháp nào hơn mốc | `tests/unit/test_learning.py`: trọng số bằng nhau, không `NaN`, không chia cho 0 |
| 9. Chưa đủ mẫu | `test_learning.py`, `test_calibration.py`: giữ trạng thái cũ, `calibrated = false`, có câu nêu lý do |
| 10. Bản chờ bị bỏ quên | `test_learn_step.py`, `test_web_views.py`: có nhắc; bản mới thay bản cũ |
| 11. Dùng nhãn còn khóa | `tests/lookahead/test_learning.py`: đổi mọi nhãn trong cửa sổ khóa thì mã trạng thái không đổi; có ca đáo hạn vắt sang 2025 |

**Kiểm thêm**

- **Không nhìn trước tương lai:** đổi hoặc cắt dữ liệu sau `T` thì trạng thái học không đổi.
- **Tính đúng:** trọng số và Brier so với phép tính tay. Với dữ liệu sinh từ tham số biết trước, bộ hiệu chỉnh phải tìm lại gần đúng tham số đó. Tổng trọng số bằng 1 và luôn trong giới hạn, kể cả khi chỉ có một phương pháp.
- **Backtest khớp vận hành:** cùng `T`, dữ liệu và trạng thái cha thì cho cùng mã trạng thái.
- **Không đổi khi tắt:** `model_spec_version`, golden test và `result_hash` giữ nguyên với `learning.enabled: false`. Tái học và duyệt không đổi `model_spec_version`.
- **Migration** (`tests/contract/test_migrator_0011.py`): nâng cấp từ phiên bản 10 có dữ liệu; kiểm khóa ngoại, trigger, view, `rowid` và cảnh báo đang mở.
- **Chạy bù:** dự báo giống chạy đúng ngày dù trạng thái mới được duyệt sau đó; `learn` không chạy.
- **Cô lập lỗi:** bước `learn` ném lỗi thì giữ trạng thái cũ, báo cáo vẫn được tạo, có cảnh báo.
- **Bộ đệm:** có đệm và không đệm cho cùng kết quả; dữ liệu cũ đổi thì tính lại.
- **Báo cáo:** đủ hai ngôn ngữ và tuyên bố miễn trừ; thiếu là thất bại. Lệnh mới có trợ giúp tiếng Anh.
- **Hiệu năng:** đo ngày có tái học với 5 mã, yêu cầu dưới 5 phút (SC-008).

**Test hiện có phải sửa**

| Test | Lý do |
|---|---|
| `tests/unit/test_model_forecast.py:35-52` | Đang đòi từ chối ba trường mà US6 bắt đầu dùng |
| `test_migrator.py:47`, `test_migrator_0009.py:72`, `test_migrator_0010.py:47`, `test_cli_config_db.py:167` | Ghim phiên bản schema 10 |
| `test_web_views.py`, `test_web_render.py` | Danh sách chờ duyệt không còn luôn rỗng |
| `test_config_loader.py`, `test_cli_help.py` | Thêm khóa cấu hình và lệnh |

Sau mỗi lát, chạy `uv run ruff check`, `uv run mypy` và các test liên quan. Chủ dự án chạy `scripts/check.py` ở cuối đợt.

**Nghiệm thu thủ công với dữ liệu thật:** hiệu chỉnh ngưỡng drift → đăng ký thí nghiệm → chạy backtest có tự học → bật `learning` → duyệt ứng viên đầu tiên → xem dự báo kế tiếp → khôi phục. Ghi kết quả và cách tính số phiên của SC-004 vào `implement-report.md`.

## Rủi ro

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| Nhãn tương lai hoặc nhãn còn khóa lọt vào việc học | Cao | Một hàm chọn mẫu duy nhất cho backtest và vận hành; test đổi nhãn ngoài vùng được phép |
| Migration làm hỏng dự báo thật, vốn không tạo lại được | Cao | Test nâng cấp trước tiên; có phương án bảng phụ; sao lưu trước khi nâng cấp máy chủ |
| Trọng số học không tốt hơn trọng số đều | Cao | Đây là kết quả hợp lệ. Mặc định tắt; báo cáo luôn so với trọng số đều |
| Chỉnh số của rào chắn sau khi thấy kết quả | Cao | Các số được chụp khi đăng ký thí nghiệm; đổi thì phải đăng ký lại |
| Đến đầu 2027 vẫn chưa có nhãn mới | Trung bình | Lần học đầu trên dữ liệu đến 2024 vẫn đủ để thử trọn SC-004. Các lần sau ghi “không có nhãn mới” |
| Bật `learning` tách dự báo thật sang model spec mới | Trung bình | Bật cùng lát D của US5, vào ngày nghỉ, theo quy trình trong `docs/operations.md` |
| Cảnh báo drift quá nhiều nên bị bỏ qua | Trung bình | Ngưỡng theo phân vị, vượt nhiều phiên liên tiếp, gom cảnh báo trùng |
| Safe mode bị quên, dự báo mang cờ `uncertain` mãi | Trung bình | Nhắc trên báo cáo ngày và mọi trang dashboard. Không tự thoát, theo FR-037 |
| Lần tái học đầu quá chậm trên máy 2 vCPU | Trung bình | Chạy tay `sa refit --dry-run` trước để tạo bộ đệm; đo và ghi thời gian |
| Dashboard chạy thật chưa có | Trung bình | Việc chờ duyệt và safe mode vẫn hiện ở báo cáo ngày và cảnh báo. Phần “dashboard nhắc” của tiêu chí 10 chỉ nghiệm thu đầy đủ sau lát F–G của US3 |

## Kiểm tra constitution và ngoại lệ

| Nguyên tắc | Đánh giá |
|---|---|
| I. Đúng thời điểm | Chỉ dùng nhãn đã biết tại `T`; trạng thái được chọn theo thời điểm dự báo |
| II, III. Test | Test trước mã; có kiểm nhìn trước tương lai và golden test |
| IV. Chất lượng mã | Mọi ngưỡng nằm trong cấu hình |
| V. Bằng chứng trung thực | Cửa sổ khóa không bị dùng; dự báo và kết quả cũ không bị sửa; hệ thống không tự đổi cấu trúc |
| VI. Lõi độc lập | Hàm học nằm trong `backtest/`, không import adapter |
| Phụ thuộc | Không thêm thư viện |

**Complexity Tracking** (cần chủ dự án duyệt)

| Lệch hoặc phức tạp thêm | Vì sao cần | Phương án đơn giản hơn |
|---|---|---|
| Duyệt trọng số và bộ hiệu chỉnh theo một gói, khác `features.md` F11.03 | Hai phần phụ thuộc nhau; duyệt lẻ làm xác suất lệch | Duyệt riêng: linh hoạt hơn nhưng có thể ghép sai cặp |
| Đổi công thức F6.04 và phương pháp mặc định của F6.08 | Công thức gốc không đạt FR-031 và FR-032, xem `review.md` H5 | Giữ nguyên: gần như luôn ra trọng số đều |
| Bộ đệm tín hiệu | Giữ pipeline dưới 5 phút | Tính lại toàn bộ mỗi lần. Nếu số đo ở lát D cho thấy đủ nhanh thì bỏ bộ đệm |
| Nhật ký sự kiện thay cho một cột trạng thái | Cần biết trạng thái nào có hiệu lực tại một thời điểm cũ để chạy bù đúng | Một cột trạng thái: mất lịch sử, chạy bù cho kết quả khác |
