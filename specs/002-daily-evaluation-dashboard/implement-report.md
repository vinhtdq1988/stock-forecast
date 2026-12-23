# Báo cáo implement: 002-daily-evaluation-dashboard (đợt US4)

Báo cáo của các đợt trước (US1–US3) nằm trong lịch sử git: `git log -- specs/002-daily-evaluation-dashboard/implement-report.md`.

## Kết luận

**Lát A (cổng chất lượng, FR-024) đã chạy được từ đầu đến cuối.** Mã có lỗi mức `ERROR` hoặc tỷ lệ phiên thiếu vượt ngưỡng trong 20 phiên cuối thì không có dự báo, dòng `analyze` là `blocked` kèm lý do, mã khác vẫn chạy, vòng lặp tự động coi mã đó là đã xong, giám sát mở đúng một cảnh báo `quality_blocked` và báo cáo ngày hiện lý do.

**Lát B (điều phối dự phòng, FR-021) đã xong (T037–T072):** nguồn chính `failed` thì thử nguồn dự phòng theo thứ tự cấu hình, mỗi dòng giá ghi đúng nguồn, `not_published` vẫn chờ, `sa ingest --source`, dựng lại từ nhiều nguồn, đổi nguồn ghi `source_switch`.

**Lát C (đối chiếu giữa các nguồn, FR-023) đã xong (T073–T115, trừ T089, T098, T104):** `sa reconcile`, bước phụ `reconcile` (chỉ bật khi có nguồn dự phòng và `reconcile.enabled`), báo cáo `reports/reconcile/<run_id>.md`, bảng `reconciliation_results`, hai cảnh báo `reconcile_failed` và `source_fallback`.

**Lát D (sự kiện doanh nghiệp từ nguồn ngoài, FR-022) đã xong (T116–T126):** `merge_actions(..., external=...)` ưu tiên nhập tay, rồi nguồn ngoài, rồi suy ra; xung đột nêu cả hai giá trị và hiện ở mục “Xung đột nguồn” của báo cáo điều chỉnh (chỉ khi có); `actions_hash` tính cả sự kiện nguồn ngoài; `AppContext.external_actions()` dựng nguồn ngoài khi adapter khai báo, không có thì `None`. Kiểm bằng nguồn giả.

**Lát E1 (hạ tầng HTTP dùng chung, FR-020) đã xong (T127–T140):** `ApiClientConfig`, hàm thuần `api_window` và `as_ranges`, file JSON gộp `api_envelope`, `RateLimitedClient`, test kiến trúc mở rộng.

**Tài liệu đã xong (T141–T145):** `data-model.md`, `contracts/sources.md` (file mới), `docs/operations.md`, `quickstart.md`, `CHANGELOG.md`.

**Mọi task có checkbox của `tasks.md` đã tick.** Còn chờ chủ dự án (không có checkbox): lát E2 (adapter nguồn thứ hai cụ thể, cần khảo sát nguồn trước), nghiệm thu thủ công, `scripts/check.py`, sao lưu trước khi nâng schema 9. Một chỗ cần sửa file ngoài danh sách của plan (truyền `external` vào `current_actions_hashes`, chỉ cần khi có lát E2) nêu ở “Việc tiếp theo”.

**Lần chạy này (lần 5):** sửa hồi quy của lần 4 (`thresholds_snapshot`, test tám loại cảnh báo, lý do bị chặn ở `sa analyze`). Toàn bộ `tests/unit` xanh (1795 đạt) và bốn file integration chậm xanh. Lần 4: T089, T098, T104, lát D, lát E1 và tài liệu.

**Bộ test đầy đủ (`scripts/check.py`) chưa chạy trong step này.** Chủ dự án sẽ chạy riêng. Chỉ các lệnh ở mục “Lệnh đã chạy” bên dưới là đã chạy thật.

## Lần chạy lát D, E1 và tài liệu

**Việc đã làm:**

| Nhóm | Nội dung |
|---|---|
| C (T089, T098, T104) | Đổi tên tạm `SqliteReconciliations`, `run_reconcile`, `register` của `sa reconcile`, chạy test thấy đỏ, khôi phục nguyên văn (kiểm bằng tìm chuỗi tạm trong `src/`: không còn) |
| D (T116–T126) | `core/adjustment/merge.py` (`external`, `CONFLICT_PREFIX`, `MergedActions.conflicts`); `actions_hash.py` (`external`); `pipeline/actions.py` (`ActionSources.external`, `LoadedActions.conflicts` và `notes`, `current_actions_hashes(external=)`); `reporting/adjustment_report.py` (mục “Xung đột nguồn”); `cli/composition.py` (`external_actions()`) |
| E1 (T127–T140) | `config/schema.py` (`ApiClientConfig`); `adapters/datasource/api_window.py`; `api_envelope.py`; `http_client.py`; `tests/unit/test_architecture.py` (hai test mới) |
| Tài liệu (T141–T145) | Xem trên |

