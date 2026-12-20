# Hợp đồng kết quả backtest

Mỗi lần chạy ghi vào `data/artifacts/backtests/<run_id>/`:

| File | Nội dung |
|---|---|
| `forecasts.parquet` | Mọi dự báo, nhãn thực tế và dự báo của từng baseline |
| `metrics.json` | Chỉ số và kết luận cho máy đọc |
| `report.md` và `figures/*.png` | Báo cáo cho người đọc, xem được khi không có mạng |
| `config.yaml` | Cấu hình đã hợp nhất |

`result_hash` là mã băm của đúng các phần sau:

- Nội dung `forecasts.parquet`, trừ `run_id`.
- Bốn khóa của `metrics.json`: `data_hash`, `windows` (chỉ `id`, `start`, `end`, `actual_sessions`), `horizons`, `next_step`.

Các khóa khác không được băm, vì chúng có thể đổi dù kết quả không đổi. Ví dụ: `n_variants` tăng khi thử thêm một cấu hình khác, `warnings` đổi khi mở một cửa sổ khóa. `n_variants_total` và `next_step_reason` cũng không được băm. `raw_files_until` chỉ có trong báo cáo.

Trên cùng một máy, hai lần chạy cùng cấu hình, khoảng cửa sổ, dữ liệu, code và seed phải có cùng `result_hash`, kể cả khi giữa hai lần có backtest khác. Hệ điều hành khác nhau có thể lệch ở chữ số cuối, nên không so mã băm giữa hai máy.

## Báo cáo phải có

Thiếu mục nào là lỗi kiểm thử.

1. **Kết luận** cho từng khung, kèm bước tiếp theo theo quy tắc của h5.
2. **Hai chỉ số chính** so với từng baseline: giá trị, chênh lệch, khoảng tin cậy 95%, số mẫu hiệu dụng, số cửa sổ mà mô hình tốt hơn.
3. **Từng cửa sổ, từng năm và từng mã**, gồm độ dài thực của cửa sổ.
4. **Chỉ số khác:** độ chính xác ba lớp và Brier, kèm khoảng tin cậy 95% theo từng mã và gộp; precision, recall, F1; bảng nhầm lẫn; log-loss; biểu đồ độ tin cậy kèm ECE (sai lệch trung bình giữa điểm tin cậy và tỷ lệ đúng); tỷ lệ đúng theo mức tin cậy.
5. **Nhóm chắc chắn và không chắc chắn**, ghi rõ chỉ để tham khảo.
6. **Dữ liệu:** khoảng ngày của từng mã, phiên thiếu, phiên quy đổi, chỗ lệch so với CafeF, số sự kiện đã xác minh và chưa xác minh của từng mã, phân phối nhãn theo mã, khung và năm, phần thiếu (VN30).
7. **Khối cảnh báo** (không tắt được), xem bên dưới.
8. **Thông tin chạy lại:** `run_id`, hai mã phiên bản, `data_hash`, `raw_files_until`, git commit và có thay đổi chưa commit không, seed, phiên bản thư viện, lệnh chạy lại.
   - Lệnh chạy lại có dạng `sa backtest --config <thư mục kết quả>/config.yaml --experiment <id> --from <ngày đầu> --to <ngày cuối>`.
   - Lệnh này **không bao giờ** có `--open-holdout`, kể cả khi lần gốc đã mở một cửa sổ khóa. Cửa sổ đó nay là `consumed` nên chạy lại được. Nếu lặp lại `--open-holdout` thì sẽ mở mất cửa sổ khóa kế tiếp.
9. **Tuyên bố miễn trừ** song ngữ Việt – Anh.

Tỷ lệ đúng hướng luôn đi kèm độ phủ và tỷ lệ nền. Cửa sổ không có dự báo tăng hoặc giảm thì ghi “không tính được”.

## Khối cảnh báo

- Năm mã được chọn từ VN30 hiện tại, nên quá khứ có thể trông đẹp hơn thực tế.
- Ba trong năm mã là ngân hàng, bốn trong năm thuộc ngành tài chính; không suy rộng cho toàn VN30.
- Dữ liệu chỉ từ CafeF, chưa đối chiếu với nguồn độc lập.
- Số sự kiện doanh nghiệp chưa xác minh: giá dùng hệ số của CafeF, khối lượng không được điều chỉnh ở các ngày đó.
- Số cửa sổ khóa đã mở và còn lại.
- Số biến thể đã thử trên các cửa sổ dùng lại: của thí nghiệm này và của toàn dự án.
- Ngưỡng hoặc `seed` khác với bản đã đăng ký, hoặc ghi rõ là không có.
- Mã bị bỏ qua hoặc bị lỗi kèm lý do, hoặc ghi rõ là đủ mọi mã.
- Điểm tin cậy chưa hiệu chỉnh; Brier chỉ để tham khảo.

## Cách ra kết luận

