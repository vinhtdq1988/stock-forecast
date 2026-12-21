# Báo cáo implement: 002-daily-evaluation-dashboard (đợt US1)

## Kết luận

Phần mã của đợt US1 đã xong và `check.py` đạt toàn bộ (1436 test xanh). Còn 4 task chờ chủ dự án (T012, T075, T076, T077; đánh dấu ⏳ trong `tasks.md`), lý do ở dưới. T016 và T069 đã tick.

## Task đã làm

| Phase | Task | Nội dung |
|---|---|---|
| 1 | T001–T011 | Tách `classify_return`, `day_baselines`, `symbol_label_codes`; engine backtest gọi lại, kết quả không đổi |
| 2 | T013–T015, T017–T020 | `EvaluationConfig`, các model kết quả, port `OutcomeRepository` và `EvaluationRepository` |
| 3 | T021–T030 | Migration `0006_outcomes.sql` (3 bảng, 2 view, trigger, index), `SqliteOutcomes` |
| 4 | T031–T043 | `score_forecast`, `outcome_changed`, baseline sống, test look-ahead |
| 5 | T044–T057 | `run_evaluate`, báo cáo Markdown `evaluation/<run_id>.md` |
| 6 | T058–T061 | Lệnh `sa evaluate` |
| 7 | T062–T068 | Nối vào `sa run daily` và `sa run auto`; lỗi `evaluate` không đổi `DailyResult.status` |
| 8 | T070–T074 | Test hiệu năng, `data-model.md`, `contracts/evaluation.md`, `quickstart.md`, `CHANGELOG.md` |

## Lệnh test đã chạy và kết quả thật

| Lệnh | Kết quả |
|---|---|
| `uv run python scripts/check.py` (lần chạy cuối, 2026-12-21) | ruff và mypy đạt. `pytest --cov`: **1436 đạt, 0 đỏ**, 674,36 giây (11 phút 14 giây), độ phủ 98,10% (yêu cầu 80%). Thoát với mã 0. Chạy lại ở lần implement thứ tư, không đổi code so với lần trước |

Các lần chạy trước từng có 1 test đỏ: `tests/unit/test_adjustment_real_events.py::test_at_least_three_events_cite_an_official_announcement` (spec 001, T348). Ở lần cuối test này xanh, vì `tests/fixtures/real_events.yaml` đã được cập nhật ngoài lần chạy này (không phải do bước implement). Nhờ vậy T069 được tick.

T016: test `test_config_loader.py::test_default_yaml_is_valid_and_matches_the_contract` đòi `config/default.yaml` khớp từng khóa với khối yaml của `specs/001-trend-forecast-poc/contracts/config.md`. Đã thêm `evaluation: {revision_tolerance: 0.005}` vào cả hai file nên test xanh. Test file không phải sửa.

## Việc chưa làm được và lý do

| Task | Lý do |
|---|---|
| T012, T075 | `check.py` đã đạt, nhưng hai task còn cần commit. Cây làm việc đang có khoảng 70 thay đổi chưa commit không thuộc đợt này; chưa commit khi chủ dự án chưa yêu cầu |
| T076, T077 | Cần cây làm việc sạch để `code_dirty = false`, và lệnh `sa evaluate` ghi vào cơ sở dữ liệu thật nên cần chủ dự án duyệt |

## Đối chiếu với `spec.md` (US1)

| Yêu cầu | Nơi đáp ứng | Test |
|---|---|---|
| FR-001 chấm mọi dự báo đã đáo hạn | `pipeline/evaluate.py` | `test_evaluate_usecase.py` |
| FR-002 nhãn theo ngưỡng đã lưu, giá điều chỉnh cùng bộ sự kiện | `backtest/forward.py`, `classify_return` | `test_forward_scoring.py` (cổ tức cổ phiếu, ngưỡng đã lưu) |
| FR-003 trạng thái `ok`/`unevaluable`/`suspect`, chỉ bản thật đầu tiên vào thống kê | `forward.py`, view `scoring_outcomes` | `test_forward_scoring.py`, `test_repository_outcomes.py`, `test_evaluate_usecase.py` |
| FR-004 không sửa kết quả, chấm lại có `supersedes` | trigger và index trong `0006_outcomes.sql`, `--rescore` | `test_repository_outcomes.py`, `test_evaluate_usecase.py` |
| FR-005 baseline sống chỉ dùng dữ liệu ≤ `t` | `day_baselines`, `symbol_label_codes` | `tests/lookahead/test_live_baselines.py` |
| FR-006 lỗi `evaluate` không làm mất dự báo | `pipeline/daily.py` | `test_daily.py`, `test_auto.py`, `test_cli_run.py` |

Tiêu chí 1–6 của US1 đều có test xanh. Không thấy chỗ thiếu so với spec trong phạm vi US1, nên không thêm task mới. US2–US6 ngoài phạm vi đợt này theo plan.

SC-001 (100% dự báo thật đã đáo hạn có kết quả hoặc lý do chưa chấm) mới được kiểm trên dữ liệu mẫu. Chưa kiểm trên cơ sở dữ liệu thật (T076, T077).

## Để chạy tiếp

1. Commit riêng Phase 1 rồi commit cả đợt (T012, T075); chạy `sa evaluate` trên dữ liệu thật và so tay 3 dự báo (T076, T077).
