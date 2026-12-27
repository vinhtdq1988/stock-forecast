# Hợp đồng cấu hình

Cấu hình được kiểm tra khi khởi động. Khóa lạ, thiếu khóa, sai kiểu hoặc ngoài miền giá trị đều làm chương trình dừng với mã thoát 2, kèm đường dẫn khóa và lý do.

**Thứ tự ưu tiên** (sau ghi đè trước): `config/default.yaml` → file của `--config` hoặc `config/local.yaml` → biến môi trường `SA_…` → tham số dòng lệnh.

**Biến môi trường** dùng hai dấu gạch dưới để xuống một cấp: `SA_LOGGING__LEVEL=DEBUG` ghi đè `logging.level`. Từ điển được hợp nhất theo khóa; danh sách và giá trị đơn bị thay cả.

**Đường dẫn tương đối** trong cấu hình được hiểu theo thư mục làm việc, tức thư mục gốc của dự án. Tác vụ chạy tự động cũng đặt thư mục này ([cli.md](./cli.md)).

## Các file

| File | Nội dung |
|---|---|
| `config/default.yaml` | Mọi tham số, có giá trị mặc định |
| `config/local.yaml` | Ghi đè trên từng máy, không đưa vào git |
| `config/holidays_vn.yaml` | Ngày nghỉ (`holidays`), ngày sàn ngừng ngoài kế hoạch (`unscheduled`), khoảng phủ `valid_from` và `valid_through`. Danh sách 2027 ở [research.md](../research.md) R13 |
| `config/corporate_actions.yaml` | Sự kiện doanh nghiệp nhập tay, định dạng ở F1.05. Không bắt buộc, có thể để trống |
| `config/mismatch_notes.yaml` | Lời giải thích cho từng chỗ lệch so với CafeF. Không bắt buộc |

## Giá trị mặc định

Lý do chọn các ngưỡng nằm ở [research.md](../research.md) R12.