**Lỗi do test phát hiện và đã sửa:** (1) báo cáo điều chỉnh in tiêu đề “Xung đột nguồn” kèm “Không có” khi rỗng, vì `section()` luôn in tiêu đề; sửa bằng cách đưa mục vào danh sách có điều kiện. (2) Logger `httpx` tự ghi cả URL kèm tham số, nên khóa API trong query lộ ra log; sửa bằng bộ chặn log mức thấp của `httpx`/`httpcore` trong `http_client.py`. (3) Bảng giá rỗng từ `read_envelope` có cột giá kiểu `object` nên `validate_bars` từ chối; ép kiểu `float64`.

Lệnh đã chạy trong lần này (kết quả thật):

| Lệnh | Kết quả |
|---|---|
| `uv run pytest tests/contract/test_repository_reconciliations.py` (T089, đã tắt tạm `SqliteReconciliations`) | Lỗi thu thập `ImportError: cannot import name 'SqliteReconciliations'` |
| `uv run pytest tests/integration/test_reconcile_usecase.py` (T098, đã tắt tạm `run_reconcile`) | Lỗi thu thập `ImportError: cannot import name 'run_reconcile'` |
| `uv run pytest tests/integration/test_cli_reconcile.py tests/unit/test_cli_help.py -n auto` (T104, đã tắt tạm `register`) | 4 lỗi thu thập `AttributeError: ... has no attribute 'register'` |
| `uv run pytest` bốn file test lát D (`test_merge_actions.py`, `test_actions_hash.py`, `test_adjustment_report.py`, `test_adjustment_external_actions.py`) `-n auto`, trước khi cài (T120) | 34 test, gần hết đỏ: `merge_actions() got an unexpected keyword argument 'external'` và tương tự cho `actions_hash` |
| Cùng bốn file cộng `test_load_actions.py`, `test_adjust_usecase.py`, `test_composition_sources.py`, sau khi cài | Lần 1: 52 đạt, 2 đỏ (tiêu đề “Xung đột nguồn” luôn hiện); sửa; lần 2 hai file báo cáo: 10 đạt |
| `uv run pytest tests/unit/test_composition_sources.py` (sau khi thêm hai test `external_actions`) | 7 đạt |
| Kiểm lát D (T126): bốn file test lát D, `test_load_actions.py`, `test_adjust_usecase.py`, `test_composition_sources.py`, `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`, `test_analyze_usecase.py`, `test_backtest_engine.py` `-n auto` | 98 đạt (65 giây) |
| `uv run pytest tests/unit/test_config_schema.py` (T128, trước khi có `ApiClientConfig`) | Lỗi thu thập `ImportError: cannot import name 'ApiClientConfig'` |
| `uv run pytest tests/unit/test_config_schema.py` (sau khi cài) | 160 đạt |
| `uv run pytest tests/unit/test_api_window.py` (trước / sau khi cài, T130) | Lỗi `ModuleNotFoundError` / 13 đạt |
| `uv run pytest tests/unit/test_api_envelope.py` (trước / sau, T133) | Lỗi `ModuleNotFoundError` / lần 1: 14 đỏ vì test dùng `origin="auto"` (không hợp lệ), sửa test; lần 2: 1 đỏ (cột giá rỗng kiểu `object`), sửa; lần 3: 17 đạt |
| `uv run pytest tests/unit/test_http_client.py` (trước / sau, T137) | Lỗi `ModuleNotFoundError` / lần 1: 3 đỏ (khóa API lộ trong log của `httpx`), sửa; lần 2: 17 đạt |
| `uv run pytest tests/unit/test_architecture.py` (sau khi thêm hai test) | 12 đạt |
| Kiểm lát E1 (T140): `test_api_window.py`, `test_api_envelope.py`, `test_http_client.py`, `test_config_schema.py`, `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`, `test_config_loader.py` `-n auto` | Lần 1: 1 đỏ (`# noqa` thiếu lý do ở test mới), sửa; lần 2: 241 đạt (10 giây) |
| `uv run ruff format src tests` / `uv run ruff check src tests` / `uv run mypy` | Lần cuối: `413 files left unchanged`, `All checks passed!`, `Success: no issues found in 417 source files` (trước đó `ruff check` báo thứ tự import ở `merge.py` và `DTZ001` ở test báo cáo; `mypy` báo một lỗi kiểu ở `api_envelope.py`; đều đã sửa) |

## Lần chạy sửa hồi quy (lần 5)

Lần trước còn 2 test unit đỏ và một hồi quy hành vi. Lần này đã sửa hết (các file dưới đây nằm ngoài danh sách của plan nhưng được phép sửa vì lỗi do đợt này gây ra):

| # | Việc | File |
|---|---|---|
| 1 | `thresholds_snapshot` loại khóa `gate` khỏi `quality.*`. Trước đó `quality.gate` (giá trị là dict) lọt vào ảnh chụp ngưỡng, nên thí nghiệm đã đăng ký từ trước bị báo là ngưỡng đã đổi. `reconcile` là mục cấp cao của `AppConfig` và `data_source.refetch_sessions` thuộc mục `data_source`; cả hai không được `thresholds_snapshot` đọc, và `test_the_snapshot_holds_every_threshold_and_the_phase_rule` so đúng tập khóa nên bắt được nếu chúng lọt vào | `pipeline/experiments.py` |
| 2 | Đổi `test_there_are_exactly_five_kinds` thành `test_there_are_exactly_eight_kinds`, đủ tám loại (thêm `quality_blocked`, `source_fallback`, `reconcile_failed`); sửa docstring “năm loại” thành “tám loại” | `tests/unit/test_alert_models.py` |
| 3 | `sa analyze` in lý do cổng chặn: mã có `blocked_reasons` hiện dòng `<mã>: bị cổng chất lượng chặn: <lý do>` ở màn hình và trong `errors` của `--json` (US4, tiêu chí 3). Thêm test `test_a_blocked_symbol_shows_the_gate_reason_on_screen_and_in_json` | `cli/commands/analyze.py`, `tests/integration/test_cli_analyze.py` |

