# Học máy, tổng hợp nâng cao và promotion mô hình (Phase 3)

**Nguồn**: [brief.md](brief.md) · **Phase trước**: [spec 002](../002-daily-evaluation-dashboard/spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md)

Thuật ngữ của [spec 001](../001-trend-forecast-poc/spec.md) và spec 002 giữ nguyên nghĩa. Thuật ngữ thêm ở phase này:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Champion | Model spec đang dùng cho đầu ra chính |
| Challenger | Model spec ứng viên, chạy song song để so với champion |
| Shadow | Chạy trên dữ liệu thật nhưng không hiện ở báo cáo chính |
| Promotion | Đưa challenger lên làm champion |
| Meta-model | Mô hình học cách kết hợp tín hiệu của các phương pháp |
| Chế độ thị trường | Trạng thái chung của thị trường: xu hướng tăng, xu hướng giảm, đi ngang, biến động mạnh |
| Rò rỉ dữ liệu | Mô hình vô tình học từ thông tin tương lai, làm kết quả đẹp giả |
| Kiểm định tuần tự | Cách phát hiện suy giảm cho phép xem mỗi ngày mà không tăng báo động giả |
| Cảnh báo nghiêm trọng | Cảnh báo mức `alert` (các mức là `info`, `warn`, `alert`; xem [features.md](../../docs/features.md) F10.03) |

## Mục tiêu

Phase 1 và 2 cho dự báo, chấm điểm và dashboard. Phase 3 thử các cách dự báo phức tạp hơn và trả lời hai câu hỏi:

1. **Cách phức tạp hơn có tốt hơn thật không?** Mô hình càng phức tạp càng dễ cho kết quả đẹp giả. Vì vậy mọi cải tiến phải qua một cổng: thí nghiệm đăng ký trước, chạy shadow, có bằng chứng, có người duyệt.
2. **Khi mô hình đang dùng kém dần, có biết kịp không?** Cần cảnh báo suy giảm mà không báo động giả liên tục.

Người dùng vẫn là một người: chủ hệ thống, kiêm người phân tích, người duyệt và người vận hành.

**Điều kiện bắt đầu:** Phase 2 đạt nghiệm thu (`requirements.md` mục 12.1). Tại ngày 2026-12-20, spec 002 mới làm User Story 1 vì backtest h5 còn «chưa đủ dữ liệu». Vì vậy spec này đặc tả đầy đủ để sẵn sàng, nhưng việc cài đặt chỉ bắt đầu khi Phase 2 đạt nghiệm thu. Plan phải ghi rõ cổng này.

### Tính năng gộp trong spec

| User Story | Tính năng trong `features.md` |
|---|---|
| 1 – Thử mô hình mới an toàn | F11.04 |
| 2 – Phương pháp học máy | F5.08, F11.03 (mô hình học máy) |
| 3 – Tổng hợp nâng cao | F6.06, F6.07 |
| 4 – Dữ liệu và bối cảnh mới | F1.07, F5.09, F5.10 |
| 5 – Dashboard đầy đủ | F8.05 (đầy đủ) |
| 6 – Phát hiện suy giảm và thông báo | F8.04, F9.01 (bước `notify`), F10.03, F11.02 (cảnh báo tuần tự) |

Tiêu chí chấp nhận chi tiết của từng tính năng nằm ở [features.md](../../docs/features.md) mục 3. Plan và tasks phải dùng cả hai tài liệu.

### Tiêu chí thành công của phase

| Mã | Tiêu chí |
|---|---|
| SC-001 | Có ít nhất 1 mô hình học máy đã hiệu chỉnh xác suất và lưu phiên bản; 0 mẫu rò rỉ trong kiểm tra. |
| SC-002 | Tích lũy ít nhất 60 phiên dự báo thật từ Phase 2, được chấm đúng. Kết quả lệch khỏi dải kỳ vọng phải được nêu và giải thích. Con số này **không** dùng để kết luận có lợi thế. |
| SC-003 | Dashboard đầy đủ hoạt động; thông báo đẩy hoạt động nếu được bật. |
| SC-004 | Trong 30 ngày liên tục, ít nhất 99% phiên chạy thành công và mọi sự cố đều có cảnh báo. Với khoảng 21 phiên, thực tế là không được lỗi phiên nào. |
| SC-005 | Ít nhất 1 challenger đã chạy shadow và cảnh báo suy giảm hoạt động. |
| SC-006 | Pipeline hằng ngày cho 5 mã với 3 challenger dưới 5 phút, trong 4 GB RAM, không cần GPU. |

Không có challenger nào được promotion vẫn là kết quả hợp lệ.

## User stories

