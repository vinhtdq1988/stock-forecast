# Step: implement — thực thi tasks.md cho `{{feature_id}}`

Chạy không tương tác, không có slash command. Tài liệu viết tiếng Việt; code/comment theo quy ước dự án và hiến pháp.

## Đầu vào (đường dẫn tài liệu cần đọc bằng công cụ đọc file)
{{inputs}}

## Việc phải làm
1. Đọc `tasks.md`, `plan.md`, `spec.md`, `data-model.md`, `research.md`, `quickstart.md`, hiến pháp và `checklists/index.md` (chỉ đọc; người đã quyết định proceed).
2. Thực thi các task chưa tick `- [ ]` theo phase và thứ tự phụ thuộc (task `[P]` có thể song song; TDD nếu có test). Trong vòng lặp converge, các task chưa tick nằm ở phase `Convergence` cuối `tasks.md` — chỉ làm những task còn `- [ ]`.
3. Sau mỗi task xong, đổi `- [ ]` thành `- [X]` trong `tasks.md` (không sửa nội dung task khác). Task không song song bị lỗi thì dừng và ghi rõ lý do trong báo cáo thay vì tick.
4. Chạy các lệnh kiểm chứng mà `quickstart.md`/`plan.md`/hiến pháp quy định (build, typecheck, test) cho thành phần bị ảnh hưởng, tại mốc hoàn thành từng nhóm task và một lần cuối lượt. Không chạy được (thiếu môi trường) thì ghi rõ, đừng bịa kết quả.
5. Không tạo file ngoài phạm vi: cache/store của trình quản lý gói (npm, pnpm, pip, …), file build tạm và log phải nằm ngoài repo hoặc trong thư mục đã có trong `.gitignore`; không đặt cache vào thư mục dự án. Ghi ngoài phạm vi sẽ làm run dừng và mất commit của step.
6. Ghi `{{feature_dir}}/implement-report.md`: các task đã làm, lệnh đã chạy + kết quả thật, test chưa chạy được và lý do.

## Ràng buộc ghi file
Chỉ ghi `tasks.md`, `implement-report.md` trong `{{feature_dir}}/` và mã nguồn/tài liệu thuộc phạm vi được phép của dự án. Không đụng spec.md/plan.md.

## Phản hồi của lần chạy trước (gate/lỗi kiểm tra)
{{feedback}}
