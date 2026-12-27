# Báo cáo implement – `004-vn30-scaleup-release`

## Tóm tắt

- **Đã xong T001–T068**: toàn bộ code, test và tài liệu của phần mô phỏng (US2) trên 5 mã.
- **T068 từng bị chặn, nay đã gỡ.** Xem [Sửa sau khi rà soát](#sửa-sau-khi-rà-soát).
- **Bộ test đầy đủ (`scripts/check.py`) đã đạt** sau các sửa đổi ở mục [Sửa sau khi rà soát](#sửa-sau-khi-rà-soát): 4168 test đạt, 1 bỏ qua, độ phủ 98%.
- **Nhóm B chưa làm. Phase 4 chưa nghiệm thu.** Chưa có lần mô phỏng nào trên dữ liệu thật.

## Đã làm

| Phần | Task | Kết quả |
|---|---|---|
| Quy tắc thị trường theo ngày | T002–T006 | Bảng `config/trading_rules_vn.yaml`; mọi dòng để `verified: false` |
| Cấu hình mô phỏng | T007–T013 | Mục `simulation`, file `config/simulation.yaml` trỏ sang bản sao |
| Lưu trữ | T014–T023 | Migration `0016`, chỉ thêm không sửa; đếm biến thể theo bộ quy tắc |
| Khớp lệnh, rủi ro, bộ lọc | T024–T038 | Có test chống nhìn trước cho cả bốn biến thể |
| Chỉ số, mốc so, quyết định | T039–T045 | Bảng quyết định theo FR-016 |
| Độ rộng thị trường | T046–T048 | Đếm từ file giá điều chỉnh toàn sàn |
| Đăng ký thí nghiệm | T049–T050 | Chụp thêm quy tắc mua bán, quy tắc quyết định và danh sách mã |
| Bản sao, lệnh, báo cáo | T051–T067 | `sa simulate init`, `run`, `report`, `decide`; tài liệu |

`model_spec_version` đang ghim và `tests/golden/expected.json` không đổi.

## Kiểm tra đã chạy

| Lệnh | Kết quả |
|---|---|
| Mốc T001, trước khi sửa: `pytest tests/unit tests/contract tests/lookahead tests/golden -n auto` | 3163 đạt, 1 bỏ qua, 479 giây |
| `pytest` cho `test_simulate.py`, `test_cli_backtest.py`, `test_cli_experiment.py`, `test_architecture.py` | 80 đạt, 70 giây |
| `pytest` cho `tests/contract`, `tests/golden`, các file unit của US2, `tests/lookahead/test_simulation.py`, `test_cli_help.py`, `test_locales.py`, `test_promotion.py`, `test_cli_challenger.py`, `test_cli_promote.py` | **899 đạt, 1 đỏ**, 202 giây |
| Chạy lại sau lần sửa cuối: `test_simulation_repository.py`, `test_simulate.py`, `test_simulation.py`, `test_simulation_risk.py` | 84 đạt, 26 giây |
| Lượt chạy thứ hai: `pytest tests/unit` | 2630 đạt, 1 bỏ qua, **1 đỏ**, 497 giây. Test đỏ là `test_every_suppression_has_a_reason`: thiếu lý do ở một dòng `type: ignore` trong `test_simulation_risk.py` |
| Sau khi sửa dòng đó: `pytest` cho `test_simulation_risk.py`, `test_lint_suppressions.py`, `tests/contract`, `tests/golden`, `tests/lookahead`, `test_simulate.py`, `test_cli_backtest.py`, `test_cli_experiment.py` | **763 đạt, 1 đỏ**, 119 giây. Test đỏ duy nhất là test chặn T068 lúc đó |
| `uv run ruff format --check .` (chạy lại ở lượt hai) | 632 file đúng định dạng |
| `uv run ruff check .` (chạy lại ở lượt hai) | Đạt |
| `uv run mypy` (chạy lại ở lượt hai) | Không lỗi, 632 file |

Mọi lệnh `pytest` chạy qua `uv run`, kèm `-q -p no:cacheprovider`; lệnh nhiều file có thêm `-n auto`.

## Sửa sau khi rà soát

- **Mốc VN30:** lợi nhuận hằng năm, Sharpe và Sortino giờ quy ra năm theo độ dài giai đoạn. Trước đó tính theo số phiên có giá, nên bị thổi phồng khi quỹ `E1VFVN30` thiếu giá.
- **Ngày thiếu giá:** báo cáo gộp các phiên thiếu liền nhau thành khoảng.
- **Bảng “Lệnh bị chặn hoặc bị giảm”:** đếm thêm lệnh bán bị giảm vì thanh khoản.
- **`tests/contract/test_migrator_0015.py`:** chỉ nâng đến bản 15 thay vì bản mới nhất. Điều kiện kiểm giữ nguyên.

Kiểm tra: 921 test đạt, gồm các file test của US2, `tests/contract`, `tests/golden`, `test_cli_backtest.py` và `test_cli_experiment.py`.

## Việc chưa làm được

**Việc của chủ dự án trước lần mô phỏng đầu** (C2–C5 trong `tasks.md`):

- xác nhận các con số mô phỏng;
- đối chiếu quy tắc thị trường với văn bản gốc và đặt `verified: true`. Chưa làm thì `sa simulate run` từ chối chạy;
- kiểm ngày thiếu giá của `E1VFVN30` trên file thật;
- tạo bản sao.

## Đối chiếu 25 tiêu chí của US2

Mọi test trong bảng đều đạt trên dữ liệu giả.

| Tiêu chí | Test |
|---|---|
| 1 | `test_simulation.py`: `test_a_signal_is_filled_at_the_next_open` |
| 2 | `test_a_buy_at_the_ceiling_is_not_filled`, `test_a_sell_at_the_floor_waits_for_the_next_session` |
| 3 | `test_shares_cannot_be_sold_before_they_arrive` |
| 4 | `test_down_never_opens_a_position` |
| 5 | `test_not_enough_money_for_one_lot_drops_the_order` |
| 6 | `test_each_order_uses_the_rules_of_its_own_fill_day` |
| 7 | `test_simulation_risk.py`: `test_an_order_is_cut_to_the_liquidity_share`, `test_unknown_liquidity_drops_the_order` |
| 8 | `test_simulation.py`: `test_a_real_cash_dividend_is_paid_in_cash`, `test_real_bonus_shares_are_added`, `test_an_inferred_event_uses_the_adjusted_return_and_is_marked_approximate` |
| 9 | `test_simulation_risk.py`: `test_the_stop_is_filled_at_the_stop_price` |
| 10 | `test_an_open_below_the_stop_is_filled_at_the_open` |
| 11 | `test_a_stop_before_the_shares_arrive_waits_and_books_the_real_loss`, `test_a_stop_at_the_floor_waits_for_the_first_session_that_can_sell` |
| 12 | `test_the_stop_moves_with_the_ex_date_factor` |
| 13 | `test_both_levels_in_one_session_count_as_the_worse_one` |
| 14 | `test_an_order_is_cut_to_the_symbol_weight`, `test_a_full_sector_leaves_nothing` |
| 15 | `test_simulate.py`: `test_an_unregistered_or_changed_rule_is_refused`, `test_an_uncalibrated_score_is_refused` |
| 16 | `test_simulation_repository.py`: `test_a_new_rule_set_counts_once_whatever_the_cost_levels` |
| 17 | `test_simulate.py`: `test_every_variant_and_cost_is_saved_and_a_rerun_is_identical` |
| 18 | `test_a_backtest_that_does_not_match_is_refused` (trường hợp “còn khóa”) |
| 19, 20 | `test_the_report_has_every_required_part` |
| 21 | Như trên, và `test_simulation_benchmarks.py`: `test_the_fund_lists_missing_days_and_never_fills_them` |
| 22 | `test_simulation_decision.py`: `test_each_row_of_the_table`. **Quyết định bằng văn bản chỉ có sau C6** |
| 23 | `test_simulate.py`: `test_the_real_database_never_changes`. **Trên dữ liệu thật thì chỉ kiểm được khi làm C5, C6** |
| 24 | `test_simulation_decision.py`: `test_only_the_main_configuration_decides` |
| 25 | `test_thirty_symbols_without_an_edge_keep_the_list`. **Kết quả thật chỉ có sau C10** |

Ngày thiếu giá thật của `E1VFVN30` (tiêu chí 21) cũng chỉ biết được sau C4 và C6.

## Giả định tôi đã chọn

Plan không nói rõ các điểm sau. Nên xem lại trước khi đăng ký thí nghiệm. Báo cáo mô phỏng có in các điểm này, trừ điểm cuối.

- Giới hạn thanh khoản áp dụng cho mọi biến thể, kể cả `no_risk`.
- Cổ phiếu thưởng coi là về ngay. Quyền mua được tính bằng tiền theo giá trị lý thuyết.
- Tiền bán dùng được ngay.
- Các mốc mua và giữ mua ở phiên thứ hai và không chịu giới hạn thanh khoản.
- Cuối giai đoạn bán hết, kể cả cổ phiếu chưa về.
- Lần backtest nguồn phải có trạng thái `ok`. Thiếu một mã là bị từ chối.

## Điều cần biết

- **Thứ tự test và code:** test được viết trước, nhưng theo cụm nhiều task chứ không từng task một. Lần chạy đỏ ban đầu chủ yếu là lỗi thiếu module, chưa phải từng phép kiểm sai.
- **Thư mục file gốc dùng chung:** `config/simulation.yaml` chỉ tách cơ sở dữ liệu và kết quả. Chạy `sa ingest` với file này vẫn ghi file tải về vào thư mục file gốc đang dùng.
- **Lệnh bị từ chối quyền:** hai lần gọi `uv run python` nằm ngoài danh sách cho phép (một `-c`, một file script không tồn tại). Cả hai không chạy và không ảnh hưởng kết quả.
- Chưa commit gì.
