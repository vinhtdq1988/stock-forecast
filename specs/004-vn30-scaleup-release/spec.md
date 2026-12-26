# Mở rộng toàn VN30, mô phỏng chiến lược và chuẩn bị phát hành (Phase 4)

**Nguồn**: [brief.md](brief.md) · **Phase trước**: [spec 003](../003-ml-ensemble-promotion/spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md)

Thuật ngữ của [spec 001](../001-trend-forecast-poc/spec.md) và các spec sau đó giữ nguyên nghĩa. Thuật ngữ thêm ở phase này:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Mô phỏng chiến lược | Giả lập mua bán theo dự báo trên quá khứ, không đặt lệnh thật |
| Mua và giữ | Mua một lần ở đầu giai đoạn rồi giữ đến cuối; dùng làm mốc so sánh |
| Trượt giá | Chênh lệch giữa giá mong muốn và giá khớp |
| T+ | Số ngày phải chờ cổ phiếu về mới bán được |
| Drawdown tối đa | Mức sụt lớn nhất từ đỉnh của tài sản |
| ATR | Biên độ dao động trung bình mỗi phiên của một mã |
| Bán khống | Bán cổ phiếu đi vay để kiếm lời khi giá giảm |
| Độ rộng thị trường | Tỷ lệ mã tăng giá so với mã giảm giá trên toàn sàn |
| Hiệu chỉnh xác suất | Chỉnh điểm tin cậy để khớp với tỷ lệ đúng thật, ví dụ nhóm 60% thì đúng khoảng 60% |
| Thành phần theo thời điểm | Danh sách mã trong rổ VN30 đúng như tại từng ngày trong quá khứ |
| Cửa sổ khóa | Giai đoạn dữ liệu để dành cho lần đánh giá cuối, không được xem trước |

## Mục tiêu

Phase 4 trả lời ba câu hỏi:

1. **Dự báo có dùng để mua bán được không?** Dự báo đúng hơn đoán mò chưa chắc đủ bù phí, thuế và trượt giá.
2. **Hệ thống có theo dõi được cả 30 mã VN30 không?** Năm mã pilot lệch ngành và tương quan cao, nên kết quả không suy rộng được.
3. **Khi nào được cho người khác xem?** Phát hành có rủi ro pháp lý, nên phải có cổng kiểm tra rõ ràng.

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

Các quy tắc mua bán được đặt ra sau khi đã thấy số liệu này. Vì vậy báo cáo mô phỏng phải ghi rõ đây không phải bằng chứng độc lập với dữ liệu.

### Điều kiện bắt đầu và thứ tự làm

Phase 4 chỉ bắt đầu khi Phase 3 đạt nghiệm thu (`requirements.md` mục 12.1). Riêng US2 được làm trước trên 5 mã pilot (`requirements.md` mục 11), nhưng trong thời gian đó **không được**:

- triển khai lên máy chủ;
- ghi vào cơ sở dữ liệu thật hoặc nâng cấu trúc của nó; sổ thí nghiệm của phần này nằm trong **một bản sao cố định**, dùng chung cho mọi lần mô phỏng để đếm đủ số biến thể;
- mở cửa sổ khóa.

| Thứ tự | Việc | Tính năng trong `features.md` |
|---|---|---|
| 1 | US2 trên 5 mã, rồi ghi quyết định theo FR-016 | F7.07 |
| 2 | US1: mở ra 30 mã nếu quyết định cho phép, rồi chạy lại US2 | F10.04 (mở rộng, hiệu năng) |
| 3 | US3: kiểm chứng khả năng mở rộng | F10.04 (kiểm chứng G-04) |
| 4 | US5: cổng phát hành | F8.06 |
| 5 | US4: phương pháp thử nghiệm, có thể bỏ | F5.11 |

Nếu quyết định sau mô phỏng trên 5 mã là dừng mở rộng thì US1 dừng. US3 và US5 vẫn được làm sau khi Phase 3 nghiệm thu, vì không phụ thuộc lợi nhuận. Phase 4 chưa được nghiệm thu cho tới khi US1 xong.

Tiêu chí chấp nhận chi tiết của từng tính năng nằm ở [features.md](../../docs/features.md) mục 3. Plan và tasks phải dùng cả hai tài liệu; chỗ nào khác nhau thì theo spec này.

