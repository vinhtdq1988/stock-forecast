# Feature Specification: Học máy, tổng hợp nâng cao và promotion mô hình (Phase 3)

**Feature Branch**: `003-ml-ensemble-promotion` (chưa tạo)

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "Tạo mỗi phase của features thành 1 spec tương ứng"

**Tài liệu nguồn**: [requirements.md](../../docs/requirements.md) v0.8, [features.md](../../docs/features.md) v0.9, [constitution](../../.specify/memory/constitution.md) v1.0.0

**Phase trước**: [spec 002](../002-daily-evaluation-dashboard/spec.md)

## Phạm vi

Phase 3 thử các cách dự báo phức tạp hơn, và chỉ đưa vào dùng khi có bằng chứng trên dữ liệu thật.

**Điều kiện bắt đầu:** Phase 2 đạt nghiệm thu (`requirements.md` mục 12.1).

| User Story | Tính năng trong `features.md` |
|---|---|
| 1 – Thử mô hình mới an toàn | F11.04 |
| 2 – Phương pháp học máy | F5.08, F11.03 (mô hình học máy) |
| 3 – Tổng hợp nâng cao | F6.06, F6.07 |
| 4 – Dữ liệu và bối cảnh mới | F1.07, F5.09, F5.10 |
| 5 – Dashboard đầy đủ | F8.05 (đầy đủ) |
| 6 – Phát hiện suy giảm và thông báo | F8.04, F9.01 (bước `notify`), F10.03, F11.02 (cảnh báo tuần tự) |

Spec nêu yêu cầu ở mức người dùng. Tiêu chí chấp nhận chi tiết của từng tính năng nằm ở [features.md](../../docs/features.md) mục 3; plan và tasks phải dùng cả hai.

**Không thuộc spec này:** mô phỏng mua bán, toàn VN30, phương pháp chủ quan, phát hành cho người khác (Phase 4). Mô hình học sâu cũng ngoài phạm vi.

### Thuật ngữ

Thuật ngữ của [spec 001](../001-trend-forecast-poc/spec.md) và [spec 002](../002-daily-evaluation-dashboard/spec.md) giữ nguyên nghĩa. Thêm:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Champion | Model spec đang dùng cho đầu ra chính |
| Challenger | Model spec ứng viên, chạy song song để so |
| Shadow | Chạy trên dữ liệu thật nhưng không hiện ở báo cáo chính |
| Promotion | Đưa challenger lên làm champion |
| Meta-model | Mô hình học cách kết hợp tín hiệu của các phương pháp |
| Chế độ thị trường | Trạng thái chung: xu hướng tăng, xu hướng giảm, đi ngang, biến động mạnh |
| Rò rỉ dữ liệu | Mô hình vô tình được học từ thông tin tương lai |
| Kiểm định tuần tự | Cách phát hiện suy giảm được phép xem mỗi ngày mà không tăng báo động giả |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Thử mô hình mới mà không ảnh hưởng đầu ra chính (Priority: P1)

Người phân tích đăng ký một thí nghiệm, cho model spec mới chạy shadow, rồi chỉ đưa lên khi đủ bằng chứng và đã duyệt.

**Why this priority**: Đây là cổng bắt buộc cho mọi cải tiến còn lại của Phase 3.

**Independent Test**: Chạy một challenger giả, gồm cả trường hợp nó bị lỗi, rồi thử promotion khi thiếu và khi đủ điều kiện.

**Acceptance Scenarios**:

1. **Given** một challenger bị lỗi, **When** pipeline chạy, **Then** champion vẫn có dự báo và báo cáo chính không đổi.
2. **Given** challenger chưa gắn thí nghiệm đã đăng ký, **When** bật nó, **Then** hệ thống từ chối.
3. **Given** so sánh champion với challenger, **When** tính kết quả, **Then** chỉ dùng các ngày sau lúc đăng ký thí nghiệm.
4. **Given** thiếu một điều kiện promotion, **When** yêu cầu promotion, **Then** bị từ chối kèm lý do.
5. **Given** đủ điều kiện và người duyệt xác nhận, **When** promotion, **Then** challenger thành champion từ phiên kế tiếp và quyết định được ghi vào thí nghiệm.

---

### User Story 2 - Có một phương pháp học máy đáng tin (Priority: P2)

Người phân tích huấn luyện mô hình phân loại xu thế đi tuần tự theo thời gian; nó cho tín hiệu như mọi phương pháp khác.

