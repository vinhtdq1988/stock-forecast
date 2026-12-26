# PHÂN RÃ TÍNH NĂNG (FEATURE BREAKDOWN)
## Hệ thống phân tích & dự báo xu thế cổ phiếu – `stock-analysis`

| Mục | Nội dung |
|---|---|
| Tài liệu nguồn | [requirements.md](requirements.md) v0.8; riêng F7.07 và F8.06 theo v0.11 |
| Phiên bản | 0.10 |
| Ngày | 2026-12-26 |
| Mục đích | Chuyển các yêu cầu (FR/NFR) thành **tính năng phát triển được**, mỗi tính năng có: input, output, hành động xử lý, tiêu chí chấp nhận, phụ thuộc |

### Lịch sử thay đổi
| Phiên bản | Thay đổi |
|---|---|
| 0.1 | Bản phân rã đầu tiên theo requirements v0.2. |
| 0.2 | Theo requirements v0.3: thêm Epic **E11 – Vòng lặp tự đánh giá & cải tiến** (F11.01–F11.06) và F6.08; viết lại F7.09 và chuyển về Phase 2; version kép ở F0.03, F0.07, F2.03; bổ sung bước pipeline, lệnh CLI, mục báo cáo; cập nhật ma trận truy vết và mục 5. Bản cũ: `archive/features-v0.1.md`. |
| 0.3 | Áp dụng trả lời câu 4–11 (requirements v0.4): dashboard thành kênh chính ở Phase 2 (F8.05, F8.03); thông báo đẩy thành tùy chọn (F8.04); thêm F8.06 cổng phát hành; triển khai qua SSH bằng biến môi trường (F10.01, F0.06); song ngữ (F6.05, F8.02); F7.07 dời sang Phase 4; trạng thái học chờ duyệt (F11.03, E11). Bản trước: `archive/features-v0.2.md`. |
| 0.4 | Áp dụng trả lời câu 2 và câu 12 (requirements v0.5): chốt h5 + h20, ngưỡng ATR k = 0,5 (F6.01, F5.10); cảnh báo chỉ trên dashboard, thông báo đẩy mặc định tắt (F8.04, F10.03, E11); banner dashboard liệt kê phiên bị lỡ (F8.05). Bản trước: `archive/features-v0.3.md`. |
| 0.5 | Theo requirements v0.6: Phase 1 chỉ dùng file CafeF (F0.01, F1.02–F1.05), F1.01 và F1.06 dời sang Phase 2; chạy tự động và dự báo thật từ Phase 1 (F9.01, F9.02, F10.03, F2.03, F7.09); cách tính “đúng hướng” (F7.02); cửa sổ kiểm tra 6 tháng (F7.01); quy tắc quyết định theo h5 (mục 2, F7.04); baseline `climatology` (F7.03); tách `uncertain` khỏi `SIDEWAYS` (F6.02); điều chỉnh khối lượng (F3.03); phiên bản mô hình theo logic (F0.03); tính gộp nhiều sự kiện cùng ngày và quy đổi ngược phiên thiếu ở file giá gốc (F3.02, F3.03, F6.01); Signal không mang thông tin không làm loãng kết quả (F6.03). Bản trước: `archive/features-v0.4.md`. |
| 0.6 | Theo requirements v0.7: thiếu thông tin sự kiện không chặn, dùng hệ số suy ra từ CafeF (F1.05, F3.02, F3.03, F7.04); mặc định tự tải file CafeF (F0.01, F1.02); lịch nghỉ theo Nhà nước (F3.01). Bản trước: `archive/features-v0.5.md`. |
| 0.7 | Theo plan của `specs/001-trend-forecast-poc`, chủ dự án duyệt ngày 2026-12-19: cường độ của nhận định đi ngang (F5.02); `min_train_sessions` từ 500 thành 400 (F7.01); giờ chạy từ 17:30 thành 21:45 (F9.02); thêm lệnh `sa run auto`, `sa schedule`, `sa experiment edit` (F8.01); cách đếm `min_signals` và cách tính `confidence` khi bất định (F6.02, F7.02). Bản trước: `archive/features-v0.6.md`. |
| 0.8 | Sửa theo kết quả `/speckit-analyze` của spec 001: công thức cường độ và độ tin cậy của ba phương pháp (F5.02–F5.04); ngày nghỉ vẫn chạy bù phiên chưa xong (F9.02); nạp sự kiện trước khi kiểm tra chất lượng (F9.01); chỉ phân tích dữ liệu đã qua `quality` và `adjust` (F3.02); lệnh chạy lại không mở cửa sổ khóa (F7.04); thêm `--data-region` (F8.01, F11.05). Bản trước: `archive/features-v0.7.md`. |
| 0.9 | Sửa theo lần `/speckit-analyze` thứ hai của spec 001. **Bỏ khỏi Phase 1:** file `.parquet` và dấu hàng nghìn (F1.02), điểm chất lượng theo mã (dời sang F3.04), trợ giúp tiếng Anh (F8.01), cột “người chạy” (F7.01). **Sửa chỗ lệch:** bố cục kho thô và file trùng nội dung (F2.02); quy đổi phiên thiếu trước khi kiểm tra chất lượng (F3.02, F3.03, F9.01); bỏ qua mã khi sự kiện vừa đổi (F3.02); nơi ghi báo cáo (F3.02, F3.03); cấu hình mẫu, chuỗi giá tính nhãn và phạm vi khi mở cửa sổ khóa (F7.01); khi nào nêu bước tiếp theo (F7.04); bảng lệnh (F8.01); trạng thái `waiting` và định nghĩa phiên đã xong (F9.01, F9.02); hai số biến thể (F11.05). Bản trước: `archive/features-v0.8.md`. |
| 0.10 | Viết lại F7.07 theo requirements v0.11 và [brief của spec 004](../specs/004-vn30-scaleup-release/brief.md): làm trước khi Phase 3 nghiệm thu, luật giao dịch theo ngày hiệu lực, quản trị rủi ro tối thiểu, quy tắc quyết định, không dùng điểm tin cậy chưa hiệu chỉnh. Mốc `vn30_hold` được dùng quỹ `E1VFVN30` khi thiếu chỉ số (F7.03). Cổng phát hành cần ít nhất 250 phiên dự báo thật và xác suất đã hiệu chỉnh (F8.06). Bản trước: `archive/features-v0.9.md`. |

---

## 0. Cách đọc tài liệu

### 0.1 Quy ước
- **ID tính năng**: `F<epic>.<số>` – ví dụ `F1.03` là tính năng thứ 3 của Epic 1 (Thu thập dữ liệu).
- **Truy vết**: mã yêu cầu gốc trong `requirements.md` (FR-xxx, NFR-xx, G-xx, C-xx, mục x).
- **Ưu tiên / Phase**: kế thừa từ yêu cầu gốc (MoSCoW: M/S/C; Phase 1–4). Nếu một tính năng gộp nhiều FR khác phase, phần thuộc phase sau được ghi rõ.
- **Tiêu chí chấp nhận (AC)**: mỗi dòng phải kiểm chứng được bằng test tự động hoặc thao tác kiểm tra cụ thể.

### 0.2 Mẫu mô tả mỗi tính năng
| Trường | Ý nghĩa |
|---|---|
| Mục tiêu | Tính năng giải quyết việc gì |
| Input | Dữ liệu / cấu hình / tham số đầu vào |
| Hành động | Các bước xử lý chính, theo thứ tự |
| Output | Dữ liệu ghi ra, giá trị trả về, file, log |
| Tiêu chí chấp nhận | Điều kiện để coi là “xong” |
| Ghi chú | Edge case, rủi ro, quyết định thiết kế |

### 0.3 Definition of Done chung (áp dụng cho MỌI tính năng)
- [ ] Code qua `ruff` (lint + format), `mypy` (strict cho package lõi), `pytest` xanh.
- [ ] Có unit test cho logic mới; coverage lõi không giảm dưới 80% (NFR-06).
- [ ] Port/lớp công khai có docstring (NFR-10).
- [ ] Không có secret trong code/log (FR-1005).
- [ ] Mọi tham số nghiệp vụ nằm trong cấu hình, không hard-code (mục 5.1-6, C-05).
- [ ] Log có cấu trúc với `run_id`, `step`, `symbol` (khi áp dụng) (FR-1003).
- [ ] Cập nhật tài liệu liên quan (README / hướng dẫn plugin / CHANGELOG).

### 0.4 Quyết định & giả định cho các điểm mở (mục 13.2)
Mọi câu hỏi 13.2 đã chốt (v0.5). Các tính năng dùng **giá trị mặc định cấu hình được** sau; thay đổi chỉ cần sửa YAML. Giả định còn lại duy nhất là hệ điều hành VPS (câu 7), được kiểm tra tự động khi triển khai. Các quyết định bổ sung cho Phase 1 nằm ở `requirements.md` mục 19.

| Câu hỏi 13.2 | Quyết định (v0.4–v0.5) hoặc giả định tạm |
|---|---|
| (2) Khung & ngưỡng nhãn | **Đã chốt (v0.5):** hai khung `h5` (5 phiên) và `h20` (20 phiên); ngưỡng theo ATR: `thr = k × ATR14/close × √N`, `k = 0.5` (xem F6.01). Không dùng h60 trong PoC |
| (4) Mục đích đầu ra | **Đã chốt:** giai đoạn đầu dùng cá nhân; mục tiêu cuối cùng là phát hành, qua cổng F8.06. Disclaimer song ngữ ở mọi đầu ra |
| (5) Kênh nhận | **Đã chốt:** dashboard (F8.05 – Phase 2 tối thiểu, Phase 3 đầy đủ). Báo cáo file vẫn được sinh để lưu trữ; Telegram/Email là tùy chọn (F8.04) |
| (6) Ngôn ngữ | **Đã chốt:** song ngữ Việt – Anh; mặc định hiển thị tiếng Việt, chuyển được (F6.05, F8.02, F8.05) |
| (7) Hạ tầng | **Đã chốt:** SSH cổng 22, thông tin từ `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` (F10.01). **Giả định:** Ubuntu LTS + Docker, kiểm tra tự động ở lần triển khai đầu |
| (8) Công nghệ | **Đã chốt:** Python 3.11+, theo bảng mục 10 |
| (9) Mô phỏng giao dịch | **Đã chốt:** giai đoạn đầu chỉ đánh giá độ chính xác; F7.07 dời sang Phase 4 |
| (10) Tự áp dụng trạng thái học | **Đã chốt:** chờ duyệt (`learning.auto_apply: false`, F11.03). Tái học mỗi 20 phiên |
| (11) Shadow & promotion | **Đã chốt – giá trị mặc định, cấu hình được:** tối đa 3 challenger; shadow tối thiểu 60 phiên; người duyệt là chủ hệ thống (F11.04) |
| (12) Cảnh báo chất lượng mô hình | **Đã chốt (v0.5):** chỉ hiển thị trên dashboard, ngưỡng mặc định trong `monitoring` (F11.02). Không bật thông báo đẩy: `alerting.push.enabled: false` (F8.04). Rủi ro phát hiện muộn (R-16) giảm bằng banner liệt kê phiên bị lỡ (F8.05) |

---

## 1. Bản đồ tính năng tổng quan

| ID | Tính năng | Truy vết chính | Ưu tiên | Phase | Phụ thuộc |
|---|---|---|---|---|---|
| **E0 – Nền tảng** |||||
| F0.01 | Spike khả thi nguồn dữ liệu miễn phí | A-01, A-02, mục 10, 12.2 | M | 1 (đầu tiên) | – |
| F0.02 | Khung dự án & công cụ chất lượng mã | NFR-04, NFR-06, NFR-10 | M | 1 | – |
| F0.03 | Cấu hình có schema & phiên bản | FR-1001, FR-609, FR-1108, C-05 | M | 1 | F0.02 |
| F0.04 | Plugin registry | FR-1002, FR-408, G-04 | M | 1 | F0.03 |
| F0.05 | Logging có cấu trúc & run context | FR-1003, NFR-09 | M | 1 | F0.02 |
| F0.06 | Quản lý bí mật | FR-1005, NFR-07 | M | 1 | F0.03 |
| F0.07 | Mô hình dữ liệu chuẩn & các port | mục 8, mục 9, FR-1108 | M | 1 | F0.02 |
| **E1 – Thu thập dữ liệu (M1)** |||||
| F1.01 | Adapter nguồn API miễn phí | FR-101, FR-102, FR-108, FR-111, NFR-11 | M | 2 | F0.07, F2.02 |
| F1.02 | Adapter nguồn file (CafeF) và tải tự động | FR-101, FR-102, FR-108, FR-111, NFR-11 | M | 1 | F0.07, F2.02 |
| F1.03 | Điều phối ingest: backfill, gia tăng, fallback | FR-102, FR-103, FR-108 | M | 1, 2 (fallback) | F1.02, F2.01, F3.01; F1.01 (fallback) |
| F1.04 | Chỉ số & thành phần VN30 | FR-104 | S | 1 | F1.02 |
| F1.05 | Sự kiện doanh nghiệp (thủ công + API) | FR-105 | M | 1 (thủ công), 2 (API) | F0.07; F1.01 (API) |
| F1.06 | Đối chiếu chéo giữa các nguồn | FR-110 | S | 2 | F1.01, F1.03 |
| F1.07 | Dữ liệu bổ sung (khối ngoại, tự doanh, cơ bản) | FR-106, FR-107 | C | 3 | F1.03 |
| **E2 – Lưu trữ (M2)** |||||
| F2.01 | Repository & schema CSDL có migration | FR-201, FR-202, FR-203, NFR-03 | M | 1 | F0.07 |
| F2.02 | Kho dữ liệu thô (raw store) | FR-109, FR-111 | M | 1 | F0.03 |
| F2.03 | Lưu dự báo bất biến kèm phiên bản | FR-205, FR-609, FR-904, FR-1108 | M | 1 | F2.01, F3.01 |
| **E3 – Chất lượng & tiền xử lý dữ liệu (M3)** |||||
| F3.01 | Lịch giao dịch VN | FR-304, C-05 | M | 1 | F0.03 |
| F3.02 | Kiểm tra chất lượng dữ liệu | FR-301, FR-302, FR-305 | M | 1 | F3.01, F2.01 |
| F3.03 | Điều chỉnh giá theo sự kiện doanh nghiệp | FR-303, R-03, R-04 | M | 1 | F1.05, F3.02 |
| F3.04 | Cổng chất lượng chặn phân tích | FR-306 | S | 2 | F3.02 |
| **E4 – Indicator Engine (M4)** |||||
| F4.01 | Lõi Indicator Engine (registry, lookback, cache) | FR-401, FR-407, FR-408 | M | 1 | F0.04 |
| F4.02 | Bộ chỉ báo xu hướng | FR-402 | M | 1 | F4.01 |
| F4.03 | Bộ chỉ báo động lượng | FR-403 | M | 1 | F4.01 |
| F4.04 | Bộ chỉ báo biến động | FR-404 | M | 1 | F4.01 |
| F4.05 | Bộ chỉ báo khối lượng | FR-405 | M | 1 | F4.01 |
| F4.06 | Đặc trưng thống kê | FR-406 | S | 2 | F4.01, F1.04 |
| **E5 – Analyzer (M5)** |||||
| F5.01 | Khung Analyzer & test chống look-ahead | FR-501…504, NFR-06 | M | 1 | F4.01, F0.04 |
| F5.02 | Analyzer xu hướng | FR-510 | M | 1 | F5.01, F4.02 |
| F5.03 | Analyzer động lượng / oscillator | FR-511 | M | 1 | F5.01, F4.03 |
| F5.04 | Analyzer biến động & breakout | FR-512 | M | 1 | F5.01, F4.04 |
| F5.05 | Analyzer giá–khối lượng (Wyckoff-lite) | FR-513 | S | 2 | F5.01, F4.05 |
| F5.06 | Analyzer mô hình nến & mô hình giá | FR-514 | C | 2 | F5.01 |
| F5.07 | Analyzer thống kê / định lượng | FR-515 | S | 2 | F5.01, F4.06 |
| F5.08 | Analyzer học máy | FR-516 | S | 3 | F5.01, F6.01, F7.01 |
| F5.09 | Analyzer thị trường chung & dòng tiền | FR-517 | C | 3 | F1.04, F1.07 |
| F5.10 | Analyzer cơ bản (bổ trợ) | FR-518 | C | 3 | F1.07 |
| F5.11 | Analyzer thử nghiệm (Elliott…) | FR-519 | C | 4 | F5.01, F7.05 |
| **E6 – Tổng hợp & dự báo (M6)** |||||
| F6.01 | Định nghĩa & sinh nhãn xu thế | FR-602 | M | 1 | F3.03, F4.04 |
| F6.02 | Khung Aggregator & Forecast | FR-601, FR-603, FR-607, FR-609 | M | 1 | F5.01 |
| F6.03 | Aggregator bỏ phiếu có trọng số | FR-604(a) | M | 1 | F6.02 |
| F6.04 | Trọng số học từ hiệu quả lịch sử | FR-604(b) | M | 2 | F6.03, F7.01 |
| F6.05 | Giải thích bằng ngôn ngữ tự nhiên | FR-608 | M | 2 | F6.02 |
| F6.06 | Stacking / meta-model | FR-605 | S | 3 | F6.04 |
| F6.07 | Trọng số theo chế độ thị trường (regime-aware) | FR-606 | S | 3 | F6.04 |
| F6.08 | Hiệu chỉnh xác suất Forecast | FR-610 | S | 2 | F6.02, F7.01 |
| **E7 – Backtest & kiểm định (M7)** |||||
| F7.01 | Engine backtest walk-forward | FR-701, FR-702, FR-711 | M | 1 | F6.01, F6.02 |
| F7.02 | Chỉ số đánh giá dự báo | FR-703, G-03 | M | 1 | F7.01 |
| F7.03 | Baseline so sánh | FR-706 | M | 1 | F7.01 |
| F7.04 | Báo cáo backtest tái lập & cảnh báo bias | FR-710, FR-711, mục 1.4 | M | 1 | F7.02, F7.03 |
| F7.05 | Đánh giá từng Analyzer & ablation | FR-708 | M | 2 | F7.02 |
| F7.06 | Kiểm định ý nghĩa thống kê | FR-707 | S | 2 | F7.02 |
| F7.07 | Mô phỏng chiến lược & mô hình chi phí | FR-704, FR-705 | S | 4 | F7.01, F11.05 |
| F7.08 | Độ nhạy tham số & cảnh báo overfitting | FR-709 | S | 2 | F7.01 |
| F7.09 | Chấm điểm dự báo đáo hạn (forward test) | FR-712, FR-1101, FR-1102 | M | 2 | F2.03, F6.01, F7.03 |
| **E8 – Phân phối kết quả (M8)** |||||
| F8.01 | CLI | FR-801 | M | 1 | (dần theo các tính năng) |
| F8.02 | Báo cáo hằng ngày Markdown/HTML | FR-802, FR-806 | M | 2 | F6.05 |
| F8.03 | REST API (chỉ đọc) | FR-803 | M | 2 | F2.01, F11.01 |
| F8.04 | Thông báo đẩy Telegram/Email (tùy chọn) | FR-804, FR-806 | C | 3 | F11.02, F10.03 |
| F8.05 | Dashboard web (kênh chính) | FR-805, NFR-12 | M | 2 (tối thiểu), 3 (đầy đủ) | F8.03, F6.05, F11.01 |
| F8.06 | Cổng điều kiện phát hành ra bên ngoài | FR-807, C-07 | C | 4+ | F6.08, F8.05, F11.01 |
| **E9 – Điều phối & lập lịch (M9)** |||||
| F9.01 | Pipeline hằng ngày | FR-901, FR-903 | M | 1 (bước 1–6), 2 (bước 7–10), 3 (bước 11) | E1–E6 |
| F9.02 | Lập lịch theo ngày giao dịch | FR-902 | M | 1 | F9.01, F3.01 |
| F9.03 | Lệnh chạy lại / bù | FR-904 | S | 2 | F9.01 |
| **E10 – Vận hành** |||||
| F10.01 | Đóng gói & triển khai qua SSH | NFR-07, NFR-08, C-06 | M | 2 | F9.02, F0.06 |
| F10.02 | Sao lưu & khôi phục | FR-204, R-08 | S | 2 | F2.01, F2.02 |
| F10.03 | Giám sát & cảnh báo | FR-1004 | M (Phase 1), S | 1 (lệnh trạng thái), 2 (tối thiểu), 3 | F9.01; F8.05 (từ Phase 2) |
| F10.04 | Mở rộng toàn VN30 & tối ưu hiệu năng | NFR-01, NFR-05, G-04 | – | 4 | Tất cả |
| **E11 – Vòng lặp tự đánh giá & cải tiến (M11)** |||||
| F11.01 | Scorecard hiệu quả thực tế & dải kỳ vọng | FR-1103, G-07 | M | 2 | F7.09, F7.02 |
| F11.02 | Giám sát suy giảm, drift & safe mode | FR-1104, FR-1105, FR-1106 | S | 2 (chỉ báo sớm, safe mode), 3 (cảnh báo tuần tự) | F11.01, F9.01 |
| F11.03 | Tái học định kỳ trạng thái học có rào chắn | FR-1107, FR-604(b) | M | 2 (trọng số, calibrator), 3 (ML) | F6.04, F6.08, F11.01 |
| F11.04 | Champion–challenger & cổng promotion | FR-1109 | S | 3 | F11.01, F11.05, F9.01 |
| F11.05 | Sổ thí nghiệm | FR-1110, FR-707, FR-709 | M | 1 (tối thiểu), 2 | F2.01, F7.01 |
| F11.06 | Nhịp báo cáo đánh giá & quy trình cải tiến | FR-1111 | S | 2 | F11.01, F8.02 |

---

## 2. Thứ tự triển khai đề xuất

### Phase 1 – PoC (chia 6 lát cắt, mỗi lát có thể demo)
| Lát | Nội dung | Kết quả demo |
|---|---|---|
| 1.1 Nền móng | F0.01 → F0.02, F0.03, F0.05, F0.06, F0.07, F0.04 | Báo cáo spike; `sa config validate`, `sa plugins list` chạy được |
| 1.2 Dữ liệu | F2.01, F2.02, F3.01, F1.02, F1.03, F1.05 (thủ công), F1.04 | `sa ingest --mode backfill` cho 5 mã, dữ liệu vào DB |
| 1.3 Chất lượng | F3.02, F3.03 | `sa quality`, `sa adjust` ra báo cáo, gồm phép so với giá điều chỉnh của CafeF; giá điều chỉnh khớp ≥ 3 sự kiện |
| 1.4 Phân tích | F4.01–F4.05, F5.01–F5.04, F6.01–F6.03, F2.03 | `sa analyze --date` ra `Signal` & `Forecast` |
| 1.5 Kiểm định | F7.01–F7.04, F11.05 (tối thiểu), hoàn thiện F8.01 | `sa backtest` ra báo cáo so với baseline, tái lập được |
| 1.6 Chạy tự động | F9.01 (bước 1–6), F9.02, F10.03 (lệnh trạng thái) | Sau mỗi phiên có 10 dự báo thật được lưu mà không cần thao tác; `sa health` liệt kê phiên bị lỡ |

Lát 1.6 chỉ cần lát 1.4, nên có thể làm trước lát 1.5 để tích lũy dự báo thật sớm hơn.

**Cổng Phase 1 → 2** (`requirements.md` mục 12.1): (a) dữ liệu CafeF ≥ 8 năm, ngày thiếu được liệt kê, chỗ lệch so với giá điều chỉnh của CafeF và sự kiện chưa xác minh được liệt kê; (b) giá điều chỉnh đúng ≥ 3 sự kiện; (c) ≥ 3 Analyzer; (d) backtest tái lập trên ≥ 16 cửa sổ, so với baseline; (e) test chống look-ahead đạt; (f) Forecast đủ version kép và quy tắc nhãn, mọi backtest gắn với một thí nghiệm; (g) chạy thử tự động 10 phiên liên tiếp.

**Sau khi qua cổng**, phạm vi Phase 2 phụ thuộc kết luận backtest của h5 (`requirements.md` mục 11):

- “Tốt hơn” → làm Phase 2 đầy đủ.
- “Chưa đủ dữ liệu” → làm Phase 2 đầy đủ, bắt đầu bằng F7.09 để dự báo thật tích lũy sớm (đổi từ `requirements.md` v0.9, ngày 2026-12-22).
- “Không tốt hơn” → dừng, sửa phương pháp phân tích rồi đánh giá lại.

### Phase 2
F1.01, F1.03 (fallback), F1.05 (API), F1.06, F3.04, F4.06, F5.05–F5.07, F6.04, F6.05, F6.08, F7.05, F7.06, F7.08, F7.09, F8.02, F8.03, F8.05 (tối thiểu), F9.01 (bước 7–10), F9.03, F10.01, F10.02, F10.03 (tối thiểu); vòng lặp Vòng 1–2: F11.01, F11.02 (chỉ báo sớm, safe mode), F11.03 (trọng số, calibrator), F11.05, F11.06.

### Phase 3
F1.07, F5.08–F5.10, F6.06, F6.07, F8.04 (tùy chọn), F8.05 (đầy đủ), F10.03; Vòng 3 và phần còn lại của vòng lặp: F11.02 (cảnh báo tuần tự), F11.03 (model ML), F11.04.

### Phase 4
F5.11, F7.07, F8.06, F10.04.

### Sơ đồ phụ thuộc chính

```
F0.01 Spike ──┐
F0.02 ─▶ F0.03 Config ─▶ F0.04 Registry ─┐
     └─▶ F0.07 Domain/Ports ─────────────┤
                                         ▼
 F2.02 Raw ─▶ F1.02 File CafeF ─┐        F2.01 Repository ─▶ F2.03 Forecast store
      (P2)    F1.01 API ────────┴─▶ F1.03 Ingest ─▶ F1.06 Reconcile (P2)
                              │
 F3.01 Calendar ─▶ F3.02 Quality ─▶ F3.03 Adjust ◀─ F1.05 Corp actions
                                         │
                      F4.01 Indicator core ─▶ F4.02..F4.05
                                         │
                      F5.01 Analyzer core ─▶ F5.02 / F5.03 / F5.04
                                         │
                F6.01 Labels   F6.02 Aggregator core ─▶ F6.03 Weighted vote
                      └──────────────┬──────────┘
                              F7.01 Walk-forward ─▶ F7.02 Metrics / F7.03 Baselines ─▶ F7.04 Report

 Chạy tự động (Phase 1):
 F9.02 Lập lịch ─▶ F9.01 Pipeline (bước 1–6) ─▶ F2.03 Forecast store (dự báo thật)

 Vòng lặp (Phase 2+):
 F2.03 Forecast store ─▶ F7.09 Evaluate ─▶ F11.01 Scorecard ─▶ F11.02 Monitor / safe mode
                                               └─▶ F11.03 Refit (F6.04, F6.08, F5.08) ─▶ Aggregator
 F11.05 Experiments ─▶ F11.04 Champion–challenger ─▶ promote model spec
```

