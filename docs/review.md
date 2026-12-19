# REVIEW TRƯỚC GIAI ĐOẠN PHÁT TRIỂN – `stock-analysis`

| Mục | Nội dung |
|---|---|
| Tài liệu được review | [docs/requirements.md](docs/requirements.md) v0.5 · [docs/features.md](docs/features.md) v0.4 (cả hai **chưa commit**) |
| Ngày | 2026-12-19 |
| Phạm vi | Tính đúng đắn, nhất quán giữa hai tài liệu, khả thi kỹ thuật và thống kê, sẵn sàng cho Phase 1 |
| Cách làm | Đọc toàn bộ hai tài liệu; mô phỏng số để kiểm tra các giả định thống kê (phụ lục A); kiểm tra thông tin bên ngoài: vnstock, rổ VN30, thư viện (phụ lục B) |

---

## 1. Kết luận

**Chưa nên bắt đầu Phase 1 đầy đủ.** Có thể bắt đầu ngay **F0.01 (spike nguồn dữ liệu, cần mở rộng phạm vi – xem B1)** và **F0.02 (khung dự án)**. Các tính năng còn lại của Phase 1 nên chờ đến khi xử lý xong 3 điểm chặn (B1–B3) và chốt 4 quyết định ở mục 4.

Tài liệu có nền tảng tốt: point-in-time, lưu dự báo bất biến, version kép, sổ thí nghiệm, nhận thức rõ về công suất thống kê thấp (M11) và rủi ro R-16. Các vấn đề chính **không nằm ở cấu trúc**. Chúng thuộc ba nhóm:

1. **Nguồn dữ liệu chính đã thay đổi hoàn toàn**, nhưng tài liệu vẫn mô tả mô hình cũ: vnstock không còn trên PyPI, bản cũ ngừng hoạt động từ 10/11/2026, bản mới yêu cầu khóa của nguồn (B1).
2. **Khung đánh giá không khớp với nhãn đã chốt** (k = 0,5). Chỉ tiêu G-03 và baseline Brier hiện tại cho kết luận sai. Một dự báo không chứa thông tin (1/3, 1/3, 1/3) cũng “vượt baseline” (B2, B3).
3. **Một số cơ chế được đặc tả mâu thuẫn nhau** và sẽ hỏng khi chạy thật: cache chặn retry, điều kiện tính forward test, ngưỡng PSI, trọng số học suy biến (H1–H9).

### Tổng hợp

| Mức | Số lượng | ID |
|---|---|---|
| **Chặn** – phải xử lý trước khi code Phase 1 (trừ F0.01, F0.02) | 3 | B1, B2, B3 |
| **Cao** – sẽ gây lỗi thật hoặc kết luận sai; sửa đặc tả trước khi làm tính năng liên quan | 9 | H1–H9 |
| **Trung bình** – mâu thuẫn hoặc thiếu sót cần sửa trong tài liệu | 10 | M1–M10 |
| **Thấp** – công cụ, quy trình | 4 | L1–L4 |

### Thuật ngữ dùng trong review

| Thuật ngữ | Giải thích ngắn |
|---|---|
| Brier | Sai số của dự báo xác suất, càng thấp càng tốt. Dự báo đúng và chắc chắn 100% có Brier = 0 |
| Climatology | Dự báo luôn bằng tần suất lịch sử của từng lớp (vd. 24% tăng, 52% đi ngang, 24% giảm). Mốc so sánh tối thiểu cho Brier |
| Brier skill | Mức Brier tốt hơn climatology. Âm nghĩa là kém hơn cả việc đoán theo tần suất |
| Tỷ lệ nền | Tỷ lệ xuất hiện tự nhiên của một lớp, tức là mức đúng khi đoán ngẫu nhiên lớp đó |
| Holdout | Phần dữ liệu cuối được khóa lại, chỉ dùng để kiểm tra lần cuối |
| Purge / embargo | Bỏ các mẫu có nhãn chưa biết tại mốc học / bỏ thêm một khoảng đệm quanh mốc đó |
| PSI | Chỉ số đo phân phối dữ liệu mới lệch bao nhiêu so với dữ liệu tham chiếu |
| Mẫu hiệu dụng | Số mẫu thực sự độc lập, sau khi trừ các mẫu chồng lấn hoặc tương quan |

---

## 2. Điểm chặn (Blocker)

### B1. Nguồn dữ liệu chính (vnstock) không còn dùng được như mô tả
**Vị trí:** C-04, FR-101, FR-102, FR-111, NFR-11, mục 10, R-01; features F0.01, F0.06 (`SA_VNSTOCK_API_KEY`), F1.01.

