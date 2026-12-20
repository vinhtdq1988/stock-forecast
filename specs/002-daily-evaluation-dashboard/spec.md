# Feature Specification: Chấm điểm hằng ngày, dashboard và mở rộng kiểm định (Phase 2)

**Feature Branch**: `002-daily-evaluation-dashboard` (chưa tạo)

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "Tạo mỗi phase của features thành 1 spec tương ứng"

**Tài liệu nguồn**: [requirements.md](../../docs/requirements.md) v0.8, [features.md](../../docs/features.md) v0.9, [review.md](../../docs/review.md), [constitution](../../.specify/memory/constitution.md) v1.0.0

**Phase trước**: [spec 001](../001-trend-forecast-poc/spec.md)

## Phạm vi

Phase 1 đã cho dự báo và báo cáo kiểm thử trên quá khứ. Phase 2 trả lời ba câu hỏi:

1. Dự báo thật có đúng như backtest hứa không?
2. Hệ thống có tự chạy được trên máy chủ, và người dùng có xem được mỗi ngày không?
3. Thêm phương pháp, nguồn dữ liệu và việc tự học có làm dự báo tốt hơn một cách đo được không?

### Điều kiện bắt đầu

Phase 2 chỉ bắt đầu khi Phase 1 đạt nghiệm thu (`requirements.md` mục 12.1). Phạm vi được làm phụ thuộc kết luận backtest của khung h5 (mục 11):

| Kết luận h5 | Được làm |
|---|---|
| Tốt hơn | Toàn bộ spec này |
| Chưa đủ dữ liệu | **Chỉ User Story 1** (chấm điểm dự báo), đồng thời tiếp tục thu thập dự báo thật |
| Không tốt hơn | Không làm gì trong spec này; quay lại sửa phương pháp phân tích |

**Hiện trạng ngày 2026-12-20:** các báo cáo backtest đã chạy đều kết luận h5 “chưa đủ dữ liệu”, nên hiện chỉ User Story 1 được làm. Muốn làm thêm phần khác phải sửa quy tắc ở `requirements.md` mục 11 trước.

### Tính năng gộp trong spec

| User Story | Tính năng trong `features.md` |
|---|---|
| 1 – Chấm điểm | F7.09, F9.01 (bước `evaluate`) |
| 2 – Chạy trên máy chủ | F9.01 (bước 7–10), F9.03, F10.01, F10.02, F10.03 (tối thiểu) |
| 3 – Xem kết quả | F6.05, F8.01 (trợ giúp tiếng Anh), F8.02, F8.03, F8.05 (tối thiểu), F11.01 |
| 4 – Nguồn thứ hai | F1.01, F1.03 (dự phòng), F1.05 (API), F1.06, F3.04 |
| 5 – Phương pháp và kiểm định | F4.06, F5.05, F5.06, F5.07, F7.05, F7.06, F7.08, F11.05 |
| 6 – Tự học có rào chắn | F6.04, F6.08, F11.02 (chỉ báo sớm, safe mode), F11.03 (trọng số, hiệu chỉnh), F11.06 |

Spec nêu yêu cầu ở mức người dùng. Tiêu chí chấp nhận chi tiết của từng tính năng nằm ở [features.md](../../docs/features.md) mục 3; plan và tasks phải dùng cả hai.

**Không thuộc spec này:** học máy, stacking, trọng số theo chế độ thị trường, dữ liệu cơ bản và khối ngoại, thông báo đẩy, dashboard đầy đủ, champion–challenger, cảnh báo suy giảm tuần tự (Phase 3); mô phỏng mua bán, toàn VN30, phát hành cho người khác (Phase 4).

### Thuật ngữ

Thuật ngữ của [spec 001](../001-trend-forecast-poc/spec.md) giữ nguyên nghĩa. Thêm:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Đáo hạn | Dự báo đã đủ 5 hoặc 20 phiên nên biết được kết quả |
| Baseline sống | Baseline tính cho cùng mã, cùng ngày với dự báo thật |
| Scorecard | Bảng điểm: hiệu quả thực tế so với baseline sống |
| Dải kỳ vọng | Khoảng kết quả mà backtest cho là bình thường |
| Trạng thái học | Phần hệ thống tự học lại từ dữ liệu mới: trọng số, bộ hiệu chỉnh xác suất |
| Hiệu chỉnh xác suất | Chỉnh để dự báo ghi 58% thì thực tế đúng khoảng 58% |
| Safe mode | Chế độ an toàn: tạm quay về trạng thái học đã được duyệt trước đó |
| Model spec | Cấu trúc của mô hình: phương pháp, tham số, cách tổng hợp, định nghĩa nhãn |
| Drift | Dữ liệu hoặc tín hiệu hiện tại khác nhiều so với giai đoạn đã học |

