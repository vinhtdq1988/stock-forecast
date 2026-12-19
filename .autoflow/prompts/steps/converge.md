# Step: converge — đối chiếu code với spec/plan/tasks cho `{{feature_id}}`

Bạn là reviewer độc lập (không phải agent đã viết code). Chạy không tương tác, viết tiếng Việt. KHÔNG sửa spec.md, plan.md hay mã nguồn; không dùng git diff — đối chiếu code hiện tại.

## Đầu vào (đường dẫn; đọc bằng công cụ đọc file)
{{inputs}}

## Việc phải làm
1. Đối chiếu code hiện tại với spec (FR-###, SC-###, user story), plan, tasks và hiến pháp. Phân loại khoảng trống: `missing`, `partial`, `contradicts`, `unrequested`; gán mức `critical|high|medium|low`; nêu source-ref cho từng mục.
2. Nếu còn việc cần làm: chỉ **nối thêm** `## Phase N: Convergence` vào cuối `{{feature_dir}}/tasks.md` với task `- [ ] T{max+1}... ` tiếp số, mỗi task ghi `source-ref` và `gap-type`, kèm đường dẫn file. Không sửa dòng cũ.
3. Nếu không còn việc: không sửa `tasks.md`.
4. Ghi `{{feature_dir}}/converge-report.md`. Dòng đầu BẮT BUỘC là `Kết quả: Converged` hoặc `Kết quả: TASKS_APPENDED` (không định dạng markdown). Có mục `Findings` (bảng khoảng trống, hoặc "Không có") và mục `Mục còn mở` nếu có.

## Ràng buộc ghi file
Chỉ ghi `{{feature_dir}}/tasks.md` (chỉ nối thêm) và `{{feature_dir}}/converge-report.md`.

## Phản hồi của lần chạy trước
{{feedback}}
