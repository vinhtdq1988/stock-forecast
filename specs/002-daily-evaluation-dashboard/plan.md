# Kế hoạch: Chấm điểm hằng ngày, dashboard và mở rộng kiểm định (Phase 2) — đợt US2

**Spec**: [spec.md](spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md) (F9.01 bước 7–10, F9.03, F10.01, F10.02, F10.03) · **Constitution**: [constitution.md](../../.specify/memory/constitution.md)

## Ghi chú về phạm vi và spec

**Phạm vi plan này: chỉ User Story 2 (US2) — hệ thống tự chạy trên máy chủ.** US1 đã xong (xem phụ lục cuối file). US3–US6 lập plan riêng, theo thứ tự US3 → US6, mỗi đợt dùng được độc lập. Bản plan đầy đủ của US1 nằm trong lịch sử git: `git show HEAD:specs/002-daily-evaluation-dashboard/plan.md`.

**Spec không mâu thuẫn với constitution hay `requirements.md`, nhưng có 6 chỗ chưa rõ hoặc phụ thuộc đợt sau.** Plan chọn cách xử lý dưới đây. Chủ dự án đổi ý thì sửa plan, không cần sửa spec.

| # | Chỗ chưa rõ | Cách plan xử lý |
|---|---|---|
| 1 | FR-006 và tiêu chí 5 nói pipeline có thêm bước tái học và báo cáo, nhưng nội dung của chúng thuộc US6 (tái học) và US3 (báo cáo hằng ngày). | US2 làm **cơ chế bước phụ** (đăng ký bước, cô lập lỗi, ghi `pipeline_runs`, cảnh báo khi lỗi) và bước `monitor` thật. Bước `learn`, `report` chỉ là chỗ cắm, chưa có nội dung. Tiêu chí 5 được kiểm bằng một bước giả lỗi; kiểm lại với bước thật khi làm US6 và US3. Bước nào chưa đăng ký thì không ghi dòng `ok` giả. |
| 2 | FR-011 cần chỗ hiện cảnh báo, nhưng dashboard (F8.05) thuộc US3. | US2 lưu cảnh báo vào bảng `alerts` và cho xem bằng `sa alerts` và `sa health`. US3 đọc bảng này. Theo F10.03, độ tươi dữ liệu và phiên bị lỡ vẫn được tính lúc xem ở US3, nên báo được cả khi pipeline chết hẳn. |
| 3 | `requirements.md` C-06 coi **địa chỉ, người dùng, mật khẩu** (`STOCK_IP`, `STOCK_USER`, `STOCK_PASS`) đều là thông tin không được ghi ra. Nhưng F10.01 bảo ghi “Thông tin VPS” vào `docs/operations.md`. | Chỉ ghi hệ điều hành, số CPU, RAM, đĩa, phiên bản Docker. **Không ghi địa chỉ và người dùng.** Mọi thông báo của script gọi nơi đích là “máy chủ”. |
| 4 | FR-007: “chạy bù không gửi thông báo”, nhưng kênh thông báo (F8.04) thuộc Phase 3. | Chưa có kênh nào để gửi. Plan đặt sẵn cờ `notify = False` trong ngữ cảnh bước khi chạy bù và có test kiểm cờ; kênh sau này phải tuân theo cờ. |
| 5 | “Đích sao lưu” chưa có (spec cho phép làm tiếp, nhưng phần sao lưu không nghiệm thu được). | Làm đủ mã sao lưu và kiểm bằng kho giả. **Nghiệm thu FR-010 và SC-007 cần chủ dự án cung cấp đích sao lưu và mật khẩu kho.** |
| 6 | Hệ điều hành máy chủ chưa chọn. | Chọn **Ubuntu Server 24.04 LTS** (hỗ trợ dài hạn, có gói Docker chính thức). Bước kiểm tra cấu hình dừng và báo rõ nếu máy là bản khác. |

**Việc chờ chủ dự án** (không chặn viết mã, chỉ chặn nghiệm thu): một VPS Ubuntu 24.04 mới với `STOCK_IP`, `STOCK_USER`, `STOCK_PASS`; đích sao lưu và mật khẩu kho; thời gian chạy tay các mục “nghiệm thu thủ công” ở phần kiểm thử.

## Cách tiếp cận

Chia US2 thành 6 lát. Lát đầu làm và kiểm được hoàn toàn trên máy phát triển; việc đụng tới máy chủ thật đặt cuối.

| Lát | Nội dung | Yêu cầu |
|---|---|---|
| A | Bước phụ của pipeline hằng ngày và lệnh `sa rerun` (chạy lại, chạy bù) | FR-006, FR-007 |
| B | Cảnh báo (bảng `alerts`) và bước `monitor`; `sa alerts`; `sa health` hiện cảnh báo | FR-011 |
| C | Sao lưu và khôi phục: `sa backup run/list/restore/verify` | FR-010 |
| D | Chạy tự động trên Linux: `sa run loop`, `Dockerfile`, `docker-compose.yml`, job CI dựng image | FR-008, FR-011 |
| E | Công cụ triển khai `scripts/deploy.py`: kiểm tra cấu hình máy, cài, gia cố | FR-008, FR-009 |
| F | Tài liệu vận hành, nghiệm thu trên VPS thật | SC-002, SC-007 |

**Các quyết định chính và lý do**

