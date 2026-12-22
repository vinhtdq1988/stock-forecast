# Chấm điểm hằng ngày, dashboard và mở rộng kiểm định (Phase 2)

**Nguồn**: [brief.md](brief.md) · **Phase trước**: [spec 001](../001-trend-forecast-poc/spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md)

Thuật ngữ của spec 001 giữ nguyên nghĩa. Thuật ngữ thêm ở phase này:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Đáo hạn | Dự báo đã đủ 5 hoặc 20 phiên nên biết được kết quả |
| Baseline sống | Baseline tính cho cùng mã, cùng ngày với dự báo thật |
| Scorecard | Bảng điểm: hiệu quả thực tế so với baseline sống |
| Dải kỳ vọng | Khoảng kết quả mà backtest cho là bình thường |
| Trạng thái học | Phần hệ thống tự học lại từ dữ liệu mới: trọng số, bộ hiệu chỉnh xác suất |
| Hiệu chỉnh xác suất | Chỉnh để dự báo ghi 58% thì thực tế đúng khoảng 58% |
| Safe mode | Chế độ an toàn: tạm quay về trạng thái học đã được duyệt trước đó |
| Model spec | Cấu trúc mô hình: phương pháp, tham số, cách tổng hợp, định nghĩa nhãn |
| Drift | Dữ liệu hoặc tín hiệu hiện tại khác nhiều so với giai đoạn đã học |

## Mục tiêu

Phase 1 đã cho dự báo và báo cáo kiểm thử trên quá khứ. Phase 2 trả lời ba câu hỏi:

1. **Dự báo thật có đúng như backtest hứa không?** Cần chấm điểm dự báo thật mỗi ngày. Dữ liệu thật tích lũy chậm và không tạo lại được.
2. **Hệ thống có tự chạy được ngoài máy cá nhân, và người dùng có xem được mỗi ngày không?** Nếu chỉ chạy trên máy cá nhân, tắt máy là mất phiên dự báo thật.
3. **Thêm phương pháp, nguồn dữ liệu và việc tự học có làm dự báo tốt hơn một cách đo được không?** Thêm mà không đo chỉ làm tăng khả năng gặp may.

Người dùng chính vẫn là chủ hệ thống, kiêm người phân tích, người duyệt và người vận hành. Chỉ có một người dùng.

### Điều kiện bắt đầu và phạm vi được làm

Phase 2 chỉ bắt đầu khi Phase 1 đạt nghiệm thu (`requirements.md` mục 12.1). Phạm vi được làm phụ thuộc kết luận backtest khung h5 (`requirements.md` mục 11):

| Kết luận h5 | Được làm |
|---|---|
| Tốt hơn | Toàn bộ spec này |
| Chưa đủ dữ liệu | **Toàn bộ spec này** (từ `requirements.md` v0.9; trước đó chỉ User Story 1) |
| Không tốt hơn | Không làm gì trong spec này; quay lại sửa phương pháp phân tích |

**Hiện trạng 2026-12-22:** các báo cáo backtest đều kết luận h5 “chưa đủ dữ liệu”. Chủ dự án đã sửa mục 11 (`requirements.md` v0.9, mục 21) nên toàn bộ US1–US6 được làm. US1 đã xong; US2–US6 cần plan riêng theo thứ tự US2 → US6 (xem Giả định).

### Tính năng gộp trong spec

| User Story | Tính năng trong `features.md` |
|---|---|
| 1 – Chấm điểm | F7.09, F9.01 (bước `evaluate`) |
| 2 – Chạy trên máy chủ | F9.01 (bước 7–10), F9.03, F10.01, F10.02, F10.03 (tối thiểu) |
| 3 – Xem kết quả | F6.05, F8.01 (trợ giúp tiếng Anh), F8.02, F8.03, F8.05 (tối thiểu), F11.01 |
| 4 – Nguồn thứ hai | F1.01, F1.03 (dự phòng), F1.05 (API), F1.06, F3.04 |
| 5 – Phương pháp và kiểm định | F4.06, F5.05, F5.06, F5.07, F7.05, F7.06, F7.08, F11.05 |
| 6 – Tự học có rào chắn | F6.04, F6.08, F11.02 (chỉ báo sớm, safe mode), F11.03 (trọng số, hiệu chỉnh), F11.06 |

