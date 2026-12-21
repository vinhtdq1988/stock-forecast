# Feature Specification: Mở rộng toàn VN30, mô phỏng chiến lược và chuẩn bị phát hành (Phase 4)

**Feature Branch**: `004-vn30-scaleup-release` (chưa tạo)

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "Tạo mỗi phase của features thành 1 spec tương ứng"

**Tài liệu nguồn**: [requirements.md](../../docs/requirements.md) v0.8, [features.md](../../docs/features.md) v0.9, [constitution](../../.specify/memory/constitution.md) v1.0.0

**Phase trước**: [spec 003](../003-ml-ensemble-promotion/spec.md)

## Phạm vi

Phase 4 mở hệ thống ra 30 mã VN30, đo xem dự báo có dùng được để mua bán không, và đặt điều kiện trước khi cho người khác xem.

**Điều kiện bắt đầu:** Phase 3 đạt nghiệm thu (`requirements.md` mục 12.1).

| User Story | Tính năng trong `features.md` |
|---|---|
| 1 – Toàn VN30 | F10.04 (mở rộng, hiệu năng) |
| 2 – Mô phỏng chiến lược | F7.07 |
| 3 – Kiểm chứng khả năng mở rộng | F10.04 (kiểm chứng G-04) |
| 4 – Phương pháp thử nghiệm | F5.11 |
| 5 – Cổng phát hành | F8.06 |

Spec nêu yêu cầu ở mức người dùng. Tiêu chí chấp nhận chi tiết của từng tính năng nằm ở [features.md](../../docs/features.md) mục 3; plan và tasks phải dùng cả hai.

**Không thuộc spec này:** tự động đặt lệnh, quản trị danh mục, tư vấn cá nhân hóa, dữ liệu trong phiên (`requirements.md` mục 1.3). Spec này đặt **cổng** phát hành, không tự phát hành.

### Thuật ngữ

Thuật ngữ của [spec 001](../001-trend-forecast-poc/spec.md) giữ nguyên nghĩa. Thêm:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Mô phỏng chiến lược | Giả lập mua bán theo dự báo trên quá khứ, không đặt lệnh thật |
| Trượt giá | Chênh lệch giữa giá mong muốn và giá khớp |
| T+ | Số ngày phải chờ cổ phiếu về mới bán được |
| Drawdown tối đa | Mức sụt lớn nhất từ đỉnh của tài sản |
| Thành phần theo thời điểm | Danh sách mã trong rổ VN30 đúng như tại từng ngày trong quá khứ |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Theo dõi toàn bộ VN30 (Priority: P1)

Người dùng đổi danh sách mã trong cấu hình từ 5 lên 30, nạp lịch sử và nhận dự báo hằng ngày cho cả rổ.

**Why this priority**: Năm mã pilot lệch ngành và tương quan cao, nên không suy rộng được.

**Independent Test**: Đổi cấu hình trên một môi trường thử, nạp dữ liệu 30 mã, đo thời gian và bộ nhớ.

**Acceptance Scenarios**:

1. **Given** hệ thống đang chạy 5 mã, **When** đổi danh sách lên 30 trong cấu hình, **Then** không cần sửa chương trình.
2. **Given** 30 mã đủ dữ liệu, **When** chạy pipeline hằng ngày, **Then** có 60 dự báo (30 mã × 2 khung) trong dưới 10 phút.
3. **Given** một mã mới niêm yết chưa đủ lịch sử, **When** phân tích, **Then** mã đó được bỏ qua kèm lý do.
4. **Given** đã mở rộng, **When** xem hiệu quả, **Then** kết quả của 5 mã pilot vẫn tách riêng được.

---

### User Story 2 - Biết dự báo có sinh lời sau chi phí không (Priority: P2)

Người phân tích đặt quy tắc mua bán theo dự báo và nhận báo cáo lợi nhuận, rủi ro, so với chỉ mua và giữ.