---

## 3. Đặc tả chi tiết

> Các hợp đồng dữ liệu dùng chung (canonical schema, `Signal`, `Forecast`) được đặc tả **một lần** tại F0.07; các tính năng khác tham chiếu tới.

---

### EPIC E0 – NỀN TẢNG

#### F0.01 – Spike khả thi nguồn dữ liệu miễn phí
**Truy vết:** A-01, A-02, mục 10, mục 12.2, R-01 | **Ưu tiên:** M | **Phase:** 1 (làm đầu tiên, timebox 2–3 ngày) | **Phụ thuộc:** –

**Mục tiêu:** Xác nhận file CafeF dùng được cho Phase 1, kể cả tải tự động, trước khi viết code sản phẩm; chốt danh sách mã pilot hợp lệ. Nguồn API được khảo sát riêng ở đầu Phase 2 (F1.01).

**Đã biết** (kiểm tra ngày 2026-12-19, chi tiết ở [spec 001](../specs/001-trend-forecast-poc/spec.md), mục Assumptions): file CafeF có giá gốc, giá điều chỉnh và VNINDEX, đủ độ dài lịch sử cho cả 5 mã; không có danh sách sự kiện doanh nghiệp và chỉ số VN30.

**Input**
- Danh sách 5 mã pilot: MBB, SSI, STB, VCB, VNM; seed bốc thăm `20261219`.
- Bộ file CafeF trong `data/raw/cafef/`.
- Danh sách thành phần VN30 hiện hành (từ HOSE/nguồn công khai).

**Hành động**
1. Đối chiếu 5 mã pilot với thành phần VN30 hiện hành. Nếu một mã không còn trong rổ → bốc lại **đúng vị trí đó** bằng `random.sample` cùng seed trên danh sách 30 mã hiện hành (ghi lại script và kết quả).
2. Ghi lại giờ CafeF phát hành file trong vài phiên liên tiếp, và kiểm tra địa chỉ tải có theo quy luật ổn định không.
3. Ghi lại kết quả tìm điều khoản sử dụng của CafeF. Đã tìm ngày 2026-12-19 và không thấy; chủ dự án chọn bật tải tự động mặc định.
4. Ghi nhận định dạng file: tên cột, đơn vị giá (đồng hay nghìn đồng), đơn vị khối lượng, quy ước điều chỉnh.
5. Lập danh sách sự kiện doanh nghiệp của 5 mã từ công bố thực tế (ít nhất 3 sự kiện, gồm 1 cổ tức bằng cổ phiếu/phát hành thêm).
6. Viết báo cáo spike; cập nhật mục 10, A-01, A-02 của `requirements.md`.

**Output**
- `docs/spikes/data-source-feasibility.md`: kết quả của các bước trên.
- `scripts/spike/` – script thử nghiệm (không dùng cho sản phẩm).
- Mẫu dữ liệu nhỏ cắt từ file CafeF làm **fixture** cho contract test của F1.02.
- Danh sách mã pilot đã xác nhận (cập nhật vào lịch sử thay đổi tài liệu nếu đổi).

**Tiêu chí chấp nhận**
- [ ] Mỗi mã pilot có kết luận: số năm dữ liệu khả dụng, số phiên thiếu.
- [ ] Có giờ chạy và khoảng cách thử lại đề xuất cho F9.02.
- [ ] Có ít nhất 3 sự kiện thật để kiểm tra F3.03.
- [ ] Danh sách mã pilot đã đối chiếu rổ VN30 hiện hành.

**Ghi chú:** Đây là cổng *go/no-go* sớm. Nếu CafeF chặn tải tự động thì quay về tải tay, và phải báo lại vì ảnh hưởng tới phần chạy tự động của Phase 1 (F9.02).

---

#### F0.02 – Khung dự án & công cụ chất lượng mã
**Truy vết:** NFR-04, NFR-06, NFR-10 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** –

**Mục tiêu:** Repo có cấu trúc chuẩn, build/test/lint tái lập được.

**Input:** Quyết định công nghệ (Python 3.11+), danh sách thư viện mục 10.

**Hành động**
1. Khởi tạo git, `pyproject.toml`, quản lý phụ thuộc có **lockfile** (vd. `uv` hoặc `poetry`).
2. Cấu trúc thư mục theo hexagonal:
   ```
   src/stock_analysis/
     core/        # domain model, ports, use cases (không import adapter)
     adapters/    # datasource/, storage/, notifier/, exporter/
     indicators/  # indicator engine + thư viện chỉ báo
     analyzers/   # các Analyzer plugin
     aggregators/ # các Aggregator plugin
     backtest/
     pipeline/    # orchestration
     cli/
     config/
   plugins/       # plugin ngoài (tùy chọn)
   config/        # YAML mặc định, file sự kiện thủ công, lịch nghỉ lễ
   tests/ unit/ contract/ integration/ lookahead/
   data/          # (gitignore) raw/, db/, artifacts/
   docs/
   ```
3. Cấu hình `ruff`, `mypy`, `pytest` + `pytest-cov`, `pre-commit`.
4. Rule kiến trúc: `core` **không được import** từ `adapters` (kiểm tra bằng `import-linter` hoặc test).
5. CI cục bộ: `make check` (hoặc script) chạy lint + type-check + test.

**Output:** Repo khởi tạo, `README.md` hướng dẫn cài đặt dev, lệnh `make check`.

**Tiêu chí chấp nhận**
- [ ] Clone mới → cài đặt bằng 1 lệnh → `make check` xanh.
- [ ] Lockfile được commit; phiên bản thư viện cố định.
- [ ] Test kiến trúc phát hiện được nếu `core` import `adapters`.
- [ ] Pre-commit chạy ruff + mypy.

---

#### F0.03 – Cấu hình có schema & phiên bản
**Truy vết:** FR-1001, FR-609, FR-1108, C-05, G-06, NFR-04 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.02

**Mục tiêu:** Toàn bộ tham số nghiệp vụ nằm trong YAML + biến môi trường, được validate khi khởi động và có “phiên bản” để truy vết kết quả.

**Input**
- File `config/default.yaml` (+ file override theo môi trường, vd. `config/local.yaml`).
- Biến môi trường tiền tố `SA_` (ghi đè giá trị; bí mật xem F0.06).

**Hành động**
1. Định nghĩa schema bằng pydantic, gồm các nhóm:
   - `universe`: danh sách mã, chỉ số tham chiếu.
   - `data_source`: `primary` (Phase 1: `csv_cafef`), `fallback[]` (từ Phase 2), tham số riêng mỗi nguồn (địa chỉ tải, rate limit, timeout, retry).
   - `storage`: loại backend, đường dẫn.
   - `market_rules`: biên độ theo sàn (HOSE 7%), lô 100, phí, thuế bán 0,1%, múi giờ, giờ mở cửa, giờ chốt dữ liệu.
   - `calendar`: file nghỉ lễ.
   - `quality`: ngưỡng kiểm tra, ngưỡng lệch so với giá điều chỉnh của nguồn, ngưỡng đối chiếu chéo (Phase 2).
   - `indicators`: tham số ghi đè.
   - `analyzers[]`: `id`, `enabled`, `params`, `weight`.
   - `aggregator`: `id`, tham số.
   - `labels`: `horizons`, phương pháp ngưỡng, `k`/`x%`.
   - `backtest`: khoảng ngày, kiểu cửa sổ, tần suất refit, embargo, `test_windows` (độ dài cửa sổ, mốc khóa), seed.
   - `schedule`: giờ chạy, khoảng cách thử lại (F9.02).
   - `calibration`, `learning`, `monitoring`, `champion_challenger`: tham số vòng lặp (F6.08, E11).
   - `delivery`: exporter/notifier.
   - `logging`: level, rotate.
2. Hợp nhất nguồn cấu hình theo thứ tự ưu tiên: default < file môi trường < biến môi trường < tham số CLI.
3. Validate; lỗi → in **đường dẫn khóa + lý do**, thoát mã lỗi cấu hình.
4. Tính `config_version` = SHA-256 của cấu hình đã hợp nhất, chuẩn hóa (sort key, **loại bỏ secret**), lấy 12 ký tự đầu – dùng để tái lập một lần chạy.
   Tính thêm `model_spec_version` = SHA-256 của **mọi phần ảnh hưởng tới dự báo** – dùng để gộp thống kê live (FR-1108). Gồm hai nhóm:
   - *Cấu hình:* `indicators`, `analyzers`, `aggregator` trừ trọng số học, `labels`, phương pháp `calibration`, ngưỡng `quality` dùng để chặn, nguồn dữ liệu chính.
   - *Phiên bản logic:* `id@version` của từng chỉ báo, Analyzer, aggregator đang dùng, của hàm sinh nhãn và của phương pháp điều chỉnh giá.

   Đổi log, kênh gửi hay danh sách mã không đổi model spec.
5. Lưu snapshot cấu hình vào bảng `config_versions` lần đầu gặp hash mới (F2.01).

**Output**
- Đối tượng `AppConfig` bất biến (frozen) dùng trong toàn hệ thống.
- `config_version` và `model_spec_version` gắn vào mọi `PipelineRun`, `Signal`, `Forecast`, `BacktestRun`; `learned_state_version` do F11.03 cấp và gắn vào `Forecast`.
- Lệnh `sa config validate` / `sa config show` (in cấu hình đã hợp nhất, che secret).

**Tiêu chí chấp nhận**
- [ ] Cấu hình thiếu khóa bắt buộc / sai kiểu / giá trị ngoài miền (vd. `k < 0`) → báo lỗi rõ ràng, không chạy tiếp.
- [ ] Cùng nội dung cấu hình (khác thứ tự khóa) → cùng `config_version`; đổi 1 tham số → khác version.
- [ ] Đổi `logging.level` hoặc kênh gửi → `model_spec_version` không đổi; đổi tham số Analyzer hoặc `labels.k` → đổi.
- [ ] Tăng `version` của một Analyzer → `model_spec_version` đổi. Đầu ra trên dữ liệu mẫu thay đổi mà `version` không tăng → golden test (so đầu ra với bản đã lưu) thất bại.
- [ ] Đổi danh sách mã, thêm/tắt Analyzer chỉ bằng YAML.
- [ ] Không có quy tắc thị trường nào hard-code trong code (review + grep).

---

#### F0.04 – Plugin registry
**Truy vết:** FR-1002, FR-408, FR-502, FR-604, FR-806, G-04, NFR-05 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.03

**Mục tiêu:** Đăng ký/khám phá plugin theo tên để thêm module mới không sửa lõi.

**Input:** Các loại plugin: `datasource`, `analyzer`, `aggregator`, `indicator`, `notifier`, `exporter`; nguồn khám phá: package nội bộ, Python entry points (`stock_analysis.<kind>`), thư mục `plugins/`.

**Hành động**
1. Registry theo loại: `register(kind, id, factory)` / decorator `@register_analyzer("trend_ma_macd")`.
2. Khám phá plugin khi khởi động từ 3 nguồn trên; phát hiện **trùng id** → lỗi.
3. Khởi tạo plugin từ cấu hình: tra `id` → factory → truyền `params` (validate bằng schema tham số do plugin khai báo).
4. Plugin `enabled: false` không được khởi tạo.

**Output:** Hàm `create(kind, id, params)`; lệnh `sa plugins list` (loại, id, version, nguồn, trạng thái bật/tắt).

**Tiêu chí chấp nhận**
- [ ] Thêm một Analyzer giả trong `plugins/` + 1 đoạn YAML → xuất hiện trong `sa plugins list` và chạy được, **không sửa file nào trong `core/`** (test tự động, kiểm chứng G-04).
- [ ] id không tồn tại trong cấu hình → lỗi nêu tên id và danh sách id hợp lệ.
- [ ] Tham số plugin sai schema → lỗi khi khởi động, không phải khi chạy giữa chừng.

---

#### F0.05 – Logging có cấu trúc & run context
**Truy vết:** FR-1003, NFR-09, NFR-12 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.02

**Mục tiêu:** Truy vết được mọi lần chạy, từ một dự báo ngược về dữ liệu và cấu hình.

**Input:** Cấu hình `logging` (level, đường dẫn, kích thước xoay vòng, số file giữ).

**Hành động**
1. Mỗi lần chạy lệnh tạo `run_id` (ULID/UUID), đặt vào context (contextvars).
2. Log JSON một dòng/bản ghi: `ts` (Asia/Ho_Chi_Minh, ISO-8601), `level`, `run_id`, `step`, `symbol`, `event`, `msg`, các trường bổ sung.
3. Handler: stdout (dạng dễ đọc khi chạy tay) + file JSON xoay vòng.
4. Bộ lọc che thông tin nhạy cảm (token, key) – dùng chung với F0.06.
5. Ghi bản ghi `PipelineRun` (bắt đầu/kết thúc/trạng thái từng step) vào DB (F2.01).

**Output:** File log `data/logs/*.jsonl`; bảng `pipeline_runs`.

**Tiêu chí chấp nhận**
- [ ] Mọi dòng log trong một lần chạy có cùng `run_id`; log ở bước theo mã có `symbol`.
- [ ] Log xoay vòng theo cấu hình (test với ngưỡng nhỏ).
- [ ] Chuỗi giống token trong message bị che (`***`).
- [ ] Từ `forecast.run_id` truy được log và `config_version` của lần chạy đó.

---

#### F0.06 – Quản lý bí mật
**Truy vết:** FR-1005, NFR-07 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.03

**Input:** Biến môi trường (khóa của nguồn API từ Phase 2, `SA_TELEGRAM_TOKEN`…) hoặc file `.env`/secret file (quyền 600) ngoài repo. Biến triển khai `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` (C-06) chỉ dùng cho công cụ triển khai F10.01 trên máy người vận hành; không đưa vào cấu hình ứng dụng, không chép lên VPS.

**Hành động**
1. Kiểu `SecretStr` cho mọi trường bí mật trong schema; không in ra khi `repr`/log/`config show`.
2. Loại secret khỏi phép tính `config_version` và snapshot.
3. `.gitignore` chặn `.env`, `secrets/`; pre-commit quét secret (vd. `detect-secrets`).

**Output:** Secret chỉ tồn tại trong bộ nhớ khi chạy.

**Tiêu chí chấp nhận**
- [ ] `sa config show` và mọi log không chứa giá trị secret (test).
- [ ] Thiếu secret bắt buộc cho plugin đang bật → lỗi khởi động nêu tên biến cần đặt.
- [ ] Commit thử file chứa token → pre-commit chặn.
- [ ] Giá trị `STOCK_PASS` không xuất hiện trong log hay output của công cụ triển khai, kể cả khi lỗi (test).

---

#### F0.07 – Mô hình dữ liệu chuẩn & các port
**Truy vết:** mục 5.3, mục 8, mục 9, FR-501, FR-603, FR-1108 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.02

**Mục tiêu:** Định nghĩa các kiểu dữ liệu và giao diện (Protocol) mà mọi module dùng chung.

**Hành động:** Cài các kiểu sau trong `core/`, kèm validate và unit test.

**(a) Canonical DailyBar (DataFrame)**

| Cột | Kiểu | Ràng buộc / ghi chú |
|---|---|---|
| `symbol` | str | viết hoa, vd. `VCB` |
| `date` | date | ngày giao dịch (múi giờ VN) |
| `open`, `high`, `low`, `close` | float | **đơn vị: đồng** (adapter quy đổi nếu nguồn dùng nghìn đồng) |
| `volume` | int | cổ phiếu (khớp lệnh) |
| `value` | float \| null | giá trị giao dịch, đồng |
| `derived` | bool | `true` nếu giá gốc được quy đổi ngược từ giá điều chỉnh (F3.03); adapter luôn đặt `false` |
| `source` | str | id adapter |
| `ingested_at` | datetime (tz) | thời điểm tải |
| `adj_factor`, `vol_factor`, `adj_close` | float | do F3.03 tính, không do adapter; `vol_factor` là hệ số riêng cho khối lượng |

**(b) CorporateAction:** `symbol`, `ex_date`, `type` ∈ {`cash_dividend`, `stock_dividend`, `bonus_share`, `split`, `rights_issue`, `inferred`, `other`}, `factor` (chỉ dùng cho `inferred`), `verified`, `ratio` (vd. 0.15 cho 100:15), `amount` (đồng/CP), `price` (giá phát hành nếu rights), `seq` (số thứ tự khi có nhiều sự kiện cùng loại trong ngày, mặc định 1), `source`, `note`.

**(c) Signal**

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `symbol`, `as_of_date` | str, date | |
| `analyzer_id`, `analyzer_version` | str | |
| `horizon` | str | vd. `h5`, `h20` |
| `direction` | int ∈ {−1,0,+1} | bắt buộc |
| `probs` | {up, side, down} \| null | tùy chọn; nếu có phải ≥ 0 và tổng = 1 (±1e-6) |
| `strength`, `confidence` | float ∈ [0,1] | |
| `rationale` | list[`Reason`] | `Reason = {code, text, values: dict}` – vd. `{code:"MA_CROSS_UP", values:{fast:20, slow:50}}`; dùng cho F6.05 |
| `metadata` | dict | giá trị chỉ báo chính, mức hỗ trợ/kháng cự… |

**(d) Forecast:** `symbol`, `as_of_date`, `horizon`, `p_up`, `p_side`, `p_down`, `label` ∈ {UP, SIDEWAYS, DOWN}, `uncertain: bool`, `confidence`, `agreement` [0..1], `key_levels` {supports[], resistances[]}, `contributions[]` {analyzer_id, weight, direction, effective_contribution}, `signals_ref[]`, `aggregator_id`, `model_spec_version`, `config_version`, `learned_state_version`, `code_version`, `label_rule` {method, horizon_sessions, thr} (ngưỡng tại thời điểm dự báo), `ref_close` (giá đóng cửa điều chỉnh tại `as_of`), `calibrated: bool`, `role` ∈ {champion, challenger}, `data_cutoff` (ngày dữ liệu mới nhất đã dùng), `live_eligible: bool` (có phải dự báo thật không, F2.03), `safe_mode: bool`, `run_id`, `created_at`.

**(e) Port (Protocol):** `MarketDataSource`, `FundamentalDataSource`, `Repository`, `Analyzer`, `Aggregator`, `Notifier`, `Exporter`, `Clock` (cung cấp “hôm nay” – để test được), theo mục 9.

**(f) Context:** `AnalysisContext` {symbol, as_of_date, bars (≤ as_of), index_bars (≤ as_of), indicators (accessor có cache), config} – **không cho truy cập dữ liệu sau `as_of`**.

**Output:** Module `core/models.py`, `core/ports.py`, `core/context.py`.

**Tiêu chí chấp nhận**
- [ ] Tạo `Signal`/`Forecast` với giá trị ngoài miền → lỗi validate.
- [ ] `AnalysisContext` ném lỗi nếu cố truy cập dòng có `date > as_of_date` (test).
- [ ] Có hàm kiểm tra DataFrame theo canonical schema (dùng trong contract test adapter).

---

### EPIC E1 – THU THẬP DỮ LIỆU (M1)

#### F1.01 – Adapter nguồn API miễn phí
**Truy vết:** FR-101, FR-102, FR-108, FR-111, NFR-11, C-04 | **Ưu tiên:** M | **Phase:** 2 | **Phụ thuộc:** F0.07, F2.02

**Mục tiêu:** Thêm nguồn thứ hai, độc lập với CafeF, để dự phòng (F1.03) và đối chiếu chéo (F1.06). Lấy OHLCV ngày (và sự kiện/chỉ số nếu có), trả về canonical schema. Nguồn cụ thể được chọn sau một khảo sát ngắn ở đầu Phase 2.

**Input**
- `symbol`, `start`, `end` (date).
- Cấu hình adapter: `requests_per_minute`, `timeout_s`, `max_retries`, `backoff_base_s`, API key miễn phí (nếu cần, qua F0.06).

**Hành động**
1. Kiểm tra raw store (F2.02): các phiên đã đóng và đã có raw hợp lệ → không gọi lại (FR-111). Các phiên gần nhất (F1.03 lùi lại L phiên) và phiên chưa có dữ liệu luôn được gọi lại.
2. Gọi nguồn qua **rate limiter** (token bucket) với timeout.
3. Lỗi tạm thời (timeout, 5xx, 429) → retry exponential backoff + jitter; lỗi vĩnh viễn (mã không tồn tại, 4xx khác) → không retry.
4. Lưu **response thô** vào raw store trước khi chuẩn hóa.
5. Chuẩn hóa: đổi tên cột, quy đổi đơn vị giá về đồng, ép kiểu, gán `source`, `ingested_at`; loại dòng ngoài `[start, end]`.
6. Validate canonical schema; lỗi → ném `DataSourceError` có `symbol`, khoảng ngày, nguyên nhân.
7. Ghi log mỗi lần gọi: symbol, khoảng ngày, số dòng, thời gian, số lần retry.

**Output:** DataFrame canonical (chưa điều chỉnh giá); file raw; log.

**Tiêu chí chấp nhận**
- [ ] **Contract test** với fixture raw của nguồn đã chọn: đầu ra đúng canonical schema, đúng đơn vị đồng.
- [ ] Mô phỏng 429/timeout → retry đúng số lần, khoảng chờ tăng dần; vượt quá → lỗi rõ ràng.
- [ ] Không vượt `requests_per_minute` (test với clock giả).
- [ ] Gọi 2 lần cùng một khoảng ngày cũ hơn L phiên → lần 2 không phát sinh request mạng.
- [ ] Lần đầu nguồn chưa có phiên D → lần gọi sau vẫn phát sinh request và lấy được phiên D.
- [ ] Không có chi phí/đăng ký trả phí để chạy.

**Ghi chú:** Thư viện bên thứ ba có thể đổi API → toàn bộ phụ thuộc vào thư viện đó chỉ nằm trong adapter này; ghim phiên bản trong lockfile. `vnstock` không còn cài được từ PyPI ([review.md](review.md) B1), nên không mặc định chọn.

---

#### F1.02 – Adapter nguồn file (CafeF) và tải tự động
**Truy vết:** FR-101, FR-102, FR-108, FR-111, NFR-11 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.07, F2.02, F0.01

**Mục tiêu:** Nguồn giá duy nhất của Phase 1: mặc định tự kiểm tra và tải file CafeF hằng ngày (hoặc nhận file nạp tay) và chuyển về canonical schema.

**Input**
- File CafeF: giá gốc, giá điều chỉnh, chỉ số. Mỗi file nén chứa toàn bộ lịch sử đến ngày ghi trên tên file.
- Cấu hình: bật hoặc tắt tải tự động (mặc định bật), địa chỉ tải, timeout, số lần thử; thư mục và quy ước tên file khi nạp tay.
- **Mapping cột** theo từng định dạng khai báo trong YAML: tên cột, định dạng ngày, đơn vị giá, dấu thập phân, encoding.

**Hành động**
1. Tải file mới và lưu nguyên bản vào raw store (F2.02). Lỗi tạm thời (timeout, 5xx) → thử lại với khoảng chờ tăng dần. Đã có file chứa phiên cần lấy → không tải lại.
2. Địa chỉ hoặc định dạng file thay đổi → báo lỗi rõ ràng, không lưu vào bảng giá. Người dùng vẫn nạp tay được.
3. Đọc file theo mapping; hỗ trợ `.csv`, kể cả trong file nén. Định dạng khác thêm sau, khi có nguồn cần đến.
4. Parse ngày, số theo dấu thập phân đã khai báo, quy đổi đơn vị. File CafeF không có dấu hàng nghìn, nên số có dấu này là dòng hỏng.
5. Lọc theo mã và `[start, end]`, chuẩn hóa về canonical, `source = csv_<tên định dạng>`, kèm tham chiếu tới file nguồn. Giá điều chỉnh của CafeF được lưu riêng (`source_adjusted_bars`), chỉ dùng ở F3.03 để so sánh, suy ra sự kiện còn thiếu và quy đổi ngược phiên thiếu.
6. Báo lỗi theo dòng (số dòng, giá trị lỗi) thay vì bỏ qua im lặng.

**Output:** DataFrame canonical; file raw; danh sách dòng lỗi (nếu có).

**Tiêu chí chấp nhận**
- [ ] Contract test với mẫu thật của cả ba loại file CafeF (giá gốc, giá điều chỉnh, chỉ số) → cùng canonical schema; giá cổ phiếu đúng đơn vị đồng.
- [ ] File thiếu cột bắt buộc → lỗi nêu tên cột, không dòng nào được lưu vào bảng giá.
- [ ] Dòng hỏng → báo số dòng; tham số `on_bad_row: error|skip` cấu hình được (mặc định `error`).
- [ ] Nguồn chưa có phiên D → lần chạy sau vẫn tải lại và lấy được phiên D (test với nguồn giả).
- [ ] Nạp tay và tải tự động cùng một file cho kết quả giống nhau.

---

#### F1.03 – Điều phối ingest: backfill, gia tăng, fallback
**Truy vết:** FR-102, FR-103, FR-108, NFR-03 | **Ưu tiên:** M | **Phase:** 1, 2 (fallback) | **Phụ thuộc:** F1.02, F2.01, F3.01; F1.01 (fallback)

**Mục tiêu:** Use case nạp dữ liệu cho danh sách mã, chịu lỗi từng phần, idempotent.

**Input**
- `symbols` (mặc định: `universe` trong cấu hình), `mode` ∈ {`backfill`, `incremental`}, `start`/`end` (backfill), `dry_run`.
- Cấu hình `data_source.primary` (Phase 1: `csv_cafef`), `data_source.fallback[]` (để trống ở Phase 1).

**Hành động**
1. Xác định khoảng cần lấy cho từng mã:
   - `backfill`: `[start, end]` do người dùng chỉ định (mặc định: từ ngày sớm nhất có thể).
   - `incremental`: từ `max(date)` đã lưu **lùi lại L phiên** (L cấu hình, mặc định 5 – để bắt dữ liệu nguồn sửa muộn) đến ngày giao dịch gần nhất theo lịch (F3.01). Riêng file CafeF chứa toàn bộ lịch sử, nên so **toàn bộ** phần trùng với dữ liệu đã lưu thay vì chỉ L phiên.
   - File mới có ít phiên hơn dữ liệu đã lưu → cảnh báo, không xóa dữ liệu đã có.
