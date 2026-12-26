# Feature Specification: Mở rộng toàn VN30, mô phỏng chiến lược và chuẩn bị phát hành (Phase 4)

**Feature Branch**: `004-vn30-scaleup-release` (chưa tạo)

**Created**: 2026-12-20 | **Cập nhật**: 2026-12-26

**Status**: Draft

**Input**: User description: "Tạo mỗi phase của features thành 1 spec tương ứng"

**Tài liệu nguồn**: [requirements.md](../../docs/requirements.md) v0.11, [features.md](../../docs/features.md) v0.10, [constitution](../../.specify/memory/constitution.md) v1.0.0

**Phase trước**: [spec 003](../003-ml-ensemble-promotion/spec.md)

## Phạm vi

Phase 4 mở hệ thống ra 30 mã VN30, đo xem dự báo có dùng được để mua bán không, và đặt điều kiện trước khi cho người khác xem.

**Điều kiện bắt đầu:** Phase 3 đạt nghiệm thu (`requirements.md` mục 12.1). Riêng User Story 2 được làm trước trên 5 mã pilot, theo ngoại lệ ở `requirements.md` mục 11: không triển khai lên máy chủ, không ghi vào cơ sở dữ liệu thật, không mở cửa sổ khóa. Sổ thí nghiệm của phần này nằm trong một bản sao cố định.

**Thứ tự làm:**

1. User Story 2 trên 5 mã, rồi áp dụng quy tắc quyết định (FR-016).
2. User Story 1: mở ra 30 mã, rồi chạy lại User Story 2.
3. User Story 3: kiểm chứng khả năng mở rộng.
4. User Story 5: cổng phát hành.
5. User Story 4: làm sau cùng, có thể bỏ.

| User Story | Tính năng trong `features.md` |
|---|---|
| 1 – Toàn VN30 | F10.04 (mở rộng, hiệu năng) |
| 2 – Mô phỏng chiến lược | F7.07 |
| 3 – Kiểm chứng khả năng mở rộng | F10.04 (kiểm chứng G-04) |
| 4 – Phương pháp thử nghiệm | F5.11 |
| 5 – Cổng phát hành | F8.06 |

Spec nêu yêu cầu ở mức người dùng. Tiêu chí chấp nhận chi tiết của từng tính năng nằm ở [features.md](../../docs/features.md) mục 3; plan và tasks phải dùng cả hai. Chỗ nào khác nhau thì theo spec này.

**Không thuộc spec này:** tự động đặt lệnh, quản trị danh mục thật, tư vấn cá nhân hóa, dữ liệu trong phiên (`requirements.md` mục 1.3). Quy tắc cắt lỗ và tỷ trọng ở User Story 2 chỉ là giả lập trên quá khứ, không phải lời khuyên đầu tư. Spec này đặt **cổng** phát hành, không tự phát hành.

### Vì sao làm mô phỏng trước

Số liệu từ backtest 2017–2024 trên 5 mã, mua ở giá mở cửa phiên kế tiếp, chưa trừ chi phí:

| Dự báo | Lợi suất trung bình sau 5 phiên | Sau 20 phiên |
|---|---|---|
| Tăng | +0,51% | +2,07% |
| Giảm | +0,04% | +0,87% |
| Trung bình mọi phiên | +0,31% | +1,51% |

- Ở khung 5 phiên, dự báo tăng chỉ hơn trung bình 0,20 điểm %. Một vòng mua bán tốn khoảng 0,4%, nếu giả định phí 0,15% mỗi chiều và thuế bán 0,1%.
- Sau dự báo giảm, giá trung bình vẫn không giảm.
- Điểm tin cậy chưa phản ánh khả năng đúng: ở khung 20 phiên, nhóm trên 90% chỉ đúng 19,2%.

### Thuật ngữ

Thuật ngữ của [spec 001](../001-trend-forecast-poc/spec.md) giữ nguyên nghĩa. Thêm:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Mô phỏng chiến lược | Giả lập mua bán theo dự báo trên quá khứ, không đặt lệnh thật |
| Trượt giá | Chênh lệch giữa giá mong muốn và giá khớp |
| T+ | Số ngày phải chờ cổ phiếu về mới bán được |
| Drawdown tối đa | Mức sụt lớn nhất từ đỉnh của tài sản |
| ATR | Biên độ dao động trung bình mỗi phiên của một mã |
| Bán khống | Bán cổ phiếu đi vay để kiếm lời khi giá giảm |
| Độ rộng thị trường | Tỷ lệ mã tăng giá so với mã giảm giá trên toàn sàn |
| Hiệu chỉnh xác suất | Chỉnh điểm tin cậy để khớp với tỷ lệ đúng thật, ví dụ nhóm 60% thì đúng khoảng 60% |
| Thành phần theo thời điểm | Danh sách mã trong rổ VN30 đúng như tại từng ngày trong quá khứ |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Theo dõi toàn bộ VN30 (Priority: P2)