Tiêu chí chấp nhận chi tiết của từng tính năng nằm ở [features.md](../../docs/features.md) mục 3. Plan và tasks phải dùng cả hai tài liệu.

## User stories

Mã `FR-0xx` là yêu cầu riêng của spec này; mã trong ngoặc là yêu cầu gốc trong `requirements.md`.

### US1 – Biết dự báo thật đúng hay sai (P1)

**Là** chủ hệ thống, **tôi muốn** hệ thống tự chấm các dự báo thật vừa đáo hạn, kèm kết quả baseline cho cùng mã và ngày, **để** biết dự báo thật có thắng baseline hay không.

*Vì sao P1:* dữ liệu thật tích lũy chậm, không tạo lại được; và đây là phần phải làm trước vì không có nó thì các phần sau không có dữ liệu để đo.

**Yêu cầu**

- **FR-001**: Tự chấm mọi dự báo và tín hiệu đã đáo hạn mà chưa có kết quả. (FR-712, FR-1101)
- **FR-002**: Nhãn thực dùng quy tắc nhãn và ngưỡng đã lưu cùng dự báo. Hai mức giá tính lợi suất được điều chỉnh theo cùng một bộ sự kiện đã biết tại ngày chấm. (FR-1101)
- **FR-003**: Mỗi kết quả có trạng thái: hợp lệ, không chấm được, hoặc nghi vấn. Chỉ kết quả hợp lệ của dự báo thật đầu tiên vào thống kê chính. (FR-904, FR-1101)
- **FR-004**: Kết quả đã ghi không được sửa. Chấm lại tạo bản mới có liên kết tới bản cũ.
- **FR-005**: Baseline sống chỉ dùng thông tin đã biết tại ngày dự báo, và được chấm cùng cách. (FR-1102)

**Tiêu chí chấp nhận**

1. Cho các dự báo thật đã đáo hạn từ Phase 1, chạy chấm điểm lần đầu: tất cả được chấm kèm baseline sống; kết quả khớp phép tính tay trên bộ dữ liệu mẫu.
2. Chạy lại cho cùng ngày: không sinh kết quả trùng.
3. Có cổ tức cổ phiếu trong khoảng chờ kết quả: nhãn thực không thành “giảm” chỉ vì điều chỉnh giá.
4. Đổi cấu hình ngưỡng nhãn sau khi dự báo được lưu: lần chấm vẫn dùng ngưỡng đã lưu cùng dự báo.
5. Mã tạm ngừng giao dịch hoặc dữ liệu quá khứ bị nguồn sửa: kết quả mang trạng thái “không chấm được” hoặc “nghi vấn” và không vào thống kê chính.
6. Chấm lại một kết quả: bản cũ còn nguyên, bản mới trỏ về bản cũ.

---

### US2 – Hệ thống tự chạy trên máy chủ (P2)

**Là** người vận hành, **tôi muốn** triển khai hệ thống lên máy chủ bằng một lệnh, để nó chạy sau mỗi phiên, được sao lưu và tự báo khi không chạy, **để** không mất phiên dự báo thật khi tắt máy cá nhân.

**Yêu cầu**

- **FR-006**: Pipeline hằng ngày có thêm các bước chấm điểm, giám sát, tái học (khi đến lịch) và báo cáo, sau bước lưu dự báo. Lỗi ở bước sau không làm mất dự báo đã lưu. (FR-901, FR-903)
- **FR-007**: Chạy lại hoặc chạy bù được một khoảng ngày, chọn được bước. Chạy bù không gửi thông báo; việc có phải dự báo thật vẫn do thời điểm tạo quyết định. (FR-904)
- **FR-008**: Triển khai bằng một lệnh, kiểm tra cấu hình máy trước khi cài, giữ nguyên dữ liệu khi cài lại. (C-01, C-06, NFR-08)
- **FR-009**: Thông tin đăng nhập máy chủ không xuất hiện trong mã, cấu hình, log, file hay tài liệu. Sau lần cài đầu có bước gia cố (đăng nhập bằng khóa, tắt mật khẩu, tường lửa), chỉ chạy khi người vận hành xác nhận. (FR-1005, NFR-07)
- **FR-010**: Sao lưu ra ngoài máy chủ gồm dữ liệu, file thô, cấu hình và trạng thái học; ở dạng mã hóa, có chính sách giữ, khôi phục được. Không sao lưu bí mật ở dạng rõ. (FR-204)
- **FR-011**: Cảnh báo khi pipeline lỗi hoặc không chạy trong ngày giao dịch, dữ liệu cũ hơn 1 phiên, đĩa đầy trên 80%, hoặc sao lưu thất bại. Cảnh báo trùng được gom. (FR-1004)

