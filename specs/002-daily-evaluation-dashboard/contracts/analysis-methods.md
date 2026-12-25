# Hợp đồng: ba phương pháp phân tích mới (US5)

Tài liệu này ghi **quy tắc tín hiệu và giá trị mặc định trước khi viết test**, để không chỉnh số theo kết quả đo (plan, chỗ #4). Mọi số đều nằm trong `params` của phương pháp (constitution IV). Cả ba phương pháp mặc định **tắt** (`enabled: false`).

Quy ước chung:

- Phương pháp chỉ đọc `AnalysisContext` (dữ liệu đến `as_of`). Không gọi phương pháp khác; chỉ dùng module trợ giúp (`swings`, `divergence`, `levels`).
- “Không có ý kiến” nghĩa là trả tín hiệu rỗng, không phải trung lập.
- `min_sessions` ≤ 250 (bộ test chung `tests/lookahead/test_analyzers.py`).
- Mỗi mã lý do có mẫu câu tiếng Việt và tiếng Anh trong `locales/*.yaml`.

## 1. `volume_wyckoff` — giá và khối lượng

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `volume_avg_window` | 20 | Số phiên tính khối lượng trung bình |
| `spike_ratio` | 2.0 | Khối lượng ≥ `spike_ratio` × trung bình thì là spike |
| `donchian_window` | 20 | Cửa sổ kênh Donchian để xác định phá vỡ |
| `range_adx_max` | 20.0 | ADX dưới mức này là “đi ngang” |
| `range_width_max` | 0.10 | Biên độ (cao − thấp) / thấp của cửa sổ `range_window` không vượt mức này thì là “đi ngang” |
| `range_window` | 40 | Cửa sổ xét biên độ đi ngang |
| `flow_sessions` | 20 | Số phiên so OBV và A/D để biết dòng tiền tăng hay giảm |
| `swing_window` | 5 | Cửa sổ swing cho phân kỳ |
| `divergence_window` | 60 | Cửa sổ tìm phân kỳ |
| `mfi_low` / `mfi_high` | 20.0 / 80.0 | Ngưỡng MFI quá bán / quá mua |
| `min_strength` | 0.5 | Độ mạnh tối thiểu để tín hiệu được phát |
| `base_confidence` | 0.5 | Độ tin cậy cơ sở |
| `spike_confidence` | 0.75 | Độ tin cậy khi phá vỡ có khối lượng |
| `mfi_penalty` | 0.5 | Hệ số nhân độ tin cậy khi MFI ngược hướng (0 ≤ hệ số < 1) |
| `min_sessions` | 120 | Số phiên tối thiểu |

Quy tắc:

1. **Phá vỡ có khối lượng.** Giá đóng cửa vượt cận trên (dưới) Donchian của phiên trước **và** có spike thì cùng hướng, độ tin cậy `spike_confidence`. Mã: `VW_BREAKOUT_VOLUME_UP`, `VW_BREAKOUT_VOLUME_DOWN`.
2. **Phá vỡ không có khối lượng.** Phá vỡ mà không spike thì không có ý kiến từ quy tắc này; `metadata["weak_breakout"] = true`. Mã: `VW_BREAKOUT_WEAK`.
3. **Phân kỳ.** Dùng lại `find_divergence`, truyền OBV và A/D vào chỗ RSI. Giá lập đỉnh cao hơn mà OBV hoặc A/D đỉnh thấp hơn là phân kỳ giảm; ngược lại là phân kỳ tăng. Mã: `VW_DIVERGENCE_BULL`, `VW_DIVERGENCE_BEAR`.
4. **Tích lũy / phân phối.** Giá đi ngang (ADX < `range_adx_max` **và** biên độ ≤ `range_width_max`), OBV và A/D cùng tăng trong `flow_sessions` phiên thì nghiêng tích lũy (tăng); cùng giảm thì nghiêng phân phối (giảm). Mã: `VW_ACCUMULATION`, `VW_DISTRIBUTION`.
5. **MFI** quá mua hoặc quá bán chỉ nhân độ tin cậy với `mfi_penalty` khi **ngược** hướng đã chọn; không đổi hướng. Mã: `VW_MFI_AGAINST`.
6. Hướng cuối là dấu của tổng các quy tắc 1, 3, 4; tổng bằng 0 thì không có ý kiến. Độ mạnh = trung bình độ mạnh của các quy tắc cùng hướng, không dưới `min_strength` thì mới phát.

Khi nhiều quy tắc cùng hướng, độ tin cậy lấy giá trị **lớn nhất** trong các quy tắc đó.

Giới hạn đã biết: ngưỡng chưa hiệu chỉnh; khối lượng thị trường Việt Nam có phiên đáo hạn và phiên cơ cấu chỉ số làm spike không mang ý nghĩa dòng tiền.

## 2. `patterns` — nến và mô hình giá

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `body_small` | 0.3 | Thân nhỏ khi thân / biên độ nến ≤ mức này |
| `doji_body` | 0.1 | Doji khi thân / biên độ ≤ mức này |
| `shadow_long` | 2.0 | Bóng dài khi bóng ≥ `shadow_long` × thân |
| `shadow_short` | 0.3 | Bóng ngắn khi bóng ≤ `shadow_short` × biên độ |
| `context_sessions` | 10 | Số phiên xét xu hướng ngữ cảnh |
| `context_move` | 0.03 | Xu hướng ngữ cảnh khi giá đổi ≥ mức này trong `context_sessions` phiên |
| `swing_window` | 5 | Cửa sổ swing cho mô hình giá |
| `peak_tolerance` | 0.03 | Hai đỉnh (đáy) chênh nhau không quá mức này (tỷ lệ) |
| `pattern_lookback` | 120 | Số phiên tìm hai đỉnh (đáy) |
| `strength` | 0.6 | Độ mạnh hằng số của tín hiệu |
| `confidence` | 0.5 | Độ tin cậy hằng số của tín hiệu |
| `min_sessions` | 120 | Số phiên tối thiểu |

Mô hình nến (chỉ dùng nến đến `t`):

| Mã | Điều kiện | Hướng khi hợp ngữ cảnh |
|---|---|---|
| `CANDLE_ENGULFING_BULL` / `_BEAR` | Nến `t` ngược màu và thân bao trùm thân nến `t−1` | Tăng sau xu hướng giảm / giảm sau xu hướng tăng |
| `CANDLE_HARAMI_BULL` / `_BEAR` | Thân nến `t` nằm trong thân nến `t−1` và ngược màu | Như trên |
| `CANDLE_HAMMER` | Thân nhỏ, bóng dưới dài, bóng trên ngắn | Tăng, sau xu hướng giảm |
| `CANDLE_SHOOTING_STAR` | Thân nhỏ, bóng trên dài, bóng dưới ngắn | Giảm, sau xu hướng tăng |
| `CANDLE_DOJI` | Thân ≤ `doji_body` | Chỉ ghi sự kiện, không có hướng |
| `CANDLE_MORNING_STAR` | Nến giảm dài, nến thân nhỏ, nến tăng đóng trên giữa nến đầu | Tăng |
| `CANDLE_EVENING_STAR` | Nến tăng dài, nến thân nhỏ, nến giảm đóng dưới giữa nến đầu | Giảm |

Mô hình giá (swing đã xác nhận, `swings.py`):

| Mã | Điều kiện |
|---|---|
| `PRICE_DOUBLE_TOP` | Hai đỉnh swing chênh ≤ `peak_tolerance`, và giá đóng cửa **phá đường cổ** (đáy thấp nhất giữa hai đỉnh). Hướng giảm |
| `PRICE_DOUBLE_BOTTOM` | Hai đáy swing chênh ≤ `peak_tolerance`, và giá đóng cửa phá lên đường cổ (đỉnh cao nhất giữa hai đáy). Hướng tăng |

`metadata["events"]`: **danh sách mã mô hình xuất hiện tại `t`** (kể cả mô hình không hợp ngữ cảnh, kể cả khi tín hiệu rỗng), mỗi mã là một chuỗi ở bảng trên. Thống kê mô hình (`pattern_stats`) đọc khóa này.

Cách gộp: hướng là dấu của tổng hướng các mô hình hợp ngữ cảnh (cộng các mô hình giá). Ngữ cảnh áp cho mọi mô hình nến có hướng, gồm cả morning star và evening star. Hai đỉnh (đáy) chỉ tính ở phiên đầu tiên phá đường cổ.

Giới hạn đã biết: độ mạnh và độ tin cậy là hằng số vì mục đích là đo mô hình có giá trị không; số mã mô hình nhiều nên số kiểm định lớn, Holm sẽ khắt khe.

## 3. `quant` — thống kê định lượng

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `hurst_window` | 120 | Cửa sổ Hurst (R/S); không dưới 100 |
| `hurst_trend` | 0.55 | Hurst trên mức này là chế độ xu hướng |
| `hurst_revert` | 0.45 | Hurst dưới mức này là chế độ hồi quy về trung bình |
| `regression_window` | 60 | Cửa sổ hồi quy tuyến tính giá theo thời gian |
| `zscore_window` | 20 | Cửa sổ z-score của giá đóng cửa |
| `z_entry` | 2.0 | Ngưỡng |z| để có tín hiệu hồi quy |
| `adf_window` | 120 | Cửa sổ ADF |
| `adf_lags` | 1 | Số độ trễ ADF (cố định) |
| `vol_halflife` | 20 | Bán rã EWMA của biến động |
| `vol_ratio_high` | 1.5 | EWMA vol ≥ mức này × trung vị 250 phiên thì giảm độ tin cậy |
| `vol_penalty` | 0.7 | Hệ số nhân độ tin cậy khi biến động cao |
| `base_confidence` | 0.5 | Độ tin cậy cơ sở |
| `benchmark` | `VNINDEX` | Chuỗi so sánh sức mạnh tương đối |
| `rs_sessions` | 60 | Cửa sổ sức mạnh tương đối |
| `min_sessions` | 250 | Số phiên tối thiểu |

Quy tắc:

1. **Xu hướng** (Hurst > `hurst_trend`): hướng theo dấu độ dốc hồi quy, độ mạnh = R². Mã: `QUANT_TREND_UP`, `QUANT_TREND_DOWN`.
2. **Hồi quy về trung bình** (Hurst < `hurst_revert` **và** ADF vượt giá trị tới hạn 5% tức chuỗi dừng): z ≤ −`z_entry` là tăng, z ≥ `z_entry` là giảm; độ mạnh = min(1, |z| / (2 × `z_entry`)). Mã: `QUANT_REVERT_UP`, `QUANT_REVERT_DOWN`.
3. Còn lại không có ý kiến. Mã: `QUANT_NO_REGIME`.
4. **Biến động.** EWMA vol cao bất thường thì nhân độ tin cậy với `vol_penalty`, không đổi hướng. Mã: `QUANT_VOL_HIGH`.
5. **Sức mạnh tương đối** so với VNINDEX chỉ là chứng cứ phụ trong `metadata` (`rs`); không đổi hướng và độ mạnh. Thiếu VNINDEX thì không lỗi, ghi `metadata["benchmark_missing"] = true`. Không có mã lý do riêng.

### Định nghĩa đặc trưng (F4.06)

| Chỉ báo | Định nghĩa |
|---|---|
| `log_return` | `ln(close_t / close_{t−1})` |
| `moments` | Skew và kurtosis dư (kurtosis − 3) của `log_return` trong cửa sổ cuốn, tham số `window` |
| `acf` | Tự tương quan mẫu của `log_return` ở một độ trễ `lag` mỗi lần gọi |
| `zscore` | `(close_t − trung bình cửa sổ) / độ lệch chuẩn mẫu (ddof=1)` |
| `linreg` | Hồi quy OLS `close` theo chỉ số phiên trong cửa sổ: độ dốc, R², t của độ dốc |
| `hurst` | R/S: chia cửa sổ thành các đoạn kích thước 8, 16, 32, 64 (không chồng nhau, tính từ cuối cửa sổ), lấy trung bình R/S theo cỡ, hệ số góc của hồi quy log–log là Hurst |
| `ewma_vol` | Căn của EWMA bình phương lợi suất log với bán rã `halflife`, khởi động bằng bình phương lợi suất đầu tiên |

### ADF

`adf_statistic`: hồi quy `Δy_t = α + γ·y_{t−1} + Σ δ_i·Δy_{t−i} + ε` (số độ trễ cố định `adf_lags`), thống kê là `t = γ̂ / SE(γ̂)`. Giá trị tới hạn MacKinnon (hồi quy có hằng số, không xu thế, mẫu lớn): **1% = −3,43; 5% = −2,86; 10% = −2,57**. Chuỗi được coi là dừng khi thống kê **nhỏ hơn** giá trị tới hạn 5%. **Không có p-value.**

Giới hạn đã biết so với `statsmodels`: không chọn độ trễ tự động (AIC), không hiệu chỉnh cỡ mẫu nhỏ, chỉ có ba mức tới hạn. Chỉ dùng để phân loại chế độ. R/S thiên lệch ở cửa sổ ngắn nên mặc định không dưới 100.

### Lệch so với `features.md`

ADF tự cài; biến động dùng EWMA thay GARCH; không có mùa vụ và Diebold–Mariano (plan, chỗ #2 và #3).
