# Quyết định sau mô phỏng

Tài liệu này ghi hai quyết định khác nhau, cùng ngày 27/12/2026:

1. **Theo quy tắc của spec: dừng mở rộng.** Chiến lược theo dự báo chưa hơn mua và giữ sau chi phí.
2. **Ngoại lệ của chủ dự án: vẫn theo dõi 30 mã VN30.** Mục đích là xem thêm mã và có thêm mẫu, không phải vì phương pháp đã đạt.

## 1. Kết quả mô phỏng

- Lần mô phỏng: `6ba555a4-e6ea-4954-a1ab-1f37b71fb403`, thí nghiệm `sim5`
- Lần backtest nguồn: `b01f03d3-b036-4fa5-870c-617e700843b2`
- Giai đoạn: 2017-01-03 đến 2024-12-31, 5 mã (MBB, SSI, STB, VCB, VNM)
- Dòng của bảng FR-016: chênh lệch bằng 0 hoặc âm
- Chênh lệch so với mua và giữ cả nhóm: **-11,77% mỗi năm** (khoảng tin cậy 95%: -28,98% đến +3,40%)
- Kết luận: chưa hơn mua và giữ sau chi phí
- Bước tiếp theo theo spec: dừng mở rộng, sửa phương pháp phân tích rồi đánh giá lại
- Người quyết định và ngày: Trần Đình Quang Vinh, 27/12/2026

| Cấu hình chính, chi phí giữa | Chiến lược | Mua và giữ 5 mã |
|---|---|---|
| Lợi nhuận hằng năm | 6,07% | 17,84% |
| Sharpe | 0,51 | 0,77 |
| Mức sụt giảm lớn nhất | -29,42% | -48,81% |

Cả 12 tổ hợp (4 biến thể, 3 mức chi phí) đều có chênh lệch âm. Mười một tổ hợp ngoài cấu hình chính chỉ để tham khảo.

Quy tắc mua bán được đặt sau khi đã thấy số liệu quá khứ, nên kết quả này không phải bằng chứng độc lập.

Báo cáo đầy đủ nằm trong `data/simulation/` trên máy đã chạy mô phỏng, ngoài git.

## 2. Ngoại lệ: theo dõi 30 mã

Theo [spec 004](../specs/004-vn30-scaleup-release/spec.md), kết quả ở mục 1 nghĩa là không mở rộng, và việc mở rộng còn phải chờ Phase 3 nghiệm thu. Chủ dự án quyết định làm khác ở điểm này.

- **Người quyết định và ngày:** Trần Đình Quang Vinh, 27/12/2026
- **Phạm vi:** nạp giá và dự báo hằng ngày cho 30 mã trên máy chủ, từ phiên 25/12/2026
- **Cách làm:** danh sách nằm trong `config/local.yaml` trên máy chủ; `config/default.yaml` vẫn là 5 mã

**Ngoại lệ này không có nghĩa là:**

- phương pháp có lời hoặc đã đủ tốt để mở rộng;
- Phase 2, Phase 3 hoặc US1 của spec 004 đã nghiệm thu;
- được dùng thí nghiệm `sim5` để đánh giá 30 mã. Muốn đánh giá thì phải đăng ký thí nghiệm mới.

### Danh sách

Rổ VN30 kỳ tháng 7/2026, hiệu lực từ 3/8/2026. Danh sách lấy từ báo chí và trang tổng hợp, chưa đối chiếu với thông báo gốc của HOSE. Ngành do AI xếp.

| Ngành | Mã |
|---|---|
| Ngân hàng | ACB, BID, CTG, HDB, LPB, MBB, SHB, SSB, STB, TCB, VCB, VIB, VPB |
| Chứng khoán | SSI, TCX |
| Tiêu dùng | MCH, MSN, SAB, VNM |
| Bất động sản | VHM, VIC, VRE |
| Vật liệu | GVR, HPG |
| Năng lượng | BSR, GAS |
| Công nghệ | FPT |
| Bán lẻ | MWG |
| Hàng không | VJC |
| Du lịch | VPL |

### Giới hạn cần biết

- MCH chưa đủ 250 phiên lịch sử nên chưa có dự báo ngay.
- BSR và GVR còn nhiều chỗ nhảy giá chưa giải thích được trong quá khứ.
- Số liệu gộp trên dashboard lẫn 5 mã ban đầu với 25 mã mới, vì phần tách nhóm chưa được viết.
- Chưa có cách xử lý mã rời rổ. Khi VN30 đổi, giữ mã cũ trong danh sách để dự báo đã lưu vẫn được chấm.

### Quay lại 5 mã

Trên máy chủ, bỏ mục `universe` trong `config/local.yaml`, rồi khởi động lại `app` và `web`. Dữ liệu đã nạp vẫn được giữ.
