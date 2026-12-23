# Vận hành trên máy chủ

Hướng dẫn cài, theo dõi và khôi phục hệ thống chạy tự động trên một máy chủ Linux. Lệnh `sa` và cấu hình chung xem [README.md](../README.md); chi tiết từng lệnh xem [contracts/operations.md](../specs/002-daily-evaluation-dashboard/contracts/operations.md).

## Hệ thống chạy thế nào

Một container `app` chạy lệnh `sa run loop`. Cứ mỗi `schedule.retry_minutes` phút (mặc định 30), nó làm lần lượt ba việc:

1. `run_auto`: tự xét có phiên nào cần chạy không rồi chạy (nạp dữ liệu, kiểm tra, điều chỉnh, phân tích, chấm điểm).
2. `monitor`: tìm sự cố và ghi cảnh báo.
3. Sao lưu, nếu bật `backup.enabled` và đã đến hạn `backup.every_hours`.

Một phần lỗi không chặn phần sau. Bỏ lỡ một lượt (máy tắt, mạng đứt) chỉ làm chậm, không mất việc, vì `run_auto` luôn tự suy ra việc còn thiếu.

## Máy chủ cần gì

Yêu cầu nằm trong [deploy/requirements.yaml](../deploy/requirements.yaml); công cụ triển khai kiểm trước khi cài.

| Mục | Tối thiểu |
|---|---|
| Hệ điều hành | Ubuntu Server 24.04 LTS |
| CPU | 2 vCPU |
| RAM | 2 GB (máy báo từ 1,9 GiB trở lên vẫn đạt). Máy ít RAM có thể hết bộ nhớ khi dựng image; nếu gặp, thêm swap |
| Đĩa | còn trống 8 GiB |
| Cổng | Không đòi cổng nào còn trống (hệ thống chưa mở cổng ra ngoài; dashboard ở đợt sau sẽ thêm yêu cầu); SSH ở cổng 22 |
| Phần mềm | Docker và `docker compose` (có thể để công cụ tự cài) |

Người dùng đăng nhập phải là `root`, hoặc có `sudo` không hỏi mật khẩu.

## Cài lần đầu

Làm trên **máy của bạn**, trong thư mục dự án, sau khi đã commit (công cụ chỉ đẩy commit hiện tại lên máy chủ).

1. Đặt thông tin đăng nhập bằng biến môi trường. **Không ghi vào file, không dán vào chat hay tài liệu.**

   ```powershell
   $env:STOCK_IP = "<địa chỉ máy chủ>"
   $env:STOCK_USER = "<người dùng>"
   $env:STOCK_PASS = "<mật khẩu>"
   ```

2. Nếu muốn bật sao lưu, đặt thêm các biến ở [deploy/server.env.example](../deploy/server.env.example) (`RESTIC_REPOSITORY`, `RESTIC_PASSWORD`, và khóa truy cập kho nếu là S3). Công cụ ghi chúng vào `/opt/stock-analysis/.env` trên máy chủ với quyền 600.
3. Công cụ cần thư viện SSH `paramiko`. Nhóm phụ thuộc `deploy` chưa được khóa trong `uv.lock` (xem “Việc chờ chủ dự án” trong [tasks.md](../specs/002-daily-evaluation-dashboard/tasks.md)); trong lúc chờ, cài tạm bằng `uv pip install paramiko`.
4. Kiểm tra máy chủ mà chưa cài gì:

   ```
   uv run python scripts/deploy.py --dry-run
   ```

   Thiếu mục nào, công cụ nêu mục đó cùng số liệu, ví dụ `thiếu RAM: có 1,5 GiB, cần 1,9 GiB`.
5. Cài:

   ```
   uv run python scripts/deploy.py --install-docker
   ```

   `--install-docker` chỉ cần khi máy chưa có Docker. Lần đầu kết nối, công cụ ghi khóa của máy chủ vào `~/.stock-analysis/known_hosts` và in dấu vân tay: hãy so với dấu vân tay mà nhà cung cấp VPS hiển thị. Lần sau mà khóa khác thì công cụ dừng.
6. Bật sao lưu: trên máy chủ, tạo `/opt/stock-analysis/config/local.yaml` với nội dung `backup: {enabled: true}`, rồi khởi động lại container (xem “Chạy tay”).

### Gia cố SSH và tường lửa (nên làm)

```
uv run python scripts/deploy.py --harden --public-key ~/.ssh/id_ed25519.pub
```

Công cụ hỏi xác nhận (gõ `GIA CO`); thêm `--confirm-harden` để bỏ qua câu hỏi khi chạy không có người. Thứ tự làm, để không bao giờ tự khóa mình ngoài máy chủ:

