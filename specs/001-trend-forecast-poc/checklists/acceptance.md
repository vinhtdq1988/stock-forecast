# Kết quả nghiệm thu: PoC dự báo xu thế (Phase 1)

Nơi ghi kết quả các task kiểm tra thủ công và bằng chứng cho từng tiêu chí thành công trong [spec.md](../spec.md).

## Đối chiếu 5 mã với rổ VN30 (T315)

| Mục | Nội dung |
|---|---|
| Ngày ghi nhận | 2026-12-19 |
| Người tra cứu | Chủ dự án |
| Kết quả | Không có gì thay đổi: MBB, SSI, STB, VCB, VNM giữ nguyên |
| Việc phải làm thêm | Không. Không cần bốc lại mã theo `requirements.md` mục 12.2 |

## Tổng hợp nghiệm thu (ngày 20/12/2026)

| Tiêu chí | Kết quả | Task |
|---|---|---|
| `scripts/check.py` | Đạt trên Windows. **Chưa chạy trên Linux** | T311 |
| SC-001 | Đạt | T312 |
| SC-002 | Đạt | T312 |
| SC-003 | Đạt, kèm một hạn chế: số liệu của SSI và VCB chưa có công bố gốc đầy đủ (xem mục SC-003) | T312 |
| SC-004 | Đạt, có một lần đo vượt mốc do tải chậm | T314 |
| SC-005 | Đạt | T314 |
| SC-006 | Đạt | T313 |
| SC-007 | Đạt | T312 |
| SC-008 | Đạt một phần: code lúc chạy chưa commit | T312 |
| SC-009 | Đạt | T313 |
| SC-010 | Đạt | T312 |
| SC-011 | **Chưa kiểm**: chưa cài lịch, chưa đủ 10 phiên | T316 |

**Môi trường đo:** Windows 10, Intel i5-6200U (2 nhân, 4 luồng), RAM 11,9 GB, Python 3.13.18. Dữ liệu CafeF ngày 18/12/2026. Code là commit `6424898` cộng các thay đổi chưa commit của Phase 7 và Phase 8.

## Kiểm tra mã nguồn (T311)

| Hệ điều hành | Kết quả |
|---|---|
| Windows | ruff và mypy sạch (265 file); 1270 test đạt, 34 cảnh báo; độ phủ 98,19% (mốc 80%) |
| Linux | Chưa chạy |

- Lần chạy đầu trong ngày có 2 test lỗi (`test_show_prints_both_versions_and_hides_secrets`, `test_list_and_show`). Cả hai lỗi nằm ở test, đã được sửa trước lần chạy ghi ở trên.
- Máy này không có WSL hay Docker. Muốn xong T311 thì đẩy code lên GitHub để [check.yml](../../../.github/workflows/check.yml) chạy trên Ubuntu, rồi ghi kết quả vào bảng trên.

## Dữ liệu (T312: bước 1 và 2 của quickstart)

**Nạp (bước 1).** Trên kho trống, lần một thêm mọi phiên đến 18/12/2026, lần hai có 0 dòng mới và 0 dòng sửa. Cơ sở dữ liệu thật đã nạp từ trước nên cả hai cho 0 dòng mới.

**SC-001: ít nhất 8 năm dữ liệu, ngày thiếu được liệt kê.**

| Mã | Phiên đầu | Số phiên sau nạp | Phiên quy đổi thêm |
|---|---|---|---|
| MBB | 01/11/2011 | 3.768 | 6 |
| SSI | 15/12/2006 | 4.967 | 6 |
| STB | 12/07/2006 | 5.087 | 6 |
| VCB | 30/06/2009 | 4.353 | 6 |
| VNM | 19/01/2006 | 5.204 | 6 |

Từ năm 2015, báo cáo chất lượng (`9089d61f-0618-4b75-a4b8-22030165a6f5`) liệt kê đúng các phiên thiếu đã biết: 03/02/2025 (cả 5 mã), 17/04/2018 (STB), 14/08/2025 (VCB, VNM). Phiên quy đổi là 05–12/01/2023 ở cả 5 mã.