Mã `FR-0xx` là yêu cầu riêng của spec này; mã trong ngoặc là yêu cầu gốc trong `requirements.md` và `features.md`.

### US1 – Thử mô hình mới mà không ảnh hưởng đầu ra chính (P1)

**Là** người phân tích, **tôi muốn** đăng ký một thí nghiệm, cho model spec mới chạy shadow, rồi chỉ đưa lên khi đủ bằng chứng và tôi đã duyệt, **để** thử cải tiến mà không làm hỏng đầu ra đang dùng.

*Vì sao P1:* đây là cổng bắt buộc cho mọi cải tiến còn lại của Phase 3.

**Yêu cầu**

- **FR-001**: Chạy tối đa 3 challenger (cấu hình được) trên cùng dữ liệu với champion. Dự báo challenger lưu riêng, không vào báo cáo chính hay thông báo. (FR-1109, F11.04)
- **FR-002**: Mỗi challenger gắn với một thí nghiệm đã đăng ký trước. So sánh chỉ dùng các ngày sau lúc đăng ký. (FR-1110)
- **FR-003**: Promotion phải đạt đủ bốn điều kiện: (a) tốt hơn có ý nghĩa trên backtest vùng phát triển, đã tính số biến thể đã thử; (b) shadow ít nhất 60 phiên và không kém hơn champion, nghĩa là cận dưới của khoảng tin cậy cho mức cải thiện sai số (challenger so với champion) không thấp hơn −δ, với δ là mức cho phép cấu hình, mặc định 0 (ngưỡng cụ thể chốt ở plan); (c) không có cảnh báo mức `alert` đang mở; (d) người duyệt xác nhận. (FR-1109)
- **FR-004**: Không tự promotion. Champion mới áp dụng từ phiên kế tiếp; dự báo cũ không đổi. (nguyên tắc V)

**Tiêu chí chấp nhận**

1. Challenger bị lỗi khi pipeline chạy: champion vẫn có dự báo, báo cáo chính không đổi.
2. Bật challenger chưa gắn thí nghiệm đã đăng ký: hệ thống từ chối.
3. So champion với challenger: kết quả chỉ tính từ các ngày sau lúc đăng ký thí nghiệm.
4. Yêu cầu promotion khi thiếu một trong bốn điều kiện: bị từ chối, nêu rõ điều kiện nào thiếu.
5. Đủ điều kiện và người duyệt xác nhận: challenger thành champion từ phiên kế tiếp; quyết định (kết quả từng điều kiện, người duyệt, thời điểm, phiên hiệu lực) được ghi vào thí nghiệm; dự báo cũ không đổi.
6. Đã có 3 challenger đang chạy: hệ thống không nhận thêm cho tới khi đóng một cái.
7. Số biến thể đã thử tăng: ngưỡng ý nghĩa ở điều kiện (a) khắt khe hơn tương ứng.
8. Đang ở safe mode: không promotion và không tự áp dụng trạng thái mới.
9. Với khung h20, 60 phiên shadow chỉ khoảng 3 mẫu độc lập mỗi mã: báo cáo ghi rõ bước shadow chỉ xác nhận “không hỏng”, quyết định dựa chủ yếu vào backtest.
10. Có ít nhất một cảnh báo mức `alert` đang mở: promotion bị từ chối ở điều kiện (c); cảnh báo mức `warn` hoặc `info` không chặn.

---

### US2 – Có một phương pháp học máy đáng tin (P2)

**Là** người phân tích, **tôi muốn** huấn luyện một mô hình phân loại xu thế đi tuần tự theo thời gian và cho tín hiệu như mọi phương pháp khác, **để** thêm một phương pháp có tiềm năng mà không bị kết quả đẹp giả đánh lừa.

*Vì sao P2:* phần mở rộng phương pháp có giá trị tiềm năng lớn nhất, và cũng dễ cho kết quả đẹp giả nhất.

**Yêu cầu**

- **FR-005**: Phương pháp phân loại xu thế bằng mô hình nhẹ, huấn luyện tuần tự theo thời gian, loại mẫu chưa biết kết quả, không dùng cửa sổ khóa chưa mở. (FR-516, FR-702, F5.08)
- **FR-006**: Xác suất của mô hình được hiệu chỉnh trên giai đoạn sau giai đoạn huấn luyện. (FR-516)
- **FR-007**: Mỗi mô hình lưu có phiên bản, kèm dữ liệu, tham số, seed và chỉ số; huấn luyện lại tái lập được. (FR-1108, NFR-04)
- **FR-008**: Huấn luyện lại khi vận hành dùng cùng lịch, rào chắn, duyệt và khôi phục như ở spec 002. (FR-1107, F11.03)
- **FR-009**: Phương pháp học máy chỉ nhận dữ liệu đến ngày phân tích và đạt mọi kiểm tra chung của phương pháp phân tích. (FR-503)