1. Cài khóa công khai.
2. **Đăng nhập thử bằng khóa ở một kết nối mới.** Không được thì dừng, chưa tắt mật khẩu.
3. Tắt đăng nhập bằng mật khẩu, kiểm `sshd -t`, nạp lại sshd, rồi đăng nhập thử bằng khóa lần nữa. Không được thì hoàn lại.
4. Tường lửa `ufw`: mở cổng 22 rồi mới bật.
5. Cài `fail2ban`.

Sau bước này không cần `STOCK_PASS` nữa. Cần khóa riêng nằm cạnh khóa công khai (`~/.ssh/id_ed25519`).

## Cấu trúc trên máy chủ

```
/opt/stock-analysis/
├── data/      dữ liệu: cơ sở dữ liệu, kho thô, báo cáo, log. Không bao giờ bị xóa khi cài lại
├── config/    cấu hình của máy chủ. Cài lại chỉ chép thêm file còn thiếu, không ghi đè
├── .env       bí mật của kho sao lưu, quyền 600
└── release/   mã nguồn của lần cài gần nhất (thay mới mỗi lần), chứa docker-compose.yml
```

`config/default.yaml` trên máy chủ không tự cập nhật khi cài lại. Khóa mới trong bản sau luôn có mặc định nên không gây lỗi; nếu muốn đổi giá trị, đặt vào `config/local.yaml`.

## Cập nhật

- **Cập nhật phần mềm của hệ thống:** chạy lại `scripts/deploy.py` (không cần `--install-docker`). Công cụ thay `release/`, dựng lại image, giữ nguyên `data/` và `config/`, rồi chạy `sa db migrate`.
- **Bản vá hệ điều hành:** đăng nhập và chạy `sudo apt-get update && sudo apt-get upgrade -y`; khởi động lại máy khi bản vá kernel yêu cầu. Container tự chạy lại (`restart: unless-stopped`).

## Xem log

Chạy trong `/opt/stock-analysis/release`:

| Việc | Lệnh |
|---|---|
| Log theo thời gian thực | `docker compose logs -f app` |
| Container còn sống không | `docker compose ps` (cột trạng thái có `healthy`) |
| File log của ứng dụng | `/opt/stock-analysis/data/logs/stock_analysis.jsonl` |

Container báo `unhealthy` khi file `data/artifacts/loop.heartbeat` quá 2 giờ không được ghi, nghĩa là vòng lặp treo.

## Chạy tay

Trong `/opt/stock-analysis/release`:

```
docker compose exec app sa health            # tình trạng các phiên gần đây
docker compose exec app sa alerts list       # cảnh báo đang mở
docker compose exec app sa run daily         # chạy ngay phiên gần nhất
docker compose restart app                   # khởi động lại sau khi sửa config/local.yaml
```

Lệnh chạy tay và vòng lặp dùng chung một khóa nên không giẫm lên nhau. Nếu gặp “đang bị khóa” (mã thoát 3), chờ lệnh kia xong.

### Chạy bù

Sau khi máy tắt, `sa run loop` tự chạy phiên đến hạn gần nhất ở lượt kế tiếp, còn các phiên đã lỡ thì hiện ở `sa health` và thành cảnh báo `pipeline_missed`. Muốn chạy lại cả một khoảng ngày:

```
docker compose exec app sa rerun --from 2026-12-01 --to 2026-12-18
```

Dự báo chạy bù **không phải dự báo thật** và không gửi thông báo. Xem [quickstart.md](../specs/002-daily-evaluation-dashboard/quickstart.md).

## Cảnh báo

`sa alerts list` liệt kê cảnh báo đang mở. Mỗi tình huống chỉ có một cảnh báo, kèm số lần thấy.

| Loại | Nghĩa | Việc cần làm |
|---|---|---|
| `pipeline_missed` | Có phiên quá hạn mà chưa có lần chạy nào | Xem log, chạy `sa run daily --date <ngày>` hoặc `sa rerun`; rồi `sa alerts ack <số>` |
| `pipeline_failed` | Phiên chưa đủ dự báo, hoặc một bước phụ lỗi | Xem `errors` trong `sa health --json`; tự đóng khi có lần chạy `ok` mới hơn |
| `data_stale` | Dữ liệu mới nhất cũ hơn `monitoring.data_stale_sessions` phiên | Kiểm tra nguồn CafeF, chạy `sa ingest` |
| `disk_high` | Đĩa chứa `data/` đã dùng quá `monitoring.disk_percent_max` (80%) | Dọn đĩa hoặc mở rộng ổ; tự đóng khi xuống dưới ngưỡng |
| `backup_failed` | Sao lưu lỗi, hoặc quá `backup.max_age_hours` giờ chưa có bản mới | Xem “Sao lưu và khôi phục”; tự đóng khi có bản `ok` mới |

