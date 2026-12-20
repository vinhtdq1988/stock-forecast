# Lịch sử thay đổi

Số phiên bản theo `version` trong `pyproject.toml`.

## 0.1.0 – 2026-12-20

Bản đầu tiên: PoC dự báo xu thế cho 5 mã MBB, SSI, STB, VCB, VNM (Phase 1).

### Có gì

- **Dữ liệu:** tải hoặc nạp tay file CafeF, lưu nguyên bản, dựng lại được từ file gốc (`sa ingest`, `sa reprocess`).
- **Chất lượng:** phát hiện phiên thiếu và giá bất thường; điều chỉnh giá theo sự kiện doanh nghiệp; suy ra sự kiện còn thiếu (`sa quality`, `sa adjust`).
- **Dự báo:** 10 dự báo mỗi phiên từ ba phương pháp kỹ thuật, kèm lý do, lưu lại không sửa được (`sa analyze`).
- **Chạy tự động:** chạy sau mỗi phiên bằng Windows Task Scheduler, theo dõi phiên bị lỡ (`sa run`, `sa schedule`, `sa health`).
- **Kiểm định:** backtest so với năm baseline, có cửa sổ dữ liệu khóa và sổ thí nghiệm (`sa experiment`, `sa backtest`, `sa report`).
- **Mở rộng:** thêm phương pháp, chỉ báo hoặc nguồn giá bằng plugin, không sửa lõi (`sa plugins list`, `sa indicators list`).

### Giới hạn đã biết

- Chỉ có một nguồn dữ liệu là CafeF, chưa đối chiếu với nguồn độc lập.
- Sự kiện doanh nghiệp chưa nhập tay được suy ra từ CafeF và ghi là “chưa xác minh”.
- Chạy tự động chỉ có trên Windows.
- Trạng thái nghiệm thu từng tiêu chí ở [acceptance.md](specs/001-trend-forecast-poc/checklists/acceptance.md).