| Việc | Chọn | Lý do |
|---|---|---|
| Bộ lập lịch trên Linux | Lệnh `sa run loop` chạy trong container: mỗi `schedule.retry_minutes` phút gọi `run_auto`, rồi `monitor`, rồi sao lưu nếu đến hạn. Docker `restart: unless-stopped` | `run_auto` tự suy ra việc cần làm từ lịch giao dịch và dữ liệu, nên tick bị lỡ chỉ làm chậm chứ không mất việc. Không cần cấu hình cron hay systemd trên máy chủ, nên một lệnh triển khai là đủ. `sa schedule` (Windows Task Scheduler) giữ nguyên cho máy cá nhân |
| Đóng gói | Docker + docker-compose, một service `app`. Service `web` và proxy TLS thêm ở US3 | Theo NFR-08 và F10.01. Container chạy bằng user không phải root |
| Mã hóa và chính sách giữ bản sao lưu | `restic` (cài trong image), bọc sau port `BackupStore` | restic đã có mã hóa, kiểm tra toàn vẹn, kho S3 hoặc SFTP và chính sách giữ theo ngày/tuần/tháng (`forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6`). Tự viết lại những thứ này dễ sai hơn |
| Bản chụp cơ sở dữ liệu | `sqlite3.Connection.backup()` vào thư mục tạm trước khi đẩy lên | Nhất quán khi `app` đang ghi. File SQLite sống không được chép thẳng |
| Cảnh báo | Bảng `alerts`, khóa `(kind, subject)` khi đang mở | Gom trùng bằng ràng buộc dữ liệu, không bằng so sánh chuỗi trong mã |
| Triển khai | `scripts/deploy.py` gọi mã trong `src/stock_analysis/ops/deploy/`, nói chuyện với máy chủ qua port `Remote` | Logic kiểm tra và gia cố cần test, nên nằm trong `src/` và kiểm bằng `Remote` giả. Chỉ lớp SSH thật mới cần `paramiko` |
| Thư viện SSH | `paramiko`, đặt trong nhóm phụ thuộc `deploy` (không vào image) | Theo gợi ý của F10.01. Mật khẩu chỉ nằm trong bộ nhớ. Image chạy trên máy chủ không cần thư viện này |
| Mã `trigger` của lần chạy bù | Giữ `manual` | Cột `trigger` có ràng buộc `CHECK IN ('manual','auto')`; đổi cần dựng lại bảng `pipeline_runs`, rủi ro không đáng |

## File sẽ thêm／sửa

**Lát A — bước phụ và chạy bù**

- `src/stock_analysis/pipeline/steps.py` — thêm: danh sách bước theo thứ tự (`ingest`, `quality`, `adjust`, `analyze`, `evaluate`, `monitor`, `learn`, `report`), hàm `parse_steps("a,b")` từ chối tên lạ và nêu danh sách hợp lệ, kiểu `PostStep` (tên + hàm nhận `StepContext`, trả `StepOutcome`), `StepContext` (có cờ `notify`).
- `src/stock_analysis/pipeline/daily.py` — sửa: nhận `steps` (mặc định tất cả), `post_steps` và `backfill`. Chạy các bước phụ sau `evaluate`, mỗi bước bọc `try/except`, ghi một dòng `pipeline_runs` (`ok`/`failed`), lỗi không đổi `DailyResult.status` và không làm mất dự báo. Khi `backfill`, `status` tính theo “có dự báo cho mọi khung trong lần chạy này” thay vì “có dự báo thật”, vì dự báo bù không bao giờ là dự báo thật.
- `src/stock_analysis/pipeline/rerun.py` — thêm: `run_rerun(...)` lặp qua các ngày giao dịch trong `[from, to]`, mỗi ngày một `run_id` mới (khóa `pipeline_runs` là `run_id, step, symbol`), gọi `run_daily(backfill=True, trigger="manual")`, bỏ bước `monitor` với ngày không phải phiên gần nhất, ngày vượt phiên gần nhất là `ConfigError`. Tóm tắt từng ngày.
- `src/stock_analysis/cli/commands/rerun.py` — thêm: `sa rerun --from --to [--steps] [--symbols] [--config] [--json]`. Giữ khóa chạy cho cả khoảng ngày. Có tuyên bố miễn trừ như `sa run daily`.
- `src/stock_analysis/cli/commands/run.py` — sửa: `fill_daily` in cảnh báo khi bước phụ lỗi.
- `src/stock_analysis/cli/composition.py` — sửa: `AppContext.post_steps()` trả danh sách bước phụ đang có (US2: chỉ `monitor`; US3 và US6 thêm `report`, `learn`).

**Lát B — cảnh báo và giám sát**

- `src/stock_analysis/core/models.py` — sửa: thêm `AlertKind` (`pipeline_failed`, `pipeline_missed`, `data_stale`, `disk_high`, `backup_failed`) và `Alert`.
- `src/stock_analysis/core/ports.py` — sửa: thêm `AlertRepository` (`raise_alert`, `resolve_alerts`, `acknowledge`, `list_alerts`) và `DailyRepository` (gộp `EvaluationRepository` với `AlertRepository`).
- `src/stock_analysis/adapters/storage/sqlite/migrations/0007_alerts.sql` — thêm: bảng `alerts` và index duy nhất có điều kiện.
- `src/stock_analysis/adapters/storage/sqlite/alerts.py` — thêm: `SqliteAlerts`.
- `src/stock_analysis/adapters/storage/sqlite/repository.py` — sửa: thêm `SqliteAlerts`; thêm `snapshot(to)` dùng cho sao lưu (lát C).
- `src/stock_analysis/adapters/system_probe.py` — thêm: tỉ lệ đĩa đã dùng của ổ chứa `data/`.
- `src/stock_analysis/pipeline/monitor.py` — thêm: hàm thuần `find_conditions(...)` (từ `HealthReport`, tỉ lệ đĩa, dòng `backup` gần nhất, cấu hình) và `run_monitor(...)` (mở cảnh báo mới, cập nhật cảnh báo đang mở, tự đóng cảnh báo đã hết điều kiện, ghi dòng `pipeline_runs` bước `monitor`).
- `src/stock_analysis/cli/commands/alerts.py` — thêm: `sa alerts list [--all]`, `sa alerts check`, `sa alerts ack <id>`.
- `src/stock_analysis/cli/commands/health.py` — sửa: in thêm cảnh báo đang mở và đưa vào khung JSON.
- `src/stock_analysis/config/schema.py` — sửa: thêm `MonitoringConfig` và `AppConfig.monitoring` (có mặc định, như `evaluation`).
- `config/default.yaml` — sửa: thêm `monitoring: {disk_percent_max: 80, data_stale_sessions: 1}`.
- `specs/001-trend-forecast-poc/contracts/config.md` — sửa: thêm cùng khóa vào khối yaml, vì `test_default_yaml_is_valid_and_matches_the_contract` đòi hai bên khớp từng khóa.

