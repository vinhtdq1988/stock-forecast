# Báo cáo implement: `003-ml-ensemble-promotion`

Ngày 2026-12-26. Báo cáo này thay các báo cáo cũ; bản cũ nằm trong lịch sử git.

## Kết luận

- **Mọi task trong `tasks.md` đã xong.** Lần này sửa lỗi hiển thị ở T282 và làm các task kiểm, xác nhận còn lại.
- **US4 chưa dùng được với dữ liệu thật**, vì chưa có nguồn miễn phí nào được xác nhận. Mới chạy với nguồn mẫu trong test. Lý do ở [research.md](./research.md).
- **Cả bộ test xanh:** 3994 test đạt, 1 bỏ qua, không còn `xfail`; độ phủ phần lõi 98%. Cách chạy ở mục “Lệnh đã chạy trong lần này”.
- **Mọi phần mới có ảnh hưởng tới dự báo đều đang tắt**, nên champion không đổi. Test ghim `model_spec_version` vẫn đạt.
- **Chưa được triển khai code này lên máy chủ, cũng chưa được promotion thật.** Phase 2 chưa đạt nghiệm thu (dòng C1 trong [tasks.md](./tasks.md)). `sa run` sẽ tự nâng cơ sở dữ liệu lên schema 15.
- Chưa gửi tin thật nào, chưa chạm dữ liệu thật.

## Sửa sau khi rà soát (2026-12-26)

- **Champion phải học được đo đúng:** `sa backtest --overlay` từng đo champion `meta_model` và `regime_weighted` bằng bỏ phiếu. Nay cả hai phía dùng tham số đã học; cảnh báo suy giảm và dải kỳ vọng cũng vậy.
- **Safe mode không làm mất dự báo** của `meta_model` khi chưa có bản dự phòng.
- **Thông báo chưa gửi được** vẫn được thử lại sau khi mất mạng lâu.
- **Mã không có dự báo** vì `meta_model` chưa được duyệt nay được ghi `skipped` kèm lý do.

Cả bộ test được chạy lại sau khi sửa: 3994 đạt, 1 bỏ qua, độ phủ phần lõi 98%. Bảng “Lệnh đã chạy trong lần này” bên dưới là của lần chạy trước khi sửa.

## Đã làm trong lần chạy này

| Task | Kết quả |
|---|---|
| T282, T129 | `sa plugins list` ghi đúng kênh gửi đang bật hay tắt. Một kênh chỉ “bật” khi cả công tắc chung và công tắc của kênh đều bật. Đã sửa `cli/commands/plugins.py` và thêm file này vào [plan.md](./plan.md), vì trước đó plan thiếu |
| T059, T078, T159, T187 | Đã xác nhận test đỏ khi thiếu code, xem mục dưới |
| T082, T136, T174, T206, T239, T272 | Cả bộ test xanh; tiêu chí của từng story đã đối chiếu |
| T280 | `uv.lock` không đổi; test ghim mã champion đạt; `expected.json` chỉ khác ở `forecast.version` và các thành phần thêm mới |

### Xác nhận test đỏ khi thiếu code

Code đã có từ trước, nên việc này làm trên một bản sao: gỡ phần code của từng task rồi chạy lại test của task đó. Bản sao không gỡ gì được chạy để đối chứng, cả 767 test đều xanh.

- **T055–T058, T297–T301, T307 (T059):** đỏ vì chưa chọn champion theo phiên, chưa chạy challenger hoặc chưa có chữ ký mới.
- **T073–T075 (T078):** đỏ vì chưa có phần xét promotion và lệnh `sa promote`.
- **T152–T158, T283, T284, T286 (T159)** và **T175–T186, T289, T290 (T187):** đỏ vì thiếu đúng phần code tương ứng.
- **Không kiểm riêng được T176:** số phiên bản schema trong test nay là 15, không còn là 14. Test vẫn đỏ khi thiếu migration.

Trong các file này có vài test xanh cả khi thiếu code, vì chúng kiểm hành vi cũ. Riêng hai test của `sa promote` xanh là do kiểm quá lỏng, chỉ xét mã thoát. Hai test này nay kiểm cả nội dung lỗi và đã đỏ khi thiếu lệnh.

### Đối chiếu 10 tiêu chí của US1