**Why this priority**: Phần mở rộng phương pháp có giá trị tiềm năng lớn nhất, và cũng dễ cho kết quả đẹp giả nhất.

**Independent Test**: Huấn luyện trên dữ liệu mẫu hai lần, kiểm tra tái lập được và không rò rỉ dữ liệu.

**Acceptance Scenarios**:

1. **Given** một mốc huấn luyện, **When** chọn mẫu học, **Then** không mẫu nào có kết quả chưa biết tại mốc đó.
2. **Given** cùng dữ liệu, cấu hình và seed, **When** huấn luyện hai lần, **Then** được cùng một mô hình.
3. **Given** một ngày phân tích, **When** mô hình cho tín hiệu, **Then** có xác suất ba lớp đã hiệu chỉnh và các yếu tố đóng góp nhiều nhất.
4. **Given** mô hình được huấn luyện lại, **When** đạt rào chắn, **Then** bản mới chờ duyệt như trọng số ở Phase 2.

---

### User Story 3 - Kết hợp tín hiệu thông minh hơn (Priority: P3)

Người phân tích so hai cách tổng hợp mới (meta-model, trọng số theo chế độ thị trường) với cách bỏ phiếu hiện có.

**Why this priority**: Chỉ có ý nghĩa khi đã có nhiều phương pháp đủ tốt.

**Independent Test**: Chạy backtest ba cách tổng hợp trên cùng giai đoạn và so báo cáo.

**Acceptance Scenarios**:

1. **Given** một cách tổng hợp mới không tốt hơn có ý nghĩa, **When** xét đưa vào dùng, **Then** cách hiện tại vẫn là mặc định.
2. **Given** một chế độ thị trường có quá ít mẫu, **When** chọn trọng số, **Then** dùng trọng số chung.
3. **Given** một ngày phân tích, **When** dự báo theo chế độ thị trường, **Then** chế độ được ghi trong dự báo và giải thích.

---

### User Story 4 - Xét bối cảnh thị trường và dữ liệu cơ bản (Priority: P4)

Hệ thống lấy thêm giao dịch khối ngoại, tự doanh, chỉ tiêu doanh nghiệp theo quý, và dùng làm bối cảnh.

**Why this priority**: Phụ thuộc nguồn miễn phí có dữ liệu hay không, nên không để chặn phần khác.

**Independent Test**: Dùng dữ liệu mẫu có ngày công bố, và giả lập nguồn không có dữ liệu.

**Acceptance Scenarios**:

1. **Given** số liệu quý công bố sau ngày phân tích, **When** phân tích ngày đó, **Then** số liệu chưa được dùng.
2. **Given** nguồn không có dữ liệu bổ sung, **When** chạy pipeline, **Then** phương pháp liên quan tự tắt kèm cảnh báo, không gây lỗi.
3. **Given** dữ liệu cơ bản, **When** phân tích, **Then** không có tín hiệu cơ bản cho khung h5.

---

### User Story 5 - Xem lại toàn bộ lịch sử trên dashboard (Priority: P5)

Người dùng xem lịch sử dự báo so với thực tế, so champion với challenger, diễn biến trọng số, báo cáo tuần, tháng và kết quả backtest.

**Why this priority**: Dashboard tối thiểu đã đủ dùng hằng ngày; phần này phục vụ xem lại và quyết định.

**Independent Test**: Với dữ liệu mẫu nhiều tháng, mở từng trang ở cả hai ngôn ngữ.

**Acceptance Scenarios**:

1. **Given** đã có lịch sử dự báo, **When** chọn mã và khoảng ngày, **Then** thấy dự báo cạnh kết quả thực.
2. **Given** có challenger đang chạy, **When** mở trang so sánh, **Then** thấy chênh lệch kèm khoảng tin cậy và số phiên shadow.

---

### User Story 6 - Phát hiện mô hình suy giảm (Priority: P6)

Hệ thống cảnh báo khi hiệu quả thực tế kém dần so với baseline. Người dùng có thể bật thông báo đẩy qua Telegram hoặc email.

**Why this priority**: Cần đủ dữ liệu thật tích lũy mới phát hiện được.

**Independent Test**: Chạy trên chuỗi mô phỏng có và không có suy giảm; giả lập kênh gửi.

**Acceptance Scenarios**:

1. **Given** chuỗi có suy giảm cài sẵn, **When** giám sát, **Then** có cảnh báo.
2. **Given** chuỗi không suy giảm, **When** giám sát dài ngày, **Then** tần suất báo động giả không vượt mức cấu hình.
3. **Given** thông báo đẩy đang tắt (mặc định), **When** có cảnh báo, **Then** không gửi gì.
4. **Given** thông báo đẩy đang bật, **When** pipeline chạy lại cùng ngày, **Then** không gửi trùng; lỗi gửi không làm pipeline thất bại.

