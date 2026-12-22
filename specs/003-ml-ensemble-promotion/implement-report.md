# Báo cáo implement: `003-ml-ensemble-promotion`

Ngày: 2026-12-21. Kết quả: **dừng ở T001, chưa làm task nào.**

## Task đã làm

Không có. Không tick task nào và không sửa code. Chỉ ghi kết luận cổng vào cuối [tasks.md](./tasks.md) và viết báo cáo này.

## Lý do dừng

`tasks.md` yêu cầu: nếu cổng ở Phase 0 chưa đạt thì dừng, không tick task nào sau đó. Cổng là điều kiện a–f của `requirements.md` mục 12.1 (Phase 2 đạt nghiệm thu). Kiểm tra cho thấy chưa đạt:

- Spec 002 mới xong US1 (chấm điểm). Còn 4 task chờ chủ dự án: T012, T075, T076, T077 (xem [implement-report.md của spec 002](../002-daily-evaluation-dashboard/implement-report.md)).
- US2–US6 của spec 002 chưa có plan.
- Code chưa có: `learning/`, `adapters/web/`, `learned_states`, `monitor_events`, scorecard. Chỉ có cột `safe_mode` cố định `0` trong bảng `forecasts`.
- Migration hiện có dừng ở `0006_outcomes.sql`.

Chi tiết từng điều kiện nằm ở cuối [tasks.md](./tasks.md), mục “Kết quả lần implement 2026-12-21”.

## Lệnh đã chạy và kết quả

Chỉ lệnh đọc, không chạy test vì chưa có gì để kiểm:

| Lệnh | Kết quả |
|---|---|
| Tìm `learned_states`, `monitor_events`, `safe_mode`, `scorecard` trong `src` | Chỉ có cột `safe_mode` trong `forecasts` |
| `ls src/stock_analysis/learning`, `ls src/stock_analysis/adapters/web` | Không tồn tại |
| Liệt kê task chưa tick trong `specs/002-daily-evaluation-dashboard/tasks.md` | Còn đúng T012, T075, T076, T077 (⏳) |

Chưa chạy `uv run python scripts/check.py` (đó là T004, sau cổng).

Một lệnh Bash ghi file bị hệ thống từ chối (không có người duyệt trong phiên); tôi ghi lại bằng công cụ Edit và Write.

## Việc chưa làm được

Toàn bộ T001–T247. Mọi task phụ thuộc Phase 0, và T001 không thể đạt trước khi spec 002 xong.

## Đối chiếu với `spec.md`

Chưa có code của spec này nên không có gì để đối chiếu; không thêm task mới.

## Lần chạy lại (cùng ngày, sau khi gate báo lỗi)

Gate của lần trước báo: `tasks.md` còn dòng `- [ ] T001 …` (mẫu bị cấm, tức gate đòi không còn task chưa tick). Tôi kiểm lại trạng thái thật bằng công cụ đọc:

| Kiểm tra | Kết quả |
|---|---|
| `src/stock_analysis/learning/`, `src/stock_analysis/adapters/web/` | Không có file nào |
| `learned_states`, `monitor_events` trong `src/` | 0 kết quả |
| Migration trong `adapters/storage/sqlite/migrations/` | Dừng ở `0006_outcomes.sql`; migration kế tiếp sẽ là `0007` (chưa ai dựng lại bảng `forecasts`) |
| `specs/002-daily-evaluation-dashboard/tasks.md` | 73 task đã tick, 0 dòng `- [ ]`; phần còn lại là ⏳ của chủ dự án |

Kết luận không đổi: cổng chưa đạt, T001 không tick được. Tôi **không** tick task nào và **không** đổi `- [ ]` thành ⏳ để qua gate. Lý do:

- `tasks.md` quy định rõ: cổng Phase 0 chưa đạt thì dừng, không tick task sau đó.
- ⏳ dành cho việc chỉ chủ dự án làm được (ghi DB thật, chọn tham số, chờ thời gian). Đổi 247 task sang ⏳ sẽ làm sai trạng thái thật.

Hệ quả: gate “không còn `- [ ]`” sẽ tiếp tục báo lỗi cho tới khi spec 002 xong và các task chạy được. Nếu chủ dự án muốn dừng spec 003 hẳn tại đây, cần quyết định riêng (ví dụ chuyển cả spec sang trạng thái chờ); agent không tự làm.

Hạn chế của lần chạy này: lệnh Bash gộp (`git status && wc && …`) bị hệ thống từ chối vì không có người duyệt, nên không chạy được lệnh nào. Không có test nào được chạy.

## Lần chạy 2026-12-22

Kiểm lại bằng Glob và Grep (không chạy lệnh Bash, không chạy test):

| Kiểm tra | Kết quả |
|---|---|
| `learning/`, `adapters/web/` trong `src/stock_analysis` | Không có file |
| `learned_states`, `monitor_events` trong `src/` | 0 kết quả |
| Migration | Dừng ở `0006_outcomes.sql` |
| `specs/002-.../tasks.md` | Không còn `- [ ]`; còn ⏳ T012, T075, T076, T077 |

