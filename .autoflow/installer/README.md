# Cài autoflow lên một máy

Bộ cài này tạo một **venv riêng** cho autoflow và đặt lệnh `autoflow` lên PATH của *người dùng hiện tại*
(không cần quyền admin, không đụng Python hệ thống). Chạy lại script = nâng cấp.

## Cần có trên máy đích

| Thứ | Bắt buộc? | Ghi chú |
|-----|-----------|---------|
| Python 3.11+ | **có** | Windows: `winget install Python.Python.3.13`. Bản `python` của Microsoft Store không tính |
| `git` | có (để chạy feature) | run chạy trên branch `autoflow/<run-id>` |
| `claude` (Claude Code CLI) | có (để chạy AI thật) | cài và **đăng nhập** trên từng máy |
| `codex` (Codex CLI) | tùy chọn | reviewer/dự phòng; đăng nhập trên từng máy |

Bộ cài **không** cài các thứ trên, chỉ kiểm và báo thiếu. Kiểm trước khi cài: `install.cmd -Check` / `./install.sh --check`.

## Cài

Windows (PowerShell hoặc cmd; `install.cmd` đã bỏ qua ExecutionPolicy):

```powershell
.\install.cmd                                   # mặc định: %LOCALAPPDATA%\autoflow
.\install.cmd -Prefix D:\tools\autoflow         # đổi nơi cài
.\install.cmd -NoPath                           # không sửa PATH
```

Linux / macOS / Git Bash:

```sh
./install.sh                                    # mặc định: ~/.local/share/autoflow + lệnh ở ~/.local/bin
./install.sh --prefix /opt/autoflow --bin-dir ~/bin --add-path
```

Xong thì **mở terminal mới** và chạy `autoflow --version`.

## Nguồn cài

Script tự chọn: `payload\*.whl` cạnh nó (gói đã build) → nếu có `payload\wheelhouse` thì cài **offline hoàn toàn**;
không có payload mà chạy từ checkout repo thì cài từ repo. Chỉ định tay bằng `-Source` / `--source`:
thư mục nguồn, file `.whl`, hoặc yêu cầu pip (`autoflow==0.1.0`, cần index/mirror).

## Nâng cấp / gỡ

```powershell
.\install.cmd                # nâng cấp: giải nén gói mới rồi chạy lại
.\install.cmd -Uninstall     # xóa thư mục cài + bỏ khỏi PATH
```
```sh
./install.sh                 # nâng cấp
./install.sh --uninstall
```

Gỡ/nâng cấp chỉ xóa thư mục có file `install.json` do chính bộ cài tạo; thư mục lạ bị từ chối. Kit/dự án đã dùng
autoflow (`.autoflow/` bên trong) **không bị đụng tới**.

## Bước tiếp theo

```
autoflow init-kit <thư-mục-kit> --template speckit --install-local  # template: speckit\|flow-sdd\|aidd
```

`--install-local` cài thêm một bản autoflow riêng vào `<kit>\.autoflow\` (từ wheel đi kèm bản cài này — offline được nếu
gói là gói offline), để kit chạy độc lập bằng `<kit>\.autoflow\bin\autoflow.cmd`.

## Lệnh thường dùng

Chạy trong thư mục kit/dự án. Mỗi lệnh có `--help`.

```powershell
# Kiểm tra
autoflow --version
autoflow workspace                                   # xem kit đang dùng, đường dẫn workflows/specs/runs

# Dựng workflow (làm một lần)
autoflow analyze <thư-mục-quy-trình> --dry-run       # xem trước file sẽ nạp/bỏ, chưa gọi AI
autoflow analyze <thư-mục-quy-trình>                 # -> workflows\manual_process.md (đọc và sửa)
                                                     #    thêm: --hint "<gợi ý>" --agent claude|codex --max-budget 2 --force
autoflow discover -i --max-rounds 5                  # hỏi đáp làm rõ quy trình (-i: hỏi ngay trong terminal)
autoflow propose --max-fix-rounds 3                  # -> workflows\workflow.yaml (thêm --force để ghi đè bản đã duyệt)
autoflow revise "<nhận xét>"                         # nhờ AI chỉnh, xem khác gì bằng: autoflow diff
autoflow diff --list                                 # liệt kê các version; so sánh: --from 1 --to current
autoflow validate --strict                           # --strict: cảnh báo cũng là lỗi
autoflow generate --only <script>                    # sinh script còn thiếu (đọc script trước khi duyệt)
                                                     #    thêm: --review-only (chỉ review), --no-review, --reviewer codex
autoflow approve --yes                               # -> workflows\approval.lock (--yes: không hỏi xác nhận)