2. Gọi nguồn chính. Từ Phase 2: lỗi sau khi hết retry → thử lần lượt các nguồn fallback; ghi nhận nguồn đã dùng.
3. Upsert vào bảng `daily_bars` theo khóa `(symbol, date)` trong **một transaction mỗi mã**; giữ `source` từng dòng.
4. Phát hiện dữ liệu cũ bị nguồn thay đổi (cùng ngày, khác giá) → không ghi đè im lặng: ghi bản mới, lưu bản cũ vào lịch sử thay đổi + cảnh báo. Nếu bản cũ là giá quy đổi (`derived = true`) thì giá gốc thật thay thế nó, có lưu lịch sử nhưng không tính là nguồn sửa dữ liệu.
5. Lỗi ở một mã không dừng các mã khác; tổng hợp kết quả cuối.

**Output**
- Dữ liệu trong `daily_bars`; bản ghi `PipelineRun` step `ingest`.
- Tóm tắt: theo mã – số dòng mới / cập nhật / không đổi, nguồn dùng, lỗi.
- Mã thoát CLI: `0` tất cả thành công, `1` thành công một phần, `2` lỗi cấu hình, `3` tất cả thất bại.

**Tiêu chí chấp nhận**
- [ ] Chạy `incremental` 2 lần liên tiếp → lần 2 không tạo bản ghi mới (idempotent).
- [ ] (Phase 2) Nguồn chính lỗi (mock) → dữ liệu lấy từ fallback, cột `source` phản ánh đúng.
- [ ] 1 mã lỗi, 4 mã còn lại vẫn được ghi; mã thoát = 1.
- [ ] Bị ngắt giữa chừng (kill process) → không có dữ liệu nửa vời của một mã (transaction).
- [ ] Backfill 5 mã × ≥ 8 năm hoàn tất (không tính vào NFR-01 do rate limit).

**Ghi chú:** Khi trộn nhiều nguồn cho cùng một mã, chênh lệch quy ước có thể làm lệch chuỗi; F1.06 dùng để phát hiện.

---

#### F1.04 – Chỉ số & thành phần VN30
**Truy vết:** FR-104 | **Ưu tiên:** S | **Phase:** 1 | **Phụ thuộc:** F1.02

**Input:** `index_codes` (mặc định `VNINDEX`, `VN30`), khoảng ngày; `as_of` cho thành phần rổ.

**Hành động**
1. Lấy OHLCV chỉ số qua `MarketDataSource` (cùng cơ chế backfill/gia tăng như F1.03), lưu `index_bars`.
2. Lấy thành phần VN30 hiện hành; nếu nguồn có lịch sử thành phần theo kỳ review thì lưu kèm khoảng hiệu lực (`valid_from`, `valid_to`).
3. Cập nhật `instruments.is_vn30`.

**Output:** Bảng `index_bars`, `index_members`; cờ trong `instruments`.

**Tiêu chí chấp nhận**
- [ ] VNINDEX và VN30 có dữ liệu cùng khoảng với 5 mã pilot (hoặc ghi rõ phần thiếu). File CafeF không có chỉ số VN30 và thành phần rổ, nên Phase 1 chỉ lấy VNINDEX và ghi rõ phần thiếu.
- [ ] Ngày giao dịch của chỉ số khớp lịch giao dịch (F3.01).
- [ ] Nếu không có lịch sử thành phần rổ → hệ thống ghi rõ “dùng thành phần hiện tại” (đầu vào cho cảnh báo F7.04).

---

#### F1.05 – Sự kiện doanh nghiệp (thủ công + API)
**Truy vết:** FR-105, A-02, R-04 | **Ưu tiên:** M | **Phase:** 1 (thủ công), 2 (API) | **Phụ thuộc:** F0.07; F1.01 (API)

**Input**
- Từ API (Phase 2, nếu nguồn có).
- Giá gốc và giá điều chỉnh của CafeF, để suy ra sự kiện chưa nhập (adapter `InferredCorporateActions`).
- File thủ công `config/corporate_actions.yaml` (adapter `ManualCorporateActions`), không bắt buộc, ví dụ:
  ```yaml
  - symbol: VNM
    ex_date: 2024-08-02
    type: cash_dividend
    amount: 1500        # đồng/CP
    source_ref: "Nghị quyết ĐHCĐ / thông báo HOSE"
  - symbol: SSI
    ex_date: 2023-xx-xx
    type: stock_dividend
    ratio: 0.10         # 100 CP nhận 10 CP
  ```

**Hành động**
1. Đọc sự kiện từ các nguồn được bật; validate theo kiểu `CorporateAction`.
2. Hợp nhất theo nhóm `(symbol, ex_date, type)`; **ưu tiên file thủ công** khi xung đột (cấu hình được): nếu file thủ công có nhóm đó thì dùng toàn bộ sự kiện của file thủ công cho nhóm; xung đột được ghi log. Một nhóm có thể có nhiều sự kiện, phân biệt bằng `seq`.
3. **Suy ra sự kiện còn thiếu:** ngày nào tỷ số giá điều chỉnh / giá gốc của CafeF thay đổi mà file thủ công không có mục hợp lệ → tạo sự kiện `type = inferred` với hệ số của CafeF, đánh dấu chưa xác minh. Quy tắc chi tiết ở [research.md](../specs/001-trend-forecast-poc/research.md) R6.
4. Upsert vào `corporate_actions`.

**Output:** Bảng `corporate_actions`; báo cáo xung đột giữa nguồn API và file thủ công.

**Tiêu chí chấp nhận**
- [ ] File thủ công trống → `sa adjust`, `sa analyze` và `sa backtest` vẫn chạy xong; mọi ngày có sự kiện được liệt kê là chưa xác minh.
- [ ] Mục thiếu `ratio` cho `stock_dividend` → cảnh báo nêu mã, ngày và trường thiếu; ngày đó dùng hệ số suy ra; chương trình không dừng.
- [ ] Nhập tay một ngày đang dùng sự kiện suy ra → sự kiện nhập tay thay thế, hệ số không bị áp dụng hai lần. Nhập lệch một phiên cũng không bị áp dụng hai lần, và chỗ lệch được báo.
- [ ] File mới về sau không làm đổi hệ số của sự kiện đã suy ra từ file cũ.
- [ ] Có ít nhất 3 sự kiện đối chiếu thủ công cho các mã pilot, trong đó ≥ 1 cổ tức bằng cổ phiếu/phát hành thêm (đầu vào cho nghiệm thu Phase 1 (b)).
- [ ] Hai đợt cổ tức tiền cùng ngày của một mã được lưu thành hai sự kiện, không ghi đè nhau.
- [ ] (Phase 2) Xung đột API vs thủ công được báo cáo.

---

#### F1.06 – Đối chiếu chéo giữa các nguồn
**Truy vết:** FR-110, R-01 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F1.01, F1.03

**Input**
- Mã, khoảng ngày, danh sách nguồn so sánh (≥ 2, vd. `csv_cafef` và nguồn API của F1.01).
- Ngưỡng cấu hình: `close_rel_tol` (mặc định 0,5%), `volume_rel_tol` (mặc định 5%), `max_mismatch_rate`.

**Hành động**
1. Lấy dữ liệu **chưa điều chỉnh** của từng nguồn (từ raw store, không gọi lại mạng nếu đã có).
2. Ghép theo ngày; tính: ngày chỉ có ở một nguồn, chênh lệch tương đối close/volume.
3. Đánh dấu dòng vượt ngưỡng; tính tỷ lệ chênh lệch theo mã.
4. So sánh tỷ lệ với `max_mismatch_rate` → `PASS/FAIL`.

**Output**
- Báo cáo `reports/reconcile/<run_id>.md` + bảng `reconciliation_results`: theo mã – số ngày so sánh, số ngày thiếu mỗi bên, số dòng lệch close/volume, tỷ lệ, kết luận, danh sách 20 dòng lệch lớn nhất.
- Lệnh `sa reconcile --symbols ... --sources a,b --from --to`.

**Tiêu chí chấp nhận**
- [ ] Dữ liệu giả lập có lệch đã biết → báo cáo đúng số dòng lệch.
- [ ] Phân biệt “thiếu ngày” với “lệch giá”.
- [ ] Kết luận PASS/FAIL theo ngưỡng cấu hình cho cả 5 mã.

**Ghi chú:** Chênh lệch giá thường do quy ước điều chỉnh khác nhau giữa nguồn → luôn so trên giá gốc. Phase 1 chưa có nguồn thứ hai; phép so với giá điều chỉnh của CafeF nằm ở F3.03.

---

#### F1.07 – Dữ liệu bổ sung (khối ngoại, tự doanh, cơ bản)
**Truy vết:** FR-106, FR-107, A-03 | **Ưu tiên:** C | **Phase:** 3 | **Phụ thuộc:** F1.03, F0.07

**Input:** Mã, khoảng ngày; nguồn hỗ trợ (`FundamentalDataSource` cho BCTC).

**Hành động**
1. Mở rộng port: `fetch_foreign_flow`, `fetch_proprietary_flow`; port `FundamentalDataSource.fetch_quarterly`.
2. Lưu bảng `flow_daily` (mua/bán ròng khối ngoại, tự doanh) và `fundamentals_quarterly` (EPS, ROE, P/E, P/B, …) kèm **ngày công bố** (`report_date`) – không chỉ ngày kết thúc quý.

**Output:** Bảng dữ liệu bổ sung, dùng bởi F5.09, F5.10.

**Tiêu chí chấp nhận**
- [ ] Dữ liệu cơ bản có `report_date`; Analyzer chỉ thấy số liệu có `report_date ≤ as_of` (point-in-time, test).
- [ ] Nguồn không hỗ trợ → tính năng tự tắt kèm cảnh báo, không làm lỗi pipeline.

---

### EPIC E2 – LƯU TRỮ (M2)

#### F2.01 – Repository & schema CSDL có migration
**Truy vết:** FR-201, FR-202, FR-203, NFR-03 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.07

**Mục tiêu:** Lưu toàn bộ dữ liệu qua port `Repository`; bản đầu dùng SQLite (hoặc DuckDB), sau này đổi PostgreSQL không đổi lõi.

**Input:** Cấu hình `storage` (backend, đường dẫn/URL).

**Hành động**
1. Thiết kế bảng (tối thiểu):

   | Bảng | Khóa | Ghi chú |
   |---|---|---|
   | `instruments` | `symbol` | |
   | `daily_bars` | `(symbol, date)` | giá gốc + `derived`, `source`, `ingested_at` |
   | `source_adjusted_bars` | `(symbol, date, source)` | giá điều chỉnh do nguồn cung cấp (F1.02) |
   | `daily_bars_history` | id | phiên bản cũ khi nguồn sửa dữ liệu |
   | `adjusted_bars` | `(symbol, date)` | `adj_factor`, `vol_factor`, OHLC và khối lượng điều chỉnh (F3.03) |
   | `corporate_actions` | `(symbol, ex_date, type, seq)` | một mã có thể có nhiều sự kiện trong cùng ngày |
   | `index_bars`, `index_members` | | |
   | `data_quality_issues` | id | F3.02 |
   | `reconciliation_results` | id | F1.06 (Phase 2) |
   | `signals` | id | gắn `run_id` |
   | `forecasts` | id | **append-only** (F2.03) |
   | `forecast_outcomes` | `forecast_id` | F7.09 |
   | `backtest_runs` | `run_id` | |
   | `experiments` | `experiment_id` | F11.05 |
   | `holdout_usage` | id | mỗi lần mở một cửa sổ khóa (F7.01) |
   | `pipeline_runs` | `(run_id, step, symbol)` | |
   | `config_versions` | `config_version` | snapshot JSON |

2. Migration có version (Alembic hoặc file SQL đánh số); áp dụng tự động/qua lệnh `sa db migrate`.
3. Cài `Repository` cho SQLite: `save_bars`, `load_bars(symbol, start, end, adjusted)`, `save_signals`, `save_forecast`, `load_forecasts`, `save_backtest_run`, …; ghi theo batch trong transaction.
4. Bật WAL (SQLite) để đọc trong khi ghi.

**Output:** Package `adapters/storage/sqlite`; lệnh `sa db migrate`, `sa db status`.

**Tiêu chí chấp nhận**
- [ ] Contract test cho `Repository` chạy được với mọi backend (bộ test dùng chung, tham số hóa backend).
- [ ] DB trống → `sa db migrate` tạo đủ schema; chạy lại không lỗi.
- [ ] Lỗi giữa batch ghi → không có dữ liệu ghi dở (transaction).
- [ ] Lõi không import trực tiếp SQLAlchemy/sqlite3 (test kiến trúc).

---

#### F2.02 – Kho dữ liệu thô (raw store)
**Truy vết:** FR-109, FR-111, C-04 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.03

**Input:** Payload thô từ adapter (JSON/CSV/bytes), metadata: `source`, `symbol`, `dataset` (bars/actions/index), khoảng ngày, `fetched_at`, tham số request.

**Hành động**
1. Ghi file **bất biến**, giữ nguyên dạng gốc. File chung cho mọi mã (CafeF) nằm ở `data/raw/{source}/{yyyymmdd}/{16 ký tự đầu của sha256}_{tên file gốc}`. Cùng nội dung thì không tạo file mới. Bố cục cho nguồn theo từng mã chốt ở Phase 2.
2. Ghi ghi chú metadata kèm (`.meta.json`) gồm checksum SHA-256.
3. Ghi theo kiểu file tạm rồi đổi tên (atomic).
4. API tra cứu: “đã có raw cho (source, dataset, symbol, khoảng ngày)?” – phục vụ FR-111. Chỉ trả lời “đã có” khi raw thực sự chứa các phiên cần lấy, để không chặn lần thử lại của F9.02.
5. Lệnh **xử lý lại** từ raw: `sa reprocess --source --symbols` (chuẩn hóa lại không gọi mạng).

**Output:** Thư mục raw; index tra cứu (bảng `raw_files` hoặc file manifest).

**Tiêu chí chấp nhận**
- [ ] Không file raw nào bị ghi đè: hai nội dung khác nhau cùng tên → 2 file; cùng nội dung → vẫn 1 file.
- [ ] Checksum sai → phát hiện khi đọc lại.
- [ ] Xóa DB, chạy `sa reprocess` rồi `sa adjust` → dựng lại `daily_bars` giống hệt từ raw, kể cả các phiên quy đổi.
- [ ] Thư mục raw nằm trong phạm vi sao lưu (F10.02).

---

#### F2.03 – Lưu dự báo bất biến kèm phiên bản
**Truy vết:** FR-205, FR-609, FR-904, FR-1108, G-06 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F2.01, F3.01

**Input:** `Forecast` + `Signal` thành phần + `run_id`, `config_version`, `model_spec_version`, `learned_state_version`, `code_version` (git commit hash, kèm cờ `dirty` nếu có thay đổi chưa commit).

**Hành động**
1. Chỉ **INSERT** vào `forecasts`/`signals`; không có API UPDATE/DELETE (trừ công cụ quản trị có xác nhận).
2. Chạy lại cùng `(symbol, as_of_date, horizon, model_spec_version, role)` → lưu bản mới với `run_id` mới; truy vấn “mới nhất” lấy theo `created_at`.
3. Lưu tham chiếu `signals_ref` tới các `Signal` cụ thể.
4. Xác định **dự báo thật** khi lưu: `live_eligible = true` khi `created_at` trước giờ mở cửa phiên kế tiếp của `as_of_date` (theo F3.01 và `market_rules`) **và** `data_cutoff ≤ as_of_date`. Không dựa vào lệnh đã chạy.
5. Truy vấn “bản dùng để chấm”: với mỗi khóa ở bước 2, lấy bản có `live_eligible = true` và `created_at` **sớm nhất**. Các bản khác vẫn được lưu.

**Output:** Lịch sử dự báo đầy đủ, truy vấn được theo mã/ngày/version.

**Tiêu chí chấp nhận**
- [ ] Thay đổi cấu hình → dự báo mới có `config_version` mới; dự báo cũ còn nguyên.
- [ ] Từ một `forecast.id` lấy được: các Signal, snapshot cấu hình, code version, run log, trạng thái học đã dùng.
- [ ] Tái học tạo `learned_state_version` mới nhưng không tạo `model_spec_version` mới.
- [ ] Test với clock giả: dự báo cho thứ Hai tạo lúc 07:00 thứ Ba → `live_eligible = true`; tạo lúc 10:00 thứ Ba → `false`. Kết quả như nhau dù chạy bằng `sa analyze`, `sa run daily` hay `sa rerun`.
- [ ] Chạy lại một ngày đã có dự báo thật → bản mới được lưu, bản dùng để chấm vẫn là bản đầu tiên.

---

### EPIC E3 – CHẤT LƯỢNG & TIỀN XỬ LÝ DỮ LIỆU (M3)

#### F3.01 – Lịch giao dịch VN
**Truy vết:** FR-304, C-05, NFR-12 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.03

**Input:** File `config/holidays_vn.yaml` (ngày nghỉ theo lịch nghỉ lễ của Nhà nước, gồm nghỉ bù và hoán đổi), quy tắc cuối tuần; tùy chọn: suy ra từ ngày có dữ liệu của VNINDEX.

**Hành động**
1. API: `is_trading_day(d)`, `trading_days(start, end)`, `previous/next_trading_day(d)`, `add_sessions(d, n)`.
2. Kiểm tra chéo với ngày có dữ liệu VNINDEX: ngày có dữ liệu nhưng lịch nói nghỉ (hoặc ngược lại) → cảnh báo để cập nhật file lễ.

**Output:** Service `TradingCalendar` dùng bởi ingest, quality, label, scheduler, backtest.

**Tiêu chí chấp nhận**
- [ ] Đúng với các ngày Tết, 30/4–1/5, 2/9 của các năm có dữ liệu (test bằng bảng tham chiếu).
- [ ] `add_sessions(d, 5)` bỏ qua cuối tuần/ngày lễ.
- [ ] Báo cáo lệch giữa lịch và dữ liệu VNINDEX.

---

#### F3.02 – Kiểm tra chất lượng dữ liệu
**Truy vết:** FR-301, FR-302, FR-305 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F3.01, F2.01

**Input:** `daily_bars`, `source_adjusted_bars` của mã/khoảng ngày; `index_bars` (VNINDEX); `corporate_actions`; ngưỡng cấu hình (`band` theo sàn, dung sai, `min_history_sessions`, `max_zero_volume_streak`…).

**Hành động** – trước tiên nạp, suy ra sự kiện (F1.05) và quy đổi ngược phiên thiếu (F3.03 bước 4), để báo cáo của cùng lần chạy thấy đủ. Sau đó chạy các rule, mỗi rule có mã, mức độ (`ERROR`/`WARN`/`INFO`):

| Mã rule | Kiểm tra | Mức |
|---|---|---|
| `Q_OHLC_ORDER` | `low ≤ min(open,close)` và `max(open,close) ≤ high` | ERROR |
| `Q_NON_NEGATIVE` | giá > 0, volume ≥ 0 | ERROR |
| `Q_DUPLICATE` | trùng `(symbol, date)` | ERROR |
| `Q_ORDER` | thứ tự thời gian tăng dần | ERROR |
| `Q_MISSING_DAY` | ngày giao dịch theo lịch nhưng không có dữ liệu | WARN |
| `Q_FILE_DATE_GAP` | ngày thiếu ở một trong ba nơi: file giá gốc, file giá điều chỉnh, VNINDEX; báo cáo nêu rõ thiếu ở file nào | WARN |
| `Q_DERIVED` | phiên có giá gốc được quy đổi ngược | INFO |
| `Q_INFERRED_ACTION` | ngày dùng sự kiện suy ra, chưa xác minh | WARN |
| `Q_EXTRA_DAY` | có dữ liệu vào ngày nghỉ | WARN |
| `Q_PRICE_JUMP` | \|close/close_prev − 1\| > band + dung sai **và** không có sự kiện doanh nghiệp tại ngày đó | WARN |
| `Q_ZERO_VOLUME` | volume = 0 kéo dài > N phiên (có thể bị tạm ngừng) | WARN |
| `Q_STALE` | ngày mới nhất cũ hơn ngày giao dịch gần nhất | WARN |
| `Q_INSUFFICIENT` | số phiên < `min_history_sessions` | INFO → đánh dấu mã |

1. Ghi từng vi phạm vào `data_quality_issues` (symbol, date, rule, mức, giá trị, run_id).
2. Phiên thiếu: chỉ thiếu ở file giá gốc → dùng giá quy đổi ngược. Thiếu ở cả hai file → để trống, không điền giá đoán.
3. Mã tạm ngừng/không đủ dữ liệu: đánh dấu `status = skipped` kèm lý do, các bước sau bỏ qua mã đó – **không làm hỏng pipeline** (FR-305).
4. Một mã chỉ được phân tích hoặc backtest khi đã chạy xong `quality` và `adjust` **sau** lần nạp gần nhất, với đúng danh sách sự kiện và cách điều chỉnh hiện tại. Nếu chưa thì bỏ qua mã đó và nêu lệnh cần chạy. Việc chặn theo ngưỡng chất lượng thuộc F3.04 (Phase 2).

**Output:** Bảng issue; báo cáo `data/artifacts/reports/quality/<run_id>.md` (tóm tắt theo mã, theo rule); lệnh `sa quality --symbols --from --to`.

**Tiêu chí chấp nhận**
- [ ] Mỗi rule có unit test với dữ liệu vi phạm cố ý.
- [ ] Nhảy giá đúng ngày giao dịch không hưởng quyền được phát hiện; nhảy giá do chia cổ tức cổ phiếu (có sự kiện) **không** bị báo.
- [ ] Dữ liệu mẫu thiếu ngày ở từng file → `Q_FILE_DATE_GAP` nêu đúng ngày và đúng file bị thiếu.
- [ ] Phiên thiếu ở cả hai file không xuất hiện trong `daily_bars` và `adjusted_bars`.
- [ ] Mã có `Q_INSUFFICIENT` bị bỏ qua có lý do, các mã khác vẫn chạy.

---

#### F3.03 – Điều chỉnh giá theo sự kiện doanh nghiệp
**Truy vết:** FR-303, R-03, R-04, nghiệm thu Phase 1 (b) | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F1.05, F3.02

**Input:** `daily_bars` (giá gốc), `source_adjusted_bars` (giá điều chỉnh của CafeF), `corporate_actions`, phương pháp điều chỉnh (cấu hình), mốc `as_of` (tùy chọn – xem ghi chú point-in-time).

**Hành động**
1. Với mỗi **ngày** `ex_date`, gộp mọi sự kiện của mã trong ngày đó thành **một** hệ số cho các phiên **trước** `ex_date`, dựa trên giá đóng cửa phiên liền trước `P`:

   `f = (P − D + Σ r_q·S) / (P × (1 + R))`

   - `D`: tổng cổ tức tiền trong ngày (đồng/CP).
   - `R`: tổng tỷ lệ của mọi sự kiện làm thay đổi số cổ phiếu (cổ tức cổ phiếu, thưởng, chia tách, quyền mua), tính trên số cổ phiếu trước sự kiện.
   - `r_q`, `S`: tỷ lệ và giá phát hành của từng đợt quyền mua.

   Khi ngày chỉ có một sự kiện, công thức trở về dạng quen thuộc: cổ tức tiền `(P − D) / P`; cổ tức cổ phiếu, thưởng hoặc chia tách `1 / (1 + r)`; quyền mua `(P + r·S) / ((1 + r)·P)`. **Không** nhân các hệ số riêng lẻ của cùng một ngày: với thưởng 20% + quyền mua 50% giá 10.000 và `P` = 40.000, hệ số đúng là 45.000 / 68.000 ≈ 0,662, còn phép nhân cho 0,625 (lệch 5,6%).
   Sự kiện `inferred` đã có sẵn `f` từ CafeF nên không qua công thức trên, và có `R` = 0 (không điều chỉnh khối lượng).
2. `adj_factor(t)` = tích các `f` của mọi **ngày** có sự kiện với `ex_date > t` (trong phạm vi `≤ as_of`).
3. `adj_{open,high,low,close} = giá × adj_factor`; `adj_volume = volume × vol_factor`. `vol_factor(t)` = tích các `(1 + R)` của mọi ngày có sự kiện với `ex_date > t`, cùng phạm vi `≤ as_of`. Cổ tức tiền **không** làm đổi khối lượng.
4. **Quy đổi ngược phiên chỉ thiếu ở file giá gốc** (F3.02): giá gốc = giá điều chỉnh của CafeF / `adj_factor`, với `adj_factor` tính theo mọi sự kiện có `ex_date` đến ngày cuối của file đó. Khối lượng lấy nguyên từ file điều chỉnh, vì CafeF không điều chỉnh khối lượng (đã kiểm tra trên bộ file ngày 18/12/2026: hai file trùng khối lượng ở mọi phiên chung từ năm 2015 của 5 mã). Ghi vào `daily_bars` với `derived = true`. Tính lại khi danh sách sự kiện thay đổi. Việc này làm ngay sau khi nạp sự kiện, ở đầu cả `sa quality` lẫn `sa adjust`.
5. Lưu cả giá gốc và giá điều chỉnh (`adjusted_bars`); Analyzer dùng giá điều chỉnh mặc định.
6. So giá tự điều chỉnh với giá điều chỉnh của CafeF (**bắt buộc** ở Phase 1, vì chưa có nguồn thứ hai): báo mọi chỗ lệch quá ngưỡng cấu hình (mặc định 0,5%), tách riêng “thiếu ngày” với “lệch giá”, và liệt kê riêng các ngày dùng sự kiện suy ra, vì phép so không kiểm được chúng. Chỗ lệch chỉ gây cảnh báo, không chặn bước sau. Bỏ qua các phiên `derived = true`, vì giá của chúng được suy ra từ chính giá điều chỉnh.
7. Chạy lại `Q_PRICE_JUMP` trên chuỗi điều chỉnh: còn nhảy giá bất thường → khả năng thiếu sự kiện → cảnh báo.

**Output:** Bảng `adjusted_bars`; báo cáo đối chiếu sự kiện (`data/artifacts/reports/adjustment/<run_id>.md`).