**Tiêu chí chấp nhận**

1. Máy chủ mới đạt cấu hình tối thiểu: triển khai theo tài liệu, hệ thống chạy được trong không quá 30 phút.
2. Máy thiếu RAM, đĩa hoặc phần mềm cần thiết: triển khai dừng và nêu rõ thiếu gì.
3. Khôi phục bản sao lưu lên máy sạch: báo cáo của ngày cũ cho đúng kết quả cũ.
4. Lỡ một tháng dữ liệu rồi chạy bù: dự báo từng ngày giống như chạy đúng ngày, nhưng không được coi là dự báo thật.
5. Bước tái học lỗi: trạng thái học cũ được giữ, báo cáo vẫn được tạo, có cảnh báo.
6. Quét toàn bộ mã, cấu hình, log, file và tài liệu: không thấy thông tin đăng nhập máy chủ.
7. Giả lập từng tình huống ở FR-011: mỗi tình huống sinh đúng một cảnh báo (không trùng).

---

### US3 – Xem kết quả mỗi ngày trên dashboard (P3)

**Là** chủ hệ thống, **tôi muốn** mở dashboard trên máy tính hoặc điện thoại để xem xu thế, lý do, biểu đồ, hiệu quả thực tế và tình trạng hệ thống bằng tiếng Việt hoặc tiếng Anh, **để** nhận kết quả hằng ngày và biết ngay khi hệ thống có vấn đề.

**Yêu cầu**

- **FR-012**: Mỗi dự báo có giải thích bằng câu văn ở cả tiếng Việt và tiếng Anh, lưu cùng dự báo, gồm lý do cùng chiều và ngược chiều; không mâu thuẫn với xu thế. (FR-608, NFR-12)
- **FR-013**: Báo cáo hằng ngày lưu trữ được, song ngữ, gồm tổng quan, từng mã kèm biểu đồ, trạng thái dữ liệu và hiệu quả thực tế. Mã không có dự báo vẫn xuất hiện kèm lý do. (FR-802, FR-806)
- **FR-014**: Thêm kênh xuất kết quả không cần sửa lõi. (FR-806)
- **FR-015**: Có giao diện chỉ đọc, yêu cầu xác thực, cho chương trình khác lấy dự báo, lịch sử, scorecard, cảnh báo, việc chờ duyệt, thí nghiệm, backtest và trạng thái dữ liệu. (FR-803)
- **FR-016**: Dashboard có trang tổng quan, chi tiết mã, hiệu quả thực tế và chờ duyệt. Mọi trang có cảnh báo sức khỏe tính tại thời điểm xem, danh sách phiên bị lỡ, và chuyển được ngôn ngữ. (FR-805)
- **FR-017**: Dashboard yêu cầu đăng nhập, chỉ đọc, kết nối được mã hóa khi truy cập từ ngoài. Duyệt, khôi phục và promotion do người dùng làm ngoài dashboard. (NFR-07)
- **FR-018**: Mọi trang, báo cáo và phản hồi có tuyên bố miễn trừ; thiếu là lỗi kiểm thử. Trợ giúp dòng lệnh có thêm tiếng Anh. (`requirements.md` mục 1.4)
- **FR-019**: Scorecard tính trên cửa sổ 60, 120, 250 phiên và lũy kế; luôn kèm chênh lệch so với baseline sống, khoảng tin cậy, số mẫu hiệu dụng; so với dải kỳ vọng từ backtest của cùng model spec. Số mẫu hiệu dụng dưới 30 thì ghi “chưa đủ mẫu”. (FR-1103)