Lệnh đã chạy trong lần này (kết quả thật):

| Lệnh | Kết quả |
|---|---|
| `uv run pytest tests/integration/test_cli_analyze.py -k blocked_symbol` (lần 1, chỉ có nhánh mới) | 1 đỏ do test giả định sai: mã không có giá ngày 18/12/2026 bị bỏ qua (`skip_reasons`), chỉ VNM bị cổng chặn (`Q_MISSING_DAY: thiếu 13/20 phiên`). Sửa test cho khớp dữ liệu mẫu |
| `uv run pytest tests/integration/test_cli_analyze.py tests/unit/test_experiments.py tests/unit/test_alert_models.py -n auto` | 48 đạt (51 giây) |
| `uv run pytest tests/unit -n auto` | **1795 đạt, 0 đỏ** (228 giây) |
| `uv run pytest tests/integration/test_rerun.py -n auto` | 11 đạt (139 giây) |
| `uv run pytest tests/integration/test_report_step.py -n auto` | 9 đạt (84 giây) |
| `uv run pytest tests/integration/test_cli_run.py -n auto` | 21 đạt (182 giây) |
| `uv run pytest tests/integration/test_cli_run_loop.py -n auto` | 8 đạt (84 giây) |
| `uv run ruff format --check src tests scripts` | `417 files already formatted` |
| `uv run ruff check src tests scripts` | `All checks passed!` |
| `uv run mypy` | `Success: no issues found in 417 source files` |

Bốn file integration chậm đã chạy lại sau lát D và E1: **cả bốn đều xanh**, không file nào đỏ. `ruff format --check .` và `ruff check .` quét cả thư mục gốc vẫn báo lỗi ở `.pytest_tmp_ana/` (thư mục tạm do test sinh ra, không phải mã của dự án), nên tôi chạy trên `src tests scripts`.

**Chưa chạy trong step này:** `uv run python scripts/check.py` (khoảng 27 phút, vượt giới hạn lệnh). Phần còn lại của `tests/integration/` chỉ chạy ở các lần trước, không chạy lại lần này. Chủ dự án sẽ chạy `scripts/check.py` riêng.

## Lần chạy lát C (đối chiếu)

**Việc đã làm:**

| Nhóm | Nội dung |
|---|---|
| C2 (T078–T086) | `ReconcileResult`, `ReconcileRow` (`core/models.py`); hàm thuần `compare` và `points_from_frame` (`core/reconcile.py`). Chỉ so giá gốc và khối lượng; ngày chỉ có ở một nguồn nhưng ngoài khoảng của nguồn kia không tính là thiếu; đúng ngưỡng thì không lệch; giữ 20 dòng lệch lớn nhất, có tỷ số trung vị |
| C3 (T088–T094) | `ReconcileRepository` (`save_results`, `latest_results`) trong `core/ports.py`; `SqliteReconciliations` ghép vào `SqliteRepository`. Thêm cột `median_ratio` vào bảng ở migration `0009` |
| C4 (T095–T101) | `run_reconcile` (`pipeline/reconcile.py`): đọc file `raw` mới nhất phủ từng ngày từ kho thô, không đọc `daily_bars`; mỗi nguồn được gọi đúng một lần khi có `--fetch`; lỗi của một nguồn hoặc mã được ghi vào `errors`. Báo cáo `reporting/reconcile_report.py` có tuyên bố miễn trừ |
| C5 (T102–T106) | `sa reconcile --symbols --sources --from --to --fetch --json`, trợ giúp có “EN:”. Mã thoát: có `FAIL` hoặc có lỗi nhưng vẫn có kết quả → 1; có lỗi mà không có kết quả → 3; thiếu hai nguồn → 2. `AppContext.reconcile()` |
| C6 (T107–T115) | `reconcile` đứng trước `monitor` trong `STEP_ORDER` và `POST_STEP_NAMES`; `post_steps()` thêm bước khi có nguồn dự phòng; chạy bù (`notify = False`) không gọi mạng; `monitor.py` thêm điều kiện `reconcile_failed` (theo kết quả mới nhất của mã) và `source_fallback` (phiên mới nhất không có file của nguồn chính); test hiệu năng đối chiếu 5 mã |

**Lỗi phát hiện và sửa:** `merge_bars` (lát B) đọc cột `source` nên làm vỡ `tests/helpers/backtest_world.py` (bảng giá dựng tay không có cột này): `test_evaluate_performance.py` lỗi `KeyError: 'source'` ở phần dựng dữ liệu. Đã sửa `core/bar_merge.py`: thiếu cột `source` thì coi là không đổi nguồn. Sau sửa, các file dùng `backtest_world` và `evaluation_world` đều xanh.