**Why this priority**: Dự báo đúng hơn đoán mò chưa chắc đủ bù phí, thuế và trượt giá.

**Independent Test**: Chạy các kịch bản ngắn đã tính tay cho từng quy tắc thị trường.

**Acceptance Scenarios**:

1. **Given** tín hiệu mua tại phiên *t*, **When** mô phỏng, **Then** lệnh khớp ở giá mở cửa phiên *t+1*.
2. **Given** giá mở cửa đứng ở trần khi mua hoặc sàn khi bán, **When** mô phỏng, **Then** lệnh không khớp.
3. **Given** cổ phiếu chưa về, **When** có tín hiệu bán, **Then** chưa được bán.
4. **Given** đang giữ cổ phiếu qua ngày chia cổ tức, **When** mô phỏng, **Then** tiền hoặc số cổ phiếu được cộng đúng.
5. **Given** mô phỏng xong, **When** mở báo cáo, **Then** có lợi nhuận, rủi ro, chi phí, so sánh với mua và giữ, và các giả định đơn giản hóa.

---

### User Story 3 - Chứng minh hệ thống mở rộng được (Priority: P3)

Người phát triển thêm một nguồn dữ liệu mới và một phương pháp mới chỉ bằng module và cấu hình.

**Why this priority**: Đây là mục tiêu G-04, cần kiểm chứng trên hệ thống đã đầy đủ.

**Independent Test**: Xem thay đổi thực tế và xác nhận phần lõi không bị sửa.

**Acceptance Scenarios**:

1. **Given** một nguồn và một phương pháp mới, **When** khai báo trong cấu hình, **Then** chúng chạy được mà không file lõi nào đổi.
2. **Given** phần bổ sung đó, **When** chạy bộ kiểm tra chung, **Then** đạt mà không cần sửa bộ kiểm tra.

---

### User Story 4 - Thử phương pháp chủ quan một cách công bằng (Priority: P4)

Người phân tích thử Elliott Wave hoặc phương pháp chủ quan khác dưới dạng thử nghiệm.

**Why this priority**: Giá trị chưa được chứng minh; không bắt buộc để nghiệm thu.

**Independent Test**: Bật phương pháp thử nghiệm và chạy đánh giá như các phương pháp khác.

**Acceptance Scenarios**:

1. **Given** cấu hình mặc định, **When** chạy phân tích, **Then** phương pháp thử nghiệm bị tắt.
2. **Given** phương pháp đã đánh giá, **When** quyết định giữ hay bỏ, **Then** quyết định và lý do được ghi vào tài liệu.

---

### User Story 5 - Không phát hành khi chưa đủ điều kiện (Priority: P5)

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
- **Thiếu chỉ số VN30:** không so được với “giữ VN30”; ghi rõ, không thay bằng chỉ số khác.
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
- **FR-005**: Kết quả PHẢI xem được riêng cho 5 mã pilot và cho toàn rổ. Đánh giá trên 30 mã PHẢI được đăng ký là thí nghiệm mới. (FR-1110)

**Mô phỏng chiến lược (US2)**

- **FR-006**: Hệ thống PHẢI mô phỏng theo giá gốc: tín hiệu tại *t* khớp ở giá mở cửa *t+1*. Quy tắc mua bán và vốn nằm trong cấu hình. (FR-303, FR-704, F7.07)
- **FR-007**: Mô phỏng PHẢI tính phí, thuế bán, trượt giá, lô 100, biên độ, T+, và cổ tức khi đang giữ; mọi tham số cấu hình được. (FR-705, C-05)
- **FR-008**: Báo cáo PHẢI có lợi nhuận tổng và hằng năm, Sharpe, Sortino, drawdown tối đa, tỷ lệ thắng, hệ số lợi nhuận, số lệnh, vòng quay, thời gian giữ; so với mua và giữ từng mã và giữ VN30. (FR-704, FR-706)
- **FR-009**: Mô phỏng KHÔNG ĐƯỢC dùng cửa sổ khóa chưa mở, và kết quả phải tái lập được. (FR-702, FR-711)