Người dùng đổi danh sách mã trong cấu hình từ 5 lên 30, nạp lịch sử và nhận dự báo hằng ngày cho cả rổ.

**Why this priority**: Năm mã pilot lệch ngành và tương quan cao, nên không suy rộng được.

**Independent Test**: Đổi cấu hình trên một môi trường thử, nạp dữ liệu 30 mã, đo thời gian và bộ nhớ.

**Acceptance Scenarios**:

1. **Given** hệ thống đang chạy 5 mã, **When** đổi danh sách lên 30 trong cấu hình, **Then** không cần sửa chương trình.
2. **Given** 30 mã đủ dữ liệu, **When** chạy pipeline hằng ngày, **Then** có 60 dự báo (30 mã × 2 khung) trong dưới 10 phút.
3. **Given** một mã mới niêm yết chưa đủ lịch sử, **When** phân tích, **Then** mã đó được bỏ qua kèm lý do.
4. **Given** đã mở rộng, **When** xem hiệu quả, **Then** xem riêng được kết quả của 5 mã pilot và của từng ngành.
5. **Given** mô phỏng trên 5 mã cho kết quả không hơn mua và giữ, **When** xét mở rộng, **Then** chưa mở rộng và phải sửa phương pháp trước.

---

### User Story 2 - Biết dự báo có sinh lời sau chi phí không (Priority: P1)

Người phân tích đặt quy tắc mua bán theo dự báo và nhận báo cáo lợi nhuận, rủi ro, so với chỉ mua và giữ.

**Why this priority**: Dự báo đúng hơn đoán mò chưa chắc đủ bù phí, thuế và trượt giá. Kết quả này quyết định có nên mở rộng tiếp không.

**Independent Test**: Chạy các kịch bản ngắn đã tính tay cho từng quy tắc thị trường.

**Acceptance Scenarios**:

1. **Given** tín hiệu mua tại phiên *t*, **When** mô phỏng, **Then** lệnh khớp ở giá mở cửa phiên *t+1*.
2. **Given** giá mở cửa đứng ở trần khi mua hoặc sàn khi bán, **When** mô phỏng, **Then** lệnh không khớp.
3. **Given** cổ phiếu chưa về, **When** có tín hiệu bán, **Then** chưa được bán.
4. **Given** đang giữ cổ phiếu qua ngày chia cổ tức, **When** mô phỏng, **Then** tiền hoặc số cổ phiếu được cộng đúng nếu có sự kiện thật. Nếu chỉ có hệ số suy ra thì dùng lợi suất điều chỉnh và báo cáo ghi rõ là gần đúng.
5. **Given** mô phỏng xong, **When** mở báo cáo, **Then** có lợi nhuận, rủi ro, chi phí, so sánh với mua và giữ, và các giả định đơn giản hóa.
6. **Given** dự báo giảm, **When** mô phỏng, **Then** chỉ thoát vị thế hoặc đứng ngoài, không bán khống.
7. **Given** giá chạm mức cắt lỗ khi cổ phiếu đã về, **When** mô phỏng, **Then** bán theo quy tắc cắt lỗ và ghi lý do.
8. **Given** lệnh mua làm vượt tỷ trọng tối đa của mã hoặc ngành, **When** mô phỏng, **Then** giảm khối lượng hoặc bỏ lệnh, có ghi lý do.
9. **Given** quy tắc giao dịch của sàn thay đổi trong giai đoạn mô phỏng, **When** khớp lệnh, **Then** dùng đúng quy tắc có hiệu lực tại ngày đó.
10. **Given** quy tắc mua bán chưa được đăng ký thí nghiệm, **When** chạy mô phỏng, **Then** hệ thống từ chối.

---

### User Story 3 - Chứng minh hệ thống mở rộng được (Priority: P3)

Người phát triển thêm một nguồn dữ liệu mới và một phương pháp mới chỉ bằng module và cấu hình.

**Why this priority**: Đây là mục tiêu G-04, cần kiểm chứng trên hệ thống đã đầy đủ.

**Independent Test**: Xem thay đổi thực tế và xác nhận phần lõi không bị sửa.

**Acceptance Scenarios**:

