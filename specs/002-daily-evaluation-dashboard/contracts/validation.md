# Hợp đồng: đo phương pháp (`--ablation` và `sa sensitivity`, US5)

## Lệnh

| Lệnh | Việc |
|---|---|
| `sa experiment new ... [--analyzers a,b]` | Đăng ký thí nghiệm cùng cấu trúc mô hình. `--analyzers` đăng ký cấu trúc ứng viên mà không sửa cấu hình |
| `sa backtest --experiment ID --ablation [--analyzers a,b]` | Bỏ từng phương pháp rồi đo |
| `sa sensitivity --experiment ID --grid FILE [--metric M] [--analyzers a,b]` | Đo lưới tham số của một phương pháp |

Cả hai lệnh đo đều cần thí nghiệm đã đăng ký, chỉ dùng cửa sổ không khóa và không có `--open-holdout`. `--metric` là `balanced_accuracy` (mặc định), `brier` hoặc `hit_rate`.

Cấu trúc đang dùng phải trùng cấu trúc đã đăng ký. Ví dụ: đăng ký với `--analyzers a,b,c` thì lệnh đo cũng phải có `--analyzers a,b,c`. Thí nghiệm đăng ký trước migration `0010` không bị kiểm.

## Mã thoát

Theo `contracts/cli.md` của Phase 1. Yêu cầu hoặc cấu hình sai là `2` và **không ghi gì** vào kho: thí nghiệm `exploration`, id phương pháp lạ, cấu trúc khác bản đăng ký, lưới sai, thiếu cửa sổ.

## File lưới

```yaml
analyzer: trend          # một phương pháp đang đo
params:
  fast: [10, 20, 30]
  slow: [50, 100]
```

Bị từ chối trước khi chạy: `k` hoặc mục `labels` (đổi định nghĩa nhãn), khóa không thuộc tham số của phương pháp, giá trị trùng, lưới rỗng, giá trị không hợp lệ.

## Kết quả

Lần chạy tạo một `BacktestRun`. Thư mục lần chạy có thêm `signals.parquet`, và `ablation.md` hoặc `sensitivity.md` cùng hình. Các khóa mới của `metrics.json` nằm ở [data-model.md](../data-model.md).

`--json`: `items[0]` của `sa backtest --ablation` có thêm `ablation_path`. Của `sa sensitivity` gồm `run_id`, `experiment_id`, `windows`, `status`, `n_variants`, `n_variants_total`, `sensitivity_path`.

## Quy tắc kiểm định

- Mẫu là ngày chung của các mã. Khối dài `block_multiple` lần số phiên của khung.
- **Bỏ từng phương pháp:** Δ dương là có ích (Brier đã đổi dấu). `p` chỉ có cho độ chính xác cân bằng, tính từ bootstrap cặp.
- **Đứng một mình và mô hình nến:** `p` từ hoán vị khối.
- Mọi `p` của một lần chạy được hiệu chỉnh Holm chung. Có ý nghĩa khi `p_adj < significance.alpha`.
- Mô hình nến dưới `significance.min_occurrences` lần là “chưa đủ mẫu” và không tính vào `m`.
- Kết quả chỉ là đề xuất; hệ thống không tự bật hay tắt phương pháp.

## Cảnh báo của lưới độ nhạy

Các cửa sổ cuối (`sensitivity.oos_windows`) là ngoài mẫu. Điểm tốt nhất chỉ chọn bằng dữ liệu trong mẫu.

| Cảnh báo | Khi nào |
|---|---|
| Đỉnh nhọn | Tỷ lệ điểm cách điểm tốt nhất không quá `stable_band` nhỏ hơn `min_stable_share` |
| Trong mẫu hơn hẳn ngoài mẫu | Chênh lệch của điểm tốt nhất lớn hơn `max_is_oos_gap` |
| Quá nhiều tham số | Số tham số trong lưới chia số ngày trong mẫu lớn hơn `max_param_ratio` |
