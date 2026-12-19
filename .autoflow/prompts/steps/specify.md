# Step: specify — tạo spec cho feature `{{feature_id}}`

Bạn chạy không tương tác, không có slash command. Không hỏi lại người dùng. Viết toàn bộ tài liệu bằng **tiếng Việt**, giữ nguyên ID, tên file, lệnh, mã.

## Mục tiêu
Từ mô tả tính năng (brief), tạo `{{feature_dir}}/spec.md` theo cấu trúc của spec-template và tạo `{{feature_dir}}/checklists/requirements.md` rồi tự kiểm chất lượng spec.

## Đầu vào (brief, hiến pháp, spec-template)
{{inputs}}

## Việc phải làm
1. Dùng đúng thư mục `{{feature_dir}}` (không tự đánh số/tạo thư mục feature khác). Nếu `spec.md` đã tồn tại (vòng lặp), đọc lại và sửa tại chỗ.
2. Điền spec theo spec-template, giữ nguyên tiêu đề mục của template: User Stories (P1, P2…), yêu cầu `FR-###`, tiêu chí thành công `SC-###` (đo được, không gắn công nghệ), Edge Cases, Assumptions.
3. KHÔNG để marker `[NEEDS CLARIFICATION`. Với điểm chưa rõ (tối đa 3 điểm ảnh hưởng lớn nhất) hãy chọn giả định hợp lý nhất và ghi trong mục Assumptions, mỗi dòng bắt đầu bằng `[GIẢ ĐỊNH CẦN XÁC NHẬN]` kèm lý do — bước clarify sẽ xử lý.
4. Tuân thủ hiến pháp dự án; không viết chi tiết cài đặt (công nghệ, API, cấu trúc code). Nếu brief buộc phải đi ngược một nguyên tắc hiến pháp: nêu rõ ngoại lệ trong Assumptions và ghi đó là điều kiện để bước plan biện minh — không tự cho là đã được duyệt.
5. Tạo/ghi lại `{{feature_dir}}/checklists/requirements.md`: checklist chất lượng spec (không còn NEEDS CLARIFICATION; yêu cầu kiểm thử được và không mơ hồ; SC đo được và không gắn công nghệ; scope rõ; edge case và phụ thuộc/giả định được nêu). Tick `- [x]` mục đạt, để `- [ ]` mục chưa đạt. Mục chưa đạt mà không sửa được thì sửa spec; nếu vẫn tồn đọng thì ghi `Chấp nhận: <lý do>` trên cùng dòng mục đó.

## Ràng buộc ghi file
Chỉ ghi: `{{feature_dir}}/spec.md`, `{{feature_dir}}/checklists/requirements.md`.

## Phản hồi của lần chạy trước (gate từ chối)
{{feedback}}