Với mỗi khung và mỗi baseline, có hai khoảng tin cậy 95%:

- `A`: độ chính xác cân bằng của mô hình trừ của baseline đó.
- `B`: tỷ lệ đúng hướng trừ tỷ lệ nền. Khoảng này dùng chung cho mọi baseline.

| Kết luận | Điều kiện |
|---|---|
| `better` – tốt hơn | Cận dưới của cả `A` và `B` > 0 |
| `not_better` – không tốt hơn | Cận trên của `A` hoặc `B` < 0 |
| `inconclusive` – chưa đủ dữ liệu | Mọi trường hợp còn lại, gồm cả khi không tính được `B` |

Kết luận chung của một khung: `better` khi tốt hơn mọi baseline; `not_better` khi không tốt hơn ít nhất một baseline; còn lại là `inconclusive`.

Các baseline: `random`, `majority`, `persistence`, `buy_hold`, `climatology`. Hai baseline `majority` và `climatology` luôn chọn cùng một nhãn nên có cùng kết luận; báo cáo ghi rõ điều này. `climatology` là mốc cho Brier.

**Khi nào có bước tiếp theo.** `next_step` chỉ có giá trị khi lần chạy đạt cả hai điều kiện:

- Đủ mọi mã trong cấu hình, không mã nào bị bỏ qua hoặc lỗi.
- Đủ mọi cửa sổ bắt đầu trước `locked_from` (mặc định là 16 cửa sổ).

Thiếu một điều kiện thì `next_step` là `null`, và `next_step_reason` nêu lý do. Kết luận từng khung vẫn được tính trên dữ liệu đã chạy.

**Lần mở cửa sổ khóa** chỉ gồm cửa sổ vừa mở, nên luôn có `next_step` là `null`. Báo cáo ghi rõ: “chỉ để xác nhận; một cửa sổ có ít mẫu nên khoảng tin cậy rất rộng”.

## Khung của `metrics.json`

```json
{
  "run_id": "…", "result_hash": "…", "data_hash": "…", "experiment_id": "…", "n_variants": 3, "n_variants_total": 7,
  "windows": [{"id": "2017H1", "start": "…", "end": "…", "actual_sessions": 121, "status": "reusable"}],
  "horizons": {
    "h5": {
      "n": 9963, "n_effective": 2557, "coverage": 0.7,
      "balanced_accuracy": {"value": 0.0, "ci": [0.0, 0.0]},
      "accuracy": {"value": 0.0, "ci": [0.0, 0.0]},
      "brier": {"value": 0.0, "ci": [0.0, 0.0]},
      "log_loss": 0.0, "ece": 0.0,
      "directional": {"hit_rate": 0.0, "base_rate": 0.0, "diff": 0.0, "ci": [0.0, 0.0]},
      "baselines": {"majority": {"diff": 0.0, "ci": [0.0, 0.0], "windows_better": 0, "verdict": "inconclusive"}},
      "verdict": "inconclusive",
      "by_window": {}, "by_year": {}, "by_symbol": {}, "by_certainty": {},
      "label_distribution": {"MBB": {"2017": {"UP": 0, "SIDEWAYS": 0, "DOWN": 0}}}
    }
  },
  "next_step": "collect_live_forecasts", "next_step_reason": null,
  "warnings": [], "disclaimer": {"vi": "…", "en": "…"}
}
```

Các con số trên chỉ minh họa định dạng. `next_step` là `phase_2_full`, `revise_analyzers`, `collect_live_forecasts` hoặc `null`.

Mỗi mục trong `by_symbol` cũng có khoảng tin cậy cho độ chính xác ba lớp và Brier (F7.02).

`label_distribution` là số nhãn thực tế theo mã và năm của ngày dự báo, chỉ đếm các dự báo được chấm điểm. Mục này giúp thấy lớp nào bị lệch quá nhiều (F6.01 bước 5).

## Dữ liệu được phép dùng

- Dự báo tại *t* chỉ dùng giá và sự kiện đến *t*.
- Baseline học tại mốc *T* chỉ dùng nhãn có phiên đích ≤ *T* − khoảng cách an toàn (`embargo`). `persistence` dùng nhãn có phiên đích ≤ *t*.
- Không đọc giá của cửa sổ còn khóa, kể cả để tính nhãn. Dữ liệu bị cắt tại ngày cuối của cửa sổ cuối cùng được chạy, **trước khi** đưa vào engine, nên lỗi ở bước sau cũng không làm lộ dữ liệu. Nhờ điểm cắt này, chạy lại một khoảng cũ vẫn cho cùng kết quả sau khi có cửa sổ khóa được mở.
- Chuỗi giá để tính nhãn cũng chỉ được điều chỉnh bằng sự kiện đến ngày cắt. Không đọc bảng `adjusted_bars`, vì bảng này dùng mọi sự kiện đến nay.