## User Scenarios & Testing *(mandatory)*

Người dùng chính vẫn là chủ hệ thống, kiêm người duyệt và người vận hành.

### User Story 1 - Biết dự báo thật đúng hay sai (Priority: P1)

Sau mỗi phiên, hệ thống tự chấm các dự báo thật vừa đáo hạn, kèm kết quả của các baseline cho cùng mã và ngày.

**Why this priority**: Dữ liệu thật tích lũy rất chậm và không tạo lại được. Đây cũng là phần duy nhất được làm khi h5 “chưa đủ dữ liệu”.

**Independent Test**: Cho trước vài dự báo đã lưu và giá sau đó, chạy bước chấm điểm và so với kết quả tính tay.

**Acceptance Scenarios**:

1. **Given** các dự báo thật lưu từ Phase 1 đã đáo hạn, **When** chạy chấm điểm lần đầu, **Then** tất cả được chấm kèm baseline sống.
2. **Given** một ngày đã được chấm, **When** chạy lại, **Then** không có kết quả trùng.
3. **Given** có cổ tức cổ phiếu trong khoảng chờ kết quả, **When** chấm, **Then** nhãn thực không bị thành “giảm” do điều chỉnh giá.
4. **Given** cấu hình ngưỡng nhãn đã đổi sau khi dự báo được lưu, **When** chấm, **Then** vẫn dùng ngưỡng đã lưu cùng dự báo.
5. **Given** một mã tạm ngừng giao dịch hoặc dữ liệu quá khứ bị nguồn sửa, **When** chấm, **Then** kết quả được đánh dấu “không chấm được” hoặc “nghi vấn” và không vào thống kê chính.

---

### User Story 2 - Hệ thống tự chạy trên máy chủ (Priority: P2)

Người vận hành triển khai lên VPS bằng một lệnh. Hệ thống chạy sau mỗi phiên, được sao lưu, và cho biết khi nào nó không chạy.

**Why this priority**: Phase 1 chạy trên máy cá nhân, nên tắt máy là mất phiên dự báo thật.

**Independent Test**: Cài lên một máy chủ mới theo tài liệu, để chạy vài phiên, rồi khôi phục dữ liệu lên một máy khác.

**Acceptance Scenarios**:

1. **Given** một máy chủ mới đạt cấu hình tối thiểu, **When** triển khai theo tài liệu, **Then** hệ thống chạy được trong không quá 30 phút.
2. **Given** máy chủ thiếu RAM, đĩa hoặc phần mềm cần thiết, **When** triển khai, **Then** việc triển khai dừng với thông báo rõ thiếu gì.
3. **Given** đã có bản sao lưu, **When** khôi phục lên máy sạch, **Then** báo cáo của ngày cũ cho đúng kết quả cũ.
4. **Given** lỡ một tháng dữ liệu, **When** chạy bù, **Then** dự báo từng ngày giống như chạy đúng ngày, nhưng không được coi là dự báo thật.
5. **Given** bước tái học bị lỗi, **When** pipeline chạy, **Then** trạng thái học cũ được giữ, báo cáo vẫn được tạo và có cảnh báo.

---

### User Story 3 - Xem kết quả mỗi ngày trên dashboard (Priority: P3)

Người dùng mở dashboard trên máy tính hoặc điện thoại để xem xu thế, lý do, biểu đồ, hiệu quả thực tế và tình trạng hệ thống, bằng tiếng Việt hoặc tiếng Anh.

**Why this priority**: Dashboard là kênh nhận kết quả chính và là nơi duy nhất hiện cảnh báo.

**Independent Test**: Với dữ liệu mẫu và đồng hồ giả, đăng nhập, xem các trang, chuyển ngôn ngữ và giả lập pipeline không chạy.

**Acceptance Scenarios**:

1. **Given** đã đăng nhập, **When** mở trang tổng quan, **Then** thấy 5 mã × 2 khung với xu thế, mức tin cậy và thay đổi so với hôm trước.
2. **Given** một mã, **When** mở trang chi tiết, **Then** thấy giải thích bằng câu văn, lý do ngược chiều (nếu có), vùng giá, đóng góp của từng phương pháp và biểu đồ giá.
3. **Given** pipeline lỡ 3 phiên liên tiếp, **When** mở bất kỳ trang nào, **Then** có cảnh báo liệt kê đúng 3 phiên đó, bỏ qua ngày nghỉ.
4. **Given** chưa đăng nhập, **When** mở bất kỳ trang nào, **Then** chỉ thấy trang đăng nhập.
5. **Given** chưa đủ mẫu để kết luận một chỉ số, **When** xem hiệu quả thực tế, **Then** hiện “chưa đủ mẫu”, không tô màu tốt hay xấu.
6. **Given** xác suất chưa được hiệu chỉnh, **When** xem dự báo, **Then** con số được gọi là “điểm tin cậy”, không gọi là “xác suất”.

---

### User Story 4 - Có nguồn dữ liệu thứ hai (Priority: P4)

Hệ thống có thêm một nguồn miễn phí độc lập với CafeF, để dự phòng và đối chiếu.

**Why this priority**: Phase 1 chấp nhận rủi ro CafeF sai hoặc ngừng mà không phát hiện được.

**Independent Test**: Dùng dữ liệu mẫu của hai nguồn có lệch cố ý, và giả lập nguồn chính bị lỗi.

**Acceptance Scenarios**:

1. **Given** nguồn chính lỗi sau khi đã thử lại, **When** nạp dữ liệu, **Then** dữ liệu lấy từ nguồn dự phòng và từng dòng ghi đúng nguồn.
2. **Given** hai nguồn có ngày thiếu và giá lệch cố ý, **When** đối chiếu, **Then** báo cáo tách riêng “thiếu ngày” với “lệch giá” và kết luận đạt hoặc không đạt theo ngưỡng.
3. **Given** một mã có lỗi dữ liệu nghiêm trọng gần đây, **When** phân tích, **Then** mã đó không có dự báo và báo cáo nêu lý do; các mã khác vẫn chạy.
4. **Given** nguồn thứ hai và file nhập tay nói khác nhau về một sự kiện, **When** hợp nhất, **Then** bản nhập tay được dùng và chỗ xung đột được báo cáo.

---

### User Story 5 - Thêm phương pháp và biết phương pháp nào thực sự có ích (Priority: P5)

Người phân tích thêm ba phương pháp (giá–khối lượng, mô hình nến và mô hình giá, định lượng), rồi đo đóng góp thật của từng phương pháp.

**Why this priority**: Thêm phương pháp chỉ có giá trị khi đo được, nếu không chỉ làm tăng khả năng gặp may.

**Independent Test**: Đưa vào một phương pháp ngẫu nhiên và một phương pháp có tín hiệu cài sẵn, xem báo cáo có phân biệt được không.

**Acceptance Scenarios**:

1. **Given** các phương pháp đang bật, **When** chạy đánh giá bỏ từng phương pháp, **Then** báo cáo nêu mức thay đổi khi bỏ từng cái, có khoảng tin cậy, và chỉ ra cái đóng góp âm.
2. **Given** một phương pháp ngẫu nhiên, **When** kiểm định ý nghĩa, **Then** nó không được coi là có ý nghĩa.
3. **Given** một mô hình nến chưa chứng minh được giá trị, **When** dùng cấu hình mặc định, **Then** nó bị tắt.
4. **Given** một lưới tham số, **When** chạy phân tích độ nhạy, **Then** mọi biến thể được đếm, cửa sổ khóa không bị dùng, và có cảnh báo khi kết quả trong mẫu hơn hẳn ngoài mẫu.

---

### User Story 6 - Hệ thống tự học lại nhưng người dùng quyết định (Priority: P6)

Theo lịch, hệ thống học lại trọng số và bộ hiệu chỉnh xác suất, kiểm tra rào chắn rồi chờ người dùng duyệt. Nó cũng cảnh báo sớm khi dữ liệu hoặc tín hiệu bất thường.

**Why this priority**: Cần kết quả chấm điểm và đánh giá từng phương pháp trước, nên làm sau cùng.

**Independent Test**: Chạy tái học trên dữ liệu mẫu, thử duyệt, từ chối, khôi phục; giả lập dữ liệu bị sửa.

**Acceptance Scenarios**:

1. **Given** đến mốc tái học, **When** ứng viên đạt mọi rào chắn, **Then** trạng thái mới ở dạng chờ duyệt và chưa được dùng.
2. **Given** một trạng thái chờ duyệt, **When** người dùng duyệt, **Then** các dự báo tạo sau đó dùng nó; lần duyệt ghi người, thời điểm, ghi chú.
3. **Given** ứng viên kém hơn mức cho phép, **When** kiểm rào chắn, **Then** bị từ chối, giữ trạng thái cũ và có cảnh báo.
4. **Given** một trạng thái đang dùng, **When** khôi phục về bản trước, **Then** dự báo sau dùng bản trước, dự báo cũ không đổi.
5. **Given** nguồn sửa giá quá khứ vượt ngưỡng, **When** pipeline chạy, **Then** có cảnh báo và các kết quả liên quan được đánh dấu “nghi vấn”.
6. **Given** đang ở safe mode, **When** không có người xác nhận, **Then** hệ thống không tự thoát.

### Edge Cases

- **Thêm phương pháp mới làm đổi model spec:** dự báo thật của model spec cũ vẫn được chấm; thống kê của hai bên không gộp.
- **Mọi phương pháp đều không hơn mốc khi học trọng số:** dùng trọng số bằng nhau, không chia cho 0.
- **Chưa đủ mẫu để học hoặc hiệu chỉnh:** giữ trạng thái cũ hoặc điểm chưa hiệu chỉnh, và nói rõ.
- **Trạng thái chờ duyệt bị bỏ quên:** hệ thống nhắc trên dashboard; bản mới hơn thay thế bản chờ cũ.
- **Cảnh báo drift xuất hiện thường xuyên dù không có gì đổi:** một chỉ báo drift đơn lẻ không được tự bật safe mode.
- **Pipeline chết hẳn:** dashboard vẫn báo dữ liệu cũ, vì độ tươi được tính lúc xem.
- **Nguồn thứ hai không có chỉ số VN30 hoặc sự kiện doanh nghiệp:** ghi rõ phần thiếu, không dừng.
- **Hai nguồn dùng quy ước điều chỉnh khác nhau:** đối chiếu trên giá gốc.
- **Chưa có dự báo nào đáo hạn:** mục hiệu quả thực tế hiện “chưa có dự báo đáo hạn”.
- **Thiếu bản dịch của một câu giải thích:** kiểm thử thất bại.

## Requirements *(mandatory)*

Mã trong ngoặc là yêu cầu gốc trong `requirements.md` và tính năng trong `features.md`. Mã `FR-0xx` là của riêng spec này.

### Functional Requirements

**Chấm điểm (US1)**

- **FR-001**: Hệ thống PHẢI tự chấm mọi dự báo và tín hiệu đã đáo hạn mà chưa có kết quả. (FR-712, FR-1101, F7.09)
- **FR-002**: Nhãn thực PHẢI dùng quy tắc nhãn và ngưỡng đã lưu cùng dự báo. Hai mức giá để tính lợi suất PHẢI điều chỉnh theo cùng một bộ sự kiện đã biết tại ngày chấm. (FR-1101)
- **FR-003**: Mỗi kết quả PHẢI có trạng thái: hợp lệ, không chấm được, hoặc nghi vấn. Chỉ kết quả hợp lệ của dự báo thật đầu tiên vào thống kê chính. (FR-904, FR-1101)
- **FR-004**: Kết quả đã ghi KHÔNG ĐƯỢC sửa. Chấm lại tạo bản mới có liên kết tới bản cũ. (nguyên tắc V)
- **FR-005**: Hệ thống PHẢI tính baseline sống chỉ từ thông tin đã biết tại ngày dự báo, và chấm cùng cách. (FR-1102)

**Chạy trên máy chủ (US2)**

