# Feature Specification: PoC dự báo xu thế cho 5 mã cổ phiếu (Phase 1)

**Feature Branch**: `001-trend-forecast-poc` (chưa tạo)

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "Triển khai requirements và features"

**Tài liệu nguồn**: [requirements.md](../../docs/requirements.md) v0.8, [features.md](../../docs/features.md) v0.9, [review.md](../../docs/review.md), [constitution](../../.specify/memory/constitution.md) v1.0.0

## Phạm vi

Hai tài liệu nguồn mô tả cả hệ thống qua 4 phase. Spec này chỉ gồm **Phase 1**: từ dữ liệu giá miễn phí của 5 mã (MBB, SSI, STB, VCB, VNM) đến dự báo xu thế, báo cáo kiểm thử trên quá khứ, và tự động lưu dự báo thật sau mỗi phiên. Lý do: `requirements.md` mục 11 chỉ cho sang phase sau khi phase trước đạt nghiệm thu.

**Không thuộc spec này:**

- Nguồn dữ liệu thứ hai: đối chiếu chéo, nguồn dự phòng và nguồn API (chốt ngày 2026-12-19, xem mục Clarifications).
- Phase 2: dashboard, báo cáo hằng ngày, triển khai lên VPS, chấm điểm dự báo thực tế, tự học trọng số, giải thích bằng câu văn tự nhiên.
- Phase 3: học máy, dữ liệu cơ bản, dòng tiền khối ngoại, thông báo đẩy.
- Phase 4: mô phỏng mua bán, mở rộng ra toàn VN30, phát hành cho người khác.

**Thuật ngữ dùng trong spec:**

| Thuật ngữ | Ý nghĩa |
|---|---|
| Phiên | Một ngày giao dịch |
| h5, h20 | Khung dự báo 5 phiên và 20 phiên tới |
| Tín hiệu (Signal) | Ý kiến của một phương pháp phân tích về một mã, tại một ngày, cho một khung |
| Dự báo (Forecast) | Kết quả tổng hợp các tín hiệu: tăng, đi ngang hoặc giảm |
| Dự báo thật | Dự báo được lưu trước khi biết kết quả: tạo trước giờ mở cửa phiên kế tiếp và chỉ dùng dữ liệu đến ngày dự báo |
| Nhãn | Xu thế thực tế đã xảy ra, dùng để chấm dự báo |
| Backtest | Chạy lại dự báo trên quá khứ, mỗi ngày chỉ dùng thông tin đã có tại ngày đó |
| Baseline | Cách dự báo đơn giản dùng làm mốc so sánh |
| Cửa sổ kiểm tra | Một đoạn 6 tháng dùng để chấm dự báo; nhiều cửa sổ nối tiếp nhau theo thời gian |
| Holdout | Các cửa sổ kiểm tra cuối, được khóa lại, chỉ mở khi cần xác nhận kết quả |
| Tỷ lệ nền | Tỷ lệ xuất hiện tự nhiên của một nhãn, tức là mức đúng khi đoán mò nhãn đó |
| Độ chính xác cân bằng | Trung bình tỷ lệ nhận ra đúng của ba lớp tăng, đi ngang, giảm. Đoán mò đạt khoảng 33% |
| Brier | Sai số của dự báo xác suất, càng thấp càng tốt |
| Độ phủ (coverage) | Tỷ lệ dự báo có nêu hướng tăng hoặc giảm |

## Clarifications

### Session 2026-12-19

- Q: Nguồn dữ liệu thứ hai là gì? → A: Chưa cần nguồn đối chiếu ở giai đoạn này. Chỉ dùng file CafeF.
- Q: “Đúng hướng” được tính thế nào? → A: Đúng khi nhãn thực tế trùng với hướng dự báo, tức là giá phải vượt ngưỡng.
- Q: Dùng holdout thế nào? → A: Chia thời gian thành nhiều khoảng nhỏ để có nhiều lần so sánh, kể cả khi test lặp lại nhiều lần.
- Q: Báo cáo backtest dùng chỉ số nào để kết luận mô hình “tốt hơn” hay “không tốt hơn” baseline? → A: Dùng cả hai: độ chính xác cân bằng, và tỷ lệ đúng hướng so với tỷ lệ nền. Chỉ kết luận “tốt hơn” khi đạt cả hai.
- Q: Khi Phase 1 kết thúc, mỗi loại kết luận của backtest dẫn đến quyết định gì về Phase 2? → A: Phân nhánh theo h5. “Tốt hơn”: làm Phase 2 đầy đủ. “Chưa đủ dữ liệu”: chỉ làm trước phần thu thập và chấm dự báo hằng ngày. “Không tốt hơn”: dừng để sửa phương pháp phân tích rồi đánh giá lại.
- Q: Khi file giá gốc thiếu một phiên hoặc có dòng giá không hợp lệ, hệ thống xử lý ngày đó thế nào? → A: Phiên chỉ thiếu ở file gốc thì quy đổi ngược từ giá điều chỉnh và đánh dấu. Thiếu cả hai file thì để trống. Dòng không hợp lệ được giữ nguyên kèm cảnh báo. Luôn đếm phiên theo lịch giao dịch.
- Q: Trong Phase 1, có bắt đầu tích lũy dự báo thật hằng ngày không, và dự báo nào được coi là “dự báo thật”? → A: Có, chạy tự động: máy tự tải file và chạy theo lịch. Dự báo là “thật” khi được tạo trước giờ mở cửa phiên kế tiếp và chỉ dùng dữ liệu đến ngày dự báo. Nếu chạy nhiều lần, chỉ bản hợp lệ đầu tiên được chấm.
- Q: Khi chấm backtest, các dự báo “không chắc chắn” có được tính vào hai chỉ số chính không? → A: Có, tính tất cả. Mỗi dự báo vẫn giữ xu thế có điểm cao nhất và được chấm bình thường. Dấu “không chắc chắn” chỉ dùng để xem thêm kết quả tách riêng.
- Q: Khi chưa có đủ thông tin sự kiện doanh nghiệp thì xử lý thế nào? → A: Không chặn. Ngày chưa nhập dùng hệ số suy ra từ giá điều chỉnh của CafeF và được đánh dấu “chưa xác minh”. Nhập tay là tùy chọn và được ưu tiên.
- Q: Có cần hỏi CafeF trước khi tải tự động không? → A: Không. Mặc định tự động kiểm tra và tải dữ liệu hằng ngày.
- Q: Lịch nghỉ năm 2027 lấy từ đâu? → A: Theo lịch nghỉ lễ của Nhà nước. HOSE không có lịch đặc biệt.
- Q: Khi dự báo bị đánh dấu “không chắc chắn”, độ tin cậy “thấp” được tính thế nào? → A: Chặn trên: lấy số nhỏ hơn giữa điểm của lớp cao nhất và ngưỡng điểm tối thiểu (`p_min`, mặc định 0,40). Xu thế và điểm từng lớp giữ nguyên.
- Q: Khi kiểm tra số tín hiệu tối thiểu, phương pháp chạy được nhưng không có ý kiến có được đếm không? → A: Không. Chỉ đếm tín hiệu có ý kiến, tức là có ảnh hưởng tới kết quả tổng hợp.