**Tiêu chí chấp nhận**

1. Đã đăng nhập, mở trang tổng quan: thấy 5 mã × 2 khung với xu thế, mức tin cậy và thay đổi so với hôm trước.
2. Mở chi tiết một mã: thấy giải thích bằng câu văn, lý do ngược chiều (nếu có), vùng giá, đóng góp từng phương pháp và biểu đồ giá.
3. Pipeline lỡ 3 phiên liên tiếp: mọi trang có cảnh báo liệt kê đúng 3 phiên đó, bỏ qua ngày nghỉ.
4. Chưa đăng nhập: mọi trang chỉ cho thấy trang đăng nhập.
5. Chưa đủ mẫu hiệu dụng (dưới 30): hiện “chưa đủ mẫu”, không tô màu tốt hay xấu.
6. Xác suất chưa hiệu chỉnh: con số gọi là “điểm tin cậy”, không gọi là “xác suất”.
7. Chưa có dự báo nào đáo hạn: mục hiệu quả thực tế hiện “chưa có dự báo đáo hạn”.
8. Thiếu bản dịch của một câu giải thích: kiểm thử thất bại. Thiếu tuyên bố miễn trừ ở một trang: kiểm thử thất bại.
9. Pipeline chết hẳn: dashboard vẫn báo dữ liệu cũ (độ tươi tính lúc xem).
10. Mỗi trang tải dưới 2 giây và đọc được trên điện thoại.

---

### US4 – Có nguồn dữ liệu thứ hai (P4)

**Là** người vận hành, **tôi muốn** có thêm một nguồn dữ liệu miễn phí độc lập với CafeF, **để** có dự phòng khi nguồn chính lỗi và đối chiếu phát hiện dữ liệu sai.

*Vì sao:* Phase 1 chấp nhận rủi ro CafeF sai hoặc ngừng mà không phát hiện được.

**Yêu cầu**

- **FR-020**: Thêm ít nhất một nguồn miễn phí độc lập với CafeF; tuân thủ giới hạn tần suất và điều khoản của nguồn; không tải lại phiên đã đóng và đã có. (FR-101, FR-108, FR-111, C-04, NFR-11)
- **FR-021**: Khi nguồn chính lỗi sau khi thử lại, dùng nguồn dự phòng theo thứ tự cấu hình và ghi nguồn đã dùng. (FR-102)
- **FR-022**: Nên lấy sự kiện doanh nghiệp từ nguồn mới nếu có. File nhập tay được ưu tiên khi xung đột. (FR-105)
- **FR-023**: Đối chiếu giá gốc và khối lượng giữa các nguồn theo ngưỡng cấu hình (mặc định 0,5% cho giá, 5% cho khối lượng). (FR-110)
- **FR-024**: Mã không đạt ngưỡng chất lượng bị chặn phân tích, ghi lý do và cảnh báo. (FR-306)

**Tiêu chí chấp nhận**

1. Nguồn chính lỗi sau khi thử lại: dữ liệu lấy từ nguồn dự phòng, từng dòng ghi đúng nguồn.
2. Hai nguồn có ngày thiếu và giá lệch cố ý: báo cáo đối chiếu tách riêng “thiếu ngày” với “lệch giá” và kết luận đạt/không đạt theo ngưỡng.
3. Một mã có lỗi dữ liệu nghiêm trọng gần đây: mã đó không có dự báo, báo cáo nêu lý do; các mã khác vẫn chạy.
4. Nguồn mới và file nhập tay nói khác nhau về một sự kiện: dùng bản nhập tay, báo cáo chỗ xung đột.
5. Nguồn mới không có chỉ số VN30 hoặc sự kiện doanh nghiệp: ghi rõ phần thiếu, hệ thống không dừng.
6. Hai nguồn dùng quy ước điều chỉnh giá khác nhau: đối chiếu trên giá gốc.

---

### US5 – Thêm phương pháp và biết phương pháp nào thực sự có ích (P5)