### Edge Cases

- **Với h20, 60 phiên shadow chỉ khoảng 3 mẫu độc lập mỗi mã:** bước shadow chỉ xác nhận “không hỏng”; quyết định dựa chủ yếu vào backtest, và báo cáo phải ghi rõ.
- **Đã đủ 3 challenger:** không nhận thêm cho tới khi đóng một cái.
- **Số biến thể đã thử tăng cao:** ngưỡng ý nghĩa khắt khe hơn tương ứng.
- **Độ rộng thị trường:** không tính từ 5 mã pilot; thiếu nguồn toàn sàn thì bỏ thành phần này.
- **Huấn luyện không hội tụ hoặc thiếu mẫu:** giữ mô hình cũ, cảnh báo, không làm hỏng pipeline.
- **Ít dữ liệu cơ bản cho một mã:** bỏ qua phương pháp đó cho mã này, mã khác vẫn chạy.
- **Đang safe mode:** không promotion và không tự áp dụng trạng thái mới.

## Requirements *(mandatory)*

Mã trong ngoặc là yêu cầu gốc trong `requirements.md` và tính năng trong `features.md`. Mã `FR-0xx` là của riêng spec này.

### Functional Requirements

**Champion–challenger (US1)**

- **FR-001**: Hệ thống PHẢI chạy tối đa 3 challenger (cấu hình được) trên cùng dữ liệu với champion. Dự báo challenger được lưu riêng, không vào báo cáo chính hay thông báo. (FR-1109, F11.04)
- **FR-002**: Mỗi challenger PHẢI gắn với một thí nghiệm đăng ký trước. So sánh chỉ dùng ngày sau lúc đăng ký. (FR-1110)
- **FR-003**: Promotion PHẢI đạt đủ: (a) tốt hơn có ý nghĩa trên backtest vùng phát triển, đã tính số biến thể; (b) shadow ít nhất 60 phiên và không kém hơn champion; (c) không có cảnh báo nghiêm trọng đang mở; (d) người duyệt xác nhận. (FR-1109)
- **FR-004**: Hệ thống KHÔNG ĐƯỢC tự promotion. Champion mới áp dụng từ phiên kế tiếp; dự báo cũ không đổi. (nguyên tắc V)

**Học máy (US2)**

- **FR-005**: Hệ thống PHẢI có phương pháp phân loại xu thế bằng mô hình nhẹ, huấn luyện tuần tự theo thời gian, loại mẫu chưa biết kết quả và không dùng cửa sổ khóa chưa mở. (FR-516, FR-702, F5.08)
- **FR-006**: Xác suất của mô hình PHẢI được hiệu chỉnh trên giai đoạn sau giai đoạn huấn luyện. (FR-516)
- **FR-007**: Mỗi mô hình PHẢI được lưu có phiên bản, kèm dữ liệu, tham số, seed và chỉ số; huấn luyện lại phải tái lập được. (FR-1108, NFR-04)
- **FR-008**: Huấn luyện lại khi vận hành PHẢI dùng cùng lịch, rào chắn, duyệt và khôi phục như ở spec 002. (FR-1107, F11.03)
- **FR-009**: Phương pháp học máy chỉ nhận dữ liệu đến ngày phân tích và đạt mọi kiểm tra chung của phương pháp phân tích. (FR-503)

**Tổng hợp nâng cao (US3)**

- **FR-010**: Hệ thống PHẢI hỗ trợ meta-model kết hợp tín hiệu, huấn luyện và kiểm soát rò rỉ như FR-005. (FR-605, F6.06)
- **FR-011**: Hệ thống PHẢI nhận diện chế độ thị trường chỉ từ dữ liệu đã biết, và đổi trọng số theo chế độ. Chế độ thiếu mẫu dùng trọng số chung. (FR-606, F6.07)
- **FR-012**: Cách tổng hợp mới chỉ thành mặc định qua cổng promotion ở FR-003.

**Dữ liệu và bối cảnh (US4)**