| Tiêu chí | Test đạt |
|---|---|
| 1 – challenger lỗi không ảnh hưởng champion và báo cáo | `test_challenger_run.py` |
| 2, 6 – phải có thí nghiệm đã đăng ký; tối đa 3 challenger | `test_cli_challenger.py` |
| 3, 7 – chỉ tính ngày sau đăng ký; ngưỡng chặt dần | `test_comparison.py` |
| 4, 9, 10 – đủ bốn điều kiện; lưu ý h20; cảnh báo `alert` chặn | `test_promotion.py` |
| 5 – hiệu lực từ phiên kế tiếp, dự báo cũ không đổi | `test_promotion_effect.py` |
| 8 – safe mode chặn promotion và tự áp dụng | `test_promotion.py`, `test_safe_mode.py` |

### Đối chiếu 9 tiêu chí của US6

| Tiêu chí | Test đạt |
|---|---|
| 1, 2 – phát hiện suy giảm; giới hạn báo động giả | `test_sequential.py` |
| 3, 4, 5, 9 – tắt thì không gửi; không gửi trùng; kênh lỗi; lọc kênh và mức | `test_notify.py` |
| 6 – không lộ bí mật | `test_notify.py`, `test_notifier.py`, `test_logging.py` |
| 7 – nhật ký gửi | `test_repository_notifications.py` |
| 8 – tỷ lệ chạy thành công | `test_success_rate.py`, `test_health.py` |

### Đối chiếu 5 tiêu chí của US2

| Tiêu chí | Test đạt |
|---|---|
| 1 – không học từ nhãn tương lai hoặc cửa sổ khóa | `tests/lookahead/test_ml_training.py`, `test_ml_backtest.py` |
| 2 – backtest và vận hành cho cùng `state_id` | `test_learning_parity.py` |
| 3 – xác suất ba lớp và yếu tố đóng góp | `test_analyzer_ml_trend.py` |
| 4 – bản mới phải chờ duyệt | `test_ml_learn_step.py` |
| 5 – học lỗi thì giữ bản cũ, có cảnh báo | `test_ml_learn_step.py` |

### Đối chiếu 6 tiêu chí của US3

| Tiêu chí | Test đạt |
|---|---|
| 1 – một báo cáo chung cho ba cách | `test_aggregator_comparison.py` |
| 2 – không tốt hơn thì cấu hình gốc không đổi | `test_aggregator_comparison.py`: backtest không bao giờ tự đổi cấu hình hay promotion |
| 3 – chế độ thiếu mẫu dùng trọng số chung | `test_regime_weighted.py`, `test_regime_learning.py` |
| 4 – dự báo và giải thích nêu chế độ | `test_forecasting.py`, `test_explain.py` |
| 5 – chế độ không phụ thuộc dữ liệu tương lai | `tests/lookahead/test_regime.py` |
| 6 – không tính độ rộng thị trường từ 5 mã | `test_regime.py`. Hiện chưa có nguồn toàn sàn nên bỏ qua độ rộng |

### Đối chiếu 5 tiêu chí của US4

| Tiêu chí | Test đạt |
|---|---|
| 1 – không dùng số liệu quý công bố sau ngày phân tích | `tests/lookahead/test_extra_data.py` |
| 2 – không có nguồn thì có cảnh báo, pipeline không lỗi | `tests/integration/test_extra_data.py` |
| 3 – không có tín hiệu cơ bản cho h5 | `test_analyzer_fundamental.py` |
| 4 – mã ít dữ liệu thì bỏ riêng mã đó | `test_analyzer_fundamental.py` |
| 5 – không có ngày công bố thì bỏ và ghi lý do | `tests/integration/test_extra_data.py` |

### Đối chiếu 5 tiêu chí của US5

| Tiêu chí | Test đạt |
|---|---|
| 1 – dự báo cạnh kết quả thực | `test_web_history.py` |
| 2 – chênh lệch, khoảng tin cậy, số phiên shadow | `test_web_comparison.py` |
| 3, 4, 5 – đủ hai ngôn ngữ, có miễn trừ, không có thao tác duyệt | `tests/integration/test_web_app.py` |

Bảng “tiêu chí → task test” ở cuối [tasks.md](./tasks.md).

### Tiêu chí thành công của phase

| Mã | Tình trạng |
|---|---|
| SC-001 | Code và test chống rò rỉ đã có; chưa có mô hình học trên dữ liệu thật |
| SC-002, SC-004, SC-005 | Chưa nghiệm thu được, cần chạy thật nhiều phiên |
| SC-003 | Đủ trang dashboard và hai kênh gửi; chưa gửi thử tin thật |
| SC-006 | Đạt trên dữ liệu mẫu, xem “Hiệu năng”; chưa đo trên máy chủ |

### Hiệu năng (T173)