## User Scenarios & Testing *(mandatory)*

Người dùng chính là chủ hệ thống, cũng là người phân tích. Mọi thao tác thực hiện qua dòng lệnh.

### User Story 1 - Có dữ liệu giá đầy đủ cho 5 mã (Priority: P1)

Người phân tích tải file giá miễn phí của CafeF và nạp toàn bộ lịch sử của 5 mã. Dữ liệu mới được máy tự tải sau mỗi phiên; người dùng cũng có thể nạp tay một file mới hơn. File gốc được giữ nguyên bản để luôn xử lý lại được.

**Why this priority**: Mọi bước sau đều cần dữ liệu này. Riêng phần này đã cho một kho dữ liệu giá tra cứu được.

**Independent Test**: Nạp dữ liệu cho 5 mã vào kho trống, rồi xem bảng tóm tắt số phiên, ngày đầu, ngày cuối và nguồn của từng mã.

**Acceptance Scenarios**:

1. **Given** kho dữ liệu trống, **When** nạp toàn bộ lịch sử 5 mã, **Then** mỗi mã có ít nhất 8 năm dữ liệu và có tóm tắt số dòng mới, ngày đầu, ngày cuối, nguồn.
2. **Given** dữ liệu đã nạp, **When** chạy lại đúng lệnh đó, **Then** không có dòng nào bị tạo trùng.
3. **Given** đã nạp một file, **When** nạp file CafeF mới hơn, **Then** chỉ các phiên mới được thêm, và từng dòng ghi đúng file nguồn.
4. **Given** một mã bị lỗi, **When** nạp cả 5 mã, **Then** 4 mã còn lại vẫn được lưu, và kết quả báo “thành công một phần” kèm lý do của mã lỗi.
5. **Given** file mới có giá khác ở một ngày đã lưu, **When** nạp file đó, **Then** hệ thống lưu giá mới, giữ giá cũ trong lịch sử thay đổi và cảnh báo.
6. **Given** kho dữ liệu đã xử lý bị xóa, **When** xử lý lại từ dữ liệu thô, **Then** dữ liệu dựng lại giống hệt trước đó.
7. **Given** đến giờ chạy nhưng CafeF chưa có dữ liệu của phiên hôm nay, **When** chạy tự động, **Then** hệ thống thử lại sau một khoảng thời gian và lấy được dữ liệu khi nguồn đã có.

---

### User Story 2 - Biết dữ liệu có đáng tin không (Priority: P1)

Người phân tích kiểm tra chất lượng dữ liệu và điều chỉnh giá theo sự kiện doanh nghiệp (cổ tức, chia tách, phát hành thêm).

**Why this priority**: Giá sai hoặc thiếu một sự kiện không làm chương trình báo lỗi, nhưng làm sai mọi dự báo sau đó.

**Independent Test**: Đưa vào dữ liệu có lỗi cố ý và các sự kiện đã tính tay, rồi so kết quả với đáp án.

**Acceptance Scenarios**:

1. **Given** dữ liệu có giá đóng cửa cao hơn giá cao nhất, **When** kiểm tra chất lượng, **Then** báo cáo nêu đúng mã, ngày, quy tắc vi phạm và mức nghiêm trọng.
2. **Given** giá giảm 20% vào ngày chia cổ tức bằng cổ phiếu đã khai báo, **When** kiểm tra chất lượng, **Then** ngày đó không bị coi là bất thường.
3. **Given** giá nhảy quá biên độ mà không có sự kiện nào, **When** kiểm tra chất lượng, **Then** hệ thống cảnh báo có thể thiếu sự kiện.
4. **Given** ít nhất 3 sự kiện thật của các mã pilot, trong đó có ít nhất 1 cổ tức bằng cổ phiếu hoặc phát hành thêm, **When** điều chỉnh giá, **Then** kết quả lệch không quá 0,1% so với tính tay.
5. **Given** giá tự điều chỉnh và giá điều chỉnh của CafeF, **When** so sánh, **Then** báo cáo tách riêng “thiếu ngày” với “lệch giá”, và nêu ngày đang dùng sự kiện suy ra.
6. **Given** một phiên thiếu ở file giá gốc nhưng có ở file điều chỉnh, **When** xử lý dữ liệu, **Then** giá gốc của phiên đó được quy đổi ngược, được đánh dấu “quy đổi” và có trong báo cáo chất lượng.
7. **Given** một phiên thiếu ở cả hai file, **When** tính nhãn cho ngày có phiên đích là phiên đó, **Then** ngày này không có nhãn và không được đưa vào đánh giá.
8. **Given** một mã chưa đủ lịch sử hoặc đang tạm ngừng giao dịch, **When** phân tích, **Then** mã đó được bỏ qua kèm lý do, các mã khác vẫn chạy.
9. **Given** chưa nhập sự kiện doanh nghiệp nào, **When** điều chỉnh giá rồi phân tích hoặc backtest, **Then** mọi bước vẫn chạy xong, các ngày có sự kiện dùng hệ số suy ra từ CafeF, và báo cáo liệt kê chúng là “chưa xác minh”.