**Tiêu chí chấp nhận**

1. Chọn mẫu học cho một mốc huấn luyện: không mẫu nào có kết quả chưa biết tại mốc đó.
2. Huấn luyện hai lần với cùng dữ liệu, cấu hình và seed: được cùng một mô hình.
3. Một ngày phân tích: mô hình cho xác suất ba lớp đã hiệu chỉnh và các yếu tố đóng góp nhiều nhất.
4. Mô hình được huấn luyện lại và đạt rào chắn: bản mới chờ duyệt, giống trọng số ở Phase 2; chưa duyệt thì chưa được dùng.
5. Huấn luyện không hội tụ hoặc thiếu mẫu: giữ mô hình cũ, có cảnh báo, pipeline không hỏng.

---

### US3 – Kết hợp tín hiệu thông minh hơn (P3)

**Là** người phân tích, **tôi muốn** so hai cách tổng hợp mới (meta-model và trọng số theo chế độ thị trường) với cách bỏ phiếu hiện có, **để** chỉ đổi cách tổng hợp khi có bằng chứng nó tốt hơn.

*Vì sao P3:* chỉ có ý nghĩa khi đã có nhiều phương pháp đủ tốt.

**Yêu cầu**

- **FR-010**: Hỗ trợ meta-model kết hợp tín hiệu, huấn luyện và kiểm soát rò rỉ như FR-005. (FR-605, F6.06)
- **FR-011**: Nhận diện chế độ thị trường chỉ từ dữ liệu đã biết, và đổi trọng số theo chế độ. Chế độ thiếu mẫu dùng trọng số chung. (FR-606, F6.07)
- **FR-012**: Cách tổng hợp mới chỉ thành mặc định qua cổng promotion ở FR-003.

**Tiêu chí chấp nhận**

1. Chạy backtest ba cách tổng hợp (bỏ phiếu hiện có, meta-model, theo chế độ) trên cùng giai đoạn: có một báo cáo so sánh chung.
2. Cách mới không tốt hơn có ý nghĩa: cách hiện tại vẫn là mặc định.
3. Một chế độ thị trường có quá ít mẫu: dùng trọng số chung.
4. Một ngày phân tích theo chế độ thị trường: chế độ được ghi trong dự báo và trong giải thích.
5. Chế độ thị trường của một ngày chỉ phụ thuộc dữ liệu đến ngày đó; thêm dữ liệu sau ngày đó không đổi chế độ đã ghi.
6. Độ rộng thị trường không tính từ 5 mã pilot; thiếu nguồn toàn sàn thì bỏ thành phần này.

---

### US4 – Xét bối cảnh thị trường và dữ liệu cơ bản (P4)

**Là** người phân tích, **tôi muốn** hệ thống lấy thêm giao dịch khối ngoại, tự doanh, thỏa thuận và chỉ tiêu doanh nghiệp theo quý rồi dùng làm bối cảnh, **để** dự báo có thêm thông tin ngoài giá và khối lượng.

*Vì sao P4:* phụ thuộc nguồn miễn phí có dữ liệu hay không, nên không để chặn phần khác.

**Yêu cầu**

- **FR-013**: Nên lấy giao dịch khối ngoại, tự doanh, thỏa thuận và chỉ tiêu cơ bản theo quý khi nguồn miễn phí có. Số liệu cơ bản phải có ngày công bố và chỉ được dùng từ ngày đó. (FR-106, FR-107, nguyên tắc I, F1.07)
- **FR-014**: Nên có phương pháp bối cảnh thị trường: xu hướng chỉ số, độ rộng từ dữ liệu toàn sàn, dòng tiền khối ngoại. (FR-517, F5.09)
- **FR-015**: Nên có phương pháp cơ bản (định giá so với lịch sử, tăng trưởng lợi nhuận, hiệu quả vốn), chỉ cho h20. Nếu dùng làm bộ lọc thì cũng chỉ áp cho h20; h5 không dùng dữ liệu cơ bản. (FR-518, F5.10)
- **FR-016**: Thiếu dữ liệu bổ sung không được làm lỗi pipeline.

**Tiêu chí chấp nhận**

1. Số liệu quý công bố sau ngày phân tích: phân tích ngày đó không dùng số liệu này.
2. Nguồn không có dữ liệu bổ sung: phương pháp liên quan tự tắt kèm cảnh báo, pipeline không lỗi.
3. Phân tích có dữ liệu cơ bản: không có tín hiệu cơ bản cho khung h5.
4. Một mã ít dữ liệu cơ bản: bỏ phương pháp cơ bản cho mã đó, các mã khác vẫn chạy.
5. Số liệu cơ bản không có ngày công bố: không dùng; ghi rõ lý do.