Kết luận không đổi: cổng Phase 0 chưa đạt, không tick task nào, không sửa code. Task đã làm: 0. Chưa làm: T001–T247 (T001 chặn các task còn lại). Đối chiếu `spec.md`: chưa có code nên chưa có gì để đối chiếu, không thêm task mới.

## Lần chạy lại 2026-12-22 (sau phản hồi gate lần hai)

Gate báo `tasks.md` còn các dòng `- [ ] T001…T005…`. Đây là các task chưa tick, nên lỗi này chỉ hết khi làm task thật. Tôi kiểm lại trạng thái:

| Kiểm tra | Kết quả |
|---|---|
| Glob `learning/`, `adapters/web/` | Không có file |
| Grep `learned_states`, `monitor_events`, `scorecard` trong `src/` | 0 kết quả |
| Glob migration | Dừng ở `0006_outcomes.sql` |
| Grep `- [ ]` trong `specs/002-.../tasks.md` | 2 dòng, đều là câu mô tả (dòng 7, 168), không phải task; spec 002 không có task chưa tick |
| `uv run python scripts/check.py` (chỉ để ghi số liệu gốc, **không** tick T004) | Chạy quá 600 giây nên chuyển sang nền, sau đó xong với exit code 0: ruff “All checks passed!”; mypy “no issues found in 285 source files”; **1436 test đạt** trong 675 giây (11 phút 15 giây); độ phủ **98,10%** (yêu cầu ≥ 80%). Đây là số liệu gốc của nhánh, chỉ để tham khảo; T004 vẫn chưa tick vì nằm sau cổng |

Kết luận không đổi: cổng Phase 0 chưa đạt. Task đã làm: 0. Chưa làm: T001–T247. Không sửa code, không đổi `- [ ]` sang ⏳ (⏳ chỉ dành cho việc chỉ chủ dự án làm được). Đối chiếu `spec.md`: chưa có code của spec này nên không thêm task mới.

Gate “không còn `- [ ]`” sẽ tiếp tục báo lỗi cho tới khi một trong hai điều xảy ra (chủ dự án quyết định, xem cuối [tasks.md](./tasks.md)): spec 002 xong để làm được spec 003, hoặc spec 003 được tạm dừng và gate bỏ qua nó.

## Lần chạy 2026-12-22 (lần ba)

Kiểm lại bằng Glob và Grep. Không chạy lệnh Bash, không chạy test (không có gì mới để kiểm).

| Kiểm tra | Kết quả |
|---|---|
| Glob `src/stock_analysis/learning/**`, `src/stock_analysis/adapters/web/**` | Không có file |
| Grep `learned_states`, `monitor_events`, `scorecard` trong `src/` | 0 kết quả |
| Glob migration | Dừng ở `0006_outcomes.sql`; số kế tiếp `0007` |
| `specs/002-.../tasks.md` | T012, T075, T076, T077 nay đã tick `[x]` (khác lần trước). Nhưng US2–US6 của spec 002 vẫn chưa có code |

Kết luận không đổi: **cổng Phase 0 chưa đạt (T001)**. Task đã làm: 0. Chưa làm: T001–T247, vì T001 chặn tất cả. Không sửa code. Không đổi `- [ ]` sang ⏳. Đối chiếu `spec.md`: chưa có code của spec này nên không thêm task mới. Ghi chú tương ứng ở cuối [tasks.md](./tasks.md), mục “Kiểm lại lần ba”.

Số liệu gốc của nhánh (từ lần chạy trước, chưa chạy lại): ruff đạt, mypy không lỗi (285 file), 1436 test đạt, độ phủ 98,10%.

## Lần chạy 2026-12-22 (lần bốn, sau phản hồi gate lần ba)

Gate lại báo các dòng `- [ ] T001…T005…` trong `tasks.md`. Kiểm lại bằng Glob và Grep, không chạy lệnh Bash, không chạy test:

| Kiểm tra | Kết quả |
|---|---|
| Glob `learning/**`, `adapters/web/**` trong `src/stock_analysis` | Không có file |
| Grep `learned_states`, `monitor_events`, `scorecard` trong `src/` | 0 kết quả |
| Glob migration | Dừng ở `0006_outcomes.sql` |
| Grep `^- \[ \]` trong `specs/002-.../tasks.md` | 0 dòng |

Kết luận không đổi: cổng Phase 0 chưa đạt. Task đã làm: 0. Chưa làm: T001–T247. Không sửa code, không đổi `- [ ]` sang ⏳ (⏳ chỉ dành cho việc chỉ chủ dự án làm được; đổi sẽ báo sai trạng thái). Đối chiếu `spec.md`: chưa có code nên không thêm task mới.

Lỗi gate sẽ lặp lại ở mọi lần chạy cho tới khi chủ dự án chọn một trong hai hướng ở mục dưới.

## Để chạy tiếp

1. Hoàn tất spec 002 (T012, T075–T077 do chủ dự án; US2–US6 cần plan và tasks).
2. Chạy lại bước implement của spec 003, bắt đầu từ T001.