**Tiêu chí chấp nhận**
- [ ] Unit test từng loại sự kiện với số liệu tính tay.
- [ ] Nhiều sự kiện cùng ngày, khớp với tính tay: thưởng + quyền mua (ví dụ ở bước 1 → 0,662), cổ tức tiền + cổ tức cổ phiếu, hai đợt cổ tức tiền.
- [ ] Ẩn một phiên đã có giá gốc khỏi dữ liệu mẫu rồi quy đổi ngược → lệch không quá 0,5% so với giá gốc thật, và phiên có `derived = true`.
- [ ] Phiên `derived = true` có trong báo cáo chất lượng và không có trong phép so ở bước 6.
- [ ] ≥ 3 sự kiện thực của mã pilot (≥ 1 cổ tức cổ phiếu/phát hành thêm) cho giá điều chỉnh khớp với tính tay (sai số ≤ 0,1%).
- [ ] Sau điều chỉnh, không còn nhảy giá vượt biên độ tại các `ex_date` đã biết.
- [ ] Cổ tức tiền không làm đổi `adj_volume`; cổ tức cổ phiếu 20% làm khối lượng điều chỉnh của các phiên trước đó bằng 1,2 lần khối lượng gốc.
- [ ] Bỏ một sự kiện cổ tức tiền có mức điều chỉnh trên 0,5% khỏi dữ liệu mẫu → hệ thống suy ra đúng ngày, giá điều chỉnh lệch không quá 0,01% so với nguồn, và ngày đó được báo là chưa xác minh.
- [ ] Sửa sai tỷ lệ của một sự kiện nhập tay → phép so với nguồn báo đúng ngày bị lệch.

**Ghi chú khi phiên thiếu nằm ngay trước `ex_date`:** `P` của ngày sự kiện đó chưa có, nên phải suy từ giá điều chỉnh của CafeF trước: `P = adj × (1 + R) / F + D − Σ r_q·S`, với `adj` là giá đóng cửa điều chỉnh của phiên đó và `F` là tích hệ số của các ngày sự kiện muộn hơn. Vì vậy tính hệ số từ sự kiện mới nhất về sự kiện cũ nhất.

**Ghi chú point-in-time (R-03):** Điều chỉnh ngược bằng sự kiện xảy ra **sau** `t` nhân mọi giá ≤ `t` với cùng một hằng số, nên các chỉ báo dựa trên tỷ lệ/lợi suất không đổi; nhưng **mức giá tuyệt đối** (hỗ trợ/kháng cự trong `key_levels`, giá trần/sàn, quy tắc lô trong mô phỏng) sẽ sai. Quy định: `AnalysisContext` tại `as_of` chỉ dùng sự kiện có `ex_date ≤ as_of` (hoặc quy đổi `key_levels` về thang giá tại `as_of`); mô phỏng giao dịch (F7.07) dùng giá gốc.

---

#### F3.04 – Cổng chất lượng chặn phân tích
**Truy vết:** FR-306 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F3.02

**Input:** Kết quả F3.02 của mã; ngưỡng `quality_gate` (vd. không có ERROR trong `lookback` phiên gần nhất; tỷ lệ ngày thiếu ≤ x%; dữ liệu không cũ hơn 1 phiên).

**Hành động**
1. Tính điểm chất lượng theo mã (tỷ lệ phiên sạch), rồi đánh giá cổng cho từng mã trước bước phân tích.
2. Không đạt → bỏ qua phân tích mã đó, ghi `PipelineRun` status `blocked` + lý do, phát cảnh báo (log `WARN`; Phase 3 gửi thông báo).

**Output:** Danh sách mã được phép phân tích; bản ghi `blocked`.

**Tiêu chí chấp nhận**
- [ ] Mã có lỗi ERROR gần đây không sinh `Forecast`; báo cáo ngày ghi rõ “không có dự báo do dữ liệu không đạt”.
- [ ] Ngưỡng thay đổi được qua cấu hình.

---

### EPIC E4 – INDICATOR ENGINE (M4)

#### F4.01 – Lõi Indicator Engine
**Truy vết:** FR-401, FR-407, FR-408, NFR-06 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F0.04

**Mục tiêu:** Thư viện chỉ báo dùng chung, vectorized, có cache, khai báo lookback.

**Input:** DataFrame giá điều chỉnh của một mã; tên chỉ báo + tham số.

**Hành động**
1. Mỗi chỉ báo đăng ký kèm **đặc tả**: `id`, tham số mặc định, cột đầu vào cần, cột đầu ra, hàm `min_lookback(params)`.
2. Tính toàn chuỗi bằng pandas/NumPy (vectorized); `min_lookback − 1` dòng đầu = `NaN` (không trả giá trị sai).
3. Cache theo khóa `(symbol, id, params, hash dữ liệu)` trong một lần chạy → nhiều Analyzer không tính lặp.
4. Lớp bọc thư viện ngoài (pandas-ta/TA-Lib) nằm sau engine, có thể thay thế.
5. Chỉ báo chỉ dùng dữ liệu đến dòng hiện tại (không `shift(-k)`, không centered window).
6. Chỉ báo tính trên các phiên có giá. Phiên trống không được điền giá.

**Output:** API `indicators.get(id, **params) -> Series/DataFrame`; lệnh `sa indicators list`.

**Tiêu chí chấp nhận**
- [ ] Dòng trước lookback là `NaN` (test cho mọi chỉ báo đã đăng ký – test tham số hóa tự động).
- [ ] **Test truncation**: giá trị chỉ báo tại ngày `t` khi tính trên chuỗi đầy đủ = khi tính trên chuỗi cắt tại `t` (cho mọi chỉ báo).
- [ ] Gọi lặp cùng chỉ báo/tham số → lấy từ cache (đếm số lần tính).
- [ ] Thêm chỉ báo mới chỉ bằng đăng ký hàm.

---

#### F4.02 – Bộ chỉ báo xu hướng
**Truy vết:** FR-402 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F4.01

| Chỉ báo | Tham số mặc định | Đầu ra |
|---|---|---|
| SMA, EMA | `n` (10, 20, 50, 200) | đường MA |
| MACD | 12, 26, 9 | macd, signal, histogram |
| ADX/DMI | 14 | adx, +DI, −DI |
| Parabolic SAR | step 0.02, max 0.2 | sar, hướng |
| Ichimoku | 9, 26, 52 | tenkan, kijun, senkou A/B (**không** dùng chikou dịch lùi và không dịch mây về tương lai khi làm đặc trưng tại `t`) |

**Tiêu chí chấp nhận**
- [ ] So với giá trị tham chiếu (TA-Lib hoặc bảng tính tay) trên dữ liệu mẫu: sai số ≤ 1e-6 (hoặc chênh lệch do khởi tạo EMA được ghi rõ).
- [ ] Ichimoku qua test truncation (bẫy look-ahead phổ biến).

---

#### F4.03 – Bộ chỉ báo động lượng
**Truy vết:** FR-403 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F4.01

| Chỉ báo | Mặc định |
|---|---|
| RSI (Wilder) | 14 |
| Stochastic %K/%D | 14, 3, 3 |
| ROC | 10 |
| CCI | 20 |
| Williams %R | 14 |

**Tiêu chí chấp nhận:** so khớp giá trị tham chiếu; miền giá trị đúng (RSI, Stoch ∈ [0,100]; %R ∈ [−100,0]); xử lý chuỗi giá không đổi (không chia cho 0 → `NaN` hoặc giá trị quy ước, được ghi rõ).

---

#### F4.04 – Bộ chỉ báo biến động
**Truy vết:** FR-404 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F4.01

| Chỉ báo | Mặc định |
|---|---|
| Bollinger Bands (+ bandwidth, %B) | 20, 2σ |
| ATR (Wilder) | 14 |
| Độ lệch chuẩn lợi suất (năm hóa) | 20 |
| Keltner Channel | 20, 2×ATR |
| Donchian Channel | 20 |

**Tiêu chí chấp nhận:** so khớp tham chiếu; ATR dùng `true range` có tính `close_prev`; Donchian tại `t` chỉ dùng tới `t` (và có biến thể “đến t−1” để kiểm breakout).

---

#### F4.05 – Bộ chỉ báo khối lượng
**Truy vết:** FR-405 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F4.01

| Chỉ báo | Mặc định |
|---|---|
| OBV | – |
| MFI | 14 |
| Chaikin A/D | – |
| VWAP theo kỳ (rolling, dựa trên giá điển hình × volume) | 20 |
| Volume ratio = volume / SMA(volume) | 20 |

**Tiêu chí chấp nhận:** so khớp tham chiếu; dùng `adj_volume`; xử lý ngày volume = 0.

---

#### F4.06 – Đặc trưng thống kê
**Truy vết:** FR-406 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F4.01, F1.04

**Đặc trưng:** lợi suất log; skewness/kurtosis rolling; tự tương quan lag 1..k; Hurst exponent (R/S hoặc DFA, cửa sổ ≥ 100); beta và tương quan rolling với VNINDEX; sức mạnh tương đối RS = hiệu suất mã / hiệu suất chỉ số trong n phiên.

**Input bổ sung:** `index_bars` căn ngày với chuỗi mã (chỉ ngày chung).

**Tiêu chí chấp nhận:** test với chuỗi tổng hợp có tính chất biết trước (random walk → Hurst ≈ 0,5; chuỗi trending → > 0,5; mean-reverting → < 0,5, trong dung sai); test truncation.

---

### EPIC E5 – ANALYZER (M5)

#### F5.01 – Khung Analyzer & test chống look-ahead
**Truy vết:** FR-501, FR-502, FR-503, FR-504, NFR-06, R-03 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F4.01, F0.04, F0.07

**Mục tiêu:** Hợp đồng chung + bộ test bắt buộc mà mọi Analyzer phải qua.

**Input:** `AnalysisContext` (dữ liệu ≤ `as_of`), tham số từ cấu hình.

**Hành động**
1. Lớp cơ sở/Protocol `Analyzer` với khai báo bắt buộc: `id`, `version`, `requires` (cột dữ liệu, chỉ báo, `min_lookback`), `horizons` hỗ trợ, schema tham số + mặc định.
2. Runner: với mỗi mã/ngày/horizon → kiểm tra đủ lookback (không đủ → **không** sinh Signal, ghi lý do) → gọi `analyze(ctx)` → validate `Signal`.
3. Chế độ chạy theo lô cho backtest: Analyzer có thể cài `analyze_series(ctx_range)` (vectorized) **nhưng** kết quả phải bằng chạy từng ngày (kiểm bằng test).
4. Cô lập: Analyzer không nhận đối tượng repository/mạng; chặn socket trong test (`pytest-socket`).
5. **Bộ test chung tự động áp dụng cho mọi Analyzer đã đăng ký:**
   - *Truncation test*: Signal tại `t` trên dữ liệu đầy đủ == Signal tại `t` trên dữ liệu cắt tại `t`.
   - *Perturbation test*: thay đổi ngẫu nhiên dữ liệu sau `t` → Signal ≤ `t` không đổi.
   - *Determinism test*: chạy 2 lần cùng seed → kết quả giống hệt.
   - *Schema test*: mọi Signal hợp lệ; `rationale` không rỗng khi `direction ≠ 0`.
   - *No-network test*.
6. Lỗi trong một Analyzer → bắt, ghi log, bỏ qua Analyzer đó cho mã/ngày đó; không làm hỏng Analyzer khác.

**Output:** `core/analyzer.py`, `tests/lookahead/` (test tham số hóa theo registry); `sa analyze --symbols --date [--analyzers]`.

**Tiêu chí chấp nhận**
- [ ] Một Analyzer cố tình dùng `shift(-1)` bị bộ test bắt lỗi.
- [ ] Thêm Analyzer mới → tự động chịu toàn bộ test chung, không cần viết thêm.
- [ ] Analyzer lỗi runtime → các Analyzer khác vẫn ra Signal; lỗi có trong log và `PipelineRun`.

---

#### F5.02 – Analyzer xu hướng (`trend`)
**Truy vết:** FR-510 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F5.01, F4.02

**Input:** giá điều chỉnh; chỉ báo SMA/EMA (fast/slow), MACD, ADX/DMI, Ichimoku; tham số: `fast=20`, `slow=50`, `slope_sessions=5`, `adx_trend=25`, `adx_flat=20`, `dead_zone=0.2`, `swing_window=5` cho đỉnh/đáy, `component_weights` theo từng khung.

**Hành động** – tính các thành phần, mỗi thành phần cho điểm trong [−1, +1]:
1. `ma` – giao cắt & vị trí MA (dùng SMA): trung bình của ba dấu (+1, 0, −1): fast so với slow; giá so với slow; slow hôm nay so với slow của `slope_sessions` phiên trước.
2. `macd`: trung bình của hai dấu: histogram so với 0; histogram so với phiên trước.
3. `dmi` – ADX/DMI: dấu của (+DI − −DI) nhân `m`, với `m = min(ADX / adx_trend, 1)` là **độ mạnh** của xu hướng.
4. `ichimoku`: trung bình của hai dấu: giá so với mây (trong mây là 0); tenkan so với kijun.
5. `dow` – lý thuyết Dow: xác định đỉnh/đáy swing (chỉ dùng swing đã **xác nhận**, tức cách `t` ≥ `swing_window` phiên). So hai đỉnh và hai đáy gần nhất: cả hai cùng cao dần → +1, cùng thấp dần → −1, còn lại hoặc chưa đủ swing → 0.
6. Tổng hợp: `score = Σ w·x / Σ w`, với `x` là điểm thành phần và `w` là trọng số của khung đó. `direction = sign(score)` nếu `|score| ≥ dead_zone`, ngược lại là 0. Mức đồng thuận giữa các thành phần là `g = |Σ w·x| / Σ w·|x|` (bằng 1 khi mọi thành phần cùng chiều).

   | Trường hợp | `strength` | `confidence` |
   |---|---|---|
   | Có hướng | `\|score\|` | `(m + g) / 2` |
   | Không có hướng, ADX < `adx_flat` (nhận định “đi ngang”) | `1 − \|score\| / dead_zone` | `1 − m` |
   | Không có hướng, ADX ≥ `adx_flat` (không có ý kiến) | 0 | 0 |

7. `rationale`: một `Reason` cho mỗi thành phần có tín hiệu; `metadata`: giá trị MA, ADX, mức swing gần nhất (dùng làm hỗ trợ/kháng cự).

**Output:** `Signal` cho mỗi horizon. Trọng số thành phần mặc định, đổi được bằng cấu hình; khung không khai báo thì dùng trọng số bằng nhau:

| Khung | `ma` | `macd` | `dmi` | `ichimoku` | `dow` | Lý do |
|---|---|---|---|---|---|---|
| h5 | 1 | 2 | 1 | 1 | 1 | MACD phản ứng nhanh hơn SMA 20/50 |
| h20 | 2 | 1 | 1 | 1 | 2 | MA dài và chuỗi đỉnh đáy cho biết xu hướng dài hơn |

**Tiêu chí chấp nhận**
- [ ] Chuỗi tổng hợp tăng đều → `direction=+1`, strength cao; giảm đều → −1; đi ngang nhiễu → 0 hoặc strength thấp.
- [ ] Khớp tính tay: `score` = 0,6, `g` = 0,75, ADX = 30 → `strength` = 0,6, `confidence` = 0,875. `score` = 0,1, ADX = 15 → hướng 0, `strength` = 0,5, `confidence` = 0,4.
- [ ] Cùng các điểm thành phần, h5 và h20 cho `score` khác nhau theo đúng trọng số cấu hình.
- [ ] Đỉnh/đáy swing chỉ được dùng sau khi xác nhận (qua truncation test).
- [ ] Qua toàn bộ test chung F5.01.

---

#### F5.03 – Analyzer động lượng / oscillator (`momentum`)
**Truy vết:** FR-511 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F5.01, F4.03, F4.02

**Input:** RSI, Stochastic, CCI; ADX (xác định trạng thái xu hướng/đi ngang); tham số ngưỡng quá mua/bán (70/30, 80/20, ±100), `adx_trend=25`, `swing_window=5`, `divergence_window=60`, `min_strength=0.5`, `overextension_penalty=0.5`, `divergence_confidence=0.5`.

**Hành động**
1. Xác định trạng thái: `trending` (ADX ≥ ngưỡng) hoặc `ranging`.
2. Trạng thái `ranging`: quá bán → +1 (kỳ vọng hồi), quá mua → −1 (mean-reversion). RSI, Stochastic %K và CCI mỗi chỉ báo bỏ một phiếu; hướng là dấu của tổng phiếu.
3. Trạng thái `trending`: không đánh ngược xu hướng; RSI vượt 50 theo hướng xu hướng → tín hiệu tiếp diễn; quá mua trong uptrend **không** sinh −1 (chỉ giảm confidence). Chiều xu hướng lấy theo +DI so với −DI. RSI nằm ngược phía so với xu hướng → không có ý kiến.
4. Phân kỳ: so sánh 2 đáy (đỉnh) swing đã xác nhận của giá và RSI – phân kỳ dương (giá đáy thấp hơn, RSI đáy cao hơn) → +1; âm → −1. Cả hai swing phải nằm trong `divergence_window` phiên gần nhất. Nếu có cả hai loại thì lấy loại có swing mới hơn; nếu trùng phiên thì coi như không có phân kỳ.
5. Tính `strength` và `confidence` từ trạng thái:

   | Trường hợp | `strength` | `confidence` |
   |---|---|---|
   | `ranging`, có hướng | `min_strength + (1 − min_strength) × e` | số chỉ báo cùng hướng / 3 |
   | `trending`, RSI ủng hộ xu hướng tăng | `min((RSI − 50) / (rsi_high − 50), 1)` | `1 − overextension_penalty × n / 3` |
   | `trending`, RSI ủng hộ xu hướng giảm | `min((50 − RSI) / (50 − rsi_low), 1)` | như trên |
   | Không có hướng | 0 | 0 |

   - `e` là trung bình mức vượt ngưỡng (0–1) của các chỉ báo cùng hướng. RSI quá bán: `(rsi_low − RSI) / rsi_low`; RSI quá mua: `(RSI − rsi_high) / (100 − rsi_high)`. Stochastic tính tương tự. CCI: `min((|CCI| − cci_limit) / cci_limit, 1)`.
   - `n` là số chỉ báo đã quá mua trong xu hướng tăng, hoặc quá bán trong xu hướng giảm.
6. Ghép phân kỳ vào kết quả ở bước 5:
   - Trạng thái không cho ý kiến → theo hướng phân kỳ, `strength = min_strength`, `confidence = divergence_confidence`.
   - Cùng hướng → giữ `strength`, `confidence = (confidence + 1) / 2`.
   - Ngược hướng → hai dấu hiệu mâu thuẫn, nên không có ý kiến.
7. Phase 1 dùng cùng một tín hiệu cho h5 và h20.

**Output:** `Signal` + `rationale` (vd. “RSI=28 quá bán trong thị trường đi ngang (ADX=16)”, “Phân kỳ dương RSI”).

**Tiêu chí chấp nhận**
- [ ] Test kịch bản: ranging + RSI < 30 → +1; trending mạnh + RSI > 70 → không ra −1.
- [ ] Khớp tính tay: đi ngang, RSI = 24, %K = 10, CCI = −150 → +1, `e` = 0,4, `strength` = 0,7, `confidence` = 1. Xu hướng tăng, RSI = 65, %K = 85, CCI = 90 → +1, `strength` = 0,75, `confidence` ≈ 0,833.
- [ ] Phân kỳ ngược với tín hiệu của trạng thái → không có ý kiến.
- [ ] Phát hiện phân kỳ trên chuỗi tổng hợp dựng sẵn.
- [ ] Qua test chung F5.01.

---

#### F5.04 – Analyzer biến động & breakout (`volatility_breakout`)
**Truy vết:** FR-512 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F5.01, F4.04

**Input:** Bollinger (bandwidth), ATR, Donchian (đến `t−1`), pivot/đỉnh đáy gần nhất; tham số: `squeeze_percentile` (vd. bandwidth thấp nhất 20% trong 120 phiên), `squeeze_lookback=5`, `breakout_atr_mult=0.25`, `min_strength=0.5`, `base_confidence=0.5`, `squeeze_confidence=0.75`, `swing_window=5`.

**Hành động**
1. Squeeze: bandwidth Bollinger ở percentile thấp → trạng thái “nén”, chưa có hướng (direction 0, metadata đánh dấu).
2. Breakout: `close_t > Donchian_high(t−1)` → +1; `close_t < Donchian_low(t−1)` → −1; còn lại không có ý kiến (`strength = confidence = 0`).
   - `strength = min_strength + (1 − min_strength) × min(x / breakout_atr_mult, 1)`, với `x` là khoảng vượt khỏi dải Donchian chia cho ATR14. Vượt từ `breakout_atr_mult` × ATR trở lên là phá vỡ rõ ràng. ATR bằng 0 → không có ý kiến.
   - `confidence = squeeze_confidence` nếu có ít nhất một phiên “nén” trong `squeeze_lookback` phiên trước `t`; ngược lại là `base_confidence`.
3. Mức hỗ trợ/kháng cự: pivot cổ điển (từ phiên trước), đỉnh/đáy swing gần nhất, dải Donchian → ghi vào `metadata.key_levels` (theo thang giá tại `as_of`, xem F3.03).
4. Volume chưa dùng ở Phase 1 (xác nhận bằng khối lượng thuộc F5.05). Phase 1 dùng cùng một tín hiệu cho h5 và h20.

**Output:** `Signal` + danh sách mức hỗ trợ/kháng cự.

**Tiêu chí chấp nhận**
- [ ] Chuỗi đi ngang hẹp rồi vượt đỉnh → phát hiện squeeze rồi breakout +1.
- [ ] Khớp tính tay: vượt Donchian 0,1 × ATR, không có nén trước đó → `strength` = 0,7, `confidence` = 0,5; có nén trong 5 phiên trước → `confidence` = 0,75.
- [ ] `key_levels` hợp lý: hỗ trợ < giá hiện tại < kháng cự (hoặc ghi rõ khi giá vừa vượt).
- [ ] Qua test chung F5.01.

---

#### F5.05 – Analyzer giá–khối lượng (Wyckoff-lite) (`volume_wyckoff`)
**Truy vết:** FR-513 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F5.01, F4.05, F5.04

**Input:** OBV, MFI, volume ratio, Chaikin A/D, mức breakout từ F4.04 (Analyzer không gọi Analyzer khác – tự tính lại qua Indicator Engine).

**Hành động**
1. Volume spike: volume ratio ≥ ngưỡng (vd. 2×).
2. Xác nhận breakout: breakout giá + volume spike → tín hiệu cùng hướng với confidence cao; breakout không có volume → cảnh báo “breakout yếu”.
3. Phân kỳ OBV/A-D với giá.
4. Giai đoạn tích lũy/phân phối đơn giản: giá đi ngang (biên độ hẹp, ADX thấp) + OBV/A-D tăng → tích lũy (+1 thiên hướng); giảm → phân phối (−1).
5. MFI quá mua/bán làm bộ lọc phụ.

**Output:** `Signal` + `rationale` (vd. “Khối lượng gấp 2,3 lần trung bình 20 phiên xác nhận breakout”).

**Tiêu chí chấp nhận:** test kịch bản cho từng thành phần; qua test chung F5.01; được đánh giá riêng ở F7.05 trước khi đưa vào ensemble mặc định.

---

#### F5.06 – Analyzer mô hình nến & mô hình giá (`patterns`)
**Truy vết:** FR-514 | **Ưu tiên:** C | **Phase:** 2 | **Phụ thuộc:** F5.01

**Input:** OHLC điều chỉnh; xu hướng ngữ cảnh (MA) để phân biệt đảo chiều/tiếp diễn.

**Hành động**
1. Nhận diện nến: engulfing, hammer/shooting star, doji, morning/evening star, harami (định nghĩa định lượng tỷ lệ thân/bóng trong params).
2. Mô hình giá đơn giản: double top/bottom (2 đỉnh/đáy swing đã xác nhận, chênh lệch ≤ x%, phá neckline).
3. **Kiểm thử thống kê bắt buộc**: với mỗi mô hình, đo lợi suất tương lai N phiên sau khi xuất hiện so với phân phối nền (toàn mẫu) – chỉ mô hình có ý nghĩa (qua F7.06) mới được bật mặc định.

**Output:** `Signal`; bảng thống kê hiệu quả từng mô hình (số lần xuất hiện, hit rate, lợi suất TB, p-value).

**Tiêu chí chấp nhận:** unit test nhận diện từng mô hình trên nến dựng sẵn; có báo cáo thống kê hiệu quả trên 5 mã; qua test chung F5.01.

---

#### F5.07 – Analyzer thống kê / định lượng (`quant`)
**Truy vết:** FR-515 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F5.01, F4.06

**Input:** đặc trưng thống kê F4.06; lợi suất; VNINDEX/VN30.

**Hành động** – các thành phần:
1. Hồi quy tuyến tính log-giá trên cửa sổ n: dấu độ dốc + R² (độ tin cậy xu hướng).
2. ADF test (statsmodels) + Hurst → phân loại chế độ: trending (Hurst > 0,55) / mean-reverting (Hurst < 0,45, chuỗi dừng) / random.
3. Z-score giá so với trung bình rolling: ở chế độ mean-reverting, z ≤ −2 → +1, z ≥ 2 → −1.
4. Biến động EWMA/GARCH(1,1) (thư viện `arch`): dự báo biến động → giảm confidence khi biến động dự báo cao (metadata cho regime ở F6.07).
5. Mùa vụ (tháng/ngày trong tuần): chỉ dùng thống kê tính trên dữ liệu ≤ `as_of`; mặc định **tắt** tới khi chứng minh có ý nghĩa.
6. Sức mạnh tương đối vs VNINDEX/VN30.

**Output:** `Signal` + metadata (hurst, adf_pvalue, zscore, sigma_forecast, regime).

**Tiêu chí chấp nhận:** test trên chuỗi tổng hợp có tính chất biết trước; GARCH fit lỗi/không hội tụ → fallback EWMA, không crash; thời gian chạy trong ngân sách NFR-01 (GARCH refit theo chu kỳ, không mỗi ngày nếu quá chậm); qua test chung F5.01.

---

#### F5.08 – Analyzer học máy (`ml_classifier`)
**Truy vết:** FR-516, NFR-02 | **Ưu tiên:** S | **Phase:** 3 | **Phụ thuộc:** F5.01, F6.01, F7.01, F4.06

**Input**
- Ma trận đặc trưng từ M4 tại mỗi ngày (chỉ báo đã chuẩn hóa dạng tỷ lệ/khoảng cách, không dùng giá tuyệt đối).
- Nhãn từ F6.01 theo horizon.
- Cấu hình: loại mô hình (`logistic`, `random_forest`, `lightgbm`), siêu tham số, `refit_every` (vd. 60 phiên), phương pháp calibration (`isotonic`/`sigmoid`), seed.

