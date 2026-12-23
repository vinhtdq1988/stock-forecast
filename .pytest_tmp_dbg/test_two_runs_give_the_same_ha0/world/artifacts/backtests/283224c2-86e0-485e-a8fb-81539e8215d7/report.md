# Báo cáo backtest

- Thí nghiệm: `exploration`
- Thời điểm chạy: 2026-12-20 10:00
- Cửa sổ đã chạy: 2020-01, 2020-02

## 1. Kết luận

| Khung | Số dự báo được chấm | Kết luận |
|---|---|---|
| h5 (5 phiên) | 64 | inconclusive – chưa đủ dữ liệu |
| h20 (20 phiên) | 34 | not_better – không tốt hơn |

**Bước tiếp theo** (theo khung h5): tiếp tục thu thập dự báo thật (`collect_live_forecasts`).

Cách đọc: `better` là tốt hơn mọi baseline (cách đoán đơn giản dùng làm mốc) ở cả độ chính xác cân bằng và tỷ lệ đúng hướng; `not_better` là kém hơn rõ ràng ở ít nhất một; `inconclusive` là chưa đủ dữ liệu để kết luận.

## 2. Hai chỉ số chính

Khoảng tin cậy 95% tính bằng block bootstrap: lấy lại mẫu theo từng đoạn ngày liên tiếp. Độ chính xác cân bằng là trung bình tỷ lệ đúng của ba lớp tăng, đi ngang, giảm.

### Khung h5 (5 phiên)

- Độ chính xác cân bằng của mô hình: **42.9% (khoảng tin cậy 95%: 33.3% đến 50.0%)**.
- Số mẫu hiệu dụng: 42 trên 64 dự báo; 32 phiên được chấm, bằng 6 đoạn 5 phiên không chồng.

| Đúng hướng | Độ phủ | Tỷ lệ nền | Chênh lệch | Khoảng tin cậy 95% |
|---|---|---|---|---|
| 39.7% | 98.4% | 31.4% | +8.3 điểm % | +0.2 điểm % đến +17.2 điểm % |

| Baseline | Độ chính xác cân bằng của baseline | Mô hình trừ baseline | Khoảng tin cậy 95% | Cửa sổ tốt hơn | Kết luận |
|---|---|---|---|---|---|
| random | 33.2% | +9.7 điểm % | -2.1 điểm % đến +16.1 điểm % | 1/2 | inconclusive – chưa đủ dữ liệu |
| majority | 15.8% | +27.0 điểm % | +12.0 điểm % đến +37.4 điểm % | 2/2 | better – tốt hơn |
| persistence | 43.2% | -0.3 điểm % | -10.1 điểm % đến +10.8 điểm % | 1/2 | inconclusive – chưa đủ dữ liệu |
| buy_hold | 33.3% | +9.5 điểm % | +0.0 điểm % đến +16.7 điểm % | 1/2 | inconclusive – chưa đủ dữ liệu |
| climatology | 15.8% | +27.0 điểm % | +12.0 điểm % đến +37.4 điểm % | 2/2 | better – tốt hơn |

### Khung h20 (20 phiên)

- Độ chính xác cân bằng của mô hình: **29.6% (khoảng tin cậy 95%: 29.6% đến 29.6%)**.
- Số mẫu hiệu dụng: không tính được trên 34 dự báo; 17 phiên được chấm, bằng 1 đoạn 20 phiên không chồng.

| Đúng hướng | Độ phủ | Tỷ lệ nền | Chênh lệch | Khoảng tin cậy 95% |
|---|---|---|---|---|
| 47.1% | 100.0% | 51.2% | -4.2 điểm % | -4.2 điểm % đến -4.2 điểm % |

| Baseline | Độ chính xác cân bằng của baseline | Mô hình trừ baseline | Khoảng tin cậy 95% | Cửa sổ tốt hơn | Kết luận |
|---|---|---|---|---|---|
| random | 25.0% | +4.7 điểm % | +4.7 điểm % đến +4.7 điểm % | 1/1 | not_better – không tốt hơn |
| majority | 1.9% | +27.8 điểm % | +27.8 điểm % đến +27.8 điểm % | 1/1 | not_better – không tốt hơn |
| persistence | 41.7% | -12.0 điểm % | -12.0 điểm % đến -12.0 điểm % | 0/1 | not_better – không tốt hơn |
| buy_hold | 33.3% | -3.7 điểm % | -3.7 điểm % đến -3.7 điểm % | 0/1 | not_better – không tốt hơn |
| climatology | 1.9% | +27.8 điểm % | +27.8 điểm % đến +27.8 điểm % | 1/1 | not_better – không tốt hơn |

