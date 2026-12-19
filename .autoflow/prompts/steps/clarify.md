# Step: clarify — làm rõ spec `{{feature_id}}` (mỗi lượt gọi xử lý TỐI ĐA MỘT câu)

Chạy không tương tác, viết tiếng Việt (giữ nguyên ID, tên file, lệnh, mã).

## Đầu vào
{{inputs}}

## Mục tiêu
Phát hiện điểm mơ hồ/thiếu quan trọng nhất còn lại trong `{{feature_dir}}/spec.md` và giải quyết **một** điểm mỗi lượt, bằng đáp án đề xuất tốt nhất của bạn (người sẽ duyệt ở cuối).

## Việc phải làm
1. Đọc `spec.md`. Ưu tiên các dòng `[GIẢ ĐỊNH CẦN XÁC NHẬN]` trong Assumptions, sau đó quét theo taxonomy: phạm vi, mô hình dữ liệu, luồng người dùng, phi chức năng, tích hợp, edge case, thuật ngữ, tiêu chí hoàn thành.
2. Đếm số bullet hiện có trong mục `## Clarifications` (các `### Session YYYY-MM-DD`). Nếu đã đủ 5 câu thì KHÔNG thêm câu mới; chỉ sửa theo phản hồi bên dưới.
3. Nếu còn điểm mơ hồ quan trọng: chọn đúng một điểm, nêu câu hỏi và đáp án đề xuất kèm lý do ngắn (trắc nghiệm hoặc ≤5 từ), thêm đúng **1 bullet** `- Q: ... → A: ...` vào `## Clarifications` → `### Session <ngày hôm nay, ISO>` (tạo mục nếu chưa có), rồi sửa ngay các mục liên quan của spec (yêu cầu, edge case, Assumptions; xóa tag `[GIẢ ĐỊNH CẦN XÁC NHẬN]` nếu điểm đó được giải quyết). Không để mâu thuẫn hay placeholder.
4. Nếu không còn điểm mơ hồ quan trọng và phản hồi không yêu cầu gì: không đổi file.
5. Điểm chỉ giải quyết được ở bước sau (vd. biện minh ngoại lệ hiến pháp thuộc `plan.md`, lựa chọn công nghệ): KHÔNG chờ/đòi file của bước sau; ghi rõ trong spec (Assumptions) thành điều kiện mà plan phải đáp ứng, rồi coi điểm đó đã xử lý ở bước clarify.
6. Chấm lại `{{feature_dir}}/checklists/requirements.md`: chỉ đổi dấu `[ ]`/`[x]` theo thực tế; mục tồn đọng không sửa được thì ghi `Chấp nhận: <lý do>` trên cùng dòng.

## Ràng buộc ghi file
Chỉ ghi `{{feature_dir}}/spec.md` và `{{feature_dir}}/checklists/requirements.md`.

## Phản hồi của lần chạy trước (reviewer/người)
{{feedback}}
