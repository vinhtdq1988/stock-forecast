# TÀI LIỆU YÊU CẦU HỆ THỐNG
## Hệ thống phân tích & dự báo xu thế cổ phiếu dựa trên dữ liệu giao dịch lịch sử

| Mục | Nội dung |
|---|---|
| Tên mã dự án | `stock-analysis` |
| Phiên bản tài liệu | 0.11 (cho làm mô phỏng chiến lược trước khi Phase 3 nghiệm thu) |
| Ngày | 2026-12-26 |
| Trạng thái | Draft – đã chốt phạm vi Phase 1 theo [spec 001](../specs/001-trend-forecast-poc/spec.md). |
| Giai đoạn hiện tại | **PoC** – dùng nguồn dữ liệu **miễn phí**, **5 mã VN30** chọn ngẫu nhiên (xem 12.2) |

### Lịch sử thay đổi
| Phiên bản | Thay đổi |
|---|---|
| 0.1 | Bản nháp đầu tiên. |
| 0.2 | Chốt **nguồn dữ liệu miễn phí** cho PoC (mục 1.2, 4, 6-M1, 10, R-01/R-09); chốt **5 mã pilot** chọn ngẫu nhiên từ VN30 (mục 12.2); điều chỉnh các yêu cầu bị ảnh hưởng bởi chất lượng dữ liệu miễn phí; sửa một số điểm chưa nhất quán phát hiện khi review (mục 15). |
| 0.3 | Thêm **M11 – Vòng lặp tự đánh giá & cải tiến** (FR-1101…1111), mục tiêu G-07, nguyên tắc 5.1-7, FR-610 (hiệu chỉnh xác suất); chuyển FR-712 lên Must/Phase 2; tách version cấu trúc và trạng thái học; bổ sung mô hình dữ liệu, cổng phase, rủi ro R-10…R-13, câu hỏi 10–12; đồng bộ 7 đề xuất từ `features.md` mục 5 (xem mục 16). |
| 0.4 | Áp dụng trả lời câu 4–11 (mục 13.2): dashboard là kênh chính, đưa về Phase 2 (FR-805, FR-803); song ngữ (NFR-12); truy cập VPS qua biến môi trường (C-06, NFR-07, NFR-08); phát hành là mục tiêu cuối cùng (C-07, FR-807, R-14); mô phỏng chiến lược dời sang Phase 4 (FR-704, FR-705); trạng thái học mặc định chờ duyệt (FR-1107); giá trị mặc định cho shadow & promotion (FR-1109). Chi tiết ở mục 17. |
| 0.5 | Áp dụng trả lời câu 2 và câu 12 (mục 13.2): chốt hai khung h5 + h20, ngưỡng nhãn theo ATR với k = 0,5 (FR-602); cảnh báo chỉ hiển thị trên dashboard, không bật thông báo đẩy (FR-804, FR-1004, FR-805); thêm rủi ro R-16. Chi tiết ở mục 18. |
| 0.6 | Áp dụng các quyết định ngày 2026-12-19 trong [spec 001](../specs/001-trend-forecast-poc/spec.md): Phase 1 chỉ dùng file CafeF (FR-101, FR-102, FR-110, FR-111); cách tính “đúng hướng”, bỏ mục tiêu 55% (G-03, FR-703, M11); chạy tự động và dự báo thật từ Phase 1 (FR-901…904, FR-1004); quy tắc quyết định sang Phase 2 (mục 11); nhiều cửa sổ kiểm tra 6 tháng (FR-702, 12.3); bổ sung theo review (FR-303, FR-607, FR-706, FR-1108); nhiều sự kiện trong cùng ngày, tín hiệu không mang thông tin và phiên thiếu ở file giá gốc (FR-302, FR-303, FR-601, FR-602). Chi tiết ở mục 19. |
| 0.7 | Ba quyết định ngày 2026-12-19 để không việc làm tay nào chặn Phase 1: thiếu thông tin sự kiện doanh nghiệp thì dùng hệ số suy ra từ CafeF (FR-105, FR-303, A-02, 12.1, R-04); mặc định tự tải file CafeF (FR-101, A-01, NFR-11); lịch nghỉ theo Nhà nước (FR-304). Chi tiết ở mục 20. |
| 0.8 | Sửa mâu thuẫn trong FR-902: ngày nghỉ không tạo phiên mới, nhưng vẫn chạy bù phiên gần nhất chưa xong. Bản trước: `archive/requirements-v0.7.md`. |
| 0.9 | Mục 11: khi h5 “chưa đủ dữ liệu”, làm Phase 2 đầy đủ thay vì chỉ làm chấm điểm. Quyết định của chủ dự án ngày 2026-12-22, sửa sau khi đã thấy kết quả backtest. Chi tiết ở mục 21. Bản trước: `archive/requirements-v0.8.md`. |
| 0.10 | Mục 11: được viết code Phase 3 trước khi Phase 2 đạt nghiệm thu, nhưng chưa được dùng trên dữ liệu thật. Quyết định của chủ dự án ngày 2026-12-25. Chi tiết ở mục 22. Bản trước: `archive/requirements-v0.9.md`. |
| 0.11 | Mô phỏng chiến lược được làm trước khi Phase 3 nghiệm thu, có quy tắc quyết định và quản trị rủi ro tối thiểu (1.3, C-05, FR-704, FR-705, FR-706, FR-807, mục 11, 12.1). Quyết định của chủ dự án ngày 2026-12-26. Chi tiết ở mục 23. Bản trước: `archive/requirements-v0.10.md`. |

---

## 1. Giới thiệu

### 1.1 Mục đích
Xây dựng một hệ thống chạy trên VPS, tự động thu thập dữ liệu giao dịch lịch sử của cổ phiếu Việt Nam, áp dụng **nhiều phương pháp phân tích chứng khoán** (kỹ thuật, thống kê, hành vi giá–khối lượng, học máy, cơ bản ở mức bổ trợ), rồi **tổng hợp thành một dự báo xu thế** có kèm độ tin cậy và lý do giải thích.

### 1.2 Phạm vi (In scope)
- Dữ liệu **cuối ngày (EOD)**, không yêu cầu real-time.
- Giai đoạn PoC chỉ xây dựng và kiểm thử trên **5 mã thuộc rổ VN30, chọn ngẫu nhiên** (MBB, SSI, STB, VCB, VNM – xem 12.2).
- Giai đoạn PoC chỉ dùng **nguồn dữ liệu miễn phí** (file tải về, thư viện/API công khai); không chi phí mua dữ liệu. Phase 1 chỉ dùng file tải từ CafeF.
- Dự báo **xu thế** (tăng / đi ngang / giảm) theo các khung thời gian định trước, không dự báo giá chính xác từng phiên.
- Kiến trúc **module + adapter** để thay/thêm nguồn dữ liệu, phương pháp phân tích, cách tổng hợp, kênh xuất kết quả mà không sửa lõi hệ thống.
- Backtest / kiểm thử thống kê để đánh giá chất lượng dự báo một cách khách quan.

### 1.3 Ngoài phạm vi (Out of scope – giai đoạn này)
- Dữ liệu real-time / intraday / sổ lệnh (order book).
- **Tự động đặt lệnh** (auto-trading), kết nối tài khoản môi giới.
- Quản trị danh mục, tư vấn đầu tư cá nhân hóa. Quy tắc cắt lỗ và tỷ trọng trong mô phỏng (FR-704) chỉ là giả lập trên quá khứ, không phải lời khuyên về danh mục.
- Phái sinh, trái phiếu, chứng chỉ quỹ, ngoại hối, crypto.
- Ứng dụng mobile native; giao diện web phức tạp. Dashboard web gọn, dùng được trên điện thoại, là kênh chính từ Phase 2 (FR-805).
- Phát hành kết quả cho người khác trong giai đoạn PoC. Đây là mục tiêu cuối cùng, chỉ thực hiện khi đạt FR-807.

### 1.4 Tuyên bố miễn trừ
Kết quả của hệ thống là **thông tin tham khảo dựa trên thống kê quá khứ**, không phải khuyến nghị đầu tư và không đảm bảo lợi nhuận. Mọi báo cáo xuất ra phải kèm dòng cảnh báo này. Disclaimer hiển thị song ngữ Việt – Anh trên mọi trang dashboard, báo cáo và kênh gửi. Khi phát hành ra ngoài, nội dung và vị trí disclaimer phải qua rà soát pháp lý (FR-807).

### 1.5 Thuật ngữ
| Thuật ngữ | Ý nghĩa |
|---|---|
| EOD | End-of-day, dữ liệu chốt cuối phiên |
| OHLCV | Open, High, Low, Close, Volume |
| Adapter | Lớp bọc tích hợp một hệ thống/nguồn bên ngoài vào giao diện (port) chuẩn của lõi |
| Analyzer | Module phân tích theo một nguyên lý/phương pháp, đầu ra là `Signal` chuẩn |
| Signal | Kết quả chuẩn hóa của một Analyzer (hướng, cường độ, độ tin cậy, lý do) |
| Ensemble / Aggregator | Module tổng hợp nhiều Signal thành dự báo cuối cùng |
| Walk-forward | Phương pháp kiểm thử trượt theo thời gian, chỉ dùng dữ liệu quá khứ tại mỗi thời điểm |
| Look-ahead bias | Lỗi dùng thông tin tương lai khi tính toán/kiểm thử |
| Baseline | Cách dự báo đơn giản dùng làm mốc so sánh |
| Tỷ lệ nền | Tỷ lệ xuất hiện tự nhiên của một nhãn, tức là mức đúng khi đoán mò nhãn đó |
| Coverage (độ phủ) | Tỷ lệ dự báo có nêu hướng tăng hoặc giảm |
| Cửa sổ kiểm tra | Một đoạn 6 tháng dùng để chấm dự báo trong backtest (12.3) |
| Holdout | Các cửa sổ kiểm tra cuối, được khóa lại, chỉ mở khi cần xác nhận kết quả |
| Dự báo thật | Dự báo được lưu trước khi biết kết quả (định nghĩa đầy đủ ở FR-904) |

---

## 2. Mục tiêu & tiêu chí thành công

| ID | Mục tiêu | Tiêu chí đo lường (đề xuất, cần xác nhận) |
|---|---|---|
| G-01 | Có pipeline dữ liệu EOD tự động, đáng tin cậy | Cập nhật hằng ngày sau phiên; tỷ lệ chạy thành công ≥ 99% trong 30 ngày liên tục |
| G-02 | Kết hợp được ≥ 4 nguyên lý phân tích độc lập | Có tối thiểu 4 Analyzer hoạt động và được tổng hợp |
| G-03 | Dự báo có giá trị thống kê so với baseline | Đo trên các cửa sổ kiểm tra walk-forward (12.3), theo từng mã và gộp; **h5 là khung chính** để kết luận. Hai chỉ số chính, đều kèm khoảng tin cậy 95%: (1) chênh lệch balanced accuracy 3 lớp so với từng baseline; (2) chênh lệch tỷ lệ đúng hướng so với **tỷ lệ nền** của chính các hướng đã dự báo, luôn kèm coverage (cách tính ở FR-703). Không đặt con số mục tiêu cố định. Chỉ kết luận “tốt hơn” khi đạt cả hai (mục 11). Brier chỉ để tham khảo cho tới khi xác suất được hiệu chỉnh (FR-610) |
| G-04 | Mở rộng dễ dàng | Thêm 1 nguồn dữ liệu hoặc 1 Analyzer mới **không phải sửa code lõi**, chỉ thêm 1 module + cấu hình |
| G-05 | Kết quả minh bạch, giải thích được | Mỗi dự báo kèm danh sách Signal thành phần và trọng số đóng góp |
| G-06 | Tái lập được | Cùng dữ liệu + cấu hình + seed ⇒ cùng kết quả |
| G-07 | Tự đánh giá liên tục & cải tiến có kiểm soát | Mọi Forecast đáo hạn được chấm điểm tự động ở lần chạy kế tiếp sau khi có dữ liệu; báo cáo ngày có scorecard thực tế so với baseline sống và dải kỳ vọng từ backtest; mọi thay đổi trạng thái học hoặc cấu trúc có lineage, điều kiện chấp nhận và rollback được; không thay đổi cấu trúc nào lên production mà không qua cổng FR-1109 |

> Lưu ý: thị trường có nhiễu lớn; G-03 là mục tiêu cần *chứng minh bằng backtest*, không phải cam kết. Nếu không đạt, kết luận “không có edge” cũng là kết quả hợp lệ của giai đoạn pilot.
>
> Dữ liệu thực tế tích lũy rất chậm (xem M11 – cơ sở thiết kế): G-03 được chứng minh trên backtest OOS. Forward test dùng để kiểm tra kết quả thực tế **nhất quán** với backtest và phát hiện suy giảm, không đủ để tự chứng minh edge trong thời gian PoC.

---

## 3. Đối tượng sử dụng

| Vai trò | Nhu cầu chính |
|---|---|
| Chủ hệ thống / nhà đầu tư cá nhân | Xem xu thế hằng ngày trên dashboard, xem lý do, tra cứu lịch sử dự báo; duyệt trạng thái học và promotion (M11) |
| Nhà phát triển / quant | Thêm nguồn dữ liệu, thêm phương pháp phân tích, chạy backtest, tinh chỉnh tham số |
| Quản trị VPS | Triển khai, giám sát, sao lưu, xử lý sự cố |
| Người dùng bên ngoài (mục tiêu cuối cùng, sau FR-807) | Xem dự báo và hiệu quả thực tế trên dashboard, song ngữ |

---

## 4. Ràng buộc & giả định