- **FR-006**: Pipeline hằng ngày PHẢI thêm các bước chấm điểm, giám sát, tái học (khi đến lịch) và báo cáo, sau bước lưu dự báo. Lỗi ở bước sau KHÔNG ĐƯỢC làm mất dự báo đã lưu. (FR-901, FR-903, F9.01)
- **FR-007**: Người dùng PHẢI chạy lại hoặc chạy bù được một khoảng ngày, chọn được bước. Chạy bù không gửi thông báo, và việc có phải dự báo thật vẫn do thời điểm tạo quyết định. (FR-904, F9.03)
- **FR-008**: Hệ thống PHẢI triển khai được lên VPS bằng một lệnh, kiểm tra cấu hình máy trước khi cài, và giữ nguyên dữ liệu khi cài lại. (C-01, C-06, NFR-08, F10.01)
- **FR-009**: Thông tin đăng nhập máy chủ KHÔNG ĐƯỢC xuất hiện trong mã, cấu hình, log, file hay tài liệu. Sau lần cài đầu PHẢI có bước gia cố (đăng nhập bằng khóa, tắt mật khẩu, tường lửa), chỉ chạy khi người vận hành xác nhận. (FR-1005, NFR-07)
- **FR-010**: Hệ thống PHẢI sao lưu ra ngoài VPS dữ liệu, file thô, cấu hình và trạng thái học, ở dạng mã hóa, có chính sách giữ, và khôi phục được. Không sao lưu bí mật ở dạng rõ. (FR-204, F10.02)
- **FR-011**: Hệ thống PHẢI cảnh báo khi pipeline lỗi hoặc không chạy trong ngày giao dịch, dữ liệu cũ hơn 1 phiên, đĩa đầy trên 80%, hoặc sao lưu thất bại. Cảnh báo trùng phải được gom. (FR-1004, F10.03)

**Xem kết quả (US3)**

- **FR-012**: Mỗi dự báo PHẢI có giải thích bằng câu văn ở cả tiếng Việt và tiếng Anh, lưu cùng dự báo, gồm lý do cùng chiều và ngược chiều. Giải thích không được mâu thuẫn với xu thế. (FR-608, NFR-12, F6.05)
- **FR-013**: Hệ thống PHẢI tạo báo cáo hằng ngày lưu trữ được, song ngữ, gồm tổng quan, từng mã kèm biểu đồ, trạng thái dữ liệu và hiệu quả thực tế. Mã không có dự báo vẫn xuất hiện kèm lý do. (FR-802, FR-806, F8.02)
- **FR-014**: Thêm kênh xuất kết quả PHẢI không cần sửa lõi. (FR-806)
- **FR-015**: Hệ thống PHẢI có giao diện chỉ đọc cho chương trình khác lấy dự báo, lịch sử, scorecard, cảnh báo, việc chờ duyệt, thí nghiệm, backtest và trạng thái dữ liệu. Giao diện này yêu cầu xác thực. (FR-803, F8.03)
- **FR-016**: Dashboard PHẢI có: trang tổng quan, chi tiết mã, hiệu quả thực tế và chờ duyệt. Mọi trang có cảnh báo sức khỏe tính tại thời điểm xem, danh sách phiên bị lỡ, và chuyển được ngôn ngữ. (FR-805, F8.05)
- **FR-017**: Dashboard PHẢI yêu cầu đăng nhập, chỉ đọc, và kết nối được mã hóa khi truy cập từ ngoài. Duyệt, khôi phục và promotion làm qua dòng lệnh. (NFR-07)
- **FR-018**: Mọi trang, báo cáo và phản hồi PHẢI có tuyên bố miễn trừ; thiếu là lỗi kiểm thử. Trợ giúp dòng lệnh PHẢI có thêm tiếng Anh. (mục 1.4, F8.01)
- **FR-019**: Scorecard PHẢI tính trên cửa sổ 60, 120, 250 phiên và lũy kế; luôn kèm chênh lệch so với baseline sống, khoảng tin cậy, số mẫu hiệu dụng; so với dải kỳ vọng từ backtest của cùng model spec. Số mẫu hiệu dụng dưới 30 thì ghi “chưa đủ mẫu”. (FR-1103, F11.01)

**Nguồn dữ liệu thứ hai (US4)**

- **FR-020**: Hệ thống PHẢI có thêm ít nhất một nguồn miễn phí độc lập với CafeF, tuân thủ giới hạn tần suất và điều khoản của nguồn, không tải lại phiên đã đóng và đã có. (FR-101, FR-108, FR-111, C-04, NFR-11, F1.01)
- **FR-021**: Khi nguồn chính lỗi sau khi thử lại, hệ thống PHẢI dùng nguồn dự phòng theo thứ tự cấu hình và ghi nguồn đã dùng. (FR-102, F1.03)
- **FR-022**: Hệ thống NÊN lấy sự kiện doanh nghiệp từ nguồn mới nếu có. File nhập tay được ưu tiên khi xung đột. (FR-105, F1.05)
- **FR-023**: Hệ thống PHẢI đối chiếu giá gốc và khối lượng giữa các nguồn theo ngưỡng cấu hình (mặc định 0,5% cho giá, 5% cho khối lượng). (FR-110, F1.06)
- **FR-024**: Mã không đạt ngưỡng chất lượng PHẢI bị chặn phân tích, ghi lý do và cảnh báo. (FR-306, F3.04)

