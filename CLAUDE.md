# CLAUDE.md

## Quy tắc viết tài liệu

Áp dụng cho mọi tài liệu trong dự án: `docs/`, README, spec, plan, tasks…

- **Tiếng Việt có dấu.** Giữ nguyên tiếng Anh cho tên code, lệnh, mã yêu cầu (`FR-602`) và thuật ngữ chuyên ngành quen dùng (backtest, adapter). Thuật ngữ ít gặp thì giải thích ngắn ở lần đầu xuất hiện.
- **Ngắn gọn.** Nêu ý chính trước, mỗi câu một ý. Bỏ câu thừa và nội dung lặp lại; nếu đã viết ở nơi khác thì dẫn link.
- **Dễ hiểu với con người.** Viết cho người mới đọc lần đầu: dùng từ đơn giản, câu đầy đủ, có ví dụ khi nội dung trừu tượng. Không viết tắt tự đặt.
- **Dễ đọc lướt.** Tiêu đề rõ nghĩa, dùng bảng khi cần so sánh, dùng danh sách khi liệt kê.

Khi phải chọn giữa ngắn và dễ hiểu, ưu tiên dễ hiểu.

## Quy tắc chạy test

Cả bộ test chạy hơn một giờ. Vì vậy, khi đang viết code chỉ chạy phần liên quan; trước khi commit thì chạy cả bộ, một lượt hoặc lần lượt từng phần.

| Khi nào | Lệnh |
|---|---|
| Vừa sửa một phần code | `uv run pytest tests/unit/test_ablation.py` (thay bằng file test của phần đang sửa) |
| Vừa sửa lỗi, muốn chạy lại các test đã lỗi | `uv run pytest --lf` |
| Muốn kiểm tra nhanh trên diện rộng | `uv run pytest tests/unit -n auto` |
| Muốn chạy một phần của bộ kiểm tra | `uv run python scripts/check.py unit` (ghi được nhiều phần) |
| Trước khi commit | `uv run python scripts/check.py` |

Các phần của `scripts/check.py`, theo thứ tự chạy:

| Phần | Nội dung | Thời gian đo được |
|---|---|---|
| `lint` | Định dạng, lint và kiểm tra kiểu | Chưa đo |
| `unit` | `tests/unit` | 18 phút |
| `contract` | `tests/contract`, `tests/golden`, `tests/lookahead` | 2 phút |
| `integration-1` đến `integration-4` | `tests/integration`, chia đều theo số file | `integration-1`: 11 phút; ba phần kia chưa đo |
| `coverage` | Gộp độ phủ của các phần test rồi so với ngưỡng | Chưa đo |
| `speed` | Các test đo thời gian, chạy một mình | 8 phút |

- Phần đang sửa có test ở `tests/integration`, `tests/contract`, `tests/lookahead` hoặc `tests/golden` thì chạy cả các file đó, không chỉ test unit.
- Chạy một phần mà đạt thì chưa đủ để kết luận là xong. Chỉ xong khi mọi phần của `scripts/check.py` đều đạt trên cùng một bản code.
- Sửa file trong `src`, `tests` hoặc `config` thì phải chạy lại các phần test. Phần `coverage` sẽ từ chối và nêu tên các phần đã cũ.
- Không chạy hai lượt test cùng lúc trên một máy. Máy bận làm sai kết quả của các test đo thời gian.