### 4.1 Ràng buộc
| ID | Ràng buộc |
|---|---|
| C-01 | Chạy trên **VPS Linux** (đề xuất tối thiểu 2 vCPU / 4 GB RAM / 40 GB SSD), không phụ thuộc GPU. Riêng Phase 1 chạy trên máy cá nhân; triển khai lên VPS từ Phase 2. |
| C-02 | Không yêu cầu real-time; tác vụ chạy theo **lịch (batch)** sau khi đóng phiên (HOSE đóng cửa ~15:00, dữ liệu chốt thường sẵn sàng chiều/tối cùng ngày). |
| C-03 | Giai đoạn PoC: **đúng 5 mã VN30 chọn ngẫu nhiên** (MBB, SSI, STB, VCB, VNM; quy trình chọn và hạn chế xem 12.2). Không chọn lại theo kết quả backtest. |
| C-04 | PoC **chỉ dùng nguồn dữ liệu miễn phí** (chi phí dữ liệu = 0). Các nguồn miễn phí thường không chính thức, không có SLA, có thể đổi API, giới hạn tần suất, hoặc vi phạm điều khoản ⇒ phải cô lập sau adapter và lưu raw. Phase 1 chấp nhận chỉ có một nguồn là file CafeF; nguồn dự phòng và đối chiếu chéo (FR-110) làm từ Phase 2. Nếu kết luận PoC khả quan, việc chuyển sang nguồn trả phí được đánh giá lại ở cổng Phase 1→2. |
| C-05 | Quy tắc thị trường VN phải được cấu hình được (biên độ giá HOSE ±7%, lô 100 CP, phí giao dịch, thuế bán 0,1%, lịch nghỉ lễ). Các thông số này có thể thay đổi theo quy định ⇒ không hard-code. Mô phỏng trên quá khứ phải dùng đúng quy tắc có hiệu lực tại từng ngày. |
| C-06 | Truy cập VPS qua **SSH cổng 22**; địa chỉ, người dùng, mật khẩu lấy từ biến môi trường `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` trên máy triển khai. Các giá trị này không được ghi vào mã nguồn, cấu hình, log hay tài liệu (FR-1005). Hệ điều hành, cấu hình máy, Docker trên VPS chưa xác định ⇒ kiểm tra tự động ở lần triển khai đầu. |
| C-07 | Giai đoạn đầu kết quả **chỉ dùng cá nhân**. Phát hành cho người khác là mục tiêu cuối cùng, chỉ thực hiện khi đạt các điều kiện FR-807. |

### 4.2 Giả định
- A-01: Có thể lấy ≥ 8–10 năm dữ liệu OHLCV ngày cho 5 mã pilot **từ nguồn miễn phí**. **Đã kiểm tra ngày 2026-12-19:** file CafeF đủ cho cả 5 mã, mã ngắn nhất (MBB) có từ 01/11/2011. File thường ra trong khoảng 21:33–22:16 và địa chỉ tải theo một mẫu ổn định. Không tìm thấy điều khoản về tải tự động; chủ dự án đã biết và chọn bật mặc định. Nếu bị chặn thì quay về tải tay.
- A-02: File CafeF có giá đã điều chỉnh nhưng **không có** danh sách sự kiện doanh nghiệp. Ngày và hệ số điều chỉnh được **suy ra** bằng cách so hai loại giá. Người dùng có thể **nhập tay** để xác minh hoặc thay thế, nhưng không bắt buộc (FR-105).
- A-03: Dữ liệu cơ bản (BCTC theo quý) và dòng tiền khối ngoại là *tùy chọn*, bổ sung ở phase sau.
- A-04: Một người vận hành, không cần đa người dùng/phân quyền phức tạp ở giai đoạn đầu. Khi phát hành (FR-807) cần đa người dùng và phân quyền.

---

## 5. Kiến trúc tổng quan

### 5.1 Nguyên tắc thiết kế
1. **Ports & Adapters (Hexagonal)**: lõi định nghĩa *giao diện (port)*; mọi tích hợp bên ngoài (nguồn dữ liệu, lưu trữ, thông báo, API) là *adapter*.
2. **Plugin registry**: Analyzer, DataSource, Notifier… đăng ký theo tên, bật/tắt và cấu hình qua file YAML, không cần sửa lõi.
3. **Dữ liệu chuẩn hóa nội bộ (canonical model)**: mọi nguồn đều được chuyển về một schema chung trước khi vào pipeline.
4. **Pure & deterministic**: Analyzer là hàm thuần trên dữ liệu đầu vào (không gọi mạng), giúp dễ test/backtest.
5. **Point-in-time correctness**: tại thời điểm *t*, mọi tính toán chỉ được thấy dữ liệu ≤ *t*.
6. **Config-driven**: ngưỡng, tham số, danh sách mã, trọng số khởi tạo nằm trong cấu hình có version.
7. **Học có kiểm soát (controlled learning)**: hệ thống tự *đo* chất lượng dự báo mỗi ngày và tự *tái học* trạng thái đã học (trọng số, hiệu chỉnh xác suất, model ML) theo lịch, có rào chắn và rollback. Thay đổi *cấu trúc* (Analyzer, tham số, cách tổng hợp, định nghĩa nhãn) chỉ đi qua quy trình có bằng chứng và con người duyệt (M11).

### 5.2 Sơ đồ khối

```
            ┌────────────────────── Scheduler / Orchestrator (M9) ──────────────────────┐
            │                                                                            │
┌──────────────────┐   ┌───────────────┐   ┌────────────────┐   ┌─────────────────────┐
│ DataSource       │   │ Data Quality &│   │ Feature /      │   │ Analyzers (M5)      │
│ Adapters (M1)    │──▶│ Preprocess    │──▶│ Indicator      │──▶│  Technical          │
│  - File CafeF    │   │ (M3)          │   │ Engine (M4)    │   │  Price-Volume/Wyckoff│
│  - API (Phase 2) │   └──────┬────────┘   └────────────────┘   │  Statistical/Quant  │
│  - (mở rộng…)    │          │                                  │  Machine Learning   │
└──────────────────┘          ▼                                  │  Fundamental (opt.) │
                      ┌───────────────┐                          └─────────┬───────────┘
                      │ Storage (M2)  │◀──────── Signals ───────────────────┤
                      │ Repository    │                                    ▼
                      │ Adapters      │                          ┌─────────────────────┐
                      └──────┬────────┘                          │ Aggregator /        │
                             │                                   │ Ensemble (M6)       │
                             ▼                                   └─────────┬───────────┘
                    ┌──────────────────┐                                   ▼
                    │ Backtest &       │◀──────────────────────── Forecast (xu thế, xác suất,
                    │ Validation (M7)  │                           mức giá quan trọng, lý do)
                    └──────────────────┘                                   │
                                                                           ▼
                                                           ┌─────────────────────────────┐
                                                           │ Delivery Adapters (M8)      │
                                                           │ CLI · REST API · Report ·   │
                                                           │ Telegram/Email · Dashboard  │
                                                           └─────────────────────────────┘
        Cross-cutting (M10): Config · Logging · Metrics · Plugin Registry · Secrets
        Vòng lặp (M11): Forecast đã lưu ──(đủ N phiên)──▶ Evaluate ─▶ Scorecard & Monitor
                        ─▶ Tái học trạng thái học (tự động, có rào chắn) ─▶ Aggregator / ML
                        ─▶ Đề xuất cải tiến cấu trúc (người duyệt, qua backtest + shadow)
```

### 5.3 Các port (giao diện) chính
Mô tả khái niệm; ngôn ngữ cụ thể xem mục 9.

| Port | Trách nhiệm | Adapter mẫu |
|---|---|---|
| `MarketDataSource` | Lấy OHLCV, danh sách mã, chỉ số, sự kiện doanh nghiệp theo khoảng ngày | CSV/Parquet (file CafeF), API của công ty chứng khoán |
| `FundamentalDataSource` (tùy chọn) | Lấy chỉ tiêu BCTC theo quý | API nguồn dữ liệu, CSV |
| `Repository` | Lưu/đọc dữ liệu giá, tín hiệu, dự báo, kết quả backtest | SQLite, PostgreSQL, DuckDB/Parquet |
| `Analyzer` | Nhận chuỗi dữ liệu → trả `Signal` | MA-Trend, RSI, Wyckoff-lite, GARCH, LightGBM… |
| `Aggregator` | Nhận nhiều `Signal` → trả `Forecast` | Weighted-vote, Stacking, Regime-aware |
| `Notifier` / `Exporter` | Phát hành báo cáo | Telegram, Email, Markdown/HTML/PDF, REST |
| `Scheduler` | Kích hoạt job theo lịch | cron, APScheduler |

---

## 6. Yêu cầu chức năng

Ký hiệu ưu tiên (MoSCoW): **M** = Must, **S** = Should, **C** = Could. Cột *Phase* tham chiếu mục 11.

### M1 – Thu thập dữ liệu (Data Ingestion)

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-101 | Lấy OHLCV ngày theo mã và khoảng ngày từ nguồn miễn phí. **Phase 1:** một nguồn duy nhất là **file CafeF**, **mặc định tự kiểm tra và tải hằng ngày**, và vẫn nạp tay được; mọi báo cáo phải ghi rõ dữ liệu chưa được đối chiếu với nguồn độc lập. **Phase 2:** thêm ít nhất **một nguồn API miễn phí**. Không được yêu cầu trả phí/đăng ký gói trả phí để chạy PoC. | M | 1 (file), 2 (API) |
| FR-102 | Mỗi nguồn là một adapter cài `MarketDataSource`; chọn nguồn qua cấu hình. Phase 1 cấu hình một nguồn chính là file CafeF, không có nguồn dự phòng. Từ Phase 2 hỗ trợ **fallback** sang nguồn dự phòng khi nguồn chính lỗi. | M | 1, 2 (fallback) |
| FR-103 | Hỗ trợ **backfill** lịch sử (một lần) và **cập nhật gia tăng** hằng ngày (chỉ lấy phần mới, idempotent – chạy lại không tạo trùng). | M | 1 |
| FR-104 | Lấy danh sách thành phần VN30 và chỉ số VN30, VNINDEX (để tính sức mạnh tương đối, beta, bối cảnh thị trường). | S | 1 |
| FR-105 | Lấy sự kiện doanh nghiệp (cổ tức tiền/cổ phiếu, chia tách, phát hành thêm) hoặc giá điều chỉnh. Nếu nguồn miễn phí không có/không đủ tin cậy: hỗ trợ **file sự kiện thủ công** (CSV/YAML) cho 5 mã pilot làm nguồn thay thế (adapter `ManualCorporateActions`). **Thiếu thông tin sự kiện không được chặn bước nào:** ngày chưa nhập dùng hệ số suy ra từ giá điều chỉnh của nguồn và được đánh dấu “chưa xác minh”; sự kiện nhập tay luôn được ưu tiên. | M | 1 |
| FR-106 | Lấy dữ liệu bổ sung nếu nguồn có: giao dịch khối ngoại, tự doanh, thỏa thuận. | C | 3 |
| FR-107 | Lấy chỉ tiêu cơ bản theo quý (EPS, ROE, P/E, P/B…). | C | 3 |
| FR-108 | Có cơ chế retry với backoff, rate-limit, timeout; ghi log lỗi theo từng mã/ngày. | M | 1 |
| FR-109 | Lưu **dữ liệu thô nguyên bản** (raw) tách khỏi dữ liệu đã chuẩn hóa để có thể xử lý lại. Do nguồn miễn phí có thể thay đổi/biến mất, raw lưu cục bộ là bản sao lịch sử duy nhất ⇒ nâng lên **Must** và nằm trong phạm vi sao lưu (FR-204). | M | 1 |
| FR-110 | **Đối chiếu chéo** dữ liệu của cùng một mã giữa ≥ 2 nguồn miễn phí độc lập trên mẫu ngày; báo cáo chênh lệch vượt ngưỡng cấu hình (giá đóng cửa, khối lượng, ngày thiếu). Dùng để đánh giá độ tin cậy nguồn miễn phí. Phase 1 chỉ có một nguồn, nên dùng phép so với giá điều chỉnh của CafeF ở FR-303 để phát hiện sự kiện bị thiếu. | S | 2 |
| FR-111 | Mọi lần gọi hoặc tải từ nguồn miễn phí tuân thủ giới hạn tần suất/điều khoản (xem NFR-11): lưu cục bộ, không tải lại các phiên đã đóng và đã có, trừ khi cần so lại để phát hiện dữ liệu bị sửa. Dữ liệu đã lưu **không được** làm hệ thống bỏ qua lần thử lại khi nguồn chưa có phiên mới nhất (FR-902). | M | 1 |

### M2 – Lưu trữ (Storage)

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-201 | Lưu dữ liệu giá chuẩn hóa, sự kiện doanh nghiệp, tín hiệu, dự báo, kết quả backtest, metadata chạy (phiên bản cấu hình, thời điểm, nguồn). | M | 1 |
| FR-202 | Truy cập qua `Repository` port; bản đầu dùng **SQLite hoặc DuckDB/Parquet**, có thể chuyển PostgreSQL mà không đổi lõi. | M | 1 |
| FR-203 | Có migration schema có version. | S | 1 |
| FR-204 | Sao lưu định kỳ ra nơi ngoài VPS (object storage/ổ đĩa khác) và có hướng dẫn khôi phục. | S | 2 |
| FR-205 | Mọi bản ghi dự báo lưu kèm **thời điểm tạo** và **phiên bản mô hình/cấu hình** để đối chiếu thực tế về sau (không ghi đè). | M | 1 |

### M3 – Kiểm tra chất lượng & tiền xử lý (Data Quality)

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-301 | Kiểm tra ràng buộc: `low ≤ open,close ≤ high`, giá/khối lượng ≥ 0, không trùng ngày, thứ tự thời gian. | M | 1 |
| FR-302 | Phát hiện ngày thiếu (so với lịch giao dịch), bất thường (nhảy giá vượt biên độ, khối lượng = 0 bất thường) và đưa vào báo cáo chất lượng. So danh sách ngày giữa file giá gốc, file giá điều chỉnh và VNINDEX, rồi báo ngày bị thiếu ở từng file. Phiên **chỉ thiếu ở file giá gốc** được quy đổi ngược từ giá điều chỉnh (FR-303). Phiên **thiếu ở cả hai file** thì để trống, không điền giá đoán; chỉ báo tính trên các phiên có giá. | M | 1 |
| FR-303 | **Điều chỉnh giá** theo sự kiện doanh nghiệp, lưu cả giá gốc và giá điều chỉnh; Analyzer dùng giá điều chỉnh theo mặc định. Tại thời điểm *t*, các **mức giá tuyệt đối** (hỗ trợ/kháng cự, trần/sàn) chỉ dùng sự kiện có ngày GDKHQ ≤ *t*; mô phỏng giao dịch dùng giá gốc. **Khối lượng** chỉ điều chỉnh theo sự kiện làm thay đổi số cổ phiếu (cổ tức cổ phiếu, thưởng, chia tách, phát hành thêm), **không** theo cổ tức tiền. Khi một mã có **nhiều sự kiện trong cùng ngày**, hệ số phải tính gộp trong một công thức, không nhân các hệ số riêng lẻ. **Quy đổi ngược:** phiên chỉ thiếu ở file giá gốc có giá gốc = giá điều chỉnh của nguồn / hệ số của hệ thống, và phải được đánh dấu “quy đổi”. Phải so giá tự điều chỉnh với giá điều chỉnh của nguồn và báo mọi chỗ lệch quá ngưỡng cấu hình (mặc định 0,5%) để phát hiện sự kiện bị thiếu; phiên “quy đổi” không được tính vào phép so này, vì hai giá không còn độc lập. **Sự kiện suy ra** (FR-105) cũng không kiểm được bằng phép so này, nên phải được liệt kê riêng là “chưa xác minh”. Nó không làm đổi khối lượng vì không rõ loại, và không bị coi là “nghi vấn thiếu sự kiện” ở FR-1101. | M | 1 |
| FR-304 | Quản lý lịch giao dịch VN (cuối tuần, nghỉ lễ) qua cấu hình/nguồn bên ngoài. Ngày nghỉ theo **lịch nghỉ lễ của Nhà nước**, gồm nghỉ bù và hoán đổi; không chờ thông báo riêng của HOSE. | M | 1 |
| FR-305 | Xử lý mã bị tạm ngừng giao dịch / chưa đủ dữ liệu: đánh dấu và bỏ qua có lý do, không làm hỏng pipeline. | S | 1 |
| FR-306 | Dữ liệu không đạt chất lượng ngưỡng cấu hình thì **chặn bước phân tích** cho mã đó và cảnh báo. | S | 2 |