| Tình huống | Thời gian | Bộ nhớ cao nhất |
|---|---|---|
| Một ngày có 1 champion và 3 challenger, dữ liệu mẫu ngắn | 56,5 giây | 0,72 GB |
| Tái học lần đầu của **một** challenger `ml_trend`, 5 mã từ 2015, chưa có bộ đệm | 190,0 giây | 0,83 GB |

Cả hai nằm trong giới hạn 5 phút và 4 GB. Nhiều challenger học máy cùng tái học lần đầu trong một đêm có thể vượt 5 phút; trường hợp này chưa đo. Số đo lấy ngày 2026-12-26 trên code đủ sáu story, lúc máy không chạy việc khác. Khi máy bận, dòng thứ hai lên tới 239 giây.

## Lệnh đã chạy trong lần này

`ruff check`, `ruff format --check` và `mypy` đều đạt trên 609 file.

Không gọi thẳng `scripts/check.py`. Các bước của nó được chạy riêng từng phần, độ phủ được gộp lại:

| Phần | Kết quả |
|---|---|
| `tests/unit`, `tests/contract`, `tests/golden`, `tests/lookahead` | 3160 đạt, 1 bỏ qua |
| `tests/integration`, trừ các file đo thời gian | 805 đạt, 4 đỏ; chạy lại bằng `uv run` thì đạt |
| Ba file đo thời gian: challenger, chấm điểm, tái học | 8 đạt |
| `test_web_performance.py` | 10 đạt |
| Độ phủ phần lõi | 98% (ngưỡng 80%) |

Bốn test đỏ đều ở `test_cli_run.py`. Nguyên nhân là lần đầu gọi thẳng `python.exe`, nên lệnh `sa` không có trong `PATH`. Đây không phải lỗi của code.

Sau lần chạy cả bộ chỉ sửa `test_cli_promote.py`; file này đã được chạy lại và đạt.

**Một lỗi test chập chờn có thể gặp khi chạy `-n`:** `test_cafef_reader.py` đưa mốc giờ của file zip vào tên test, nên hai tiến trình có thể báo “Different tests were collected”. Gặp thì chạy lại; muốn sửa hẳn thì đặt `ids` cố định cho test đó.

## Lưu ý kỹ thuật

Của US4:

- **Chỗ lệch so với `features.md` (F1.07, F5.10):** lưu lợi nhuận và vốn chủ sở hữu thay cho EPS, P/E, P/B, để chia tách cổ phiếu không làm lệch định giá. Khi công ty phát hành thêm để huy động vốn, thứ hạng định giá chỉ là gần đúng.
- **File sửa ngoài danh sách US4 của plan:** `pipeline/backtest.py`, `pipeline/learn.py`, `pipeline/daily.py`, `pipeline/auto.py`, `core/forecasting.py`, `cli/commands/run.py`. Cả sáu có trong plan ở story khác. Thiếu chúng thì dữ liệu bổ sung không tới được backtest và bước tái học.
- Nguồn sửa số quý mà không đổi ngày công bố thì bản sửa mang ngày hệ thống nhận được. Nhờ vậy phân tích của ngày cũ không đổi.
- Dữ liệu dòng tiền và độ rộng đã lưu không bị ghi đè; nguồn sửa sau thì giữ giá trị đầu tiên.
- Dữ liệu tự doanh và thỏa thuận được lưu nhưng chưa phương pháp nào dùng.
- Bật một phương pháp mới khi chưa có dữ liệu thì `sa analyze` nêu tên phương pháp và các mã bị thiếu.
- Mọi ngưỡng của hai phương pháp là giá trị khởi điểm, chưa thử trên dữ liệu thật. Đầu ra mẫu trong `expected.json` được chép tay từ kết quả test.

Của US3:

- **Báo cáo backtest chính chưa đo cách tổng hợp mới.** Engine ghi tín hiệu khi chưa có tham số học, nên `report.md` và kết luận trong đó là kết quả của bỏ phiếu. Kết quả thật của `meta_model` và `regime_weighted` nằm ở `aggregators.md`, `learning_report.md` và phần so với champion mà cổng promotion dùng.
- Hai cách này bắt buộc bật tự học. Backtest từ chối file phủ thiếu `learning.enabled: true`.
- Khi vận hành, `meta_model` chưa có bản được duyệt cho một khung thì cả ngày đó không có dự báo, kèm lý do. Nó không tự lùi về bỏ phiếu, trừ khi đang ở safe mode mà không có bản dự phòng.
- Báo cáo chung chỉ tính các ngày mà cả ba cách đều đã có tham số học. Bỏ phiếu trong bảng này cũng được tái học theo cùng quy tắc.
- Backtest với cách tổng hợp mới chạy phần tái học ba lần nên lâu hơn. Mức chênh trên dữ liệu thật chưa đo.
- Các con số khởi điểm (biến động 20 phiên, phân vị 0,9, biên xu hướng 2%, 30 mẫu hiệu dụng mỗi chế độ) là lựa chọn ban đầu, chưa thử trên dữ liệu thật.
- Đầu ra mẫu của hai cách mới trong `expected.json` được chép tay. Số của `regime_weighted` tính tay trước rồi khớp với code. Xác suất của `meta_model` chép từ kết quả test.