**Lát C — sao lưu và khôi phục**

- `src/stock_analysis/core/errors.py` — sửa: thêm `BackupError`.
- `src/stock_analysis/core/ports.py` — sửa: thêm `BackupStore` (`backup`, `list`, `restore`, `forget`, `check`) và `SnapshotInfo`.
- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `specs/001-.../contracts/config.md` — sửa: thêm `BackupConfig` (`enabled`, `every_hours`, `max_age_hours`, `keep_daily`, `keep_weekly`, `keep_monthly`; mặc định `enabled: false`, 24, 36, 7, 4, 6). Địa chỉ kho và mật khẩu kho **không** nằm trong cấu hình, chỉ nằm trong biến môi trường của máy chủ.
- `src/stock_analysis/pipeline/backup.py` — thêm: `run_backup(...)` dựng thư mục tạm (bản chụp cơ sở dữ liệu, `config/`, kho thô, `data/artifacts` trừ `cache/`), ghi `manifest.json` (sha256 từng file), gọi `BackupStore.backup`, rồi `forget` theo chính sách và `check`. Ghi dòng `pipeline_runs` bước `backup`; lỗi thì `BackupError`, mở cảnh báo `backup_failed`; thành công thì đóng cảnh báo. Thêm `run_restore(...)` kiểm `manifest.json` sau khi lấy về, từ chối thư mục đích không rỗng.
- `src/stock_analysis/adapters/backup/restic.py` — thêm: `ResticBackupStore` gọi `restic` qua `Runner` truyền vào (cùng kiểu `WindowsTaskScheduler`). Mật khẩu và địa chỉ kho đi bằng biến môi trường của tiến trình con, không đi qua đối số dòng lệnh.
- `src/stock_analysis/cli/commands/backup.py` — thêm: `sa backup run|list|restore --to <thư mục> [--snapshot]|verify`.
- `src/stock_analysis/cli/composition.py` — sửa: `AppContext.backup_store()` và `disk_probe()`.

**Lát D — chạy tự động trên Linux**

- `src/stock_analysis/pipeline/cycle.py` — thêm: `run_cycle(...)` gồm `run_auto`, `run_monitor`, sao lưu nếu đến hạn (`backup.every_hours`); mỗi phần cô lập lỗi, lỗi một phần không chặn phần sau.
- `src/stock_analysis/adapters/scheduler/loop.py` — thêm: vòng lặp có `sleep` tiêm vào được, bắt `SIGTERM` để thoát gọn, ghi file nhịp tim `data/artifacts/loop.heartbeat` sau mỗi chu kỳ.
- `src/stock_analysis/cli/commands/run.py` — sửa: thêm `sa run loop [--once]`. Mỗi chu kỳ mở lại `open_app` để đọc cấu hình mới; một chu kỳ lỗi chỉ được ghi log rồi chạy tiếp. **Lần chạy đầu ghi dòng `schedule_install`** (chỉ khi chưa có), vì `build_health` lấy mốc bắt đầu đếm phiên lỡ từ `since`, rồi `schedule.active_from`, rồi dòng này (`pipeline/health.py`). Trên Linux không có `sa schedule install`, nên thiếu dòng này thì `start` là `None`, `sa health` không thấy phiên nào bị lỡ và cảnh báo `pipeline_missed` không bao giờ phát (SC-006). Hàm `_record_first_install` hiện nằm trong `cli/commands/schedule.py`; chuyển sang chỗ dùng chung rồi cho cả hai lệnh gọi.
- `Dockerfile` — thêm: nhiều tầng, `python:3.13-slim`, cài phụ thuộc bằng `uv sync --locked --no-default-groups` (không chỉ `--no-dev`, vì `deploy` nằm trong `default-groups` và `paramiko` không được vào image), cài `restic`, user không phải root, `HEALTHCHECK` kiểm tuổi file nhịp tim, `TZ=Asia/Ho_Chi_Minh`.
- `.dockerignore` — thêm: loại `data/`, `.env`, `.venv/`, `.git/`, `secrets/`.
- `docker-compose.yml` — thêm: service `app` (`sa run loop`), giới hạn bộ nhớ dưới 4 GB, `env_file: .env`, thư mục `data/` và `config/` gắn từ `/opt/stock-analysis/` trên máy chủ để cài lại không mất dữ liệu.
- `.github/workflows/check.yml` — sửa: thêm job `docker` (trên `ubuntu-latest`) dựng image, kiểm `sa --help` chạy được bằng user không phải root.
- `src/stock_analysis/logging_setup.py` — sửa: thêm `STOCK_PASS` vào các tên bí mật; thêm hàm đăng ký **giá trị** bí mật cần che (mật khẩu thật), để che cả khi nó nằm giữa một câu lỗi không có từ khóa.

**Lát E — công cụ triển khai**