- **FR-013**: Hệ thống NÊN lấy giao dịch khối ngoại, tự doanh, thỏa thuận và chỉ tiêu cơ bản theo quý khi nguồn miễn phí có. Số liệu cơ bản PHẢI có ngày công bố và chỉ được dùng từ ngày đó. (FR-106, FR-107, nguyên tắc I, F1.07)
- **FR-014**: Hệ thống NÊN có phương pháp bối cảnh thị trường: xu hướng chỉ số, độ rộng từ dữ liệu toàn sàn, dòng tiền khối ngoại. (FR-517, F5.09)
- **FR-015**: Hệ thống NÊN có phương pháp cơ bản (định giá so với lịch sử, tăng trưởng lợi nhuận, hiệu quả vốn), chỉ cho h20 hoặc làm bộ lọc. (FR-518, F5.10)
- **FR-016**: Thiếu dữ liệu bổ sung KHÔNG ĐƯỢC làm lỗi pipeline.

**Dashboard (US5)**

- **FR-017**: Dashboard PHẢI thêm: lịch sử dự báo so với thực tế, so champion–challenger, diễn biến trọng số, báo cáo tuần và tháng, kết quả backtest. Vẫn chỉ đọc, song ngữ, có tuyên bố miễn trừ. (FR-805, F8.05)

**Suy giảm và thông báo (US6)**

- **FR-018**: Hệ thống PHẢI cảnh báo suy giảm bằng kiểm định tuần tự trên chênh lệch sai số so với baseline tốt nhất, với tần suất báo động giả cấu hình được (mặc định trung bình 500 phiên một lần). (FR-1105, F11.02)
- **FR-019**: Thông báo đẩy là tùy chọn, mặc định tắt, chỉ gửi từ mức nghiêm trọng cấu hình trở lên, không gửi trùng, không lộ token, và kèm tuyên bố miễn trừ. (FR-804, FR-806, FR-1005, F8.04)
- **FR-020**: Hệ thống PHẢI đo được tỷ lệ chạy thành công theo phiên, gồm cả lần thành công sau khi thử lại, để đối chiếu G-01. (FR-1004, F10.03, review M7)

### Key Entities

- **Vai trò của dự báo**: champion hoặc challenger, kèm model spec và thí nghiệm.
- **Quyết định promotion**: kết quả từng điều kiện, người duyệt, thời điểm, phiên hiệu lực.
- **Mô hình học máy**: phiên bản, khung, khoảng dữ liệu học, tham số, chỉ số, trạng thái duyệt.
- **Chế độ thị trường**: ngày, loại, chỉ báo dùng để nhận diện.
- **Dòng tiền ngày**: mua bán ròng của khối ngoại, tự doanh theo mã và phiên.
- **Chỉ tiêu cơ bản**: mã, kỳ, ngày công bố, giá trị.
- **Thông báo đã gửi**: loại, phạm vi, ngày, kênh, kết quả.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Có ít nhất 1 mô hình học máy đã hiệu chỉnh và lưu phiên bản; 0 mẫu rò rỉ trong kiểm tra. (12.1 Phase 3 a)
- **SC-002**: Đã tích lũy ít nhất 60 phiên dự báo thật tính từ Phase 2, được chấm đúng. Kết quả lệch khỏi dải kỳ vọng phải được nêu và giải thích; con số này không dùng để kết luận có lợi thế. (12.1 Phase 3 b)
- **SC-003**: Dashboard đầy đủ hoạt động, gồm lịch sử và so sánh champion–challenger; thông báo đẩy hoạt động nếu được bật. (12.1 Phase 3 c)
- **SC-004**: Trong 30 ngày liên tục, ít nhất 99% phiên chạy thành công và mọi sự cố đều có cảnh báo. (12.1 Phase 3 d, G-01)
- **SC-005**: Ít nhất 1 challenger đã chạy shadow và cảnh báo suy giảm hoạt động. (12.1 Phase 3 e)
- **SC-006**: Pipeline hằng ngày cho 5 mã với 3 challenger dưới 5 phút, trong 4 GB RAM, không cần GPU. (NFR-01, NFR-02)

Không có challenger nào được promotion vẫn là kết quả hợp lệ.

## Assumptions

- Phase 2 đạt nghiệm thu, gồm nguồn thứ hai, đặc trưng thống kê và kiểm định ý nghĩa mà Phase 3 dựa vào.
- Dữ liệu khối ngoại và cơ bản từ nguồn miễn phí **có thể không có hoặc không có ngày công bố**. Khi đó US4 được bỏ qua và ghi rõ, không chặn nghiệm thu.
- SC-004 cần 99% trong khoảng 21 phiên, nên thực tế không được lỗi phiên nào (review M7).
- Người duyệt promotion là chủ hệ thống.
- Kết quả vẫn chỉ dùng cá nhân.