**SC-002: mọi chỗ lệch và sự kiện chưa xác minh đều có trong báo cáo.**

- Không có ngày nào lệch quá 0,5% so với CafeF.
- Từ 2015 có 77 ngày sự kiện chưa xác minh. Cả 77 ngày có trong báo cáo đối chiếu `8de871b8-fd8a-414e-afec-fcbb3bc981aa`.
- Giá tự điều chỉnh từ 2015 lệch cao nhất 0,0075% so với CafeF (MBB). Toàn lịch sử cao nhất 0,0104% (MBB).
- `sa adjust` và `sa quality` đều trả mã 0 khi chưa nhập sự kiện nào.

**Dựng lại từ dữ liệu thô.** Dựng trên `data/db/rebuild_check.sqlite` (đã xóa sau khi so). Năm bảng `daily_bars`, `source_adjusted_bars`, `index_bars`, `corporate_actions`, `adjusted_bars` khác bản đang dùng 0 dòng.

**SC-003: đạt (đối chiếu ngày 2026-12-21).**

- `tests/unit/test_adjustment_real_events.py` đạt: giá điều chỉnh khớp phép tính tay, và 3/4 sự kiện trong [real_events.yaml](../../../tests/fixtures/real_events.yaml) có `source_ref` là công bố chính thức.

| Sự kiện | Mức xác nhận từ công bố gốc |
|---|---|
| MBB, cổ tức cổ phiếu 35% | Đủ: tỷ lệ 35%, ngày đăng ký cuối cùng 13/07/2021 |
| VNM, cổ tức tiền 950 + 1.500 đồng | Đủ: hai mức tiền, ngày đăng ký cuối cùng 25/09/2024 |
| SSI, thưởng 6:2 và quyền mua 6:1 giá 10.000 đồng | Một phần: quyết định chỉ nêu ngày đăng ký cuối cùng 09/09/2021. Tỷ lệ và giá lấy từ báo chí |
| VCB, cổ tức cổ phiếu 49,5% | Chưa có công bố gốc, chỉ có báo chí |

- Ngày không hưởng quyền trong file là phiên liền trước ngày đăng ký cuối cùng, được suy ra, không có trong văn bản.
- Còn nợ: tìm công bố gốc có tỷ lệ của SSI và của VCB.

## Dự báo và plugin (T312: bước 3 và 5)

- `sa analyze --date 2024-06-28` chạy hai lần: mỗi lần 10 dự báo, nội dung giống hệt, khác `run_id`. Không bản nào là dự báo thật.
- **SC-007:** test trong `tests/lookahead/` đạt cho cả 22 chỉ báo và 3 phương pháp có sẵn.
- **SC-008:** cả 20 dự báo trên nối về đủ 3 tín hiệu, bản chụp cấu hình `f0a491626e1e` và mốc file gốc dùng đến. Hạn chế: dự báo ghi commit `6424898` kèm cờ “có thay đổi chưa commit”, nên chưa lấy lại được đúng code đã chạy. Hãy commit trước khi tích lũy dự báo thật.

**SC-008: ghi nhận từ Phase 9 (T345).**

- **30 dự báo hiện có không truy ngược được về code.** Gồm 10 dự báo thật của phiên 18/12/2026 và 20 dự báo thăm dò ngày 28/06/2024. Cả 30 ghi commit `6424898` kèm `code_dirty = 1`, tức code lúc chạy có thay đổi chưa commit nên không dựng lại được đúng code đã chạy. Dự báo bất biến nên không sửa; hệ thống chỉ ghi nhận hạn chế này.
- **Từ nay có cảnh báo.** Khi tạo dự báo thật từ cây làm việc chưa commit, `sa analyze`, `sa run daily` và `sa run auto` in “code chưa commit, dự báo này không truy ngược được…” (T344).
- **Việc cần làm:** dự báo thật từ phiên kế tiếp phải được tạo trên cây làm việc đã commit. Chỉ khi đó SC-008 mới đạt đủ.
- **SC-010:** `tests/integration/test_plugin_extension.py` đạt, và Phase 7 không sửa file nào trong `core/`.