---

### US5 – Xem lại toàn bộ lịch sử trên dashboard (P5)

**Là** chủ hệ thống, **tôi muốn** xem lịch sử dự báo so với thực tế, so champion với challenger, diễn biến trọng số, báo cáo tuần, tháng và kết quả backtest, **để** xem lại và ra quyết định về mô hình.

*Vì sao P5:* dashboard tối thiểu đã đủ dùng hằng ngày; phần này phục vụ xem lại và quyết định.

**Yêu cầu**

- **FR-017**: Dashboard thêm: lịch sử dự báo so với thực tế, so champion–challenger, diễn biến trọng số, báo cáo tuần và tháng, kết quả backtest. Vẫn chỉ đọc, song ngữ, có tuyên bố miễn trừ. (FR-805, F8.05)

**Tiêu chí chấp nhận**

1. Đã có lịch sử dự báo, chọn mã và khoảng ngày: thấy dự báo cạnh kết quả thực.
2. Có challenger đang chạy, mở trang so sánh: thấy chênh lệch kèm khoảng tin cậy và số phiên shadow.
3. Mở từng trang mới ở cả tiếng Việt và tiếng Anh với dữ liệu mẫu nhiều tháng: nội dung đầy đủ, không thiếu bản dịch.
4. Mọi trang mới có tuyên bố miễn trừ; thiếu là lỗi kiểm thử.
5. Dashboard không có thao tác duyệt hay promotion; các việc này làm ngoài dashboard.

---

### US6 – Phát hiện mô hình suy giảm và nhận thông báo (P6)

**Là** người vận hành, **tôi muốn** được cảnh báo khi hiệu quả thực tế kém dần so với baseline, và có thể bật thông báo đẩy qua Telegram hoặc email, **để** biết sớm mà không phải mở dashboard mỗi ngày.

*Vì sao P6:* cần đủ dữ liệu thật tích lũy mới phát hiện được.

**Yêu cầu**

- **FR-018**: Cảnh báo suy giảm bằng kiểm định tuần tự trên chênh lệch sai số so với baseline tốt nhất. Tần suất báo động giả cấu hình được, mặc định trung bình 500 phiên một lần. (FR-1105, F11.02)
- **FR-019**: Thông báo đẩy là tùy chọn, mặc định tắt, chỉ gửi từ mức `alert` trở lên (mức tối thiểu cấu hình được, mặc định `alert`), không gửi trùng, không lộ token, kèm tuyên bố miễn trừ. Hỗ trợ cả Telegram và email; mỗi kênh bật riêng và đều tắt mặc định. (FR-804, FR-806, FR-1005, F8.04)
- **FR-020**: Đo được tỷ lệ chạy thành công theo phiên, tính cả lần thành công sau khi thử lại, để đối chiếu G-01. (FR-1004, F10.03)

**Tiêu chí chấp nhận**

1. Chuỗi mô phỏng có suy giảm cài sẵn: giám sát phát ra cảnh báo.
2. Chuỗi mô phỏng không suy giảm, giám sát dài ngày: tần suất báo động giả không vượt mức cấu hình.
3. Thông báo đẩy đang tắt (mặc định) mà có cảnh báo: không gửi gì.
4. Thông báo đẩy đang bật, pipeline chạy lại cùng ngày: không gửi trùng.
5. Kênh gửi lỗi: pipeline không thất bại; lỗi được ghi lại.
6. Token và thông tin kênh gửi không xuất hiện trong log, file hay nội dung thông báo.
7. Mỗi thông báo đã gửi được ghi lại: loại, phạm vi, ngày, kênh, kết quả.
8. Báo cáo tỷ lệ chạy thành công theo phiên tách riêng “thành công ngay” và “thành công sau khi thử lại”.
9. Chỉ bật kênh Telegram: cảnh báo `alert` chỉ gửi qua Telegram, không gửi email; cảnh báo `warn` hoặc `info` không gửi khi mức tối thiểu là `alert`.

## Ngoài phạm vi

Thuộc Phase 4:

- Mô phỏng mua bán.
- Mở rộng toàn VN30.
- Phương pháp chủ quan.
- Phát hành cho người khác.

Không làm trong dự án này:

- Mô hình học sâu.
- Tự động promotion (luôn cần người duyệt).
- Kết luận “có lợi thế” chỉ từ 60 phiên dự báo thật đầu tiên.

Kết quả vẫn chỉ dùng cá nhân.