---

### User Story 3 - Nhận dự báo xu thế kèm lý do (Priority: P2)

Người phân tích chọn một ngày và nhận dự báo h5, h20 cho từng mã. Mỗi dự báo cho biết xu thế, mức tin cậy, các vùng giá quan trọng, và từng phương pháp đã góp phần thế nào.

**Why this priority**: Đây là kết quả chính của hệ thống, nhưng chỉ có nghĩa khi dữ liệu đã đáng tin.

**Independent Test**: Chạy phân tích cho một ngày trên dữ liệu mẫu và xem được 10 dự báo (5 mã × 2 khung) kèm lý do.

**Acceptance Scenarios**:

1. **Given** dữ liệu đã đạt chất lượng, **When** phân tích một ngày, **Then** mỗi mã có một dự báo h5 và một dự báo h20, mỗi dự báo liệt kê đóng góp của từng phương pháp.
2. **Given** các phương pháp mâu thuẫn mạnh, **When** tổng hợp, **Then** dự báo được đánh dấu “không chắc chắn” với độ tin cậy không quá `p_min` (mặc định 0,40), và vẫn giữ xu thế có điểm cao nhất.
3. **Given** một phương pháp bị lỗi khi chạy, **When** phân tích, **Then** các phương pháp khác vẫn cho tín hiệu và lỗi được ghi lại.
4. **Given** một dự báo đã lưu, **When** đổi cấu hình và chạy lại, **Then** dự báo mới được lưu thêm, dự báo cũ giữ nguyên.
5. **Given** dữ liệu sau ngày phân tích bị thay đổi, hoặc có thêm sự kiện doanh nghiệp sau ngày đó, **When** phân tích lại ngày đó, **Then** tín hiệu, dự báo và vùng giá không đổi.
6. **Given** một phiên vừa kết thúc, **When** lịch chạy tự động hoàn tất trước giờ mở cửa phiên kế tiếp, **Then** 10 dự báo được lưu và được đánh dấu là dự báo thật mà người dùng không phải thao tác.
7. **Given** một ngày đã có dự báo thật, **When** chạy lại ngày đó, **Then** bản mới được lưu nhưng bản đầu tiên vẫn là bản dùng để chấm.
8. **Given** một ngày trong quá khứ, **When** chạy phân tích cho ngày đó sau khi phiên kế tiếp đã mở cửa, **Then** dự báo được lưu nhưng không được coi là dự báo thật.

---

### User Story 4 - Biết dự báo có tốt hơn đoán mò không (Priority: P2)

Người phân tích chạy backtest nhiều năm và nhận báo cáo so sánh với các baseline. Báo cáo phải trung thực, kể cả khi kết luận là “không tìm thấy lợi thế dự báo”.

**Why this priority**: Đây là căn cứ để quyết định có đầu tư tiếp vào Phase 2 hay không, theo quy tắc ở cuối mục Success Criteria.

**Independent Test**: Chạy cùng một backtest hai lần, so hai kết quả, và kiểm tra báo cáo có đủ bảng so sánh cùng khối cảnh báo.

**Acceptance Scenarios**:

1. **Given** một cấu hình và seed cố định, **When** chạy backtest hai lần, **Then** hai kết quả giống hệt nhau.
2. **Given** không yêu cầu mở holdout, **When** chạy backtest nhiều lần, **Then** chỉ các cửa sổ không khóa được dùng.
3. **Given** có yêu cầu mở holdout, **When** chạy backtest, **Then** chỉ cửa sổ khóa sớm nhất chưa dùng được mở, lần mở được ghi lại, và báo cáo nêu số cửa sổ khóa còn lại.
4. **Given** backtest hoàn tất, **When** mở báo cáo, **Then** có kết quả theo từng cửa sổ, từng mã và gộp, chênh lệch so với từng baseline, khoảng tin cậy và số mẫu hiệu dụng.
5. **Given** một thí nghiệm đã có kết quả, **When** sửa giả thuyết hoặc tiêu chí thành công, **Then** hệ thống từ chối.
6. **Given** backtest không gắn thí nghiệm nào, **When** chạy, **Then** nó tự được ghi vào thí nghiệm “thăm dò” và được đếm vào số biến thể đã thử.

---

### User Story 5 - Thêm nguồn hoặc phương pháp mới dễ dàng (Priority: P3)

Người phát triển thêm một nguồn dữ liệu hoặc một phương pháp phân tích bằng một module và một đoạn cấu hình, không sửa phần lõi.

**Why this priority**: Nguồn miễn phí có thể biến mất bất cứ lúc nào. Tuy vậy, hệ thống vẫn có giá trị khi chưa thêm gì.

**Independent Test**: Thêm một phương pháp phân tích giả, khai báo trong cấu hình và thấy nó tham gia vào dự báo.

**Acceptance Scenarios**:

1. **Given** một phương pháp mới được khai báo trong cấu hình, **When** chạy phân tích, **Then** nó cho tín hiệu mà không có file lõi nào bị sửa.
2. **Given** phương pháp mới cố tình dùng dữ liệu tương lai, **When** chạy bộ kiểm tra chung, **Then** lỗi bị phát hiện mà không cần viết thêm kiểm tra riêng.
3. **Given** cấu hình sai (thiếu mục, sai kiểu, tên không tồn tại), **When** khởi động, **Then** hệ thống dừng ngay và nêu rõ mục sai cùng lý do.

### Edge Cases