Của US2:

- Đầu ra mẫu của `ml_trend` trong `tests/golden/expected.json` được chép tay từ kết quả chạy test, vì lệnh tạo file không nằm trong danh sách được phép. Golden test đã so khớp. Các dòng cũ giữ nguyên, chỉ `forecast.version` dài thêm.
- Mô hình có Brier kém hơn việc đoán theo tần suất nhãn quá 0,005 thì bị bỏ. Phép so dùng xác suất trước hiệu chỉnh, vì bộ hiệu chỉnh được khớp trên chính phần dữ liệu đó.
- Thêm mẫu câu làm mã phiên bản của bộ mẫu giải thích đổi. Giải thích đã lưu không đổi.
- Các con số khởi điểm của `MlTrendParams` (ví dụ 500 phiên huấn luyện, 250 phiên hiệu chỉnh) là lựa chọn ban đầu, chưa thử trên dữ liệu thật.

Của US6:

- **Chỉ `sa run loop` gửi thông báo.** `sa run auto`, lệnh mà lịch của Windows gọi, không gửi.
- Cảnh báo suy giảm chỉ hoạt động sau khi có backtest của champion và đã chạy `sa monitor calibrate`. Phải chạy lại lệnh này khi đổi champion.
- Baseline cố định là baseline có Brier trung bình thấp nhất trong backtest gần nhất của champion.
- Tin chắc chắn chưa gửi được thử lại: 5 lần đầu mỗi chu kỳ một lần, sau đó cách nhau ít nhất 3 giờ, cho tới khi cảnh báo đóng. Tin không rõ đã gửi hay chưa thì không gửi lại, và cảnh báo `notify_failed` được mở.
- Chi tiết cảnh báo chỉ có tiếng Việt. Phần tiếng Anh của tin nêu loại và đối tượng.
- Tỷ lệ chạy thành công chỉ tính phiên đã quá hạn hoặc đã xong. Phiên thiếu một phần dự báo tính là thất bại.

Còn lại từ US1:

- `sa backtest --overlay` chạy thêm cả champion, nên phần tính dự báo tốn khoảng gấp đôi.
- Khi bật tự học với `weighted_vote`, số so sánh backtest dùng trọng số ban đầu, chưa tính phần tự học. Số của champion cũng vậy. **Cổng promotion hiện dùng nguyên số này.** Cần quyết định trước lần promotion đầu tiên có bật tự học.
- `sa promote` không tự kiểm việc Phase 2 đã nghiệm thu hay chưa.
- Ngưỡng backtest được tính lại theo số biến thể lúc xét promotion. Thử thêm biến thể sau khi backtest có thể làm bằng chứng cũ không còn đạt.
- Khi đang có một promotion chờ hiệu lực, `sa promote` từ chối lần kế tiếp.
- `sa monitor` không kiểm việc mô hình lệch bản đã duyệt. Đây là chủ ý: khi `sa run` dừng vì lệch, `monitor` vẫn phải chạy để báo phiên bị lỡ.

## T001: kiểm cổng Phase 2

Kết quả kiểm ngày 2026-12-25, không kiểm lại trong step này. Điều kiện lấy từ [requirements.md](../../docs/requirements.md) mục 12.1. Cổng này chỉ chặn triển khai, chạy trên dữ liệu thật và promotion, không chặn viết code (mục 11 và 22).

### Trên máy này

| Điều kiện | Tìm thấy gì | Kết luận |
|---|---|---|
| (a) Ít nhất 4 nguyên lý phân tích hoạt động | Có code của 6 phương pháp; 3 đang bật, 3 đang tắt chờ ablation | Chủ dự án cần quyết định |
| (b) Có kết quả ablation và ý nghĩa thống kê | Cả 3 backtest đã lưu đều không có ablation | Chưa có bằng chứng |
| (c) Tự chạy ít nhất 14 phiên liên tục | Cả 60 bước trong `pipeline_runs` đều chạy tay | Chưa có bằng chứng |
| (d) Dashboard hoạt động | Có code; chưa kiểm trên máy chủ thật theo [operations.md](../../docs/operations.md) | Chưa nghiệm thu |
| (e) Chấm điểm và scorecard chạy mỗi ngày | Cơ sở dữ liệu ở schema 5, chưa có bảng chấm điểm | Chưa có bằng chứng |
| (f) Một chu kỳ tái học được duyệt, áp dụng, khôi phục | Chưa có bảng tái học; `learning.enabled` là `false` | Chưa có bằng chứng |