**Hành động**
1. Huấn luyện **walk-forward**: tại mỗi mốc refit, train trên dữ liệu có nhãn đã biết đầy đủ (nhãn của ngày `d` chỉ dùng được khi `d + N ≤ mốc`), có **purge/embargo** N phiên.
2. Calibration trên tập validation nằm sau train (theo thời gian).
3. Lưu model artifact có version: `data/artifacts/models/{analyzer_id}/{horizon}/{train_end}_{hash}.pkl` + metadata (đặc trưng, tham số, khoảng train, metrics validation, seed).
4. `analyze(ctx)`: nạp model có `train_end` gần nhất **< as_of − N** → dự báo xác suất 3 lớp → `Signal.probs`, `direction = argmax`, `confidence` từ xác suất.
5. `rationale`: top đặc trưng đóng góp (feature importance / SHAP nếu nhẹ).

**Output:** `Signal` có `probs`; artifact model; báo cáo huấn luyện.

**Tiêu chí chấp nhận**
- [ ] Test: không có mẫu train nào có cửa sổ nhãn vượt quá mốc train (kiểm leakage).
- [ ] Calibration curve trên tập validation gần đường chéo hơn bản chưa calibrate (Brier giảm).
- [ ] Cùng dữ liệu + seed → cùng model hash (tái lập).
- [ ] Chạy CPU trong 4 GB RAM (NFR-02).
- [ ] Mô hình sâu (LSTM/Transformer) **ngoài phạm vi** tính năng này.

**Ghi chú:** Khi vận hành, việc huấn luyện lại theo lịch, rào chắn và rollback do F11.03 đảm nhận; model artifact là trạng thái học `kind = ml_model`.

---

#### F5.09 – Analyzer thị trường chung & dòng tiền (`market_context`)
**Truy vết:** FR-517 | **Ưu tiên:** C | **Phase:** 3 | **Phụ thuộc:** F1.04, F1.07

**Input:** VNINDEX/VN30 bars; độ rộng thị trường (số mã tăng/giảm – trong phạm vi dữ liệu có, cần lưu ý chỉ 5 mã thì độ rộng **không có ý nghĩa**, phải lấy từ nguồn chỉ số hoặc mở rộng mã); dòng tiền khối ngoại (nếu F1.07 có).

**Hành động:** xu hướng chỉ số (tái dùng logic trend trên chỉ số), độ rộng, khối ngoại mua/bán ròng tích lũy n phiên → Signal bối cảnh; có thể được Aggregator dùng làm **bộ lọc** (vd. giảm xác suất UP khi thị trường chung downtrend).

**Tiêu chí chấp nhận:** dữ liệu không có → Analyzer tự vô hiệu kèm cảnh báo; qua test chung F5.01.

---

#### F5.10 – Analyzer cơ bản (`fundamental`)
**Truy vết:** FR-518 | **Ưu tiên:** C | **Phase:** 3 | **Phụ thuộc:** F1.07

**Input:** `fundamentals_quarterly` (point-in-time theo `report_date`), giá.

**Hành động:** P/E, P/B so với percentile lịch sử của chính mã (và ngành nếu có); tăng trưởng EPS YoY; ROE; chỉ sinh tín hiệu cho horizon dài nhất đang bật (**h20** trong PoC; h60 nếu được thêm sau) hoặc đóng vai trò bộ lọc.

**Tiêu chí chấp nhận:** chỉ dùng số liệu có `report_date ≤ as_of` (test); không sinh tín hiệu cho h5.

---

#### F5.11 – Analyzer thử nghiệm (Elliott Wave, phương pháp chủ quan)
**Truy vết:** FR-519 | **Ưu tiên:** C | **Phase:** 4 | **Phụ thuộc:** F5.01, F7.05

**Hành động:** cài dưới dạng plugin `experimental`, mặc định tắt; bắt buộc qua cùng bộ test F5.01 và đánh giá F7.05/F7.06.

**Tiêu chí chấp nhận:** có báo cáo đánh giá; quyết định giữ/loại ghi vào tài liệu; không bao giờ nằm trong `core`.

---

### EPIC E6 – TỔNG HỢP & DỰ BÁO (M6)

#### F6.01 – Định nghĩa & sinh nhãn xu thế
**Truy vết:** FR-602, 13.2-(2) (đã chốt v0.5) | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F3.03, F4.04, F3.01

**Mục tiêu:** Một định nghĩa nhãn duy nhất, cấu hình được, dùng chung cho đánh giá, học trọng số, ML.

**Input**
- `adj_close`, ATR14; cấu hình `labels` (giá trị theo quyết định 13.2-2):
  ```yaml
  labels:
    horizons: {h5: 5, h20: 20}   # đã chốt: h5 + h20, không dùng h60 trong PoC
    method: atr            # đã chốt: atr; fixed chỉ dùng để so sánh
    k: 0.5                 # đã chốt: thr = k * ATR14/close * sqrt(N)
    fixed_pct: {h5: 0.03, h20: 0.06}   # khi method = fixed
  ```

**Hành động**
1. Lợi suất tương lai: `r(t, N) = adj_close[t+N] / adj_close[t] − 1` với `t+N` đếm theo **lịch giao dịch** (`add_sessions`, F3.01), không theo số dòng có trong dữ liệu.
2. Ngưỡng `thr(t)`: theo `method` (ATR tính tại `t`, không dùng dữ liệu tương lai cho ngưỡng).
3. Nhãn: `UP` nếu `r > thr`, `DOWN` nếu `r < −thr`, ngược lại `SIDEWAYS`.
4. `N` phiên cuối chưa có tương lai, hoặc phiên đích `t+N` không có giá → nhãn `null` (không được dùng để train/đánh giá).
5. Báo cáo phân phối nhãn theo mã/horizon/năm với `k = 0.5`, để kiểm tra các lớp không quá lệch. Nếu lệch nhiều, đổi `k` là thay đổi model spec: đăng ký thí nghiệm (F11.05), chỉ đánh giá trên dữ liệu phát triển, **không** dùng holdout.

**Output:** Hàm `make_labels(bars, horizon, cfg) -> Series`; báo cáo phân phối nhãn.

**Tiêu chí chấp nhận**
- [ ] Unit test tính tay cho cả 2 phương pháp.
- [ ] `N` dòng cuối là `null`.
- [ ] Phiên đích bị thiếu → nhãn `null`, không lấy phiên kế tiếp thay thế. Một phiên thiếu nằm giữa `t` và `t+N` không làm lệch phiên đích.
- [ ] Nhãn dùng giá điều chỉnh (ngày hưởng quyền không tạo nhãn DOWN giả).
- [ ] Thay đổi `k` chỉ qua cấu hình; đổi `k` hoặc `horizons` → đổi `model_spec_version` (F0.03).
- [ ] Cấu hình mặc định sinh đúng hai horizon `h5`, `h20` với `method: atr`, `k: 0.5`.

---

#### F6.02 – Khung Aggregator & Forecast
**Truy vết:** FR-601, FR-603, FR-607, FR-609, G-05 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F5.01, F0.07

**Input:** danh sách `Signal` cùng `(symbol, as_of_date, horizon)`; `AggregationContext` (cấu hình, trọng số, metadata thị trường).

**Hành động**
1. Gom Signal theo `(symbol, horizon)`; Aggregator plugin trả về phân phối xác suất `(p_up, p_side, p_down)`.
2. Khung chung (áp dụng cho mọi Aggregator):
   - `agreement` = 1 − entropy chuẩn hóa của phân phối hướng giữa các Analyzer, với trọng số hiệu dụng do Aggregator trả về (1 = đồng thuận tuyệt đối). Signal không mang thông tin có trọng số hiệu dụng bằng 0 (F6.03) nên không làm giảm `agreement`.
   - **Nhãn**: `label = argmax(p)` (lớp có `p` cao nhất), `confidence = max(p)`. Nếu nhiều lớp có `p` cao nhất bằng nhau → `label = SIDEWAYS`, `uncertain = true`.
   - **Quy tắc bất định (FR-607)**: nếu số Signal có ý kiến < `min_signals`, hoặc `max(p) < p_min`, hoặc `agreement < agreement_min` → `uncertain = true`. Signal có ý kiến là Signal có trọng số hiệu dụng > 0; không đếm Analyzer bị lỗi, có trọng số 0 hoặc không có ý kiến. Dấu này **không** làm đổi `label`.
   - **Độ tin cậy khi bất định**: `uncertain = true` vì bất kỳ lý do nào → `confidence = min(max(p), p_min)`. `p_up`, `p_side`, `p_down` không đổi.
   - `key_levels`: hợp nhất hỗ trợ/kháng cự từ metadata các Signal, gom các mức gần nhau (trong `x%`), xếp theo khoảng cách tới giá hiện tại, lấy tối đa 3 mỗi phía.
   - `contributions`: với mỗi Analyzer – trọng số, hướng, đóng góp hiệu dụng vào xác suất lớp được chọn (G-05).
3. Gắn `config_version`, `code_version`, `run_id`, `aggregator_id`; lưu qua F2.03.

**Output:** `Forecast` theo đặc tả F0.07.

**Tiêu chí chấp nhận**
- [ ] Xác suất ≥ 0, tổng = 1.
- [ ] Analyzer mâu thuẫn mạnh → `uncertain=true`, `label` vẫn là lớp có `p` cao nhất.
- [ ] Hai lớp có `p` cao nhất bằng nhau (vd. 1 nửa +1, 1 nửa −1 cùng cường độ) → `label=SIDEWAYS`, `uncertain=true`.
- [ ] Thiếu Signal (dưới `min_signals`) → `uncertain=true`, không crash. Chỉ một Analyzer có ý kiến, các Analyzer khác chạy được nhưng im lặng → cũng `uncertain=true`.
- [ ] `uncertain=true` → `confidence ≤ p_min`; `uncertain=false` → `confidence = max(p) ≥ p_min`.
- [ ] Tổng `effective_contribution` khớp với xác suất lớp được chọn (kiểm tra tính nhất quán giải thích).

---

#### F6.03 – Aggregator bỏ phiếu có trọng số (`weighted_vote`)
**Truy vết:** FR-604(a) | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F6.02

**Input:** Signals; trọng số tĩnh `w_i` từ cấu hình (mặc định bằng nhau).

**Hành động**
1. Chuyển mỗi Signal thành vector xác suất `q_i`:
   - Có `probs` → dùng trực tiếp.
   - Không có → `q_i[dir] = 1/3 + (2/3)·s_i·c_i`, phần còn lại chia đều cho 2 lớp kia (`s` = strength, `c` = confidence; `direction=0` ánh xạ lên lớp SIDEWAYS).
2. Đo **lượng thông tin** của từng Signal: `a_i = (max(q_i) − 1/3) / (2/3)`. `a_i = 0` khi `q_i` là vector đều, `a_i = 1` khi chắc chắn hoàn toàn. Với Signal không có `probs`, `a_i = s_i·c_i`.
3. Tổng hợp bằng trọng số hiệu dụng `w_i·a_i`: `p = Σ w_i·a_i·q_i / Σ w_i·a_i`. Signal không mang thông tin có trọng số hiệu dụng bằng 0 nên không làm loãng kết quả.
4. Nếu `Σ w_i·a_i = 0` (không Signal nào mang thông tin) → `p = (1/3, 1/3, 1/3)`; theo quy tắc của F6.02, dự báo là `SIDEWAYS` và `uncertain = true`.
5. Trả về `p`, trọng số hiệu dụng và contributions cho khung F6.02 xử lý nhãn/bất định.

**Output:** Phân phối xác suất + contributions.

**Tiêu chí chấp nhận**
- [ ] Test tính tay với 3 Signal giả.
- [ ] Analyzer có `w=0` không ảnh hưởng kết quả.
- [ ] Thêm một Signal có `s=0` hoặc `c=0` → `p` và `agreement` không đổi. Ví dụ: một Signal (0,8; 0,1; 0,1) cộng một Signal rỗng vẫn cho (0,8; 0,1; 0,1), không phải (0,567; 0,217; 0,217).
- [ ] Mọi Signal đều rỗng → `p` đều, `label=SIDEWAYS`, `uncertain=true`, không chia cho 0.

---

#### F6.04 – Trọng số học từ hiệu quả lịch sử (`weighted_vote` + `learned_walkforward`)
**Truy vết:** FR-604(b) | **Ưu tiên:** M | **Phase:** 2 (cấu trúc sẵn từ Phase 1) | **Phụ thuộc:** F6.03, F7.01, F6.01

**Input:** Lịch sử Signal của từng Analyzer + nhãn đã biết **đến mốc refit**; cấu hình: thước đo (log-loss / Brier / balanced accuracy), cửa sổ học (expanding hoặc rolling M phiên), `refit_every`, hệ số co về trọng số đều (`shrinkage` λ), trọng số tối thiểu/tối đa.

**Hành động**
1. Tại mỗi mốc refit `T`: lấy các cặp (Signal, nhãn) có `as_of + N ≤ T` (purge), tính hiệu quả từng Analyzer theo horizon.
2. Chuyển hiệu quả thành trọng số: vd. `w_i ∝ max(0, skill_i)` với `skill = 1 − Brier_i / Brier_baseline`; co về đều: `w = (1−λ)·w_learned + λ·w_equal`; chuẩn hóa.
3. Lưu bảng trọng số theo `(T, horizon, analyzer_id)`; tại `as_of` dùng bộ trọng số có `T ≤ as_of` gần nhất.

**Output:** Bảng `aggregator_weights`; trọng số dùng trong Forecast và hiển thị trong báo cáo.

**Tiêu chí chấp nhận**
- [ ] Test leakage: trọng số tại `T` không dùng nhãn nào có cửa sổ vượt `T`.
- [ ] Analyzer “nhiễu ngẫu nhiên” giả lập nhận trọng số ≈ tối thiểu; Analyzer “có thông tin” giả lập nhận trọng số cao hơn.
- [ ] So sánh backtest: learned vs equal weights được báo cáo (F7.02).

**Ghi chú:** `Brier_baseline` là Brier của dự báo theo phân phối lớp của dữ liệu học (climatology). Bảng `aggregator_weights` là trạng thái học (`LearnedState.kind = weights`, FR-1108), không nằm trong cấu hình. Khi vận hành, lịch tái học, rào chắn và rollback do F11.03 đảm nhận, dùng chung mã nguồn với backtest.

---

#### F6.05 – Giải thích bằng ngôn ngữ tự nhiên
**Truy vết:** FR-608, G-05, NFR-12 | **Ưu tiên:** M | **Phase:** 2 | **Phụ thuộc:** F6.02

**Input:** `Forecast` + các `Signal` (`rationale` dạng `Reason{code, values}`); file mẫu câu theo ngôn ngữ `locales/vi.yaml`, `locales/en.yaml`. Song ngữ: sinh giải thích cho **cả hai** ngôn ngữ và lưu cùng Forecast, để dashboard chuyển ngôn ngữ không cần tính lại và nội dung không đổi khi template được sửa sau này.

**Hành động**
1. Mỗi `Reason.code` có template, vd. `MA_CROSS_UP: "MA{fast} cắt lên MA{slow}"`, `RSI_LEVEL: "RSI={rsi:.0f}{state}"`.
2. Chọn tối đa K lý do có đóng góp lớn nhất **cùng hướng** + tối đa M lý do **ngược hướng** (“Tuy nhiên: …”) để minh bạch mâu thuẫn.
3. Ghép câu tóm tắt: xu thế, xác suất, độ tin cậy, mức hỗ trợ/kháng cự, lý do; thêm cảnh báo nếu `uncertain`.
4. Thiếu template cho một `code` → dùng `Reason.text` mặc định + log cảnh báo (không crash).

**Output:** Chuỗi giải thích (vd. *“VCB – ngắn hạn 5 phiên: TĂNG (xác suất 58%, tin cậy trung bình). MA20 cắt lên MA50, ADX=28, RSI=62 chưa quá mua, khối lượng xác nhận. Tuy nhiên: thị trường chung đi ngang. Hỗ trợ 88.500 – kháng cự 93.000.”*).

**Tiêu chí chấp nhận**
- [ ] Mọi `Reason.code` do các Analyzer phát ra đều có template tiếng Việt (test liệt kê code ↔ template).
- [ ] Mọi `Reason.code` có template ở **cả** `vi.yaml` và `en.yaml`; thiếu một bản → test thất bại.
- [ ] Mỗi Forecast có giải thích ở cả hai ngôn ngữ; ngôn ngữ hiển thị mặc định đổi được qua cấu hình.
- [ ] Giải thích luôn nhất quán với `label` (không có câu “TĂNG” khi label là DOWN – test).

---

#### F6.06 – Stacking / meta-model (`stacking`)
**Truy vết:** FR-605 | **Ưu tiên:** S | **Phase:** 3 | **Phụ thuộc:** F6.04, F5.08

**Input:** Đặc trưng = đầu ra các Analyzer (direction×strength×confidence hoặc probs) + đặc trưng regime; nhãn F6.01.

**Hành động:** Meta-model đơn giản (logistic regression đa lớp có regularization) huấn luyện walk-forward với purge/embargo như F5.08; calibrate; lưu artifact có version.

**Tiêu chí chấp nhận:** test leakage; so sánh với F6.03/F6.04 trên cùng giai đoạn walk-forward; chỉ trở thành mặc định nếu tốt hơn có ý nghĩa (F7.06).

---

#### F6.07 – Trọng số theo chế độ thị trường (`regime_aware`)
**Truy vết:** FR-606 | **Ưu tiên:** S | **Phase:** 3 | **Phụ thuộc:** F6.04, F5.07

**Input:** Bộ nhận diện regime tại `as_of` (ADX, Hurst, biến động dự báo, xu hướng VNINDEX) → `trending_up` / `trending_down` / `ranging` / `high_vol`.

**Hành động**
1. Bộ nhận diện regime là hàm thuần, point-in-time.
2. Trọng số theo regime: (a) quy tắc cấu hình (vd. `ranging`: tăng oscillator, giảm trend; `trending`: ngược lại), hoặc (b) học trọng số riêng cho từng regime theo F6.04 (cần đủ mẫu mỗi regime – nếu ít hơn ngưỡng → dùng trọng số chung).
3. Ghi regime vào `Forecast.metadata` và giải thích.

**Tiêu chí chấp nhận:** test bộ nhận diện trên chuỗi tổng hợp; regime ít mẫu → fallback trọng số chung; so sánh backtest với F6.04.

---

#### F6.08 – Hiệu chỉnh xác suất Forecast (`calibrator`)
**Truy vết:** FR-610, G-03, G-05 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F6.02, F6.01, F7.01

**Mục tiêu:** Khi báo cáo ghi “xác suất 58%”, lớp đó thực tế phải xảy ra khoảng 58% số lần.

**Input:** Lịch sử (xác suất thô từ Aggregator, nhãn F6.01) theo horizon đến mốc tái học; cấu hình:
```yaml
calibration:
  method: temperature     # temperature | isotonic | sigmoid
  min_samples: 500        # dưới ngưỡng → không hiệu chỉnh
```

**Hành động**
1. Walk-forward: tại mốc `T` chỉ dùng cặp có `as_of + N ≤ T − embargo`.
2. Hiệu chỉnh 3 lớp. Mặc định *temperature scaling* (1 tham số, ổn định khi ít mẫu); `isotonic` chỉ dùng khi mẫu lớn.
3. Áp dụng ngay sau Aggregator, **trước** quy tắc bất định của F6.02, để nhãn và `confidence` dựa trên xác suất đã hiệu chỉnh.
4. Chưa đủ mẫu → giữ xác suất thô, `calibrated = false`; báo cáo gọi là “điểm tin cậy”.
5. Calibrator là trạng thái học `kind = calibrator`, được tái học và kiểm soát bởi F11.03.

**Output:** Forecast có xác suất đã hiệu chỉnh và cờ `calibrated`; reliability diagram trước/sau trong báo cáo backtest.

**Tiêu chí chấp nhận**
- [ ] Test leakage: không cặp nào có `as_of + N > T − embargo`.
- [ ] Trên tập validation (nằm sau train theo thời gian), ECE và Brier sau hiệu chỉnh không tệ hơn trước.
- [ ] `calibrated = false` → báo cáo không dùng chữ “xác suất” (test template).

---

### EPIC E7 – BACKTEST & KIỂM ĐỊNH (M7)

#### F7.01 – Engine backtest walk-forward
**Truy vết:** FR-701, FR-702, FR-711, G-06, NFR-04, mục 12.3 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F6.01, F6.02, F5.01

**Input**
- Danh sách mã lấy từ `universe`. Ngày bắt đầu dữ liệu lấy từ `analysis.history_start` (2015-01-01); hai năm đầu chỉ để khởi động, không chấm.
- Cấu hình `backtest`, các khóa chính (đầy đủ ở [config.md](../specs/001-trend-forecast-poc/contracts/config.md)):
  ```yaml
  backtest:
    test_windows:
      first: 2017-01-01          # ngày đầu của cửa sổ kiểm tra đầu tiên
      last: 2026-12-31
      length_months: 6
      locked_from: 2025-01-01    # các cửa sổ từ mốc này bị khóa (holdout)
    window: expanding            # expanding | rolling
    min_train_sessions: 400      # trước cửa sổ đầu tiên chỉ có 499 phiên
    refit_every: 20              # phiên
    embargo: auto                # = max horizon
    seed: 20261219
  ```
- Cờ CLI `--open-holdout` (mặc định **không**): mở đúng **một** cửa sổ khóa, là cửa sổ sớm nhất chưa mở. Lần chạy này chỉ gồm cửa sổ vừa mở.

**Hành động**
1. Chuẩn bị dữ liệu một lần (bars điều chỉnh, chỉ báo – đã đảm bảo không look-ahead bởi F4.01).
2. Chia thời gian thành các cửa sổ kiểm tra nối tiếp, không chồng nhau (`requirements.md` mục 12.3). Với cấu hình trên có 16 cửa sổ dùng lại được (2017–2024) và 4 cửa sổ khóa (2025–2026). Mặc định chỉ chạy các cửa sổ không khóa. Dữ liệu trước mỗi cửa sổ được dùng để học và chọn tham số, chia train/validation theo thời gian.
3. Lặp theo thời gian: tại mỗi ngày `t` → tạo `AnalysisContext(≤ t)` → chạy Analyzer → Aggregator (với trọng số/model có mốc refit ≤ t, đã purge/embargo) → `Forecast`.
4. Ghép Forecast với nhãn thực (F6.01) để đánh giá. Chuỗi giá tính nhãn chỉ điều chỉnh bằng sự kiện đến ngày cắt dữ liệu, nên sự kiện mới không làm đổi kết quả cũ. Dự báo có phiên đích `t + N` rơi vào cửa sổ còn khóa thì không được chấm.
5. Ghi nhận **mỗi lần mở cửa sổ khóa** vào bảng `holdout_usage` (cửa sổ, thí nghiệm, lần chạy, thời điểm, config_version) và in cảnh báo. Cửa sổ đã mở được coi là đã dùng và chuyển sang nhóm dùng lại được.
6. Lưu `BacktestRun`: `run_id`, snapshot cấu hình, code version (git hash + dirty), seed, phiên bản thư viện (từ lockfile), khoảng thời gian, đường dẫn artifact.
7. Song song theo mã (multiprocessing) nếu cần để đạt NFR-01; kết quả không phụ thuộc thứ tự thực thi.

**Output:** Bảng dự báo backtest (`data/artifacts/backtests/<run_id>/forecasts.parquet`), `BacktestRun`, đầu vào cho F7.02–F7.04.

**Tiêu chí chấp nhận**
- [ ] Chạy 2 lần cùng cấu hình + seed → file kết quả **giống hệt** (so checksum) (nghiệm thu Phase 1 (d)).
- [ ] Không có điểm dữ liệu nào trong các cửa sổ khóa được dùng khi không có `--open-holdout`, kể cả để tính nhãn (test).
- [ ] `--open-holdout` mở đúng cửa sổ khóa sớm nhất chưa mở, ghi lại lần mở, và báo số cửa sổ khóa còn lại.
- [ ] Các cửa sổ không chồng nhau; cửa sổ cuối chưa đủ 6 tháng vẫn chạy và ghi độ dài thực.
- [ ] Embargo đúng: mẫu train cho mốc refit `T` có `as_of + N ≤ T − embargo`.
- [ ] 10 năm × 5 mã × 1 cấu hình < 15 phút trên VPS 2 vCPU/4 GB (NFR-01).
- [ ] Một mã lỗi → các mã khác vẫn hoàn tất, run đánh dấu `partial`.

---

#### F7.02 – Chỉ số đánh giá dự báo
**Truy vết:** FR-703, G-03 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F7.01

**Input:** Bảng (forecast, nhãn thực) theo mã/horizon/ngày.

**Hành động** – tính theo **từng mã**, **gộp**, theo **horizon**, theo **cửa sổ kiểm tra**, theo **năm/regime**:
1. Accuracy 3 lớp; **balanced accuracy**; precision/recall/F1 từng lớp; confusion matrix.
2. **Tỷ lệ đúng hướng** (directional accuracy) = trong các forecast có `label ∈ {UP, DOWN}`, tỷ lệ có nhãn thực **trùng với hướng đó**. Giá đi đúng chiều nhưng chưa vượt ngưỡng là sai. Luôn báo cáo cùng:
   - **coverage** = tỷ lệ forecast là UP/DOWN;
   - **tỷ lệ nền** của chính các hướng đã dự báo = tần suất nhãn UP và DOWN trong cùng khoảng thời gian, lấy trung bình theo số forecast UP và DOWN. Ví dụ: 60% forecast có hướng là UP, 40% là DOWN; nhãn UP chiếm 25%, nhãn DOWN chiếm 22% → tỷ lệ nền = 0,6 × 25% + 0,4 × 22% = 23,8%.