- **Nguồn thiếu một số ngày:** báo cáo ngày thiếu và xử lý theo FR-016, không tự điền giá đoán.
- **Dòng có bốn mức giá không hợp lệ:** giữ nguyên giá trị của nguồn, cảnh báo kèm mã và ngày.
- **Nạp dữ liệu khi phiên chưa kết thúc:** không lưu giá chưa chốt của ngày hôm đó.
- **Máy tắt hoặc mất mạng vào giờ chạy:** chạy bù khi máy hoạt động lại, kể cả vào cuối tuần hoặc ngày lễ. Nếu vẫn trước giờ mở cửa phiên kế tiếp thì vẫn là dự báo thật; nếu muộn hơn thì không.
- **File ra muộn, rơi vào cuối tuần:** ví dụ file của thứ Sáu ra trưa thứ Bảy. Hệ thống vẫn thử lại trong cuối tuần và tạo dự báo thật trước giờ mở cửa thứ Hai.
- **CafeF đổi địa chỉ hoặc định dạng file tải:** báo lỗi rõ ràng, không lưu dữ liệu sai. Người dùng vẫn nạp tay được.
- **File mới bị cắt cụt hoặc có ít phiên hơn file đã nạp:** cảnh báo và không xóa dữ liệu đã có.
- **Bị ngắt giữa chừng khi nạp:** không để lại dữ liệu dở dang của một mã.
- **Nhiều sự kiện doanh nghiệp trong cùng một ngày:** hệ số phải tính gộp đúng, kể cả khi có phát hành quyền mua.
- **Cổ tức tiền nhỏ bị thiếu:** giá không nhảy quá biên độ nên kiểm tra nhảy giá không thấy. Cần so với giá điều chỉnh của nguồn.
- **Mục nhập tay thiếu tỷ lệ hoặc số tiền:** cảnh báo, dùng hệ số suy ra của ngày đó, không dừng.
- **Sự kiện nhập tay lệch vài ngày so với CafeF:** báo chỗ lệch, không điều chỉnh hai lần.
- **Khối lượng bằng 0 hoặc giá không đổi nhiều phiên:** chỉ báo không được chia cho 0 hay cho giá trị sai.
- **Các phiên cuối chưa đủ 5 hoặc 20 phiên phía sau:** chưa có nhãn, không được đưa vào đánh giá.
- **Kết quả của một dự báo rơi sang cửa sổ đang khóa:** dự báo đó không được chấm, để không lộ dữ liệu khóa.
- **Cửa sổ cuối chưa đủ 6 tháng:** vẫn chấm được, nhưng phải ghi rõ độ dài thực.
- **Một cửa sổ không có dự báo tăng hoặc giảm nào:** ghi “không tính được”, không ghi 0%.
- **Lịch nghỉ lễ khác với ngày thực có giao dịch:** cảnh báo để người dùng sửa lịch.

## Requirements *(mandatory)*

Mã trong ngoặc là yêu cầu gốc trong `requirements.md`. Mã `FR-0xx` là của riêng spec này.

### Functional Requirements

**Dữ liệu**

- **FR-001**: Hệ thống PHẢI nạp giá mở cửa, cao nhất, thấp nhất, đóng cửa và khối lượng theo ngày cho 5 mã, từ nguồn không mất phí. Danh sách mã đổi được bằng cấu hình. (FR-101, C-03, C-04)
- **FR-002**: Hệ thống PHẢI nhận dữ liệu từ file tải về, với cách đọc cột và đơn vị khai báo trong cấu hình. Dòng hỏng phải được báo kèm số dòng. (FR-101, FR-102)
- **FR-003**: Phase 1 dùng một nguồn giá duy nhất là file CafeF. Báo cáo PHẢI ghi rõ dữ liệu chưa được đối chiếu với nguồn độc lập. (thay đổi so với FR-101, FR-102, FR-110)
- **FR-004**: Hệ thống PHẢI nạp được toàn bộ lịch sử và nạp tiếp từ file mới hơn. Chạy lại không tạo dữ liệu trùng. (FR-103)
- **FR-005**: Khi nạp file mới, hệ thống PHẢI so toàn bộ phần trùng với dữ liệu đã lưu. Giá gốc bị sửa phải được báo, và giá cũ được giữ trong lịch sử thay đổi. (FR-103)
- **FR-006**: Lỗi khi nạp PHẢI được ghi theo từng mã và ngày, và không làm dừng các mã khác. (FR-108)
- **FR-007**: Hệ thống PHẢI lưu dữ liệu thô nguyên bản, không ghi đè, phát hiện được file hỏng và cho phép xử lý lại từ đó. (FR-109)
- **FR-008**: Hệ thống PHẢI nhận sự kiện doanh nghiệp từ file nhập tay, nhưng KHÔNG ĐƯỢC dừng khi file này thiếu thông tin. (FR-105)
  - **Ngày chưa nhập:** dùng hệ số suy ra từ giá điều chỉnh của CafeF và đánh dấu “chưa xác minh”.
  - **Ngày đã nhập:** sự kiện nhập tay được ưu tiên; chỗ khác với CafeF phải được báo cáo.
- **FR-009**: Hệ thống NÊN lưu chỉ số VNINDEX. Chỉ số VN30 và thành phần rổ không có trong file CafeF, nên báo cáo ghi rõ là thiếu. (FR-104)

**Chất lượng và điều chỉnh giá**

