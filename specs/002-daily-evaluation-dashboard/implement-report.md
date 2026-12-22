# Báo cáo implement: 002-daily-evaluation-dashboard (đợt US2)

Đợt US1 (chấm điểm hằng ngày) đã xong ở lần trước; báo cáo của nó nằm trong lịch sử git: `git show HEAD:specs/002-daily-evaluation-dashboard/implement-report.md`.

## Kết luận

Mã, test và tài liệu của đợt US2 đã xong: **T001–T140 đều đã tick** và `check.py` đạt toàn bộ (1850 test xanh). Phần cần máy chủ thật, đích sao lưu hoặc lệnh ngoài danh sách cho phép **chưa làm** (mục “Việc chưa làm được”); không tick thay chủ dự án.

## Task đã làm

| Lát | Task | Nội dung |
|---|---|---|
| 0 | T001 | Chạy `check.py` làm mốc |
| A | T002–T020 | Bước phụ của pipeline (`steps.py`, `PostStep`, `StepContext.notify`), `run_daily(steps, post_steps, backfill)`, `run_rerun`, lệnh `sa rerun` |
| B | T021–T058 | `MonitoringConfig`; `Alert`, `AlertRepository`, migration `0007_alerts.sql`, `SqliteAlerts`; `DiskProbe`; `find_conditions`, `run_monitor`; `sa alerts list|check|ack`; `sa health` có `alerts` |
| C | T059–T083 | `BackupConfig`, `BackupStore`, `SqliteRepository.snapshot`, `run_backup`, `run_restore`, `ResticBackupStore`, `sa backup run|list|restore|verify` |
| D | T084–T102 | `record_first_install` dùng chung, `run_cycle`, vòng lặp có `SIGTERM` và nhịp tim, `sa run loop [--once]`, che giá trị bí mật (`STOCK_PASS`), `Dockerfile`, `.dockerignore`, `docker-compose.yml`, job `docker` ở CI |
| E | T103–T132 | Gói `ops/deploy`: `settings`, `remote` (port), `preflight`, `flow`, `harden`, `paramiko_remote` (nhập chậm), `cli`; `scripts/deploy.py`; `deploy/requirements.yaml`, `deploy/server.env.example`; test quét thông tin đăng nhập; test kiến trúc cho `ops/` |
| F | T133–T140 | Test hiệu năng có `monitor`; `docs/operations.md`, `data-model.md`, `contracts/operations.md`, `quickstart.md`, `CHANGELOG.md` |

Lần chạy này làm xong lát D (phần còn thiếu: `Dockerfile`, `.dockerignore`, `docker-compose.yml`, job CI, sửa lỗi kiểu ở `cycle.py`), toàn bộ lát E và lát F. Mã và test của lát A–D đã có từ các lần chạy trước nhưng chưa được tick; lần này đã chạy lại và tick.

**Lệch quy trình test-trước-mã** (đã ghi ở từng task): T012 (lát A) và T091 (lát D) không chạy đỏ trước vì mã đã có trước test. Lát E làm đúng thứ tự: T119 xác nhận 7 file test lỗi `ModuleNotFoundError` trước khi viết mã.

## Lệnh test đã chạy và kết quả thật

| Lệnh | Kết quả |
|---|---|
| `uv run python scripts/check.py` (T140, lần cuối, sau mọi thay đổi mã và tài liệu) | `ruff format --check` (337 file), `ruff check`, `mypy` (337 file) đạt. `pytest --cov`: **1850 đạt, 0 đỏ**, 1339 giây (22 phút 19 giây), độ phủ 98,12% (yêu cầu 80%). Thoát với mã 0. Mốc ở T001 là 1436 test |
| `uv run pytest` các file lát D (`test_container_files`, `test_install_marker`, `test_cycle`, `test_loop`, `test_cli_run_loop`, `test_logging`, `test_architecture`) | 67 đạt |
| `uv run pytest` các file lát E (`test_deploy_*`, `test_no_server_credentials`, `test_architecture`, `test_docstrings`, `test_lint_suppressions`, `test_container_files`) | 160 đạt, sau khi bổ sung docstring cho 5 lớp |
| `uv run pytest tests/integration/test_evaluate_performance.py` | 3 đạt; phần chấm điểm cộng `monitor` khoảng 10,7 giây (giới hạn 300 giây) |
| `uv run ruff format`, `ruff check`, `mypy` | Đạt (337 file) |

Lỗi gặp và đã sửa trong lần chạy này: mypy ở `pipeline/cycle.py` (`finished_at` có thể `None`); ruff `E501` và `N818` (đổi `PreflightFailed` thành `PreflightError`); `test_docstrings` thiếu docstring ở 5 lớp.

## Việc chưa làm được và lý do

Các việc này đã nằm ở mục “Việc chờ chủ dự án” của `tasks.md` (không có checkbox).

| Việc | Lý do |
|---|---|
| Khai báo nhóm phụ thuộc `deploy` (`paramiko`), `default-groups`, `uv lock` | `uv lock` ngoài danh sách lệnh cho phép. **Phải xong trước khi đẩy lên CI**, vì `uv sync --locked` sẽ hỏng nếu `pyproject.toml` đổi mà `uv.lock` không đổi theo. Mã nhập `paramiko` chậm và mypy đã có `ignore_missing_imports`, nên test không bị chặn. Lần chạy này **không** sửa phần phụ thuộc của `pyproject.toml` |
| Dựng image thật; job `docker` ở CI | Agent không có Docker. `Dockerfile` chỉ được kiểm bằng test tĩnh (`test_container_files.py`) |
| Tiêu chí 1: cài lên VPS Ubuntu 24.04 mới, ≤ 30 phút | Cần `STOCK_IP`, `STOCK_USER`, `STOCK_PASS`; thông tin này không được đưa cho agent (FR-009) |
| `--harden` trên VPS thật | Như trên |
| Tiêu chí 3 (SC-007): khôi phục từ restic thật | Chưa có đích sao lưu, `RESTIC_REPOSITORY` và `RESTIC_PASSWORD` |
| SC-002: 14 phiên liên tiếp không can thiệp | Cần thời gian thật trên VPS |
| `--record-info` điền mục “Thông tin VPS” | Cần máy chủ thật |
| `detect-secrets` (T132) | Lệnh ngoài danh sách cho phép. Chạy `pre-commit run detect-secrets --all-files` trước khi commit |