3. Brier score (đa lớp), log-loss.
4. Calibration curve (reliability diagram) + ECE.
5. Hit-rate theo bucket độ tin cậy (vd. 0,4–0,5 / 0,5–0,6 / …). Chia bucket theo `max(p)`, không theo `confidence`, vì `confidence` của dự báo `uncertain` đã bị chặn trên (F6.02).
6. Khoảng tin cậy 95% cho các chỉ số chính bằng **block bootstrap** (độ dài block ≥ horizon) – vì nhãn chồng lấn.
7. **Hai chỉ số chính** để kết luận (G-03): (1) chênh lệch balanced accuracy so với từng baseline; (2) chênh lệch tỷ lệ đúng hướng so với tỷ lệ nền. Bootstrap lấy khối ngày chung cho cả 5 mã, vì các mã tương quan cao.
8. Mọi chỉ số tính trên **tất cả** forecast đã có nhãn, gồm cả `uncertain = true`. Thêm bảng tách riêng nhóm chắc chắn và không chắc chắn, chỉ để tham khảo.
9. Ghi chú: với h20, mẫu liên tiếp chồng lấn ⇒ báo thêm số mẫu “hiệu dụng” ≈ số phiên / N.

**Output:** `metrics.json` + bảng trong báo cáo F7.04.

**Tiêu chí chấp nhận**
- [ ] Unit test với dữ liệu nhỏ tính tay (confusion matrix, Brier, balanced accuracy).
- [ ] Tỷ lệ đúng hướng luôn đi kèm coverage và tỷ lệ nền trong mọi đầu ra.
- [ ] Forecast UP có giá tăng nhưng chưa vượt ngưỡng (nhãn thực SIDEWAYS) → tính là sai.
- [ ] Cửa sổ không có forecast UP/DOWN nào → ghi “không tính được”, không ghi 0%.
- [ ] Có khoảng tin cậy cho hai chỉ số chính và cho accuracy/Brier, theo mã và gộp.

---

#### F7.03 – Baseline so sánh
**Truy vết:** FR-706, G-03 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F7.01

**Baseline (cài như Aggregator/predictor giả, chạy qua cùng engine & cùng chỉ số):**

| Baseline | Định nghĩa |
|---|---|
| `random` | Lấy mẫu nhãn theo phân phối lớp của **tập train** (seed cố định) |
| `majority` | Luôn dự báo lớp phổ biến nhất trong tập train tại mốc refit |
| `persistence` | Nhãn dự báo tại `t` = nhãn thực **đã biết gần nhất** (tức nhãn của `t − N`, vì nhãn của các ngày sau chưa biết tại `t`) |
| `buy_hold` | Luôn dự báo `UP` (tương ứng nắm giữ) |
| `climatology` | Xác suất mỗi lớp = tần suất lớp đó trong tập train tại mốc refit. Là mốc so sánh cho **Brier**, vì các baseline trên chỉ đưa ra một nhãn nên có Brier rất kém. Nhãn dự báo của nó trùng với `majority` |
| `vn30_hold` | Luôn `UP` theo xu thế chỉ số VN30 – dùng cho so sánh chiến lược ở F7.07 (Phase 4). Thiếu chỉ số thì dùng quỹ `E1VFVN30` và ghi rõ đây là quỹ |

**Tiêu chí chấp nhận**
- [ ] Baseline dùng đúng cùng khoảng thời gian/mã/nhãn như mô hình.
- [ ] `persistence` và `climatology` không dùng nhãn chưa biết tại `t` (test).
- [ ] Báo cáo có bảng mô hình vs từng baseline, kèm chênh lệch, khoảng tin cậy và số cửa sổ mà mô hình tốt hơn.
- [ ] Phase 1: Brier chỉ để tham khảo, không dùng để kết luận, vì điểm tin cậy chưa được hiệu chỉnh.

---

#### F7.04 – Báo cáo backtest tái lập & cảnh báo bias
**Truy vết:** FR-710, FR-711, mục 1.4, R-06, R-09, 12.2 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F7.02, F7.03

**Input:** `BacktestRun`, metrics, baseline, metadata dữ liệu (nguồn, độ dài, kết quả đối chiếu, sự kiện).

**Hành động** – sinh báo cáo Markdown/HTML gồm:
1. Thông tin tái lập: `run_id`, config_version + snapshot, git hash, seed, phiên bản thư viện, lệnh chạy lại. Lệnh này nêu rõ khoảng cửa sổ và không bao giờ có `--open-holdout`, để chạy lại không mở thêm cửa sổ khóa.
2. Dữ liệu: mã, khoảng ngày thực tế từng mã, nguồn, kết quả kiểm tra chất lượng/đối chiếu.
3. Kết quả: bảng chỉ số theo cửa sổ, theo mã và gộp; so với baseline; confusion matrix; calibration plot; hit-rate theo confidence; biểu đồ theo năm.
4. **Khối cảnh báo bắt buộc** (không tắt được):
   - Survivorship bias: “5 mã là thành viên VN30 hiện tại; không dùng thành phần rổ theo thời điểm” (hoặc ngược lại nếu có dữ liệu).
   - Mẫu lệch ngành (3/5 ngân hàng), 5 mã tương quan cao, không suy rộng.
   - Dữ liệu chỉ từ một nguồn (CafeF), chưa đối chiếu với nguồn độc lập (Phase 1).
   - Số sự kiện doanh nghiệp chưa xác minh (F1.05).
   - Số cửa sổ khóa đã mở và còn lại; số biến thể đã thử trên các cửa sổ dùng lại, của thí nghiệm và của toàn dự án (F11.05).
   - Mã bị bỏ qua hoặc bị lỗi trong lần chạy.
   - Disclaimer mục 1.4.
5. Kết luận tự động trung lập cho từng baseline và từng khung, là một trong ba loại: “tốt hơn”, “không tốt hơn”, “chưa đủ dữ liệu để kết luận”. Định nghĩa và quy tắc quyết định theo h5 nằm ở `requirements.md` mục 11. Bước tiếp theo chỉ được nêu khi lần chạy đủ mọi mã và đủ các cửa sổ trước mốc khóa. Không diễn giải quá mức; “không có edge” là kết luận hợp lệ.

**Output:** `data/artifacts/backtests/<run_id>/report.md|html` + hình PNG.

**Tiêu chí chấp nhận**
- [ ] Báo cáo thiếu khối cảnh báo → test thất bại.
- [ ] Mỗi loại kết luận có test với khoảng tin cậy cho trước, gồm trường hợp một chỉ số tốt hơn còn chỉ số kia chưa rõ → “chưa đủ dữ liệu để kết luận”.
- [ ] Từ thông tin trong báo cáo có thể chạy lại và ra cùng kết quả.
- [ ] Biểu đồ hiển thị được offline (ảnh nhúng hoặc file đi kèm).

---

#### F7.05 – Đánh giá từng Analyzer & ablation
**Truy vết:** FR-708 | **Ưu tiên:** M | **Phase:** 2 | **Phụ thuộc:** F7.02

**Input:** Danh sách Analyzer bật; cấu hình backtest.

**Hành động**
1. **Riêng lẻ**: mỗi Analyzer được đánh giá như một predictor độc lập (Signal → xác suất theo F6.03) qua F7.02.
2. **Ablation**: ensemble đầy đủ so với ensemble bỏ đi từng Analyzer (leave-one-out) → Δ chỉ số (Brier, balanced accuracy, directional accuracy@coverage).
3. Tương quan giữa Signal các Analyzer (phát hiện trùng thông tin).
4. Tái dùng kết quả Signal đã tính (không chạy lại Analyzer cho mỗi biến thể ablation).

**Output:** Bảng xếp hạng Analyzer, bảng Δ ablation có khoảng tin cậy, heatmap tương quan; lệnh `sa backtest --ablation`.

**Tiêu chí chấp nhận:** Analyzer ngẫu nhiên giả lập có Δ ≈ 0 hoặc âm; báo cáo chỉ rõ Analyzer đóng góp âm (ứng viên loại); thời gian chạy hợp lý nhờ tái dùng Signal.

---

#### F7.06 – Kiểm định ý nghĩa thống kê
**Truy vết:** FR-707, G-03, R-02, R-09 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F7.02

**Input:** Chuỗi kết quả theo ngày của mô hình và baseline (đúng/sai, Brier từng mẫu).

**Hành động**
1. **Block bootstrap** (moving/stationary block, độ dài ≥ horizon) cho chênh lệch chỉ số mô hình − baseline → khoảng tin cậy, p-value.
2. **Permutation test**: hoán vị khối nhãn để tạo phân phối null.
3. Tính đến tương quan giữa 5 mã: bootstrap theo **khối ngày chung cho cả 5 mã** (lấy cùng các ngày cho mọi mã), không coi 5 mã là độc lập.
4. Khi so nhiều biến thể/Analyzer: điều chỉnh đa kiểm định (Holm/Benjamini–Hochberg) và ghi số biến thể đã thử.
5. Diebold–Mariano (tùy chọn) cho so sánh hàm mất mát.

**Output:** Bảng p-value/khoảng tin cậy trong báo cáo backtest.

**Tiêu chí chấp nhận:** test với predictor ngẫu nhiên → không có ý nghĩa (tỷ lệ dương tính giả ≈ α qua mô phỏng); predictor có tín hiệu cài sẵn → phát hiện được; seed cố định → tái lập.

---

#### F7.07 – Mô phỏng chiến lược & mô hình chi phí
**Truy vết:** FR-704, FR-705, FR-706, FR-1110, C-05, 13.2-(9) | **Ưu tiên:** S | **Phase:** 4, được làm trước trên 5 mã pilot theo ngoại lệ ở `requirements.md` mục 11 | **Phụ thuộc:** F7.01, F11.05

Yêu cầu và tình huống ngoại lệ: [brief của spec 004](../specs/004-vn30-scaleup-release/brief.md), User Story 2.

**Input:**
- Forecast từ backtest, chỉ trên các cửa sổ dùng lại được.
- Quy tắc chiến lược và vốn ban đầu trong cấu hình, ví dụ mua khi `UP`, thoát khi `DOWN` hoặc hết horizon. Quy tắc phải được đăng ký thí nghiệm trước khi chạy.
- `market_rules`: phí mua/bán, thuế bán, lô, biên độ, T+. Lô, biên độ, thuế và T+ có **ngày hiệu lực** kèm văn bản nguồn.
- Quy tắc rủi ro: mức cắt lỗ theo ATR, tỷ trọng tối đa mỗi mã và mỗi ngành.
- Slippage và giới hạn mỗi lệnh theo tỷ lệ của giá trị giao dịch bình quân.

**Hành động**
1. Từ chối chạy nếu quy tắc chưa được đăng ký thí nghiệm. Mỗi biến thể được đếm vào số biến thể đã thử.
2. Mô phỏng theo **giá gốc**: tín hiệu tại `t` → đặt lệnh khớp ở giá mở cửa `t+1` (không khớp ở giá đóng cửa `t`).
3. Chỉ mua rồi bán, không bán khống. `DOWN` chỉ dùng để thoát vị thế hoặc đứng ngoài.
4. Không dùng `confidence` để chọn lệnh hay tăng tỷ trọng khi điểm này chưa được hiệu chỉnh (F6.08).
5. Không khớp được khi giá mở cửa = trần (mua) / sàn (bán) (quy tắc đơn giản hóa, cấu hình được).
6. Áp lô, biên độ, thuế và T+ có hiệu lực tại ngày khớp; không bán trước khi hàng về.
7. Cắt lỗ:
   - Giá mở cửa đã nhảy qua mức cắt lỗ thì khớp ở giá mở cửa.
   - Hàng chưa về hoặc giá ở sàn thì chờ phiên bán được đầu tiên.
   - Không biết giá chạm mức nào trước trong phiên thì tính theo trường hợp xấu hơn.
   - Qua ngày không hưởng quyền thì điều chỉnh mức cắt lỗ theo hệ số giá của ngày đó, để không cắt lỗ giả.
8. Lệnh vượt tỷ trọng tối đa hoặc giới hạn thanh khoản thì giảm khối lượng hoặc bỏ, có ghi lý do.
9. Áp phí, thuế, slippage; chạy ở ít nhất ba mức chi phí.
10. Đang giữ cổ phiếu qua ngày hưởng quyền: có sự kiện thật thì cộng đúng tiền hoặc số cổ phiếu; chỉ có hệ số suy ra thì dùng lợi suất điều chỉnh và ghi rõ là gần đúng.
11. Chạy so sánh có và không có quản trị rủi ro, có và không có bộ lọc xu hướng VN-Index.
12. Tính chỉ số: tổng lợi nhuận, CAGR, Sharpe, Sortino, max drawdown, win rate, profit factor, số lệnh, turnover, thời gian nắm giữ TB; tách theo năm và theo ngành.
13. So với mua và giữ từng mã, mua và giữ cả nhóm mã, và `vn30_hold`; kèm khoảng tin cậy 95% của chênh lệch so với mua và giữ.
14. Ghi quyết định theo “Quy tắc quyết định sau mô phỏng” ở `requirements.md` mục 11.

**Output:** Đường equity, nhật ký lệnh (gồm lý do không khớp hoặc bị giảm khối lượng), bảng chỉ số và quyết định trong báo cáo.

**Tiêu chí chấp nhận**
- [ ] Unit test từng quy tắc (lô, T+, trần/sàn, phí/thuế, cắt lỗ, tỷ trọng, thanh khoản) với kịch bản tính tay.
- [ ] Có test với hai lệnh nằm ở hai phía của một ngày đổi luật; mỗi lệnh dùng đúng luật của ngày đó.
- [ ] Quy tắc chưa đăng ký, hoặc quy tắc dùng `confidence` chưa hiệu chỉnh, thì bị từ chối.
- [ ] Không mở cửa sổ khóa; chạy lại cho kết quả giống hệt.
- [ ] Chi phí thay đổi được qua cấu hình; báo cáo nêu rõ các giả định đơn giản hóa.
- [ ] Mức lợi nhuận không phải tiêu chí chấp nhận.

---

#### F7.08 – Độ nhạy tham số & cảnh báo overfitting
**Truy vết:** FR-709, R-02 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F7.01

**Input:** Lưới tham số (vd. `fast ∈ {10,20,30}`, `slow ∈ {50,100}`, `k ∈ {0.3,0.5,0.8}`) – chỉ chạy trên vùng phát triển.

**Hành động**
1. Chạy backtest cho lưới (tái dùng dữ liệu/chỉ báo; song song).
2. Heatmap chỉ số theo tham số; đánh giá **độ ổn định** (vùng tốt rộng hay đỉnh nhọn đơn lẻ).
3. Cảnh báo overfitting: tỷ lệ số tham số tự do / số mẫu hiệu dụng; chênh lệch in-sample vs out-of-sample (validation) vượt ngưỡng; tổng số cấu hình đã thử (ghi vào báo cáo cho F7.06).

**Output:** Báo cáo độ nhạy; cảnh báo.

**Tiêu chí chấp nhận:** không bao giờ chạm các cửa sổ khóa; mọi lần chạy lưới được ghi nhận số biến thể; cảnh báo xuất hiện khi chênh lệch IS/OOS vượt ngưỡng.

---

#### F7.09 – Chấm điểm dự báo đáo hạn (forward test)
**Truy vết:** FR-712, FR-904, FR-1101, FR-1102, nghiệm thu Phase 2 (e), Phase 3 (b) | **Ưu tiên:** M | **Phase:** 2 | **Phụ thuộc:** F2.03, F6.01, F7.03, F9.01

**Mục tiêu:** Vòng 1 của vòng lặp – mỗi ngày tự động biến các dự báo vừa đáo hạn thành dữ liệu đánh giá OOS thật.

**Input:** `forecasts`, `signals` đã lưu; `adjusted_bars` mới nhất; `label_rule` và `ref_close` lưu trong Forecast; sự kiện doanh nghiệp.

**Hành động**
1. Bước `evaluate` của pipeline: tìm forecast và signal có `as_of + N` phiên ≤ ngày dữ liệu mới nhất mà chưa có outcome. Dự báo thật đã tích lũy từ Phase 1 được chấm ở lần chạy đầu. Mỗi ngày h5 đáo hạn dự báo của 5 phiên trước, h20 của 20 phiên trước.
2. Lợi suất thực = `adj_close[t+N] / adj_close[t] − 1`, cả hai giá điều chỉnh theo **cùng** bộ sự kiện đã biết tại ngày chấm, để sự kiện trong cửa sổ `(t, t+N]` không tạo nhãn DOWN giả. So `adj_close[t]` (quy đổi theo hệ số) với `ref_close` để phát hiện dữ liệu quá khứ bị sửa.
3. Nhãn thực dùng `label_rule.thr` **đã lưu trong Forecast**, không tính lại ngưỡng.
4. Trạng thái: `ok`; `unevaluable` (mã tạm ngừng, thiếu dữ liệu); `suspect` (có `Q_PRICE_JUMP` hoặc nghi thiếu sự kiện trong cửa sổ, hoặc dữ liệu quá khứ bị sửa vượt ngưỡng). Chỉ `ok` vào thống kê chính.
5. Ghi `forecast_outcomes` và `signal_outcomes` (mỗi Analyzer: `hit`, Brier của vector `q_i` theo F6.03), kèm `data_snapshot`.
6. **Baseline sống** (FR-1102): với cùng (mã, ngày), tính dự báo các baseline F7.03 tại `t` chỉ từ thông tin ≤ `t`, chấm điểm như trên, ghi `baseline_outcomes`.
7. Không đưa vào thống kê chính: forecast không phải “bản dùng để chấm” (dự báo thật đầu tiên của mỗi khóa, F2.03); `role = challenger` (thống kê riêng cho F11.04).
8. Cần chấm lại do dữ liệu bị sửa → ghi bản outcome mới có `supersedes`, không sửa bản cũ.

**Output:** Bảng `forecast_outcomes`, `signal_outcomes`, `baseline_outcomes`; đầu vào cho F11.01.

**Tiêu chí chấp nhận**
- [ ] Idempotent: chạy lại cùng ngày không tạo outcome trùng.
- [ ] Cổ tức cổ phiếu trong cửa sổ `(t, t+N]` không làm nhãn thực thành DOWN (test fixture).
- [ ] Đổi `labels.k` sau khi dự báo đã lưu → outcome của dự báo cũ vẫn dùng ngưỡng cũ.
- [ ] Mã tạm ngừng → `unevaluable`; dự báo có `live_eligible = false` và challenger không vào thống kê chính.
- [ ] Một khóa có 3 bản dự báo → chỉ bản thật đầu tiên vào thống kê chính.
- [ ] Baseline sống không dùng thông tin sau `t` (test chống look-ahead như F7.03).
- [ ] Thống kê tách theo `model_spec_version`, không theo `learned_state_version`.

---

### EPIC E8 – PHÂN PHỐI KẾT QUẢ (M8)

#### F8.01 – CLI
**Truy vết:** FR-801 | **Ưu tiên:** M | **Phase:** 1 (mở rộng dần) | **Phụ thuộc:** các tính năng tương ứng

**Danh sách lệnh** (tên chương trình `sa`, dùng Typer/Click):

| Lệnh | Mục đích | Tham số chính |
|---|---|---|
| `sa config validate` / `show` | F0.03 | `--config` |
| `sa plugins list` | F0.04 | `--kind` |
| `sa db migrate` / `status` | F2.01 | |
| `sa ingest` | F1.03 | `--symbols`, `--mode backfill\|incremental`, `--from`, `--to`, `--file` (nạp tay), `--dry-run` |
| `sa reprocess` | F2.02 | `--source`, `--symbols` |
| `sa reconcile` | F1.06 (Phase 2) | `--symbols`, `--sources`, `--from`, `--to` |
| `sa quality` | F3.02 | `--symbols`, `--from`, `--to` |
| `sa adjust` | F3.03 | `--symbols`, `--suggest` |
| `sa indicators list` | F4 | |
| `sa analyze` | F5/F6 | `--symbols`, `--date` (mặc định: phiên gần nhất), `--horizons`, `--analyzers` |
| `sa backtest` | F7 | `--config`, `--experiment`, `--from`, `--to`, `--open-holdout`, `--ablation`, `--grid` |
| `sa report` | F7.04 / F8.02 / F11.06 | `--type daily\|weekly\|review\|backtest`, `--date`, `--run-id`, `--format md\|html` |
| `sa run daily` | F9.01 | `--date` |
| `sa run auto` | F9.02 (tự xét có việc cần làm không rồi chạy, dành cho bộ lập lịch) | |
| `sa schedule install\|remove\|status` | F9.02 (tác vụ của Windows Task Scheduler) | |
| `sa health` | F10.03 | `--since` |
| `sa rerun` | F9.03 | `--from`, `--to`, `--steps` |
| `sa evaluate` | F7.09 | `--date`, `--symbols` |
| `sa scorecard` | F11.01 | `--window`, `--horizon`, `--by symbol\|analyzer\|spec` |
| `sa monitor status` / `resume` | F11.02 | `--reason` |
| `sa refit` / `sa state list\|rollback` | F11.03 | `--kind`, `--to`, `--dry-run` |
| `sa experiment new\|list\|show\|edit\|close` | F11.05 | `--id`, `--hypothesis`, `--spec-diff`, `--criteria`, `--data-region` |
| `sa promote` | F11.04 | `--spec`, `--dry-run` |
| `sa state approve\|reject` | F11.03 | `--kind`, `--version`, `--note` |
| `sa serve` | F8.03 / F8.05 | `--host` (mặc định 127.0.0.1), `--port` |

**Quy ước chung:** `--symbols` nhận danh sách phân cách dấu phẩy hoặc `all`; `--json` để in kết quả máy đọc được; mã thoát thống nhất (0 OK / 1 một phần / 2 lỗi cấu hình / 3 thất bại); `--help` bằng tiếng Việt; bản tiếng Anh thêm ở Phase 2 cùng phần song ngữ (F8.02).

**Tiêu chí chấp nhận**
- [ ] Mỗi lệnh có test tích hợp (CliRunner) với DB tạm và dữ liệu fixture.
- [ ] Tham số sai → thông báo dễ hiểu, mã thoát 2.
- [ ] Mọi lệnh ghi `run_id` ra màn hình để tra log.

---

#### F8.02 – Báo cáo hằng ngày Markdown/HTML
**Truy vết:** FR-802, FR-806, mục 1.4, NFR-12 | **Ưu tiên:** M | **Phase:** 2 | **Phụ thuộc:** F6.05, F2.03

**Input:** Forecast mới nhất của các mã cho ngày `D`; Signal; giá + chỉ báo; trạng thái dữ liệu; (từ Phase 2) scorecard thực tế (F11.01) và trạng thái giám sát (F11.02).

**Hành động**
1. Exporter là plugin (`markdown`, `html`, tùy chọn `pdf`) – FR-806.
2. Nội dung:
   - **Tổng quan**: bảng 5 mã × horizon – xu thế, xác suất, độ tin cậy, đổi trạng thái so với hôm trước (đánh dấu ▲▼).
   - **Từng mã**: giải thích (F6.05), xác suất 3 lớp, mức hỗ trợ/kháng cự, bảng đóng góp Analyzer, biểu đồ giá 6–12 tháng + MA + Bollinger + volume + RSI, đánh dấu mức key levels.
   - **Trạng thái dữ liệu**: ngày dữ liệu mới nhất, mã bị chặn/bỏ qua và lý do.
   - **Hiệu quả thực tế** (từ Phase 2, F11.06): dự báo đáo hạn hôm nay, scorecard so với baseline sống và dải kỳ vọng, trạng thái giám sát và safe mode.
   - **Disclaimer** mục 1.4 (bắt buộc, đầu hoặc cuối báo cáo).
3. Template (Jinja2) theo ngôn ngữ, sinh **cả hai** bản `vi` và `en`; biểu đồ matplotlib (PNG) hoặc plotly (HTML tương tác).

**Output:** `reports/daily/YYYY-MM-DD/{vi,en}/report.{md,html}` + ảnh; dashboard (F8.05) hiển thị cùng nội dung.

**Tiêu chí chấp nhận**
- [ ] Báo cáo thiếu disclaimer → test thất bại.
- [ ] Mã không có forecast vẫn xuất hiện kèm lý do.
- [ ] Forecast chưa hiệu chỉnh (`calibrated = false`) hiển thị là “điểm tin cậy”, không phải “xác suất”.
- [ ] HTML mở được offline, hiển thị tốt trên màn hình điện thoại.
- [ ] Tạo báo cáo cho 5 mã < 1 phút.

---

#### F8.03 – REST API (chỉ đọc)
**Truy vết:** FR-803, NFR-07, NFR-12 | **Ưu tiên:** M | **Phase:** 2 | **Phụ thuộc:** F2.01, F11.01

**Mục tiêu:** Nguồn dữ liệu cho dashboard (F8.05); dùng được cho công cụ khác.

**Endpoint** (FastAPI, OpenAPI tự sinh; tham số `lang=vi|en` cho mọi nội dung văn bản):

| Method & path | Output |
|---|---|
| `GET /health` | trạng thái, độ tươi dữ liệu **tính tại thời điểm gọi** |
| `GET /symbols` | danh sách mã đang theo dõi |
| `GET /forecasts/latest?symbol=&horizon=` | Forecast mới nhất (+ giải thích, contributions) |
| `GET /forecasts?symbol=&from=&to=&model_spec_version=` | lịch sử (phân trang) |
| `GET /forecasts/{id}` | chi tiết + Signals + outcome nếu đã đáo hạn |
| `GET /scorecard?window=&horizon=&by=` | scorecard thực tế, dải kỳ vọng (F11.01) |
| `GET /monitor` | trạng thái giám sát, safe mode, cảnh báo đang mở (F11.02) |
| `GET /approvals` | trạng thái học chờ duyệt, đề xuất promotion (F11.03, F11.04) |
| `GET /experiments` | danh sách thí nghiệm (F11.05) |
| `GET /backtests`, `GET /backtests/{run_id}` | danh sách / metrics |
| `GET /data-status` | ngày mới nhất, issue chất lượng theo mã |

**Yêu cầu:** xác thực (API key cho máy, phiên đăng nhập cho dashboard); chỉ bind localhost; truy cập ngoài qua reverse proxy + TLS; rate limit; mọi response có trường `disclaimer` theo ngôn ngữ yêu cầu; không có endpoint ghi (thao tác duyệt làm qua CLI).

**Tiêu chí chấp nhận:** test từng endpoint; không xác thực → 401; không có endpoint ghi dữ liệu; schema response khớp OpenAPI; `lang=en` trả về văn bản tiếng Anh; `/health` báo dữ liệu cũ khi pipeline không chạy (test với clock giả).

---

#### F8.04 – Thông báo đẩy Telegram/Email (tùy chọn)
**Truy vết:** FR-804, FR-806, FR-1004 | **Ưu tiên:** C | **Phase:** 3 | **Phụ thuộc:** F11.02, F10.03

**Input:** cảnh báo từ F10.03 và F11.02; việc chờ duyệt quá hạn; tùy chọn tóm tắt ngày hoặc đổi trạng thái xu thế; cấu hình `alerting.push` (mặc định tắt theo quyết định 13.2-12: cảnh báo chỉ trên dashboard); token/SMTP qua secret.

