# Step: tasks — sinh tasks.md cho `{{feature_id}}`

Chạy không tương tác, viết tiếng Việt (giữ nguyên ID, tên file, lệnh, mã).

## Đầu vào (plan, spec, data-model, research, quickstart, hiến pháp, tasks-template)
{{inputs}}

## Việc phải làm
Ghi `{{feature_dir}}/tasks.md` theo tasks-template, tổ chức theo user story:
- Heading phase theo dạng của template: `## Phase 1: Setup ...`, `## Phase 2: Foundational ...`, `## Phase 3+: <User Story>` (mỗi story độc lập kiểm thử được, theo thứ tự ưu tiên), phase cuối Polish.
- Mọi task đúng định dạng `- [ ] T### [P?] [US?] mô tả + đường dẫn file cụ thể` (T### tăng dần, ba chữ số; `[P]` chỉ khi song song được; `[US#]` cho task thuộc story). Không dùng checkbox `- [ ]` cho dòng không phải task.
- Có mục phụ thuộc/thứ tự thực hiện (Dependencies & Execution Order), ví dụ chạy song song, chiến lược MVP.
- Chỉ sinh task test khi spec hoặc yêu cầu nêu rõ.
- Nếu thiếu plan.md hoặc spec.md thì dừng và báo lỗi.

## Ràng buộc ghi file
Chỉ ghi `{{feature_dir}}/tasks.md`.

## Phản hồi của lần chạy trước
{{feedback}}