### Tiêu chí thành công của phase

| Mã | Tiêu chí |
|---|---|
| SC-001 | Toàn VN30 chạy ổn định 20 phiên liên tiếp, mỗi phiên dưới 10 phút và dưới 4 GB RAM. |
| SC-002 | Thêm một nguồn dữ liệu và một phương pháp mới với 0 file lõi bị sửa. |
| SC-003 | Mô phỏng cho kết quả kèm chi phí; 100% quy tắc thị trường khớp kịch bản tính tay; chạy lại cho kết quả giống hệt. |
| SC-004 | 100% lần thử bật chế độ công khai khi thiếu điều kiện đều bị từ chối. |
| SC-005 | 100% lần mô phỏng gắn với một thí nghiệm đã đăng ký trước. |
| SC-006 | Có quyết định bằng văn bản theo FR-016 trước khi mở rộng ra 30 mã. |

Ở SC-001, một phiên được tính là đạt khi thỏa cả ba điều kiện:

- có đủ 60 dự báo, hoặc có lý do rõ ràng cho từng dự báo thiếu;
- không cần can thiệp tay;
- nằm trong ngưỡng thời gian và bộ nhớ.

Gặp một phiên không đạt thì đếm lại từ đầu.

Mức lợi nhuận mô phỏng không phải điều kiện nghiệm thu, nhưng quyết định có mở rộng tiếp không. Phát hành ra ngoài là cổng riêng, không thuộc nghiệm thu Phase 4.

## User stories

Mã `FR-0xx` là yêu cầu riêng của spec này; mã trong ngoặc là yêu cầu gốc trong `requirements.md` và `features.md`. Số thứ tự story giữ như brief; mức ưu tiên ghi trong ngoặc ở tiêu đề.

### US1 – Theo dõi toàn bộ VN30 (P2)

**Là** chủ hệ thống, **tôi muốn** đổi danh sách mã từ 5 lên 30 trong cấu hình và nhận dự báo hằng ngày cho cả rổ, **để** có kết quả đại diện hơn cho thị trường.

*Vì sao P2:* cần để suy rộng kết quả, nhưng chỉ đáng làm khi quyết định sau US2 cho phép.

**Yêu cầu**

- **FR-001**: Mở rộng từ 5 lên 30 mã chỉ bằng cấu hình. (NFR-05, G-04, F10.04)
- **FR-002**: Pipeline hằng ngày cho 30 mã xong dưới 10 phút trong 4 GB RAM. Thời gian nạp lịch sử lần đầu không tính vào ngưỡng này. (NFR-01, NFR-02)
- **FR-003**: Nếu đổi kho lưu trữ để đạt hiệu năng, phải chuyển đủ dữ liệu cũ và giữ nguyên mọi dự báo đã lưu. (FR-202)
- **FR-004**: Nên dùng thành phần VN30 theo thời điểm khi có dữ liệu. Không có thì báo cáo phải ghi rõ. (FR-710, R-06)
- **FR-005**: Kết quả xem được riêng cho 5 mã pilot, cho toàn rổ và cho từng ngành. Đánh giá trên 30 mã phải được đăng ký là thí nghiệm mới. (FR-1110)

**Tiêu chí chấp nhận**

1. Hệ thống đang chạy 5 mã, đổi danh sách lên 30 mã trong cấu hình: chạy được mà không sửa chương trình.
2. 30 mã đủ dữ liệu, chạy pipeline hằng ngày: có 60 dự báo (30 mã × 2 khung) trong dưới 10 phút và dưới 4 GB RAM. Vượt một trong hai ngưỡng là không đạt nghiệm thu.
3. Một mã mới niêm yết chưa đủ lịch sử: mã đó được bỏ qua kèm lý do, các mã khác vẫn chạy.
4. Xem hiệu quả sau khi mở rộng: tách được 5 mã pilot, toàn rổ và từng ngành.
5. Chưa có quyết định theo FR-016, hoặc quyết định là dừng: không mở rộng ra 30 mã.
6. Một mã bị loại khỏi VN30: các dự báo đã lưu của mã đó vẫn được chấm điểm khi đáo hạn. Mã mới vào rổ cần đủ lịch sử mới được phân tích.
7. Không có thành phần theo thời điểm: báo cáo cảnh báo thiên lệch do chỉ xét các mã hiện tại.
8. Nguồn miễn phí giới hạn tần suất: lần nạp lịch sử đầu được phép chậm, nhưng chạy hằng ngày vẫn đạt thời hạn ở FR-002.
9. Đổi kho lưu trữ (nếu có): số bản ghi trước và sau bằng nhau, nội dung mọi dự báo đã lưu không đổi.
10. Chạy đánh giá trên 30 mã mà chưa đăng ký thí nghiệm mới: hệ thống từ chối.
11. Đếm chuỗi phiên cho SC-001: phiên thiếu dự báo mà không có lý do, phải can thiệp tay hoặc vượt ngưỡng làm chuỗi đếm lại từ đầu. Phiên thiếu dự báo nhưng có lý do cho từng dự báo thì không làm đứt chuỗi.