### M4 – Feature / Indicator Engine

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-401 | Cung cấp thư viện chỉ báo dùng chung, tính vectorized, có cache để nhiều Analyzer không tính lặp. | M | 1 |
| FR-402 | Nhóm xu hướng: SMA/EMA, MACD, ADX/DMI, Parabolic SAR, Ichimoku. | M | 1 |
| FR-403 | Nhóm động lượng: RSI, Stochastic, ROC, CCI, Williams %R. | M | 1 |
| FR-404 | Nhóm biến động: Bollinger Bands, ATR, độ lệch chuẩn lịch sử, Keltner/Donchian. | M | 1 |
| FR-405 | Nhóm khối lượng: OBV, MFI, Chaikin AD, VWAP theo kỳ, volume ratio so với trung bình. | M | 1 |
| FR-406 | Tính đặc trưng thống kê: lợi suất log, độ lệch/độ nhọn, tự tương quan, Hurst exponent, beta/tương quan với VNINDEX, sức mạnh tương đối (RS). | S | 2 |
| FR-407 | Mỗi chỉ báo khai báo **tham số mặc định** và **cửa sổ lookback tối thiểu**; không xuất giá trị khi chưa đủ dữ liệu (NaN thay vì giá trị sai). | M | 1 |
| FR-408 | Thêm chỉ báo mới bằng cách đăng ký hàm vào registry. | M | 1 |

### M5 – Các Analyzer (nguyên lý phân tích)

**Yêu cầu chung cho mọi Analyzer**

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-501 | Cài giao diện `Analyzer`: đầu vào là dữ liệu đến thời điểm *t*, đầu ra là một hoặc nhiều **`Signal`** gồm: `symbol`, `as_of_date`, `analyzer_id`, `horizon`, `direction` (−1/0/+1 hoặc xác suất 3 lớp), `strength` [0..1], `confidence` [0..1], `rationale` (văn bản/đặc trưng chính), `metadata`. | M | 1 |
| FR-502 | Analyzer độc lập, không phụ thuộc lẫn nhau; có thể bật/tắt và đặt tham số qua cấu hình. | M | 1 |
| FR-503 | Analyzer **không** truy cập mạng hay trạng thái toàn cục; không đọc dữ liệu sau *t* (kiểm tra tự động bằng test). | M | 1 |
| FR-504 | Mỗi Analyzer khai báo: dữ liệu đầu vào cần có, lookback tối thiểu, khung thời gian hỗ trợ, tham số mặc định. | M | 1 |

**Các nguyên lý phân tích cần hỗ trợ**

| ID | Analyzer / Nguyên lý | Nội dung tối thiểu | Ưu tiên | Phase |
|---|---|---|---|---|
| FR-510 | **Phân tích xu hướng (Trend following)** | Giao cắt MA ngắn/dài, vị trí giá so với MA, MACD, ADX (độ mạnh xu hướng), Ichimoku; xác định xu hướng chính/phụ theo lý thuyết Dow (đỉnh/đáy cao–thấp dần). | M | 1 |
| FR-511 | **Động lượng & quá mua/quá bán (Oscillator)** | RSI, Stochastic, CCI; phân kỳ (divergence) giá–chỉ báo; chỉ có ý nghĩa khi kết hợp trạng thái xu hướng/đi ngang. | M | 1 |
| FR-512 | **Biến động & Breakout** | Bollinger squeeze, ATR, Donchian breakout, mức hỗ trợ/kháng cự động (pivot, đỉnh/đáy gần nhất). | M | 1 |
| FR-513 | **Giá – khối lượng (Volume/Wyckoff-lite)** | OBV, MFI, volume spike, xác nhận breakout bằng khối lượng, nhận diện giai đoạn tích lũy/phân phối đơn giản. | S | 2 |
| FR-514 | **Mô hình nến & mô hình giá** | Nhóm nến đảo chiều/tiếp diễn phổ biến (engulfing, hammer, doji, morning/evening star…), mô hình giá đơn giản (double top/bottom). Có kiểm thử thống kê xem mô hình có thực sự có giá trị dự báo trên dữ liệu VN. | C | 2 |
| FR-515 | **Thống kê / Định lượng (Quant)** | Hồi quy xu hướng, kiểm định tính dừng (ADF), Hurst (xu hướng vs hồi quy về trung bình), z-score lệch khỏi trung bình, mô hình biến động (EWMA/GARCH), tính mùa vụ (theo tháng/ngày trong tuần), sức mạnh tương đối so với VNINDEX/VN30. | S | 2 |
| FR-516 | **Học máy (ML)** | Mô hình phân loại xu thế (ví dụ gradient boosting/random forest/logistic regression) trên đặc trưng từ M4, huấn luyện walk-forward, có hiệu chỉnh xác suất (calibration), lưu model artifact có version. Mô hình sâu (LSTM/Transformer) là mở rộng sau. | S | 3 |
| FR-517 | **Dòng tiền & thị trường chung** | Xu hướng thị trường chung (VNINDEX/VN30), độ rộng thị trường (số mã tăng/giảm – lấy từ nguồn chỉ số/toàn sàn, không tính từ 5 mã pilot), dòng tiền khối ngoại (nếu có dữ liệu) làm bối cảnh/bộ lọc. | C | 3 |
| FR-518 | **Cơ bản (bổ trợ)** | Định giá tương đối (P/E, P/B so với lịch sử & ngành), tăng trưởng EPS, ROE; chỉ dùng làm tín hiệu cho khung dài nhất đang bật (h20 trong PoC) hoặc làm bộ lọc. | C | 3 |
| FR-519 | **Elliott Wave / các phương pháp chủ quan** | Không đưa vào lõi; nếu có chỉ là Analyzer thử nghiệm, phải qua cùng quy trình backtest và có thể bị loại nếu không chứng minh được giá trị. | C | 4 |

### M6 – Tổng hợp & dự báo (Aggregator / Ensemble)

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-601 | Tổng hợp các `Signal` cùng `symbol`/`horizon` thành **`Forecast`**. Signal không mang thông tin (cường độ hoặc độ tin cậy bằng 0) **không được làm loãng** kết quả: có hay không có nó, điểm của từng lớp và mức đồng thuận phải như nhau. | M | 1 |
| FR-602 | Định nghĩa **nhãn xu thế** rõ ràng, cấu hình được, dựa trên lợi suất tương lai (giá điều chỉnh) sau *N* phiên so với ngưỡng: `UP` nếu lợi suất > ngưỡng, `DOWN` nếu < −ngưỡng, còn lại `SIDEWAYS`. *N* phiên đếm theo lịch giao dịch, không theo số dòng có trong dữ liệu; phiên đích không có giá thì không có nhãn. **Đã chốt (13.2-2):** hai khung **h5** (5 phiên) và **h20** (20 phiên); ngưỡng theo biến động: `thr = k × ATR14/close × √N`, **k = 0,5**, ATR tính tại thời điểm dự báo. Phương pháp ngưỡng cố định *x%* vẫn được hỗ trợ để so sánh. Đổi khung hoặc `k` là thay đổi model spec (FR-1108), phải qua sổ thí nghiệm (FR-1110), không chỉnh theo kết quả holdout. Khung 60 phiên không dùng trong PoC; có thể thêm sau bằng cấu hình. | M | 1 |
| FR-603 | `Forecast` gồm: xu thế dự báo, **xác suất cho từng lớp**, độ tin cậy tổng hợp, khung thời gian, các mức hỗ trợ/kháng cự quan trọng, mức độ đồng thuận/mâu thuẫn giữa các Analyzer, danh sách Signal đóng góp. | M | 1 |
| FR-604 | Phương pháp tổng hợp là **plugin**. Phải có tối thiểu: (a) bỏ phiếu có trọng số, (b) trọng số học từ hiệu quả lịch sử (walk-forward). (b) cần lịch sử Signal + nhãn từ backtest nên làm sau M7, và được tái học định kỳ khi vận hành theo FR-1107. | M | 1 (a), 2 (b) |
| FR-605 | Hỗ trợ **stacking/meta-model** (mô hình học cách kết hợp các Signal). | S | 3 |
| FR-606 | Hỗ trợ **regime-aware weighting**: nhận diện trạng thái thị trường (xu hướng / đi ngang / biến động cao) và đổi trọng số tương ứng (vd. giảm trọng số oscillator khi ADX cao). | S | 3 |
| FR-607 | Khi dữ liệu không đủ hoặc các Analyzer mâu thuẫn mạnh ⇒ đánh dấu dự báo là `uncertain` (không chắc chắn) kèm độ tin cậy thấp. Dấu này **tách biệt** với xu thế: dự báo vẫn giữ lớp có điểm cao nhất, không tự chuyển thành `SIDEWAYS`. Nếu nhiều lớp có điểm cao nhất bằng nhau thì chọn `SIDEWAYS` và đánh dấu `uncertain`. | M | 1 |
| FR-608 | Sinh **giải thích tự nhiên** (vd. “MA20 cắt lên MA50, ADX=28, RSI=62 chưa quá mua, khối lượng xác nhận”), dựa trên `rationale` của các Signal. | M | 2 |
| FR-609 | Trọng số **khởi tạo/tĩnh** và ngưỡng nằm trong cấu hình có version (model spec). Trọng số và hiệu chỉnh **học được** là trạng thái học, có version riêng (FR-1108). Mọi thay đổi tạo phiên bản mới, không ghi đè kết quả cũ. | M | 1 |
| FR-610 | **Hiệu chỉnh xác suất (calibration) của Forecast**: xác suất hiển thị cho người dùng phải được hiệu chỉnh walk-forward (isotonic / Platt / temperature) trên lịch sử (Forecast, nhãn) có purge. Khi chưa đủ mẫu, đầu ra được gọi là “điểm tin cậy” thay vì “xác suất”. Calibrator là một phần trạng thái học (FR-1107). | S | 2 |

### M7 – Backtest & Kiểm định (Validation)

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-701 | Backtest **walk-forward / expanding-window** trên dữ liệu lịch sử; tại mỗi ngày chỉ dùng dữ liệu ≤ ngày đó (point-in-time). | M | 1 |
| FR-702 | Chấm dự báo trên nhiều **cửa sổ kiểm tra 6 tháng** nối tiếp, không chồng nhau (12.3); mỗi cửa sổ chỉ được dự báo bằng dữ liệu có trước nó. Khi học hoặc chỉnh tham số phải tách train / validation theo thời gian, có *purging/embargo* khi nhãn chồng lấn (nhãn 20 phiên chồng lấn mạnh giữa các ngày liên tiếp). Các cửa sổ cuối được **khóa** (holdout): không dùng để chỉnh tham số, mở lần lượt từ cửa sổ sớm nhất, mỗi lần một cửa sổ, chỉ để xác nhận kết quả. Cửa sổ đã mở được coi là đã dùng và chuyển sang nhóm dùng lại được. Mỗi lần mở phải được ghi nhận (thời điểm, cấu hình) và nêu trong báo cáo. Dự báo có kết quả rơi sang cửa sổ còn khóa thì không được chấm. | M | 1 |
| FR-703 | **Đánh giá chất lượng dự báo**: accuracy, balanced accuracy, precision/recall/F1 theo lớp, confusion matrix, Brier score / log-loss, calibration curve, hit-rate theo mức độ tin cậy. **Tỷ lệ đúng hướng** (directional accuracy) là tỷ lệ dự báo `UP`/`DOWN` có nhãn thực tế **trùng với hướng đó**; giá đi đúng chiều nhưng chưa vượt ngưỡng FR-602 là sai. Chỉ số này luôn đi kèm coverage và tỷ lệ nền trong cùng khoảng thời gian. Dự báo `uncertain` vẫn được tính vào mọi chỉ số; kết quả tách riêng hai nhóm chỉ để tham khảo. Hai chỉ số chính của G-03 phải có khoảng tin cậy 95% và số mẫu hiệu dụng ngay từ Phase 1, có tính đến nhãn chồng lấn và 5 mã tương quan cao. | M | 1 |
| FR-704 | **Đánh giá chiến lược giao dịch mô phỏng** (nếu dùng dự báo để vào/ra lệnh): lợi nhuận, CAGR, Sharpe/Sortino, max drawdown, win rate, profit factor, số lệnh, turnover. Chỉ mua rồi bán, **không bán khống**. Có quản trị rủi ro tối thiểu: cắt lỗ theo ATR, tỷ trọng tối đa mỗi mã và mỗi ngành. Quy tắc mua bán phải đăng ký thí nghiệm trước khi chạy (FR-1110). Thuộc Phase 4 (13.2-9), nhưng được làm trước theo ngoại lệ ở mục 11. | S | 4 |
| FR-705 | Mô hình hóa chi phí: phí giao dịch, thuế bán, trượt giá (slippage), lô 100, biên độ ±7% (không khớp được ở giá trần/sàn), thời gian chờ cổ phiếu về (T+), giới hạn lệnh theo thanh khoản – cấu hình được, có ngày hiệu lực (C-05). Báo cáo kết quả ở nhiều mức chi phí. Đi cùng FR-704. | S | 4 |
| FR-706 | So sánh với **baseline**: dự báo ngẫu nhiên; majority-class (luôn chọn lớp phổ biến nhất); “nhãn đã biết gần nhất” (persistence – nhãn của *t − N*, vì nhãn của các ngày sau chưa biết tại *t*); luôn `UP` (tương ứng buy & hold); và **theo tần suất lịch sử** (climatology – xác suất mỗi lớp bằng tỷ lệ lớp đó trong dữ liệu đã biết). Climatology là mốc so sánh cho Brier, vì các baseline còn lại chỉ đưa ra một nhãn nên có Brier rất kém và dễ bị vượt. Baseline giữ VN30 chỉ cần khi có mô phỏng chiến lược (FR-704); thiếu chỉ số VN30 thì được dùng quỹ `E1VFVN30` nếu ghi rõ đây là quỹ. | M | 1 |
| FR-707 | Kiểm định ý nghĩa thống kê (vd. bootstrap/permutation test, so sánh với phân phối ngẫu nhiên) để tránh kết luận từ may rủi. Phải tính đến việc nhãn chồng lấn (block bootstrap) và 5 mã pilot tương quan cao (không coi là 5 mẫu độc lập). Phase 1 chỉ cần khoảng tin cậy (FR-703). | S | 2 |
| FR-708 | Đánh giá **từng Analyzer riêng lẻ** và **ablation** (bỏ từng Analyzer khỏi ensemble) để biết đóng góp thực. | M | 2 |
| FR-709 | Phân tích độ nhạy tham số; cảnh báo nguy cơ **overfitting** (số tham số/số quan sát, chênh lệch in-sample vs out-of-sample). | S | 2 |
| FR-710 | Cảnh báo **survivorship bias** (VN30 thay đổi thành phần mỗi kỳ review; 5 mã pilot là thành viên *hiện tại* nên quá khứ bị nhìn lạc quan): ghi rõ giả định rổ trong mọi báo cáo backtest, hoặc dùng thành phần theo thời điểm nếu có dữ liệu. Nâng lên **Must** cho PoC vì chỉ cần gắn cảnh báo, chi phí thấp. | M | 1 |
| FR-711 | Backtest tái lập: lưu cấu hình, phiên bản code, seed, kết quả; xuất báo cáo (bảng + biểu đồ). | M | 1 |
| FR-712 | **Forward test (paper-trading)**: tự động đối chiếu dự báo đã lưu với giá thực tế khi đủ *N* phiên và cập nhật thống kê độ chính xác thực. Dự báo thật được lưu từ Phase 1 (FR-901, FR-904), việc chấm điểm bắt đầu ở Phase 2; chi tiết ở M11 (FR-1101…1103). | M | 2 |