1. **Given** một nguồn và một phương pháp mới, **When** khai báo trong cấu hình, **Then** chúng chạy được mà không file lõi nào đổi.
2. **Given** phần bổ sung đó, **When** chạy bộ kiểm tra chung, **Then** đạt mà không cần sửa bộ kiểm tra.

---

### User Story 4 - Thử phương pháp chủ quan một cách công bằng (Priority: P5)

Người phân tích thử Elliott Wave hoặc phương pháp chủ quan khác dưới dạng thử nghiệm.

**Why this priority**: Giá trị chưa được chứng minh; không bắt buộc để nghiệm thu. Ba phương pháp thêm gần nhất (khối lượng, mô hình nến, định lượng) đều chưa đủ bằng chứng là có ích, nên có thể bỏ story này.

**Independent Test**: Bật phương pháp thử nghiệm và chạy đánh giá như các phương pháp khác.

**Acceptance Scenarios**:

1. **Given** cấu hình mặc định, **When** chạy phân tích, **Then** phương pháp thử nghiệm bị tắt.
2. **Given** phương pháp đã đánh giá, **When** quyết định giữ hay bỏ, **Then** quyết định và lý do được ghi vào tài liệu.

---

### User Story 5 - Không phát hành khi chưa đủ điều kiện (Priority: P4)

Chủ hệ thống muốn cho người khác xem kết quả. Hệ thống chỉ cho phép khi đủ danh sách điều kiện đã được xác nhận.

**Why this priority**: Phát hành là mục tiêu cuối cùng và có rủi ro pháp lý.

**Independent Test**: Bật chế độ công khai khi danh sách còn thiếu, rồi khi đã đủ.

**Acceptance Scenarios**:

1. **Given** danh sách điều kiện còn thiếu, **When** bật chế độ công khai, **Then** hệ thống từ chối khởi động và nêu mục thiếu.
2. **Given** đủ điều kiện, **When** người ngoài truy cập, **Then** họ phải đăng nhập, chỉ thấy phần được phép, và luôn thấy tuyên bố miễn trừ.
3. **Given** chế độ công khai, **When** xem hiệu quả, **Then** chỉ thấy kết quả dự báo thật, không thấy kết quả backtest trình bày như hiệu quả thực.

### Edge Cases

- **Rổ VN30 đổi thành phần:** mã bị loại vẫn được chấm các dự báo đã lưu; mã mới cần đủ lịch sử trước khi phân tích.
- **Không có thành phần theo thời điểm:** báo cáo vẫn cảnh báo thiên lệch do chỉ xét mã hiện tại.
- **Thiếu chỉ số VN30:** dùng quỹ `E1VFVN30` làm mốc và ghi rõ đây là quỹ, không phải chỉ số. Quỹ thiếu giá ở ngày cần so thì ghi rõ khoảng thiếu, không tự điền.
- **Giá mở cửa đã nhảy qua mức cắt lỗ:** khớp ở giá mở cửa, không khớp ở mức cắt lỗ.
- **Cần cắt lỗ nhưng cổ phiếu chưa về hoặc giá mở cửa ở sàn:** chờ phiên bán được đầu tiên và ghi khoản lỗ thực tế.
- **Đang giữ cổ phiếu qua ngày không hưởng quyền:** điều chỉnh mức cắt lỗ theo hệ số giá của ngày đó, để không cắt lỗ giả.
- **Trong ngày giá chạm cả mức cắt lỗ lẫn mức có lợi:** dữ liệu cuối ngày không cho biết mức nào đến trước, nên tính theo trường hợp xấu hơn.
- **30 mã làm nguồn miễn phí bị giới hạn tần suất:** lần nạp lịch sử đầu được phép chậm; chạy hằng ngày vẫn phải đạt thời hạn.
- **Vượt 10 phút hoặc 4 GB RAM:** nghiệm thu không đạt; phải tối ưu hoặc đổi kho lưu trữ mà không mất dữ liệu cũ.
- **Vốn không đủ mua một lô 100:** bỏ lệnh và ghi lại.
- **Nguồn dữ liệu cấm phân phối lại:** cổng phát hành không đạt cho tới khi đổi nguồn.

## Requirements *(mandatory)*

Mã trong ngoặc là yêu cầu gốc trong `requirements.md` và tính năng trong `features.md`. Mã `FR-0xx` là của riêng spec này.

### Functional Requirements

**Toàn VN30 (US1)**