---

### US2 – Biết dự báo có sinh lời sau chi phí không (P1)

**Là** người phân tích, **tôi muốn** đặt quy tắc mua bán theo dự báo và nhận báo cáo lợi nhuận, rủi ro so với mua và giữ, **để** biết có nên mở rộng tiếp hay phải sửa phương pháp trước.

*Vì sao P1:* kết quả này quyết định hướng đi của cả phase.

**Yêu cầu – cách khớp lệnh và chi phí**

- **FR-006**: Mô phỏng theo giá gốc; tín hiệu tại phiên *t* khớp ở giá mở cửa phiên *t+1*. Quy tắc mua bán và vốn nằm trong cấu hình. Chỉ mua rồi bán, không bán khống. Thiếu sự kiện quyền thật thì được dùng lợi suất điều chỉnh, và báo cáo phải ghi rõ. (FR-105, FR-303, FR-704, F7.07)
- **FR-007**: Tính phí, thuế bán, trượt giá, lô giao dịch, biên độ, T+ và cổ tức khi đang giữ. Mọi tham số cấu hình được. Lô, biên độ, thuế và T+ phải có ngày hiệu lực kèm văn bản nguồn. (FR-705, C-05)
- **FR-019**: Báo cáo kết quả ở ít nhất ba mức chi phí. Mỗi lệnh bị giới hạn theo tỷ lệ của giá trị giao dịch bình quân. (FR-705)

**Yêu cầu – quản trị rủi ro và bộ lọc**

- **FR-017**: Có quản trị rủi ro tối thiểu: cắt lỗ theo ATR, tỷ trọng tối đa mỗi mã và mỗi ngành. Báo cáo so kết quả có và không có các quy tắc này. (FR-704)
- **FR-018**: Quy tắc mua bán không được dùng điểm tin cậy chưa hiệu chỉnh để chọn lệnh hay tăng tỷ trọng. (FR-610)
- **FR-020**: So được chiến lược có và không có bộ lọc xu hướng VN-Index. Bộ lọc nên dùng thêm độ rộng thị trường tính từ mọi cổ phiếu trong dữ liệu toàn sàn, không tính từ các mã đang theo dõi. (FR-517)

**Yêu cầu – kỷ luật thí nghiệm, báo cáo và quyết định**

- **FR-008**: Báo cáo có lợi nhuận tổng và hằng năm, Sharpe, Sortino, drawdown tối đa, tỷ lệ thắng, hệ số lợi nhuận, số lệnh, vòng quay và thời gian giữ. So với ba mốc: mua và giữ từng mã, mua và giữ cả nhóm mã, giữ VN30. Tách theo năm và theo ngành. Có khoảng tin cậy 95% cho chênh lệch so với mua và giữ. (FR-704, FR-706, FR-707)
- **FR-009**: Không dùng cửa sổ khóa chưa mở; kết quả tái lập được. (FR-702, FR-711)
- **FR-015**: Mọi quy tắc mua bán, kể cả biến thể, phải được đăng ký thí nghiệm trước khi chạy và được đếm vào số biến thể đã thử. (FR-1110)
- **FR-016**: Sau mô phỏng phải ghi quyết định theo bảng dưới. Quy tắc quyết định này phải vào sổ thí nghiệm trước lần mô phỏng đầu tiên. (FR-704, `requirements.md` mục 11)

Quy tắc quyết định dùng lợi nhuận hằng năm **sau chi phí** của chiến lược khung 5 phiên, so với mua và giữ cùng các mã, trên các cửa sổ dùng lại được:

| Chênh lệch so với mua và giữ | Bước tiếp theo |
|---|---|
| Bằng 0 hoặc âm | Dừng mở rộng, sửa phương pháp phân tích rồi đánh giá lại |
| Dương, khoảng tin cậy 95% còn chứa 0 | Được mở rộng ra 30 mã để có thêm mẫu; không được kết luận là có lời |
| Dương, khoảng tin cậy 95% nằm hoàn toàn trên 0 | Được mở rộng ra 30 mã |

Quyết định chỉ dựa trên **một cấu hình chính**, đăng ký trước lần mô phỏng đầu tiên:

- **Chiến lược:** khung 5 phiên, mức chi phí giữa, có quản trị rủi ro, không có bộ lọc VN-Index.
- **Mốc so:** mua và giữ cả nhóm mã, chia đều vốn, cùng vốn ban đầu và cùng mức chi phí.

Kết quả của các cấu hình khác chỉ để tham khảo, không làm đổi quyết định.

Bảng trên áp dụng cho việc mở từ 5 lên 30 mã. Nếu chạy lại trên 30 mã mà chênh lệch bằng 0 hoặc âm thì:

- vẫn theo dõi 30 mã để tích lũy dự báo thật;
- ghi kết luận “chưa hơn mua và giữ sau chi phí”;
- sửa phương pháp trước khi thử quy tắc mua bán mới.

Kết quả này không chặn nghiệm thu Phase 4.

**Điều phải xong trước lần mô phỏng đầu tiên**

- Đối chiếu ngày hiệu lực của lô, biên độ, thuế và T+ với văn bản gốc. Hai mốc đang biết nhưng **chưa đối chiếu**: thời gian cổ phiếu về được rút ngắn từ cuối tháng 8/2022; lô ở HOSE tăng từ 10 lên 100 từ đầu năm 2021.
- Plan đề xuất con số cho mức cắt lỗ, tỷ trọng tối đa, ba mức chi phí và giới hạn thanh khoản; các số này được đăng ký cùng thí nghiệm.
- Kiểm các ngày thiếu giá của quỹ `E1VFVN30`, nếu dùng quỹ này làm mốc thay chỉ số VN30.

**Tiêu chí chấp nhận – khớp lệnh**

1. Tín hiệu mua tại phiên *t*: lệnh khớp ở giá mở cửa phiên *t+1*.
2. Giá mở cửa ở trần khi mua, hoặc ở sàn khi bán: lệnh không khớp, có ghi lý do.
3. Cổ phiếu chưa về mà có tín hiệu bán: chưa được bán.
4. Dự báo giảm: chỉ thoát vị thế hoặc đứng ngoài, không có vị thế bán khống nào.
5. Vốn không đủ mua một lô theo quy định của ngày đó: bỏ lệnh và ghi lại.
6. Hai lệnh nằm ở hai phía của một ngày đổi quy tắc giao dịch: mỗi lệnh dùng đúng quy tắc của ngày khớp.
7. Lệnh vượt giới hạn thanh khoản: giảm khối lượng hoặc bỏ lệnh, có ghi lý do.
8. Giữ cổ phiếu qua ngày chia cổ tức và có sự kiện thật: tiền hoặc số cổ phiếu được cộng đúng. Nếu chỉ có hệ số suy ra: dùng lợi suất điều chỉnh và báo cáo ghi rõ là gần đúng.

**Tiêu chí chấp nhận – quản trị rủi ro**

9. Giá chạm mức cắt lỗ khi cổ phiếu đã về: bán theo quy tắc cắt lỗ và ghi lý do.
10. Giá mở cửa đã nhảy qua mức cắt lỗ: khớp ở giá mở cửa, không khớp ở mức cắt lỗ.
11. Cần cắt lỗ nhưng cổ phiếu chưa về, hoặc giá mở cửa ở sàn: chờ phiên bán được đầu tiên và ghi khoản lỗ thực tế.
12. Giữ cổ phiếu qua ngày không hưởng quyền: mức cắt lỗ được chỉnh theo hệ số giá của ngày đó, không phát sinh cắt lỗ giả.
13. Trong một ngày giá chạm cả mức cắt lỗ lẫn mức có lợi: tính theo trường hợp xấu hơn.
14. Lệnh mua làm vượt tỷ trọng tối đa của mã hoặc ngành: giảm khối lượng hoặc bỏ lệnh, có ghi lý do.