### M8 – Phân phối kết quả (Delivery)

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-801 | **CLI**: chạy ingest, analyze, backtest, report cho một/nhiều mã và khoảng ngày. | M | 1 |
| FR-802 | **Báo cáo** theo mã và tổng hợp: Markdown/HTML (PDF tùy chọn) gồm xu thế dự báo, xác suất, mức hỗ trợ/kháng cự, lý do, biểu đồ giá + chỉ báo chính, cảnh báo miễn trừ. Song ngữ (NFR-12); là nguồn nội dung lưu trữ được, dashboard hiển thị cùng nội dung. | M | 2 |
| FR-803 | **REST API** (chỉ đọc): dự báo mới nhất, lịch sử dự báo, kết quả backtest, trạng thái dữ liệu, scorecard thực tế, cảnh báo, việc chờ duyệt. Là nguồn dữ liệu cho dashboard. | M | 2 |
| FR-804 | **Thông báo đẩy (tùy chọn)** qua Telegram và/hoặc Email: cảnh báo mức `alert`, pipeline không chạy, việc chờ duyệt quá hạn; tùy chọn tóm tắt ngày hoặc đổi trạng thái xu thế. **Mặc định tắt** (13.2-12: cảnh báo chỉ hiển thị trên dashboard). Bật lại chỉ cần đổi cấu hình, không sửa code. | C | 3 |
| FR-805 | **Dashboard web – kênh nhận kết quả chính** (13.2-5): dự báo mới nhất theo mã/horizon kèm giải thích; biểu đồ giá, chỉ báo, mức hỗ trợ/kháng cự; lịch sử dự báo so với thực tế; scorecard thực tế (M11); trạng thái dữ liệu và sức khỏe hệ thống **tính tại thời điểm xem**, để vẫn báo được dữ liệu cũ khi pipeline không chạy; liệt kê các phiên bị lỡ hoặc lỗi kể từ lần chạy thành công gần nhất (dashboard là nơi duy nhất hiện cảnh báo, R-16); danh sách việc chờ duyệt (trạng thái học, promotion). Song ngữ; dùng được trên điện thoại; chỉ đọc (thao tác duyệt làm qua CLI); sau reverse proxy + TLS + xác thực. | M | 2 (tối thiểu), 3 (đầy đủ) |
| FR-806 | Kênh phân phối là plugin `Notifier/Exporter`; thêm kênh mới không sửa lõi. | M | 2 |
| FR-807 | **Điều kiện trước khi phát hành ra bên ngoài** (mục tiêu cuối cùng, 13.2-4). Chỉ phát hành khi đạt đủ: (a) rà soát pháp lý về việc cung cấp thông tin/nhận định chứng khoán cho người khác (vd. quy định về tư vấn đầu tư chứng khoán) và điều khoản sử dụng; (b) nguồn dữ liệu cho phép tái phân phối kết quả phái sinh – nguồn miễn phí của PoC thường **không** cho phép (NFR-11), nên nhiều khả năng cần nguồn có giấy phép; (c) xác thực, phân quyền, giới hạn truy cập cho nhiều người dùng; (d) disclaimer song ngữ trên mọi trang và kênh; (e) bằng chứng hiệu quả từ forward test ít nhất 250 phiên, không quảng bá kết quả backtest như hiệu quả thực; (f) xác suất hiển thị đã được hiệu chỉnh (FR-610). | C | 4+ |

### M9 – Điều phối & lập lịch (Orchestration)

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-901 | Pipeline hằng ngày. **Phase 1:** *tải file và ingest → quality check → điều chỉnh giá → tính chỉ báo → chạy Analyzer → tổng hợp → lưu dự báo*. **Phase 2** thêm: *chấm điểm dự báo đáo hạn → giám sát → tái học (khi đến lịch) → báo cáo/thông báo*. Ba bước chấm điểm, giám sát, tái học thuộc M11. | M | 1 (đến bước lưu), 2 |
| FR-902 | Lập lịch bằng cron hoặc scheduler nội bộ; chỉ xử lý dữ liệu của **phiên giao dịch**, sau giờ chốt dữ liệu. Ngày nghỉ không tạo phiên mới, nhưng vẫn chạy bù phiên gần nhất chưa xong. Nếu nguồn chưa có dữ liệu của phiên mới thì thử lại **cho tới giờ mở cửa phiên kế tiếp**. Nếu máy tắt hoặc mất mạng vào giờ chạy thì chạy bù khi hoạt động lại. Giờ chạy và khoảng cách thử lại nằm trong cấu hình. | M | 1 |
| FR-903 | Mỗi bước **idempotent** và có thể chạy lại riêng lẻ; lỗi ở một mã không làm hỏng các mã khác. | M | 1 |
| FR-904 | **Dự báo thật** là dự báo được tạo **trước giờ mở cửa phiên kế tiếp** và chỉ dùng dữ liệu đến ngày dự báo. Hệ thống tự xác định điều này từ thời điểm tạo và ngày dữ liệu mới nhất đã dùng, **không** dựa vào lệnh đã chạy. Với mỗi mã, ngày, khung và model spec, chỉ dự báo thật **đầu tiên** được tính vào forward test; các bản khác vẫn được lưu. Ví dụ: chạy bù cho thứ Hai lúc 07:00 sáng thứ Ba vẫn là dự báo thật, lúc 10:00 thì không. Ngoài ra cung cấp lệnh chạy lại/bù (rerun/backfill) cho khoảng ngày bất kỳ. | M (dự báo thật), S (lệnh bù) | 1 (dự báo thật), 2 (lệnh bù) |

### M10 – Cấu hình, nhật ký, giám sát (Cross-cutting)

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-1001 | Cấu hình bằng YAML/TOML + biến môi trường: danh sách mã, nguồn dữ liệu, Analyzer bật/tắt và tham số, trọng số, khung thời gian, chi phí, kênh thông báo. Có **validate schema** khi khởi động. | M | 1 |
| FR-1002 | Plugin registry: đăng ký/khám phá module theo tên (entry points hoặc thư mục `plugins/`). | M | 1 |
| FR-1003 | Log có cấu trúc (JSON) kèm `run_id`, `symbol`, `step`; mức log cấu hình được; xoay vòng log. | M | 1 |
| FR-1004 | Metric/health-check cơ bản: thời gian chạy từng bước, số mã thành công/lỗi, độ tươi dữ liệu (ngày cuối cùng). Cảnh báo khi pipeline lỗi hoặc dữ liệu cũ. **Phase 1:** mỗi lần chạy tự động thất bại hoặc bị lỡ phải để lại lý do, và xem được bằng một lệnh trạng thái. Phần cảnh báo tối thiểu (cảnh báo khi pipeline không chạy hoặc thất bại trong ngày giao dịch, và khi dữ liệu cũ) cần có từ Phase 2, vì cổng Phase 2 yêu cầu chạy không can thiệp. Cảnh báo hiển thị trên dashboard (FR-805); thông báo đẩy là tùy chọn và mặc định tắt (FR-804, 13.2-12). Giám sát *chất lượng mô hình* thuộc M11. | M (Phase 1), S | 1 (lệnh trạng thái), 2 (tối thiểu), 3 |
| FR-1005 | Quản lý bí mật (API key, token bot) qua biến môi trường/secret file, không đưa vào mã nguồn/log. Áp dụng cả với key của gói miễn phí (một số thư viện yêu cầu đăng ký key miễn phí). | M | 1 |

### M11 – Vòng lặp tự đánh giá & cải tiến (Self-evaluation & improvement loop)

**Cơ sở thiết kế.** Mỗi ngày dữ liệu thực tế chỉ thêm một phiên cho mỗi mã. Nhãn khung *N* phiên chỉ biết sau *N* phiên, và các nhãn liên tiếp chồng lấn nhau. Ước lượng số mẫu hiệu dụng (độc lập) như sau:

| Khung | Mẫu hiệu dụng / mã / năm | 5 mã tương quan cao (≈ 2–5 mẫu độc lập mỗi kỳ) | Số năm live cần để phân biệt tỷ lệ đúng hướng 29% với tỷ lệ nền 24% (≈ 470 mẫu độc lập; α = 5% một phía; power 80%) |
|---|---|---|---|
| h5 | ≈ 50 | ≈ 100–250 / năm | ≈ 2–5 năm |
| h20 | ≈ 12,5 | ≈ 25–60 / năm | ≈ 8–19 năm |

Mức 24% là tỷ lệ nền ước lượng bằng mô phỏng cho một hướng với ngưỡng k = 0,5 ([review.md](review.md), phụ lục A1 và A5); 29% là ví dụ về một lợi thế nhỏ. Tỷ lệ nền thật phải đo trên dữ liệu.

Tỷ lệ đúng hướng chỉ tính trên các dự báo UP/DOWN nên còn ít mẫu hơn. Vì vậy vòng lặp tuân theo bốn nguyên tắc:

1. Dữ liệu hằng ngày dùng để **đo và phát hiện hỏng hóc/suy giảm**. Không tinh chỉnh tham số theo kết quả vài tuần gần nhất, vì như vậy là “đuổi theo nhiễu” (R-10).
2. Tách **ba vòng**, mức tự động giảm dần khi mức độ thay đổi tăng:
   - *Vòng 1 – hằng ngày, tự động, chỉ đo*: chấm điểm, scorecard, giám sát, cảnh báo. Không đổi mô hình; ngoại lệ duy nhất là safe mode, chỉ được giảm rủi ro.
   - *Vòng 2 – theo lịch tái học, tự động có rào chắn*: tái học **trạng thái học** (trọng số, calibrator, model ML) bên trong một **model spec** cố định.
   - *Vòng 3 – cải tiến cấu trúc, con người duyệt*: đổi Analyzer, tham số, cách tổng hợp hoặc định nghĩa nhãn chỉ qua chuỗi giả thuyết đăng ký trước → backtest → chạy shadow → cổng promotion.
3. Ưu tiên **chỉ báo sớm** không cần chờ nhãn (drift đầu vào, phân phối tín hiệu) để phát hiện nhanh. Chỉ báo trễ (cần nhãn) được đánh giá bằng kiểm định tuần tự và so với dải kỳ vọng từ backtest.
4. Kết quả live chỉ là **OOS thật** khi dự báo được lưu bất biến trước khi biết kết quả (FR-205) và cấu hình sinh ra nó được đăng ký trước giai đoạn đánh giá (FR-1110).

```
Ngày D     ingest → quality → adjust → indicators → analyze → aggregate
                                                                  │
                                                                  ▼
                                        Forecast(D), Signal(D) lưu bất biến
                                                                  │  chờ đủ N phiên
                                                                  ▼
Ngày D+N   evaluate: ForecastOutcome, SignalOutcome, baseline sống
                                                                  │
                                                                  ▼
           Scorecard (so với baseline và dải kỳ vọng) ──▶ Monitor ──▶ cảnh báo / safe mode
                         │                                    │
                         ▼                                    ▼
   Vòng 2 (mỗi refit_every phiên, tự động):        Vòng 3 (người duyệt):
   tái học trạng thái học qua rào chắn             giả thuyết → sổ thí nghiệm → backtest
   → áp dụng từ phiên kế tiếp                      → shadow → promote model spec
```