**Là** người phân tích, **tôi muốn** thêm ba phương pháp (giá–khối lượng, mô hình nến và mô hình giá, định lượng) rồi đo đóng góp thật của từng phương pháp, **để** chỉ giữ những phương pháp có ích.

**Yêu cầu**

- **FR-025**: Có đặc trưng thống kê và ba phương pháp mới. Tất cả đạt kiểm tra không dùng dữ liệu tương lai của spec 001. (FR-406, FR-513, FR-514, FR-515)
- **FR-026**: Phương pháp mới chỉ bật mặc định sau khi đã đánh giá riêng. Mô hình nến và mô hình giá còn phải qua kiểm định ý nghĩa. (FR-514, FR-708)
- **FR-027**: Đánh giá từng phương pháp riêng lẻ và khi bỏ từng phương pháp khỏi tổng hợp. (FR-708)
- **FR-028**: Kiểm định ý nghĩa thống kê, tính đến nhãn chồng lấn, 5 mã tương quan cao và số biến thể đã thử. (FR-707)
- **FR-029**: Phân tích độ nhạy tham số và cảnh báo overfitting, không dùng cửa sổ khóa. Ngưỡng nhãn `k` không nằm trong lưới tham số, vì đổi `k` là đổi định nghĩa nhãn. (FR-709, FR-602)
- **FR-030**: Mỗi thay đổi cấu trúc gắn với một thí nghiệm đăng ký trước, có kết quả và quyết định khi đóng. Lưới tham số được đếm đủ số điểm. (FR-1110)

**Tiêu chí chấp nhận**

1. Chạy đánh giá bỏ từng phương pháp: báo cáo nêu mức thay đổi khi bỏ từng cái, có khoảng tin cậy, chỉ ra cái đóng góp âm.
2. Đưa vào một phương pháp ngẫu nhiên: kiểm định không coi nó là có ý nghĩa. Đưa vào một phương pháp có tín hiệu cài sẵn: báo cáo phân biệt được nó với phương pháp ngẫu nhiên.
3. Mô hình nến chưa chứng minh giá trị: cấu hình mặc định tắt nó.
4. Chạy phân tích độ nhạy trên một lưới tham số: mọi biến thể được đếm, cửa sổ khóa không bị dùng, có cảnh báo khi kết quả trong mẫu hơn hẳn ngoài mẫu.
5. Thêm phương pháp làm đổi model spec: dự báo thật của model spec cũ vẫn được chấm; thống kê của hai bên không gộp.
6. Cố đưa `k` vào lưới tham số: bị từ chối.

---

### US6 – Hệ thống tự học lại nhưng người dùng quyết định (P6)

**Là** chủ hệ thống, **tôi muốn** hệ thống học lại trọng số và bộ hiệu chỉnh xác suất theo lịch, kiểm tra rào chắn rồi chờ tôi duyệt, và cảnh báo sớm khi dữ liệu hoặc tín hiệu bất thường, **để** hệ thống thích nghi mà không tự ý đổi hành vi.

*Vì sao P6:* cần kết quả chấm điểm và đánh giá từng phương pháp trước.

**Yêu cầu**