- `pyproject.toml` và `uv.lock` — sửa: thêm nhóm phụ thuộc `deploy` (`paramiko`) và đưa vào `[tool.uv] default-groups` cùng `dev`, để `uv sync --locked` ở CI vẫn cài đủ cho mypy và test. Cần kiểm lại khi chạy `uv lock`.
- `deploy/requirements.yaml` — thêm: cấu hình tối thiểu (2 vCPU, RAM, đĩa, hệ điều hành được hỗ trợ, cổng phải trống), theo C-01 và có dung sai vì máy “4 GB” báo nhỏ hơn 4 GiB.
- `deploy/server.env.example` — thêm: chỉ có **tên** biến cho kho sao lưu (`RESTIC_REPOSITORY`, `RESTIC_PASSWORD`, khóa truy cập kho), không có giá trị.
- `src/stock_analysis/ops/deploy/settings.py` — thêm: đọc `STOCK_IP`, `STOCK_USER`, `STOCK_PASS`; thiếu biến nào thì dừng và nêu **tên** biến (không nêu giá trị); đăng ký ba giá trị với bộ che bí mật.
- `src/stock_analysis/ops/deploy/remote.py` — thêm: port `Remote` (`run`, `put`, `close`) và kết quả lệnh.
- `src/stock_analysis/ops/deploy/paramiko_remote.py` — thêm: cài `Remote` bằng `paramiko`, cổng 22. Khóa máy chủ: lần đầu ghi vào `~/.stock-analysis/known_hosts` và cảnh báo; lần sau khác khóa thì dừng.
- `src/stock_analysis/ops/deploy/preflight.py` — thêm: hàm thuần đọc kết quả `/etc/os-release`, `nproc`, `/proc/meminfo`, `df`, `docker --version`, `docker compose version`, cổng đang mở, múi giờ; trả danh sách kiểm tra đạt/không đạt kèm lý do cụ thể (“thiếu RAM: có 1,9 GiB, cần 3,5 GiB”).
- `src/stock_analysis/ops/deploy/flow.py` — thêm: trình tự cài: preflight → (cài Docker nếu có `--install-docker`) → đồng bộ mã (`git archive` của commit hiện tại) → tạo thư mục và chép `config/` **chỉ khi file chưa có** → ghi `.env` mode 600 → `docker compose build` và `up -d` → `sa db migrate` → kiểm tình trạng container. Không đụng `data/`.
- `src/stock_analysis/ops/deploy/harden.py` — thêm: `--harden`, chỉ chạy khi người vận hành gõ xác nhận (hoặc truyền `--confirm-harden`). Thứ tự bắt buộc: cài khóa công khai → **đăng nhập thử bằng khóa ở một kết nối mới** → ghi cấu hình sshd tắt mật khẩu → `sshd -t` → nạp lại sshd → `ufw` cho cổng 22 rồi mới bật → cài `fail2ban`. Bước kiểm tra nào lỗi thì dừng, không tắt mật khẩu.
- `src/stock_analysis/ops/deploy/cli.py` — thêm: tham số `--install-docker`, `--harden`, `--confirm-harden`, `--dry-run` (chỉ preflight), `--record-info` (ghi khối “Thông tin VPS” vào `docs/operations.md`, không có địa chỉ và người dùng).
- `scripts/deploy.py` — thêm: vỏ mỏng gọi `ops.deploy.cli`.

**Lát F — tài liệu**

- `docs/operations.md` — thêm: cài đặt, tường lửa, cập nhật bản vá, xem log, chạy tay (`docker compose exec app sa ...`), sao lưu và khôi phục, xử lý sự cố, mục “Thông tin VPS”, danh sách nghiệm thu thủ công.
- `specs/002-daily-evaluation-dashboard/data-model.md` — sửa: thêm bảng `alerts`, quy tắc cảnh báo.
- `specs/002-daily-evaluation-dashboard/contracts/operations.md` — thêm: các lệnh `sa rerun`, `sa alerts`, `sa backup`, `sa run loop`, `scripts/deploy.py`; biến môi trường; khóa cấu hình `monitoring`, `backup`; khung JSON; mã thoát.
- `specs/002-daily-evaluation-dashboard/quickstart.md` — sửa: thêm cách triển khai lần đầu, chạy bù, khôi phục.
- `CHANGELOG.md` — sửa: ghi tính năng mới.

**Test** (đặt tên theo thư mục hiện có)

- `tests/unit/test_steps.py` — thêm: `parse_steps`, thứ tự bước, tên lạ.
- `tests/unit/test_daily.py`, `tests/unit/test_auto.py`, `tests/integration/test_cli_run.py` — sửa: bước phụ, lỗi bước phụ không đổi `status`, `backfill`.
- `tests/integration/test_rerun.py`, `tests/integration/test_cli_rerun.py` — thêm.
- `tests/unit/test_monitor_conditions.py`, `tests/contract/test_repository_alerts.py`, `tests/integration/test_monitor_usecase.py`, `tests/integration/test_cli_alerts.py` — thêm.
- `tests/unit/test_config_schema.py`, `tests/unit/test_migrator.py`, `tests/integration/test_cli_config_db.py` — sửa: khóa `monitoring`, `backup`; phiên bản schema 7 (kiểm lại các chỗ ghi cứng số 6).
- `tests/unit/test_backup_pipeline.py`, `tests/unit/test_restic_store.py`, `tests/integration/test_backup_restore.py`, `tests/integration/test_cli_backup.py` — thêm. Kèm `tests/helpers/directory_backup_store.py`: kho giả chép thư mục, dùng chung cho các test trên.
- `tests/unit/test_cycle.py`, `tests/unit/test_loop.py`, `tests/integration/test_cli_run_loop.py` — thêm. `test_cli_run_loop.py` kiểm thêm: chạy `sa run loop --once` trên cơ sở dữ liệu trống ghi đúng một dòng `schedule_install` (chạy lần hai không ghi thêm), rồi bỏ lỡ một phiên thì `sa health` và `sa alerts check` thấy phiên đó.
- `tests/unit/test_deploy_settings.py`, `test_deploy_preflight.py`, `test_deploy_flow.py`, `test_deploy_harden.py`, `test_deploy_known_hosts.py` — thêm. Kèm `tests/helpers/fake_remote.py`: `Remote` giả ghi lại lệnh và trả kết quả theo kịch bản.
- `tests/unit/test_no_server_credentials.py` — thêm: quét file được git theo dõi, log và đầu ra tìm giá trị của ba biến (xem phần kiểm thử).
- `tests/unit/test_logging_setup.py` — sửa: `STOCK_PASS` và giá trị đã đăng ký bị che.
- `tests/unit/test_architecture.py` — sửa nếu cần: giữ cho `ops/` không bị `core/` import.
- `tests/integration/test_evaluate_performance.py` — sửa: thêm bước `monitor` vào phép đo SC-008.

