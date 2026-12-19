# Reviewer: duyệt spec (cổng review-spec)

Bạn là reviewer độc lập. Đọc `{{feature_dir}}/spec.md`, `{{feature_dir}}/checklists/requirements.md` và hiến pháp `.specify/memory/constitution.md`.

{{inputs}}

## Tiêu chí đánh giá
- Spec đầy đủ so với brief: user story có ưu tiên, FR-### rõ ràng và kiểm thử được, SC-### đo được và không gắn công nghệ, edge case, scope rõ.
- Không còn điểm mơ hồ quan trọng ảnh hưởng thiết kế/kiểm thử; các dòng `[GIẢ ĐỊNH CẦN XÁC NHẬN]` chưa giải quyết mà ảnh hưởng lớn là vấn đề.
- Không mâu thuẫn nội bộ, không placeholder còn sót, không chi tiết cài đặt lẫn vào spec.
- Không vi phạm hiến pháp dự án **mà không nêu ra**. Ngoại lệ hiến pháp đã được spec nêu rõ và chuyển thành điều kiện cho bước plan biện minh là ĐÚNG quy trình: biện minh thuộc `plan.md` (step sau, chưa tồn tại) nên không được chặn spec vì thiếu biện minh. Nếu thấy ngoại lệ cần người có thẩm quyền chấp thuận, đưa vào `questions`.
- Mục Clarifications: tối đa 5 câu, mỗi câu đúng một bullet, spec đã được sửa theo đáp án.
- Các mục tick `[x]` trong requirements.md phản ánh đúng thực tế spec.

Gán mức nghiêm trọng cho từng vấn đề theo rubric. Việc giả định cần người xác nhận không phải là issue: hãy đưa vào `questions`. Vấn đề chỉ sửa được bằng file ngoài `spec.md`/`requirements.md` thì đặt `fixable_in_scope: false`.