`majority` và `climatology` luôn chọn cùng một nhãn nên có cùng kết luận. `climatology` là mốc cho Brier.

## 3. Từng cửa sổ, từng năm và từng mã

### Khung h5 (5 phiên)

| Cửa sổ | Số phiên thật | Số dự báo | Độ chính xác cân bằng | Baseline cao nhất | Đúng hướng | Độ phủ | Tỷ lệ nền |
|---|---|---|---|---|---|---|---|
| 2020-01 | 17 | 34 | 33.3% | 35.6% | 23.5% | 100.0% | 23.2% |
| 2020-02 | 20 | 30 | 46.7% | 49.3% | 58.6% | 96.7% | 40.9% |

| Năm | Số dự báo | Độ chính xác cân bằng | Baseline cao nhất | Đúng hướng | Độ phủ | Tỷ lệ nền |
|---|---|---|---|---|---|---|
| 2020 | 64 | 42.9% | 43.2% | 39.7% | 98.4% | 31.4% |

| Mã | Số dự báo | Độ chính xác cân bằng | Baseline cao nhất | Đúng hướng | Độ phủ | Tỷ lệ nền |
|---|---|---|---|---|---|---|
| AAA | 32 | 44.4% | 33.3% | 19.4% | 96.9% | 13.3% |
| BBB | 32 | 33.3% | 36.9% | 59.4% | 100.0% | 57.7% |

![Khung h5 (5 phiên)](figures/windows_h5.png)

![Khung h5 (5 phiên)](figures/years_h5.png)

### Khung h20 (20 phiên)

| Cửa sổ | Số phiên thật | Số dự báo | Độ chính xác cân bằng | Baseline cao nhất | Đúng hướng | Độ phủ | Tỷ lệ nền |
|---|---|---|---|---|---|---|---|
| 2020-01 | 17 | 34 | 29.6% | 41.7% | 47.1% | 100.0% | 51.2% |

| Năm | Số dự báo | Độ chính xác cân bằng | Baseline cao nhất | Đúng hướng | Độ phủ | Tỷ lệ nền |
|---|---|---|---|---|---|---|
| 2020 | 34 | 29.6% | 41.7% | 47.1% | 100.0% | 51.2% |

| Mã | Số dự báo | Độ chính xác cân bằng | Baseline cao nhất | Đúng hướng | Độ phủ | Tỷ lệ nền |
|---|---|---|---|---|---|---|
| AAA | 17 | 33.3% | 44.8% | 5.9% | 100.0% | 5.9% |
| BBB | 17 | 88.2% | 100.0% | 88.2% | 100.0% | 88.2% |

![Khung h20 (20 phiên)](figures/windows_h20.png)

![Khung h20 (20 phiên)](figures/years_h20.png)

## 4. Chỉ số khác

Ba lớp là tăng (`UP`), đi ngang (`SIDEWAYS`), giảm (`DOWN`). Brier và log-loss càng nhỏ càng tốt. ECE là sai lệch trung bình giữa điểm tin cậy và tỷ lệ đúng.

### Khung h5 (5 phiên)

| Phạm vi | Độ chính xác ba lớp | Brier |
|---|---|---|
| Gộp | 39.1% (khoảng tin cậy 95%: 25.0% đến 51.6%) | 0.860 (khoảng tin cậy 95%: 0.688 đến 1.054) |
| AAA | 18.8% (khoảng tin cậy 95%: 6.2% đến 31.2%) | 1.045 (khoảng tin cậy 95%: 0.913 đến 1.163) |
| BBB | 59.4% (khoảng tin cậy 95%: 37.4% đến 81.2%) | 0.675 (khoảng tin cậy 95%: 0.391 đến 0.963) |
| Baseline `climatology` (gộp) | — | 0.692 |