## Dữ liệu／giao diện thay đổi

**Migration `0007_alerts.sql`** (phiên bản schema 6 → 7). Bảng `alerts` **được phép sửa**, khác `forecasts` và `forecast_outcomes`: cảnh báo là thông tin vận hành, không phải bằng chứng (xem mục Constitution).

| Cột | Ý nghĩa |
|---|---|
| `alert_id` | Khóa chính |
| `kind` | Một trong 5 loại ở bảng dưới |
| `subject` | Đối tượng của cảnh báo (phiên, `data`, `disk`, `backup`) |
| `message` | Nội dung cho người đọc |
| `first_seen_at`, `last_seen_at`, `occurrences` | Lần đầu thấy, lần cuối thấy, số lần phát hiện |
| `status` | `open` hoặc `resolved` |
| `resolved_at`, `resolution` | Thời điểm đóng; `auto` (hết điều kiện) hoặc `ack` (người dùng xác nhận) |

Index duy nhất `(kind, subject) WHERE status = 'open'`: phát hiện lại cùng điều kiện thì cập nhật `last_seen_at` và `occurrences`, **không sinh dòng mới** (FR-011 “gom cảnh báo trùng”).

**Quy tắc cảnh báo của bước `monitor`** (chạy mỗi chu kỳ của `sa run loop`, mỗi lần `run_daily` cho phiên gần nhất và khi gọi `sa alerts check`):

| `kind` | Điều kiện | `subject` | Đóng khi |
|---|---|---|---|
| `pipeline_missed` | `build_health` báo phiên `missed` (quá hạn mà không có lần chạy nào) | `<phiên>` | Chỉ đóng bằng `sa alerts ack`, vì phiên lỡ không tự lành |
| `pipeline_failed` | Phiên chưa đủ dự báo thật nhưng có lần chạy; hoặc dòng bước phụ (`evaluate`, `monitor`, `learn`, `report`) của phiên gần nhất ở trạng thái `failed` | `<phiên>` hoặc `<phiên>:<bước>` | Có dòng `ok` mới hơn cho cùng phiên hoặc bước |
| `data_stale` | Ngày dữ liệu mới nhất cách phiên đích hơn `monitoring.data_stale_sessions` phiên (mặc định 1) | `data` | Hết cách |
| `disk_high` | Đĩa chứa `data/` đã dùng quá `monitoring.disk_percent_max` (mặc định 80%) | `disk` | Xuống dưới ngưỡng |
| `backup_failed` | Dòng `backup` gần nhất `failed`, hoặc không có dòng `ok` nào trong `backup.max_age_hours` giờ (khi `backup.enabled`) | `backup` | Có dòng `backup` `ok` mới hơn |

**Cấu hình mới** (đều có mặc định, nên file cấu hình cũ vẫn hợp lệ; chỉ đổi `config_version`, không đổi `model_spec_version`, và test sẽ kiểm điều này như ở đợt US1):

```yaml
monitoring: {disk_percent_max: 80, data_stale_sessions: 1}
backup: {enabled: false, every_hours: 24, max_age_hours: 36, keep_daily: 7, keep_weekly: 4, keep_monthly: 6}
```

Trên máy chủ, `config/local.yaml` (đã nằm trong `.gitignore`, loader đã đọc) đặt `backup.enabled: true`.

**Biến môi trường** (không bao giờ vào mã, cấu hình, log hay tài liệu):

| Biến | Dùng ở | Ghi chú |
|---|---|---|
| `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` | Máy người vận hành, cho `scripts/deploy.py` | Mật khẩu chỉ ở trong bộ nhớ. Sau `--harden` không cần `STOCK_PASS` nữa |
| `RESTIC_REPOSITORY`, `RESTIC_PASSWORD`, khóa truy cập kho | File `.env` mode 600 trên máy chủ, do deploy ghi từ biến môi trường cùng tên của người vận hành | Không đi qua đối số dòng lệnh |

**CLI mới**: `sa rerun`, `sa alerts list|check|ack`, `sa backup run|list|restore|verify`, `sa run loop`; `scripts/deploy.py`. `sa health` thêm khóa `alerts`. Mã thoát theo quy ước hiện có của `run_command`; `sa rerun` có ngày không đủ dự báo thì `partial`.

**Cấu trúc trên máy chủ**: `/opt/stock-analysis/{data,config,.env}`. Cài lại chỉ thay mã và image, không ghi đè `data/`, và chỉ chép file `config/` còn thiếu.

**Hợp đồng ngoài**: chưa có API hay dashboard. `alerts` và `pipeline_runs` là giao diện cho US3.

## Cách kiểm thử

Test viết trước mã (constitution II). Thứ tự làm đúng thứ tự lát. Ánh xạ tiêu chí chấp nhận của US2:

| Tiêu chí | Cách kiểm |
|---|---|
| 1. Máy mới, triển khai ≤ 30 phút | **Thủ công** trên VPS thật, có đồng hồ bấm giờ. Tự động: `test_deploy_flow.py` chạy cả trình tự với `Remote` giả và kiểm thứ tự bước, không có bước nào cần can thiệp |
| 2. Thiếu RAM, đĩa, phần mềm thì dừng và nêu thiếu gì | `test_deploy_preflight.py` với kết quả lệnh mẫu: thiếu RAM, thiếu đĩa, thiếu Docker, sai hệ điều hành, cổng bận. Mỗi ca dừng **trước khi** cài gì và thông báo nêu đúng mục thiếu cùng số liệu |
| 3. Khôi phục lên máy sạch cho đúng kết quả cũ | `test_backup_restore.py`: dựng dữ liệu (dự báo, kết quả chấm, báo cáo), sao lưu bằng kho giả, khôi phục vào thư mục trống, so băm từng bảng `forecasts`, `forecast_outcomes`, `signal_outcomes`, `baseline_outcomes` và băm từng file báo cáo. Kiểm `manifest.json` bắt được file bị sửa. **Thủ công** khôi phục từ restic thật lên VPS sạch |
| 4. Chạy bù một tháng | `test_rerun.py`: một tháng dữ liệu mẫu, đồng hồ giả. Chạy đúng ngày từng phiên để có bản chuẩn, rồi chạy `sa rerun` trên cơ sở dữ liệu thứ hai. So từng ngày: nhãn, điểm tin cậy, tín hiệu và `input_hash` giống nhau; `live_eligible` của bản bù là `False`; `sa health` vẫn coi các phiên đó là lỡ; không có thông báo (cờ `notify` là `False`) |
| 5. Bước tái học lỗi | `test_daily.py`: đăng ký một bước phụ giả tên `learn` ném lỗi. Dự báo đã lưu còn nguyên, `DailyResult.status` không đổi, dòng `learn` `failed`, bước `report` giả vẫn chạy, có cảnh báo `pipeline_failed`. Kiểm lại với bước thật ở US6 |
| 6. Không lộ thông tin đăng nhập | `test_no_server_credentials.py`: (a) chạy toàn bộ luồng `deploy` với `Remote` giả và mật khẩu mẫu rất lạ; ép lỗi kết nối, preflight không đạt, lệnh trên máy chủ lỗi; kiểm mật khẩu, địa chỉ và người dùng mẫu **không** có trong stdout, stderr, log, mọi thông báo lỗi và file tạo ra. (b) Quét mọi file git theo dõi tìm dạng `STOCK_PASS=<giá trị>`. (c) `detect-secrets` của pre-commit |
| 7. Mỗi tình huống một cảnh báo | `test_monitor_usecase.py`: giả lập từng điều kiện của bảng quy tắc (pipeline lỗi, phiên lỡ, dữ liệu cũ, đĩa đầy, sao lưu lỗi). Chạy `monitor` ba lần liên tiếp: vẫn đúng một dòng `open`, `occurrences = 3`. Hết điều kiện thì tự đóng, riêng `pipeline_missed` chỉ đóng bằng `ack` |

Kiểm thêm:

- **FR-008, “giữ nguyên dữ liệu khi cài lại”**: `test_deploy_flow.py` chạy trình tự hai lần, kiểm không có lệnh nào xóa hay ghi đè `data/` và `config/` đã có.
- **FR-009, gia cố**: `test_deploy_harden.py` kiểm thứ tự (đăng nhập thử bằng khóa **trước** khi tắt mật khẩu), `sshd -t` lỗi thì không nạp lại, không có xác nhận thì không chạy gì. **Thủ công** sau `--harden` trên VPS thật: đăng nhập bằng mật khẩu bị từ chối, khóa vẫn vào được, `ufw status` chỉ có cổng 22.
- **Khóa máy chủ SSH**: `test_deploy_known_hosts.py`: lần đầu ghi và cảnh báo, lần sau khác khóa thì dừng.
- **Container**: job `docker` ở CI dựng image và chạy `sa --help` bằng user không phải root. **Thủ công**: sau khi dựng lại container, dữ liệu còn nguyên (F10.01).
- **Vòng lặp**: `test_loop.py` và `test_cycle.py` với `sleep` giả và đồng hồ giả: một chu kỳ lỗi không dừng vòng lặp; `SIGTERM` thoát gọn; nhịp tim được ghi; sao lưu chỉ chạy khi đến hạn; thứ tự `auto` → `monitor` → `backup`, lỗi phần nào không chặn phần sau.
- **restic**: `test_restic_store.py` kiểm lệnh dựng ra (chính sách giữ đúng 7/4/6, không có mật khẩu trong đối số, lỗi của restic thành `BackupError` kèm ngữ cảnh). restic thật chỉ kiểm bằng cách thủ công; test cố ý không phụ thuộc file thực thi `restic` vì CI không cài.
- **Không đổi hành vi cũ**: toàn bộ test hiện có vẫn xanh; `config_version` đổi nhưng `model_spec_version` không đổi.
- **Kiến trúc**: `test_architecture.py` vẫn qua; `BackupStore` và `AlertRepository` là port, `core/` không import `ops/` hay adapter.
- **Hiệu năng (SC-008)**: đo lại `sa run daily` 5 mã có thêm bước `monitor`, vẫn dưới 5 phút.
- **Chất lượng mã**: `uv run python scripts/check.py` (ruff, mypy, test docstring, test chặn `noqa`).