### Trên máy chủ (2026-12-25, 17:20 giờ Việt Nam)

| Điều kiện | Tìm thấy gì | Kết luận |
|---|---|---|
| (a) | Bật 3 phương pháp: `trend`, `momentum`, `volatility_breakout` | Chưa đủ 4 |
| (b) | Đã chạy ablation 6 phương pháp trên dữ liệu thật (thí nghiệm `us5`) | Chờ chủ dự án xác nhận |
| (c) | 3 phiên tự chạy đủ 10 dự báo thật: 22, 23, 24/12. Phiên 24/12 bị báo “bị lỡ” oan vì bản mới đổi `model_spec_version` sau khi phiên đã chạy | Chưa đủ 14 |
| (d) | Dashboard đang chạy, xem qua đường hầm SSH. Bản mới chưa chạy phiên nào nên chưa có phần giải thích dự báo | Đã bật, chưa nghiệm thu |
| (e) | Bước chấm điểm có chạy, nhưng chưa dự báo nào đến hạn | Đã bật, chờ dữ liệu |
| (f) | `learning.enabled` là `false`; chưa có trạng thái học, chưa đặt ngưỡng drift | Chưa bật |

Ngoài cổng: sao lưu tự động đang tắt. Mã nguồn trên máy chủ giống commit `7b5c0d8`. Riêng `config/default.yaml` là bản cũ ngày 22/12, chưa khai báo 3 phương pháp mới.

**Kết quả ablation `us5`** (lần chạy `c08e29b0`, 16 cửa sổ 2017H1–2024H2, không mở cửa sổ khóa). Tiêu chí đăng ký trước: Δ độ chính xác cân bằng > 0 với `p_adj` < 0,05 ở ít nhất một khung, và không âm rõ ở khung còn lại. Δ là mức giảm khi bỏ phương pháp đó ra.

| Phương pháp mới | Δ ở h5 | Δ ở h20 | `p_adj` nhỏ nhất | Theo tiêu chí |
|---|---|---|---|---|
| `patterns` | +0,002 | +0,002 | 1,000 | Giữ tắt |
| `quant` | −0,001 | 0,000 | 1,000 | Giữ tắt |
| `volume_wyckoff` | −0,004 | −0,001 | 1,000 | Giữ tắt |

Ba phương pháp đang bật cũng chưa đủ bằng chứng là có ích. Không phương pháp nào âm rõ. Thí nghiệm chưa được đóng. Bản sao lưu trước khi chạy: `/opt/stock-analysis/backup-before-ablation-20261225/`.

## T002: mốc so sánh trước khi viết code

Lần chạy `scripts/check.py` trên commit `7b5c0d8`: 3300 test đạt, 2 lỗi, 1 bỏ qua; độ phủ phần lõi 97,95%; mất 38 phút 33 giây.

Hai lỗi đều ở `test_web_performance.py`: trang `/` mất 2,26 giây và `/symbols/MBB` mất 2,30 giây, quá giới hạn 2,0 giây. Chạy riêng file này thì cả 5 test đều đạt, nên nhiều khả năng do máy đang bận. Khi chạy lại cả bộ, nên chạy lúc máy rảnh.

**Chạy lại ngày 2026-12-26, sau step implement trước: cả bộ xanh.** Lần đó chạy trên code có Phase 1, US1 và US6, **chưa có phần US2 của báo cáo này**. Kết quả: 3606 test đạt, 1 bỏ qua, 1 `xfail` (T282), không lỗi; độ phủ phần lõi 98,00%; phần test mất khoảng 44 phút.

Chủ dự án đã quyết định hai thay đổi trước lần chạy này:

- `scripts/check.py` chạy riêng `test_web_performance.py` ở bước cuối, không song song và không đo độ phủ.
- Giới hạn trong test tăng từ 2 lên 5 giây. Yêu cầu SC-005 (mỗi trang tải dưới 2 giây) không đổi, nên test này không còn chứng minh được SC-005.

## Lưu ý khi nghiệm thu Phase 2

`scripts/deploy.py` đẩy commit hiện tại lên máy chủ. Trong lúc nghiệm thu, chỉ triển khai từ commit chưa có code Phase 3, ví dụ `7b5c0d8`.