**Ghi chú:** Tính năng giữ ở mức Could, Phase 3, để có thể bật bằng cấu hình nếu việc phát hiện sự cố muộn (R-16) gây mất nhiều phiên. Khi chưa bật, không cần cấu hình token hay SMTP.

**Hành động**
1. Notifier là plugin (`telegram`, `email`).
2. Chỉ gửi từ mức cấu hình trở lên (mặc định `alert`); nội dung ngắn, theo ngôn ngữ cấu hình, kèm link dashboard và disclaimer.
3. Retry khi lỗi; không gửi trùng (khóa idempotent theo `date + type + scope`); gom tin.

**Tiêu chí chấp nhận:** test với mock API; token không xuất hiện trong log; lỗi gửi không làm pipeline thất bại; `alerting.push.enabled: false` → không gửi gì; chạy lại pipeline không gửi trùng.

---

#### F8.05 – Dashboard web (kênh nhận kết quả chính)
**Truy vết:** FR-805, NFR-12, NFR-07, G-05, G-07 | **Ưu tiên:** M | **Phase:** 2 (tối thiểu), 3 (đầy đủ) | **Phụ thuộc:** F8.03, F6.05, F11.01, F11.02

**Mục tiêu:** Một nơi để chủ hệ thống xem toàn bộ kết quả mỗi ngày, trên máy tính hoặc điện thoại, bằng tiếng Việt hoặc tiếng Anh.

**Input:** dữ liệu qua F8.03; cấu hình `delivery.dashboard` (ngôn ngữ mặc định; tài khoản đăng nhập qua secret).

**Hành động**
1. Công nghệ: FastAPI + Jinja2, biểu đồ Plotly, render phía máy chủ, ít JavaScript (nhẹ cho VPS 4 GB). Chạy cùng tiến trình với F8.03 (`sa serve`), bind localhost, ra ngoài qua reverse proxy + TLS + đăng nhập.
2. **Phase 2 – tối thiểu:**
   - Trang tổng quan: bảng 5 mã × horizon – xu thế, xác suất hoặc “điểm tin cậy” (F6.08), độ tin cậy, đổi trạng thái so với hôm trước.
   - Trang chi tiết mã: giải thích (F6.05), xác suất 3 lớp, mức hỗ trợ/kháng cự, đóng góp Analyzer, biểu đồ giá + MA + Bollinger + volume + RSI.
   - Trang **Hiệu quả thực tế**: scorecard so với baseline sống và dải kỳ vọng, số mẫu hiệu dụng (F11.01).
   - **Banner sức khỏe** trên mọi trang: độ tươi dữ liệu và trạng thái pipeline **tính tại thời điểm xem**, cảnh báo đang mở, safe mode (F10.03, F11.02); danh sách phiên giao dịch bị lỡ hoặc lỗi kể từ lần chạy thành công gần nhất (theo lịch F3.01 và `pipeline_runs`). Dashboard là nơi duy nhất hiện cảnh báo (13.2-12, R-16).
   - Trang **Chờ duyệt**: trạng thái học `pending` kèm so sánh trước/sau và lệnh CLI để duyệt (F11.03).
3. **Phase 3 – đầy đủ:** lịch sử dự báo so với thực tế, so sánh champion–challenger, diễn biến trọng số, báo cáo tuần/tháng, kết quả backtest.
4. Chuyển ngôn ngữ vi/en trên mọi trang; disclaimer song ngữ trên mọi trang.
5. Chỉ đọc; duyệt, rollback, promote làm qua CLI để giảm bề mặt tấn công.

**Output:** Dashboard web; lệnh `sa serve`.

**Tiêu chí chấp nhận**
- [ ] Pipeline không chạy một ngày giao dịch → banner báo dữ liệu cũ, dù không tiến trình nào cập nhật trang (test với clock giả).
- [ ] Pipeline lỡ 3 phiên liên tiếp → banner liệt kê đúng 3 phiên đó, bỏ qua cuối tuần và ngày nghỉ lễ (test với clock giả).
- [ ] Mọi trang có disclaimer song ngữ; chuyển ngôn ngữ không còn chuỗi chưa dịch (test quét template).
- [ ] Chưa đăng nhập → không xem được trang nào ngoài trang đăng nhập.
- [ ] Tải trang < 2 giây với 5 mã trên VPS tối thiểu; hiển thị tốt trên điện thoại.
- [ ] Không có thao tác ghi dữ liệu qua web.

---

#### F8.06 – Cổng điều kiện phát hành ra bên ngoài
**Truy vết:** FR-807, FR-610, C-07, R-14, mục 1.4 | **Ưu tiên:** C | **Phase:** 4+ | **Phụ thuộc:** F6.08, F8.05, F11.01

**Mục tiêu:** Không phát hành kết quả cho người khác trước khi đủ điều kiện pháp lý, dữ liệu, bảo mật và bằng chứng.

**Hành động**
1. Danh sách kiểm tra có người ký xác nhận, lưu trong `docs/release-gate.md`: (a) kết luận rà soát pháp lý; (b) nguồn dữ liệu có quyền tái phân phối kết quả phái sinh (đổi adapter nguồn nếu cần, không sửa lõi); (c) xác thực, phân quyền nhiều người dùng, giới hạn truy cập; (d) disclaimer và điều khoản sử dụng song ngữ đã duyệt; (e) forward test ít nhất 250 phiên, phần hiệu quả chỉ trình bày kết quả dự báo thật, không trình bày backtest như hiệu quả thực; (f) xác suất hiển thị đã được hiệu chỉnh (F6.08).
2. Cờ cấu hình `delivery.public` mặc định `false`. Ứng dụng từ chối khởi động ở chế độ công khai khi danh sách kiểm tra chưa đủ xác nhận.

**Lưu ý:** 250 phiên là mức tối thiểu đề xuất, khoảng một năm giao dịch, chưa đủ để chứng minh một lợi thế nhỏ (`requirements.md` mục 23). Phần hiệu quả phải kèm khoảng tin cậy.

**Tiêu chí chấp nhận**
- [ ] `delivery.public: true` khi danh sách chưa đủ → ứng dụng từ chối khởi động và nêu mục còn thiếu.
- [ ] Chưa đủ 250 phiên dự báo thật, hoặc xác suất chưa hiệu chỉnh → vẫn bị từ chối, dù đã có người ký.
- [ ] Người ngoài phải đăng nhập, luôn thấy tuyên bố miễn trừ, và không duyệt, khôi phục, promotion hay xem cấu hình và bí mật được.

---

### EPIC E9 – ĐIỀU PHỐI & LẬP LỊCH (M9)

#### F9.01 – Pipeline hằng ngày
**Truy vết:** FR-901, FR-903, NFR-03, G-01 | **Ưu tiên:** M | **Phase:** 1 (bước 1–6), 2 (bước 7–10), 3 (bước 11) | **Phụ thuộc:** E1–E6 (phần Phase 1); từ Phase 2 thêm F7.09, F8.02, F11.01–F11.03

**Input:** Ngày `D` (mặc định: phiên giao dịch gần nhất), cấu hình.

**Hành động** – các bước, mỗi bước là use case độc lập, idempotent, chạy lại riêng được:

| # | Bước | Use case | Phạm vi lỗi | Phase |
|---|---|---|---|---|
| 1 | `ingest` | F1.02 tải file CafeF, F1.03 incremental (+ F1.04; từ Phase 2 so lại K phiên gần nhất cho F11.02) | theo mã | 1 |
| 2 | `quality` | F1.05 nạp và suy ra sự kiện, quy đổi phiên thiếu (F3.03 bước 4), rồi F3.02 (+ F3.04 cổng từ Phase 2) | theo mã | 1 |
| 3 | `adjust` | F3.03 | theo mã | 1 |
| 4 | `indicators` | F4 (tính trong bộ nhớ, cache) | theo mã | 1 |
| 5 | `analyze` | F5 (champion; Phase 3 thêm challenger F11.04) | theo mã × Analyzer | 1 |
| 6 | `aggregate` | F6 (+ F6.08 hiệu chỉnh từ Phase 2) → lưu F2.03 | theo mã | 1 |
| 7 | `evaluate` | F7.09 | theo mã | 2 |
| 8 | `monitor` | F11.01 scorecard + F11.02 giám sát / safe mode | toàn bộ | 2 |
| 9 | `learn` | F11.03 – chỉ chạy khi đến mốc tái học | theo horizon | 2 |
| 10 | `report` | F8.02 (song ngữ; dashboard đọc trực tiếp từ DB) | toàn bộ | 2 |
| 11 | `notify` | F8.04 (tùy chọn, mặc định tắt) | toàn bộ | 3 |

Thứ tự có chủ ý: `learn` chạy sau `aggregate` nên trạng thái học mới chỉ áp dụng từ phiên kế tiếp (`as_of > T`). Quyết định safe mode ở `monitor` cũng áp dụng từ phiên kế tiếp; báo cáo ngày `D` hiển thị cảnh báo.

1. Ghi `PipelineRun` cho từng (bước, mã): `started_at`, `finished_at`, `status` ∈ {ok, failed, skipped, waiting}, `message`. Từ Phase 2 có thêm `blocked` (F3.04).
2. Mã lỗi ở bước k → bỏ qua các bước sau **cho mã đó**, mã khác tiếp tục; báo cáo ghi rõ.
3. Khóa chạy (lock file) – không cho 2 pipeline cùng ngày chạy song song.

**Output:** Dữ liệu và forecast của ngày `D`, báo cáo (từ Phase 2); tóm tắt run; mã thoát.

**Tiêu chí chấp nhận**
- [ ] `sa run daily` chạy end-to-end 5 mã < 5 phút (NFR-01).
- [ ] Chạy xong trước giờ mở cửa phiên kế tiếp → có 10 dự báo thật (5 mã × 2 khung), hoặc lý do cho từng dự báo bị thiếu.
- [ ] Chạy lại cùng ngày → không trùng dữ liệu, forecast mới có `run_id` mới (theo F2.03), báo cáo (từ Phase 2) được tạo lại.
- [ ] Giả lập lỗi 1 mã ở bước `ingest` → 4 mã còn lại có forecast.
- [ ] (Phase 2) `learn` lỗi → giữ trạng thái học cũ, pipeline vẫn ra báo cáo, có cảnh báo.
- [ ] Hai tiến trình cùng chạy → tiến trình sau thoát với thông báo đang bị khóa.

---

#### F9.02 – Lập lịch theo ngày giao dịch
**Truy vết:** FR-902, C-02 | **Ưu tiên:** M | **Phase:** 1 | **Phụ thuộc:** F9.01, F3.01

**Input:** Cấu hình: giờ chạy (vd. 21:45 Asia/Ho_Chi_Minh, vì file CafeF thường ra trong khoảng 21:33–22:16), khoảng cách thử lại khi dữ liệu chưa sẵn sàng (vd. 30 phút). Hạn cuối là giờ mở cửa phiên kế tiếp (`market_rules`).

**Hành động**
1. Phase 1 chạy trên máy cá nhân: kích hoạt bằng bộ lập lịch của hệ điều hành (vd. Windows Task Scheduler) hoặc APScheduler. Từ Phase 2 trên VPS: cron (systemd timer hoặc cron trong container) hoặc APScheduler.
2. Phiên đích là phiên giao dịch gần nhất đã tới giờ chạy (F3.01). Ngày nghỉ **không tạo phiên mới**.
   - Phiên đích đã xong → thoát sớm. Mã tạm ngừng hoặc chưa đủ lịch sử không làm phiên bị coi là chưa xong.
   - Phiên đích chưa xong và phiên kế tiếp chưa mở cửa → vẫn chạy bù, kể cả vào cuối tuần. Ví dụ: file của thứ Sáu ra trưa thứ Bảy thì chiều thứ Bảy vẫn tạo được dự báo thật.
3. Kiểm tra dữ liệu ngày `D` đã sẵn sàng (nguồn trả về bản ghi ngày `D` cho mã tham chiếu, vd. VNINDEX); chưa có → thử lại theo cấu hình cho tới giờ mở cửa phiên kế tiếp; quá hạn → đánh dấu `failed: data not available` + cảnh báo.
4. Máy tắt hoặc mất mạng vào giờ chạy → chạy bù ngay khi hoạt động lại. Dự báo có phải dự báo thật hay không do F2.03 xác định theo thời điểm tạo.
5. Phiên bị lỡ hẳn được ghi vào `pipeline_runs` kèm lý do ở lần chạy kế tiếp.

**Output:** Pipeline được chạy tự động đúng ngày giao dịch.

**Tiêu chí chấp nhận**
- [ ] Test với clock giả: ngày giao dịch chạy; cuối tuần/ngày lễ không tạo phiên mới và thoát ngay khi phiên trước đã xong; phiên thứ Sáu chưa xong thì thứ Bảy vẫn chạy bù.
- [ ] Dữ liệu chưa sẵn sàng → thử lại đúng khoảng cách, dừng ở giờ mở cửa phiên kế tiếp; nguồn có dữ liệu ở lần thử sau → lấy được.
- [ ] Máy tắt lúc 21:45, bật lại 07:00 sáng phiên kế tiếp → chạy bù và dự báo vẫn là dự báo thật (test với clock giả).
- [ ] Nghiệm thu Phase 1 (g): chạy thử 10 phiên liên tiếp, không phiên nào bị lỡ mà không có ghi nhận.
- [ ] Nghiệm thu Phase 2 (c): tự chạy ≥ 14 ngày giao dịch liên tục không can thiệp.

---

#### F9.03 – Lệnh chạy lại / bù
**Truy vết:** FR-904 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F9.01

**Input:** `--from`, `--to`, `--steps` (mặc định tất cả), `--symbols`.

**Hành động:** lặp các ngày giao dịch trong khoảng, chạy pipeline (hoặc các bước chọn) như ở ngày đó (`as_of = ngày đó`, dữ liệu ≤ ngày đó); không gửi thông báo cho ngày quá khứ (trừ khi `--notify`).

**Output:** Dữ liệu/forecast bù cho khoảng ngày; tóm tắt theo ngày.

**Tiêu chí chấp nhận:** bù 1 tháng ngày bị lỡ → forecast từng ngày giống như chạy đúng ngày (với cùng dữ liệu và cấu hình); không gửi thông báo mặc định.

**Ghi chú:** Lệnh này không tự đánh dấu dự báo. Dự báo bù có được tính vào forward test hay không do `live_eligible` quyết định theo thời điểm tạo (F2.03). Vì vậy dự báo bù tạo sau giờ mở cửa phiên kế tiếp không được tính.

---

### EPIC E10 – VẬN HÀNH

#### F10.01 – Đóng gói & triển khai qua SSH
**Truy vết:** NFR-07, NFR-08, C-01, C-06, R-15 | **Ưu tiên:** M | **Phase:** 2 | **Phụ thuộc:** F9.02, F0.06

**Input:** biến môi trường trên máy triển khai: `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` (SSH cổng 22, C-06); mã nguồn/image của dự án.

**Hành động**
1. `Dockerfile` (multi-stage, image gọn, user không phải root); `docker-compose.yml` gồm `app` (pipeline + scheduler), `web` (`sa serve`: API + dashboard, bind localhost) và reverse proxy (TLS); volume cho `data/`, `config/`; secret ứng dụng qua `.env`/docker secrets trên VPS.
2. Script triển khai một lệnh (`scripts/deploy.py` hoặc `make deploy`) chạy trên máy người vận hành:
   - Đọc `STOCK_IP`, `STOCK_USER`, `STOCK_PASS`; thiếu biến → dừng và nêu tên biến.
   - Kết nối SSH cổng 22 (vd. Paramiko/Fabric). Mật khẩu chỉ nằm trong bộ nhớ, không ghi ra log, file hay lịch sử lệnh. Xác minh host key: lần đầu ghi nhận và cảnh báo, các lần sau sai khóa → dừng.
   - **Kiểm tra trước (preflight):** hệ điều hành, CPU/RAM/đĩa so với C-01, Docker và docker-compose (chưa có → dừng kèm hướng dẫn, hoặc cài khi có cờ `--install-docker`), cổng đang mở, múi giờ. Ghi kết quả vào mục “Thông tin VPS” của `docs/operations.md`, không ghi thông tin đăng nhập.
   - Đồng bộ mã/image, migrate DB, khởi động lại, kiểm tra `GET /health`.
3. **Gia cố sau lần đầu** (`deploy --harden`, hỏi xác nhận trước khi chạy): cài SSH public key của người vận hành, tắt đăng nhập mật khẩu, bật firewall (chỉ 22 và 443), cài fail2ban. Sau bước này script dùng SSH key và không cần `STOCK_PASS` nữa.
4. Tài liệu `docs/operations.md`: cài đặt, firewall, cập nhật bản vá, xem log, chạy tay, xử lý sự cố thường gặp.
5. Giới hạn tài nguyên container (tổng memory < 4 GB).

**Tiêu chí chấp nhận**
- [ ] VPS mới → làm theo tài liệu → hệ thống chạy trong ≤ 30 phút.
- [ ] `STOCK_PASS` không xuất hiện trong log, output hay file nào, kể cả khi lỗi kết nối (test).
- [ ] Preflight phát hiện VPS thiếu RAM/đĩa hoặc thiếu Docker → dừng với thông báo rõ.
- [ ] Sau `--harden`: đăng nhập bằng mật khẩu bị từ chối, SSH key hoạt động (kiểm tra theo checklist).
- [ ] Dữ liệu còn nguyên sau khi rebuild container; container không chạy bằng root.

---

#### F10.02 – Sao lưu & khôi phục
**Truy vết:** FR-204, FR-109, R-08 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F2.01, F2.02

**Input:** Đích sao lưu ngoài VPS (S3-compatible object storage, hoặc máy khác qua rsync), lịch, chính sách giữ (vd. 7 bản ngày, 4 bản tuần, 6 bản tháng).

**Hành động**
1. Sao lưu: DB (snapshot nhất quán – SQLite `.backup`), **raw store**, `config/` (gồm file sự kiện thủ công, lịch nghỉ lễ), artifact model; **không** sao lưu secret ở dạng rõ.
2. Mã hóa trước khi đẩy ra ngoài (vd. restic/age); kiểm checksum.
3. Lệnh `sa backup run|list|restore --to <thư mục>`.
4. Hướng dẫn khôi phục trong `docs/operations.md`; kiểm tra khôi phục định kỳ.

**Tiêu chí chấp nhận:** khôi phục lên máy sạch → `sa report` cho ngày cũ ra đúng kết quả; sao lưu lỗi → cảnh báo; áp dụng chính sách giữ đúng.

---

#### F10.03 – Giám sát & cảnh báo
**Truy vết:** FR-1004, R-08, nghiệm thu Phase 3 (d) | **Ưu tiên:** M (Phase 1), S | **Phase:** 1 (lệnh trạng thái), 2 (tối thiểu), 3 | **Phụ thuộc:** F9.01, F3.01; F8.05 (từ Phase 2)

**Input:** `pipeline_runs`, thông tin hệ thống (dung lượng đĩa), ngưỡng cấu hình.

**Hành động**
1. Metric: thời gian từng bước, số mã ok/lỗi/bị chặn, độ tươi dữ liệu (ngày mới nhất so với phiên gần nhất), dung lượng đĩa, kích thước DB/raw.
2. **Phase 1:** lệnh `sa health` cho biết lần chạy gần nhất, ngày dữ liệu mới nhất, và từng phiên bị lỡ hoặc thất bại kèm lý do. Phiên bị lỡ được suy ra từ lịch giao dịch, nên vẫn thấy được khi máy tắt cả ngày. Từ Phase 2 có thêm `GET /health`.
3. Cảnh báo (trên dashboard; qua Notifier chỉ khi bật F8.04, mặc định tắt) khi: pipeline thất bại/không chạy trong ngày giao dịch (dead-man switch), dữ liệu cũ > 1 phiên, đĩa > 80%, sao lưu thất bại, tỷ lệ lỗi tăng.

**Tiêu chí chấp nhận:** (Phase 1) lỡ 2 phiên và thất bại 1 phiên → `sa health` liệt kê đúng 3 phiên kèm lý do, bỏ qua ngày nghỉ; (từ Phase 2) giả lập từng điều kiện → có cảnh báo; không gửi cảnh báo trùng liên tục (gom/giới hạn tần suất).

**Ghi chú:** Phần tối thiểu – dead-man switch và cảnh báo dữ liệu cũ – cần có từ Phase 2 (FR-1004), vì cổng Phase 2 yêu cầu chạy 14 phiên không can thiệp. Cảnh báo hiển thị trên dashboard (F8.05); độ tươi dữ liệu được tính tại thời điểm xem nên vẫn báo được khi pipeline không chạy. Ngoài ra có `sa health` và mã thoát. Theo quyết định 13.2-12, không có thông báo đẩy (F8.04 mặc định tắt), nên sự cố chỉ được thấy khi có người mở dashboard (R-16). Giám sát chất lượng mô hình (drift, suy giảm) thuộc F11.02.

---

#### F10.04 – Mở rộng toàn VN30 & tối ưu hiệu năng
**Truy vết:** NFR-01, NFR-05, G-04, nghiệm thu Phase 4 | **Ưu tiên:** – | **Phase:** 4 | **Phụ thuộc:** tất cả

**Hành động**
1. Mở rộng `universe` lên 30 mã chỉ bằng cấu hình; backfill; đo hiệu năng.
2. Profiling & tối ưu (song song theo mã, cache chỉ báo, Parquet/DuckDB cho backtest, refit thưa hơn).
3. Cân nhắc chuyển PostgreSQL qua adapter `Repository` mới (contract test F2.01 phải xanh).
4. **Kiểm chứng G-04**: thêm 1 nguồn dữ liệu mới **và** 1 Analyzer mới chỉ bằng module + cấu hình, có PR minh chứng không sửa `core/`.
5. Dùng thành phần VN30 theo thời điểm (nếu có) để giảm survivorship bias.

**Tiêu chí chấp nhận:** pipeline hằng ngày 30 mã < 10 phút (NFR-01); RAM < 4 GB; PR kiểm chứng G-04 được duyệt.

---

### EPIC E11 – VÒNG LẶP TỰ ĐÁNH GIÁ & CẢI TIẾN (M11)

> Nguyên tắc và lý do thiết kế: `requirements.md` M11. Tóm tắt: **Vòng 1** hằng ngày chỉ đo (F7.09, F11.01, F11.02). **Vòng 2** tái học trạng thái học theo lịch, có rào chắn (F11.03 điều phối F6.04, F6.08, F5.08). **Vòng 3** cải tiến cấu trúc qua sổ thí nghiệm, backtest, shadow và người duyệt (F11.05, F11.04). Không tính năng nào được tự động thay đổi cấu trúc mô hình.

**Nhịp vận hành**

| Nhịp | Việc | Mức tự động | Tính năng |
|---|---|---|---|
| Mỗi phiên | Chấm điểm dự báo đáo hạn, baseline sống, cập nhật scorecard, chỉ báo sớm, safe mode, mục “Hiệu quả thực tế” | Tự động | F7.09, F11.01, F11.02, F8.02 |
| Mỗi `refit_every` phiên (mặc định 20) | Tái học trọng số, calibrator (Phase 3 thêm model ML); kiểm tra rào chắn; tạo trạng thái chờ duyệt | Tự động tạo, người duyệt áp dụng | F11.03 |
| Hằng tuần | Scorecard theo Analyzer, calibration, champion so với challenger, cảnh báo | Tự động sinh, người đọc | F11.06 |
| Hằng tháng / quý | Loại/thêm Analyzer, mở thí nghiệm, quyết định promotion | Người quyết | F11.05, F11.04, F11.06 |
| Khi cần xác nhận kết quả | Mở một cửa sổ khóa, lần lượt từ cửa sổ sớm nhất; bằng chứng OOS mới còn đến từ forward test | Người quyết | F7.01, F7.04, F11.05 |

**Cấu hình mặc định** (thuộc F0.03; giá trị đề xuất, cấu hình được theo quyết định 13.2-11):
```yaml
learning:
  refit_every: 20               # phiên giao dịch
  auto_apply: false             # quyết định 13.2-10: trạng thái học mới chờ duyệt
  approval_reminder_sessions: 5 # chờ duyệt quá số phiên này → nhắc trên dashboard
  min_samples: 250              # cặp (signal, nhãn) / Analyzer / horizon
  shrinkage: 0.5                # co về trọng số đều
  weight_bounds: [0.02, 0.6]
  max_weight_delta: 0.10        # thay đổi tối đa mỗi lần tái học
  noninferiority_window: 60     # phiên gần nhất giữ lại để so sánh
  noninferiority_margin: 0.005  # Brier được phép kém hơn tối đa
monitoring:
  scorecard_windows: [60, 120, 250]
  min_effective_samples: 30     # dưới ngưỡng → “chưa đủ mẫu”
  psi: {warn: 0.10, alert: 0.25}
  revision_lookback: 5          # số phiên dữ liệu so lại mỗi ngày
  cusum_arl0: 500               # số phiên trung bình giữa hai báo động giả
  safe_mode: {enabled: true, fallback: previous_state}   # previous_state | equal_weights
champion_challenger:
  max_challengers: 3
  min_shadow_sessions: 60
  noninferiority_margin: 0.005  # Brier challenger được phép kém champion tối đa
  approver: owner               # người duyệt promotion
alerting:
  push: {enabled: false, min_severity: alert, channels: [telegram]}   # quyết định 13.2-12: chỉ dashboard
```

---

#### F11.01 – Scorecard hiệu quả thực tế & dải kỳ vọng
**Truy vết:** FR-1103, FR-1102, G-07, R-11 | **Ưu tiên:** M | **Phase:** 2 | **Phụ thuộc:** F7.09, F7.02, F7.04

**Mục tiêu:** Mỗi ngày trả lời câu hỏi “hệ thống có đang chạy đúng như backtest hứa không?”, nói rõ mức bất định.

**Input:** outcome trạng thái `ok`, `baseline_outcomes`, backtest OOS của cùng `model_spec_version`; `monitoring.scorecard_windows`.