**Phương pháp và kiểm định (US5)**

- **FR-025**: Hệ thống PHẢI có đặc trưng thống kê và ba phương pháp mới: giá–khối lượng, mô hình nến và mô hình giá, định lượng. Tất cả đạt kiểm tra không dùng dữ liệu tương lai của spec 001. (FR-406, FR-513, FR-514, FR-515, F4.06, F5.05–F5.07)
- **FR-026**: Phương pháp mới chỉ được bật mặc định sau khi đã đánh giá riêng. Mô hình nến và mô hình giá còn phải qua kiểm định ý nghĩa. (FR-514, FR-708)
- **FR-027**: Hệ thống PHẢI đánh giá từng phương pháp riêng lẻ và khi bỏ từng phương pháp khỏi tổng hợp. (FR-708, F7.05)
- **FR-028**: Hệ thống PHẢI kiểm định ý nghĩa thống kê, tính đến nhãn chồng lấn, 5 mã tương quan cao và số biến thể đã thử. (FR-707, F7.06)
- **FR-029**: Hệ thống PHẢI phân tích độ nhạy tham số và cảnh báo overfitting, không dùng cửa sổ khóa. Ngưỡng nhãn `k` KHÔNG nằm trong lưới tham số, vì đổi `k` là đổi định nghĩa nhãn. (FR-709, FR-602, review M6, F7.08)
- **FR-030**: Mỗi thay đổi cấu trúc PHẢI gắn với một thí nghiệm đăng ký trước, có kết quả và quyết định khi đóng. Lưới tham số được đếm đủ số điểm. (FR-1110, F11.05)

**Tự học có rào chắn (US6)**

- **FR-031**: Hệ thống PHẢI học trọng số theo hiệu quả lịch sử, chỉ dùng nhãn đã biết tại mốc học. Khi không phương pháp nào hơn mốc so sánh thì dùng trọng số bằng nhau. (FR-604b, review H1, F6.04)
- **FR-032**: Hệ thống PHẢI hiệu chỉnh xác suất bằng cách cho phép dịch tỷ lệ từng lớp. Chưa đủ mẫu thì giữ điểm gốc và đánh dấu chưa hiệu chỉnh. (FR-610, review B3, F6.08)
- **FR-033**: Việc học KHÔNG ĐƯỢC dùng nhãn thuộc cửa sổ khóa chưa mở. (FR-702, nguyên tắc V)
- **FR-034**: Tái học PHẢI chạy theo lịch (mặc định 20 phiên) và qua rào chắn: đủ số mẫu hiệu dụng, giới hạn mức thay đổi, co về trọng số đều, không kém hơn trạng thái hiện hành. Mỗi trạng thái lưu nguồn gốc và khôi phục được bằng một lệnh. Backtest và vận hành dùng cùng một cách tái học. (FR-1107, review M1, M8, F11.03)
- **FR-035**: Trạng thái mới mặc định PHẢI chờ người duyệt. Tái học không tạo model spec mới. (FR-1107, FR-1108)
- **FR-036**: Mỗi phiên, hệ thống PHẢI kiểm tra drift đầu vào, phân phối tín hiệu, dự báo bất thường và việc nguồn sửa dữ liệu quá khứ. Ngưỡng drift PHẢI được hiệu chỉnh trên dữ liệu phát triển và yêu cầu vượt ngưỡng nhiều phiên liên tiếp. (FR-1104, review H6, F11.02)
- **FR-037**: Safe mode chỉ được thay đổi theo hướng giảm rủi ro, áp dụng từ phiên kế tiếp, ghi rõ trên dự báo và báo cáo, và chỉ thoát khi người xác nhận. Riêng chỉ báo drift không đủ để bật safe mode. (FR-1106, review H6)
- **FR-038**: Hệ thống PHẢI có báo cáo tuần và gói xem xét hằng tháng. Đề xuất loại phương pháp chỉ là đề xuất, không tự tắt. (FR-1111, F11.06)

### Key Entities