**Chỗ lệch quy trình:** `ReconcileResult` được viết trước test model (T084 trước T078), nên `test_reconcile_models.py` đạt ngay. T089, T098, T104 để trống như đã nêu.

Lệnh đã chạy trong lần này (kết quả thật):

| Lệnh | Kết quả |
|---|---|
| `uv run pytest tests/unit/test_reconcile.py tests/unit/test_reconcile_models.py` (trước khi cài `compare`) | lỗi thu thập `No module named 'stock_analysis.core.reconcile'` (T083) |
| cùng hai file, sau khi cài | 25 đạt |
| `uv run pytest tests/unit/test_reconcile_report.py` (trước khi cài) | lỗi thu thập `No module named 'stock_analysis.reporting.reconcile_report'`; sau khi cài: 7 đạt |
| `uv run pytest tests/contract/test_repository_reconciliations.py tests/contract/test_migrator_0009.py tests/unit/test_migrator.py` | 28 đạt |
| `uv run pytest tests/integration/test_reconcile_usecase.py -n auto` | 8 đạt |
| `uv run pytest tests/integration/test_cli_reconcile.py tests/unit/test_cli_help.py -n auto` | 10 đạt |
| `uv run pytest tests/integration/test_monitor_usecase.py -k "reconcile or fallback"` (trước khi cài điều kiện) | 4 đỏ, 1 đạt (T110) |
| `uv run pytest tests/integration/test_monitor_usecase.py -n auto` (sau khi cài) | 24 đạt |
| `uv run pytest tests/integration/test_reconcile_step.py tests/unit/test_steps.py` (trước khi sửa `steps.py` và `composition.py`) | 6 đỏ, 10 đạt (T110) |
| `uv run pytest tests/integration/test_reconcile_step.py tests/unit/test_steps.py tests/integration/test_report_step.py -n auto` (sau khi sửa) | 25 đạt (87 giây) |
| `uv run pytest tests/integration/test_evaluate_performance.py -n auto` (trước khi sửa `bar_merge.py`) | 3 lỗi `KeyError: 'source'` ở dữ liệu dựng, 2 đạt |
| `uv run pytest tests/integration/test_evaluate_performance.py tests/unit/test_bar_merge.py -n auto` (sau khi sửa) | 21 đạt |
| `uv run pytest tests/integration/test_backup_restore.py test_cli_evaluate.py test_evaluate_usecase.py tests/unit/test_forward_scoring.py tests/lookahead/test_live_baselines.py tests/unit/test_symbol_label_codes.py tests/unit/test_holdout.py tests/unit/test_backtest_engine.py -n auto` | 77 đạt |
| Kiểm lát C: các file test của lát C cùng `test_architecture.py`, `test_docstrings.py`, `test_lint_suppressions.py`, `test_cli_help.py`, `test_config_schema.py`, `test_migrator.py` với `-n auto` | 287 đạt (32 giây) |
| `uv run pytest tests/unit/test_monitor_conditions.py test_daily.py test_auto.py test_health.py test_ingest.py tests/integration/test_cli_run_loop.py -n auto` | 134 đạt (225 giây); đây là lần chạy `test_cli_run_loop.py` sau khi đổi `ScriptedSource` |
| `uv run ruff format --check src tests` / `ruff check src tests` / `mypy` | Lần đầu `ruff check` 13 lỗi (thứ tự import, dòng dài, `PT018` ở test mới) và `mypy` 3 lỗi (đã sửa). Lần cuối: `405 files already formatted`, `All checks passed!`, `Success: no issues found in 409 source files` |

**Chưa chạy lại sau các thay đổi của lát C:** `tests/integration/test_rerun.py` (chậm) và `tests/integration/test_cli_run.py` (đã chạy ở lần trước, trước khi thêm bước `reconcile` vào `STEP_ORDER`; `post_steps()` không đổi khi chưa có nguồn dự phòng nên ít rủi ro). `scripts/check.py` sẽ cho biết.

## Lần chạy tiếp theo: lát B (B2–B5) đã nối vào pipeline và CLI

**Việc đã làm (T040, T048, T052–T066):** `ScriptedSource` cấu hình được `failed`/`not_published`/thiếu file (`fail`, `publish(omit=...)`, `source_id`, `calls`) và có `backup_source`, `shell_world` (T040). `run_ingest` nhận `fallbacks` và gọi `fetch_with_fallback`; điền `IngestReport.source_id/attempts/notes`; `record_runs` ghi nguồn và phần thiếu (T048, T052). `run_daily`, `run_auto`, `run_rerun` nhận `fallbacks` (T057–T059). `AppContext.fallback_sources()` và `data_source()` chỉ truyền `symbols` cho adapter khai báo tham số này (T056). `sa ingest --source ID`, tóm tắt in “Nguồn đã dùng” và “Phần thiếu”; `sa run daily|auto|loop` và `sa rerun` truyền nguồn dự phòng (T064–T066).