- **FR-010**: Hệ thống PHẢI kiểm tra: quan hệ giữa bốn mức giá, giá và khối lượng hợp lệ, ngày trùng, thứ tự ngày, ngày thiếu hoặc thừa so với lịch, nhảy giá quá biên độ, khối lượng bằng 0 kéo dài, dữ liệu cũ. (FR-301, FR-302)
- **FR-011**: Hệ thống PHẢI bỏ qua mã không đủ điều kiện phân tích kèm lý do, không ảnh hưởng mã khác. Mã có dữ liệu mới nạp, hoặc có danh sách sự kiện vừa thay đổi, mà chưa qua kiểm tra chất lượng và điều chỉnh giá cũng là không đủ điều kiện. (FR-305)
- **FR-012**: Hệ thống PHẢI dùng lịch giao dịch Việt Nam cấu hình được, theo lịch nghỉ lễ của Nhà nước, và cảnh báo khi lịch khác với ngày có dữ liệu chỉ số. (FR-304)
- **FR-013**: Hệ thống PHẢI lưu cả giá gốc và giá điều chỉnh. Khối lượng chỉ điều chỉnh theo sự kiện làm thay đổi số cổ phiếu, không theo cổ tức tiền. Sự kiện suy ra không cho biết loại, nên không điều chỉnh khối lượng và phải được nêu trong báo cáo. (FR-303)
- **FR-014**: Vùng giá tuyệt đối tại ngày *t* PHẢI chỉ dùng sự kiện có ngày giao dịch không hưởng quyền không muộn hơn *t*. (FR-303, nguyên tắc I)
- **FR-015**: Hệ thống PHẢI so giá tự điều chỉnh với giá điều chỉnh của CafeF và báo mọi chỗ lệch quá 0,5%. Phép so này kiểm tra các sự kiện nhập tay. Nó không kiểm được sự kiện suy ra, vì hai giá không còn độc lập; các ngày đó PHẢI được liệt kê riêng. Chỗ lệch chưa có lời giải thích chỉ gây cảnh báo. (FR-105, FR-303)
- **FR-016**: Hệ thống PHẢI so danh sách ngày giữa file giá gốc, file giá điều chỉnh và VNINDEX, rồi báo ngày bị thiếu ở từng file. (FR-302)
  - **Chỉ thiếu ở file giá gốc:** quy đổi ngược từ giá điều chỉnh bằng hệ số của hệ thống, và đánh dấu “quy đổi”. Phiên này không được tính vào phép so sánh ở FR-015, vì hai giá không còn độc lập.
  - **Thiếu ở cả hai file:** để trống. Chỉ báo tính trên các phiên có giá.

**Phân tích và dự báo**

- **FR-017**: Hệ thống PHẢI cung cấp bốn nhóm chỉ báo xu hướng, động lượng, biến động và khối lượng như liệt kê ở yêu cầu gốc. Khi chưa đủ dữ liệu, chỉ báo không trả giá trị. (FR-401…405, FR-407)
- **FR-018**: Hệ thống PHẢI có ít nhất ba phương pháp phân tích độc lập: xu hướng, động lượng, biến động và phá vỡ vùng giá. (FR-510, FR-511, FR-512)
- **FR-019**: Mỗi phương pháp PHẢI trả về tín hiệu gồm hướng, cường độ, độ tin cậy và lý do. Phương pháp bật, tắt và chỉnh tham số được bằng cấu hình. (FR-501, FR-502, FR-504)
- **FR-020**: Phương pháp phân tích KHÔNG ĐƯỢC dùng mạng hoặc dữ liệu sau ngày phân tích. Kiểm tra này phải tự áp dụng cho mọi phương pháp đã đăng ký. (FR-503)
- **FR-021**: Nhãn PHẢI theo quy tắc đã chốt: khung *N* = 5 và 20 phiên, ngưỡng = 0,5 × ATR14 / giá đóng cửa × √*N*. Trong đó ATR14 là biên độ dao động trung bình 14 phiên tính tại ngày dự báo. Lợi suất cao hơn ngưỡng là tăng, thấp hơn âm ngưỡng là giảm, còn lại là đi ngang. *N* phiên PHẢI đếm theo lịch giao dịch, không theo số dòng có trong dữ liệu. Phiên đích không có giá thì không có nhãn. (FR-602)
- **FR-022**: Hệ thống PHẢI tổng hợp tín hiệu bằng bỏ phiếu có trọng số, trọng số đặt trong cấu hình. Tín hiệu không mang thông tin không được làm loãng kết quả. (FR-601, FR-604a)
- **FR-023**: Dự báo PHẢI gồm: xu thế, điểm cho từng lớp, độ tin cậy, mức đồng thuận, vùng hỗ trợ và kháng cự, đóng góp của từng phương pháp. Phase 1 gọi các điểm này là “điểm tin cậy”, không gọi là “xác suất”, vì chưa được hiệu chỉnh. (FR-603, FR-610)
- **FR-024**: Khi thiếu tín hiệu hoặc tín hiệu mâu thuẫn mạnh, dự báo PHẢI được đánh dấu “không chắc chắn”. Dấu này phải tách biệt với xu thế: dự báo vẫn giữ xu thế có điểm cao nhất, không tự chuyển thành “đi ngang”. Nếu nhiều lớp có điểm cao nhất bằng nhau thì chọn “đi ngang” và đánh dấu “không chắc chắn”. (FR-607)
  - **Thiếu tín hiệu:** số tín hiệu có ý kiến ít hơn `min_signals` (mặc định 2). Tín hiệu có ý kiến là tín hiệu có ảnh hưởng tới kết quả tổng hợp. Không đếm phương pháp bị lỗi, có trọng số 0, hoặc chạy được nhưng không có ý kiến.
  - **Hệ quả được chấp nhận:** Phase 1 chỉ có phương pháp xu hướng báo được “đi ngang”. Khi hai phương pháp kia im lặng, dự báo “đi ngang” luôn là “không chắc chắn”, nhưng vẫn được chấm như mọi dự báo khác.
  - **Độ tin cậy:** bình thường bằng điểm của lớp cao nhất. Khi “không chắc chắn”, vì bất kỳ lý do nào, thì lấy số nhỏ hơn giữa điểm đó và `p_min`. Điểm của từng lớp không đổi.
- **FR-025**: Dự báo đã lưu KHÔNG ĐƯỢC sửa hay ghi đè. Mỗi dự báo phải truy ngược được về tín hiệu, dữ liệu, cấu hình, phiên bản chương trình và quy tắc nhãn. (FR-205, FR-609, FR-1108)
- **FR-026**: Phiên bản mô hình PHẢI đổi khi bất kỳ phần nào ảnh hưởng tới dự báo thay đổi, kể cả logic của một phương pháp. Phiên bản này không đổi khi chỉ sửa phần không liên quan, ví dụ mức chi tiết của nhật ký. (FR-1108)

**Backtest và báo cáo**