| ID | Yêu cầu | Ưu tiên | Phase |
|---|---|---|---|
| FR-1101 | **Chấm điểm hằng ngày**: mỗi lần chạy, tìm mọi `Forecast` và `Signal` đã đủ *N* phiên mà chưa có kết quả; tính lợi suất và nhãn thực theo **quy tắc nhãn và ngưỡng đã lưu tại thời điểm dự báo**; ghi `ForecastOutcome` / `SignalOutcome` bất biến, idempotent. Dự báo không phải là dự báo thật đầu tiên (FR-904), dự báo của mã bị tạm ngừng, hoặc có nghi vấn thiếu sự kiện doanh nghiệp trong cửa sổ được đánh dấu trạng thái riêng và không tính vào thống kê chính. | M | 2 |
| FR-1102 | **Baseline sống**: cùng ngày, cùng mã, tính kết quả các baseline của FR-706 (persistence, majority, random theo phân phối train, luôn UP, climatology). Mọi chỉ số live được báo cáo kèm *chênh lệch so với baseline*, để loại ảnh hưởng của chế độ thị trường (vd. tháng tăng mạnh thì “luôn UP” cũng đúng nhiều). | M | 2 |
| FR-1103 | **Scorecard thực tế**: chỉ số FR-703 trên cửa sổ trượt (vd. 60/120/250 phiên) và lũy kế, theo mã, gộp, horizon, Analyzer, model spec; kèm số mẫu hiệu dụng và khoảng tin cậy block bootstrap; so với **dải kỳ vọng** suy ra từ backtest OOS của cùng model spec. | M | 2 |
| FR-1104 | **Chỉ báo sớm (không cần nhãn)**: drift phân phối đặc trưng đầu vào so với cửa sổ huấn luyện (vd. PSI); phân phối hướng và độ tin cậy của từng Analyzer; `agreement`; coverage; tần suất đổi trạng thái dự báo; **sửa đổi dữ liệu quá khứ** từ nguồn (so lại *K* phiên gần nhất mỗi ngày). Vượt ngưỡng cấu hình ⇒ cảnh báo. | S | 2 |
| FR-1105 | **Cảnh báo suy giảm (chỉ báo trễ)** bằng kiểm định tuần tự (CUSUM / SPRT, hoặc control chart có ngưỡng đã tính cho việc theo dõi hằng ngày). Không lặp lại kiểm định p-value cố định mỗi ngày, vì “nhìn trộm” liên tục làm tăng báo động giả. | S | 3 |
| FR-1106 | **Safe mode**: khi chỉ báo vượt ngưỡng nghiêm trọng hoặc dữ liệu nghi vấn, hệ thống chỉ được tự động thay đổi **theo hướng giảm rủi ro**: quay về trạng thái học **đã được duyệt** trước đó hoặc trọng số khởi tạo trong cấu hình, gắn `uncertain`, nêu rõ trong báo cáo. Thoát safe mode cần người xác nhận. | S | 2 |
| FR-1107 | **Tái học định kỳ trạng thái học** (trọng số FR-604(b), calibrator FR-610, model ML FR-516) theo `refit_every`, chỉ dùng nhãn đã biết tại mốc tái học (purge/embargo). **Rào chắn**: số mẫu tối thiểu; co về trọng số đều; giới hạn mức thay đổi mỗi lần; kiểm tra *không kém hơn* trạng thái hiện hành trên cửa sổ gần nhất chưa dùng để học. Không đạt ⇒ giữ trạng thái cũ và cảnh báo. Lưu lineage (cửa sổ dữ liệu, code version, seed, chỉ số) và hỗ trợ rollback bằng một lệnh. **Mặc định chờ duyệt** (13.2-10): trạng thái mới ở trạng thái `pending` và chỉ áp dụng sau khi người duyệt xác nhận; trong lúc chờ, trạng thái đã duyệt trước đó tiếp tục được dùng; việc chờ duyệt quá hạn hiện trên dashboard. Có thể chuyển sang tự áp dụng bằng cấu hình. | M | 2 (trọng số, calibrator), 3 (ML) |
| FR-1108 | **Version kép**: `model_spec_version` (cấu trúc, do người thay đổi: Analyzer, tham số, aggregator, định nghĩa nhãn) và `learned_state_version` (do tái học tự động). `model_spec_version` phải đổi khi **bất kỳ phần nào ảnh hưởng tới dự báo** thay đổi: cấu hình liên quan, **logic** của chỉ báo, Analyzer, aggregator hoặc hàm nhãn, phương pháp điều chỉnh giá, nguồn dữ liệu chính. Vì vậy mỗi thành phần có phiên bản riêng và phiên bản đó được đưa vào phần băm; sửa logic mà không tăng phiên bản là lỗi kiểm thử. Mọi Forecast tham chiếu cả hai. Thống kê live gộp theo model spec; trạng thái học là thuộc tính, để thống kê không bị chia nhỏ sau mỗi lần tái học hoặc khi đổi cấu hình không liên quan (log, kênh gửi). | M | 1 |
| FR-1109 | **Champion–challenger**: chạy song song tối đa *K* cấu hình ứng viên ở chế độ shadow (cùng dữ liệu, cùng ngày; Forecast lưu với vai trò `challenger`, không vào báo cáo chính hay thông báo). Cổng promotion: (a) tốt hơn có ý nghĩa trên backtest vùng phát triển, đã hiệu chỉnh đa kiểm định theo số biến thể trong sổ thí nghiệm; (b) shadow đủ số phiên tối thiểu và *không kém hơn* champion trên cùng các ngày; (c) không vi phạm rào chắn; (d) người duyệt (mặc định: chủ hệ thống). Giá trị mặc định, cấu hình được (13.2-11): tối đa 3 challenger, shadow tối thiểu 60 phiên. | S | 3 |
| FR-1110 | **Sổ thí nghiệm (experiment registry)**: mọi giả thuyết cải tiến được đăng ký **trước** khi chạy (mô tả, thay đổi cấu hình, tiêu chí thành công, vùng dữ liệu dùng). Mọi lần chạy backtest hoặc lưới tham số gắn với một thí nghiệm để đếm số biến thể (FR-707, FR-709). Dữ liệu live chỉ được coi là OOS cho một challenger **kể từ thời điểm đăng ký**. Cửa sổ khóa đã mở được coi là đã dùng (FR-702); bằng chứng OOS mới đến từ các cửa sổ còn khóa và từ forward test. Quy tắc quyết định ở mục 11 phải được ghi vào sổ **trước backtest đầu tiên**. | M | 1 (tối thiểu), 2 |
| FR-1111 | **Nhịp đánh giá & quy trình cải tiến**: dashboard và báo cáo ngày có mục “Hiệu quả thực tế”; báo cáo tuần có scorecard theo Analyzer, calibration, champion so với challenger, tổng hợp cảnh báo; review tháng/quý do người thực hiện, quyết định thêm/loại Analyzer và mở thí nghiệm mới. Analyzer có trọng số ở mức tối thiểu qua nhiều lần tái học liên tiếp và ablation không dương được tự động đề xuất loại. | S | 2 |

---

## 7. Yêu cầu phi chức năng

| ID | Nhóm | Yêu cầu |
|---|---|---|
| NFR-01 | Hiệu năng | **PoC:** pipeline hằng ngày cho 5 mã hoàn tất < 5 phút; backtest 10 năm × 5 mã (một cấu hình) < 15 phút trên VPS cấu hình tối thiểu. **Mục tiêu mở rộng (Phase 4):** 30 mã (toàn VN30) < 10 phút. Lưu ý: với nguồn miễn phí bị giới hạn tần suất, thời gian backfill lần đầu không tính vào ngưỡng này. |
| NFR-02 | Tài nguyên | Chạy được trong 4 GB RAM; không yêu cầu GPU; ML dùng mô hình nhẹ (tabular). |
| NFR-03 | Độ tin cậy | Pipeline chịu lỗi từng phần; retry; không làm hỏng dữ liệu cũ khi chạy lỗi (ghi giao dịch/transaction hoặc ghi tạm rồi đổi tên). |
| NFR-04 | Tái lập | Cố định seed, version thư viện (lockfile), version cấu hình; kết quả backtest tái tạo được. |
| NFR-05 | Mở rộng | Thêm Analyzer/nguồn dữ liệu/Notifier mới ≤ 1 module + 1 đoạn cấu hình; không đổi lõi. Mở rộng từ 5 mã lên 30 mã không đổi kiến trúc. |
| NFR-06 | Kiểm thử | Unit test cho chỉ báo (so với giá trị tham chiếu), Analyzer, Aggregator; test **chống look-ahead**; contract test cho từng adapter; coverage lõi ≥ 80%. |
| NFR-07 | Bảo mật | Không lộ secret; VPS bật firewall, chỉ mở cổng cần thiết (SSH 22; dashboard/API sau reverse proxy + TLS + xác thực); cập nhật bản vá. Giai đoạn đầu đăng nhập SSH bằng mật khẩu từ biến môi trường (C-06); khuyến nghị chuyển sang SSH key, tắt đăng nhập mật khẩu và cài chống dò mật khẩu (vd. fail2ban) ngay sau lần triển khai đầu. |
| NFR-08 | Triển khai | Đóng gói bằng **Docker/docker-compose** (hoặc virtualenv + systemd); một lệnh triển khai; có tài liệu cài đặt & vận hành. Script triển khai đọc thông tin VPS từ biến môi trường của C-06 và kiểm tra trước hệ điều hành, tài nguyên, Docker trên VPS. |
| NFR-09 | Khả năng quan sát | Log tập trung trên máy, truy vết được từ một dự báo ⇒ dữ liệu đầu vào ⇒ phiên bản cấu hình. |
| NFR-10 | Khả năng bảo trì | Mã nguồn tuân thủ chuẩn style (formatter/linter/type-check), docstring cho port công khai, tài liệu kiến trúc và hướng dẫn viết plugin. |
| NFR-11 | Tuân thủ nguồn dữ liệu | Tôn trọng điều khoản sử dụng, giới hạn tần suất của nguồn dữ liệu miễn phí (kiểm tra điều khoản từng nguồn trước khi dùng; với CafeF đã kiểm tra và không tìm thấy điều khoản, xem A-01; dữ liệu chỉ dùng cho nghiên cứu cá nhân/PoC, không tái phân phối); cache để không gọi lặp. Ghi nhận nguồn + thời điểm tải trong metadata (`source`, `ingested_at`). |
| NFR-12 | Địa phương hóa | Múi giờ Asia/Ho_Chi_Minh; **song ngữ Việt – Anh** (13.2-6) cho dashboard, báo cáo, giải thích và disclaimer; mặc định hiển thị tiếng Việt, chuyển ngôn ngữ được. Mọi chuỗi hiển thị nằm trong file ngôn ngữ; thiếu bản dịch là lỗi kiểm thử. |

---

## 8. Mô hình dữ liệu (khái niệm)

| Thực thể | Trường chính |
|---|---|
| `Instrument` | `symbol`, `exchange`, `name`, `sector`, `is_vn30`, `listed_date`, `status` |
| `DailyBar` | `symbol`, `date`, `open`, `high`, `low`, `close`, `volume`, `value`, `adj_factor` (giá), `vol_factor` (khối lượng), `adj_close`, `derived` (giá gốc được quy đổi ngược, FR-303), `source`, `ingested_at` |
| `CorporateAction` | `symbol`, `ex_date`, `type`, `seq` (số thứ tự khi có nhiều sự kiện cùng loại trong ngày), `ratio`/`amount`, `price` (giá phát hành quyền mua), `source` |
| `IndexBar` | `index_code`, `date`, OHLCV |
| `Signal` | `id`, `run_id`, `symbol`, `as_of_date`, `analyzer_id`, `analyzer_version`, `horizon`, `direction`, `strength`, `confidence`, `rationale`, `metadata` |
| `Forecast` | `id`, `run_id`, `symbol`, `as_of_date`, `horizon`, `p_up`, `p_side`, `p_down`, `label`, `uncertain`, `confidence`, `agreement`, `key_levels`, `contributions`, `signals_ref`, `aggregator_id`, `model_spec_version`, `config_version` (toàn bộ cấu hình, để tái lập lần chạy), `learned_state_version`, `code_version`, `label_rule` (phương pháp + ngưỡng `thr` tại thời điểm dự báo), `ref_close`, `calibrated`, `role` (champion/challenger), `data_cutoff` (ngày dữ liệu mới nhất đã dùng), `live_eligible` (có phải dự báo thật không, FR-904), `safe_mode`, `created_at` |
| `ForecastOutcome` | `forecast_id`, `realized_return`, `realized_label`, `status` (ok / unevaluable / suspect), `data_snapshot` (checksum dữ liệu dùng để chấm), `evaluated_at` |
| `SignalOutcome` | `signal_id`, `realized_label`, `hit`, `brier`, `status`, `evaluated_at` |
| `LearnedState` | `learned_state_version`, `model_spec_version`, `kind` (weights / calibrator / ml_model), `train_window`, `refit_at`, `metrics`, `guardrail_result`, `status` (active / rejected / rolled_back), `parent_version`, `artifact_path` |
| `Experiment` | `experiment_id`, `hypothesis`, `registered_at`, `spec_diff`, `success_criteria`, `data_region`, `n_variants`, `result`, `decision` |
| `MonitorEvent` | `date`, `metric`, `scope` (mã/horizon/Analyzer), `value`, `threshold`, `severity`, `action` |
| `FundamentalRecord` (tùy chọn) | `symbol`, `period`, `report_date` (ngày công bố – dùng cho point-in-time), chỉ tiêu |
| `BacktestRun` | `run_id`, `experiment_id`, `config_snapshot`, `code_version`, `period`, `windows` (các cửa sổ đã dùng, cửa sổ khóa đã mở), `metrics` (theo từng cửa sổ và gộp), `artifacts_path` |
| `PipelineRun` | `run_id`, `step`, `status`, `started_at`, `finished_at`, `message` |

---

## 9. Hợp đồng mở rộng (extension contracts)

Minh họa dưới dạng Python (chỉ là đặc tả giao diện; chi tiết cài đặt thuộc giai đoạn thiết kế).

```python
class MarketDataSource(Protocol):
    name: str
    def fetch_daily(self, symbol: str, start: date, end: date) -> DataFrame: ...   # canonical OHLCV
    def fetch_corporate_actions(self, symbol: str, start: date, end: date) -> list[CorporateAction]: ...
    def list_index_members(self, index_code: str, as_of: date) -> list[str]: ...

class Analyzer(Protocol):
    id: str; version: str
    requires: DataRequirements          # cột dữ liệu + lookback tối thiểu
    def analyze(self, ctx: AnalysisContext) -> list[Signal]: ...   # ctx chỉ chứa dữ liệu <= as_of

class Aggregator(Protocol):
    id: str
    def aggregate(self, signals: list[Signal], ctx: AggregationContext) -> Forecast: ...

class Repository(Protocol):
    def save_bars(...); def load_bars(...); def save_signals(...); def save_forecast(...); ...

class Notifier(Protocol):
    def send(self, report: Report) -> None: ...
```

Quy ước:
- Mọi adapter dữ liệu phải trả về **canonical schema** (mục 8); khác biệt giữa nguồn được xử lý trong adapter.
- Plugin được khai báo trong cấu hình, ví dụ:

```yaml
analyzers:
  - id: trend_ma_macd      # bật/tắt, tham số, trọng số khởi tạo
    enabled: true
    params: {fast: 20, slow: 50}
  - id: rsi_divergence
    enabled: true
aggregator: {id: weighted_vote, weights: learned_walkforward}
data_source: {primary: csv_cafef, fallback: []}   # fallback dùng từ Phase 2
```

---

## 10. Công nghệ đề xuất (không bắt buộc, để thảo luận)