**Hành động**
1. Tính chỉ số F7.02 trên các cửa sổ trượt và lũy kế; theo mã, gộp, horizon, Analyzer (từ `signal_outcomes`), model spec.
2. Mọi chỉ số kèm: chênh lệch so với từng baseline sống; số mẫu hiệu dụng (≈ số phiên / N, có điều chỉnh tương quan giữa các mã); khoảng tin cậy block bootstrap (khối ≥ N, khối ngày chung cho 5 mã).
3. Dải kỳ vọng: từ backtest OOS của cùng model spec, lấy phân phối block bootstrap của chỉ số trên cửa sổ cùng độ dài → khoảng 5–95%. Model spec chưa có backtest OOS → không vẽ dải và ghi rõ lý do.
4. Gán trạng thái từng chỉ số: *trong dải* / *dưới dải* / *trên dải* / *chưa đủ mẫu* (số mẫu hiệu dụng < `min_effective_samples` → không kết luận).
5. Lưu snapshot hằng ngày (`scorecard_snapshots`) để vẽ diễn biến.

**Output:** Bảng snapshot; lệnh `sa scorecard`; mục trong báo cáo ngày và tuần.

**Tiêu chí chấp nhận**
- [ ] Chỉ số khớp với F7.02 tính lại trên cùng dữ liệu (test).
- [ ] Cửa sổ thiếu mẫu hiệu dụng → trạng thái “chưa đủ mẫu”, không tô màu tốt/xấu.
- [ ] Mọi chỉ số có chênh lệch so với baseline và khoảng tin cậy; tỷ lệ đúng hướng luôn kèm coverage và tỷ lệ nền.
- [ ] Mô phỏng predictor ổn định: chỉ số nằm trong dải của chính nó ở ≈ 90% số cửa sổ (kiểm tra dải tính đúng).

---

#### F11.02 – Giám sát suy giảm, drift & safe mode
**Truy vết:** FR-1104, FR-1105, FR-1106, R-11, R-12 | **Ưu tiên:** S | **Phase:** 2 (chỉ báo sớm, safe mode), 3 (cảnh báo tuần tự) | **Phụ thuộc:** F11.01, F9.01, F1.03

**Mục tiêu:** Phát hiện sớm khi mô hình hoặc dữ liệu “hỏng âm thầm”, và chỉ phản ứng theo hướng giảm rủi ro.

**Input:** đặc trưng đầu vào ngày `D` và phân phối tham chiếu (cửa sổ học của trạng thái học hiện hành, hoặc vùng phát triển); Signal/Forecast ngày `D`; scorecard; dữ liệu nguồn của `revision_lookback` phiên gần nhất; cấu hình `monitoring`.

**Hành động**
1. **Chỉ báo sớm** (mỗi phiên, Phase 2) – không cần chờ nhãn:
   - Drift đặc trưng: PSI của các đặc trưng chính (dạng tỷ lệ, không dùng giá tuyệt đối) trên cửa sổ 60 phiên so với tham chiếu.
   - Phân phối tín hiệu: tỷ lệ +1/0/−1 và độ tin cậy trung bình của từng Analyzer so với backtest; Analyzer “đứng im” bất thường hoặc toàn NaN.
   - Forecast: coverage, tỷ lệ `uncertain`, `agreement`, tần suất đổi nhãn so với backtest.
   - Sửa đổi dữ liệu: so dữ liệu nguồn của K phiên gần nhất (lấy trong bước `ingest`, tôn trọng FR-111) với bản đã lưu; vượt ngưỡng → ghi revision, cảnh báo, đánh dấu outcome liên quan `suspect`.
2. **Chỉ báo trễ** (Phase 3): CUSUM trên chuỗi chênh lệch Brier theo ngày (mô hình − baseline tốt nhất). Tham số chọn bằng mô phỏng trên backtest sao cho số phiên trung bình giữa hai báo động giả ≥ `cusum_arl0`.
3. Mức độ `info` / `warn` / `alert`; ghi `MonitorEvent`; gom và giới hạn tần suất như F10.03.
4. **Safe mode** (Phase 2): khi có `alert` thuộc nhóm cấu hình (drift nghiêm trọng, dữ liệu nghi vấn, CUSUM vượt ngưỡng), từ phiên kế tiếp dùng trạng thái học dự phòng (`fallback`), gắn `safe_mode = true` vào Forecast, báo cáo nêu lý do. Chỉ thoát bằng `sa monitor resume --reason` (người xác nhận).
5. Không bao giờ tự đổi model spec hay tham số Analyzer.

**Output:** `monitor_events`; `sa monitor status`; banner cảnh báo trên dashboard và mục cảnh báo trong báo cáo; tích hợp `sa health` (F10.03).

**Tiêu chí chấp nhận**
- [ ] Chuỗi đặc trưng tổng hợp có dịch chuyển phân phối → PSI vượt ngưỡng → `warn`/`alert`.
- [ ] Giả lập nguồn sửa giá quá khứ → phát hiện, ghi revision, outcome liên quan thành `suspect`.
- [ ] Safe mode bật → Forecast phiên sau có `safe_mode = true` và dùng trạng thái dự phòng; không có đường tự thoát.
- [ ] CUSUM: trên chuỗi mô phỏng không suy giảm, ARL0 đạt cấu hình (trong sai số mô phỏng); chuỗi có suy giảm cài sẵn → phát hiện được.
- [ ] Không gửi cảnh báo trùng liên tục.

---

#### F11.03 – Tái học định kỳ trạng thái học có rào chắn
**Truy vết:** FR-1107, FR-604(b), FR-610, FR-516, FR-1108, R-10 | **Ưu tiên:** M | **Phase:** 2 (trọng số, calibrator), 3 (ML) | **Phụ thuộc:** F6.04, F6.08, F5.08, F11.01

**Mục tiêu:** Vòng 2 – cập nhật những gì *được phép học* từ dữ liệu mới, nhưng không để nhiễu ngắn hạn kéo lệch mô hình.

**Input:** lịch tái học (`learning.refit_every`, đếm theo phiên giao dịch); Signal lịch sử (Analyzer là hàm thuần nên tính lại được point-in-time cho toàn bộ lịch sử) và nhãn đã biết; trạng thái học hiện hành; cấu hình `learning`.

**Hành động**
1. Bước `learn` chỉ chạy khi đến mốc `T`. Dữ liệu học: cặp (Signal, nhãn) có `as_of + N ≤ T − embargo`.
2. Học ứng viên trên dữ liệu đến `T − W` (`W = noninferiority_window`), so với trạng thái hiện hành trên W (cùng ngày, cùng mã). Trạng thái hiện hành có thể đã thấy một phần W nên phép so thiên về giữ nguyên – chấp nhận được.
3. **Rào chắn** (phải đạt tất cả): đủ `min_samples` mỗi Analyzer/horizon (thiếu → Analyzer đó giữ trọng số cũ); co về đều theo `shrinkage`; trọng số trong `weight_bounds`; |Δw| ≤ `max_weight_delta` (cắt bớt nếu vượt); Brier ứng viên ≤ hiện hành + `noninferiority_margin`; calibrator không làm ECE tăng; không có NaN.
4. Đạt → học lại trên toàn bộ dữ liệu đến `T` với cùng siêu tham số → `LearnedState` mới ở trạng thái `pending` (mặc định, vì `auto_apply: false`), hoặc `active` nếu bật tự áp dụng. Người duyệt xem so sánh trước/sau trên dashboard rồi chạy `sa state approve`; trạng thái áp dụng cho Forecast tạo sau thời điểm duyệt. Trong lúc chờ, trạng thái đã duyệt trước đó vẫn được dùng; quá `approval_reminder_sessions` phiên → nhắc trên dashboard. Có bản `pending` mới hơn → bản cũ chuyển `superseded`. Không đạt → `rejected`, giữ trạng thái cũ, `MonitorEvent` mức `warn`.
5. Lineage: cửa sổ dữ liệu, checksum dữ liệu, code version, seed, chỉ số trước/sau, kết quả từng rào chắn, `parent_version`.
6. Rollback: `sa state rollback --kind weights --to <version>` đặt lại trạng thái active và ghi lý do; Forecast đã tạo không bị sửa.
7. Đang safe mode → không tự áp dụng trạng thái mới, chỉ tạo `pending`.
8. Backtest (F6.04, F6.08, F5.08 walk-forward) và vận hành dùng **cùng một mã nguồn tái học**, để backtest phản ánh đúng cách hệ thống tái học thật.

**Output:** Bảng `learned_states`; artifact; phần “Tái học” trong báo cáo tuần.

**Tiêu chí chấp nhận**
- [ ] Test leakage: không cặp nào có `as_of + N > T − embargo`.
- [ ] Analyzer nhiễu giả lập không tăng trọng số qua nhiều chu kỳ; |Δw| không vượt giới hạn.
- [ ] Ứng viên kém hơn ngưỡng → bị từ chối, trạng thái cũ giữ nguyên, có cảnh báo.
- [ ] Rollback khôi phục đúng trạng thái; Forecast phiên sau dùng version đã rollback.
- [ ] Tái học tại cùng mốc `T` bằng engine backtest và bằng pipeline vận hành → cùng hash trạng thái học.
- [ ] Mặc định (`auto_apply: false`): trạng thái mới không được dùng cho tới khi `sa state approve`; lần duyệt ghi lại người duyệt, thời điểm, ghi chú.
- [ ] Tái học không tạo `model_spec_version` mới.

---

#### F11.04 – Champion–challenger & cổng promotion
**Truy vết:** FR-1109, FR-707, R-13 | **Ưu tiên:** S | **Phase:** 3 | **Phụ thuộc:** F11.01, F11.05, F9.01, F7.06

**Mục tiêu:** Vòng 3 – thử cải tiến cấu trúc trên dữ liệu thật mà không ảnh hưởng đầu ra chính, và chỉ thay mô hình khi có bằng chứng.

**Input:** model spec champion; tối đa `max_challengers` spec challenger, mỗi spec gắn một thí nghiệm đã đăng ký (F11.05); cấu hình `champion_challenger`.

**Hành động**
1. Bước `analyze`/`aggregate` chạy thêm từng challenger trên cùng dữ liệu ngày `D` (tái dùng chỉ báo và Signal chung). Forecast lưu với `role = challenger` và `model_spec_version` riêng, không vào báo cáo chính hay thông báo. Challenger lỗi không ảnh hưởng champion.
2. Chấm điểm qua F7.09; scorecard riêng; so sánh cặp theo (mã, ngày) bằng chênh lệch Brier, khoảng tin cậy block bootstrap. Chỉ dùng các ngày **sau** `registered_at` của thí nghiệm.
3. `sa promote --spec <version>` kiểm tra tự động: (a) backtest vùng phát triển tốt hơn có ý nghĩa sau hiệu chỉnh đa kiểm định theo `n_variants` của thí nghiệm (F7.06); (b) shadow ≥ `min_shadow_sessions` phiên và không kém hơn champion; (c) không có `alert` đang mở. Sau đó người duyệt (`champion_challenger.approver`, mặc định chủ hệ thống) xác nhận; báo cáo quyết định được ghi vào thí nghiệm.
4. Promotion → challenger thành champion từ phiên kế tiếp; champion cũ có thể giữ làm challenger một thời gian để so sánh ngược.
5. Với h20, 60 phiên shadow chỉ có ≈ 3 mẫu hiệu dụng mỗi mã, nên (b) chỉ là kiểm tra “không hỏng” và cổng dựa chủ yếu vào (a). Báo cáo quyết định phải ghi rõ điều này.

**Output:** Forecast challenger; bảng so sánh; báo cáo quyết định promotion.

**Tiêu chí chấp nhận**
- [ ] Challenger lỗi → champion vẫn có forecast, báo cáo chính không đổi.
- [ ] Challenger không gắn thí nghiệm đã đăng ký → từ chối chạy.
- [ ] So sánh chỉ dùng ngày sau `registered_at` (test).
- [ ] Pipeline với 3 challenger vẫn < 5 phút cho 5 mã (NFR-01).
- [ ] `sa promote` thiếu điều kiện → từ chối và in lý do.

---

#### F11.05 – Sổ thí nghiệm (experiment registry)
**Truy vết:** FR-1110, FR-707, FR-709, R-02, R-13 | **Ưu tiên:** M | **Phase:** 1 (tối thiểu), 2 | **Phụ thuộc:** F2.01, F7.01

**Mục tiêu:** Đếm trung thực số lần đã “thử”, để kết quả tốt không phải nhờ thử đủ nhiều lần.

**Input:** `sa experiment new --hypothesis … --spec-diff … --criteria … --data-region …`. Không ghi `--data-region` thì hệ thống tự điền các cửa sổ đang không khóa.

**Hành động**
1. Phase 1 (tối thiểu): bảng `experiments`; mọi `sa backtest` gắn `--experiment <id>`, nếu không thì tự gắn vào thí nghiệm mặc định `exploration`; `BacktestRun.experiment_id`; đếm số biến thể của từng thí nghiệm (`n_variants`) và của toàn dự án (`n_variants_total`) (mỗi `model_spec_version` khác nhau = 1 biến thể; lưới F7.08 cộng đủ số điểm lưới).
2. Đăng ký trước: giả thuyết, thay đổi so với spec hiện hành, chỉ số chính và ngưỡng thành công, vùng dữ liệu. Sau khi có kết quả đầu tiên, các trường này bị khóa; muốn sửa thì mở thí nghiệm mới.
3. Đóng thí nghiệm: kết quả, quyết định (`accepted` / `rejected` / `inconclusive`), liên kết promotion.
4. F7.04 và F7.06 lấy hai số này từ đây để hiệu chỉnh đa kiểm định; báo cáo tổng số biến thể đã thử trên toàn dự án.
5. Mỗi lần mở cửa sổ khóa (`holdout_usage` của F7.01) gắn với một thí nghiệm. Cửa sổ đã mở được đánh dấu `consumed`.
6. Trước backtest đầu tiên, đăng ký: quy tắc quyết định sang Phase 2 (`requirements.md` mục 11), hai chỉ số chính, độ dài cửa sổ và mốc khóa.

**Output:** Bảng `experiments`; `sa experiment list|show|close`.

**Tiêu chí chấp nhận**
- [ ] Backtest không gắn thí nghiệm vẫn được đếm vào `exploration`.
- [ ] Sửa tiêu chí sau khi đã có kết quả → bị từ chối.
- [ ] Báo cáo F7.04 hiển thị `n_variants`, số cửa sổ khóa đã mở và còn lại.

---

#### F11.06 – Nhịp báo cáo đánh giá & quy trình cải tiến
**Truy vết:** FR-1111, G-07 | **Ưu tiên:** S | **Phase:** 2 | **Phụ thuộc:** F11.01, F11.02, F11.03, F8.02

**Mục tiêu:** Đưa kết quả tự đánh giá tới người vận hành đúng nhịp, và biến chúng thành quyết định cải tiến có kiểm soát.

**Hành động**
1. Dashboard (F8.05) và báo cáo ngày (F8.02) có mục **Hiệu quả thực tế**: dự báo đáo hạn hôm nay (đúng/sai theo mã, horizon), scorecard 60/120/250 phiên kèm trạng thái so với dải, trạng thái giám sát và safe mode.
2. Báo cáo tuần (`sa report --type weekly`, cũng hiển thị trên dashboard): scorecard theo Analyzer (hit-rate, Brier, đóng góp); reliability diagram live; diễn biến trọng số qua các lần tái học; champion so với challenger; cảnh báo trong tuần; sự kiện dữ liệu (revision, `suspect`).
3. Gói review tháng (`sa report --type review`): danh sách đề xuất tự động (Analyzer ứng viên loại: trọng số ở mức tối thiểu ≥ 3 lần tái học liên tiếp và ablation Δ ≤ 0; Analyzer drift kéo dài; thí nghiệm mở quá hạn), checklist quyết định cho người, lệnh mở thí nghiệm.
4. Mọi báo cáo có disclaimer, số mẫu hiệu dụng và cảnh báo không suy rộng.

**Output:** `reports/weekly/`, `reports/review/`; mục mới trong báo cáo ngày.

**Tiêu chí chấp nhận**
- [ ] Có ≥ 1 outcome → mục “Hiệu quả thực tế” xuất hiện; chưa có → hiển thị “chưa có dự báo đáo hạn”.
- [ ] Đề xuất loại Analyzer chỉ là đề xuất, không tự tắt Analyzer (test).
- [ ] Báo cáo thiếu disclaimer → test thất bại.

---

## 4. Ma trận truy vết yêu cầu → tính năng

| Yêu cầu | Tính năng |
|---|---|
| FR-101 | F1.01, F1.02 |
| FR-102 | F1.01, F1.02, F1.03 |
| FR-103 | F1.03 |
| FR-104 | F1.04 |
| FR-105 | F1.05 |
| FR-106, FR-107 | F1.07 |
| FR-108 | F1.01, F1.02, F1.03 |
| FR-109 | F2.02 |
| FR-110 | F1.06 |
| FR-111 | F1.01, F1.02, F2.02 |
| FR-201, FR-202, FR-203 | F2.01 |
| FR-204 | F10.02 |
| FR-205 | F2.03 |
| FR-301, FR-302, FR-305 | F3.02 |
| FR-303 | F3.03 |
| FR-304 | F3.01 |
| FR-306 | F3.04 |
| FR-401, FR-407, FR-408 | F4.01 |
| FR-402 / 403 / 404 / 405 | F4.02 / F4.03 / F4.04 / F4.05 |
| FR-406 | F4.06 |
| FR-501…504 | F5.01 |
| FR-510 … FR-519 | F5.02 … F5.11 (theo thứ tự) |
| FR-601, FR-603, FR-607 | F6.02 |
| FR-602 | F6.01 |
| FR-604 | F6.03 (a), F6.04 (b) |
| FR-605 | F6.06 |
| FR-606 | F6.07 |
| FR-608 | F6.05 |
| FR-609 | F0.03, F2.03, F6.02 |
| FR-610 | F6.08 |
| FR-701, FR-702, FR-711 | F7.01 (F7.04 cho phần báo cáo của FR-711) |
| FR-703 | F7.02 |
| FR-704, FR-705 | F7.07 |
| FR-706 | F7.03 |
| FR-707 | F7.06 |
| FR-708 | F7.05 |
| FR-709 | F7.08 |
| FR-710 | F7.04 |
| FR-712 | F7.09 |
| FR-801 | F8.01 |
| FR-802 | F8.02 |
| FR-803 | F8.03 |
| FR-804 | F8.04 |
| FR-805 | F8.05 |
| FR-806 | F8.02, F8.04 |
| FR-807, C-07 | F8.06 |
| C-06 | F0.06, F10.01 |
| FR-901, FR-903 | F9.01 |
| FR-902 | F9.02 |
| FR-904 | F2.03 (dự báo thật), F9.03 (lệnh bù) |
| FR-1001 | F0.03 |
| FR-1002 | F0.04 |
| FR-1003 | F0.05 |
| FR-1004 | F10.03 |
| FR-1005 | F0.06 |
| FR-1101, FR-1102 | F7.09 |
| FR-1103 | F11.01 |
| FR-1104, FR-1105, FR-1106 | F11.02 |
| FR-1107 | F11.03 (cùng F6.04, F6.08, F5.08) |
| FR-1108 | F0.03, F0.07, F2.03 |
| FR-1109 | F11.04 |
| FR-1110 | F11.05 |
| FR-1111 | F11.06 |
| NFR-01 | F7.01, F9.01, F10.04 |
| NFR-02 | F5.08, F10.01 |
| NFR-03 | F1.03, F2.01, F2.02, F9.01 |
| NFR-04 | F0.02, F0.03, F7.01 |
| NFR-05 | F0.04, F10.04 |
| NFR-06 | F0.02, F4.01, F5.01, Definition of Done |
| NFR-07 | F0.06, F8.03, F8.05, F10.01 |
| NFR-08 | F10.01 |
| NFR-09 | F0.05, F2.03 |
| NFR-10 | F0.02, Definition of Done |
| NFR-11 | F1.01, F1.02, F2.02 |
| NFR-12 | F0.05, F6.05, F8.02, F8.03, F8.05 |
| A-01, A-02 | F0.01 |
| G-07 | F7.09, F11.01–F11.06, F6.04, F6.08 |

---

## 5. Các vấn đề phát hiện khi phân rã (đề xuất bổ sung vào requirements)

| # | Vấn đề | Đề xuất |
|---|---|---|
| 1 | Điều chỉnh giá ngược bằng sự kiện tương lai làm sai **mức giá tuyệt đối** tại thời điểm `t` (key levels, trần/sàn) dù chỉ báo tỷ lệ không đổi | Ghi rõ quy định point-in-time cho giá điều chỉnh (đã đặc tả ở F3.03) vào FR-303/R-03 |
| 2 | Baseline “xu thế hôm qua = xu thế ngày mai” dễ gây look-ahead: nhãn của hôm qua (h20) chưa biết tại hôm nay | Định nghĩa lại là “nhãn đã biết gần nhất” (nhãn của `t−N`) – xem F7.03 |
| 3 | FR-604 đặt (b) trọng số học ở Phase 1–2, nhưng cần lịch sử Signal + nhãn từ backtest | Phase 1 chỉ làm (a); (b) ở Phase 2 sau khi có F7.01 (đã phản ánh ở F6.04) |
| 4 | Độ rộng thị trường (FR-517) không có ý nghĩa nếu chỉ có dữ liệu 5 mã | Lấy độ rộng từ nguồn chỉ số, hoặc dời đến khi mở rộng mã |
| 5 | Forecast tạo bằng lệnh bù (FR-904) có thể bị lẫn với forecast thật khi forward-test | Thêm cờ `backfilled` vào `Forecast` (F9.03) |
| 6 | Không có quy định số lần được dùng tập holdout | Ghi nhận mỗi lần dùng (F7.01) và nêu trong báo cáo (F7.04) |
| 7 | Mô hình dữ liệu (mục 8) thiếu `uncertain`, `agreement`, `contributions`, `code_version` trong `Forecast` và `report_date` cho dữ liệu cơ bản | Bổ sung vào mục 8 |
| 8 | F7.09 (forward test) ở Phase 3 nhưng cổng Phase 3 cần ≥ 60 phiên forward test; F9.01 không có bước tái học hay giám sát mô hình | Chuyển F7.09 về Phase 2; thêm bước `monitor`, `learn` vào F9.01; thêm Epic E11 |
| 9 | `config_version` băm toàn bộ cấu hình (kể cả log, kênh gửi) và trọng số học nằm trong cấu hình ⇒ thống kê theo version bị chia vụn | Version kép `model_spec_version` / `learned_state_version` (F0.03, F0.07, F2.03, F6.04) |
| 10 | F7.09 cũ có thể tính lại ngưỡng ATR trên dữ liệu đã sửa; sự kiện doanh nghiệp trong cửa sổ có thể tạo nhãn DOWN giả | Lưu `label_rule.thr`, `ref_close` trong Forecast; trạng thái `suspect` (F7.09) |
| 11 | Báo cáo hiển thị “xác suất” chưa được hiệu chỉnh | Thêm F6.08 |

**Trạng thái:** đề xuất 1–7 đã được đưa vào `requirements.md` v0.3 (mục 16). Đề xuất 8–11 được xử lý trong bản này, cùng với M11 của requirements.

**Bổ sung v0.3 (theo quyết định mục 13.2):**

| # | Vấn đề | Đề xuất |
|---|---|---|
| 12 | Dashboard thành kênh chính nhưng trước đây phụ thuộc REST API ở Phase 3 | Đưa F8.03 cùng về Phase 2 |
| 13 | Dashboard là kênh “kéo”: nếu trang trạng thái do pipeline sinh ra, pipeline chết thì trang vẫn hiện “bình thường” | Sức khỏe tính tại thời điểm xem (F8.03 `/health`, banner F8.05) |
| 14 | Mục tiêu phát hành mâu thuẫn với điều khoản nguồn dữ liệu miễn phí (NFR-11) | Cổng F8.06; dự kiến đổi sang nguồn có giấy phép trước khi phát hành |
| 15 | SSH bằng mật khẩu mâu thuẫn với khuyến nghị “chỉ SSH key” | Cho phép ở lần triển khai đầu; `deploy --harden` chuyển sang SSH key (F10.01) |
| 16 | Trạng thái học chờ duyệt có thể tồn đọng, mô hình dùng trọng số cũ lâu | Nhắc trên dashboard sau `approval_reminder_sessions`; bản `pending` cũ chuyển `superseded` (F11.03) |

**Bổ sung v0.4 (theo quyết định câu 2 và câu 12):**

| # | Vấn đề | Đề xuất |
|---|---|---|
| 17 | Không có thông báo đẩy: pipeline lỡ nhiều phiên mà banner chỉ báo “dữ liệu cũ”, người xem không biết đã mất bao nhiêu phiên forward test | Banner liệt kê từng phiên bị lỡ (F8.05); R-16 trong requirements |
| 18 | Đã chốt `k = 0.5` nhưng F6.01 cũ cho phép “chọn `k`” theo phân phối nhãn, dễ thành tinh chỉnh không kiểm soát | Đổi `k` là thay đổi model spec, phải qua sổ thí nghiệm (F6.01, F11.05) |

**Bổ sung v0.5 (theo requirements v0.6):**

| # | Vấn đề | Đề xuất |
|---|---|---|
| 19 | Cờ `backfilled` (đề xuất 5) phụ thuộc vào lệnh đã chạy: chạy tay muộn không bị đánh dấu, còn chạy bù trước giờ mở cửa lại bị loại oan | Thay bằng `live_eligible`, xác định từ thời điểm tạo và ngày dữ liệu mới nhất (F2.03) |
| 20 | Ghi nhận số lần dùng holdout (đề xuất 6) chưa ngăn được việc dùng lại cùng một đoạn dữ liệu khóa | Chia thành nhiều cửa sổ khóa, mỗi lần chỉ mở một cửa sổ (F7.01) |
| 21 | Dữ liệu đã lưu có thể làm hệ thống bỏ qua lần thử lại khi nguồn chưa có phiên mới | Chỉ bỏ qua khi raw thực sự chứa phiên cần lấy (F1.02, F2.02) |
| 22 | Nhân hệ số của các sự kiện cùng ngày cho kết quả sai khi có quyền mua; khóa `(symbol, ex_date, type)` không lưu được hai sự kiện cùng loại trong ngày | Một công thức gộp cho mỗi ngày (F3.03); thêm `seq` vào khóa (F0.07, F1.05, F2.01) |
| 23 | Signal rỗng vẫn nằm trong mẫu số của phép tổng hợp nên kéo dự báo về vector đều | Trọng số hiệu dụng theo lượng thông tin (F6.03) |
| 24 | File giá gốc của CafeF thiếu một số phiên mà file điều chỉnh có | Quy đổi ngược, đánh dấu `derived`, không dùng trong phép so với CafeF (F3.02, F3.03) |