**Tiêu chí chấp nhận – thí nghiệm và báo cáo**

15. Quy tắc mua bán chưa đăng ký thí nghiệm, hoặc dùng điểm tin cậy chưa hiệu chỉnh: hệ thống từ chối chạy.
16. Chạy thêm một biến thể: số biến thể đã thử tăng đúng một và hiện trong báo cáo.
17. Chạy lại cùng thí nghiệm, dữ liệu và cấu hình: kết quả giống hệt.
18. Mô phỏng đòi dữ liệu thuộc cửa sổ khóa chưa mở: hệ thống từ chối.
19. Mở báo cáo: có đủ chỉ số, mốc so sánh và khoảng tin cậy ở FR-008, kết quả ở ít nhất ba mức chi phí, và các giả định đơn giản hóa.
20. Báo cáo có hai phép so: có và không có quản trị rủi ro; có và không có bộ lọc xu hướng VN-Index.
21. Thiếu chỉ số VN30: dùng quỹ `E1VFVN30` và ghi rõ đây là quỹ, không phải chỉ số. Quỹ thiếu giá ở ngày cần so: ghi rõ khoảng thiếu, không tự điền.
22. Mô phỏng trên 5 mã xong: quyết định theo FR-016 được ghi bằng văn bản, khớp với một dòng trong bảng và chỉ dựa trên cấu hình chính đã đăng ký.
23. Làm US2 trước khi Phase 3 nghiệm thu: cơ sở dữ liệu thật không thay đổi sau khi chạy.
24. Các cấu hình cho kết quả rơi vào những dòng khác nhau của bảng: quyết định theo cấu hình chính; báo cáo ghi rõ các kết quả còn lại chỉ để tham khảo.
25. Chạy lại trên 30 mã cho chênh lệch bằng 0 hoặc âm: báo cáo ghi kết luận “chưa hơn mua và giữ sau chi phí”, và danh sách theo dõi vẫn giữ 30 mã.

---

### US3 – Chứng minh hệ thống mở rộng được (P3)

**Là** người phát triển, **tôi muốn** thêm một nguồn dữ liệu mới và một phương pháp phân tích mới chỉ bằng module và cấu hình, **để** chắc rằng việc bổ sung sau này không làm hỏng phần đang chạy.

*Vì sao P3:* đây là mục tiêu G-04, cần kiểm chứng trên hệ thống đã đầy đủ.

**Yêu cầu**

- **FR-010**: Thêm 1 nguồn dữ liệu và 1 phương pháp phân tích mới chỉ cần module và cấu hình; có bằng chứng phần lõi không đổi. (G-04, FR-1002, F10.04)

**Tiêu chí chấp nhận**

1. Khai báo nguồn mới và phương pháp mới trong cấu hình: cả hai chạy được, danh sách thay đổi không có file lõi nào.
2. Chạy bộ kiểm tra chung với phần bổ sung: đạt mà không sửa bộ kiểm tra.
3. Gỡ phần bổ sung khỏi cấu hình: hệ thống chạy như trước khi thêm.

---

### US4 – Thử phương pháp chủ quan một cách công bằng (P5, có thể bỏ)

**Là** người phân tích, **tôi muốn** thử Elliott Wave hoặc một phương pháp chủ quan khác dưới dạng thử nghiệm, **để** quyết định giữ hay bỏ dựa trên bằng chứng.

*Vì sao P5:* giá trị chưa được chứng minh. Ba phương pháp thêm gần nhất (khối lượng, mô hình nến, định lượng) đều chưa đủ bằng chứng là có ích. Bỏ story này không ảnh hưởng nghiệm thu.

**Yêu cầu**

- **FR-011**: Phương pháp chủ quan, nếu có, được đánh dấu thử nghiệm, mặc định tắt, không nằm trong lõi, qua cùng kiểm tra và đánh giá như phương pháp khác, và có quyết định giữ hoặc bỏ. (FR-519, F5.11)

**Tiêu chí chấp nhận**