## Backtest (T313)

Thí nghiệm `phase1-baseline` chưa có trong cơ sở dữ liệu thật, nên được đăng ký ngày 20/12/2026 trước backtest đầu tiên, với giả thuyết và tiêu chí đúng như bước 4 của quickstart.

| Mục | Kết quả |
|---|---|
| Lần chạy | `1caba56c-9b48-4941-aa18-57a862b1f03d` (204 giây), `86c63463-ee6c-459b-81e4-0139ad0b293e` (196 giây) |
| `result_hash` (cả hai lần) | `3c38f42c3ecc913643ff9c6486982bd7b1d12a1bf9ff3deb7e4a62ce18f49d01` |
| Cửa sổ | 16 cửa sổ, 2017H1 đến 2024H2; 4 cửa sổ khóa chưa mở |
| Kết luận h5 | `inconclusive` (chưa đủ dữ liệu) |
| Kết luận h20 | `inconclusive` (chưa đủ dữ liệu) |
| `next_step` | `collect_live_forecasts` (tiếp tục thu thập dự báo thật) |
| Sửa thí nghiệm sau khi có kết quả | Bị từ chối, mã 2 |

- **SC-006:** hai lần chạy cho kết quả giống nhau.
- **SC-009:** báo cáo so với đủ 5 baseline cho mỗi khung. Ở h5, mô hình tốt hơn 4 baseline, còn chưa rõ so với `persistence`. Ở h20 chưa rõ so với cả 5.

## Tốc độ và bộ nhớ (T314)

Các phép đo bị giới hạn vào 2 luồng CPU để gần máy 2 vCPU.

**SC-005: backtest 2015–2024, 2 tiến trình** (`scripts/benchmark_backtest.py --workers 2`)

| Chỉ số | Đo được | Mốc |
|---|---|---|
| Thời gian | 4,7 phút | 15 phút |
| Bộ nhớ lớn nhất (cộng mọi tiến trình) | 0,45 GB | 4 GB |

**SC-004: `sa run daily` cho phiên 18/12/2026** (10 dự báo từ 3 phương pháp; mốc 5 phút)

| Cách đo | Thời gian | Bộ nhớ lớn nhất |
|---|---|---|
| Cơ sở dữ liệu thật, file đã có sẵn (không tải) | 37 giây | 215 MB |
| Kho trống, có tải ba file (khoảng 87 MB), lần 1 | **13 phút 14 giây** | 217 MB |
| Kho trống, có tải ba file, lần 2 | 95 giây | 215 MB |

Ở lần 1, riêng file giá gốc 37 MB tải hết khoảng 12 phút. Tải thử lại đúng file đó ngay sau mất 9 giây, nên đây là máy chủ hoặc mạng chậm nhất thời. Hai lần đo trên kho trống gồm cả việc nạp toàn bộ lịch sử, tức nặng hơn một ngày thường.

Lần chạy trên cơ sở dữ liệu thật đã lưu 10 dự báo **thật** cho phiên 18/12/2026.

## Chạy tự động (T316)

Chưa kiểm được. `sa schedule status` báo chưa cài tác vụ. Cách làm:

1. Chạy `uv run sa schedule install` ở thư mục gốc.
2. Để máy bật và đăng nhập qua 10 phiên giao dịch.
3. Chạy `uv run sa health --since <ngày bắt đầu>` và ghi kết quả vào đây (SC-011).

## Ghi nhận thêm (không thuộc tiêu chí)

Lý do của phương pháp `momentum` có thể gây hiểu nhầm, ví dụ “Động lượng quá bán (RSI=40)” trong khi ngưỡng quá bán của RSI là 30. Tín hiệu quá bán có thể đến từ Stochastic hoặc CCI, nhưng câu chữ chỉ in RSI ([momentum.py](../../../src/stock_analysis/analyzers/momentum.py)).