- **FR-027**: Backtest PHẢI đi tuần tự theo thời gian. Tại mỗi ngày chỉ dùng dữ liệu và nhãn đã biết tại ngày đó. (FR-701, FR-702)
- **FR-028**: Backtest PHẢI chia thời gian thành nhiều cửa sổ kiểm tra nối tiếp, không chồng nhau, mặc định dài 6 tháng. Mỗi cửa sổ được dự báo chỉ bằng dữ liệu có trước nó. (FR-701, FR-702, mục 12.3)
  - **Cửa sổ dùng lại được:** từ 2017 đến hết 2024, gồm 16 cửa sổ. Được test lặp lại nhiều lần khi phát triển.
  - **Cửa sổ khóa (holdout):** từ 2025 đến hết 2026, gồm 4 cửa sổ. Mở lần lượt theo thời gian, mỗi lần một cửa sổ, chỉ để xác nhận kết quả. Cửa sổ đã mở được coi là đã dùng và chuyển sang nhóm dùng lại được.
  - Mỗi lần mở PHẢI được ghi lại. Không được chỉnh tham số dựa trên cửa sổ đang khóa.
  - Kết quả của lần mở chỉ tính trên cửa sổ vừa mở, không gộp với các cửa sổ cũ, và không dùng để chọn bước tiếp theo.
- **FR-029**: Hệ thống PHẢI tính: độ chính xác ba lớp, độ chính xác cân bằng, precision, recall và F1 theo lớp, bảng nhầm lẫn, Brier, log-loss, biểu đồ độ tin cậy và tỷ lệ đúng theo mức tin cậy. (FR-703)
- **FR-030**: Dự báo tăng hoặc giảm được tính là đúng hướng khi nhãn thực tế trùng với hướng đó. Giá đi đúng chiều nhưng chưa vượt ngưỡng là sai. Chỉ số này PHẢI đi kèm độ phủ và tỷ lệ nền của nhãn trong cùng khoảng thời gian. (FR-703, G-03)
- **FR-031**: Hệ thống PHẢI so với các baseline: đoán ngẫu nhiên, luôn chọn lớp phổ biến nhất, nhãn đã biết gần nhất, luôn tăng, và dự báo theo tần suất lịch sử của từng lớp. Baseline cuối là mốc so sánh cho Brier. Ở Phase 1, Brier chỉ để tham khảo, không dùng để kết luận, vì điểm tin cậy chưa được hiệu chỉnh. (FR-706, review B3)
- **FR-032**: Hệ thống PHẢI dùng hai chỉ số chính để kết luận: (1) chênh lệch độ chính xác cân bằng so với từng baseline; (2) chênh lệch tỷ lệ đúng hướng so với tỷ lệ nền của chính các hướng đã dự báo. Cả hai tính trên mọi dự báo đã có nhãn, gồm cả dự báo “không chắc chắn”; báo cáo PHẢI có thêm kết quả tách riêng cho nhóm chắc chắn và nhóm không chắc chắn, chỉ để tham khảo. Các chỉ số chính PHẢI có khoảng tin cậy và số mẫu hiệu dụng, có tính đến việc các nhãn chồng lấn nhau và 5 mã tương quan cao. Báo cáo PHẢI nêu kết quả từng cửa sổ và số cửa sổ mà mô hình tốt hơn từng baseline. (FR-703, nguyên tắc V)
- **FR-033**: Báo cáo backtest PHẢI đủ thông tin để chạy lại, và luôn có khối cảnh báo không tắt được: thiên lệch do chọn mã đang thuộc VN30, mẫu lệch về ngành tài chính, dữ liệu chỉ từ một nguồn, số sự kiện chưa xác minh, số cửa sổ khóa đã mở, số biến thể đã thử trên các cửa sổ dùng lại (của thí nghiệm và của toàn dự án), mã bị thiếu trong lần chạy. (FR-710, FR-711, mục 12.2)
- **FR-034**: Báo cáo PHẢI có tuyên bố miễn trừ song ngữ Việt – Anh. (mục 1.4)
- **FR-035**: Mọi backtest PHẢI gắn với một thí nghiệm. Giả thuyết và tiêu chí thành công bị khóa sau khi có kết quả đầu tiên. (FR-1110)
- **FR-036**: Mọi ngưỡng dùng để quyết định (chất lượng dữ liệu, mức “không chắc chắn”, độ dài cửa sổ) PHẢI có giá trị trong cấu hình và được ghi vào sổ thí nghiệm trước backtest đầu tiên. (FR-1110, review M3)

**Vận hành chung**

- **FR-037**: Người dùng PHẢI chạy được qua dòng lệnh: nạp dữ liệu, kiểm tra, điều chỉnh giá, phân tích, backtest, xem báo cáo, quản lý thí nghiệm. Mỗi lệnh cho biết thành công, thành công một phần hay thất bại. (FR-801)
- **FR-038**: Cấu hình PHẢI được kiểm tra khi khởi động. Quy tắc thị trường (biên độ, lô, ngày nghỉ) nằm trong cấu hình, không nằm trong mã nguồn. (FR-1001, C-05)
- **FR-039**: Nguồn dữ liệu, chỉ báo, phương pháp phân tích và cách tổng hợp PHẢI thêm được mà không sửa lõi. (FR-408, FR-1002, G-04)
- **FR-040**: Mỗi lần chạy PHẢI có mã định danh, và mã này tra được trong nhật ký. (FR-1003)
- **FR-041**: Thông tin bí mật KHÔNG ĐƯỢC xuất hiện trong mã nguồn, cấu hình, nhật ký hay báo cáo. (FR-1005)
- **FR-042**: Lỗi hoặc ngắt giữa chừng KHÔNG ĐƯỢC làm hỏng dữ liệu đã lưu. Cấu trúc kho dữ liệu phải nâng cấp được theo phiên bản. (FR-201, FR-202, FR-203, NFR-03)
- **FR-043**: Sau mỗi phiên giao dịch, hệ thống PHẢI mặc định tự kiểm tra và tải file CafeF mới, rồi chạy đủ các bước: nạp, kiểm tra chất lượng, điều chỉnh giá, phân tích, lưu dự báo. Hệ thống chỉ xử lý phiên giao dịch, sau giờ chốt dữ liệu. Ngày nghỉ không tạo phiên mới. Giờ chạy và khoảng cách thử lại nằm trong cấu hình. (FR-901, FR-902, kéo từ Phase 2 sang)
- **FR-044**: Khi nguồn chưa có dữ liệu của phiên mới, hệ thống PHẢI thử lại cho tới giờ mở cửa phiên kế tiếp, kể cả khi khoảng chờ rơi vào cuối tuần hoặc ngày lễ. Dữ liệu đã tải trước đó không được làm hệ thống bỏ qua lần thử lại. (FR-902, review H3)
- **FR-045**: Hệ thống PHẢI tự xác định dự báo thật từ thời điểm tạo và ngày dữ liệu mới nhất đã dùng, không dựa vào lệnh đã chạy. Với mỗi mã, ngày, khung và phiên bản mô hình, chỉ dự báo thật đầu tiên được dùng để chấm; các bản khác vẫn được lưu. (FR-205, FR-904, review H4)
- **FR-046**: Mỗi lần chạy tự động thất bại hoặc bị lỡ PHẢI để lại lý do, và người dùng xem được bằng một lệnh trạng thái. (FR-1004)