**Nghiệm thu thủ công trên VPS thật** (ghi kết quả vào `implement-report.md`, không tick thay chủ dự án): tiêu chí 1 (bấm giờ), phần restic thật của tiêu chí 3, sau `--harden`, và SC-002 (14 phiên liên tiếp không can thiệp, đếm bằng `sa health` và `sa alerts list --all`). SC-007 cần đích sao lưu từ chủ dự án.

## Rủi ro

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| `--harden` tắt mật khẩu khi khóa chưa dùng được, người vận hành mất quyền vào máy chủ | Cao | Đăng nhập thử bằng khóa ở kết nối mới trước khi tắt mật khẩu; `sshd -t` trước khi nạp lại; giữ kết nối cũ đến khi xong; chỉ chạy khi có xác nhận; test thứ tự |
| Mật khẩu hoặc địa chỉ máy chủ lọt vào log, thông báo lỗi, file | Cao | Đăng ký giá trị thật với bộ che bí mật; thông báo của script chỉ nói “máy chủ”; test với giá trị mẫu trên mọi đường lỗi; `detect-secrets`; `.env` mode 600 và nằm trong `.gitignore`, `.dockerignore` |
| Mất mật khẩu kho restic thì không giải mã được bản sao lưu | Cao | `docs/operations.md` yêu cầu cất mật khẩu ở nơi tách khỏi máy chủ; `sa backup verify` kiểm giải mã được; khôi phục thử là một phần nghiệm thu |
| Mã restic chỉ kiểm bằng kho giả và `Runner` giả, nên lỗi tích hợp thật chỉ lộ khi nghiệm thu | Trung bình | Kiểm lệnh dựng ra chặt; khôi phục thật trên VPS sạch là bước nghiệm thu bắt buộc, không bỏ qua |
| Chủ dự án chưa có đích sao lưu hoặc VPS | Trung bình | Đã nêu ở đầu plan. Các lát A, B, C, D làm và kiểm được không cần máy chủ; phần chưa nghiệm thu ghi rõ trong báo cáo, không tick giả |
| Mọi thứ chết cùng nhau (máy chủ sập) thì bước `monitor` cũng không chạy, không có cảnh báo | Trung bình | Chấp nhận ở US2 (R-16, không có thông báo đẩy). US3 tính phiên bị lỡ và độ tươi dữ liệu **lúc xem**, nên người mở dashboard vẫn thấy. Vòng lặp tự thoát hoặc treo được Docker khởi động lại nhờ `HEALTHCHECK` và `restart` |
| Chạy bù cần file CafeF của ngày cũ mà nguồn không còn phục vụ | Trung bình | Kho thô giữ file đã tải, nên `ingest` dùng lại file đã có. Nếu thiếu thì ngày đó báo lỗi rõ và các ngày khác vẫn chạy; có thể bỏ bước `ingest` bằng `--steps` |
| Dự báo chạy bù bị tính nhầm là dự báo thật | Trung bình | Không thêm cờ mới: giữ nguyên quy tắc `is_live_eligible` theo thời điểm tạo. Test so sánh với bản chạy đúng ngày và kiểm `live_eligible` |
| Bảng `alerts` cho phép sửa, trái tinh thần chỉ-thêm của các bảng bằng chứng | Thấp | Chỉ chứa thông tin vận hành, không dùng để tính thống kê. Ghi trong mục Constitution. Sự kiện gốc vẫn nằm ở `pipeline_runs` (chỉ thêm theo khóa) |
| Thêm `paramiko` làm tăng bề mặt phụ thuộc | Thấp | Chỉ ở nhóm `deploy`, không vào image chạy trên máy chủ; khóa phiên bản bằng `uv.lock` |
| `docker compose build` trên máy chủ 2 vCPU, 4 GB chậm hoặc hết bộ nhớ | Thấp | Dùng wheel dựng sẵn (`uv sync --locked`); đo ở lần nghiệm thu 30 phút; nếu chậm, chuyển sang dựng image ở máy người vận hành rồi `docker save` và `load` |
| Tên cột và giá trị cứng `6` của phiên bản schema nằm rải rác trong test | Thấp | Tìm theo `rg "\b6\b"` ở `test_migrator.py`, `test_cli_config_db.py` như đã làm ở đợt US1 |
| Máy chủ khác múi giờ làm lệch giờ chạy | Thấp | Cấu hình đã có `market_rules.timezone`; container đặt `TZ`; preflight ghi múi giờ máy chủ và cảnh báo nếu lệch |

## Kiểm tra constitution và ngoại lệ

| Nguyên tắc | Đánh giá |
|---|---|
| I. Đúng thời điểm | Không đụng tới phân tích. Chạy bù dùng `as_of` của ngày đó như cũ; test so với chạy đúng ngày |
| II. Test trước | Mỗi lát bắt đầu bằng test và bước “xác nhận thất bại” trong `tasks.md` |
| III. Kiểm theo loại thành phần | Adapter có contract test (`alerts`) và test lệnh dựng ra (restic); CLI và pipeline có test tích hợp với cơ sở dữ liệu tạm; không gọi mạng và không dùng giờ hệ thống |
| IV. Chất lượng mã | Ngưỡng đĩa, dữ liệu cũ, chính sách giữ và cấu hình máy tối thiểu nằm trong cấu hình hoặc `deploy/requirements.yaml`, không viết cứng |
| V. Bằng chứng trung thực | Dự báo và kết quả chấm không đổi. Ngoại lệ ở dưới |
| VI. Lõi độc lập | `BackupStore`, `AlertRepository`, `Remote` là port; restic, SQLite, paramiko nằm ngoài lõi |
| Bí mật | FR-009 được kiểm bằng test quét và test đường lỗi |

**Complexity Tracking** (ngoại lệ cần chủ dự án duyệt)