**Hành vi cần biết:** khi chỉ có một nguồn, `fetch_with_fallback` giữ đúng hành vi cũ (lý do `failed` không thêm tiền tố nguồn, nguồn ném lỗi thì lỗi được ném tiếp). Từ hai nguồn trở lên, nguồn ném lỗi được coi là `failed` và thử nguồn kế. Dữ liệu mẫu chỉ có đủ 5 mã đến 28/06/2024, nên test dùng phiên đó.

Lệnh đã chạy trong lần này (kết quả thật):

| Lệnh | Kết quả |
|---|---|
| `uv run pytest tests/integration/test_ingest_fallback.py` (trước khi sửa `run_ingest`) | đỏ: `run_ingest() got an unexpected keyword argument 'fallbacks'` |
| `uv run pytest tests/integration/test_ingest_fallback.py tests/unit/test_ingest.py tests/unit/test_fetch_with_fallback.py tests/integration/test_cli_ingest.py -n auto` | 47 đạt (sau khi sửa test dùng cột `source`, vốn chỉ có ở `daily_bars`) |
| `uv run pytest tests/unit/test_composition_sources.py` (trước khi cài) | 4 đỏ, 1 đạt (plugin cũ vẫn dựng được) |
| `uv run pytest tests/integration/test_ingest_fallback.py tests/unit/test_daily.py -n auto` | Lần 1 (cùng `test_auto.py`): 2 đỏ — `test_daily` vì nguồn ném lỗi không còn được ném tiếp, và test phiên 2026 vì dữ liệu mẫu chỉ có VNM. Sửa `fetch_with_fallback` (một nguồn thì ném tiếp) và đổi test sang phiên 28/06/2024. Lần 2: 32 đạt |
| `uv run pytest tests/unit/test_composition_sources.py tests/unit/test_auto.py tests/integration/test_cli_run.py -n auto` | 63 đạt (204 giây) |
| `uv run pytest tests/integration/test_cli_ingest.py` (trước khi thêm `--source`) | 3 đỏ, 13 đạt |
| `uv run pytest tests/integration/test_cli_ingest.py tests/integration/test_cli_rerun.py tests/integration/test_cli_run.py -n auto` | 48 đạt (199 giây) |

**Lát B xong (T067–T072):** `reprocess(readers=...)` dựng lại từ file của mọi nguồn đang bật, xen kẽ theo thời điểm tải, mỗi file đọc bằng đúng nguồn của nó; `group_files` tách bộ file khi đổi nguồn; `sa reprocess` không chọn `--source` dùng mọi nguồn đang bật. `docs/plugins.md` có mục `symbols` tùy chọn và nguồn dự phòng (T071).

| Lệnh | Kết quả |
|---|---|
| `uv run pytest tests/integration/test_reprocess_multisource.py` (trước khi cài) | 1 đỏ (thiếu `readers`), 2 đạt |
| `uv run pytest tests/integration/test_reprocess_multisource.py tests/unit/test_ingest.py -n auto` | 23 đạt |
| `uv run ruff format src tests` / `ruff check src tests` / `mypy` | Lần đầu `ruff check` 3 lỗi (dòng dài, thứ tự import) và `mypy` 2 lỗi (`omit` kiểu `Literal`); đã sửa. Lần cuối: `All checks passed!`, `Success: no issues found in 397 source files` |
| Lát B (T072): `test_ingest_fallback.py`, `test_reprocess_multisource.py`, `test_cli_ingest.py`, `test_composition_sources.py`, `test_fetch_with_fallback.py`, `test_ingest.py`, `test_architecture.py`, `test_cli_help.py`, `test_docstrings.py`, `test_lint_suppressions.py`, `test_daily.py` với `-n auto` | 104 đạt (99 giây) |

**Chưa chạy lại sau khi đổi `ScriptedSource`** (thêm `fail`, `omit`, tên thư mục tải `download-<id>-<n>`; chữ ký `publish` cũ vẫn dùng được): `tests/integration/test_rerun.py`, `test_report_step.py`, `test_cli_run_loop.py`. `test_cli_run.py` và `test_cli_rerun.py` đã chạy (48 đạt cùng `test_cli_ingest.py`).

**Chưa làm (task còn `- [ ]`):** T078–T086, T088–T090, T092–T115 (lát C còn lại), T116–T126 (lát D), T127–T140 (lát E1), T141–T146 (tài liệu). Lý do: step bị giới hạn 1 giờ. Cổng “mọi task đã tick” vì thế vẫn chưa qua; cần chạy tiếp step này.

## Task đã làm