```yaml
universe:
  symbols:
    - {symbol: MBB, exchange: HOSE, sector: bank, is_vn30: true}
    - {symbol: SSI, exchange: HOSE, sector: securities, is_vn30: true}
    - {symbol: STB, exchange: HOSE, sector: bank, is_vn30: true}
    - {symbol: VCB, exchange: HOSE, sector: bank, is_vn30: true}
    - {symbol: VNM, exchange: HOSE, sector: consumer, is_vn30: true}
    # khóa không bắt buộc:
    #   name: tên công ty, mặc định để trống
    #   is_vn30: mặc định false
    #   suspended_from: ngày bắt đầu tạm ngừng giao dịch, mặc định null
  indices: [VNINDEX]

market_rules:
  timezone: Asia/Ho_Chi_Minh
  open_time: "09:00"
  data_cutoff_time: "15:15"      # trước giờ này không nhận giá của ngày hiện tại
  exchanges:
    HOSE: {price_band: 0.07, lot_size: 100}
  calendar_file: config/holidays_vn.yaml

data_source:
  primary: csv_cafef
  fallback: []
  refetch_sessions: 5            # số phiên gần nhất luôn lấy lại từ nguồn API (FR-020)
  extra: {enabled: false, source: null, lookback_days: 30}   # khối ngoại, độ rộng toàn sàn, số liệu quý; chưa có nguồn được xác nhận (spec 003)
  csv_cafef:
    auto_download: true          # tự kiểm tra và tải sau mỗi phiên; false = chỉ nạp tay
    base_url: "https://cafef1.mediacdn.vn/data/ami_data"
    timeout_seconds: 120
    max_attempts: 3              # số lần thử trong một lần gọi, khi lỗi tạm thời
    on_bad_row: error            # error | skip
    # mẫu tên file: contracts/cafef-files.md
    format:
      encoding: utf-8-sig
      delimiter: ","
      decimal: "."
      date_format: "%Y%m%d"
      price_multiplier: 1000     # giá trong file × số này = đồng; không áp dụng cho chỉ số
      columns:
        symbol: "<Ticker>"
        date: "<DTYYYYMMDD>"
        open: "<Open>"
        high: "<High>"
        low: "<Low>"
        close: "<Close>"
        volume: "<Volume>"

storage:
  backend: sqlite
  db_path: data/db/stock_analysis.sqlite
  raw_dir: data/raw
  artifacts_dir: data/artifacts

corporate_actions:
  file: config/corporate_actions.yaml
  infer_missing: true            # ngày chưa nhập thì dùng hệ số của CafeF, research.md R6
  inferred_min_change: 0.002     # thay đổi hệ số nhỏ hơn mức này coi như làm tròn
  match_window_sessions: 5       # vùng coi là nhập lệch ngày, không suy ra thêm

quality:
  price_jump_tolerance: 0.005
  max_zero_volume_streak: 5
  min_history_sessions: 250
  source_mismatch_threshold: 0.005
  gate:                          # cổng chặn phân tích khi dữ liệu có lỗi nghiêm trọng (FR-024)
    enabled: true
    lookback_sessions: 20        # chỉ xét vấn đề trong chừng này phiên cuối
    max_error_issues: 0          # số lỗi mức ERROR được phép
    max_missing_rate: 0.10       # tỷ lệ phiên thiếu tối đa

reconcile:                       # đối chiếu giá gốc giữa hai nguồn (FR-023)
  enabled: true                  # chỉ chạy khi có ít nhất một nguồn dự phòng
  window_sessions: 20
  close_rel_tol: 0.005
  volume_rel_tol: 0.05
  max_mismatch_rate: 0.02
  max_missing_rate: 0.05

analysis:
  history_start: 2015-01-01      # dùng chung cho backtest và chạy hằng ngày

indicators: {}                   # chỉ ghi khi muốn khác tham số mặc định

analyzers:
  - {id: trend, enabled: true, weight: 1.0, params: {fast: 20, slow: 50, slope_sessions: 5, adx_trend: 25, adx_flat: 20, dead_zone: 0.2, swing_window: 5,
      component_weights: {h5: {ma: 1, macd: 2, dmi: 1, ichimoku: 1, dow: 1}, h20: {ma: 2, macd: 1, dmi: 1, ichimoku: 1, dow: 2}}}}
  - {id: momentum, enabled: true, weight: 1.0, params: {rsi_low: 30, rsi_high: 70, stoch_low: 20, stoch_high: 80, cci_limit: 100, adx_trend: 25, swing_window: 5, divergence_window: 60,
      min_strength: 0.5, overextension_penalty: 0.5, divergence_confidence: 0.5}}
  - {id: volatility_breakout, enabled: true, weight: 1.0, params: {squeeze_percentile: 0.2, squeeze_window: 120, squeeze_lookback: 5, breakout_atr_mult: 0.25, swing_window: 5,
      min_strength: 0.5, base_confidence: 0.5, squeeze_confidence: 0.75}}
  # Ba phương pháp dưới đây đang tắt. Chỉ bật sau khi thí nghiệm ablation kết luận `accepted`.
  - {id: volume_wyckoff, enabled: false, weight: 1.0, params: {volume_avg_window: 20, spike_ratio: 2.0, donchian_window: 20, range_adx_max: 20.0, range_width_max: 0.1, range_window: 40,
      flow_sessions: 20, swing_window: 5, divergence_window: 60, mfi_low: 20.0, mfi_high: 80.0, min_strength: 0.5, base_confidence: 0.5, spike_confidence: 0.75, mfi_penalty: 0.5, min_sessions: 120}}
  - {id: patterns, enabled: false, weight: 1.0, params: {body_small: 0.3, doji_body: 0.1, shadow_long: 2.0, shadow_short: 0.3, context_sessions: 10, context_move: 0.03, swing_window: 5,
      peak_tolerance: 0.03, pattern_lookback: 120, strength: 0.6, confidence: 0.5, min_sessions: 120}}
  - {id: quant, enabled: false, weight: 1.0, params: {hurst_window: 120, hurst_trend: 0.55, hurst_revert: 0.45, regression_window: 60, zscore_window: 20, z_entry: 2.0, adf_window: 120,
      adf_lags: 1, vol_halflife: 20, vol_ratio_high: 1.5, vol_penalty: 0.7, base_confidence: 0.5, benchmark: VNINDEX, rs_sessions: 60, min_sessions: 250}}

aggregator:
  id: weighted_vote
  params: {}
  min_signals: 2
  p_min: 0.40
  agreement_min: 0.40
  key_level_merge_pct: 0.01
  max_key_levels: 3

labels:
  horizons: {h5: 5, h20: 20}
  method: atr                    # atr | fixed
  k: 0.5
  fixed_pct: {h5: 0.03, h20: 0.06}

backtest:
  test_windows: {first: 2017-01-01, last: 2026-12-31, length_months: 6, locked_from: 2025-01-01}
  window: expanding
  min_train_sessions: 400
  refit_every: 20
  embargo: auto                  # bằng khung dự báo dài nhất
  random_baseline_draws: 200
  bootstrap: {samples: 2000, block_multiple: 4, confidence: 0.95}
  workers: auto
  seed: 20261219

schedule:
  active_from: null              # ngày bắt đầu đếm phiên bị lỡ; null = ngày cài lịch lần đầu
  first_run_time: "21:45"
  retry_minutes: 30
  wake_to_run: false

evaluation: {revision_tolerance: 0.005}   # dung sai khi chấm lại sau điều chỉnh giá (chấm điểm hằng ngày)
# Tự học trọng số và bộ hiệu chỉnh (US6). Bật là đổi model_spec_version. Giá trị khởi điểm, chưa hiệu chỉnh.
learning:
  enabled: false
  refit_every: 20                # phiên
  auto_apply: false              # true = tự duyệt ứng viên đạt mọi rào chắn
  approval_reminder_sessions: 5
  min_samples: 250               # số cặp dự báo–nhãn
  min_effective_samples: 30
  shrinkage: 0.5                 # 0 = giữ trọng số học, 1 = trọng số đều
  weight_bounds: [0.02, 0.6]
  max_weight_delta: 0.10
  noninferiority_window: 60      # phiên
  noninferiority_margin: 0.005   # Brier
  calibration: {method: bias_temperature, min_samples: 500}
monitoring:
  disk_percent_max: 80           # đĩa đầy (%)
  data_stale_sessions: 1         # dữ liệu cũ (số phiên)
  scorecard_windows: [60, 120, 250]   # số phiên có kết quả
  scorecard_band: [0.05, 0.95]   # dải kỳ vọng (phân vị)
  min_effective_samples: 30
  drift: {window: 60, quantile: 0.99, consecutive_sessions: 5, revision_lookback: 5}   # giá trị khởi điểm
  safe_mode: {enabled: true, fallback: previous_state}   # previous_state | equal_weights; chỉ có tác dụng khi learning.enabled
  sequential:                    # cảnh báo mô hình kém dần (CUSUM); cần chạy `sa monitor calibrate` trước
    enabled: true
    arl0_sessions: 500           # số phiên trung bình giữa hai báo động giả của cả hệ thống
    trigger_safe_mode: false     # chỉ có tác dụng khi learning.enabled
# Thông báo đẩy, mặc định tắt. Token, mật khẩu và địa chỉ nằm ở biến môi trường, không nằm ở đây.
alerting:
  push:
    enabled: false
    min_severity: alert          # info | warn | alert
    telegram: {enabled: false}
    email: {enabled: false}
explanation: {max_same_direction: 3, max_opposing: 2}   # số lý do cùng hướng và ngược hướng trong câu giải thích
delivery: {language: vi, dashboard: {session_hours: 12, cookie_secure: true, login_max_attempts: 5, login_window_minutes: 10, page_size: 50}}   # ngôn ngữ mặc định: vi | en; dashboard: hạn phiên (giờ), cookie Secure, giới hạn đăng nhập sai (số lần, số phút), cỡ trang API. Mật khẩu và khóa nằm ở biến môi trường
# Sao lưu ra ngoài máy chủ. Địa chỉ và mật khẩu kho nằm ở biến môi trường, không nằm ở đây.
backup: {enabled: false, every_hours: 24, max_age_hours: 36, keep_daily: 7, keep_weekly: 4, keep_monthly: 6}
significance: {alpha: 0.05, correction: holm, min_occurrences: 30, permutations: 2000}   # kiểm định ý nghĩa (ablation, mô hình nến): mức sai toàn nhóm, cách hiệu chỉnh, số lần xuất hiện tối thiểu, số lần hoán vị khối
sensitivity: {oos_windows: 2, max_is_oos_gap: 0.05, stable_band: 0.01, min_stable_share: 0.25, max_param_ratio: 0.01}   # độ nhạy tham số: giá trị khởi điểm, chưa hiệu chỉnh
# Chạy shadow và promotion mô hình (spec 003). δ và số phiên được chụp khi đăng ký thí nghiệm.
champion_challenger:
  max_challengers: 3
  min_shadow_sessions: 60        # số phiên đã chấm tối thiểu, tính riêng từng khung
  non_inferiority_margin: 0.0    # δ: mức Brier được phép kém hơn champion
# Mô phỏng chiến lược (spec 004). Mọi giá trị được chụp khi đăng ký thí nghiệm, trừ đường dẫn file quy tắc. Không ảnh hưởng dự báo.
simulation:
  capital: 1000000000            # vốn ban đầu (đồng)
  target_weight: equal           # equal = 1 / số mã, hoặc một số trong (0, 1]
  signal_fields: [label]         # trường của dự báo mà quy tắc dùng; không được dùng điểm tin cậy
  rules: {horizon: h5, hold_sessions: 5}   # bán khi hết số phiên này kể từ dự báo tăng gần nhất
  liquidity: {share: 0.05, sessions: 20}   # mỗi lệnh tối đa 5% giá trị giao dịch bình quân 20 phiên
  risk: {stop_atr: 2.0, atr_sessions: 14, take_profit_atr: null, max_symbol_weight: 0.2, max_sector_weight: 0.4}
  filters: {index: VNINDEX, index_sessions: 50, breadth_sessions: 5, breadth_min: 0.5}
  variants:                      # chỉ `main` dùng để quyết định
    - {name: main, risk: true, index_filter: false, breadth_filter: false}
    - {name: no_risk, risk: false, index_filter: false, breadth_filter: false}
    - {name: index_filter, risk: true, index_filter: true, breadth_filter: false}
    - {name: index_breadth_filter, risk: true, index_filter: true, breadth_filter: true}
  costs:                         # phí và trượt giá mỗi chiều; mức `mid` dùng để quyết định; thuế bán ở file quy tắc
    - {name: low, fee: 0.001, slippage: 0.0005}
    - {name: mid, fee: 0.0015, slippage: 0.001}
    - {name: high, fee: 0.0025, slippage: 0.002}
  trading_rules_file: config/trading_rules_vn.yaml
logging: {level: INFO, dir: data/logs, max_bytes: 10000000, backup_count: 10}
```