- **FR-001**: Hệ thống PHẢI mở rộng từ 5 lên 30 mã chỉ bằng cấu hình. (NFR-05, G-04, F10.04)
- **FR-002**: Pipeline hằng ngày cho 30 mã PHẢI xong dưới 10 phút trong 4 GB RAM. (NFR-01, NFR-02)
- **FR-003**: Nếu đổi kho lưu trữ để đạt hiệu năng, hệ thống PHẢI chuyển đủ dữ liệu cũ và giữ nguyên mọi dự báo đã lưu. (FR-202)
- **FR-004**: Hệ thống NÊN dùng thành phần VN30 theo thời điểm khi có dữ liệu; không có thì báo cáo PHẢI ghi rõ. (FR-710, R-06)
- **FR-005**: Kết quả PHẢI xem được riêng cho 5 mã pilot và cho toàn rổ. Đánh giá trên 30 mã PHẢI được đăng ký là thí nghiệm mới. Kết quả PHẢI tách được theo ngành. (FR-1110)

**Mô phỏng chiến lược (US2)**

- **FR-006**: Hệ thống PHẢI mô phỏng theo giá gốc: tín hiệu tại *t* khớp ở giá mở cửa *t+1*. Quy tắc mua bán và vốn nằm trong cấu hình. Chỉ mua rồi bán, KHÔNG ĐƯỢC bán khống. Thiếu sự kiện quyền thật thì được dùng lợi suất điều chỉnh, và báo cáo PHẢI ghi rõ. (FR-105, FR-303, FR-704, F7.07)
- **FR-007**: Mô phỏng PHẢI tính phí, thuế bán, trượt giá, lô giao dịch, biên độ, T+, và cổ tức khi đang giữ. Mọi tham số cấu hình được. Lô, biên độ, thuế và T+ PHẢI có ngày hiệu lực. (FR-705, C-05)
- **FR-008**: Báo cáo PHẢI có lợi nhuận tổng và hằng năm, Sharpe, Sortino, drawdown tối đa, tỷ lệ thắng, hệ số lợi nhuận, số lệnh, vòng quay, thời gian giữ; so với mua và giữ từng mã, mua và giữ cả nhóm mã, và giữ VN30. Báo cáo PHẢI tách theo năm và theo ngành, và có khoảng tin cậy 95% cho chênh lệch so với mua và giữ. (FR-704, FR-706, FR-707)
- **FR-009**: Mô phỏng KHÔNG ĐƯỢC dùng cửa sổ khóa chưa mở, và kết quả phải tái lập được. (FR-702, FR-711)
- **FR-015**: Mọi quy tắc mua bán, kể cả biến thể, PHẢI được đăng ký thí nghiệm trước khi chạy và được đếm vào số biến thể đã thử. (FR-1110)
- **FR-016**: Sau mô phỏng PHẢI ghi quyết định theo “Quy tắc quyết định sau mô phỏng” ở `requirements.md` mục 11. Chiến lược không hơn mua và giữ sau chi phí thì không mở rộng ra 30 mã. (FR-704)
- **FR-017**: Mô phỏng PHẢI có quản trị rủi ro tối thiểu: cắt lỗ theo ATR, tỷ trọng tối đa mỗi mã, tỷ trọng tối đa mỗi ngành. Báo cáo PHẢI so kết quả có và không có các quy tắc này. (FR-704)
- **FR-018**: Quy tắc mua bán KHÔNG ĐƯỢC dùng điểm tin cậy chưa hiệu chỉnh để chọn lệnh hay tăng tỷ trọng. (FR-610)
- **FR-019**: Mô phỏng PHẢI báo cáo kết quả ở ít nhất ba mức chi phí, và giới hạn mỗi lệnh theo tỷ lệ của giá trị giao dịch bình quân. (FR-705)
- **FR-020**: Hệ thống PHẢI so được chiến lược có và không có bộ lọc xu hướng VN-Index. Bộ lọc NÊN dùng thêm độ rộng thị trường tính từ mọi cổ phiếu trong file CafeF, không tính từ các mã đang theo dõi. (FR-517)

**Mở rộng (US3)**

- **FR-010**: Thêm 1 nguồn dữ liệu và 1 phương pháp phân tích mới PHẢI chỉ cần module và cấu hình; có bằng chứng phần lõi không đổi. (G-04, FR-1002, F10.04)

**Phương pháp thử nghiệm (US4)**

- **FR-011**: Phương pháp chủ quan, nếu có, PHẢI được đánh dấu thử nghiệm, mặc định tắt, không nằm trong lõi, qua cùng kiểm tra và đánh giá, và có quyết định giữ hoặc bỏ. (FR-519, F5.11)

**Cổng phát hành (US5)**