| Lớp | Gợi ý | Lý do |
|---|---|---|
| Ngôn ngữ | Python 3.11+ (**đã chốt** v0.4) | Hệ sinh thái phân tích dữ liệu/ML, thư viện chứng khoán VN |
| Nguồn dữ liệu (PoC, miễn phí) | **Phase 1:** file tải từ CafeF (giá gốc, giá điều chỉnh, chỉ số). **Phase 2:** thêm một nguồn API miễn phí làm dự phòng và đối chiếu; chọn nguồn cụ thể khi bắt đầu Phase 2. `vnstock` không còn cài được từ PyPI ([review.md](review.md) B1), nên không mặc định chọn | Không tốn phí; cô lập sau adapter vì độ ổn định, định dạng và điều khoản có thể thay đổi |
| Dữ liệu | pandas (hoặc polars), NumPy | Chuẩn de-facto cho chuỗi thời gian |
| Chỉ báo | pandas-ta / TA-Lib (bọc sau Indicator Engine) | Tránh phụ thuộc cứng một thư viện |
| Thống kê | statsmodels, scipy, arch | ADF, GARCH, kiểm định |
| ML | scikit-learn, LightGBM | Nhẹ, chạy tốt trên CPU, dữ liệu tabular |
| Lưu trữ | SQLite/DuckDB + Parquet (pilot) → PostgreSQL (khi mở rộng) | Đơn giản, ít vận hành trên VPS |
| Cấu hình | YAML + pydantic | Validate schema |
| API & dashboard | FastAPI + Jinja2, biểu đồ Plotly, render phía máy chủ, ít JavaScript | Nhẹ, chạy tốt trên VPS 4 GB; một tiến trình phục vụ cả API và dashboard |
| Lập lịch | cron / APScheduler | Đơn giản, đủ cho batch ngày |
| Đóng gói | Docker + docker-compose | Triển khai lặp lại được |
| Chất lượng mã | pytest, ruff, mypy, pre-commit | Theo NFR-06, NFR-10 |
| Biểu đồ | matplotlib/plotly | Báo cáo tĩnh & tương tác |

---

## 11. Lộ trình theo giai đoạn

| Phase | Mục tiêu | Sản phẩm chính |
|---|---|---|
| **1 – Nền tảng & MVP phân tích** (PoC) | Pipeline dữ liệu **miễn phí** + Analyzer kỹ thuật cơ bản + backtest đầu tiên cho 5 mã pilot (MBB, SSI, STB, VCB, VNM) | M1 (file CafeF), M2, M3, M4 (chỉ báo cơ bản), FR-510/511/512, M6 (weighted vote), M7 (walk-forward + baseline), CLI, version kép (FR-1108), sổ thí nghiệm tối thiểu (FR-1110), **chạy tự động sau mỗi phiên và lưu dự báo thật** (FR-901, FR-902, FR-904) trên máy cá nhân |
| **2 – Mở rộng phương pháp & kiểm định** | Thêm giá–khối lượng, thống kê; kiểm định chặt, báo cáo, tự động hóa | FR-513/514/515, ablation, kiểm định ý nghĩa, báo cáo MD/HTML song ngữ, **dashboard tối thiểu + REST API chỉ đọc** (FR-805, FR-803), triển khai lên VPS, nguồn API thứ hai với fallback và đối chiếu chéo (FR-101, FR-102, FR-110), backup, giải thích tự nhiên; **vòng lặp Vòng 1–2**: chấm điểm hằng ngày + baseline sống + scorecard (FR-712, FR-1101…1103), chỉ báo sớm & safe mode (FR-1104, FR-1106), tái học trọng số/calibrator có rào chắn (FR-1107, FR-610), nhịp báo cáo (FR-1111) |
| **3 – ML & Ensemble nâng cao** | ML, stacking, regime-aware, dashboard đầy đủ | FR-516/517/518, FR-605/606, dashboard đầy đủ, Telegram/Email (tùy chọn), giám sát; **Vòng 3**: champion–challenger (FR-1109), cảnh báo suy giảm tuần tự (FR-1105), tái học ML |
| **4 – Mở rộng quy mô** | Toàn bộ VN30 → rổ khác; mô phỏng chiến lược; thử nghiệm phương pháp mới; chuẩn bị phát hành | Mô phỏng chiến lược & chi phí (FR-704, FR-705), thêm nguồn dữ liệu, FR-519, tối ưu hiệu năng, điều kiện phát hành (FR-807) |

**Cổng chuyển phase (gate):** chỉ sang phase kế tiếp khi phase hiện tại đạt tiêu chí nghiệm thu mục 12 tương ứng.

**Ngoại lệ cho Phase 3 (v0.10).** Được viết code và chạy test Phase 3 trước khi Phase 2 đạt nghiệm thu. Cho tới khi chủ dự án xác nhận Phase 2 đạt, **không được**:

- triển khai code Phase 3 lên máy chủ;
- chạy code Phase 3 trên cơ sở dữ liệu thật, kể cả nâng schema;
- bật challenger hoặc promotion trên dữ liệu thật.

**Ngoại lệ cho mô phỏng chiến lược (v0.11).** Được làm FR-704 và FR-705 trên 5 mã pilot trước khi Phase 3 đạt nghiệm thu, vì phần này chỉ cần dự báo từ backtest. Khi dùng ngoại lệ này, **không được**:

- triển khai lên máy chủ;
- ghi vào cơ sở dữ liệu thật hoặc nâng schema của nó; cần ghi, kể cả sổ thí nghiệm, thì dùng một bản sao cố định cho mọi lần mô phỏng để đếm đủ số biến thể;
- mở cửa sổ khóa.

Các phần khác của Phase 4 vẫn chờ Phase 3 đạt nghiệm thu.

**Quy tắc quyết định sau mô phỏng.** So lợi nhuận hằng năm **sau chi phí** của chiến lược khung h5 với mua và giữ cùng các mã, trên các cửa sổ dùng lại được. Quy tắc này phải được ghi vào sổ thí nghiệm trước lần mô phỏng đầu tiên.

| Kết quả | Bước tiếp theo |
|---|---|
| Chênh lệch bằng 0 hoặc âm | Dừng mở rộng, sửa phương pháp phân tích rồi đánh giá lại |
| Chênh lệch dương, khoảng tin cậy 95% còn chứa 0 | Được mở rộng ra 30 mã để có thêm mẫu; không được kết luận là có lời |
| Chênh lệch dương, khoảng tin cậy 95% nằm hoàn toàn trên 0 | Được mở rộng ra 30 mã |

**Quy tắc quyết định sau Phase 1.** Chất lượng dự báo không phải điều kiện nghiệm thu Phase 1, nhưng quyết định bước tiếp theo. Với mỗi baseline, backtest cho một trong ba kết luận, dựa trên khoảng tin cậy 95% của hai chỉ số chính ở G-03:

- **Tốt hơn:** khoảng tin cậy của cả hai chỉ số nằm hoàn toàn về phía tốt hơn.
- **Không tốt hơn:** khoảng tin cậy của ít nhất một chỉ số nằm hoàn toàn về phía kém hơn.
- **Chưa đủ dữ liệu để kết luận:** mọi trường hợp còn lại.

Bước tiếp theo dựa trên kết luận chung của khung **h5**:

| Kết luận chung của h5 | Khi nào | Bước tiếp theo |
|---|---|---|
| Tốt hơn | Tốt hơn **mọi** baseline | Làm Phase 2 đầy đủ |
| Không tốt hơn | Không tốt hơn **ít nhất một** baseline | Dừng, sửa phương pháp phân tích rồi đánh giá lại |
| Chưa đủ dữ liệu để kết luận | Các trường hợp còn lại | Làm Phase 2 đầy đủ, bắt đầu bằng chấm điểm dự báo (FR-712, FR-1101, FR-1102) để dự báo thật tích lũy sớm nhất. Quy tắc cũ (chỉ làm chấm điểm) đã bị thay từ v0.9, xem mục 21 |

Quy tắc này phải được ghi vào sổ thí nghiệm trước backtest đầu tiên (FR-1110). Việc sửa ở v0.9 làm sau backtest nên phải được ghi vào sổ như một thay đổi quy tắc có lý do, không coi là quy tắc đăng ký trước.

Mở Phase 2 khi h5 “chưa đủ dữ liệu” **không phải** kết luận rằng phương pháp có lợi thế. Kết luận “không có lợi thế” vẫn hợp lệ, và nếu h5 chuyển sang “không tốt hơn” thì áp dụng dòng tương ứng ở bảng trên.

---

## 12. Phạm vi pilot & tiêu chí nghiệm thu

### 12.1 Tiêu chí nghiệm thu theo phase

| Phase | Điều kiện nghiệm thu |
|---|---|
| 1 | (a) Nạp ≥ 8 năm dữ liệu từ file CafeF cho **cả 5 mã pilot**, qua kiểm tra chất lượng và liệt kê mọi ngày thiếu; mọi chỗ lệch quá 0,5% giữa giá tự điều chỉnh và giá điều chỉnh của CafeF trong khoảng thời gian backtest, và mọi sự kiện chưa xác minh, được liệt kê trong báo cáo (thiếu lời giải thích không chặn nghiệm thu); (b) giá điều chỉnh đúng với ít nhất 3 sự kiện đối chiếu thủ công (gồm ít nhất 1 cổ tức bằng cổ phiếu/phát hành thêm); (c) ≥ 3 Analyzer chạy ra `Signal` hợp lệ; (d) backtest walk-forward chạy tái lập được trên ≥ 16 cửa sổ kiểm tra, xuất báo cáo so với baseline và có kết luận theo mục 11 cho mỗi khung; (e) test chống look-ahead đạt; (f) Forecast lưu đủ version kép và quy tắc nhãn (FR-1108), mọi backtest gắn với một thí nghiệm (FR-1110); (g) chạy thử tự động 10 phiên liên tiếp: mỗi phiên có đủ 10 dự báo thật (5 mã × 2 khung), hoặc có lý do rõ ràng cho từng dự báo bị thiếu. |
| 2 | (a) ≥ 4 nguyên lý phân tích khác nhau hoạt động; (b) có kết quả ablation và đánh giá ý nghĩa thống kê; (c) pipeline hằng ngày tự chạy ≥ 14 ngày giao dịch liên tục không can thiệp; (d) dashboard hiển thị dự báo hằng ngày có giải thích, song ngữ, có cảnh báo dữ liệu cũ; (e) trong cùng các phiên đó, bước chấm điểm và scorecard chạy mỗi ngày, dashboard có mục “Hiệu quả thực tế”; (f) ≥ 1 chu kỳ tái học đã chạy tự động qua rào chắn, tạo trạng thái chờ duyệt, được duyệt và áp dụng; rollback đã được kiểm thử. |
| 3 | (a) Mô hình ML được calibrate, lưu version; (b) forward-test tích lũy ≥ 60 ngày giao dịch, tính từ Phase 2 (≈ 12 mẫu hiệu dụng/mã cho h5, 3 cho h20 ⇒ cổng chỉ kiểm tra hệ thống chấm điểm đúng và kết quả không lệch khỏi dải kỳ vọng, không dùng để kết luận edge); (c) dashboard đầy đủ hoạt động (lịch sử, so sánh champion–challenger); thông báo đẩy hoạt động nếu được bật; (d) có giám sát & cảnh báo lỗi, đạt G-01 trong 30 ngày; (e) champion–challenger chạy với ≥ 1 challenger và cảnh báo suy giảm tuần tự hoạt động. |
| 4 | (a) Chạy ổn định toàn VN30 trong ngưỡng hiệu năng NFR-01; (b) thêm một adapter/Analyzer mới chỉ bằng cách thêm module + cấu hình (kiểm chứng G-04); (c) mô phỏng chiến lược có kết quả kèm chi phí (FR-704, FR-705) và có quyết định theo mục 11; bản thân mức lợi nhuận không phải điều kiện nghiệm thu. Phát hành ra ngoài là cổng riêng theo FR-807. |

### 12.2 Mã pilot (đã chốt cho PoC)

**Quy trình chọn:** lấy ngẫu nhiên không hoàn lại 5 mã từ 30 mã thành phần VN30, dùng `random.sample` của Python với seed cố định `20261219` (ngày soạn tài liệu) để tái lập được. Việc chọn **không** dựa trên ngành, hiệu suất hay độ dễ dự báo.

**Kết quả:**

| STT | Mã | Nhóm ngành (tham khảo) |
|---|---|---|
| 1 | MBB | Ngân hàng |
| 2 | SSI | Chứng khoán |
| 3 | STB | Ngân hàng |
| 4 | VCB | Ngân hàng |
| 5 | VNM | Tiêu dùng (sữa) |

**Lưu ý & hạn chế của lựa chọn ngẫu nhiên:**
- Danh sách 30 mã dùng để bốc thăm là hiểu biết gần nhất của người soạn, **phải đối chiếu với thành phần VN30 hiện hành** (rổ review định kỳ) trước khi chạy Phase 1. Nếu có mã không còn trong rổ, ghi nhận và **bốc lại đúng mã đó** với cùng seed thay vì chọn tay.
- Mẫu bị lệch ngành: 3/5 là nhóm ngân hàng, 4/5 thuộc nhóm tài chính; không có bất động sản, công nghệ, vật liệu. Do đó kết quả PoC **không đại diện cho toàn VN30** và không được suy rộng; cần ghi rõ trong mọi báo cáo backtest. Đây cũng là lý do mở rộng sang các mã/ngành khác ở Phase 4.
- Các mã tương quan cao với nhau (cùng ngành, cùng chịu tác động VN-Index) ⇒ 5 mã **không phải 5 quan sát độc lập** khi đánh giá ý nghĩa thống kê (FR-707).
- Mã được chọn là **thành viên VN30 hiện tại** ⇒ có survivorship bias khi backtest quá khứ (xem FR-710, R-06).
- Danh sách mã lưu trong cấu hình (FR-1001) để thay đổi không cần sửa mã nguồn; mọi thay đổi danh sách phải ghi vào lịch sử thay đổi tài liệu.

### 12.3 Khung kiểm thử đề xuất
- Dữ liệu ≥ 8–10 năm. Thời gian được chia thành nhiều **cửa sổ kiểm tra** nối tiếp, không chồng nhau, mặc định dài 6 tháng (cấu hình được). Dữ liệu trước năm 2017 chỉ dùng để khởi động.

| Nhóm cửa sổ | Thời gian | Số cửa sổ | Cách dùng |
|---|---|---|---|
| Dùng lại được | 2017 đến hết 2024 | 16 | Được test lặp lại nhiều lần khi phát triển |
| Khóa (holdout) | 2025 đến hết 2026 | 4 | Mở lần lượt từ cửa sổ sớm nhất, mỗi lần một cửa sổ, chỉ để xác nhận kết quả (FR-702) |

- Cửa sổ cuối chưa đủ 6 tháng vẫn chấm được, nhưng báo cáo phải ghi rõ độ dài thực.
- Chia nhiều cửa sổ giúp thấy kết quả có ổn định qua các giai đoạn không, nhưng không tạo thêm dữ liệu. Test lặp lại vẫn có thể ra kết quả đẹp do may mắn, nên phải đếm số biến thể đã thử (FR-1110).
- Bao gồm nhiều chế độ thị trường (tăng, giảm, đi ngang, biến động cao – ví dụ các giai đoạn 2018, 2020, 2022) để tránh kết luận lệch.

---

## 13. Rủi ro, điểm mở & câu hỏi cần xác nhận