**Mở rộng (US3)**

- **FR-010**: Thêm 1 nguồn dữ liệu và 1 phương pháp phân tích mới PHẢI chỉ cần module và cấu hình; có bằng chứng phần lõi không đổi. (G-04, FR-1002, F10.04)

**Phương pháp thử nghiệm (US4)**

- **FR-011**: Phương pháp chủ quan, nếu có, PHẢI được đánh dấu thử nghiệm, mặc định tắt, không nằm trong lõi, qua cùng kiểm tra và đánh giá, và có quyết định giữ hoặc bỏ. (FR-519, F5.11)

**Cổng phát hành (US5)**

- **FR-012**: Chế độ công khai mặc định tắt. Hệ thống PHẢI từ chối khởi động ở chế độ này khi danh sách kiểm tra chưa đủ xác nhận có tên người ký. (FR-807, C-07, F8.06)
- **FR-013**: Danh sách kiểm tra PHẢI gồm: (a) kết luận rà soát pháp lý; (b) nguồn dữ liệu cho phép phân phối lại kết quả; (c) xác thực, phân quyền nhiều người dùng, giới hạn truy cập; (d) tuyên bố miễn trừ và điều khoản song ngữ đã duyệt; (e) dự báo thật đủ dài, hiệu quả chỉ trình bày từ dự báo thật. (FR-807, NFR-11, R-14)
- **FR-014**: Người ngoài KHÔNG ĐƯỢC duyệt, khôi phục, promotion hay xem cấu hình và bí mật. (NFR-07, FR-1005)

### Key Entities

- **Thành phần rổ theo thời điểm**: mã, ngày vào, ngày ra.
- **Lần mô phỏng**: quy tắc, vốn, chi phí, khoảng ngày, chỉ số kết quả.
- **Lệnh mô phỏng**: mã, chiều, ngày, giá khớp, số lượng, chi phí, lý do không khớp.
- **Mục kiểm tra phát hành**: điều kiện, bằng chứng, người xác nhận, ngày.
- **Người dùng bên ngoài**: tài khoản, quyền.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Toàn VN30 chạy ổn định 20 phiên liên tiếp, mỗi phiên dưới 10 phút và dưới 4 GB RAM. (12.1 Phase 4 a)
- **SC-002**: Thêm một nguồn và một phương pháp mới với 0 file lõi bị sửa. (12.1 Phase 4 b)
- **SC-003**: Mô phỏng cho kết quả kèm chi phí; 100% quy tắc thị trường khớp kịch bản tính tay; chạy lại cho kết quả giống hệt. (12.1 Phase 4 c)
- **SC-004**: 100% lần thử bật chế độ công khai khi thiếu điều kiện đều bị từ chối.

Lợi nhuận mô phỏng không phải điều kiện nghiệm thu. Phát hành ra ngoài là cổng riêng, không thuộc nghiệm thu Phase 4.

## Assumptions

- Phase 3 đạt nghiệm thu.
- 20 phiên ở SC-001 là giá trị đề xuất; `requirements.md` chỉ ghi “chạy ổn định”.
- Chỉ số VN30 lấy từ nguồn thứ hai của Phase 2, vì file CafeF không có. Nếu nguồn đó cũng không có thì phần so với “giữ VN30” bỏ trống.
- Thời gian nạp lịch sử lần đầu cho 25 mã mới không tính vào ngưỡng hiệu năng.
- T+ hiện lấy 2,5 ngày theo `features.md` F7.07; phải kiểm tra lại quy định khi làm.
- Phát hành gần như chắc chắn cần đổi sang nguồn dữ liệu có giấy phép. Việc chọn và mua nguồn là quyết định riêng của chủ dự án, vì trái với ràng buộc miễn phí của PoC (C-04).
- Mở rộng ra rổ ngoài VN30 chưa nằm trong spec này.