- **FR-031**: Học trọng số theo hiệu quả lịch sử, chỉ dùng nhãn đã biết tại mốc học. Không phương pháp nào hơn mốc so sánh thì dùng trọng số bằng nhau. (FR-604b)
- **FR-032**: Hiệu chỉnh xác suất bằng cách cho phép dịch tỷ lệ từng lớp. Chưa đủ mẫu thì giữ điểm gốc và đánh dấu chưa hiệu chỉnh. (FR-610)
- **FR-033**: Việc học không dùng nhãn thuộc cửa sổ khóa chưa mở. (FR-702)
- **FR-034**: Tái học chạy theo lịch (mặc định 20 phiên) và qua rào chắn: đủ số mẫu hiệu dụng, giới hạn mức thay đổi, co về trọng số đều, không kém hơn trạng thái hiện hành. Mỗi trạng thái lưu nguồn gốc và khôi phục được bằng một lệnh. Backtest và vận hành dùng cùng một cách tái học. (FR-1107)
- **FR-035**: Trạng thái mới mặc định chờ người duyệt. Tái học không tạo model spec mới. (FR-1107, FR-1108)
- **FR-036**: Mỗi phiên kiểm tra drift đầu vào, phân phối tín hiệu, dự báo bất thường và việc nguồn sửa dữ liệu quá khứ. Ngưỡng drift được hiệu chỉnh trên dữ liệu phát triển và yêu cầu vượt ngưỡng nhiều phiên liên tiếp. (FR-1104)
- **FR-037**: Safe mode chỉ đổi theo hướng giảm rủi ro, áp dụng từ phiên kế tiếp, ghi rõ trên dự báo và báo cáo, chỉ thoát khi người xác nhận. Riêng chỉ báo drift không đủ để bật safe mode. (FR-1106)
- **FR-038**: Có báo cáo tuần và gói xem xét hằng tháng. Đề xuất loại phương pháp chỉ là đề xuất, không tự tắt. (FR-1111)

**Tiêu chí chấp nhận**

1. Đến mốc tái học, ứng viên đạt mọi rào chắn: trạng thái mới ở dạng chờ duyệt và chưa được dùng.
2. Người dùng duyệt một trạng thái chờ duyệt: các dự báo tạo sau đó dùng nó; lần duyệt ghi người, thời điểm, ghi chú.
3. Ứng viên kém hơn mức cho phép: bị từ chối, giữ trạng thái cũ, có cảnh báo.
4. Khôi phục về bản trước: dự báo sau dùng bản trước, dự báo cũ không đổi.
5. Nguồn sửa giá quá khứ vượt ngưỡng: có cảnh báo, kết quả liên quan bị đánh dấu “nghi vấn”.
6. Đang ở safe mode, không có người xác nhận: hệ thống không tự thoát.
7. Một chỉ báo drift đơn lẻ vượt ngưỡng: không bật safe mode.
8. Mọi phương pháp đều không hơn mốc: dùng trọng số bằng nhau, không lỗi chia cho 0.
9. Chưa đủ mẫu để học hoặc hiệu chỉnh: giữ trạng thái cũ hoặc điểm chưa hiệu chỉnh, và nói rõ.
10. Trạng thái chờ duyệt bị bỏ quên: dashboard nhắc; bản mới hơn thay thế bản chờ cũ.
11. Quá trình học dùng nhãn thuộc cửa sổ khóa chưa mở: kiểm thử thất bại.

## Tiêu chí thành công của phase

| Mã | Tiêu chí |
|---|---|
| SC-001 | 100% dự báo thật đã đáo hạn được chấm ở lần chạy kế tiếp sau khi có dữ liệu, hoặc có trạng thái nêu lý do. |
| SC-002 | Pipeline tự chạy ít nhất 14 phiên liên tiếp không cần can thiệp; chấm điểm và scorecard chạy mỗi ngày trong các phiên đó. |
| SC-003 | Có ít nhất 4 nguyên lý phân tích hoạt động, kèm đánh giá bỏ từng phương pháp và kiểm định ý nghĩa. |
| SC-004 | Ít nhất 1 lần tái học tự chạy qua rào chắn, được duyệt, được áp dụng; khôi phục đã được thử. |
| SC-005 | Dashboard hiện dự báo hằng ngày có giải thích hai ngôn ngữ; mỗi trang tải dưới 2 giây, đọc được trên điện thoại. |
| SC-006 | Khi pipeline không chạy, người mở dashboard thấy cảnh báo ngay ở trang đầu tiên, kèm đúng các phiên bị lỡ. |
| SC-007 | Máy chủ mới chạy được hệ thống trong không quá 30 phút; khôi phục từ bản sao lưu cho 100% báo cáo cũ đúng kết quả. |
| SC-008 | Pipeline hằng ngày cho 5 mã dưới 5 phút trên máy 2 vCPU, 4 GB RAM. |

Chất lượng dự báo không phải điều kiện nghiệm thu. “Không tìm thấy lợi thế” vẫn là kết luận hợp lệ.

## Ngoài phạm vi