### 13.1 Rủi ro
| ID | Rủi ro | Tác động | Giảm thiểu |
|---|---|---|---|
| R-01 | **(Tăng mức độ do PoC chỉ dùng nguồn miễn phí)** Nguồn miễn phí/không chính thức đổi API, sai dữ liệu, thiếu lịch sử/giá điều chỉnh, giới hạn tần suất hoặc bị chặn | Pipeline hỏng, dự báo sai, không đủ 8 năm dữ liệu | Adapter; lưu raw (FR-109) và sao lưu; suy ra hoặc nhập tay sự kiện doanh nghiệp (FR-105); nạp tay được khi không tải tự động được. Từ Phase 2: fallback và đối chiếu chéo ≥ 2 nguồn (FR-110). **Rủi ro chấp nhận ở Phase 1:** nếu CafeF sai ở cả file giá gốc và file giá điều chỉnh thì hệ thống không phát hiện được |
| R-02 | Overfitting do tinh chỉnh tham số trên dữ liệu ít | Kết quả đẹp trên backtest nhưng vô dụng thực tế | Walk-forward, các cửa sổ khóa (12.3), đếm số biến thể, ablation, kiểm định thống kê |
| R-03 | Look-ahead bias (vd. dùng giá điều chỉnh tính cả sự kiện tương lai, dùng chỉ báo “nhìn trước”) | Đánh giá sai | Point-in-time, test tự động, review |
| R-04 | Giá điều chỉnh sai/thiếu sự kiện | Chỉ báo méo | Dùng hệ số suy ra từ CafeF khi chưa nhập; đối chiếu thủ công ít nhất 3 sự kiện; cảnh báo nhảy giá bất thường; so với giá điều chỉnh của CafeF (FR-303). **Rủi ro chấp nhận:** CafeF điều chỉnh sai ở ngày chưa xác minh thì hệ thống sai theo |
| R-05 | Thị trường VN bị chi phối bởi tin tức/dòng tiền/vĩ mô, tín hiệu từ giá–khối lượng yếu | Không có edge | Chấp nhận kết luận “không có edge”; thêm dữ liệu khối ngoại/thị trường chung ở phase 3 |
| R-06 | Survivorship bias do rổ VN30 thay đổi | Ước lượng lạc quan | Ghi rõ giả định; dùng rổ theo thời điểm nếu có |
| R-07 | Hiểu nhầm kết quả là khuyến nghị đầu tư | Rủi ro pháp lý/tài chính | Disclaimer bắt buộc trong mọi đầu ra; xem xét quy định về tư vấn nếu phân phối ra bên ngoài |
| R-08 | VPS cấu hình thấp, đầy đĩa, mất dữ liệu | Gián đoạn | Giới hạn kích thước dữ liệu, backup ngoài VPS, giám sát dung lượng |
| R-09 | Mẫu pilot nhỏ (5 mã), chọn ngẫu nhiên nên lệch ngành (3 ngân hàng), các mã tương quan cao | Kết quả backtest nhiễu, khó kết luận, dễ suy rộng sai | Báo cáo kết quả theo từng mã và gộp; ghi rõ giới hạn đại diện; kiểm định thống kê có tính tương quan giữa các mã; không chọn lại mã theo kết quả; mở rộng mã ở Phase 4 |
| R-10 | **Đuổi theo nhiễu**: điều chỉnh mô hình theo kết quả vài tuần gần nhất | Mô hình dao động, overfit vào giai đoạn gần, kết quả thực tế kém hơn | Tách 3 vòng (M11); thay đổi cấu trúc chỉ qua FR-1109; co trọng số, giới hạn mức thay đổi, kiểm tra không kém hơn (FR-1107) |
| R-11 | **Phản hồi trễ, công suất thống kê thấp** (h20 cần 20 phiên mới có nhãn; mẫu hiệu dụng rất ít) | Không thể kết luận nhanh từ dữ liệu live; dễ đọc nhầm nhiễu thành tín hiệu | Chỉ báo sớm (FR-1104); dải kỳ vọng từ backtest (FR-1103); kiểm định tuần tự (FR-1105); luôn báo số mẫu hiệu dụng và khoảng tin cậy |
| R-12 | **Suy giảm thầm lặng**: chế độ thị trường đổi, nguồn miễn phí đổi định dạng/thang giá, sửa dữ liệu quá khứ | Dự báo sai mà không ai biết | Giám sát drift và sửa đổi dữ liệu (FR-1104); safe mode (FR-1106); cảnh báo |
| R-13 | **Rò rỉ OOS qua vòng cải tiến**: thiết kế challenger sau khi xem dữ liệu live rồi chấm điểm trên chính dữ liệu đó; thử nhiều biến thể mà không đếm | Kết quả cải tiến đẹp giả | Sổ thí nghiệm, OOS tính từ thời điểm đăng ký, hiệu chỉnh đa kiểm định (FR-1110, FR-707) |
| R-14 | Phát hành kết quả khi chưa đủ điều kiện pháp lý, hoặc vi phạm điều khoản nguồn dữ liệu miễn phí | Rủi ro pháp lý; bị chặn nguồn dữ liệu | Cổng FR-807; giai đoạn đầu chỉ dùng cá nhân (C-07) |
| R-15 | SSH đăng nhập bằng mật khẩu trên cổng 22 bị dò mật khẩu | Mất quyền kiểm soát VPS và dữ liệu | Chuyển SSH key, tắt mật khẩu, fail2ban sau lần triển khai đầu (NFR-07) |
| R-16 | **Phát hiện sự cố muộn** do cảnh báo chỉ hiển thị trên dashboard, không có thông báo đẩy (13.2-12): pipeline hỏng chỉ được biết khi có người mở dashboard (Phase 1: khi chạy lệnh trạng thái) | Mất nhiều phiên dự báo thật: dự báo tạo bù sau giờ mở cửa phiên kế tiếp không được tính vào forward test (FR-904), nên mẫu forward test vốn đã ít còn ít hơn (R-11); khó giữ tỷ lệ chạy thành công của G-01 và cổng Phase 2 (c) | Pipeline tự thử lại và chạy bù trước giờ mở cửa phiên kế tiếp (FR-902); dashboard tính sức khỏe tại thời điểm xem và liệt kê các phiên bị lỡ (FR-805); người vận hành mở dashboard mỗi ngày giao dịch; có thể bật FR-804 bằng cấu hình nếu số phiên bị lỡ tăng |

### 13.2 Câu hỏi cần xác nhận
1. ~~**Nguồn dữ liệu** ưu tiên~~ → **Đã chốt (v0.2):** PoC dùng nguồn dữ liệu miễn phí; xem lại ở cổng Phase 1→2. **Bổ sung (v0.6):** Phase 1 chỉ dùng file CafeF.
2. ~~**Khung thời gian dự báo** và ngưỡng nhãn~~ → **Đã chốt (v0.5):** cả hai khung h5 (5 phiên) và h20 (20 phiên); ngưỡng theo ATR: `thr = k × ATR14/close × √N`, k = 0,5 (FR-602).
3. ~~**Danh sách mã pilot**~~ → **Đã chốt (v0.2):** MBB, SSI, STB, VCB, VNM (chọn ngẫu nhiên, seed 20261219); cần đối chiếu rổ VN30 hiện hành trước khi chạy.
4. ~~**Mục đích sử dụng đầu ra**~~ → **Đã chốt (v0.4):** giai đoạn đầu chỉ tham khảo cá nhân; mục tiêu cuối cùng là phát hành. Phát hành phải qua các điều kiện FR-807 (C-07).
5. ~~**Kênh nhận kết quả**~~ → **Đã chốt (v0.4):** dashboard là kênh chính, đưa về Phase 2 (FR-805, FR-803). Telegram/Email chỉ là tùy chọn để đẩy cảnh báo (FR-804).
6. ~~**Ngôn ngữ báo cáo**~~ → **Đã chốt (v0.4):** song ngữ Việt – Anh cho dashboard, báo cáo, giải thích và disclaimer (NFR-12).
7. ~~**Hạ tầng VPS**~~ → **Đã chốt (v0.4):** truy cập qua SSH cổng 22, thông tin lấy từ biến môi trường `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` (C-06). Hệ điều hành, cấu hình máy, Docker được kiểm tra tự động ở lần triển khai đầu.
8. ~~**Ngôn ngữ/công nghệ**~~ → **Đã chốt (v0.4):** Python.
9. ~~**Mô phỏng chiến lược giao dịch**~~ → **Đã chốt (v0.4):** giai đoạn đầu chỉ đánh giá độ chính xác dự báo; mô phỏng chiến lược (FR-704, FR-705) dời sang Phase 4.
10. ~~**Tự áp dụng trạng thái học**~~ → **Đã chốt (v0.4):** mọi trạng thái học mới chờ người duyệt (FR-1107). Safe mode vẫn tự động vì chỉ quay về trạng thái đã duyệt hoặc trọng số khởi tạo trong cấu hình (FR-1106).
11. ~~**Shadow & promotion**~~ → **Đã chốt (v0.4):** dùng giá trị mặc định đề xuất, cấu hình được: tối đa 3 challenger, shadow tối thiểu 60 phiên, người duyệt là chủ hệ thống (FR-1109; `features.md` E11).
12. ~~**Cảnh báo chất lượng mô hình**~~ → **Đã chốt (v0.5):** cảnh báo chỉ hiển thị trên dashboard; ngưỡng dùng giá trị mặc định cấu hình được (`features.md` E11); không bật thông báo đẩy, FR-804 mặc định tắt. Chấp nhận rủi ro phát hiện sự cố muộn (R-16).

---

## 14. Phụ lục – Ma trận truy vết rút gọn (mục tiêu → yêu cầu)

| Mục tiêu | Yêu cầu liên quan |
|---|---|
| G-01 Pipeline dữ liệu tin cậy | FR-101…111, FR-301…306, FR-901…904, NFR-03, NFR-11 |
| G-02 Kết hợp nhiều nguyên lý | FR-501…504, FR-510…519, FR-601…609 |
| G-03 Dự báo có giá trị thống kê | FR-701…712, FR-610, FR-1101…1103 |
| G-04 Mở rộng dễ dàng | Mục 5, mục 9, FR-1002, FR-806, NFR-05 |
| G-05 Giải thích được | FR-501, FR-603, FR-608, FR-805, NFR-09, NFR-12 |
| G-06 Tái lập | FR-609, FR-711, FR-1001, FR-1108, FR-1110, NFR-04 |
| G-07 Tự đánh giá & cải tiến có kiểm soát | FR-712, FR-1101…1111, FR-604(b), FR-610 |

---

## 15. Ghi chú review (v0.2)

Các điểm đã sửa trực tiếp trong tài liệu khi review:

| # | Phát hiện | Xử lý |
|---|---|---|
| 1 | G-03 dùng “directional accuracy” trong khi nhãn có 3 lớp (UP/SIDEWAYS/DOWN) ⇒ chỉ số mơ hồ, dễ bị “đẹp giả” nếu chỉ dự báo khi chắc chắn | Làm rõ cách tính, thêm coverage và balanced accuracy (G-03) |
| 2 | FR-205 (lưu dự báo không ghi đè, kèm phiên bản) để Phase 2 nhưng dự báo đã sinh ra từ Phase 1 | Chuyển FR-205 về Phase 1 |
| 3 | FR-702 (tách train/validation/test, giữ OOS) ở Phase 2 mâu thuẫn mục 12.3 (OOS dùng một lần ở cuối *mỗi* phase, kể cả Phase 1) | Chuyển FR-702 về Phase 1 |
| 4 | Survivorship bias (FR-710) chỉ là *Should* Phase 2, trong khi 5 mã pilot chắc chắn là thành viên VN30 hiện tại | Nâng FR-710 thành Must, Phase 1 |
| 5 | Nguồn miễn phí rủi ro cao nhưng FR-109 (lưu raw) chỉ là *Should* | Nâng FR-109 thành Must; thêm FR-110 (đối chiếu chéo nguồn), FR-111 (cache/tuân thủ giới hạn tần suất) |
| 6 | NFR-01 đặt ngưỡng cho 30 mã trong khi PoC chỉ có 5 mã | Tách ngưỡng PoC (5 mã) và mục tiêu Phase 4 (30 mã) |
| 7 | Kiểm định thống kê (FR-707) bỏ qua nhãn chồng lấn và tương quan giữa 5 mã | Bổ sung yêu cầu block bootstrap, không coi 5 mã là độc lập |

Các điểm **chưa sửa, cần chủ dự án quyết định** (còn trong 13.2): khung thời gian & ngưỡng nhãn (câu 2), mục đích sử dụng đầu ra (4), kênh nhận kết quả (5), ngôn ngữ báo cáo (6), hạ tầng VPS (7), công nghệ (8), có mô phỏng chiến lược giao dịch hay không (9).

Lưu ý về tính xác thực: tài liệu **không khẳng định** thư viện/nguồn miễn phí cụ thể nào (vnstock, CafeF, Vietstock…) hiện cung cấp đủ ≥ 8 năm dữ liệu, giá điều chỉnh hay còn miễn phí/ổn định. Đây là việc **spike kiểm tra khả thi đầu Phase 1**; kết quả cần ghi lại vào tài liệu này (mục 10 và A-01/A-02).

---

## 16. Ghi chú review (v0.3) – vòng lặp tự đánh giá & cải tiến

| # | Phát hiện | Xử lý |
|---|---|---|
| 1 | Không có vòng phản hồi khép kín: FR-712 chỉ đo, không yêu cầu nào dùng kết quả đo để cải tiến; FR-604(b) chỉ chạy trong backtest, không định nghĩa việc tái học khi vận hành | Thêm M11 (FR-1101…1111), G-07, nguyên tắc 5.1-7 |
| 2 | FR-712 là *Should*, Phase 3, trong khi cổng Phase 3 cần ≥ 60 phiên forward test ⇒ nếu Phase 3 mới bắt đầu thì cổng trễ thêm ≥ 3 tháng | Chuyển FR-712 lên Must, Phase 2; cổng Phase 3 tính phiên từ Phase 2 |
| 3 | Công suất thống kê của dữ liệu live rất thấp (bảng ở M11) nhưng tài liệu ngầm coi forward test là nơi xác nhận chất lượng | Nguyên tắc 3 vòng, chỉ báo sớm, kiểm định tuần tự; ghi chú dưới G-03; giới hạn ý nghĩa của cổng Phase 3 (b) |
| 4 | Trọng số học nằm trong cấu hình có version, và `config_version` băm toàn bộ cấu hình ⇒ mỗi lần tái học (hoặc đổi mức log) sinh version mới, thống kê forward test tách theo version bị chia vụn | Version kép FR-1108; FR-609 làm rõ trọng số tĩnh và trọng số học |
| 5 | “Xác suất” từ bỏ phiếu có trọng số chưa được hiệu chỉnh nhưng báo cáo trình bày như xác suất thật | Thêm FR-610 |
| 6 | Nhãn thực phụ thuộc ngưỡng ATR và giá điều chỉnh; nếu nguồn bổ sung sự kiện muộn hoặc sửa dữ liệu, kết quả chấm điểm có thể đổi | Lưu `label_rule`, `ref_close` trong Forecast; outcome có `status` và `data_snapshot`; giám sát sửa đổi dữ liệu (FR-1104) |
| 7 | So sánh forward test với “kết quả backtest kỳ vọng” chưa được định nghĩa và bị chế độ thị trường chi phối | Baseline sống FR-1102, dải kỳ vọng FR-1103 |
| 8 | Cải tiến lặp lại dựa trên kết quả gần đây gây rò rỉ OOS; số biến thể đã thử không được đếm | Sổ thí nghiệm FR-1110; OOS của challenger tính từ thời điểm đăng ký; R-13 |
| 9 | FR-1004 chỉ giám sát vận hành và ở Phase 3, trong khi cổng Phase 2 yêu cầu chạy không can thiệp 14 phiên mà không có cảnh báo khi pipeline không chạy | Kéo phần tối thiểu của FR-1004 về Phase 2; giám sát mô hình thuộc M11 |
| 10 | 7 đề xuất ở `features.md` mục 5 chưa được đưa vào requirements | Đã đồng bộ: FR-303, FR-517, FR-604, FR-702, FR-706, FR-904, mục 8 |