Chỉ `pipeline_missed` không tự đóng, vì phiên lỡ không tự lành.

## Nguồn dữ liệu

Mặc định hệ thống chỉ dùng CafeF (`data_source.primary`). Có thể thêm **nguồn dự phòng** để vẫn có dữ liệu khi CafeF lỗi, và để đối chiếu số liệu giữa hai nguồn.

### Bật nguồn dự phòng

1. Sửa `config/default.yaml` (hoặc file cấu hình riêng): `data_source.fallback: [<id nguồn>]`. Nguồn dự phòng không được trùng nguồn chính.
2. Nếu nguồn cần khóa API: đặt khóa trong file `.env` trên máy chủ, **không** đặt trong `config/`:

   ```
   SA_DATA_SOURCE__<ID>__API_KEY=<khóa>
   ```

   Chỉ ghi **tên** biến trong `deploy/server.env.example`, không ghi giá trị. Khóa không được xuất hiện trong log, thông báo lỗi hay bản chụp cấu hình.
3. Chạy `sa run daily` như thường. Nguồn chính trả `failed` thì hệ thống thử nguồn dự phòng theo thứ tự. Nguồn chính trả `not_published` (chưa đăng dữ liệu) thì **vẫn chờ**, không chuyển nguồn.

Mỗi dòng giá ghi đúng nguồn đã trả file. Nguồn dự phòng thiếu chỉ số hoặc giá điều chỉnh thì phần thiếu được ghi vào bản tóm tắt của `sa ingest`; đó không phải lỗi.

Nạp tay từ một nguồn: `sa ingest --source <id>` (không chuyển dự phòng).

### Cảnh báo về nguồn dữ liệu và chất lượng

| Loại | Nghĩa | Việc cần làm |
|---|---|---|
| `source_fallback` | Phiên gần nhất chỉ có dữ liệu từ nguồn dự phòng | Xem vì sao nguồn chính lỗi (log, `sa health --json`). Tự đóng khi sang phiên mới mà nguồn chính phục hồi |
| `reconcile_failed` | Giá hoặc khối lượng của một mã lệch giữa hai nguồn quá ngưỡng, hoặc hai nguồn thiếu ngày quá ngưỡng | Đọc `reports/reconcile/<run_id>.md`, xem tỷ số trung vị (lệch đơn vị?), rồi quyết định tin nguồn nào. Tự đóng khi lần đối chiếu mới nhất là `PASS` |
| `quality_blocked` | Mã có lỗi dữ liệu nghiêm trọng trong 20 phiên gần nhất, nên **không có dự báo** | Xem lý do trong báo cáo ngày hoặc `sa alerts list`, sửa dữ liệu rồi chạy `sa quality` và `sa analyze`. Tự đóng khi mã hết bị chặn |

Muốn tạm tắt cổng chất lượng: `quality.gate.enabled: false`. Chỉ nên làm khi đã biết dữ liệu sai ở đâu, vì cổng tồn tại để tránh dự báo từ dữ liệu hỏng.

### Chạy `sa reconcile` bằng tay

```
sa reconcile                          # chỉ đọc kho thô, không gọi mạng
sa reconcile --fetch                  # nhờ mỗi nguồn lấy phiên gần nhất trước khi so (có gọi mạng)
sa reconcile --symbols VNM,VCB --sources csv_cafef,<id> --from 2026-11-01 --to 2026-12-18
```

Mã thoát 0 khi mọi cặp đạt, 1 khi có cặp `FAIL`. Chi tiết ở [contracts/sources.md](../specs/002-daily-evaluation-dashboard/contracts/sources.md).

### Trước khi nâng cấp bản chạy thật

Schema cơ sở dữ liệu lên phiên bản 9 (dựng lại ba bảng, thêm bảng `reconciliation_results`). **Sao lưu cơ sở dữ liệu trước** (`sa backup run`), vì migration không đảo ngược được.

## Sao lưu và khôi phục

Sao lưu dùng `restic`: mã hóa, chống trùng, giữ 7 bản theo ngày, 4 theo tuần, 6 theo tháng. Mỗi bản có cơ sở dữ liệu (bản chụp nhất quán), `config/`, kho thô và `data/artifacts` (trừ `cache/`), cùng `manifest.json` ghi băm từng file. **Không có `.env`.**

> **Cất mật khẩu kho (`RESTIC_PASSWORD`) ở nơi tách khỏi máy chủ**, ví dụ trình quản lý mật khẩu. Mất nó thì không giải mã được bản sao lưu, và máy chủ hỏng thì mất luôn cả bản ghi mật khẩu nếu chỉ cất ở đó.