**Hiện trạng đã kiểm tra (19/12/2026):**
- PyPI đã **quarantine** (khóa, không cho tải) `vnstock` và `vnai` (phụ thuộc bắt buộc) từ 24/9/2026, chờ rà soát bảo mật. `pip install vnstock` thất bại; `https://pypi.org/simple/vnstock/` trả 404. `vnstock3` còn trên PyPI nhưng không cài được vì phụ thuộc `vnai` đã bị quarantine (issue #237 của dự án). Chưa tìm thấy lý do cụ thể được công bố.
- README chính thức: **các phiên bản trước thế hệ 6 ngừng hoạt động từ 10/11/2026**. Thế hệ 6 là **lõi Rust, mã nguồn đóng**, phát hành qua kho riêng (`pip install --extra-index-url https://vnstocks.com/api/packages "vnstock==6.0.4" "vnstock-oapi==0.1.5"`), giấy phép riêng “Personal Use”.
- Thế hệ 6 theo mô hình **BYOK** (bring your own key – tự mang khóa): người dùng *tự đăng ký tài khoản và khóa Open API tại nguồn* (công ty chứng khoán…), một số nguồn dùng Smart OTP. Dự án tự nêu: “không đóng vai trò nhà cung cấp dữ liệu”, “không cổ vũ việc khai thác giao diện truy cập công khai của website”. Bản Cộng đồng vẫn miễn phí cho cá nhân và nghiên cứu.
- Các con số rate limit cũ (20/60 request/phút) thuộc thế hệ đã ngừng, không còn giá trị.

**Tác động:**
- Cấu hình PoC mặc định (FR-102: “nguồn chính = vnstock”) và F1.01 không thực hiện được như viết.
- Có thể phải đăng ký tài khoản tại nguồn. Cần chủ dự án quyết định việc này có còn thỏa C-04 “chi phí dữ liệu = 0” không (mục 4, D1).
- Pipeline chạy không người trực trên VPS (FR-902) có thể vướng phiên đăng nhập có OTP.
- **Rủi ro chuỗi cung ứng mới:** cài một gói nhị phân mã đóng, từ kho ngoài PyPI, từng bị PyPI quarantine, lên VPS chứa dữ liệu dự án. Chưa có NFR nào kiểm soát điều này.

**Đề xuất:**
1. Mở rộng F0.01: đánh giá (a) Open API của các công ty chứng khoán (điều kiện đăng ký, chi phí, có giá gốc và sự kiện doanh nghiệp không, có chạy không cần OTP được không); (b) vnstock thế hệ 6 chỉ là **một adapter tùy chọn**, chạy trong môi trường riêng, ghim phiên bản + hash; (c) CSV tải thủ công làm nguồn chính hợp lệ cho 5 mã EOD nếu (a), (b) không đạt. Đây là go/no-go thật của dự án.
2. Viết lại FR-101/FR-102/mục 10/R-01 không gắn với tên thư viện cụ thể. Bỏ `SA_VNSTOCK_API_KEY` khỏi F0.06; tổng quát thành “khóa của nguồn”.
3. Thêm NFR chuỗi cung ứng: chỉ cài gói từ PyPI hoặc kho đã duyệt; mọi phụ thuộc ghim hash trong lockfile; gói mã đóng chạy cách ly, không có quyền đọc secret khác.
4. Adapter phải bắt cả `SystemExit` từ thư viện bên thứ ba. Theo báo cáo của một dự án bên thứ ba, bản cũ của `vnai` gọi `sys.exit()` khi chạm giới hạn, làm chết cả pipeline thay vì chỉ lỗi một mã.

### B2. Chỉ tiêu G-03 không khớp với nhãn đã chốt (k = 0,5)
**Vị trí:** G-03, M11 (bảng mẫu hiệu dụng), FR-602, F7.02.

**Bằng chứng:** Mô phỏng với `thr = 0,5 × ATR14/close × √N` (phụ lục A1) cho phân phối nhãn **≈ 52–54% SIDEWAYS, 23–24% UP, 23–24% DOWN**, cho cả h5 và h20. Kết quả ổn định khi có cụm biến động. Dữ liệu thật sẽ khác một ít; F6.01 bước 5 sẽ đo con số thật.

**Hệ quả:**
1. Theo định nghĩa trong F7.02 (“tỷ lệ đúng trên các forecast có `label ∈ {UP, DOWN}`”), một dự báo hướng *ngẫu nhiên* đúng ≈ 24%, **không phải 50%**. Mục tiêu “directional accuracy ≥ 55%” vì vậy tương đương gấp ≈ 2,3 lần tỷ lệ nền: gần như không thể đạt, và không ai đặt mục tiêu này có chủ đích.
2. Bảng công suất ở M11 dùng giả thuyết “55% so với 50%” (≈ 620 mẫu; phép tính đúng nếu giả thuyết đúng). Với định nghĩa hiện tại thì giả thuyết null sai. Ví dụ phát hiện 29% so với 24% cần ≈ 470 mẫu độc lập.
3. Baseline majority-class luôn dự báo SIDEWAYS và đạt accuracy ≈ 53%.

**Đề xuất (cần chủ dự án chốt – D2):** Chọn một trong hai cách và ghi rõ vào G-03, F7.02:
- (a) Directional accuracy = tỷ lệ **dấu lợi suất thực** khớp hướng dự báo trên các dự báo UP/DOWN. Null ≈ 50%, giữ được mục tiêu 55% và bảng M11.
- (b) Precision lớp UP/DOWN so với tỷ lệ nền của lớp đó, kèm coverage.

Dù chọn cách nào, đặt **Brier skill score so với climatology** (xem B3) và balanced accuracy làm chỉ số chính. Ghi rõ h5 là khung chính để kết luận (§18 đã gợi ý nhưng G-03 chưa nói).

### B3. Không có baseline xác suất nên “Brier tốt hơn baseline” vô nghĩa
**Vị trí:** G-03, FR-706, F7.03, F6.03, F6.08.

**Bằng chứng (phụ lục A1):** Các baseline của FR-706 đều là dự báo nhãn cứng. Brier đa lớp của chúng: majority ≈ 0,93–0,97; random ≈ 1,21; luôn UP ≈ 1,52. Dự báo **đều (1/3, 1/3, 1/3), không chứa thông tin**, có Brier = 0,667 và **vượt mọi baseline**. Baseline hợp lý là *climatology* (dự báo bằng tần suất lớp của tập train), Brier ≈ **0,60–0,62**. F6.04 có nhắc climatology nhưng F7.03 không có.

**Hệ quả phụ:**
- F6.03 ánh xạ mọi Signal quanh vector đều (1/3 + 2/3·s·c). Ensemble chưa hiệu chỉnh vì vậy có Brier gần 0,667 khi ít thông tin và **thua climatology theo cấu trúc** ở Phase 1.
- F6.08 mặc định *temperature scaling*. Phương pháp này chỉ làm phân phối nhọn hơn hoặc phẳng hơn quanh chính nó (vector đều vẫn là vector đều), **không dịch được về tỷ lệ nền 24/52/24**.

**Đề xuất:** Thêm baseline `climatology` vào FR-706/F7.03/F7.09 (baseline sống), dùng làm mốc Brier chính. F6.08: mặc định *vector/bias scaling* hoặc multinomial logistic (có tham số lệch theo lớp), giữ temperature làm phương án dự phòng khi ít mẫu. Ở Phase 1, chấp nhận và ghi rõ trong báo cáo rằng xác suất chưa hiệu chỉnh thì không so Brier với climatology một cách công bằng.

---

## 3. Phát hiện mức Cao và Trung bình

### Cao

**H1. Trọng số học (F6.04) suy biến về 0/0.**
Công thức `w_i ∝ max(0, skill_i)` với `skill = 1 − Brier_i/Brier_climatology`. Với vector của F6.03, mô phỏng cho thấy skill **âm ở gần như mọi trường hợp**, kể cả Analyzer đoán đúng hướng 45% (gần gấp đôi tỷ lệ nền 24%): skill −0,06 đến −0,17 (phụ lục A2). Hệ quả là mọi trọng số bằng 0, phép chuẩn hóa không xác định, và tiêu chí chấp nhận “Analyzer có thông tin nhận trọng số cao hơn” không kiểm được.
→ Tính skill trên xác suất **đã hiệu chỉnh riêng từng Analyzer**, hoặc dùng thước đo không phụ thuộc tỷ lệ nền (vd. log-score so với vector đều, AUC theo lớp). Bắt buộc có nhánh dự phòng “mọi skill ≤ 0 → trọng số đều”.

**H2. Ngữ nghĩa tổng hợp (F6.02/F6.03) không sinh được lớp SIDEWAYS và trộn “bỏ phiếu trắng” với “dự báo SIDEWAYS”.**
- `direction = 0` đi kèm `strength ≈ 0` (F5.02: `strength = |score| < dead_zone`) nên cho vector đều. Lớp SIDEWAYS (≈ 53% nhãn thật) gần như chỉ xuất hiện qua quy tắc bất định.
- Tiêu chí chấp nhận của F6.03 “Signal có s = 0 hoặc c = 0 → vector đều – không kéo kết quả” **sai**: (0,8; 0,1; 0,1) cộng một vector đều cho (0,567; 0,217; 0,217).
- `uncertain` → `label = SIDEWAYS` làm confusion matrix, accuracy và coverage coi việc *bỏ phiếu trắng* là *dự báo SIDEWAYS*. Nhãn cũng khác `argmax(p)`, phá tiêu chí “tổng `effective_contribution` khớp xác suất lớp được chọn”.

→ Tách `label` (argmax) khỏi cờ `abstain`/`uncertain`; mọi chỉ số tính riêng cho phần không bỏ phiếu trắng, kèm coverage. Cho Analyzer phát `probs` có khối lượng SIDEWAYS khi thị trường đi ngang. Loại Signal có `s·c ≈ 0` khỏi mẫu số, hoặc dùng `s·c` làm trọng số. Đặt mặc định `p_min`, `agreement_min`, `min_signals`, `dead_zone` (xem M3).

**H3. Cache của F1.01 chặn retry và chặn phát hiện sửa dữ liệu.**
F1.01 bước 1 và tiêu chí chấp nhận (“gọi 2 lần cùng khoảng ngày → lần 2 không phát sinh request”) mâu thuẫn với F1.03 (lùi L = 5 phiên để bắt dữ liệu sửa muộn), F11.02 (so lại K phiên) và F9.02 (thử lại khi dữ liệu chưa sẵn sàng).
Kịch bản lỗi: 17:30 gọi `[D−5, D]` nhưng nguồn chưa có D → raw được lưu. 18:00 retry → trúng cache → không bao giờ thấy D → 22:00 đánh dấu `failed`. Sửa đổi quá khứ cũng không bao giờ được phát hiện.
→ Chỉ cache khoảng ngày **đã đóng** (cũ hơn `D − L` và sau giờ chốt). Khoảng gần đây luôn gọi lại, hoặc có TTL. Thêm cờ `--refresh`. Sửa lại tiêu chí chấp nhận của F1.01.

**H4. Điều kiện để một dự báo được tính vào forward test chưa chặt.**
- Cờ `backfilled` chỉ do `sa rerun` (F9.03) đặt. `sa run daily --date <ngày cũ>` hoặc chạy tay muộn **không bị đánh dấu**, nên làm bẩn mẫu OOS.
- Ngược lại, chạy bù cho ngày D vào 07:00 sáng D+1 (VPS sự cố tối qua) vẫn là OOS hợp lệ nhưng bị loại. Như vậy mất mẫu không cần thiết, làm R-16 nặng thêm.
- Chạy lại cùng ngày tạo nhiều Forecast cho cùng `(symbol, as_of, horizon, spec, role)`. F7.09 chấm “mọi forecast chưa có outcome” nên **đếm trùng**. Quy tắc “mới nhất theo `created_at`” cho phép một lần chạy muộn (vd. sau khi vừa duyệt trạng thái học mới) thay thế bản gốc.

→ Suy ra `live_eligible` từ dữ liệu, không từ lệnh: `created_at` < giờ mở cửa phiên kế tiếp (09:00 ICT) **và** dữ liệu đầu vào ≤ D. Mỗi khóa chỉ chấm **bản hợp lệ đầu tiên**; các bản khác lưu nhưng không vào thống kê.

**H5. `model_spec_version` không thay đổi khi code thay đổi.**
FR-1108 và F0.03 chỉ băm cấu hình. Sửa lỗi hoặc đổi logic một Analyzer, đổi phương pháp điều chỉnh giá, đổi nguồn dữ liệu chính, hay đổi tham số `learning` đều làm dự báo thay đổi mà version giữ nguyên. Thống kê live (G-07) bị gộp qua các hành vi khác nhau.
→ Đưa `analyzer_id@version`, version aggregator và hàm nhãn, phương pháp điều chỉnh, nguồn chính vào phần băm. Thêm **golden test**: đầu ra của Analyzer trên fixture thay đổi mà `version` không tăng thì test thất bại.

**H6. Ngưỡng PSI mặc định sẽ báo động giả gần như mỗi ngày và khóa hệ thống trong safe mode.**
Mô phỏng (phụ lục A3), cửa sổ 60 phiên theo `monitoring.psi`:

| Đặc trưng | PSI trung vị | P(PSI > 0,10 = warn) | P(PSI > 0,25 = alert) |
|---|---|---|---|
| Độc lập (i.i.d.) | 0,15 | 80% | 17% |
| Tự tương quan φ = 0,8 (kiểu RSI) | 0,36 | 96% | 70% |
| Tự tương quan φ = 0,93 | 1,05 | 100% | 93% |

Không có dịch chuyển phân phối nào mà `alert` vẫn xuất hiện phần lớn số ngày. Safe mode chỉ thoát bằng tay (FR-1106) nên hệ thống sẽ nằm trong safe mode liên tục. Với cảnh báo chỉ trên dashboard (R-16), người xem cũng quen dần và bỏ qua cảnh báo thật.
→ Hiệu chỉnh ngưỡng bằng phân phối null mô phỏng hoặc bootstrap trên dữ liệu phát triển (có tính tự tương quan). Dùng cửa sổ dài hơn hoặc gộp mã. Yêu cầu vượt ngưỡng kéo dài nhiều phiên. **Không** để PSI một mình kích hoạt safe mode.

**H7. Thiết kế điều chỉnh giá point-in-time còn lỗ hổng.**
1. `adjusted_bars` khóa `(symbol, date)` chỉ lưu được *một* chuỗi điều chỉnh. FR-303 lại cần mức giá tuyệt đối tại `as_of`, chỉ dùng sự kiện có `ex_date ≤ as_of`. F3.03 đã nêu quy định này, nhưng lưu trữ, backtest và test chưa thực thi nó: F7.01 bước 1 (“chuẩn bị dữ liệu một lần”) sẽ dùng chuỗi đã điều chỉnh bằng sự kiện tương lai, làm `key_levels` bị rò rỉ thông tin. **Test truncation không bắt được lỗi này**, vì cả hai phía tính trên cùng chuỗi đã điều chỉnh.
   → Tính hệ số trong `AnalysisContext` từ giá gốc + bảng sự kiện ≤ `as_of`. Thêm test: “thêm một sự kiện doanh nghiệp sau `t` không làm đổi Signal hay `key_levels` tại `t`”.
2. `adj_volume = volume / adj_factor` dùng hệ số gộp cả cổ tức tiền, nên sai. Cần hệ số riêng cho thay đổi số lượng cổ phiếu.
3. Nhiều sự kiện cùng `ex_date`: nhân các hệ số chỉ đúng khi không có phát hành quyền mua. Ví dụ thưởng 20% + quyền 50% giá 10.000 với P = 40.000: hệ số đúng 0,662, tích hai hệ số 0,625, **lệch 5,6%**. Ngoài ra khóa `(symbol, ex_date, type)` trùng khi có 2 đợt cổ tức tiền cùng ngày.
4. Thiếu một cổ tức tiền nhỏ (< 7%) không bị `Q_PRICE_JUMP` phát hiện, trong khi ngưỡng nhãn h5 chỉ khoảng 2%. Nhãn bị sai âm thầm.
   → Biến việc đối chiếu với giá điều chỉnh của nguồn khác (F3.03 bước 5, hoặc cột giá điều chỉnh của file CSV) thành **bắt buộc**.

**H8. Công suất thống kê của backtest và holdout quá thấp để kết luận G-03.**
Holdout 1–2 năm, h5: ≈ 50 mẫu hiệu dụng/mã/năm × 2–5 mã độc lập ≈ **100–500 mẫu**; h20: **25–120**, trước khi trừ coverage. Lợi thế ở mức thực tế (vài điểm %) gần như chắc chắn ra kết quả “không kết luận được”. Mục 12.3 còn cho dùng holdout “ở cuối **mỗi** phase”, nên lần dùng ở cuối Phase 2 không còn sạch.
→ Đăng ký trước quy tắc quyết định của Phase 1, có cả nhánh “không kết luận được”. Tính công suất ngay trong F7. Chia holdout (vd. 2025 cho Phase 1, 2026 cho Phase 2), hoặc chỉ dùng một lần (D3).

**H9. Phase 2 quá lớn, và đồng hồ forward test khởi động muộn.**
Phase 2 có 26 tính năng (dashboard, API, vòng tái học, triển khai, 3 Analyzer…). Forward test là tài nguyên khan hiếm nhất (M11) nhưng chỉ bắt đầu khi F9.01 chạy. Cổng Phase 1→2 không có điều kiện go/no-go về chất lượng mô hình. Danh sách cổng ở features §2 cũng **thiếu điều kiện (f)** so với requirements 12.1.
→ Cuối Phase 1 chạy “F9.01-lite”: cron lưu Forecast bất biến hằng ngày (F2.03 đã có từ Phase 1), để mẫu live tích lũy sớm. Tách Phase 2 thành **2a** (pipeline, lập lịch, chấm điểm, triển khai, dashboard sức khỏe tối thiểu) và **2b** (Analyzer mới, tái học, hiệu chỉnh xác suất). Bổ sung (f) vào features §2.

### Trung bình

| ID | Vấn đề | Đề xuất |
|---|---|---|
| M1 | Purge/embargo không thống nhất: F6.04 dùng `as_of + N ≤ T`; F6.08/F7.01/F11.03 dùng `≤ T − embargo` (embargo = 20 → h20 mất 40 phiên). F11.03 lại yêu cầu backtest và vận hành cho **cùng hash**. | Một hàm duy nhất `labels_known_at(T)` dùng chung; với cửa sổ mở rộng dự báo về phía trước, purge là đủ. |
| M2 | Mô hình dữ liệu lệch nhau: §8 `LearnedState.status` thiếu `pending`, `superseded` (FR-1107, F11.03) và thông tin người duyệt; `ForecastOutcome` khóa `forecast_id` xung đột với `supersedes` (F7.09-8); `Forecast` thiếu giải thích vi/en (F6.05 yêu cầu lưu) và `metadata`/regime (F6.07); `Signal` thiếu `probs`; F2.01 thiếu bảng `experiments`, `holdout_usage` (đều Phase 1), `raw_files`, `signal_outcomes`, `baseline_outcomes`, `aggregator_weights`, `learned_states`, `monitor_events`, `scorecard_snapshots`; port `MarketDataSource` (§9) thiếu hàm lấy chỉ số mà F1.04 dùng; id trong YAML mẫu (`trend_ma_macd`) khác features (`trend`). | Đồng bộ §8, §9 và F2.01 trước khi viết migration đầu tiên. Forecast bất biến nên sai schema rất tốn sửa. |
| M3 | Nhiều ngưỡng quyết định chưa có giá trị mặc định: `p_min`, `agreement_min`, `min_signals`, `dead_zone`, `max_mismatch_rate` (dùng cho **cổng Phase 1 (a)**), `min_history_sessions`, `quality_gate`, dung sai `Q_PRICE_JUMP`. Đặt sau khi xem dữ liệu là tinh chỉnh không kiểm soát. | Ghi giá trị vào `config/default.yaml` và đăng ký trong sổ thí nghiệm **trước** backtest đầu tiên. |
| M4 | F7.04 (Phase 1) yêu cầu kết luận “vượt / không vượt baseline với ý nghĩa thống kê”, nhưng F7.06 (kiểm định) thuộc Phase 2. | Đưa kiểm định block bootstrap tối thiểu vào Phase 1, hoặc đổi câu chữ báo cáo Phase 1 thành “khoảng tin cậy”. |
| M5 | Ưu tiên và phụ thuộc lệch: F1.06 (FR-110) là **S** nhưng bắt buộc ở cổng Phase 1 (a); F1.03 phụ thuộc F3.01 nhưng bảng §1 không ghi và lát 1.2 xếp F3.01 sau F1.03; F0.05 (ghi `pipeline_runs`) và F0.03 (ghi `config_versions`) ở lát 1.1 nhưng cần F2.01 của lát 1.2; F11.03 (phần Phase 2) liệt kê phụ thuộc F5.08 (Phase 3). | Nâng F1.06 lên M; sửa thứ tự lát; ghi rõ phụ thuộc theo phần. |
| M6 | F7.08 đưa `k ∈ {0,3; 0,5; 0,8}` vào lưới tham số: so mô hình trên các *định nghĩa nhãn khác nhau* nên chỉ số không so được, và mâu thuẫn với việc đã chốt k. | Bỏ `k` khỏi lưới; thí nghiệm định nghĩa nhãn đi riêng qua F11.05. |
| M7 | G-01 “≥ 99% trong 30 ngày”: 30 ngày ≈ 21 phiên nên chỉ một lỗi đã còn 95%, tức thực chất là 100%. Không rõ lần chạy thành công sau retry có được tính không. Cổng Phase 2 (e)/(f): h20 cần ≥ 20 phiên mới có outcome và `refit_every` = 20, nên cổng thực tế ≥ 21 phiên chứ không phải 14. | Định nghĩa đơn vị (phiên), cách tính retry; sửa số phiên của cổng. |
| M8 | Rào chắn đếm theo **cặp chồng lấn**: `min_samples` 250 (learning) và 500 (calibration). Với h20 và 5 mã tương quan, 250 cặp ≈ 50 phiên ≈ 2–3 mẫu độc lập. Kiểm tra non-inferiority trên W = 60 phiên với biên 0,005 nhỏ hơn nhiễu, nên kết quả gần như tung đồng xu. | Biểu diễn ngưỡng bằng số mẫu hiệu dụng; nới biên theo độ lệch chuẩn bootstrap. |
| M9 | Chạy `incremental` trong phiên (trước giờ đóng cửa) sẽ lưu và cache **nến chưa chốt** của ngày D. | Không bao giờ ingest ngày D trước `market_rules` giờ chốt; ghi `data_cutoff` vào `PipelineRun`. |
| M10 | Quy trình chọn mã pilot **không tái lập được** vì tài liệu không ghi danh sách 30 mã. Review đã dựng lại được (phụ lục A4): danh sách VN30 xếp alphabet *có hiệu lực đến 30/1/2026* cho đúng 5 mã. Rổ đã đổi 2 lần sau đó (2/2026: −BCM +VPL; 3/8/2026: −PLX −TPB +MCH +TCX). Không mã pilot nào bị loại, nên theo quy tắc 12.2 **giữ nguyên 5 mã**. Quy tắc “bốc lại đúng vị trí đó” mơ hồ: chạy lại `random.sample` trên danh sách mới đổi cả 5 vị trí và có thể trùng mã. | Ghi danh sách 30 mã đã dùng vào 12.2; ghi nhận danh sách đó đã cũ. Quy tắc thay thế: bốc 1 mã từ các mã *chưa được chọn* của rổ hiện hành, cùng seed. F0.01 vẫn xác nhận lại rổ hiện hành từ HOSE. |

---

## 4. Quyết định cần chủ dự án chốt

| # | Câu hỏi | Liên quan | Gợi ý |
|---|---|---|---|
| D1 | Nguồn dữ liệu sau khi vnstock đổi mô hình: đăng ký tài khoản miễn phí tại công ty chứng khoán để lấy khóa Open API có còn tính là “miễn phí” theo C-04 không? Có chấp nhận cài gói mã đóng từ kho ngoài PyPI lên VPS không? | B1 | Chấp nhận tài khoản miễn phí; không cài gói mã đóng lên VPS nếu có API trực tiếp. Quyết định cuối sau spike F0.01 |
| D2 | Định nghĩa lại directional accuracy trong G-03 (dấu lợi suất hay precision so với tỷ lệ nền), và lấy Brier skill so với climatology làm chỉ số chính? | B2, B3 | Cách (a) dấu lợi suất; h5 là khung chính |
| D3 | Chính sách holdout: chia theo phase hay chỉ dùng một lần? | H8 | Chia: 2025 cho Phase 1, 2026 cho Phase 2 |
| D4 | Tách Phase 2 thành 2a/2b và chạy lưu dự báo hằng ngày ngay từ cuối Phase 1? | H9 | Đồng ý |

---

## 5. Công cụ & quy trình (mức Thấp)

| ID | Vấn đề | Đề xuất |
|---|---|---|
| L1 | Máy phát triển là Windows: không có `make`, không có Docker; Python mặc định 3.15. Tài liệu ghi “3.11+” và dùng `make check`. | Ghim Python 3.12 hoặc 3.13 bằng `.python-version` + `uv`; dùng trình chạy tác vụ đa nền tảng (`uv run` + script Python, hoặc `nox`) thay `make`. Thêm CI chạy trên Linux vì VPS là Linux. |
| L2 | `pandas-ta` gốc gần như ngừng phát triển (bản cuối 0.4.71b0, 9/2025, chỉ hỗ trợ Python ≥ 3.12). `pandas-ta-classic` đang hoạt động (0.9.0, 10/2026). `TA-Lib` đã có wheel dựng sẵn (0.8.4) cho Python 3.10–3.15. | Tự viết các chỉ báo (đều đơn giản), dùng TA-Lib làm **oracle trong test** (dev dependency) cho tiêu chí “sai số ≤ 1e-6” của F4.02–F4.05. Bớt một phụ thuộc runtime rủi ro. |
| L3 | Spec Kit đã cài (`.specify/`, `test_first: true`) nhưng `constitution.md` vẫn là template rỗng; features.md chưa ở dạng spec của Spec Kit. | Điền constitution với các nguyên tắc không thương lượng: point-in-time, dự báo bất biến, không hard-code quy tắc thị trường, test-first, disclaimer bắt buộc. Sau đó chạy `speckit-specify` theo từng lát của Phase 1. |
| L4 | Requirements v0.5 và features v0.4 chưa commit; `CLAUDE.md`, `.claude/`, `.specify/`, `.autoflow/` chưa track. | Commit làm mốc trước khi sửa theo review này. |

---

## 6. Thứ tự đề xuất

1. Commit tài liệu hiện tại (L4).
2. Chủ dự án chốt D1–D4.
3. Ra requirements v0.6 và features v0.5 xử lý B1–B3, H1–H9, M1–M10.
4. Song song: chạy **F0.01 đã mở rộng** (B1) và **F0.02** (với L1–L3).
5. Chỉ bắt đầu các lát 1.2–1.5 khi F0.01 kết luận **go** và các điểm chặn đã đóng.

---

## Phụ lục A – Mô phỏng (Python thuần, seed cố định)

**A1. Phân phối nhãn và Brier của baseline.** 12 chuỗi × 2.500 phiên giả lập, độ biến động ngày 1,8%, có gap mở cửa (25% phương sai), nến trong ngày gồm 48 bước để có high/low. Biến thể có cụm biến động: log-σ theo AR(1), φ = 0,97. ATR14 kiểu Wilder; `thr = 0,5·ATR14/close·√N`.

| Mô hình | Khung | UP | SIDEWAYS | DOWN | Brier climatology | Brier majority (cứng) | Brier random (cứng) | Brier luôn UP |
|---|---|---|---|---|---|---|---|---|
| GBM | h5 | 0,242 | 0,517 | 0,241 | 0,616 | 0,965 | 1,232 | 1,516 |
| GBM | h20 | 0,237 | 0,526 | 0,237 | 0,611 | 0,949 | 1,222 | 1,525 |
| Cụm biến động | h5 | 0,234 | 0,537 | 0,228 | 0,604 | 0,925 | 1,208 | 1,532 |
| Cụm biến động | h20 | 0,240 | 0,531 | 0,229 | 0,608 | 0,939 | 1,216 | 1,519 |

Dự báo đều (1/3, 1/3, 1/3) có Brier = 0,667.

**A2. Brier skill của một Analyzer theo F6.03, so với climatology (24/52/24).** Analyzer luôn phát một hướng, đúng với xác suất *hit*; vector `q[dir] = 1/3 + 2/3·s·c`.

| hit | s·c = 0,10 | s·c = 0,25 | s·c = 0,50 |
|---|---|---|---|
| 0,24 (ngẫu nhiên) | −0,126 | −0,229 | −0,508 |
| 0,35 | −0,090 | −0,139 | −0,329 |
| 0,45 | −0,058 | −0,058 | −0,166 |
| 0,55 | −0,025 | +0,023 | −0,004 |

**A3. PSI khi không có dịch chuyển phân phối.** 10 bin theo phân vị của mẫu tham chiếu 2.000 điểm; mẫu so sánh 60 hoặc 300 điểm; 300 lần lặp. Với n = 300, i.i.d.: P(> 0,10) = 0%; φ = 0,8: 27%; φ = 0,93: 72%. Kết quả n = 60 ở bảng H6.

**A4. Tái lập bốc thăm pilot.** `random.Random(20261219).sample(L, 5)` với `L` = ACB, BCM, BID, CTG, DGC, FPT, GAS, GVR, HDB, HPG, LPB, MBB, MSN, MWG, PLX, SAB, SHB, SSB, SSI, STB, TCB, TPB, VCB, VHM, VIB, VIC, VJC, VNM, VPB, VRE (xếp alphabet) → `['SSI', 'MBB', 'VNM', 'STB', 'VCB']`, đúng 5 mã của 12.2. `random.sample(range(30), 5)` cho cùng vị trí [18, 11, 27, 19, 22].

**A5. Cỡ mẫu (một phía, α = 5%, power 80%).** 55% so với 50%: 616 mẫu (khớp M11). 29% so với 24%: 470 mẫu.

## Phụ lục B – Nguồn bên ngoài đã kiểm tra (19/12/2026)

- PyPI: `https://pypi.org/simple/vnstock/` → 404; `https://pypi.org/pypi/vnai/json` → 404; [trang dự án vnstock trên PyPI](https://pypi.org/project/vnstock/) (thông báo quarantine 24/9/2026).
- [thinh-vu/vnstock – README](https://github.com/thinh-vu/vnstock) (thế hệ 6, ngừng bản cũ từ 10/11/2026, BYOK, giấy phép) · [issue #237](https://github.com/thinh-vu/vnstock/issues/237) (vnai bị quarantine; phản hồi của chủ dự án về việc không dùng PyPI nữa).
- [vnstocks.com/the-he-6](https://vnstocks.com/the-he-6) · [vnstocks.com/download](https://vnstocks.com/download) (lệnh cài qua kho riêng; bản Cộng đồng miễn phí cho cá nhân) · [vnstock-hq/vnstock-open-api](https://github.com/vnstock-hq/vnstock-open-api) (BYOK, Smart OTP, giấy phép “Personal Use”).
- Rổ VN30: [Người Quan Sát – kỳ quý III/2026](https://nguoiquansat.vn/hose-cong-bo-danh-muc-vn30-quy-iii-tcx-va-mch-duoc-them-moi-mot-ma-ngan-hang-bi-loai-304176.html) · [Tạp chí Kinh tế Tài chính – kỳ 7/2026](https://tapchikinhtetaichinh.vn/hose-cong-bo-danh-muc-vn30-ky-thang-7-2026-bo-sung-mch-va-tcx-161885.html) · [VnEconomy – VPL vào VN30](https://vneconomy.vn/co-phieu-vpl-chinh-thuc-lot-vn30-cac-etf-se-mua-vao-bao-nhieu.htm) · [VietnamFinance – BCM bị loại](https://vietnamfinance.vn/vn30-co-cau-danh-muc-bcm-bi-loai-ho-nha-vin-them-mot-suat-d139176.html).
- Thư viện (PyPI JSON API): `pandas-ta` 0.4.71b0 (9/2025, Python ≥ 3.12); `pandas-ta-classic` 0.9.0 (10/2026, Python ≥ 3.11); `TA-Lib` 0.8.4 (12/2026, wheel cp310–cp315); `lightgbm` 4.7.0; `arch` 9.0.0.
