# Khảo sát nguồn dữ liệu bổ sung (US4)

Ngày 2026-12-26, task T240.

**Kết luận: chưa có nguồn nào được xác nhận.** Step viết code không có công cụ truy cập web nên không kiểm chứng được nguồn nào. Theo quy tắc của T240, mục chưa kiểm chứng được coi như không có nguồn. Vì vậy chưa viết adapter nguồn thật (T270 bỏ qua), và `data_source.extra` tắt mặc định.

## Kết quả từng loại dữ liệu

| Dữ liệu | Có nguồn miễn phí? | Có ngày công bố? | Giới hạn truy cập |
|---|---|---|---|
| Khối ngoại mua, bán ròng theo mã | Chưa xác nhận | Không cần, dữ liệu theo phiên | Chưa xác nhận |
| Tự doanh mua, bán ròng theo mã | Chưa xác nhận | Không cần, dữ liệu theo phiên | Chưa xác nhận |
| Giao dịch thỏa thuận theo mã | Chưa xác nhận | Không cần, dữ liệu theo phiên | Chưa xác nhận |
| Độ rộng toàn sàn (số mã tăng, giảm, đứng giá) | Chưa xác nhận | Không cần, dữ liệu theo phiên | Chưa xác nhận |
| Lợi nhuận và vốn chủ sở hữu theo quý | Chưa xác nhận | **Chưa xác nhận; bắt buộc phải có** | Chưa xác nhận |

Ý tưởng cần kiểm: file giá CafeF đang dùng chứa mọi mã trên sàn, nên có thể tự đếm số mã tăng và giảm mà không cần nguồn mới. Ý tưởng này chưa được thử.

## Một nguồn phải đạt những gì

1. Miễn phí, và điều khoản sử dụng cho phép tải tự động để dùng cá nhân.
2. Số liệu quý có ngày công bố thật. Ngày kết thúc quý không thay được, vì dùng nó là nhìn trước tương lai.
3. Có đủ lịch sử để backtest. Phương pháp `fundamental` cần ít nhất 8 quý liền nhau.
4. Độ rộng phải tính trên toàn sàn, không tính từ 5 mã của dự án.

## Khi đã có nguồn

1. Viết adapter theo cổng `ExtraDataSource` trong `core/ports.py`; cách khai báo ở [docs/plugins.md](../../docs/plugins.md).
2. Chạy bộ test chung `tests/contract/test_extra_data_source.py` trên adapter đó với phản hồi mẫu.
3. Bật `data_source.extra` và đặt `source`.
4. Đưa `market_context` hoặc `fundamental` vào một challenger, không bật thẳng ở cấu hình gốc.

## Vì sao lưu lợi nhuận và vốn, không lưu P/E, P/B, EPS

`features.md` (F1.07, F5.10) nhắc đến các chỉ số trên mỗi cổ phiếu. Những chỉ số này bị lệch khi chia tách hoặc trả cổ phiếu thưởng. Hệ thống lưu `net_profit` và `equity`, rồi so giá điều chỉnh chia lợi nhuận bốn quý với lịch sử của chính mã đó. Khi công ty phát hành thêm để huy động vốn, kết quả chỉ là gần đúng.
