# Step: checklist_generate — sinh checklist chất lượng yêu cầu cho `{{feature_id}}`

Chạy không tương tác, viết tiếng Việt (giữ nguyên ID, tên file, lệnh, mã).

## Đầu vào (yêu cầu lĩnh vực, spec, plan, hiến pháp, checklist-template)
{{inputs}}

## Mục tiêu
Mỗi lượt gọi xử lý **một** lĩnh vực chưa có checklist trong `checklist-request.md` (tối đa 3 lĩnh vực/feature). Checklist là "unit test cho yêu cầu": kiểm chất lượng *yêu cầu* (đầy đủ, rõ ràng, nhất quán, đo được, bao phủ), KHÔNG kiểm tra hành vi code.

## Việc phải làm
1. Đọc `{{feature_dir}}/checklists/index.md` nếu đã có để biết các lĩnh vực đã xử lý.
2. Nếu `checklist-request.md` ghi "Không cần" hoặc mọi lĩnh vực đã có checklist: không tạo checklist mới, chỉ bảo đảm `index.md` tồn tại và phản ánh đúng.
3. Ngược lại chọn lĩnh vực kế tiếp, tạo hoặc nối tiếp `{{feature_dir}}/checklists/<domain>.md` (slug tiếng Anh không dấu, khác `requirements` và `index`). Mỗi item dạng `- [ ] CHK### <câu hỏi về chất lượng yêu cầu> [Completeness|Clarity|Consistency|Measurability|Coverage, Spec §.../FR-###/Gap]`; số CHK nối tiếp file cũ; ≥80% item có tham chiếu truy vết; mọi item ở trạng thái `[ ]`.
4. Cập nhật `{{feature_dir}}/checklists/index.md` với các mục bắt buộc đúng tiêu đề: `Danh sách checklist` (mỗi checklist: file, lĩnh vực, số item) và `Tóm tắt trạng thái` (số item đã/chưa tick, lĩnh vực còn lại).

## Ràng buộc ghi file
Chỉ ghi `{{feature_dir}}/checklists/index.md` và các file `{{feature_dir}}/checklists/<domain>.md`. KHÔNG sửa `checklists/requirements.md`, `spec.md`, `plan.md`.

## Phản hồi của lần chạy trước
{{feedback}}