| Lớp | Precision | Recall | F1 | Số nhãn thực |
|---|---|---|---|---|
| UP | 50.0% | 28.6% | 36.4% | 14 |
| SIDEWAYS | 0.0% | 0.0% | 0.0% | 29 |
| DOWN | 38.2% | 100.0% | 55.3% | 21 |

Bảng nhầm lẫn (hàng là nhãn thực, cột là nhãn dự báo):

| Thực \ Dự báo | UP | SIDEWAYS | DOWN |
|---|---|---|---|
| UP | 4 | 1 | 9 |
| SIDEWAYS | 4 | 0 | 25 |
| DOWN | 0 | 0 | 21 |

- Log-loss: 1.416
- ECE: 0.363

Tỷ lệ đúng theo mức tin cậy:

| Nhóm điểm tin cậy | Số dự báo | Điểm trung bình | Tỷ lệ đúng |
|---|---|---|---|
| 0.3 – 0.4 | 1 | 33.3% | 0.0% |
| 0.4 – 0.5 | 7 | 47.1% | 57.1% |
| 0.5 – 0.6 | 7 | 55.8% | 71.4% |
| 0.6 – 0.7 | 10 | 65.2% | 10.0% |
| 0.7 – 0.8 | 25 | 74.8% | 36.0% |
| 0.8 – 0.9 | 14 | 85.1% | 42.9% |

![Biểu đồ độ tin cậy, khung h5 (5 phiên)](figures/reliability_h5.png)

### Khung h20 (20 phiên)

| Phạm vi | Độ chính xác ba lớp | Brier |
|---|---|---|
| Gộp | 47.1% (khoảng tin cậy 95%: 47.1% đến 47.1%) | 0.795 (khoảng tin cậy 95%: 0.795 đến 0.795) |
| AAA | 5.9% (khoảng tin cậy 95%: 5.9% đến 5.9%) | 1.415 (khoảng tin cậy 95%: 1.415 đến 1.415) |
| BBB | 88.2% (khoảng tin cậy 95%: 88.2% đến 88.2%) | 0.174 (khoảng tin cậy 95%: 0.174 đến 0.174) |
| Baseline `climatology` (gộp) | — | 0.819 |

| Lớp | Precision | Recall | F1 | Số nhãn thực |
|---|---|---|---|---|
| UP | 0.0% | 0.0% | 0.0% | 8 |
| SIDEWAYS | không tính được | 0.0% | 0.0% | 8 |
| DOWN | 50.0% | 88.9% | 64.0% | 18 |

Bảng nhầm lẫn (hàng là nhãn thực, cột là nhãn dự báo):

| Thực \ Dự báo | UP | SIDEWAYS | DOWN |
|---|---|---|---|
| UP | 0 | 0 | 8 |
| SIDEWAYS | 0 | 0 | 8 |
| DOWN | 2 | 0 | 16 |

- Log-loss: 1.346
- ECE: 0.341

Tỷ lệ đúng theo mức tin cậy:

| Nhóm điểm tin cậy | Số dự báo | Điểm trung bình | Tỷ lệ đúng |
|---|---|---|---|
| 0.4 – 0.5 | 1 | 47.5% | 0.0% |
| 0.5 – 0.6 | 3 | 52.2% | 66.7% |
| 0.6 – 0.7 | 4 | 68.1% | 75.0% |
| 0.7 – 0.8 | 10 | 75.8% | 40.0% |
| 0.8 – 0.9 | 12 | 85.0% | 58.3% |
| 0.9 – 1.0 | 4 | 90.5% | 0.0% |

![Biểu đồ độ tin cậy, khung h20 (20 phiên)](figures/reliability_h20.png)

## 5. Nhóm chắc chắn và không chắc chắn

Phần này **chỉ để tham khảo**: không dùng để kết luận. Mọi chỉ số ở trên đã gồm cả dự báo “không chắc chắn”.

| Khung | Nhóm | Số dự báo | Độ chính xác cân bằng | Đúng hướng | Độ phủ | Tỷ lệ nền |
|---|---|---|---|---|---|---|
| h5 | chắc chắn | 50 | 40.7% | 44.0% | 100.0% | 38.2% |
| h5 | không chắc chắn | 14 | 46.7% | 23.1% | 92.9% | 15.9% |
| h20 | chắc chắn | 24 | 33.3% | 58.3% | 100.0% | 58.3% |
| h20 | không chắc chắn | 10 | 25.0% | 20.0% | 100.0% | 44.0% |