1. Dùng cấu hình mặc định: phương pháp thử nghiệm bị tắt và không ảnh hưởng dự báo.
2. Bật phương pháp thử nghiệm: nó qua cùng bộ kiểm tra và có báo cáo đánh giá như các phương pháp khác.
3. Đánh giá xong: quyết định giữ hay bỏ và lý do được ghi vào tài liệu.

---

### US5 – Không phát hành khi chưa đủ điều kiện (P4)

**Là** chủ hệ thống, **tôi muốn** hệ thống chỉ cho người khác xem kết quả khi mọi điều kiện đã được xác nhận, **để** tránh rủi ro pháp lý và tránh làm người xem hiểu sai hiệu quả.

*Vì sao P4:* phát hành là mục tiêu cuối cùng, chỉ có ý nghĩa khi các phần trước đã xong.

**Yêu cầu**

- **FR-012**: Chế độ công khai mặc định tắt. Hệ thống từ chối khởi động ở chế độ này khi danh sách kiểm tra chưa đủ xác nhận có tên người ký. (FR-807, C-07, F8.06)
- **FR-013**: Danh sách kiểm tra gồm sáu mục (FR-610, FR-807, NFR-11, R-14):
  - (a) kết luận rà soát pháp lý;
  - (b) nguồn dữ liệu cho phép phân phối lại kết quả;
  - (c) xác thực, phân quyền nhiều người dùng, giới hạn truy cập;
  - (d) tuyên bố miễn trừ và điều khoản song ngữ đã duyệt;
  - (e) ít nhất 250 phiên dự báo thật, và hiệu quả chỉ trình bày từ dự báo thật;
  - (f) xác suất hiển thị đã được hiệu chỉnh.
- **FR-014**: Người ngoài không được duyệt, khôi phục, promotion hay xem cấu hình và bí mật. (NFR-07, FR-1005)

Cách đếm 250 phiên ở mục (e): đếm số phiên có dự báo thật của đầu ra chính, không đếm lại khi đổi mô hình hay thêm mã. Vì dự báo cũ có thể đến từ mô hình khác hoặc chỉ từ 5 mã pilot, phần hiệu quả phải tách theo phiên bản mô hình và ghi số phiên của từng mã.

**Tiêu chí chấp nhận**

1. Cấu hình mặc định: chế độ công khai tắt.
2. Thiếu bất kỳ mục nào trong sáu mục, hoặc mục đó chưa có bằng chứng, tên người xác nhận và ngày: hệ thống từ chối khởi động ở chế độ công khai và nêu mục thiếu.
3. Chưa đủ 250 phiên dự báo thật, hoặc xác suất chưa hiệu chỉnh: vẫn bị từ chối dù đã có người ký.
4. Nguồn dữ liệu đang dùng cấm phân phối lại: cổng không đạt cho tới khi đổi nguồn.
5. Đủ điều kiện (kiểm thử bằng dữ liệu giả), người ngoài truy cập: phải đăng nhập, chỉ thấy phần được phép, và mọi trang đều có tuyên bố miễn trừ.
6. Người ngoài thử duyệt, khôi phục, promotion, xem cấu hình hoặc bí mật: đều bị từ chối.
7. Xem hiệu quả ở chế độ công khai: chỉ thấy kết quả dự báo thật kèm khoảng tin cậy. Không có kết quả backtest hay mô phỏng trình bày như hiệu quả thực.
8. Đổi mô hình hoặc thêm mã: số phiên dự báo thật đã đếm không bị đặt về 0. Phần hiệu quả tách theo phiên bản mô hình và ghi số phiên của từng mã.

250 phiên là khoảng một năm giao dịch. Mức này chưa đủ để chứng minh một lợi thế nhỏ.

## Ngoài phạm vi

- Tự động đặt lệnh.
- Quản trị danh mục thật và tư vấn cá nhân hóa. Quy tắc cắt lỗ và tỷ trọng ở US2 chỉ là giả lập trên quá khứ, không phải lời khuyên đầu tư.
- Dữ liệu trong phiên.
- Bán khống.
- Mở rộng ra rổ ngoài VN30.
- Việc phát hành thật. Spec này chỉ đặt cổng.
- Chọn và mua nguồn dữ liệu có giấy phép. Phát hành gần như chắc chắn cần việc này, nhưng đây là quyết định riêng của chủ dự án vì trái với ràng buộc miễn phí của PoC (C-04).

## Open questions

Không còn câu hỏi mở.