## Chỗ cần chủ dự án quyết định

1. **`pipeline/auto.py` chưa truyền `post_steps` cho `run_daily`.** File này không nằm trong mục “File sẽ thêm／sửa” của plan nên không được sửa. Hệ quả: `sa run auto` (Windows Task Scheduler) không chạy `monitor`. Trên Linux không ảnh hưởng vì `run_cycle` gọi `run_monitor` riêng. Khi làm US3 và US6, `report` và `learn` cũng cần đường này, nên nên thêm `auto.py` vào danh sách được sửa.
2. **Image cần `git`.** `AppContext.analysis_setup()` gọi `read_code_version` (cần `git rev-parse HEAD`), mà `.dockerignore` loại `.git/` và deploy dùng `git archive`. Nên `Dockerfile` cài `git` và tạo một commit nội bộ cho mã trong image (thông điệp `image of <commit thật>`). Cách này giữ được `adapters/code_version.py` nguyên, nhưng `code_commit` ghi vào dự báo trên máy chủ là commit nội bộ của image, không phải commit của repo. Truy ngược về commit thật qua thông điệp commit. Nếu muốn ghi thẳng commit thật, cần thêm `code_version.py` vào danh sách file được sửa (đọc biến môi trường `GIT_COMMIT`).
3. **Sao lưu chưa gồm “trạng thái học” của US6** (FR-010). Hiện chưa có trạng thái học. Khi làm US6, trạng thái đó phải nằm trong cơ sở dữ liệu hoặc `data/artifacts` để được sao lưu.
4. **`config/default.yaml` trên máy chủ không tự cập nhật khi cài lại** (chỉ chép file còn thiếu). Khóa mới luôn có mặc định nên không gây lỗi.

## Đối chiếu với `spec.md` (US2)

| Yêu cầu | Nơi đáp ứng | Test |
|---|---|---|
| FR-006 bước phụ, lỗi không làm mất dự báo | `pipeline/steps.py`, `pipeline/daily.py` | `test_daily.py`, `test_steps.py` |
| FR-007 chạy bù, không thông báo, không là dự báo thật | `pipeline/rerun.py`, `sa rerun` | `test_rerun.py` (một tháng so với chạy đúng ngày), `test_cli_rerun.py` |
| FR-008 một lệnh, kiểm tra máy, cài lại giữ dữ liệu | `ops/deploy/{preflight,flow,cli}.py` | `test_deploy_preflight.py`, `test_deploy_flow.py`, `test_deploy_cli.py` |
| FR-009 không lộ thông tin đăng nhập; gia cố khi xác nhận | `ops/deploy/{settings,harden,paramiko_remote}.py`, `logging_setup.py` | `test_no_server_credentials.py`, `test_deploy_harden.py`, `test_deploy_known_hosts.py`, `test_logging.py` |
| FR-010 sao lưu mã hóa, khôi phục | `pipeline/backup.py`, `adapters/backup/restic.py` | `test_backup_pipeline.py`, `test_restic_store.py`, `test_backup_restore.py`, `test_cli_backup.py` |
| FR-011 5 loại cảnh báo, gom trùng | `pipeline/monitor.py`, bảng `alerts` | `test_monitor_conditions.py`, `test_monitor_usecase.py`, `test_repository_alerts.py`, `test_cli_alerts.py` |

| Tiêu chí | Trạng thái |
|---|---|
| 1. Máy mới, ≤ 30 phút | Tự động: trình tự và thứ tự bước kiểm bằng `Remote` giả. **Thủ công: chưa làm** |
| 2. Thiếu RAM, đĩa, phần mềm thì dừng | Có test xanh, mỗi ca nêu mục thiếu và số liệu |
| 3. Khôi phục cho đúng kết quả cũ | Có test xanh với kho giả (băm từng bảng và file). **restic thật: chưa làm** |
| 4. Chạy bù một tháng | Có test xanh |
| 5. Bước tái học lỗi | Có test xanh với bước giả tên `learn`; kiểm lại với bước thật ở US6 |
| 6. Không lộ thông tin đăng nhập | Có test xanh (luồng với `Remote` giả, mọi đường lỗi, quét file git). `detect-secrets` chưa chạy |
| 7. Mỗi tình huống một cảnh báo | Có test xanh (ba lần chạy liên tiếp vẫn một dòng `open`) |

SC-006 có test (`test_cli_run_loop.py`). SC-008 có test (`test_evaluate_performance.py`). SC-002 và SC-007 chưa nghiệm thu được (xem trên). Không thấy chỗ thiếu so với spec trong phạm vi các việc agent làm được, nên không thêm task mới; ba chỗ ở “Chỗ cần chủ dự án quyết định” cần sửa file ngoài danh sách.

## Để chạy tiếp

1. Chạy `uv lock` sau khi thêm nhóm `deploy` (xem tasks.md), commit cùng `uv.lock`.
2. `pre-commit run detect-secrets --all-files`.
3. Nghiệm thu thủ công theo `docs/operations.md`, mục “Nghiệm thu thủ công”; ghi kết quả vào báo cáo này.