## Quy tắc kiểm tra thêm

- `labels.k` > 0; mọi khung dự báo > 0.
- `p_min` nằm giữa 1/3 và 1; `agreement_min` từ 0 đến 1.
- `locked_from` phải trùng với ngày đầu của một cửa sổ kiểm tra.
- `id` của nguồn, phương pháp và cách tổng hợp phải tồn tại. Lỗi liệt kê các id hợp lệ.
- `params` được kiểm tra bằng schema do chính plugin khai báo.
- `trend`: `adx_flat` < `adx_trend`; `dead_zone` > 0; trọng số thành phần ≥ 0 và tổng mỗi khung > 0. Khung không có trong `component_weights` dùng trọng số bằng nhau.
- `momentum`: `rsi_low` < 50 < `rsi_high`; `stoch_low` < `stoch_high`; `cci_limit` > 0; `overextension_penalty` từ 0 đến dưới 1.
- `volatility_breakout`: `breakout_atr_mult` > 0; `base_confidence` ≤ `squeeze_confidence`.
- `min_strength`, `base_confidence`, `squeeze_confidence` và `divergence_confidence` lớn hơn 0 và không quá 1.
- `csv_cafef.format.columns` phải đủ bảy cột, không trùng tên; `price_multiplier` > 0.
- `holidays_vn.yaml` phải phủ cả khoảng dữ liệu. Khi cần một ngày ngoài `valid_from`–`valid_through`, lệnh dừng với thông báo cần bổ sung lịch.
- Thiếu hoặc sai một mục trong `corporate_actions.yaml` chỉ gây cảnh báo, không làm dừng chương trình ([data-model.md](../data-model.md)). Chỉ khi file không đọc được dưới dạng YAML thì mới dừng với mã thoát 2.