```
docker compose exec app sa backup run       # sao lưu ngay
docker compose exec app sa backup list      # các bản đang có
docker compose exec app sa backup verify    # kiểm kho toàn vẹn và giải mã được
```

### Khôi phục lên máy chủ sạch

1. Cài như “Cài lần đầu”, với **cùng** `RESTIC_REPOSITORY` và `RESTIC_PASSWORD`.
2. Dừng ứng dụng và khôi phục vào một thư mục mới (lệnh từ chối thư mục đã có nội dung, nên không ghi đè gì):

   ```
   cd /opt/stock-analysis/release
   docker compose stop app
   mkdir -p /opt/stock-analysis/restore && chown 10001:10001 /opt/stock-analysis/restore
   docker compose run --rm -v /opt/stock-analysis/restore:/restore app sa backup restore --to /restore/out
   ```

   Lệnh đối chiếu từng file với `manifest.json`; file nào sai băm thì báo lỗi.
3. Chép vào chỗ cũ (kết quả có bốn thư mục `db/`, `config/`, `raw/`, `artifacts/`):

   ```
   cd /opt/stock-analysis
   cp -r restore/out/db/. data/db/
   cp -r restore/out/raw/. data/raw/
   cp -r restore/out/artifacts/. data/artifacts/
   chown -R 10001:10001 data
   ```

   `config/` chỉ chép khi muốn lấy lại cấu hình cũ.
4. Khởi động lại và kiểm: `docker compose up -d`, rồi `docker compose exec app sa health`.

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| `deploy.py` báo thiếu biến môi trường | Đặt `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` ở máy bạn (chỉ nêu tên biến, không nêu giá trị) |
| `deploy.py` báo khóa máy chủ đã đổi | Máy chủ vừa được dựng lại, hoặc có người đứng giữa đường truyền. Xác minh với nhà cung cấp, chỉ khi chắc chắn mới xóa dòng của máy chủ trong `~/.stock-analysis/known_hosts` |
| Container `unhealthy` hoặc cứ khởi động lại | `docker compose logs app`; thường do `config/local.yaml` sai cú pháp |
| `sa run loop` báo lỗi ở bước `analysis_setup` hoặc `git` | Image dựng thiếu commit; chạy lại `scripts/deploy.py` |
| Sao lưu báo thiếu `RESTIC_REPOSITORY` hoặc `RESTIC_PASSWORD` | Đặt hai biến rồi chạy lại `scripts/deploy.py` để ghi `.env` |
| Đĩa đầy | `docker system prune -f` (bỏ image cũ), kiểm `data/logs` và `data/artifacts` |
| Mất quyền đăng nhập sau `--harden` | Dùng bảng điều khiển (console) của nhà cung cấp VPS, xóa `/etc/ssh/sshd_config.d/00-stock-analysis-hardening.conf`, chạy `systemctl reload ssh` |

## Thông tin VPS

Phần này do `scripts/deploy.py --record-info` điền. Chỉ có phần cứng và phiên bản Docker; **không ghi địa chỉ hay người dùng** của máy chủ.

<!-- vps-info:begin -->
| Mục | Giá trị |
|---|---|
| Hệ điều hành | (chưa ghi) |
| CPU | (chưa ghi) |
| RAM | (chưa ghi) |
| Đĩa (tổng) | (chưa ghi) |
| Docker | (chưa ghi) |
<!-- vps-info:end -->

## Nghiệm thu thủ công

Các mục dưới đây cần máy chủ thật nên không có test tự động. Ghi kết quả vào `implement-report.md`, không tick thay chủ dự án.

- [ ] **Tiêu chí 1:** trên VPS Ubuntu 24.04 mới, `scripts/deploy.py --install-docker` chạy xong trong **≤ 30 phút**, không cần can thiệp.
- [ ] **Cài lại:** chạy `scripts/deploy.py` lần hai; `data/` còn nguyên và container dựng lại chạy bình thường.
- [ ] **Sau `--harden`:** đăng nhập bằng mật khẩu bị từ chối, đăng nhập bằng khóa vẫn vào được, `ufw status` chỉ có cổng 22.
- [ ] **Tiêu chí 3 (SC-007):** khôi phục từ kho restic thật lên VPS sạch; báo cáo cũ cho đúng kết quả cũ.
- [ ] **SC-002:** 14 phiên liên tiếp tự chạy không can thiệp, đếm bằng `sa health` và `sa alerts list --all`.
- [ ] **Dựng lại image:** dữ liệu còn nguyên sau khi dựng lại container; job `docker` ở CI xanh.
