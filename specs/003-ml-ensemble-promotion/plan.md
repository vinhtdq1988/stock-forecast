# Kế hoạch: Học máy, tổng hợp nâng cao và promotion mô hình (Phase 3)

**Spec**: [spec.md](spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md) (F1.07, F5.08–F5.10, F6.06–F6.07, F8.04–F8.05, F10.03, F11.02–F11.04) · **Phase trước**: [plan 002](../002-daily-evaluation-dashboard/plan.md)

## Ghi chú về cổng và spec

**Spec không mâu thuẫn và không thiếu ý chính, nên plan không dừng.** Nhưng chưa được cài đặt, vì cổng bắt đầu chưa mở.

**Cổng bắt đầu (spec, mục “Điều kiện bắt đầu”).** Chỉ cài đặt khi Phase 2 đạt nghiệm thu (`requirements.md` mục 12.1, các điều kiện a–f). Tại 2026-12-21 chưa đạt:

- Mới xong User Story 1 của spec 002 (chấm điểm). Còn 4 task chờ chủ dự án: T012, T075, T076, T077 (xem [implement-report.md](../002-daily-evaluation-dashboard/implement-report.md)).
- US2–US6 của spec 002 chưa có plan, vì cổng h5 (`requirements.md` mục 11) vẫn là “chưa đủ dữ liệu”.
- Chưa có trong code: scorecard, `monitor_events`, safe mode, `learned_states`, dashboard, nguồn dữ liệu thứ hai.

Khi lập `tasks.md`, **task đầu tiên là kiểm tra cổng**: đối chiếu từng dòng bảng dưới đây với Phase 2 đã làm xong. Dòng nào khác với giả định thì sửa plan này (không sửa spec).

**Giao diện của Phase 2 mà plan này giả định.** Tên và đường dẫn là dự kiến; Phase 2 có thể đặt khác.

| Cần | Từ Phase 2 | Đợt dùng |
|---|---|---|
| Scorecard, dải kỳ vọng, chuỗi Brier theo ngày | F11.01 (US3) | A, F |
| Kiểm định ý nghĩa, hiệu chỉnh theo số biến thể | F7.06 (US5) | A (điều kiện a) |
| `learned_states` (chờ duyệt, duyệt, rollback), rào chắn, hàm tái học dùng chung cho backtest và vận hành | F11.03 (US6) | B, C |
| `monitor_events` có trạng thái mở/đóng, safe mode, `sa monitor` | F11.02, F10.03 (US2, US6) | A, F |
| Hiệu chỉnh xác suất (temperature scaling) | F6.08 (US6) | B, C |
| Bộ học trọng số | F6.04 (US6) | C |
| Đặc trưng thống kê, analyzer `quant` | F4.06, F5.07 (US5) | B, C |
| Dashboard tối thiểu, API chỉ đọc, song ngữ, banner | F8.03, F8.05 (US3) | E |
| Báo cáo tuần và tháng | F11.06 (US6) | E |
| Pipeline hằng ngày nhiều bước, chạy bù không gửi thông báo | F9.01, F9.03 (US2) | A, F |

Trong tài liệu này, `<web>` là thư mục dashboard do Phase 2 tạo (dự kiến `src/stock_analysis/adapters/web/`), `learning/` là gói tái học của Phase 2 (dự kiến `src/stock_analysis/learning/`).

**Những chỗ spec để ngỏ, và cách plan chốt:**

| # | Chỗ để ngỏ | Plan chốt |
|---|---|---|
| 1 | FR-003(b) “ngưỡng cụ thể chốt ở plan” | Xem “Quyết định đã chốt” #3. Khuyến nghị chủ dự án chọn δ trước khi đăng ký thí nghiệm đầu tiên, vì δ mặc định 0 rất khắt khe (xem Rủi ro) |
| 2 | Spec nói “dashboard tối thiểu đã đủ dùng” nhưng dashboard chưa có | Đợt E (US5) chỉ bắt đầu sau khi Phase 2 có dashboard |
| 3 | `features.md` F5.08 liệt kê `logistic`, `random_forest`, `lightgbm` và lưu `.pkl` | Chỉ làm `logistic`; lưu `.npz` + `.json`. Lý do ở #6. Spec chỉ đòi “mô hình nhẹ” nên không lệch spec |
| 4 | Nguồn miễn phí cho khối ngoại, tự doanh, thỏa thuận, chỉ tiêu quý chưa biết có hay không | Đợt D bắt đầu bằng một khảo sát ngắn, chủ dự án xác nhận nguồn. Chưa có nguồn thì đợt D vẫn giao bảng, cổng và analyzer (kiểm bằng dữ liệu mẫu), mặc định tắt (FR-016) |
| 5 | Thông báo “kèm link dashboard” | Có `alerting.push.dashboard_url` (tùy chọn); để trống thì bỏ link |

## Cách tiếp cận

Dùng lại tối đa những gì đã có. Challenger là **bản ghi đè cấu hình** (overlay) lên champion, chạy qua cùng `forecast_days`, lưu vào bảng `forecasts` với `role = 'challenger'`, được bước `evaluate` sẵn có chấm điểm, và được so với champion bằng block bootstrap sẵn có. Mô hình học máy là một analyzer thường (`ml_classifier`), đọc mô hình đã huấn luyện qua `AnalysisContext` nên vẫn là hàm thuần. Việc huấn luyện nằm ở `learning/`, **một mã nguồn cho cả backtest và vận hành**, dùng lại `TrainingSchedule` và `last_training_position` của `backtest/training.py` làm quy tắc chặn rò rỉ. Promotion là lệnh CLI kiểm bốn điều kiện rồi chờ người xác nhận; dashboard chỉ đọc. **Lý do chọn:** (1) mọi cải tiến đi qua một cổng duy nhất, không có đường tắt; (2) challenger và champion được chấm cùng cách nên so sánh công bằng; (3) không tạo thêm đường tính dự báo thứ hai, nên không thêm nguồn lệch kết quả.