- **FR-012**: Chế độ công khai mặc định tắt. Hệ thống PHẢI từ chối khởi động ở chế độ này khi danh sách kiểm tra chưa đủ xác nhận có tên người ký. (FR-807, C-07, F8.06)
- **FR-013**: Danh sách kiểm tra PHẢI gồm: (a) kết luận rà soát pháp lý; (b) nguồn dữ liệu cho phép phân phối lại kết quả; (c) xác thực, phân quyền nhiều người dùng, giới hạn truy cập; (d) tuyên bố miễn trừ và điều khoản song ngữ đã duyệt; (e) ít nhất 250 phiên dự báo thật, hiệu quả chỉ trình bày từ dự báo thật; (f) xác suất hiển thị đã được hiệu chỉnh. (FR-610, FR-807, NFR-11, R-14)
- **FR-014**: Người ngoài KHÔNG ĐƯỢC duyệt, khôi phục, promotion hay xem cấu hình và bí mật. (NFR-07, FR-1005)

### Key Entities

- **Thành phần rổ theo thời điểm**: mã, ngày vào, ngày ra.
- **Lần mô phỏng**: thí nghiệm, quy tắc, vốn, chi phí, khoảng ngày, chỉ số kết quả, quyết định.
- **Quy tắc thị trường theo thời kỳ**: sàn, loại quy tắc, giá trị, ngày bắt đầu hiệu lực, văn bản nguồn.
- **Lệnh mô phỏng**: mã, chiều, ngày, giá khớp, số lượng, chi phí, lý do không khớp.
- **Mục kiểm tra phát hành**: điều kiện, bằng chứng, người xác nhận, ngày.
- **Người dùng bên ngoài**: tài khoản, quyền.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Toàn VN30 chạy ổn định 20 phiên liên tiếp, mỗi phiên dưới 10 phút và dưới 4 GB RAM. (12.1 Phase 4 a)
- **SC-002**: Thêm một nguồn và một phương pháp mới với 0 file lõi bị sửa. (12.1 Phase 4 b)
- **SC-003**: Mô phỏng cho kết quả kèm chi phí; 100% quy tắc thị trường khớp kịch bản tính tay; chạy lại cho kết quả giống hệt. (12.1 Phase 4 c)
- **SC-004**: 100% lần thử bật chế độ công khai khi thiếu điều kiện đều bị từ chối.
- **SC-005**: 100% lần mô phỏng gắn với một thí nghiệm đã đăng ký trước.
- **SC-006**: Có quyết định bằng văn bản theo FR-016 trước khi mở rộng ra 30 mã.

Mức lợi nhuận mô phỏng không phải điều kiện nghiệm thu, nhưng quyết định có mở rộng tiếp không (FR-016). Phát hành ra ngoài là cổng riêng, không thuộc nghiệm thu Phase 4.

## Assumptions

- Phase 3 đạt nghiệm thu, trừ phần User Story 2 làm trước trên 5 mã.
- 20 phiên ở SC-001 là giá trị đề xuất; `requirements.md` chỉ ghi “chạy ổn định”.
- Chỉ số VN30 lấy từ nguồn thứ hai của Phase 2, vì file CafeF không có. Nếu nguồn đó cũng không có thì dùng quỹ `E1VFVN30`. File CafeF ngày 18/12/2026 có 2.494 phiên của quỹ này, từ 06/10/2014, ít hơn số phiên thị trường; phải kiểm các ngày thiếu trước khi dùng.
- Cả 133 sự kiện quyền của 5 mã đang lưu đều là suy ra, chỉ có hệ số, không có loại, tỷ lệ hay số tiền. Muốn cộng đúng cổ tức thì phải nhập sự kiện thật.
- Thời gian nạp lịch sử lần đầu cho 25 mã mới không tính vào ngưỡng hiệu năng.
- Không dùng một mức T+ và một cỡ lô cho mọi năm. Theo hiểu biết hiện có, thời gian cổ phiếu về được rút ngắn từ cuối tháng 8/2022, và lô ở HOSE tăng từ 10 lên 100 từ đầu năm 2021. **Hai mốc này chưa được đối chiếu với văn bản gốc**; phải làm trước khi viết quy tắc.
- Mức cắt lỗ, tỷ trọng tối đa, mức chi phí và giới hạn thanh khoản chưa có con số. Plan phải đề xuất và đăng ký trước lần mô phỏng đầu tiên.
- 250 phiên ở FR-013 là mức tối thiểu đề xuất, chưa đủ để chứng minh một lợi thế nhỏ.
- Phát hành gần như chắc chắn cần đổi sang nguồn dữ liệu có giấy phép. Việc chọn và mua nguồn là quyết định riêng của chủ dự án, vì trái với ràng buộc miễn phí của PoC (C-04).
- Mở rộng ra rổ ngoài VN30 chưa nằm trong spec này.