Các điểm **cần chủ dự án quyết định**: câu hỏi mới 10–12 ở mục 13.2, cùng các câu còn mở từ v0.2 (2, 4–9). Bản v0.2 được lưu tại `archive/requirements-v0.2.md`.

---

## 17. Ghi chú cập nhật (v0.4) – áp dụng trả lời mục 13.2

| Câu | Quyết định | Thay đổi trong tài liệu | Hệ quả / lưu ý |
|---|---|---|---|
| 4 | Ban đầu dùng cá nhân, cuối cùng phát hành | C-07, FR-807, R-14, 1.3, 1.4, mục 3, A-04 | Nguồn dữ liệu miễn phí của PoC thường cấm tái phân phối (NFR-11). Muốn phát hành gần như chắc chắn phải đổi sang nguồn có giấy phép và rà soát pháp lý trước |
| 5 | Dashboard | FR-805 lên Must, Phase 2; FR-803 lên Must, Phase 2 (nguồn dữ liệu cho dashboard); FR-804 xuống Could; lộ trình, cổng Phase 2–3 | Phase 2 nặng hơn trước. Sức khỏe hệ thống phải tính tại thời điểm xem để dashboard vẫn báo được khi pipeline chết |
| 6 | Song ngữ | NFR-12, FR-802, 1.4 | Mọi mẫu câu giải thích cần cả hai bản; thiếu bản dịch là lỗi kiểm thử |
| 7 | SSH cổng 22, thông tin từ biến môi trường `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` | C-06, NFR-07, NFR-08, R-15 | Đăng nhập bằng mật khẩu mâu thuẫn với khuyến nghị “chỉ SSH key” trước đây. Giữ được cho lần đầu, nhưng nên chuyển sang SSH key ngay sau đó |
| 8 | Python | Mục 10 | – |
| 9 | Chỉ đánh giá độ chính xác; chiến lược làm sau | FR-704, FR-705 dời sang Phase 4; FR-706 | Phase 2 nhẹ đi tương ứng |
| 10 | Chờ duyệt | FR-1107, FR-1106, cổng Phase 2 (f) | Không duyệt thì hệ thống tiếp tục dùng trạng thái cũ, trọng số có thể cũ dần; dashboard nhắc việc chờ duyệt quá hạn |
| 11 | Dùng giá trị mặc định đề xuất, cấu hình được | FR-1109 | Mặc định: tối đa 3 challenger, shadow 60 phiên, người duyệt là chủ hệ thống |
| 12 | (Chưa trả lời) | Chốt một phần theo câu 5 | Còn mở: có bật thông báo đẩy cho cảnh báo nghiêm trọng không |

Câu 2 (khung thời gian và ngưỡng nhãn) vẫn chưa có trả lời. Bản trước lưu tại `archive/requirements-v0.3.md` và `archive/requirements-v0.2.md`.

---

## 18. Ghi chú cập nhật (v0.5) – chốt câu 2 và câu 12

| Câu | Quyết định | Thay đổi trong tài liệu | Hệ quả / lưu ý |
|---|---|---|---|
| 2 | Cả h5 và h20; ngưỡng theo ATR, k = 0,5 | FR-602 | Trùng với giả định đang dùng trong `features.md`, nên không thay đổi thiết kế. Khung 60 phiên bị loại khỏi PoC; Analyzer cơ bản (FR-518) phát tín hiệu cho h20 hoặc làm bộ lọc. Với h20, mẫu live rất ít (M11 – cơ sở thiết kế), nên h5 là khung chính để kiểm tra forward test. `k` không được chỉnh tùy ý: đổi `k` là đổi model spec |
| 12 | Chỉ dashboard, không thông báo đẩy | FR-804 (mặc định tắt), FR-1004, FR-805 (liệt kê phiên bị lỡ), R-16 | Pipeline hỏng chỉ được phát hiện khi có người mở dashboard. Mỗi phiên bị lỡ mất một mẫu forward test, vì dự báo tạo bù không được tính. Cổng Phase 2 (c), 14 phiên chạy không can thiệp, phụ thuộc vào việc mở dashboard hằng ngày. Nếu bỏ lỡ nhiều phiên, có thể bật FR-804 bằng cấu hình |

Mọi câu hỏi ở mục 13.2 đã chốt. Việc còn lại trước khi viết code là spike nguồn dữ liệu đầu Phase 1 (A-01, A-02, `features.md` F0.01). Bản trước lưu tại `archive/requirements-v0.4.md`.

---

## 19. Ghi chú cập nhật (v0.6) – khớp với spec Phase 1

Các quyết định dưới đây được chốt ngày 2026-12-19 trong [spec 001](../specs/001-trend-forecast-poc/spec.md), mục Clarifications.

| # | Quyết định | Thay đổi trong tài liệu | Hệ quả / lưu ý |
|---|---|---|---|
| 1 | Phase 1 chỉ dùng file CafeF | FR-101, FR-102, FR-110, FR-111, C-04, A-01, A-02, mục 10, 12.1 (a), R-01 | Nguồn API, fallback và đối chiếu chéo dời sang Phase 2. Phép so với giá điều chỉnh của CafeF là cách chính để phát hiện sự kiện bị thiếu |
| 2 | “Đúng hướng” nghĩa là nhãn thực tế trùng với hướng dự báo; bỏ mục tiêu 55% | G-03, FR-703, bảng cỡ mẫu M11 | Đoán mò chỉ đúng khoảng 24%, không phải 50%, nên phải so với tỷ lệ nền |
| 3 | Chạy tự động và lưu dự báo thật từ Phase 1 | FR-712, FR-901…904, FR-1004, FR-1101, C-01, mục 8, mục 11, 12.1 (g), R-16 | Dự báo thật được xác định theo thời điểm tạo, thay cho cờ `backfilled`. Máy cá nhân phải bật và có mạng trong khoảng từ giờ chốt dữ liệu đến trước giờ mở cửa phiên kế tiếp |
| 4 | Quy tắc quyết định sang Phase 2 theo kết luận của h5 | Mục 11, 12.1, FR-1110 | Phải đăng ký trước backtest đầu tiên |
| 5 | Nhiều cửa sổ kiểm tra 6 tháng, mở dần từng cửa sổ khóa | FR-702, FR-1110, 12.3, mục 8 | Thay quy định cũ “dùng holdout một lần ở cuối mỗi phase” |
| 6 | Bổ sung theo [review.md](review.md) | FR-706, FR-1102 (baseline theo tần suất – B3); FR-607 (tách “không chắc chắn” khỏi “đi ngang” – H2); FR-303 (điều chỉnh khối lượng – H7); FR-1108 (phiên bản mô hình theo logic – H5) | Các điểm của review không nêu trong bảng này chưa được xử lý |
| 7 | Nhiều sự kiện trong cùng ngày được tính gộp | FR-303, mục 8 | Nhân các hệ số riêng lẻ có thể lệch 5,6% khi có phát hành quyền mua (review H7) |
| 8 | Signal không mang thông tin không làm loãng kết quả | FR-601 | Công thức cũ chia đều ảnh hưởng cho cả Signal rỗng, nên kéo dự báo về mức 1/3 mỗi lớp (review H2) |
| 9 | Phiên chỉ thiếu ở file giá gốc được quy đổi ngược; thiếu ở cả hai file thì để trống | FR-302, FR-303, FR-602, mục 8 | Hiện có 6 phiên 05–12/01/2023 ở cả 5 mã cần quy đổi. Mọi phiên quy đổi đều được đánh dấu và có trong báo cáo chất lượng |

Bản trước lưu tại `archive/requirements-v0.5.md`.

---

## 20. Ghi chú cập nhật (v0.7) – không để việc làm tay chặn Phase 1

Chủ dự án chốt ngày 2026-12-19. Số liệu và cách làm ở [research.md](../specs/001-trend-forecast-poc/research.md) của spec 001.

| # | Quyết định | Thay đổi trong tài liệu | Hệ quả / lưu ý |
|---|---|---|---|
| 1 | Thiếu thông tin sự kiện doanh nghiệp thì không chặn | FR-105, FR-303, A-02, 12.1 (a), R-01, R-04 | Ngày chưa nhập dùng hệ số của CafeF. Đã thử với 5 mã từ năm 2015: đủ 77 ngày, giá lệch tối đa 0,008%. Đổi lại, các ngày này không được kiểm chứng độc lập và khối lượng không được điều chỉnh. Tiêu chí 12.1 (b) vẫn cần đối chiếu tay ít nhất 3 sự kiện |
| 2 | Mặc định tự kiểm tra và tải file CafeF hằng ngày | FR-101, A-01, NFR-11 | Không cần hỏi CafeF trước. Nếu bị từ chối thì dừng và báo lỗi; nạp tay vẫn dùng được |
| 3 | Lịch nghỉ theo Nhà nước, HOSE không có lịch đặc biệt | FR-304 | Năm 2027 có thêm ngày nghỉ mới 27/07. Danh sách đầy đủ ở research.md R13 |

Bản trước lưu tại `archive/requirements-v0.6.md`.

---

## 21. Ghi chú cập nhật (v0.9) – mở cổng Phase 2

Chủ dự án quyết định ngày 2026-12-22.

| Mục | Nội dung |
|---|---|
| Thay đổi | Mục 11, dòng “Chưa đủ dữ liệu để kết luận”: từ “chỉ làm chấm điểm” thành “làm Phase 2 đầy đủ” |
| Lý do | Cổng bắt đầu của spec 003 (Phase 3) cần Phase 2 đạt nghiệm thu (12.1). Với quy tắc cũ, cổng này không bao giờ đạt khi h5 còn “chưa đủ dữ liệu”. Thêm dự báo thật và kiểm định (ablation, ý nghĩa thống kê) cũng là cách để có đủ dữ liệu kết luận |
| Rủi ro | Quy tắc bị sửa sau khi đã thấy kết quả backtest. Phần chấm điểm vẫn làm trước, nên không mất dữ liệu thật. Mọi thay đổi cấu trúc ở Phase 2 vẫn phải đăng ký thí nghiệm trước (FR-1110, FR-030) |
| Không đổi | Dòng “Không tốt hơn” (dừng, sửa phương pháp). Chất lượng dự báo vẫn không phải điều kiện nghiệm thu |
| Việc tiếp theo | Ghi thay đổi này vào sổ thí nghiệm (`sa experiment`). Lập plan US2–US6 của spec 002 |

Bản trước lưu tại `archive/requirements-v0.8.md`.

---

## 22. Ghi chú cập nhật (v0.10) – viết code Phase 3 trước

Chủ dự án quyết định ngày 2026-12-25.

| Mục | Nội dung |
|---|---|
| Thay đổi | Mục 11: cổng Phase 2 → 3 không còn chặn việc viết code, chỉ chặn việc dùng code Phase 3 trên dữ liệu thật |
| Lý do | Nghiệm thu Phase 2 cần khoảng 21 phiên chạy thật. Viết code song song thì không phải chờ |
| Rủi ro | Lần chạy thật có thể lộ lỗi ở Phase 2, khi đó phải sửa lại cả code Phase 3 dựa trên phần đó |
| Lưu ý khi triển khai | `scripts/deploy.py` đẩy commit hiện tại lên máy chủ, và `sa run` tự nâng schema. Trong lúc nghiệm thu Phase 2, chỉ triển khai từ commit chưa có code Phase 3 |
| Không đổi | Tiêu chí nghiệm thu ở mục 12.1 |

Bản trước lưu tại `archive/requirements-v0.9.md`.

---

## 23. Ghi chú cập nhật (v0.11) – mô phỏng chiến lược trước

Chủ dự án quyết định ngày 2026-12-26.

| Mục | Nội dung |
|---|---|
| Thay đổi | Mô phỏng chiến lược không còn chờ Phase 3 nghiệm thu; thêm quy tắc quyết định, quản trị rủi ro tối thiểu và quy tắc thị trường theo ngày hiệu lực |
| Lý do | Trong backtest 2017–2024, sau dự báo tăng ở khung h5, giá chỉ tăng hơn mức trung bình khoảng 0,20 điểm %. Một vòng mua bán tốn khoảng 0,4% (giả định phí 0,15% mỗi chiều và thuế bán 0,1%). Cần biết sớm dự báo có đủ bù chi phí không |
| Rủi ro | Quy tắc được đặt sau khi đã thấy kết quả backtest, nên không coi là đăng ký độc lập với dữ liệu. Thử nhiều quy tắc mua bán dễ chọn nhầm quy tắc may mắn; vì vậy mọi biến thể phải được đếm (FR-1110) |
| Hạn chế dữ liệu | Cả 133 sự kiện quyền đang lưu đều là suy ra, chỉ có hệ số. Muốn cộng đúng cổ tức khi đang giữ cổ phiếu thì phải nhập sự kiện thật (FR-105) |
| Giá trị đề xuất | Mức 250 phiên ở FR-807 là mức tối thiểu đề xuất, khoảng một năm giao dịch. Theo bảng ở đầu mục M11, chứng minh một lợi thế nhỏ ở h5 cần khoảng 2–5 năm |
| Không đổi | Ngoại lệ v0.10, cách dùng cửa sổ khóa, và các mục ngoài phạm vi khác ở 1.3 |

Chi tiết ở [brief của spec 004](../specs/004-vn30-scaleup-release/brief.md). Bản trước lưu tại `archive/requirements-v0.10.md`.
