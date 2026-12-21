# Hợp đồng: `sa evaluate`

Chấm các dự báo đã đáo hạn và lưu kết quả. Cũng chạy tự động sau bước phân tích của `sa run daily` và `sa run auto`.

## Lệnh

```
sa evaluate [--symbols all|AAA,BBB] [--date YYYY-MM-DD] [--rescore] [--config PATH] [--json]
```

| Tùy chọn | Mặc định | Ý nghĩa |
|---|---|---|
| `--symbols` | `all` | Chỉ chấm các mã này |
| `--date` | Ngày có giá mới nhất | Ngày dữ liệu để xét đáo hạn |
| `--rescore` | tắt | Chấm lại cả dự báo đã có kết quả; chỉ ghi dòng thay thế khi kết quả khác |
| `--config` | `config/default.yaml` | File cấu hình |
| `--json` | tắt | In khung JSON thay cho chữ |

Lệnh giữ khóa chạy (`run.lock`), nên không chạy song song với `sa run`. Khóa đang bị giữ thì thoát với mã 3.

## Mã thoát

| Mã | Ý nghĩa |
|---|---|
| 0 | Xong. Dự báo chờ dữ liệu, không chấm được hoặc nghi vấn **không** làm mã thoát đổi |
| 1 | Một phần: có mã bị lỗi, mã khác vẫn xong |
| 2 | Sai tham số hoặc cấu hình |
| 3 | Thất bại: mọi mã lỗi, hoặc khóa đang bị giữ |

## Khung JSON

```json
{
  "status": "ok",
  "evaluation": {"scored": 12, "pending": 4, "unevaluable": 0, "suspect": 0, "superseded": 0},
  "data_day": "2020-04-29",
  "report": "data/artifacts/reports/evaluation/<run_id>.md",
  "items": [
    {
      "symbol": "AAA", "status": "ok",
      "scored": 6, "pending": 2, "unevaluable": 0, "suspect": 0, "superseded": 0,
      "waiting": [{"forecast_id": "…", "horizon": "h5", "as_of": "2020-04-28",
                   "target_date": null, "reason": "…"}],
      "flagged": [{"horizon": "h5", "as_of": "2020-02-03", "target_date": "2020-02-10",
                   "status": "suspect", "reason": "…"}]
    }
  ],
  "errors": [], "warnings": [], "run_id": "…", "disclaimer": {"vi": "…", "en": "…"}
}
```

- `evaluation` gồm 5 số tổng. `sa run daily` và `sa run auto` cũng trả khóa này khi bước chấm điểm chạy được.
- Khi bước chấm điểm của `sa run daily` lỗi, khóa `evaluation` vắng mặt, `warnings` có câu bắt đầu bằng “Chấm điểm không chạy được”, `status` và mã thoát **không đổi**. Chạy `sa evaluate` để chấm lại.
- Cảnh báo “code chưa commit” xuất hiện khi cây làm việc bẩn và có kết quả được chấm.

## Ghi vào `pipeline_runs`

Mỗi mã một dòng `step = "evaluate"`, `target_session` là ngày dữ liệu. Khi bước chấm điểm của `sa run daily` ném lỗi trước khi chạy xong, ghi một dòng `symbol = "*"`, `status = "failed"` kèm lỗi.

## Báo cáo

`<artifacts_dir>/reports/evaluation/<run_id>.md` (mặc định `data/artifacts/reports/evaluation/`). Gồm: bảng kết quả theo mã và khung với năm baseline, mục “Không đưa vào thống kê chính”, mục “Chờ dữ liệu”, mã lỗi, cảnh báo, và tuyên bố miễn trừ. Ghi nguyên tử (file tạm rồi đổi tên). Không ghi được thì chỉ thêm cảnh báo, kết quả đã lưu vẫn còn.

## Cấu hình

```yaml
evaluation:
  revision_tolerance: 0.005   # nguồn sửa giá gốc quá mức này thì kết quả là `suspect`
```

Có thể bỏ khối này; schema dùng mặc định `0.005`.