# Chạy một feature speckit
mkdir specs\001-todo-cli                             # đặt brief.md vào đây
autoflow run 001-todo-cli  --allow-agent-write --ai-human --continue-on-exceed --reason "<Hết lượt mà gate review chưa đạt thì cho step qua>"

# Chạy một feature flow sdd
mkdir docs/03-changes\FEATURE-2026-001-users-copy-email                          # đặt request.md vào đây
.\.autoflow\bin\autoflow-windows.cmd run FEATURE-2026-001-users-copy-email --allow-agent-write --ai-human --continue-on-exceed --reason "<Hết lượt mà gate review chưa đạt thì cho step qua>"


autoflow approve-step <run-id> --comment "ok"        # dừng ở human gate (mã thoát 3); thêm --resume để chạy tiếp ngay
autoflow reject <run-id> --comment "..."             # từ chối + yêu cầu sửa (--comment bắt buộc); thêm --resume


autoflow ai-decide <run-id> --resume                 # cho AI quyết định điểm đang chờ human rồi chạy tiếp


.\.autoflow\bin\autoflow-windows.cmd resume <run-id>  --allow-agent-write --ai-human --continue-on-exceed --reason "Test"

autoflow resume <run-id> --max-calls 100             # run chạm trần thì nâng trần để chạy tiếp
autoflow resume <run-id> --retry-step build          # chạy lại step build (và các step phụ thuộc nó)
autoflow resume <run-id> --skip-step build           # bỏ qua step failed/chờ human, coi như đã pass

# Theo dõi
autoflow status <run-id>                             # bỏ <run-id> = run gần nhất; --stdout: in dashboard ra màn hình
autoflow metrics --run-id <run-id>                   # --no-write: không dựng lại runs\metrics.csv
```

### Tham số của `run` và `resume`

| Tham số | `run` | `resume` | Ý nghĩa |
|---|:-:|:-:|---|
| `-w, --workflow <file>` | ✓ | ✓ | `workflow.yaml` khác mặc định |
| `--root <thư-mục>` | ✓ | ✓ | Thư mục gốc dự án (`project_root`) |
| `--max-cost <USD>` | ✓ | ✓ | Trần chi phí cả run (ghi đè `guardrails.max_cost_usd`) |
| `--max-calls <n>` | ✓ | ✓ | Trần số lần gọi AI (ghi đè `guardrails.max_ai_calls`) |
| `--max-duration <giây>` | ✓ | ✓ | Trần thời gian chạy (ghi đè `guardrails.max_duration_sec`) |
| `--no-git` | ✓ | – | Không tạo branch/commit checkpoint theo step (resume theo quyết định lúc `run`) |
| `--allow-agent-write` | ✓ | ✓ | Cho agent ghi file; ở `resume` chỉ để *bật thêm* cho run đang chỉ đọc |
| `-a, --agent claude\|codex` | ✓ | ✓ | AI chính cho step không khai `agent:`; run nhớ lựa chọn khi resume |
| `--ai-human / --no-ai-human` | ✓ | ✓ | AI trả lời thay human ở human step/gate |
| `--ai-human-agent <agent>` | ✓ | ✓ | Agent trả lời thay human |
| `--ai-human-max-rejects <n>` | ✓ | ✓ | Số lần AI được từ chối mỗi step trước khi trả cho human thật (mặc định 2) |
| `--continue-on-exceed / --no-continue-on-exceed` | ✓ | ✓ | Hết lượt mà gate review chưa đạt thì cho step qua (ghi cảnh báo) |
| `--only <step>` (lặp được) | ✓ | – | Chỉ chạy các step này; step khác bỏ qua, output của chúng phải có sẵn |
| `--from-step <step>` | ✓ | ✓ | Chạy từ step này trở đi; step đứng trước mà chưa pass thì bỏ qua, step đã pass giữ nguyên (ở `run` không dùng chung `--only`; ở `resume` không dùng với `--retry-step` trên step đứng trước) |
| `--retry-step <step>` (lặp được) | – | ✓ | Chạy lại step đã xong, kèm các step phụ thuộc nó |
| `--skip-step <step>` (lặp được) | – | ✓ | Bỏ qua step đang failed/chờ human/dở dang, coi như đã pass |
| `-q, --quiet` | ✓ | ✓ | Tắt hiển thị tiến trình realtime |
| `-v, --verbose` | ✓ | ✓ | Hiện thêm lời của agent và mọi sự kiện |

Mã thoát: `0` pass · `1` lỗi/failed · `3` dừng chờ human · `130` bị Ctrl+C (chạy tiếp bằng `autoflow resume <run-id>`).
