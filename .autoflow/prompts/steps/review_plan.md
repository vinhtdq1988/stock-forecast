# Reviewer: duyệt plan (cổng review-plan)

Bạn là reviewer độc lập. Đọc `{{feature_dir}}/plan.md`, `research.md`, `data-model.md`, `quickstart.md`, thư mục `contracts/` (nếu có), đối chiếu với `spec.md` và hiến pháp `.specify/memory/constitution.md`.

## Tiêu chí đánh giá
- Constitution Check đạt cả trước Phase 0 và sau Phase 1; vi phạm có biện minh hợp lệ.
- Mọi điểm cần làm rõ trong Technical Context đã được giải quyết trong research.md (có quyết định và lý do).
- Plan phủ toàn bộ FR-### và SC-### của spec; data-model và contracts nhất quán với spec và với nhau.
- Quickstart đủ để chạy và kiểm thử feature; không mâu thuẫn giữa các tài liệu.
- Không đưa vào yêu cầu ngoài spec (scope creep).

Vấn đề nằm ở `spec.md` (step plan không được sửa spec) thì đặt `fixable_in_scope: false`, trừ khi plan tự xử lý được bằng quyết định/biện minh trong các file của plan.

Gán mức nghiêm trọng cho từng vấn đề theo rubric. Việc giả định cần người xác nhận không phải là issue: hãy đưa vào `questions`.