| Lát | Task | Nội dung |
|---|---|---|
| A1 | T001–T006 | `quality.gate` (`QualityGateConfig`) trong `schema.py`, `default.yaml` và `contracts/config.md` |
| A2 | T007–T011, T013–T015 | `RunStatus` thêm `blocked`; `AlertKind` thêm ba loại mới; migration `0009_sources.sql` dựng lại `pipeline_runs`, `alerts`, `daily_bars_history` giữ nguyên dòng; test nâng cấp từ phiên bản 8 |
| A3 | T016–T020 | Hàm thuần `gate_reasons` (`core/quality/gate.py`) |
| A4 | T021, T022, T024, T025, T028 | Cổng trong `analyze.py` (sau `freshness`); `SessionState` coi mã `blocked` là đã xong |
| A5 | T030, T032 | Điều kiện `quality_blocked` trong `monitor.py`; ba loại cảnh báo mới vào `AUTO_CLOSE_KINDS` |
| A6 | T033–T035 | Báo cáo ngày đã hiện lý do `blocked` sẵn, nên không sửa `daily_report.py` (T035 không đổi file) |
| A7 | T036 | Kiểm lát A |
| A (bổ sung) | T012, T023, T026, T027, T029, T031 | Quan sát test đỏ bằng cách tắt tạm code; test vòng lặp T026; rà soát `test_cli_run.py` và `test_cli_run_loop.py` |
| B (một phần) | T037–T039, T041–T051 | `source_switch` trong `merge_bars`; `data_source.refetch_sessions` và kiểm tra `fallback`; `fetch_with_fallback`, `FetchAttempt`, `FallbackFetch`; `load_file_sets(readers=...)`; `IngestReport.source_id/attempts/notes`; `record_runs` ghi nguồn và phần thiếu (`missing_notes`) |
| C (một phần) | T073, T075–T077, T087, T091 | Mục `reconcile`; bảng `reconciliation_results` kèm trigger chặn sửa và xóa trong migration `0009` |

Task “Xác nhận thất bại” chỉ tick khi tôi thật sự quan sát test đỏ. T002, T018, T038, T049 đỏ trước khi viết code. T012, T023, T027, T031, T042, T074 được quan sát đỏ bằng cách tắt tạm code (xem mục “Quan sát test đỏ” bên dưới).

## Chỗ lệch quy trình và việc cần biết

- **Không còn task bỏ trống.** (Ở các lần chạy trước, một số task để trống vì hết giờ; nay đã làm xong, xem các mục trên.)
- **Đã sửa file ngoài danh sách của plan (lần 5):** `cli/commands/analyze.py` (in lý do bị chặn), `pipeline/experiments.py` (loại `quality.gate` khỏi ảnh chụp ngưỡng) và `tests/unit/test_alert_models.py`. Xem mục “Lần chạy sửa hồi quy”.
- **Cổng chất lượng mặc định bật làm vỡ test dùng dữ liệu mẫu một ngày.** Ví dụ `Q_MISSING_DAY` của dữ liệu ngày 18/12/2026 vượt 10%. Đã xử lý theo plan: tắt cổng riêng ở từng test.
- **Quy tắc `sessions` của `gate_reasons`:** nhận danh sách phiên đã biết tới `as_of`; cửa sổ là `lookback_sessions` phiên cuối. `analyze.py` dựng danh sách này bằng `calendar.add_sessions(as_of, -lookback)`. Nếu lịch nghỉ không phủ tới ngày đó, lỗi này được cô lập theo mã (mã `failed`).
- **`RunStatus` và `AlertKind` là `Literal`, không phải `Enum`:** test kiểm bằng `typing.get_args`.
- **`.pytest_tmp_ana/`** (thư mục tạm có sẵn, chưa theo dõi bởi git) làm `ruff check .` và `ruff format --check .` báo lỗi nếu quét cả thư mục gốc. Tôi chạy `ruff` trên `src tests`. Thư mục này không phải của step này.

## Test đã rà soát vì cổng chất lượng (T029, đã xong)

| File | Kết quả |
|---|---|
| `tests/unit/test_analyze_usecase.py` | 2 test vỡ (`test_a_live_forecast_from_uncommitted_code_is_saved_with_a_warning`, `test_clean_code_gives_no_warning`); thêm tham số `gate=False` cho hàm `analyze` của test và dùng ở đúng hai test này |
| `tests/integration/test_cli_analyze.py` | 2 test vỡ (`test_a_live_forecast_from_uncommitted_code_shows_a_warning`, `test_clean_code_shows_no_warning`); thêm `gate_off(config)` ghi `quality.gate.enabled: false` vào file cấu hình tạm ở đúng hai test này |
| `tests/integration/test_analyze_explanations.py` | Không vỡ (dùng ngày 28/06/2024) |
| `tests/integration/test_cli_run.py` | Không vỡ: 19 đạt (194 giây) |
| `tests/integration/test_cli_run_loop.py` | Không vỡ: 7 đạt trước khi thêm test T026; sau đó 8 đạt (xem lệnh bên dưới) |

Các test khác dùng `analysis_world` hoặc `ScriptedSource` (ví dụ `test_rerun.py`, `test_report_step.py`) chưa chạy; `scripts/check.py` sẽ cho biết còn test nào bị cổng làm vỡ.

## Quan sát test đỏ cho các task “Xác nhận thất bại”

T012, T023, T027, T031 trước đây để trống vì code đã viết xong. Lần này tôi **tắt tạm đúng phần code của task rồi chạy test**, sau đó khôi phục nguyên văn và chạy lại thấy xanh:

| Task | Cách làm | Kết quả khi tắt code |
|---|---|---|
| T012 | Ghi tạm `0009_sources.sql` chỉ còn `SELECT 1;` và bỏ `blocked` khỏi `RunStatus` | 9 test đỏ (thiếu bảng `reconciliation_results`, ràng buộc cũ, `RunStatus` thiếu `blocked`) |
| T023 | `_Analysis.gate` luôn trả `()` | 2 test của `test_analyze_gate.py` đỏ |
| T027 | Bỏ nhánh `item.symbol in blocked` trong `session_state.py` | Test T025 (`test_auto.py`) và T026 đỏ: dòng `blocked` bị ghi 2 lần vì cả ngày chạy lại |
| T031 | Bỏ `_quality_blocked_conditions` khỏi `monitor.py` | 2 test của `test_monitor_usecase.py` đỏ (không có cảnh báo `quality_blocked`) |
| T042 | Cho `fallback` được chứa `primary` | `test_a_fallback_equal_to_the_primary_source_is_rejected` đỏ. Đổi mặc định `refetch_sessions` từ 5 sang 7 thì **không** có test nào đỏ (test đọc từ yaml, không đọc mặc định của lớp) |
| T074 | Gỡ trường `reconcile` khỏi `AppConfig` | 12 test `reconcile` đỏ. Đổi riêng mặc định của `ReconcileConfig` không làm test đỏ, vì lý do như trên |

Đây là quan sát “đỏ” sau khi code đã có, không phải “đỏ trước khi viết code”; vẫn chứng minh test bắt được lỗi đúng chỗ.

## Lệnh đã chạy và kết quả thật

| Lệnh | Kết quả |
|---|---|
| `uv run pytest tests/unit/test_config_schema.py -k "gate or refetch or reconcile or fallback_equal" -x` (trước khi cài) | 1 lỗi đúng lý do: `QualityConfig` chưa có `gate` |
| `uv run pytest tests/unit/test_config_schema.py tests/unit/test_config_loader.py` | Lần 1: 1 lỗi (đường dẫn lỗi của `fallback` là `data_source`, không phải `data_source.fallback`); sửa bằng `field_validator`. Lần 2: 150 đạt |
| `uv run pytest tests/contract/test_migrator_0009.py tests/unit/test_blocked_status_models.py tests/unit/test_migrator.py tests/integration/test_cli_config_db.py` | 38 đạt |
| `uv run pytest tests/unit/test_quality_gate.py` | Trước khi cài: lỗi import `gate`. Sau: 12 đạt |
| `uv run pytest tests/integration/test_analyze_gate.py` | Lần đầu 5 lỗi vì dùng ngày 2026 mà dữ liệu mẫu không có giá (sửa sang ngày 28/06/2024). Sau: 6 đạt |
| `uv run pytest tests/unit/test_auto.py tests/unit/test_health.py` | Lần 1: 2 lỗi do `run_id` không phải UUID (lỗi của test); sửa. Sau đó `-k blocked`: 2 đạt. Phần còn lại của hai file: 52 đạt ở lần 1 |
| `uv run pytest tests/integration/test_monitor_usecase.py tests/unit/test_blocked_status_models.py` | 21 đạt |
| `uv run pytest tests/unit/test_daily_report.py` | 26 đạt (không cần sửa mã báo cáo) |
| `uv run pytest tests/unit/test_analyze_usecase.py tests/integration/test_analyze_explanations.py tests/integration/test_cli_analyze.py` | Lần 1: 4 lỗi do cổng chặn dữ liệu mẫu một ngày. Sau khi tắt cổng ở các test đó: `test_analyze_usecase.py` + `test_cli_analyze.py` đạt (28 đạt, rồi 12 đạt cho `test_cli_analyze.py` sau khi sửa `gate_off`) |
| `uv run pytest tests/unit/test_architecture.py tests/unit/test_docstrings.py tests/unit/test_lint_suppressions.py tests/unit/test_cli_help.py tests/unit/test_config_loader.py tests/unit/test_config_schema.py tests/unit/test_quality_gate.py tests/unit/test_blocked_status_models.py tests/contract/test_migrator_0009.py tests/unit/test_migrator.py` | 221 đạt |
| `uv run ruff check src tests` | `All checks passed!` (sau khi sửa 7 dòng quá dài trong test) |
| `uv run ruff format --check src tests` | `389 files already formatted` |
| `uv run mypy` | `Success: no issues found in 393 source files` (sau khi bỏ một `type: ignore` thừa) |

Lệnh của lần chạy làm tiếp:

| Lệnh | Kết quả |
|---|---|
| `uv run pytest tests/integration/test_cli_run_loop.py -q -n auto` (trước test T026) | 7 đạt (101 giây) |
| `uv run pytest tests/integration/test_cli_run_loop.py -k blocked` | Lần 1: 1 lỗi do giả định sai của test (chu kỳ đầu trả `partial`, mã thoát 1, vì mã bị chặn làm `AnalyzeResult.status` là `partial` như mã bị bỏ qua); sửa test. Lần 2: 1 đạt |
| `uv run pytest tests/unit/test_auto.py tests/integration/test_cli_run_loop.py -k blocked` (đã tắt tạm nhánh `blocked` của `session_state.py`) | 2 đỏ đúng lý do (T027) |
| `uv run pytest tests/integration/test_analyze_gate.py tests/integration/test_monitor_usecase.py -k "gate or blocked or error or quality"` (đã tắt tạm cổng và điều kiện `quality_blocked`) | 4 đỏ đúng lý do (T023, T031) |
| `uv run pytest tests/contract/test_migrator_0009.py tests/unit/test_blocked_status_models.py` (đã ghi tạm migration `0009` rỗng và bỏ `blocked`) | 9 đỏ, 3 đạt (T012) |
| `uv run pytest tests/contract/test_migrator_0009.py tests/unit/test_blocked_status_models.py tests/unit/test_migrator.py tests/unit/test_auto.py tests/integration/test_analyze_gate.py tests/integration/test_monitor_usecase.py -n auto` (sau khi khôi phục) | 88 đạt |
| `uv run pytest tests/integration/test_cli_run.py -n auto` | 19 đạt (194 giây) |
| `uv run pytest tests/unit/test_config_schema.py -k "refetch or fallback"` / `-k reconcile` (đã tắt tạm code) | đỏ như bảng trên; sau khôi phục `test_config_schema.py` + `test_config_loader.py`: 164 đạt |
| `uv run pytest tests/unit/test_bar_merge.py` trước khi sửa `bar_merge.py` | 2 đỏ, 14 đạt (T038) |
| `uv run pytest tests/unit/test_fetch_with_fallback.py tests/unit/test_ingest.py -n auto` trước khi sửa `ingest.py` | 2 đỏ, 1 lỗi import, 17 đạt (T049) |
| `uv run pytest tests/unit/test_bar_merge.py tests/unit/test_ingest.py` sau khi sửa | 32 đạt |
| `uv run pytest tests/unit/test_fetch_with_fallback.py tests/unit/test_ingest.py tests/integration/test_cli_ingest.py -n auto` | 40 đạt |
| `uv run pytest tests/unit/test_lint_suppressions.py ...` | Lần 1: 1 lỗi (`type: ignore` thiếu lý do trong test mới); thay bằng `cast`. Lần 2 (cùng `test_fetch_with_fallback.py`, `test_architecture.py`, `test_docstrings.py`): 25 đạt |
| `uv run ruff format src tests`, `ruff check src tests`, `mypy` | Lần cuối: `390 files left unchanged`, `All checks passed!`, `Success: no issues found in 394 source files` |

**Chưa chạy trong step này:** `uv run python scripts/check.py` (khoảng 27 phút), `test_rerun.py`, `test_report_step.py`, và phần còn lại của `tests/integration/`. Cả file `test_cli_run_loop.py` (8 test, gồm T026) chạy một lần trong lệnh gộp `test_architecture.py test_docstrings.py test_lint_suppressions.py test_bar_merge.py test_ingest.py test_fetch_with_fallback.py test_cli_run_loop.py -n auto`: 68 đạt, 1 lỗi (`test_every_suppression_has_a_reason`, đã sửa ở dòng trên); không có test loop nào đỏ.

## Đối chiếu với `spec.md`

Đối chiếu theo tiêu chí chấp nhận của US4:

| Tiêu chí | Trạng thái |
|---|---|
| 1. Nguồn chính lỗi, dùng dự phòng, từng dòng ghi đúng nguồn | Có mã và test (lát B) |
| 2. Tách “thiếu ngày” và “lệch giá”, đạt hoặc không theo ngưỡng | Có mã và test (lát C): `compare`, `sa reconcile`, báo cáo |
| 3. Mã có lỗi nghiêm trọng gần đây: không dự báo, báo cáo nêu lý do | Có mã và test (lát A); `sa analyze` in lý do ở màn hình và `--json` (lần 5, `test_cli_analyze.py`) |
| 4. Nhập tay và nguồn ngoài khác nhau: dùng nhập tay, báo xung đột | Có mã và test (lát D): `test_merge_actions.py`, `test_adjustment_external_actions.py`, `test_adjustment_report.py` |
| 5. Thiếu chỉ số hoặc sự kiện: ghi phần thiếu, không dừng | Chỉ số và giá điều chỉnh: lát B (`IngestReport.notes`). Sự kiện: `external = None` chạy bình thường, ghi chú “nguồn không có sự kiện” vào `LoadedActions.notes` và log (không vào báo cáo điều chỉnh) |
| 6. Khác quy ước điều chỉnh: so trên giá gốc | Có test (lát C): `compare` chỉ nhận giá đóng cửa và khối lượng gốc |

FR-020 (hạ tầng HTTP, lát E1) có mã và test với nguồn giả (`httpx.MockTransport`, đồng hồ giả). Chưa nguồn thật nào dùng nó cho đến khi lát E2 xong.

## Việc tiếp theo

1. **Chủ dự án quyết định một chỗ cần sửa file ngoài danh sách của plan:** `src/stock_analysis/pipeline/backtest.py` và `pipeline/analyze.py` truyền `external` vào `current_actions_hashes` khi có nguồn khai báo sự kiện. Chỉ cần khi lát E2 có nguồn như vậy; hiện không ảnh hưởng.
2. Chạy `uv run python scripts/check.py` và so số test với mốc T000; chạy `detect-secrets` trước khi commit.
3. Sao lưu cơ sở dữ liệu trước khi nâng bản chạy thật lên schema 9.
4. Lát E2: khảo sát nguồn, xác nhận, rồi viết adapter bằng hạ tầng E1 (xem `tasks.md`, Phase 7).
