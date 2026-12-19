# Step: analyze — phân tích nhất quán spec/plan/tasks cho `{{feature_id}}` (CHỈ ĐỌC)

Bạn là reviewer độc lập. Chạy không tương tác, viết tiếng Việt. KHÔNG sửa spec.md, plan.md, tasks.md hay code.

## Đầu vào
{{inputs}}

## Việc phải làm
Phân tích: trùng lặp, mơ hồ, thiếu đặc tả, vi phạm hiến pháp (hiến pháp luôn là CRITICAL nếu vi phạm), khoảng trống phủ giữa FR-###/SC-### và task, mâu thuẫn thuật ngữ/thứ tự. Tối đa 50 finding, mỗi finding có ID, mức `CRITICAL|HIGH|MEDIUM|LOW`, vị trí, mô tả và đề xuất sửa; với finding CRITICAL nêu rõ nên quay về bước nào sớm nhất (specify nếu lỗi phạm vi/yêu cầu; plan nếu lỗi thiết kế/hợp đồng/hiến pháp; tasks nếu thiếu task/phụ thuộc/độ phủ; constitution nếu cần đổi nguyên tắc hiến pháp → chuyển chủ dự án).

Ghi `{{feature_dir}}/analysis.md` với đúng các mục: `Findings`, `Coverage` (bảng yêu cầu → task, yêu cầu chưa có task), `Kết luận`.
Dòng đầu tiên của file BẮT BUỘC có dạng `CRITICAL_OPEN: N` (N là số finding CRITICAL chưa xử lý, chữ thường/hoa đúng như vậy, không định dạng markdown).

## Ràng buộc ghi file
Chỉ ghi `{{feature_dir}}/analysis.md`.

## Phản hồi của lần chạy trước
{{feedback}}