## 6. Dữ liệu

Số liệu tính đến ngày cuối của cửa sổ cuối cùng được chạy. “Phiên thiếu” là ngày giao dịch không có giá; “Phiên quy đổi” là phiên được quy đổi từ chuỗi điều chỉnh của nguồn.

| Mã | Từ ngày | Đến ngày | Phiên thiếu | Phiên quy đổi | Lệch so với CafeF | Đã xác minh | Chưa xác minh |
|---|---|---|---|---|---|---|---|
| AAA | 2019-01-02 | 2020-02-28 | 0 | 0 | 0 | 0 | 0 |
| BBB | 2019-01-02 | 2020-02-28 | 0 | 0 | 0 | 0 | 0 |

Phần dữ liệu còn thiếu:

- Chỉ số VN30 chưa có trong dữ liệu; phương pháp và báo cáo chỉ dùng VNINDEX.
- Chưa có dữ liệu khối ngoại, cơ bản và tin tức; Phase 1 chỉ dùng giá và khối lượng.

Phân phối nhãn thực tế (chỉ đếm dự báo được chấm):

| Khung | Mã | Năm | UP | SIDEWAYS | DOWN |
|---|---|---|---|---|---|
| h5 | AAA | 2020 | 12 | 18 | 2 |
| h5 | BBB | 2020 | 2 | 11 | 19 |
| h20 | AAA | 2020 | 8 | 8 | 1 |
| h20 | BBB | 2020 | 0 | 0 | 17 |

## 7. Cảnh báo

- 2 mã được chọn từ VN30 hiện tại, nên quá khứ có thể trông đẹp hơn thực tế.
- 1 trong 2 mã là ngân hàng, 2 trong 2 mã thuộc ngành tài chính; không suy rộng cho toàn VN30.
- Dữ liệu chỉ từ CafeF, chưa đối chiếu với nguồn độc lập.
- Số sự kiện doanh nghiệp chưa xác minh: 0 sự kiện. Giá dùng hệ số của CafeF, khối lượng không được điều chỉnh ở các ngày đó.
- Số cửa sổ khóa: đã mở 0, còn lại 2.
- Số biến thể đã thử trên các cửa sổ dùng lại — của thí nghiệm này: 1; của toàn dự án: 1.
- Ngưỡng và `seed` so với bản đã đăng ký: Không có khóa nào khác.
- Đủ mọi mã trong cấu hình, không mã nào bị bỏ qua hoặc lỗi.
- Điểm tin cậy chưa được hiệu chỉnh, chưa phải xác suất; Brier chỉ để tham khảo.

## 8. Thông tin chạy lại

- `run_id`: `283224c2-86e0-485e-a8fb-81539e8215d7`
- `result_hash`: `a1623e6ea065a1e975f7c6492a2581074221e79588efc051c2c32ed81b130321`
- `config_version`: `0b55cc94ea0e`; `model_spec_version`: `8dd4c08db081`
- `data_hash`: `a74da523ef17b7dd347b2fecb9a629c0f986dae2bc6a8d36858e4c5fca4c48e2`
- `raw_files_until`: `2026-12-19T22:00:00+07:00`
- git commit: `dd68d773ca3e66d6a3a596e52a0b15f6b95c0cde`, có thay đổi chưa commit
- seed: 20261219
- Thư viện: pandas 3.1.2, numpy 2.5.5, pyarrow 26.0.1, pydantic 2.14.4, TA-Lib 0.8.4, matplotlib 3.11.2

Lệnh chạy lại (không mở thêm cửa sổ khóa nào):

```text
sa backtest --config "D:/my_owner_workspace/stock-analysis/.pytest_tmp_dbg/test_two_runs_give_the_same_ha0/world/artifacts/backtests/283224c2-86e0-485e-a8fb-81539e8215d7/config.yaml" --experiment exploration --from 2020-01-01 --to 2020-02-29
```

## 9. Tuyên bố miễn trừ

> Kết quả của hệ thống là thông tin tham khảo dựa trên thống kê quá khứ, không phải khuyến nghị đầu tư và không đảm bảo lợi nhuận.
>
> The results of this system are reference information based on past statistics. This is not investment advice and it does not guarantee any profit.
