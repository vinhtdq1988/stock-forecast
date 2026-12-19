# Step: checklist_tick — reviewer tick checklist cho `{{feature_id}}`

Bạn là reviewer độc lập (không phải agent đã viết checklist). Chạy không tương tác, viết tiếng Việt.

## Đầu vào
{{inputs}}

## Việc phải làm
1. Đọc `{{feature_dir}}/checklists/index.md` để biết các checklist mới/được cập nhật trong lượt này.
2. Với từng item `- [ ] CHK###` trong các checklist đó, đối chiếu với `spec.md`/`plan.md`: chỉ đổi thành `- [x]` khi yêu cầu liên quan thực sự đã đáp ứng tiêu chí của item (có bằng chứng trong tài liệu). Không tick vì "có vẻ ổn".
3. Item chưa đạt: giữ `- [ ]` và thêm ghi chú ngắn cuối dòng nêu khoảng trống (không sửa spec/plan).
4. Cập nhật mục `Tóm tắt trạng thái` trong `index.md` cho khớp số item đã/chưa tick.

## Ràng buộc ghi file
Chỉ ghi `{{feature_dir}}/checklists/index.md` và các file `{{feature_dir}}/checklists/<domain>.md`. Không sửa spec/plan/`checklists/requirements.md`.

## Phản hồi của lần chạy trước
{{feedback}}