**Thứ tự đợt** (mỗi đợt dùng được độc lập, theo thứ tự ưu tiên US1 → US6 của spec):

| Đợt | User story | Điều kiện bắt đầu thêm ngoài cổng |
|---|---|---|
| 0 | Kiểm tra cổng | Không có mã; chỉ đối chiếu bảng giao diện ở trên |
| A | US1 – challenger và promotion | Phase 2 có F7.06, `monitor_events`, scorecard |
| B | US2 – `ml_classifier` | Phase 2 có hàm tái học dùng chung, `learned_states`, calibrator |
| C | US3 – meta-model, theo chế độ thị trường | Đợt B xong; Phase 2 có bộ học trọng số |
| D | US4 – khối ngoại, cơ bản | Chủ dự án xác nhận nguồn dữ liệu. Làm song song được, không chặn đợt khác |
| E | US5 – dashboard đầy đủ | Phase 2 có dashboard. Nên làm sau đợt A (cần dữ liệu so sánh) |
| F | US6 – cảnh báo suy giảm, thông báo đẩy, tỷ lệ thành công | Phase 2 có `monitor_events`, scorecard |

Đợt F chỉ phụ thuộc Phase 2 nên có thể làm sớm hơn đợt C–E. Nên làm sớm, vì SC-004 cần 30 ngày liên tục và SC-002 cần 60 phiên: thời gian chờ không rút ngắn được.

### Quyết định đã chốt

| # | Chủ đề | Quyết định | Lý do |
|---|---|---|---|
| 1 | Challenger là gì | File `config/challengers/<id>.yaml` chứa phần ghi đè cấu hình, gộp vào cấu hình champion (dict gộp theo khóa, list thay cả danh sách). Chỉ được ghi đè `analyzers`, `aggregator`, `indicators`. **Cấm** `labels`, `universe`, `analysis`, `quality`, `data_source`, `corporate_actions`, `backtest` | Đổi `labels` là đổi định nghĩa nhãn, hai bên không còn so được (cùng nguyên tắc FR-029 của spec 002) |
| 2 | “Ngày sau lúc đăng ký” (FR-002) | Dự báo challenger tính khi `live_eligible = 1` và `created_at ≥ experiments.registered_at`. Dự báo chạy bù không tính | Chỉ dự báo tạo sau đăng ký mới là bằng chứng không biết trước kết quả |
| 3 | Điều kiện (b) (FR-003) | So cặp theo (mã, ngày dự báo, khung), cho từng khung. Mức cải thiện = Brier champion − Brier challenger; lấy trung bình theo ngày, rồi block bootstrap (`backtest/bootstrap.py`, khoảng tin cậy `backtest.bootstrap.confidence`). **Đạt khi** cận dưới ≥ −δ và số phiên shadow ≥ `min_shadow_sessions` (60). δ = `champion_challenger.margin`, mặc định 0. δ được ghi vào `registered_thresholds` của thí nghiệm khi đăng ký nên không đổi được sau khi thấy kết quả | “Sai số” trong spec lấy là Brier đa lớp, như F11.04. Khóa δ lúc đăng ký để không chỉnh theo kết quả |
| 4 | Điều kiện (a) | Lấy backtest của thí nghiệm, trên các cửa sổ không khóa. Cửa sổ khóa không bao giờ dùng. Ngưỡng ý nghĩa = α / `n_variants`, với `n_variants` là số `model_spec_version` đã thử của cả dự án (`count_variants`, số lớn hơn trong hai số). Dùng hàm của F7.06 (Phase 2) nếu đã chốt cách khác | Bảo thủ: các lần thử trước cùng nhìn một dữ liệu. Ngưỡng khắt khe dần khi số biến thể tăng (tiêu chí 7) |
| 5 | Champion hiện hành | Cấu hình gốc ⊕ phần ghi đè của lần promotion có `effective_session` ≤ phiên đang chạy, đọc từ bảng `model_promotions`. `config_version` tính trên cấu hình đã gộp | Promotion áp dụng từ phiên kế tiếp, không đổi dự báo cũ; chạy lại ngày cũ vẫn dùng đúng mô hình lúc đó (FR-004) |
| 6 | Mô hình học máy | Logistic đa lớp có L2 (`scikit-learn`), **theo từng mã và từng khung**. Lưu hệ số và chuẩn hóa ở `.npz` + `.json`; băm hệ số đã làm tròn 10 chữ số. Hiệu chỉnh bằng temperature scaling (cùng bộ với F6.08) trên đoạn sau đoạn huấn luyện. Mô hình dùng được tại `as_of` khi mốc huấn luyện `T ≤ as_of` | Lưu số thay vì `pickle` để băm ổn định (SC-001, FR-007) và nạp không chạy mã lạ. Theo từng mã để khớp cấu trúc engine (mỗi mã một việc) và tránh rò rỉ chéo mã. Điều kiện `T ≤ as_of` chặn việc chạy bù ngày cũ bằng mô hình huấn luyện sau ngày đó |
| 7 | Meta-model | Cùng bộ huấn luyện với #6. Đặc trưng là đầu ra các analyzer (hướng, độ mạnh, độ tin cậy) và chế độ thị trường dạng one-hot | Một đường huấn luyện, một bộ test rò rỉ |
| 8 | Chế độ thị trường | Hàm thuần của chuỗi VNINDEX đến `as_of`: ADX và độ dốc MA cho `trending_up`/`trending_down`/`ranging`; phân vị ATR% (cửa sổ cấu hình) cho `high_vol`, xét trước. Trọng số theo chế độ học bằng bộ học F6.04 trên từng chế độ; chế độ có ít hơn `regime.min_samples` mẫu hiệu dụng dùng trọng số chung. **Không** có độ rộng thị trường (5 mã không đủ); thêm khi có nguồn toàn sàn | Dùng được ngay dữ liệu có sẵn; khớp FR-011 và tiêu chí 6 của US3 |
| 9 | Kiểm định tuần tự (FR-018) | CUSUM một phía trên d(t) = Brier mô hình − Brier baseline tốt nhất, trung bình các mã theo ngày, **riêng từng khung**. Baseline tốt nhất, μ0 và σ chốt một lần trên vùng phát triển lúc hiệu chỉnh (không chọn lại mỗi ngày). Tham chiếu k = nửa mức suy giảm cần phát hiện (`monitoring.sequential.detect_shift`, đơn vị σ). Ngưỡng h tìm bằng mô phỏng block bootstrap chuỗi d(t) của backtest (giữ tự tương quan do nhãn chồng lấn) sao cho số phiên trung bình giữa hai báo động giả ≥ `arl0` (500). Xử lý theo **ngày đáo hạn** (ngày biết kết quả), không theo ngày dự báo. Dưới `min_outcomes` (30) kết quả thì ghi “chưa đủ mẫu”. Vượt h → cảnh báo `alert` | Khớp F11.02; xử lý theo ngày đáo hạn để không nhìn trước |
| 10 | Thông báo đẩy | Plugin loại mới `notifier` (`telegram`, `email`). Khóa chống trùng = `ngày + loại + phạm vi + kênh`. Gửi lỗi thì thử lại tối đa 3 lần; vẫn lỗi thì ghi `failed`, lần chạy lại cùng ngày thử lại. Chỉ gửi sự kiện của phiên mới nhất; chạy bù không gửi. Token chỉ đến từ biến môi trường `SA_…` | Khớp F8.04 và FR-805 |
| 11 | Tỷ lệ chạy thành công (FR-020) | Tính từ `pipeline_runs`, dòng `daily` theo phiên đích. Dòng `waiting` (nguồn chưa có file) không phải lần thử. “Thành công ngay” = lần thử đầu tiên (không tính `waiting`) là `ok`; “sau khi thử lại” = có `failed` trước rồi `ok`; còn lại là thất bại | Không cần bảng mới; tách hai loại như tiêu chí 8 |