| Phức tạp thêm | Vì sao cần | Phương án đơn giản hơn đã cân nhắc |
|---|---|---|
| Bảng `alerts` được sửa (cập nhật `occurrences`, đóng cảnh báo) | Gom cảnh báo trùng là yêu cầu của FR-011 | Chỉ thêm dòng, rồi gom khi đọc: mỗi chu kỳ 30 phút sinh một dòng, bảng phình và “đúng một cảnh báo” khó kiểm |
| Gói `ops/` và thư viện `paramiko` | Một lệnh triển khai có gia cố, kiểm tra trước, cần SSH có kiểm tra khóa máy chủ | Script `bash` chạy tay qua `ssh`: không đọc được mật khẩu từ biến môi trường một cách an toàn, và không test được |
| Vòng lặp riêng `sa run loop` thay vì cron hoặc systemd timer | Một lệnh triển khai, không cần quyền cấu hình hệ điều hành ngoài Docker | systemd timer trên máy chủ: phải cài và cấu hình ngoài container, khó kiểm trong test |

---

## Phụ lục: đợt US1 (đã xong)

Đợt US1 (chấm điểm hằng ngày) đã làm xong và `check.py` đạt; còn 4 việc chờ chủ dự án (commit và chạy `sa evaluate` trên cơ sở dữ liệu thật), xem [implement-report.md](implement-report.md) và [tasks.md](tasks.md). Phần dưới giữ lại vì `tasks.md`, `data-model.md` và `contracts/evaluation.md` dẫn tới đây.

### Quy tắc chấm

- **Đáo hạn**: ngày đích = phiên thứ `N` sau `as_of` theo lịch giao dịch, với `N = forecast.label_rule.horizon_sessions` (giá trị đã lưu, không đọc lại cấu hình). Chấm khi ngày đích ≤ ngày dữ liệu mới nhất.
- **Lợi suất**: `adj_close[đích] / adj_close[t] − 1`. Cả hai giá lấy từ `adjust_series(bars, actions, as_of=ngày đích)`, tức cùng một bộ sự kiện đã biết, nên cổ tức cổ phiếu trong khoảng `(t, đích]` không tạo nhãn “giảm” giả.
- **Nhãn thực**: so lợi suất với `±label_rule.thr` đã lưu. Dùng chung hàm `classify_return` với `make_labels`, không viết lại quy tắc so sánh.
- **Trạng thái kết quả**:

| Trạng thái | Khi nào | Vào thống kê chính |
|---|---|---|
| `ok` | Có đủ giá, không nghi vấn | Có (nếu là dự báo thật đầu tiên) |
| `unevaluable` | Mã tạm ngừng (`suspended_from` ≤ ngày đích); mã có giá sau ngày đích nhưng thiếu giá đúng ngày đích; dự báo không có `thr`; không dựng được baseline vì thiếu nhãn học | Không |
| `suspect` | `close` thô ngày `t` hiện tại lệch `ref_close` quá `evaluation.revision_tolerance` (nguồn đã sửa dữ liệu quá khứ); hoặc trong `(t, đích]` có `Q_PRICE_JUMP` ở lần `quality` gần nhất, hoặc chỗ lệch `price_mismatch` (nghi thiếu sự kiện) | Không |

- **Chưa có giá**: mã chưa có giá nào từ ngày đích trở đi (chưa nạp, hoặc nạp lỗi) thì **chưa chấm**, không ghi kết quả; lần chạy sau tự chấm. Danh sách “chờ dữ liệu” kèm lý do nằm trong kết quả lệnh, để mọi dự báo đáo hạn đều có kết quả hoặc có lý do chưa chấm (SC-001). Sự kiện suy ra (`inferred`) không bị coi là nghi vấn, theo FR-303.
- **Baseline sống**: tính lại tại `t` chỉ từ dữ liệu ≤ `t`, bằng đúng quy trình của engine backtest: chuỗi giá điều chỉnh bằng sự kiện có `ex_date` ≤ `t`, nhãn học theo `LabelsConfig` lấy từ bản chụp cấu hình của `forecast.config_version` (để đổi `labels.k` về sau không đổi baseline cũ), mốc học và khoảng cách an toàn (`embargo`) theo `backtest.*`, seed theo `backtest.seed` và khóa `mã|khung|ngày`. Năm baseline: `random`, `majority`, `persistence`, `buy_hold`, `climatology`.
- **Chấm từng phương pháp**: với mỗi tín hiệu của dự báo, `hit` = hướng đúng nhãn thực (tăng ↔ `UP`, đi ngang ↔ `SIDEWAYS`, giảm ↔ `DOWN`), kèm Brier của vector `q_i` từ `signal_probs`. Tín hiệu rỗng (`is_empty`) vẫn ghi, đánh dấu `informative = 0` để thống kê sau này loại ra (F6.03).
- **Chấm lại** (`sa evaluate --rescore`): tính lại cho dự báo đã có kết quả; nếu nội dung giống kết quả hiện hành thì không ghi gì, nếu khác (dữ liệu hoặc sự kiện đã đổi) thì ghi dòng mới có `supersedes` trỏ về dòng cũ.

### Hai chỗ chưa rõ của US1 và cách đã xử lý

| # | Chỗ chưa rõ | Cách xử lý |
|---|---|---|
| 1 | Spec nói kết quả chấm xem được qua “báo cáo hằng ngày hiện có”, nhưng báo cáo hằng ngày (F8.02) thuộc US3. | Đợt US1 có đường xem riêng: `sa evaluate`, tóm tắt trong `sa run daily`, và file `evaluation/<run_id>.md`. |
| 2 | FR-001 chấm “mọi dự báo”, FR-003 chỉ cho dự báo thật **đầu tiên** vào thống kê chính. | Chấm tất cả; view `scoring_outcomes` quyết định cái nào vào thống kê chính. |