- `alerting.push`: một kênh chỉ gửi khi cả `alerting.push.enabled` và `enabled` của kênh đều là `true`. Kênh đang bật mà thiếu biến môi trường thì `sa config validate` báo tên biến, không in giá trị. Tên các biến ở [server.env.example](../../../deploy/server.env.example).
- `data_source.extra`: `source` là `id` của một nguồn có khai báo `extra_data()`. Bật mà chưa có nguồn, hoặc nguồn lỗi, thì chỉ mở cảnh báo `extra_data_missing`; phiên vẫn chạy. Mục này không làm đổi `model_spec_version`.
- `monitoring.sequential` và `alerting` không làm đổi `model_spec_version`.

## Ngưỡng phải đăng ký trước backtest

`quality.*`, `analysis.history_start`, `aggregator.min_signals`, `aggregator.p_min`, `aggregator.agreement_min`, `dead_zone` của phương pháp `trend`, `labels.*`, và mọi khóa của `backtest` trừ `workers`, `seed`. Từ đợt US5 thêm `significance.*` (`alpha`, `correction`, `min_occurrences`, `permutations`); thí nghiệm đăng ký trước đợt này không có các khóa đó và không bị từ chối vì thiếu chúng.

`significance`: `alpha` nằm trong (0, 1); `correction` hiện chỉ có `holm`; `min_occurrences` và `permutations` > 0. Mục này không nằm trong dữ liệu được băm thành `model_spec_version`.