## File sẽ thêm／sửa

**Lõi và backtest** (thuần, không I/O)

- `src/stock_analysis/core/models.py` — sửa: `Forecast.role` nhận `challenger`, thêm `experiment_id` và `regime`; thêm `ChallengerSpec`, `ChallengerSnapshot`, `PromotionCheck`, `Promotion`, `NotificationRecord`, `SequentialPoint`.
- `src/stock_analysis/core/ports.py` — sửa: `Aggregator.combine(signals, weights, extras=None)` (tham số mới có mặc định nên `weighted_vote` không đổi); thêm `ChallengerRepository`, `NotificationRepository`, `Notifier`, `SupplementalDataSource`, `SupplementalRepository`.
- `src/stock_analysis/core/context.py` — sửa: `AnalysisContext` nhận thêm nguồn chỉ đọc cho mô hình đã học, luồng tiền và số liệu cơ bản. Mọi nguồn cắt tại `as_of`; số liệu cơ bản cắt theo `report_date ≤ as_of`.
- `src/stock_analysis/core/regime.py` — thêm: `detect_regime(index_bars, as_of, params)`.
- `src/stock_analysis/core/forecasting.py` — sửa: tính chế độ thị trường, đưa vào `extras` của aggregator và ghi vào dự báo; nhận nguồn mô hình đã học.
- `src/stock_analysis/core/promotion.py` — thêm: `evaluate_conditions(...)` trả bốn điều kiện (đạt/thiếu, số liệu, lý do) và kết luận chung.
- `src/stock_analysis/core/overlay.py` — thêm: gộp phần ghi đè vào cấu hình, từ chối khóa bị cấm (quyết định #1, #5).
- `src/stock_analysis/backtest/paired.py` — thêm: sai khác Brier theo cặp, khoảng tin cậy block bootstrap, kiểm tra không kém hơn (#3).
- `src/stock_analysis/backtest/cusum.py` — thêm: CUSUM, hiệu chỉnh ngưỡng bằng mô phỏng, ước lượng số phiên giữa hai báo động giả (#9).
- `src/stock_analysis/aggregators/stacking.py` — thêm: aggregator `stacking`, đọc meta-model qua `extras`.
- `src/stock_analysis/aggregators/regime_aware.py` — thêm: aggregator `regime_aware`; chế độ thiếu mẫu dùng trọng số chung.
- `src/stock_analysis/analyzers/ml_classifier.py` — thêm: plugin `ml_classifier`, xác suất ba lớp đã hiệu chỉnh và đặc trưng đóng góp nhiều nhất (`rationale`). Không có mô hình dùng được thì bỏ qua kèm lý do.
- `src/stock_analysis/analyzers/market_context.py` — thêm: xu hướng chỉ số, dòng tiền khối ngoại; tự tắt kèm cảnh báo khi thiếu dữ liệu.
- `src/stock_analysis/analyzers/fundamental.py` — thêm: định giá so với lịch sử, tăng trưởng lợi nhuận, hiệu quả vốn; chỉ sinh tín hiệu cho h20.
- `src/stock_analysis/backtest/engine.py` — sửa (nếu hàm tái học của Phase 2 chưa đủ): tại mỗi mốc học gọi thêm các loại `ml_model`, `meta_model`, `regime_weights`.
- `src/stock_analysis/config/schema.py` — sửa: thêm `ChampionChallengerConfig`, `RegimeConfig`, `AlertingConfig` (có `push`), `monitoring.sequential`, cấu hình nguồn bổ sung.
- `config/default.yaml` — sửa: thêm các mục trên; `ml_classifier`, `market_context`, `fundamental` có trong `analyzers` nhưng `enabled: false`, nên **không đổi** `model_spec_version` của champion. Mặc định `alerting.push.enabled: false`.
- `pyproject.toml` — sửa: thêm `scikit-learn`; thêm `sklearn.*`, `scipy.*` vào `ignore_missing_imports` của mypy; thêm `learning.*` vào danh sách mypy chặt.

**Huấn luyện** (`learning/`, dùng chung backtest và vận hành)

- `src/stock_analysis/learning/ml_dataset.py` — thêm: dựng ma trận đặc trưng đúng thời điểm (mỗi ngày dùng dữ liệu đến ngày đó, theo `split_segments` như `forecast_days`), nhãn từ `symbol_label_codes`, cắt mẫu bằng `last_training_position`.
- `src/stock_analysis/learning/ml_trainer.py` — thêm: huấn luyện logistic, hiệu chỉnh trên đoạn sau, ghi chỉ số; seed cố định, một luồng (không `n_jobs`).
- `src/stock_analysis/learning/ml_artifact.py` — thêm: đọc ghi `.npz` + `.json`, băm ổn định.
- `src/stock_analysis/learning/meta_trainer.py` — thêm: huấn luyện meta-model (#7).
- `src/stock_analysis/learning/regime_weights.py` — thêm: học trọng số theo chế độ bằng bộ học F6.04, kèm quy tắc thiếu mẫu.

**Adapter**

- `src/stock_analysis/adapters/storage/sqlite/migrations/00NN_forecast_roles.sql` — thêm: dựng lại bảng `forecasts` (SQLite không đổi được `CHECK`): `role IN ('champion','challenger')`, cột `experiment_id`, `regime`; dựng lại index, trigger bất biến và view `scoring_forecasts`. `NN` là số kế tiếp sau migration cuối của Phase 2; nếu Phase 2 cũng dựng lại bảng này thì gộp vào một lần.
- `src/stock_analysis/adapters/storage/sqlite/migrations/00NN_champion_challenger.sql` — thêm: `challenger_specs`, `challenger_snapshots`, `model_promotions` (xem phần dữ liệu).
- `src/stock_analysis/adapters/storage/sqlite/migrations/00NN_sequential.sql` — thêm: `sequential_calibrations`, `sequential_points`.
- `src/stock_analysis/adapters/storage/sqlite/migrations/00NN_notifications.sql` — thêm: `notifications`.
- `src/stock_analysis/adapters/storage/sqlite/migrations/00NN_supplemental.sql` — thêm: `flow_daily`, `fundamentals_quarterly`.
- `src/stock_analysis/adapters/storage/sqlite/forecasts.py` — sửa: mọi hàm đọc có tham số `role`, **mặc định `champion`**; tín hiệu của challenger chỉ đọc qua `forecast_signals`.
- `src/stock_analysis/adapters/storage/sqlite/challengers.py`, `sequential.py`, `notifications.py`, `supplemental.py` — thêm: bốn repository, ghi chỉ thêm.
- `src/stock_analysis/adapters/storage/sqlite/repository.py` — sửa: gắn bốn repository mới.
- `src/stock_analysis/adapters/storage/model_store.py` — thêm: `data/artifacts/models/{analyzer_id}/{symbol}/{horizon}/{train_end}_{hash}.npz`.
- `src/stock_analysis/adapters/notify/telegram.py`, `email.py` — thêm: hai notifier. Telegram dùng `httpx`, email dùng `smtplib` (TLS).
- `src/stock_analysis/adapters/datasource/supplemental_<nguồn>.py` — thêm sau khảo sát đợt D: khối ngoại, tự doanh, thỏa thuận, chỉ tiêu quý kèm `report_date`.
- `src/stock_analysis/registry.py` — sửa: thêm loại plugin `notifier`.
- `src/stock_analysis/logging_setup.py` — sửa: che URL Telegram (`/bot<token>/`) và hạ log của `httpx`, `httpcore` xuống `WARNING` (xem Rủi ro).

**Use case và CLI**

- `src/stock_analysis/pipeline/challengers.py` — thêm: bật/tắt challenger (kiểm tra thí nghiệm, tối đa 3), dựng mô hình từ phần ghi đè, chạy shadow cho một mã.
- `src/stock_analysis/pipeline/analyze.py` — sửa: sau khi champion lưu xong, chạy từng challenger trong `try/except` riêng; lỗi chỉ ghi dòng `shadow` của mã đó, không đổi kết quả champion.
- `src/stock_analysis/pipeline/evaluate.py` — sửa: chấm cả dự báo challenger; ghi `challenger_snapshots` mỗi ngày (chênh lệch, khoảng tin cậy, số phiên).
- `src/stock_analysis/pipeline/promote.py` — thêm: `check_promotion` (bốn điều kiện), `apply_promotion` (ghi `model_promotions`, đóng thí nghiệm `accepted`, ghi báo cáo quyết định).
- `src/stock_analysis/pipeline/sequential.py` — thêm: hiệu chỉnh ngưỡng; cập nhật CUSUM mỗi ngày từ kết quả đáo hạn; ghi cảnh báo vào `monitor_events`.
- `src/stock_analysis/pipeline/notify.py` — thêm: lọc sự kiện theo mức và kênh, chống trùng, thử lại, ghi `notifications`.
- `src/stock_analysis/pipeline/supplemental.py` — thêm: nạp dữ liệu bổ sung; lỗi hoặc thiếu nguồn thì cảnh báo, không làm hỏng ingest.
- `src/stock_analysis/pipeline/daily.py` — sửa: thêm các bước `monitor` (CUSUM) và `notify` sau `evaluate`. Cùng nguyên tắc với `evaluate`: lỗi chỉ ghi dòng `failed`, **không đổi** `DailyResult.status`.
- `src/stock_analysis/pipeline/health.py` — sửa: thêm tỷ lệ chạy thành công theo phiên (#11).
- `src/stock_analysis/pipeline/backtest.py` — sửa: chạy nhiều biến thể cách tổng hợp trong cùng thí nghiệm, trên cùng giai đoạn, ra một báo cáo so sánh chung.
- `src/stock_analysis/reporting/comparison_report.py` + `templates/comparison_report.md.j2` — thêm: báo cáo so sánh cách tổng hợp (US3) và báo cáo quyết định promotion.
- `src/stock_analysis/reporting/notification_text.py` — thêm: nội dung thông báo ngắn, theo ngôn ngữ cấu hình, có tuyên bố miễn trừ.
- `src/stock_analysis/cli/commands/challenger.py` — thêm: `sa challenger start|stop|list|compare`.
- `src/stock_analysis/cli/commands/promote.py` — thêm: `sa promote --spec <id>` in kết quả bốn điều kiện; thêm `--confirm --note "…"` mới ghi quyết định, và chỉ khi đủ điều kiện.
- `src/stock_analysis/cli/commands/monitor.py` — sửa: thêm `sa monitor calibrate-sequential` và hiện trạng thái CUSUM.
- `src/stock_analysis/cli/commands/notify.py` — thêm: `sa notify test --channel` gửi một tin thử.
- `src/stock_analysis/cli/commands/health.py`, `ingest.py`, `backtest.py`, `config.py` — sửa: báo cáo tỷ lệ thành công; nạp dữ liệu bổ sung; tùy chọn so sánh cách tổng hợp; `sa config show --effective [--date]` in cấu hình đã gộp phần ghi đè.
- `src/stock_analysis/cli/composition.py` — sửa: dựng cấu hình theo phiên (champion ⊕ promotion), danh sách challenger, notifier, nguồn mô hình đã học; thêm `stock_analysis.adapters.notify` vào `BUILTIN_PLUGIN_PACKAGES`.

**Dashboard** (chỉ đọc; chỉ làm khi Phase 2 có dashboard)

- `<web>/routes/history.py`, `challengers.py`, `weights.py`, `reports.py`, `backtests.py` — thêm: năm trang mới (FR-017).
- `<web>/templates/*.html`, `<web>/i18n/vi.yaml`, `en.yaml` — thêm: giao diện và chuỗi dịch; mọi trang dựng từ khung chung có tuyên bố miễn trừ.

**Test** (viết trước mã)

- `tests/lookahead/test_ml_leakage.py`, `test_ml_inference_cutoff.py`, `test_regime_pit.py`, `test_supplemental_pit.py`, `test_ml_analyzer_common.py` — thêm.
- `tests/unit/test_overlay.py`, `test_promotion_rules.py`, `test_paired_compare.py`, `test_cusum.py`, `test_ml_trainer.py`, `test_ml_artifact.py`, `test_regime.py`, `test_stacking.py`, `test_regime_aware.py`, `test_market_context.py`, `test_fundamental.py`, `test_notify_dedupe.py`, `test_reliability.py` — thêm.
- `tests/contract/test_repository_challengers.py`, `test_repository_notifications.py`, `test_repository_supplemental.py`, `test_forecast_roles_migration.py` — thêm.
- `tests/integration/test_shadow_pipeline.py`, `test_promote_cli.py`, `test_sequential_monitor.py`, `test_notify_flow.py`, `test_aggregator_comparison.py`, `test_supplemental_ingest.py`, `test_dashboard_phase3.py`, `test_perf_challengers.py` — thêm.
- `tests/helpers/challenger_world.py`, `ml_world.py`, `degrading_series.py` — thêm: dựng dữ liệu mẫu nhiều tháng, challenger đã chạy shadow, chuỗi có suy giảm cài sẵn.
- `tests/unit/test_architecture.py`, `test_config_schema.py`, `test_migrator.py`, `test_docstrings.py`, `tests/integration/test_cli_config_db.py`, `test_cli_run.py`, `tests/unit/test_daily.py`, `test_auto.py` — sửa: khóa cấu hình mới, số phiên bản schema, thêm bước `monitor` và `notify`.

**Tài liệu** (tiếng Việt có dấu, theo `CLAUDE.md`)

- `specs/003-ml-ensemble-promotion/data-model.md`, `quickstart.md`, `contracts/cli.md`, `contracts/notifications.md` — thêm. `quickstart.md` có quy trình: đăng ký thí nghiệm → bật challenger → xem so sánh → promote.
- `specs/001-trend-forecast-poc/contracts/config.md` — sửa: thêm khóa mới. Test `test_default_yaml_is_valid_and_matches_the_contract` đòi `default.yaml` khớp từng khóa với file này.
- `docs/plugins.md` — sửa: chữ ký mới của `Aggregator.combine`, loại plugin `notifier`, nguồn đọc mới của `AnalysisContext`.
- `CHANGELOG.md` — sửa.

## Dữ liệu／giao diện thay đổi

**Bảng mới hoặc dựng lại.** Tất cả chỉ thêm, có trigger chặn sửa, xóa, ghi đè (cùng phong cách `0004_forecasts.sql`), trừ khi ghi chú khác.

| Bảng | Khóa | Cột chính |
|---|---|---|
| `forecasts` (dựng lại) | như cũ | thêm `experiment_id` (bắt buộc khi `role = 'challenger'`), `regime`; `role` nhận `challenger`. Dữ liệu cũ copy nguyên, giữ thứ tự `rowid` (view `scoring_forecasts` dùng `rowid` để phân định) |
| `challenger_specs` | `challenger_id` | `experiment_id`, `overlay` (JSON), `overlay_hash`, `model_spec_version`, `started_at`, `stopped_at`, `stop_reason`. Chỉ `stopped_at` và `stop_reason` sửa được, một lần. Phần ghi đè không đổi được; muốn đổi thì tạo challenger mới |
| `challenger_snapshots` | `(challenger_id, snapshot_date, horizon)` | `n_sessions`, `effective_n`, `mean_improvement`, `ci_low`, `ci_high`, `confidence` |
| `model_promotions` | `promotion_id` | `challenger_id`, `experiment_id`, `from_spec`, `to_spec`, `overlay` (phần ghi đè cộng dồn), `checks` (JSON bốn điều kiện kèm số liệu), `approved_by`, `note`, `decided_at`, `effective_session`, `report_path` |
| `sequential_calibrations` | `(model_spec_version, horizon)` | `baseline`, `mu0`, `sigma`, `k`, `h`, `arl0_target`, `arl0_estimated`, `streams`, `seed`, `backtest_run_id` |
| `sequential_points` | `(model_spec_version, horizon, day)` | `value` (thống kê CUSUM), `n_outcomes`, `alarm` |
| `notifications` | `notification_id` | `dedupe_key`, `event_ref`, `level`, `channel`, `status` (`sent`/`failed`/`skipped`), `attempts`, `error` (đã che bí mật), `created_at`. Index duy nhất `(dedupe_key) WHERE status = 'sent'` |
| `flow_daily` | `(symbol, date)` | mua/bán ròng khối ngoại, tự doanh, thỏa thuận, `source`, `fetched_at` |
| `fundamentals_quarterly` | `(symbol, quarter, report_date)` | EPS, ROE, P/E, P/B, …; `report_date` bắt buộc, dòng thiếu thì không ghi |

- Thí nghiệm: khi promotion, ghi `result` (tóm tắt bốn điều kiện) và `decision = 'accepted'`, đóng thí nghiệm (cột sẵn có, không đổi bảng `experiments`). Challenger chỉ được bật với thí nghiệm có `registered_thresholds` khác trống và chưa đóng, nên `exploration` bị từ chối (tiêu chí 2).
- Mọi truy vấn của champion lọc `role = 'champion'`. Dự báo challenger không vào báo cáo chính, scorecard của champion, `SessionState` hay thông báo.

**Cấu hình** (đổi `config_version`; `model_spec_version` của champion không đổi vì các mục mới tắt mặc định):

```yaml
champion_challenger: {max_challengers: 3, min_shadow_sessions: 60, margin: 0.0, approver: owner}
regime: {adx_trend: 25, atr_window: 250, high_vol_percentile: 0.8, min_samples: 120}
monitoring: {sequential: {arl0: 500, detect_shift: 0.5, min_outcomes: 30}}
alerting: {push: {enabled: false, min_level: alert, language: vi, dashboard_url: null,
    channels: {telegram: {enabled: false, chat_id: null}, email: {enabled: false, to: null, host: null, port: 587}}}}
```

Token Telegram và mật khẩu SMTP chỉ nhận qua biến môi trường (`SA_ALERTING__PUSH__CHANNELS__TELEGRAM__BOT_TOKEN`…). Tên khóa có `token`/`password` nên đã bị loại khỏi bản chụp cấu hình theo `config/version.py`.

**CLI mới:** `sa challenger …`, `sa promote …`, `sa notify test`, `sa monitor calibrate-sequential`, `sa config show --effective`. `sa run daily` và `sa run auto` thêm hai bước; khung JSON thêm khóa `shadow`, `sequential`, `notifications`. Mã thoát không đổi khi các bước phụ lỗi.

**Mã mô hình:** `Aggregator.combine` có tham số mới `extras` (mặc định `None`), nên plugin ngoài cũ vẫn chạy. Tăng `version` của `weighted_vote`, `FRAME_VERSION` nếu `build_forecast` ghi thêm `regime`.

**Báo cáo:** `reports/challenger/<challenger_id>/<ngày>.md`, `reports/promotion/<promotion_id>.md`, `reports/comparison/<run_id>.md`. Ghi trọn file hoặc không ghi. Báo cáo quyết định ghi rõ: với khung h20, 60 phiên shadow chỉ khoảng 3 mẫu độc lập mỗi mã, nên bước shadow chỉ xác nhận “không hỏng” (tiêu chí 9).

## Cách kiểm thử

Test viết trước mã (constitution của dự án). Ánh xạ tiêu chí chấp nhận:

| User story | Tiêu chí | Cách kiểm |
|---|---|---|
| US1 | 1 | `test_shadow_pipeline.py`: challenger ném lỗi, champion vẫn lưu, báo cáo chính giống từng byte với lần chạy không có challenger, có dòng `shadow` `failed` |
| US1 | 2 | `test_promote_cli.py`, `test_overlay.py`: bật challenger với `exploration`, thí nghiệm đã đóng hoặc không có → từ chối. Phần ghi đè đụng `labels` → từ chối |
| US1 | 3 | `test_paired_compare.py`: dự báo trước `registered_at`, dự báo chạy bù và dự báo `live_eligible = 0` không vào so sánh |
| US1 | 4, 10 | `test_promotion_rules.py`: bảng chân trị bốn điều kiện, mỗi lần thiếu một điều kiện thì từ chối và nêu đúng điều kiện. Có `alert` mở thì thiếu (c); `warn`, `info` thì không |
| US1 | 5 | `test_promote_cli.py`: đủ điều kiện và `--confirm` → dòng `model_promotions` đủ trường, thí nghiệm đóng `accepted`; dự báo cũ không đổi; phiên cùng ngày vẫn champion cũ, phiên kế tiếp là champion mới |
| US1 | 6 | Bật challenger thứ 4 khi có 3 đang chạy → từ chối; dừng một cái rồi bật được |
| US1 | 7 | `test_promotion_rules.py`: cùng dữ liệu, `n_variants` tăng thì ngưỡng ý nghĩa giảm theo α / `n_variants` |
| US1 | 8 | Safe mode bật → `sa promote --confirm` từ chối, không ghi gì |
| US1 | 9 | Báo cáo quyết định có đoạn cảnh báo h20 (test nội dung) |
| US2 | 1 | `test_ml_leakage.py`: với mọi mốc T, mọi mẫu train có `as_of + N ≤ T − embargo`; **đổi nhãn sau mốc** thì mô hình (băm) không đổi |
| US2 | 2 | `test_ml_trainer.py`: hai lần huấn luyện cùng dữ liệu, cấu hình, seed cho cùng băm |
| US2 | 3 | `test_ml_analyzer_common.py`: bộ test chung của analyzer (không nhìn tương lai, tín hiệu hợp lệ); tổng ba xác suất bằng 1; Brier sau hiệu chỉnh không tệ hơn trước trên đoạn validation |
| US2 | 4, 5 | Qua rào chắn → `learned_states` ở trạng thái chờ duyệt và chưa được dùng; không hội tụ hoặc thiếu mẫu → giữ mô hình cũ, có cảnh báo, pipeline không lỗi |
| US2 | FR-009 | `test_ml_inference_cutoff.py`: mô hình huấn luyện sau `as_of` bị từ chối (chạy bù ngày cũ không dùng mô hình mới) |
| US3 | 1 | `test_aggregator_comparison.py`: ba cách tổng hợp trên cùng giai đoạn ra một báo cáo; mỗi biến thể được đếm vào `count_variants` |
| US3 | 2, 3 | Cách mới không tốt hơn có ý nghĩa → cấu hình mặc định không đổi. Chế độ ít mẫu → trọng số chung |
| US3 | 4, 5 | `test_regime.py`, `test_regime_pit.py`: chuỗi tổng hợp cho đúng bốn chế độ; thêm dữ liệu sau ngày đó không đổi chế độ đã ghi; chế độ có trong `forecasts.regime` và lời giải thích |
| US3 | 6 | Kiểm không có đường nào tính độ rộng từ 5 mã pilot; thiếu nguồn toàn sàn thì bỏ thành phần |
| US4 | 1, 5 | `test_supplemental_pit.py`: số liệu có `report_date > as_of` không xuất hiện; số liệu không có `report_date` bị từ chối kèm lý do |
| US4 | 2, 4 | Nguồn trống → analyzer tự tắt kèm cảnh báo, pipeline không lỗi; một mã ít dữ liệu cơ bản thì chỉ mã đó bỏ `fundamental` |
| US4 | 3 | `fundamental` không sinh tín hiệu cho h5 (test) |
| US5 | 1–4 | `test_dashboard_phase3.py`: dữ liệu mẫu nhiều tháng; từng trang mới ở `vi` và `en` không thiếu chuỗi dịch (quét template); **mọi route** (lấy từ danh sách route của app) có tuyên bố miễn trừ |
| US5 | 5 | Danh sách route không có `POST`, `PUT`, `DELETE`; không có trang duyệt hay promotion |
| US6 | 1, 2 | `test_cusum.py` với `degrading_series.py`: chuỗi có suy giảm cài sẵn → cảnh báo trong vài chục phiên; chuỗi không suy giảm, ≥ 400 chuỗi mô phỏng: số phiên giữa hai báo động giả ≥ 85% mục tiêu 500 (chừa sai số mô phỏng ≈ 1/√400 = 5%). Làm thêm trên chuỗi có tự tương quan (giống nhãn h20) |
| US6 | 3, 4 | `test_notify_flow.py`: tắt mặc định → không gọi mạng (đã có `--disable-socket`, dùng notifier giả); bật và chạy lại cùng ngày → đúng một tin |
| US6 | 5–7 | Kênh ném lỗi → pipeline không đổi, `notifications` có dòng `failed`. Token giả xuất hiện **không** ở log, file, nội dung tin, thông báo lỗi của `httpx`, `sa config show`. Mỗi tin đã gửi có một dòng đủ loại, phạm vi, ngày, kênh, kết quả |
| US6 | 8 | `test_reliability.py`: dựng chuỗi `pipeline_runs` (ok ngay, failed rồi ok, `waiting` rồi ok, failed mãi) → số liệu hai loại đúng |
| US6 | 9 | Chỉ bật Telegram: `alert` đi Telegram, không đi email; `warn`, `info` không gửi khi `min_level = alert` |

Kiểm thêm:

- **Migration `forecasts`**: `test_forecast_roles_migration.py` dựng DB có dự báo thật, migrate, so số dòng, thứ tự `rowid` và kết quả view `scoring_forecasts` trước và sau; trigger bất biến còn hiệu lực. Chạy thử trên **bản sao** DB thật trước khi áp dụng.
- **Kênh champion không lẫn challenger**: có challenger đang chạy thì `sa report`, `SessionState`, scorecard và thông báo cho kết quả giống hệt khi không có challenger.
- **Kiến trúc**: `test_architecture.py` vẫn qua; `learning/` có `scikit-learn` nhưng lõi (`core`, `analyzers`, `aggregators`, `backtest`) không import `sklearn`, `httpx`, `smtplib`.
- **Hiệu năng (SC-006)**: `test_perf_challengers.py` đo `sa run daily` cho 5 mã với 3 challenger trên dữ liệu thật, dưới 5 phút, bộ nhớ đỉnh dưới 4 GB (`psutil`), không GPU. Đo cả thời gian huấn luyện một mốc ML và cả backtest ML 16 cửa sổ (không có trần, nhưng ghi lại).
- **Chất lượng mã**: `ruff`, `mypy`, test docstring, test chặn `noqa`; `scripts/check.py` đạt độ phủ ≥ 80%.

**Nghiệm thu từng tiêu chí của phase** (nhiều tiêu chí cần thời gian thật):

| Mã | Cách nghiệm thu |
|---|---|
| SC-001 | Có `ml_classifier` đã hiệu chỉnh, mô hình lưu băm và phiên bản; `test_ml_leakage.py` xanh |
| SC-002 | Đếm phiên dự báo thật đã chấm từ scorecard (≥ 60); mọi chỗ lệch dải kỳ vọng được ghi và giải thích trong báo cáo. Không dùng con số này kết luận có lợi thế |
| SC-003 | Dashboard có đủ trang mới, thông báo đẩy gửi được một tin thật qua `sa notify test` nếu chủ dự án bật |
| SC-004 | Báo cáo tỷ lệ thành công 30 ngày liên tục (≥ 99%, thực tế không lỗi phiên nào) và mọi sự cố có cảnh báo (đối chiếu `pipeline_runs` với `monitor_events`) |
| SC-005 | ≥ 1 challenger có `challenger_snapshots` hằng ngày; CUSUM có `sequential_points` hằng ngày. Có challenger nào được promotion hay không đều là kết quả hợp lệ |
| SC-006 | `test_perf_challengers.py` trên dữ liệu thật |

## Rủi ro

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| Cài đặt trước khi Phase 2 xong, dựa trên giao diện đoán sai | Cao | Task đầu tiên là kiểm cổng và đối chiếu bảng giao diện. Không viết mã đợt nào khi dòng tương ứng của bảng chưa khớp |
| Dựng lại bảng `forecasts` làm hỏng hoặc đổi thứ tự dữ liệu dự báo thật (không tạo lại được) | Cao | Sao lưu file DB trước khi migrate; test so số dòng, `rowid`, view; chạy thử trên bản sao DB thật; gộp vào lần dựng lại của Phase 2 nếu có để chỉ làm một lần |
| δ mặc định 0 làm điều kiện (b) gần như không đạt: 60 phiên h5 chỉ khoảng 12 mẫu độc lập, nên cận dưới của khoảng tin cậy chỉ ≥ 0 khi challenger tốt hơn rõ rệt | Cao | Đây là đúng yêu cầu spec, và “không promotion” là kết quả hợp lệ. Nhưng chủ dự án nên chọn δ > 0 (ví dụ một phần nhỏ Brier của baseline) **trước** khi đăng ký thí nghiệm; δ bị khóa cùng thí nghiệm nên không chỉnh được sau khi thấy kết quả |
| Kết quả ML đẹp giả (rò rỉ, thử nhiều cấu hình) | Cao | Test rò rỉ bằng cách đổi nhãn sau mốc; chỉ dùng cửa sổ không khóa; mỗi cấu hình ML thử thêm là một biến thể được đếm; chỉ qua cổng promotion |
| Thông tin cá nhân hoặc token lộ qua log: `httpx` ghi URL Telegram (có token) ở mức INFO, thông báo lỗi cũng chứa URL | Cao | Hạ log `httpx`/`httpcore`; che mẫu `/bot<token>/` trong bộ lọc log; bắt `httpx` lỗi rồi viết lại thông báo không kèm URL; test dùng token giả, quét log, file, nội dung tin |
| Báo động giả của CUSUM vì nhãn h20 chồng lấn làm các điểm tự tương quan | Trung bình | Hiệu chỉnh h bằng block bootstrap giữ tự tương quan; test thêm trên chuỗi có tự tương quan; ghi ARL ước lượng cạnh ngưỡng |
| Chuỗi vùng phát triển ngắn (khoảng 8 năm) nên μ0, σ ước lượng kém; mô hình đổi sau promotion làm ngưỡng cũ sai | Trung bình | Lưu ngưỡng theo `model_spec_version`; hiệu chỉnh lại ngay sau promotion từ backtest của chính challenger (đã có ở điều kiện a); chưa hiệu chỉnh thì ghi “chưa đủ mẫu”, không cảnh báo |
| Cấu hình thực tế (champion ⊕ promotion) khác file cấu hình, dễ gây nhầm | Trung bình | `sa config show --effective`; `sa promote --confirm` in đoạn YAML để chủ dự án có thể đưa vào `config/local.yaml` (gộp lại cho cùng kết quả); `config_version` luôn tính trên cấu hình đã gộp |
| Mô hình logistic theo từng mã có ít mẫu (≥ 400) nên nhiễu | Trung bình | L2 mạnh, kiểm Brier sau hiệu chỉnh; thiếu mẫu thì bỏ phương pháp. Nếu quá kém, thử gộp mã trong một thí nghiệm riêng |
| Kết quả `scikit-learn` khác nhau giữa máy (BLAS), làm băm mô hình lệch | Trung bình | Một luồng, seed cố định, làm tròn hệ số trước khi băm; test tái lập trên cùng máy; ghi phiên bản thư viện vào metadata |
| Nguồn miễn phí không có dữ liệu bổ sung, hoặc số liệu quý bị sửa lại (restatement) làm sai tính đúng thời điểm | Trung bình | Khảo sát trước; mặc định tắt. Chỉ lưu số liệu có `report_date`, ghi `fetched_at`; không ghi đè số đã có mà thêm dòng mới |
| Thêm 3 challenger làm `sa run daily` vượt 5 phút | Thấp | Challenger dùng chung chỉ báo và dữ liệu đã nạp; baseline sống cache theo (mã, ngày, cấu hình nhãn); đo ở test hiệu năng |
| Chạy bù gửi nhầm thông báo cũ | Thấp | Chỉ gửi sự kiện của phiên mới nhất; test chạy bù không gọi notifier |
| Phạm vi phình ra (random forest, lightgbm, độ rộng thị trường, tự động promotion) | Thấp | Ngoài phạm vi; ghi vào `CHANGELOG.md` như việc có thể làm sau khi có thí nghiệm đăng ký riêng |
