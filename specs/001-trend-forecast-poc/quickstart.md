# Hướng dẫn kiểm chứng: PoC dự báo xu thế

Các bước dưới đây chứng minh Phase 1 chạy được từ đầu đến cuối. Chạy theo thứ tự, từ thư mục gốc của dự án. Chi tiết lệnh ở [contracts/cli.md](./contracts/cli.md).

> Các lệnh này là mục tiêu của bước triển khai. Tại thời điểm viết, chương trình chưa có.

## Chuẩn bị

- Windows 10 trở lên hoặc Linux, có [`uv`](https://docs.astral.sh/uv/) và `git`.
- Ba file CafeF của cùng một ngày trong một thư mục. Bộ ngày 18/12/2026 đang ở `data/raw/cafef/20261218/`.
- Không cần nhập sự kiện doanh nghiệp trước. `config/corporate_actions.yaml` có thể để trống.

```powershell
uv sync
uv run python scripts/check.py
uv run sa config validate
uv run sa db migrate
```

**Mong đợi:** kiểm tra định dạng, kiểu và test đều đạt; cấu hình hợp lệ; cơ sở dữ liệu được tạo.

## 1. Nạp dữ liệu (User Story 1)

```powershell
$d = "data/raw/cafef/20261218"
$files = "--file", "$d/CafeF.SolieuGD.Raw.Upto18122026.zip", "--file", "$d/CafeF.SolieuGD.Upto18122026.zip", "--file", "$d/CafeF.Index.Upto18122026.zip"
uv run sa ingest --mode backfill @files
uv run sa ingest --mode backfill @files
```

**Mong đợi:**

- Lần một: mỗi mã có ngày cuối 18/12/2026. MBB bắt đầu từ 01/11/2011 với 3.768 phiên; bốn mã còn lại dài hơn.
- Lần hai: 0 dòng mới, 0 dòng cập nhật.

## 2. Kiểm tra chất lượng và điều chỉnh giá (User Story 2)

```powershell
uv run sa adjust --suggest
uv run sa adjust
uv run sa quality
```

**Mong đợi:**

- `--suggest` liệt kê các ngày chưa xác minh. Khi chưa nhập gì, có 77 ngày từ năm 2015. Nhập thêm sự kiện thì danh sách ngắn lại.
- `sa adjust` chạy xong với mã thoát 0 dù chưa nhập sự kiện nào, và giá tự điều chỉnh từ năm 2015 lệch không quá 0,01% so với CafeF. Trước năm 2015 có thể lệch hơn một chút do làm tròn (MBB: 0,0104%).
- Báo cáo chất lượng liệt kê đúng các phiên thiếu đã biết ở [contracts/cafef-files.md](./contracts/cafef-files.md), và 6 phiên 05–12/01/2023 có dấu “quy đổi” ở cả 5 mã.
- Mọi chỗ lệch quá 0,5% và mọi sự kiện chưa xác minh đều có trong báo cáo.
- Test `tests/unit/test_adjustment_real_events.py` đạt với ít nhất 3 sự kiện thật tính tay.

**Dựng lại từ dữ liệu thô:** làm trên một cơ sở dữ liệu riêng. **Không** đổi tên hay xóa file đang dùng, vì dự báo thật, sổ thí nghiệm và lịch sử mở cửa sổ khóa chỉ nằm ở đó.

Tạo `config/rebuild-check.yaml`. Nếu có `config/local.yaml` thì chép nội dung sang trước, vì `--config` thay thế file đó:

```yaml
storage:
  db_path: data/db/rebuild_check.sqlite
```

```powershell
uv run sa db migrate --config config/rebuild-check.yaml
uv run sa reprocess --config config/rebuild-check.yaml
uv run sa adjust --config config/rebuild-check.yaml
@'
import sqlite3
db = sqlite3.connect("data/db/stock_analysis.sqlite")
db.execute("ATTACH 'data/db/rebuild_check.sqlite' AS r")
for t in ("daily_bars", "source_adjusted_bars", "index_bars", "corporate_actions", "adjusted_bars"):
    a = db.execute(f"SELECT COUNT(*) FROM (SELECT * FROM main.{t} EXCEPT SELECT * FROM r.{t})").fetchone()[0]
    b = db.execute(f"SELECT COUNT(*) FROM (SELECT * FROM r.{t} EXCEPT SELECT * FROM main.{t})").fetchone()[0]
    print(t, a + b)
'@ | uv run python -
```

**Mong đợi:** cả năm bảng in ra 0.

## 3. Dự báo một ngày (User Story 3)

```powershell
uv run sa analyze --date 2024-06-28
uv run sa analyze --date 2024-06-28
```

**Mong đợi:**

- Mỗi lần có 10 dự báo (5 mã × 2 khung), kèm vùng giá và đóng góp của ba phương pháp.
- Hai lần có cùng nội dung nhưng khác `run_id`; bản cũ còn nguyên.
- Không bản nào được đánh dấu là dự báo thật, vì ngày này đã qua.

## 4. Backtest (User Story 4)

Dòng đầu chỉ chạy một lần. Nếu `phase1-baseline` đã được đăng ký thì lệnh này bị từ chối với mã thoát 2; bạn chạy tiếp từ dòng thứ hai.

```powershell
uv run sa experiment new --id phase1-baseline --hypothesis "Ba phương pháp kỹ thuật dự báo h5 tốt hơn mọi baseline" --criteria "Theo quy tắc quyết định ở requirements.md mục 11"
uv run sa backtest --experiment phase1-baseline
uv run sa backtest --experiment phase1-baseline
uv run sa experiment edit phase1-baseline --criteria "khác"
```

**Mong đợi:**

- Hai lần chạy có cùng `result_hash`, mỗi lần dưới 15 phút.
- Báo cáo có 16 cửa sổ từ 2017 đến 2024, đủ các mục ở [contracts/backtest-report.md](./contracts/backtest-report.md), và ghi 4 cửa sổ khóa chưa mở.
- Lệnh `edit` bị từ chối với mã thoát 2.
- Kết luận có thể là bất kỳ loại nào trong ba loại. Đây không phải điều kiện đạt hay trượt.

**Không** chạy `--open-holdout` để thử, vì mỗi lần mở là dùng mất một cửa sổ. Hành vi này được kiểm bằng test tự động trên dữ liệu mẫu.

## 5. Thêm phương pháp mới (User Story 5)

```powershell
uv run pytest tests/integration/test_plugin_extension.py tests/lookahead
```

**Mong đợi:** phương pháp giả chỉ gồm một module và một đoạn cấu hình, và có tham gia dự báo. Phương pháp cố tình nhìn trước tương lai bị phát hiện.

## 6. Chạy tự động

Tải tự động đã bật sẵn và lịch nghỉ 2027 đã có trong cấu hình. Chỉ cần cài lịch một lần, rồi xem trạng thái:

```powershell
uv run sa schedule install
uv run sa schedule status
uv run sa health
```

**Mong đợi sau mỗi phiên, trước 09:00 phiên kế tiếp:** `sa health` báo phiên gần nhất có 10/10 dự báo thật, hoặc nêu lý do cho từng dự báo bị thiếu.

**Nghiệm thu SC-011:** sau 10 phiên liên tiếp, `sa health --since <ngày bắt đầu>` có đủ 10 phiên và không phiên nào thiếu ghi nhận.

Gỡ lịch bằng `uv run sa schedule remove`.

## Đối chiếu tiêu chí thành công

| Tiêu chí | Kiểm ở |
|---|---|
| SC-001, SC-002, SC-003 | Bước 1 và 2 |
| SC-004, SC-008 | Bước 3; test tích hợp của `sa run daily` |
| SC-005, SC-006, SC-009 | Bước 4; đo tốc độ bằng `uv run python scripts/benchmark_backtest.py` |
| SC-007, SC-010 | Bước 5 |
| SC-011 | Bước 6 |