Từ đợt US6 thêm các số của rào chắn tự học: `learning.*` trừ `enabled`, `auto_apply` và `approval_reminder_sessions`. Thí nghiệm cũ không bị từ chối vì thiếu chúng.

`learning`: `shrinkage` từ 0 đến 1; `weight_bounds` có dạng `[thấp, cao]` với 0 ≤ thấp < cao ≤ 1; các số còn lại không âm. Mục này chỉ được băm vào `model_spec_version` khi `enabled: true`, trừ `approval_reminder_sessions`. Đổi mục `monitoring` không đổi `model_spec_version`. Mọi số trong `learning` và `monitoring.drift` là giá trị khởi điểm, **chưa hiệu chỉnh** trên dữ liệu thật.

Từ spec 003 thêm hai số của cổng promotion: `champion_challenger.min_shadow_sessions` và `champion_challenger.non_inferiority_margin` (δ). Mức ý nghĩa của cổng là `significance.alpha`, vốn đã phải đăng ký. Cổng promotion luôn dùng giá trị trong bản đăng ký. Thí nghiệm cũ thiếu hai khóa này vẫn chạy backtest được, nhưng không dùng để bật challenger. Mục `champion_challenger` không làm đổi `model_spec_version`.

Từ spec 004 thêm `simulation.*` (trừ `trading_rules_file`), quy tắc quyết định và danh sách mã. `simulation` phải có biến thể `main` (có quản trị rủi ro, không có bộ lọc), mức chi phí `mid` và ít nhất ba mức chi phí; tỷ trọng nằm trong (0, 1]; phí và trượt giá không âm. Thí nghiệm cũ thiếu danh sách mã được hiểu là 5 mã pilot; thiếu `simulation.*` thì vẫn chạy backtest được nhưng không dùng để mô phỏng. Mục `simulation` không làm đổi `model_spec_version`.

`seed` cũng được chụp lại. Đổi `seed` không bị từ chối, nhưng báo cáo phải nêu, vì thử nhiều seed có thể làm đổi một kết luận sát ngưỡng.

Cách so với bản đã đăng ký ở [cli.md](./cli.md).

## Hai mã phiên bản

Cả hai là 12 ký tự đầu của SHA-256 trên JSON đã sắp khóa và bỏ bí mật.

| Mã | Tính từ | Dùng để |
|---|---|---|
| `config_version` | Toàn bộ cấu hình, gồm cả nội dung file lịch và file sự kiện | Chạy lại đúng một lần chạy |
| `model_spec_version` | Phần ảnh hưởng tới dự báo: `analysis`, `indicators`, `analyzers` đang bật, `aggregator`, `labels`, `quality.min_history_sessions`, `data_source.primary`, các tham số suy ra sự kiện trong `corporate_actions`; cộng `id@version` của từng chỉ báo, phương pháp, cách tổng hợp, hàm nhãn, cách điều chỉnh giá và khung dự báo | Gộp các dự báo cùng một mô hình |

Hai phiên bản bao trùm nhiều file. Sửa logic trong file nào thì tăng phiên bản của nhóm đó:

| Phiên bản | Khai báo ở | Gồm |
|---|---|---|
| `adjustment@…` | `core/adjustment/factors.py` | Suy ra và hợp nhất sự kiện, quy đổi phiên thiếu, điều chỉnh giá |
| `forecast_frame@…` | `aggregators/frame.py` | Chia đoạn, chạy phương pháp, nhãn, “không chắc chắn”, đồng thuận, đóng góp, vùng giá |

Đổi `logging`, `schedule`, `storage` hoặc danh sách mã không làm đổi `model_spec_version`. Nhập thêm một sự kiện doanh nghiệp cũng không làm đổi mã này, vì đó là thay đổi dữ liệu, không phải thay đổi mô hình.