### Key Entities *(include if feature involves data)*

- **Mã cổ phiếu**: mã, sàn, ngành, có thuộc VN30 không, trạng thái giao dịch.
- **Giá ngày**: giá và khối lượng của một mã trong một phiên, kèm nguồn, thời điểm tải và dấu “quy đổi” nếu giá gốc được suy từ giá điều chỉnh. Có bản gốc và bản điều chỉnh.
- **Chỉ số ngày**: giá trị VNINDEX, VN30 theo phiên.
- **Sự kiện doanh nghiệp**: mã, ngày không hưởng quyền, loại, tỷ lệ hoặc số tiền, nguồn, đã xác minh hay chưa. Một mã có thể có nhiều sự kiện trong cùng ngày.
- **Vấn đề chất lượng**: mã, ngày, quy tắc vi phạm, mức nghiêm trọng.
- **Kết quả so sánh giá điều chỉnh**: ngày lệch giữa giá tự điều chỉnh và giá của CafeF, theo mã.
- **Cửa sổ kiểm tra**: ngày đầu, ngày cuối, đang khóa hay dùng lại được, thời điểm mở.
- **Tín hiệu**: ý kiến của một phương pháp cho một mã, một ngày, một khung.
- **Dự báo**: kết quả tổng hợp từ nhiều tín hiệu, kèm các phiên bản đã dùng, quy tắc nhãn, thời điểm tạo, ngày dữ liệu mới nhất đã dùng và có phải dự báo thật không.
- **Thí nghiệm**: giả thuyết, tiêu chí thành công, số biến thể đã thử, quyết định.
- **Lần backtest**: thuộc một thí nghiệm; có cấu hình, các cửa sổ đã dùng và chỉ số của từng cửa sổ.
- **Lần chạy**: mã định danh, các bước, trạng thái, thời gian.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Cả 5 mã có ít nhất 8 năm dữ liệu giá. Mọi ngày thiếu được liệt kê trong báo cáo.
- **SC-002**: 100% chỗ lệch quá 0,5% giữa giá tự điều chỉnh và giá điều chỉnh của CafeF, trong khoảng thời gian backtest, và 100% sự kiện chưa xác minh được liệt kê trong báo cáo. Thiếu lời giải thích hoặc thiếu thông tin sự kiện không làm dừng bước nào.
- **SC-003**: Ít nhất 3 sự kiện thật, gồm ít nhất 1 cổ tức bằng cổ phiếu hoặc phát hành thêm, cho giá điều chỉnh lệch không quá 0,1% so với tính tay.
- **SC-004**: Một ngày phân tích cho đủ 10 dự báo (5 mã × 2 khung) từ ít nhất 3 phương pháp. Toàn bộ quy trình cho ngày đó xong dưới 5 phút, không tính lần tải lịch sử đầu tiên.
- **SC-005**: Backtest 10 năm cho 5 mã với một cấu hình xong dưới 15 phút trên máy 2 vCPU, 4 GB RAM.
- **SC-006**: Chạy lại cùng backtest cho kết quả giống nhau 100%.
- **SC-007**: 100% chỉ báo và phương pháp phân tích đạt kiểm tra không dùng dữ liệu tương lai.
- **SC-008**: 100% dự báo truy ngược được về tín hiệu, dữ liệu, cấu hình và phiên bản chương trình đã tạo ra nó.
- **SC-009**: Báo cáo backtest trả lời được câu hỏi “có tốt hơn từng baseline không” cho mỗi khung, trên ít nhất 16 cửa sổ kiểm tra. Kết luận dựa trên khoảng tin cậy 95% của hai chỉ số chính ở FR-032, và là một trong ba loại:
  - **Tốt hơn:** khoảng tin cậy của cả hai chỉ số nằm hoàn toàn về phía tốt hơn.
  - **Không tốt hơn:** khoảng tin cậy của ít nhất một chỉ số nằm hoàn toàn về phía kém hơn.
  - **Chưa đủ dữ liệu để kết luận:** mọi trường hợp còn lại.
  - Báo cáo chỉ nêu bước tiếp theo khi đủ cả 5 mã và đủ 16 cửa sổ dùng lại được. Thiếu thì nêu lý do.
- **SC-010**: Thêm một phương pháp phân tích mới mà không sửa file nào trong phần lõi.
- **SC-011**: Trong đợt chạy thử 10 phiên liên tiếp, mỗi phiên đều có đủ 10 dự báo thật, hoặc có lý do rõ ràng cho từng dự báo bị thiếu. Không phiên nào bị lỡ mà không có ghi nhận.

Chất lượng dự báo **không** phải điều kiện nghiệm thu Phase 1. Kết luận “không tìm thấy lợi thế dự báo” vẫn là kết quả hợp lệ (G-03).

**Quy tắc quyết định sau Phase 1.** Dựa trên kết luận của khung h5. Quy tắc này PHẢI được ghi vào sổ thí nghiệm trước backtest đầu tiên.