- **Kết quả dự báo / kết quả tín hiệu**: lợi suất và nhãn thực, trạng thái, dữ liệu đã dùng để chấm, bản bị thay thế.
- **Kết quả baseline sống**: baseline nào, mã, ngày, khung, đúng hay sai.
- **Ảnh chụp scorecard**: chỉ số, cửa sổ, khoảng tin cậy, số mẫu hiệu dụng, trạng thái so với dải.
- **Kết quả đối chiếu nguồn**: mã, ngày thiếu, dòng lệch, kết luận.
- **Trạng thái học**: loại, cửa sổ dữ liệu, chỉ số trước và sau, kết quả rào chắn, trạng thái (chờ duyệt, đang dùng, bị từ chối, bị thay thế, đã khôi phục), bản cha, người duyệt.
- **Sự kiện giám sát**: chỉ số, phạm vi, giá trị, ngưỡng, mức độ, hành động.
- **Thí nghiệm**: mở rộng từ spec 001, thêm kết quả và quyết định khi đóng.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% dự báo thật đã đáo hạn được chấm ở lần chạy kế tiếp sau khi có dữ liệu, hoặc có trạng thái nêu lý do.
- **SC-002**: Pipeline tự chạy ít nhất 14 phiên liên tiếp không cần can thiệp; trong cùng các phiên đó, chấm điểm và scorecard chạy mỗi ngày. (mục 12.1 Phase 2 c, e)
- **SC-003**: Có ít nhất 4 nguyên lý phân tích hoạt động, kèm kết quả đánh giá bỏ từng phương pháp và kiểm định ý nghĩa. (12.1 Phase 2 a, b)
- **SC-004**: Ít nhất 1 lần tái học tự chạy qua rào chắn, được duyệt, được áp dụng; khôi phục đã được thử. (12.1 Phase 2 f)
- **SC-005**: Dashboard hiện dự báo hằng ngày có giải thích ở cả hai ngôn ngữ; mỗi trang tải dưới 2 giây và đọc được trên điện thoại. (12.1 Phase 2 d)
- **SC-006**: Khi pipeline không chạy, người mở dashboard thấy cảnh báo ngay ở trang đầu tiên, kèm đúng các phiên bị lỡ.
- **SC-007**: Máy chủ mới chạy được hệ thống trong không quá 30 phút; khôi phục từ bản sao lưu cho 100% báo cáo cũ đúng kết quả.
- **SC-008**: Pipeline hằng ngày cho 5 mã vẫn dưới 5 phút trên máy 2 vCPU, 4 GB RAM. (NFR-01, NFR-02)

Chất lượng dự báo không phải điều kiện nghiệm thu. “Không tìm thấy lợi thế” vẫn là kết luận hợp lệ.

## Assumptions

- Phase 1 đã đạt nghiệm thu. Ngày 2026-12-20 còn 4 task nghiệm thu chưa xong trong [tasks.md](../001-trend-forecast-poc/tasks.md).
- **Nguồn thứ hai** được chọn sau một khảo sát ngắn khi bắt đầu US4. Đề xuất theo review (mục 4, D1): tài khoản miễn phí tại công ty chứng khoán vẫn tính là “miễn phí”; không cài gói mã đóng lên VPS. Chủ dự án cần xác nhận.
- **Học và cửa sổ khóa:** các cửa sổ 2025–2026 còn khóa nên chưa được dùng để học (FR-033). Trọng số học vì vậy dựa trên dữ liệu đến hết 2024, các cửa sổ đã mở và dữ liệu sau 2026. Muốn khác phải sửa constitution.
- **Cổng 14 phiên:** khung h20 cần 20 phiên mới có kết quả và tái học cũng 20 phiên một lần, nên SC-004 thực tế cần ít nhất 21 phiên (review M7). Dự báo thật tích lũy từ Phase 1 có thể rút ngắn.
- VPS chạy Linux, đạt ít nhất 2 vCPU, 4 GB RAM, 40 GB đĩa. Hệ điều hành cụ thể chưa xác định và được kiểm tra khi triển khai.
- Đích sao lưu ngoài VPS do chủ dự án cung cấp. Giữ mặc định 7 bản ngày, 4 bản tuần, 6 bản tháng.
- Một người dùng; chưa cần phân quyền nhiều người.
- Spec này lớn (6 user story). Khi lập plan nên chia đợt theo đúng thứ tự ưu tiên, mỗi đợt dùng được độc lập.