- **Phase 3:** học máy, stacking, trọng số theo chế độ thị trường, dữ liệu cơ bản và khối ngoại, thông báo đẩy, dashboard đầy đủ, champion–challenger, cảnh báo suy giảm tuần tự.
- **Phase 4:** mô phỏng mua bán, toàn VN30, phát hành cho người khác.
- Phân quyền nhiều người dùng (chỉ một người dùng).
- Duyệt, khôi phục và promotion ngay trên dashboard (dashboard chỉ đọc).
- Cải thiện chất lượng dự báo như một điều kiện nghiệm thu.

## Giả định

- Máy chủ chạy Linux, tối thiểu 2 vCPU, 4 GB RAM, 40 GB đĩa. Hệ điều hành cụ thể được kiểm tra khi triển khai.
- Chính sách giữ bản sao lưu mặc định: 7 bản ngày, 4 bản tuần, 6 bản tháng.
- Các cửa sổ 2025–2026 còn khóa nên chưa được dùng để học (FR-033). Trọng số học dựa trên dữ liệu đến hết 2024, các cửa sổ đã mở và dữ liệu sau 2026. Muốn khác phải sửa constitution.
- Khung h20 cần 20 phiên mới có kết quả và tái học cũng 20 phiên một lần, nên SC-004 thực tế cần ít nhất 21 phiên. Dự báo thật tích lũy từ Phase 1 có thể rút ngắn.
- Khi lập plan nên chia đợt theo thứ tự ưu tiên US1 → US6, mỗi đợt dùng được độc lập.
- **Cổng h5.** Chủ dự án đã sửa `requirements.md` mục 11 ngày 2026-12-22 (v0.9): h5 “chưa đủ dữ liệu” thì làm toàn bộ Phase 2. Plan US1 đã xong; US2–US6 lập plan riêng từng đợt. Nếu h5 chuyển sang “không tốt hơn” thì dừng theo mục 11.
- **Nguồn dữ liệu thứ hai (US4).** Chọn nguồn bằng một khảo sát ngắn khi bắt đầu US4; ưu tiên nguồn có API trực tiếp, miễn phí. Chấp nhận tài khoản miễn phí tại công ty chứng khoán là “miễn phí” (theo `docs/review.md` mục 4, D1); không cài gói mã đóng lên máy chủ nếu có API trực tiếp. Chủ dự án xác nhận lựa chọn cuối trước khi bắt đầu US4.
- **Đích sao lưu (US2).** Chủ dự án cung cấp đích sao lưu ngoài máy chủ trước khi bắt đầu US2. Chưa có thì US2 vẫn làm nhưng phần sao lưu không nghiệm thu được (FR-010, SC-007).
- **Giá trị số của rào chắn tái học (FR-034).** Số mẫu hiệu dụng tối thiểu, giới hạn mức thay đổi, mức co về trọng số đều và mức “không kém hơn” chưa có số. Plan US6 đặt giá trị mặc định cấu hình được, hiệu chỉnh trên dữ liệu phát triển (không dùng cửa sổ khóa) và ghi vào thí nghiệm đăng ký trước.
- **Mức ý nghĩa thống kê (FR-028).** Plan US5 chọn một mức đã hiệu chỉnh theo số biến thể đã thử và ghi vào thí nghiệm đăng ký trước khi chạy; không đổi sau khi thấy kết quả.
- **Hệ điều hành máy chủ (US2).** Plan US2 chọn một bản Linux phổ biến có hỗ trợ dài hạn. Bước kiểm tra cấu hình (FR-008) dừng và báo rõ nếu máy không khớp.
- **Hai cổng 14 và 21 phiên.** Giữ 14 phiên cho SC-002. SC-004 nghiệm thu riêng, dùng dự báo thật từ Phase 1 để rút ngắn thời gian chờ, và báo cáo nghiệm thu ghi rõ cách tính (`docs/review.md` M7).
- **Đợt phát hành đầu tiên.** US1 được phát hành độc lập (chỉ chấm điểm, chưa có dashboard). Cho đến khi US3 sẵn sàng, kết quả chấm điểm xem được qua báo cáo hằng ngày hiện có.