| Kết luận chung của h5 | Khi nào | Bước tiếp theo |
|---|---|---|
| Tốt hơn | Tốt hơn **mọi** baseline | Làm Phase 2 đầy đủ |
| Không tốt hơn | Không tốt hơn **ít nhất một** baseline | Dừng, sửa phương pháp phân tích rồi đánh giá lại |
| Chưa đủ dữ liệu để kết luận | Các trường hợp còn lại | Tiếp tục thu thập dự báo thật, và chỉ làm trước phần chấm điểm dự báo của Phase 2 |

## Assumptions

**Hiện trạng dữ liệu CafeF.** Đã kiểm tra ngày 2026-12-19 trên bộ file tải ngày 18/12/2026, trong `data/raw/cafef/20261218/` (không đưa vào git):

- Có cả giá gốc và giá điều chỉnh cho 5 mã đến 18/12/2026. Mã ngắn nhất là MBB, từ 01/11/2011. Nguồn này đủ điều kiện độ dài lịch sử của A-01.
- File giá gốc thiếu 6 phiên 05–12/01/2023 ở cả 5 mã, trong khi file điều chỉnh có. Từ năm 2015, các phiên thiếu ở cả hai file so với VNINDEX là: 03/02/2025 (cả 5 mã), 17/04/2018 (STB), 14/08/2025 (VCB, VNM).
- Một số dòng có bốn mức giá không hợp lệ (3–27 dòng mỗi mã trên toàn lịch sử, 3–7 dòng từ năm 2015).
- Không có danh sách sự kiện doanh nghiệp, nhưng suy ra được ngày và hệ số từ hai loại giá (A-02). Với 5 mã từ năm 2015 có 77 ngày, và giá dựng lại lệch tối đa 0,008%. Không có chỉ số VN30.
- Giá gốc và giá điều chỉnh cùng một nhà cung cấp. Nếu CafeF sai ở cả hai file thì hệ thống không phát hiện được. Đây là rủi ro đã chấp nhận ở Phase 1.

**Các giả định khác:**

- Một người dùng, chạy trên máy cá nhân. Triển khai lên VPS thuộc Phase 2.
- Kết quả chỉ dùng cá nhân, không phân phối lại dữ liệu (C-07, NFR-11).
- Giữ nguyên 5 mã pilot. Theo review M10, cả 5 mã vẫn thuộc VN30; cần xác nhận lại với danh sách HOSE trước khi chạy.
- Mục tiêu “đúng hướng ≥ 55%” của G-03 không còn phù hợp với cách tính ở FR-030. Theo mô phỏng trong review, đoán mò chỉ đúng khoảng 24%. Phase 1 không đặt con số cố định mà so với tỷ lệ nền đo trên dữ liệu thật.
- Độ dài cửa sổ 6 tháng và mốc 2017, 2025 là giá trị đề xuất. Cửa sổ ngắn hơn thì h20 còn quá ít mẫu: 6 tháng chỉ có khoảng 6 mẫu không chồng lấn cho mỗi mã.
- Chia nhiều cửa sổ giúp thấy kết quả có ổn định qua các giai đoạn hay không, nhưng không tạo thêm dữ liệu. Test lặp lại trên cùng cửa sổ vẫn có thể ra kết quả đẹp do may mắn. Vì vậy cần đếm số biến thể và giữ các cửa sổ khóa.
- h5 là khung chính để rút kết luận, vì h20 có rất ít mẫu độc lập (`requirements.md` mục 18).
- Phase 1 chỉ báo cáo khoảng tin cậy. Kiểm định ý nghĩa đầy đủ (FR-707) thuộc Phase 2.
- Chạy tự động diễn ra trên máy cá nhân, nên máy phải bật và có mạng trong khoảng từ giờ chốt dữ liệu đến trước giờ mở cửa phiên kế tiếp.
- CafeF thường phát hành file trong khoảng 21:33–22:16 và địa chỉ tải theo mẫu ổn định ([research.md](./research.md) R1, R2). Không tìm thấy điều khoản về tải tự động; chủ dự án đã biết và chọn bật mặc định. Nếu bị chặn thì quay về tải tay.
- Phase 1 chỉ lưu dự báo thật. Việc chấm điểm chúng thuộc Phase 2.

**Đã cập nhật tài liệu nguồn.** Theo constitution, `requirements.md` có thứ tự ưu tiên cao hơn spec. Các điểm sau đã được đưa vào `requirements.md` v0.6 (mục 19) và `features.md` v0.5 ngày 2026-12-19:

| Nội dung | Chỗ đã sửa trong `requirements.md` |
|---|---|
| Phase 1 chỉ dùng file CafeF; dời nguồn API, nguồn dự phòng và đối chiếu chéo sang phase sau | FR-101, FR-102, FR-110, FR-111, mục 12.1 Phase 1 (a) |
| Cách tính “đúng hướng”; bỏ mục tiêu 55%, so với tỷ lệ nền | G-03, bảng cỡ mẫu ở M11 |
| Kéo chạy tự động theo lịch và đánh dấu dự báo thật từ Phase 2 sang Phase 1; xác định dự báo thật theo thời điểm tạo thay vì theo lệnh | FR-901, FR-902, FR-904, FR-1004, mục 11, mục 12.1 |
| Quy tắc quyết định sang Phase 2 theo kết luận của h5 | Mục 11 (cổng chuyển phase), mục 12.1 |
| Nhiều cửa sổ kiểm tra 6 tháng; mở dần từng cửa sổ khóa | FR-702, mục 12.3 |
| Không chặn khi thiếu thông tin sự kiện; mặc định tải tự động; lịch nghỉ theo Nhà nước (`requirements.md` v0.7, `features.md` v0.6) | FR-101, FR-105, FR-303, FR-304, A-01, A-02, mục 12.1 Phase 1 (a), mục 20 |
| Bổ sung theo review: baseline theo tần suất, tách “không chắc chắn” khỏi “đi ngang”, điều chỉnh khối lượng, phiên bản mô hình theo logic | FR-706, FR-607, FR-303, FR-1108 |
| Ngày nghỉ không tạo phiên mới nhưng vẫn chạy bù phiên chưa xong (`requirements.md` v0.8, `features.md` v0.8) | FR-902 |
