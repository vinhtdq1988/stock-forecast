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
| Cổng | SSH ở cổng 22. Khi bật dashboard: cổng 8000 (chỉ nội bộ máy chủ) và cổng `DASHBOARD_PORT` nếu mở ra ngoài |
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
3. Cài thư viện SSH cho công cụ: `uv sync --group deploy`.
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
├── .env       bí mật của kho sao lưu và dashboard, quyền 600. Cài lại chỉ thay biến bạn đặt lần đó
└── release/   mã nguồn của lần cài gần nhất (thay mới mỗi lần), chứa docker-compose.yml
```

`config/default.yaml` trên máy chủ không tự cập nhật khi cài lại. Khóa mới trong bản sau luôn có mặc định nên không gây lỗi; nếu muốn đổi giá trị, đặt vào `config/local.yaml`.

## Cập nhật

- **Cập nhật phần mềm của hệ thống:** chạy lại `scripts/deploy.py` (không cần `--install-docker`). Công cụ thay `release/`, dựng lại image, giữ nguyên `data/` và `config/`, rồi chạy `sa db migrate`.
- **Bản vá hệ điều hành:** đăng nhập và chạy `sudo apt-get update && sudo apt-get upgrade -y`; khởi động lại máy khi bản vá kernel yêu cầu. Container tự chạy lại (`restart: unless-stopped`).

## Triển khai bản đổi model spec (US5)

Bản thêm 7 chỉ báo thống kê đổi `model_spec_version`, dù ba phương pháp mới đều tắt. Chủ dự án phải chấp nhận việc tách này trước khi đưa bản đó lên máy chủ.

1. Triển khai vào **ngày nghỉ**, trước giờ mở cửa của phiên kế tiếp.
2. Chạy `sa run auto` một lần rồi kiểm tra kết quả.
3. Chạy `sa backtest` dưới model spec mới để scorecard có dải kỳ vọng.

Nếu triển khai giữa phiên, `sa run auto` có thể tạo thêm một bộ dự báo thứ hai cho cùng phiên, hoặc ghi “Bị lỡ” oan khi đã quá hạn.

## Đánh giá phương pháp (US5)

Làm trên máy có dữ liệu thật, trước khi bật phương pháp mới. Ngưỡng và cảnh báo xem [hợp đồng đo phương pháp](../specs/002-daily-evaluation-dashboard/contracts/validation.md).

1. Đăng ký thí nghiệm, viết giả thuyết và tiêu chí **trước khi** xem kết quả:
   `sa experiment new --id us5 --hypothesis "..." --criteria "..." --analyzers trend,momentum,volatility_breakout,volume_wyckoff,quant,patterns`
2. Đo đóng góp, dùng đúng danh sách `--analyzers` đã đăng ký:
   `sa backtest --experiment us5 --ablation --analyzers <danh sách>`
3. Đọc `ablation.md`: Δ, khoảng tin cậy, `p` đã hiệu chỉnh và số biến thể đã thử.
4. Đo độ nhạy nếu cần: `sa sensitivity --experiment us5 --grid config/sensitivity.example.yaml --analyzers <danh sách>`.
5. Đóng thí nghiệm: `sa experiment close us5 --decision accepted|rejected|inconclusive`.
6. Chỉ khi `accepted` mới bật phương pháp trong `config/local.yaml`. Bật phương pháp đổi `model_spec_version`; dự báo cũ vẫn được chấm riêng.

“Chưa đủ bằng chứng” là kết quả hợp lệ. Không nới `alpha` để có kết quả đẹp.

## Tự học (US6)

Hệ thống có thể học lại trọng số và bộ hiệu chỉnh xác suất theo lịch, nhưng **chỉ dùng bản đã được bạn duyệt**. Mặc định tự học đang tắt.

### Bật tự học

Bật làm `model_spec_version` đổi một lần: bảng điểm tách làm hai và dải kỳ vọng phải tính lại. Làm vào **ngày nghỉ**, trước giờ mở cửa của phiên kế tiếp.

1. Sao lưu: `sa backup run`. Bản này đưa schema lên phiên bản 11 và **không đảo ngược được**.
2. Triển khai bản mới, rồi thêm vào `config/local.yaml`: `learning: {enabled: true}`.
3. Chạy `sa refit --dry-run`. Lệnh tạo sẵn bộ đệm tín hiệu nên lần tái học thật sẽ nhanh hơn, và cho biết ứng viên có đạt rào chắn không.
4. Chạy `sa monitor calibrate` để đặt ngưỡng drift. Chưa có ngưỡng thì hệ thống chỉ ghi số đo, không cảnh báo.
5. Chạy `sa backtest` để có dải kỳ vọng cho model spec mới.
6. Khởi động lại container.

Giữ `learning.auto_apply: false`, trừ khi bạn chấp nhận bản mới được dùng mà không ai xem.

### Duyệt, từ chối, khôi phục

Báo cáo ngày, `sa alerts list` và `sa state list` cho biết có bản đang chờ. Trước khi duyệt, hãy xem trọng số thay đổi bao nhiêu và kết quả rào chắn.

| Việc | Lệnh |
|---|---|
| Duyệt | `sa state approve <mã> --note "..."` |
| Từ chối | `sa state reject <mã> --note "..."` |
| Quay về bản cũ | `sa state rollback --to <mã> --note "..."` |

Sau khi duyệt hoặc khôi phục, chạy lại `sa monitor calibrate`, vì ngưỡng của số đo dự báo phụ thuộc bản đang dùng. Bản chờ bị bỏ quên sẽ được nhắc sau `learning.approval_reminder_sessions` phiên (mặc định 5) và bị thay khi có bản mới hơn.

### Safe mode

Safe mode (chế độ an toàn) bật khi nguồn sửa giá quá khứ, hoặc khi drift kéo dài kèm dự báo bất thường. Từ phiên kế tiếp, hệ thống dùng trạng thái học đã duyệt trước đó và đánh dấu mọi dự báo là bất định. Chưa có bản nào trước đó thì dùng trọng số khởi tạo; riêng `meta_model` khi đó chuyển sang bỏ phiếu.

Hệ thống **không tự thoát**. Khi đã kiểm tra xong:

1. Xem lý do: `sa monitor status`.
2. Sửa dữ liệu nếu cần, ví dụ `sa quality` rồi `sa evaluate --rescore`.
3. Thoát: `sa monitor resume --reason "..."`.

### Báo cáo tuần và gói tháng

Chạy tay `sa report --type weekly` cuối tuần và `sa report --type review` cuối tháng. Gói tháng có thể đề xuất loại một phương pháp; muốn làm theo thì tự sửa cấu hình.

### Cách tính phiên cho SC-004

SC-004 đòi ít nhất một lần tái học tự chạy qua rào chắn, được duyệt, được áp dụng, và đã thử khôi phục.

- Mốc bắt đầu là phiên đầu tiên có `learning.enabled: true`. Đếm **phiên giao dịch**, không đếm ngày lịch.
- Mốc học cách nhau 20 phiên, và dự báo sau khi duyệt chỉ có ở phiên kế tiếp, nên cần khoảng 21 phiên.
- Dữ liệu học có sẵn từ Phase 1 giúp lần đầu có thể đến sớm hơn. Báo cáo nghiệm thu phải ghi ngày bật, ngày tái học, ngày duyệt và phiên đầu tiên dùng bản mới.
- `sa refit` chạy tay **không** tính là “tự chạy”.

## Thử mô hình mới và promotion

**Champion** là mô hình tạo dự báo chính. **Challenger** là mô hình ứng viên, chạy song song nhưng không vào báo cáo chính hay thông báo. **Promotion** là đưa challenger lên làm champion.

> Chỉ dùng phần này trên dữ liệu thật sau khi Phase 2 đạt nghiệm thu. `sa promote` không tự kiểm điều kiện đó.

### Trước khi triển khai bản mới

1. **Sao lưu** bằng `sa backup run`, vì `sa run` tự nâng schema (nay là 16) và không đảo ngược được. Nên thử nâng cấp trên một bản sao trước.
2. **Kiểm champion:** nếu đã từng promotion, bản mới có thể làm mã mô hình khác với bản đã duyệt. Khi đó `sa run` dừng và nêu cả hai mã, và phiên hôm đó có thể bị lỡ. Chạy thử bản mới trên bản sao dữ liệu trước.
3. **Khi bị lệch:** quay lại cấu hình hoặc commit cũ. Muốn giữ thay đổi thì đưa nó qua promotion như một challenger.

### Các bước thử một mô hình

1. Viết file phủ, chỉ ghi phần khác với cấu hình gốc. Chỉ được đổi `analyzers`, `aggregator`, `indicators`, `learning`. Danh sách `analyzers` bị thay cả, nên phải ghi đủ mọi phương pháp muốn dùng.

   ```yaml
   # config/ml.yaml
   analyzers:
     - {id: trend, enabled: true, weight: 1.0}
     - {id: momentum, enabled: true, weight: 1.0}
     - {id: volatility_breakout, enabled: true, weight: 1.0}
     - {id: ml_trend, enabled: true, weight: 1.0}
   learning: {enabled: true}
   ```

2. Đăng ký thí nghiệm **trước khi** xem kết quả: `sa experiment new --id ml1 --overlay config/ml.yaml --hypothesis "..." --criteria "..."`. Mức kém hơn được phép (`champion_challenger.non_inferiority_margin`) phải chọn trước bước này.
3. Đo trên quá khứ, từ code đã commit: `sa backtest --experiment ml1 --overlay config/ml.yaml`.
4. Bật challenger: `sa challenger add --experiment ml1 --overlay config/ml.yaml`. Tối đa 3 challenger cùng lúc.
5. Nếu mô hình có học máy: chạy `sa refit --spec <spec>`, xem bằng `sa state list`, rồi `sa state approve <mã> --note "..."`. Phiên thử chỉ được đếm sau khi có bản được duyệt.
6. Chờ đủ 60 phiên đã có kết quả ở mỗi khung. Với `h20`, cần khoảng 80 phiên giao dịch.
7. Xem đã đủ điều kiện chưa: `sa promote --spec <spec> --dry-run`.
8. Đưa lên: `sa promote --spec <spec> --confirm --note "..."`. Mô hình mới có hiệu lực từ phiên kế tiếp; dự báo cũ không đổi.

Không có challenger nào đủ điều kiện vẫn là kết quả hợp lệ. Cảnh báo mức `alert` đang mở, hoặc đang ở safe mode, thì `sa promote` luôn từ chối.

### Sau khi đổi champion

- Chạy `sa backtest` (nếu chưa có của champion mới) rồi `sa monitor calibrate`, vì ngưỡng cảnh báo suy giảm thuộc về từng mô hình.
- Các challenger còn lại phải đo lại với champion mới và đếm lại phiên thử.
- **Quay lại champion cũ:** không có đường tắt. Giữ mô hình cũ làm challenger để tiếp tục so, rồi promotion ngược lại khi đủ điều kiện.

## Mô phỏng chiến lược

Phần này thử mua bán theo dự báo trên dữ liệu quá khứ, có tính phí, thuế, trượt giá và luật giao dịch. Mọi việc chạy trên một **bản sao** cơ sở dữ liệu.

> **Luôn thêm `--config config/simulation.yaml`.** Nếu quên, `sa experiment`, `sa backtest` và `sa ingest` sẽ làm việc trên dữ liệu thật và nâng schema của nó lên 16, không đảo ngược được. Chỉ `sa simulate` tự từ chối khi không thấy dấu bản sao. Vì vậy, nên chạy trên máy không giữ dữ liệu thật đang vận hành.

### Trước lần chạy đầu

1. Đối chiếu từng dòng của `config/trading_rules_vn.yaml` với văn bản gốc, điền `source` rồi đặt `verified: true`. Còn dòng chưa đối chiếu trong giai đoạn thì lệnh từ chối chạy. Việc này do chủ dự án làm.
2. Xem lại các con số ở mục `simulation` của `config/simulation.yaml`. Sau khi đăng ký thí nghiệm thì không được đổi.

### Trình tự lệnh

```bash
uv run sa simulate init --from data/db/stock_analysis.sqlite --config config/simulation.yaml
uv run sa experiment new --id sim5 --hypothesis "..." --criteria "Bảng FR-016" --config config/simulation.yaml
uv run sa quality --config config/simulation.yaml
uv run sa adjust --config config/simulation.yaml
uv run sa backtest --experiment sim5 --config config/simulation.yaml
uv run sa simulate run --experiment sim5 --backtest <run_id của backtest> --config config/simulation.yaml
uv run sa simulate report <run_id của mô phỏng> --config config/simulation.yaml
uv run sa simulate decide <run_id của mô phỏng> --config config/simulation.yaml
```

- `--from` là file ở khóa `storage.db_path` của cấu hình đang chạy thật.
- `sa simulate init` chỉ đọc file nguồn và không ghi đè bản sao đã có. Giữ bản sao này cho mọi lần mô phỏng, vì nó lưu số biến thể đã thử.
- `sa simulate report` có thêm `--lang en`.
- `sa simulate decide` in kết luận và nội dung để chép vào `docs/simulation-decision.md`. Người quyết định tự điền tên và ngày.

### Đọc kết quả

- Chỉ **cấu hình chính ở mức chi phí giữa** được dùng để quyết định. Mọi kết quả khác chỉ để tham khảo.
- Quy tắc được đặt sau khi đã thấy số liệu quá khứ, nên kết quả tốt chưa phải bằng chứng độc lập.
- Không có chỉ số VN30 thì báo cáo dùng quỹ `E1VFVN30` và liệt kê các khoảng phiên thiếu giá. Lợi nhuận hằng năm của mốc này vẫn tính trên cả giai đoạn, kể cả các phiên thiếu.

## Cảnh báo mô hình kém dần

Hệ thống so sai số của champion với một cách đoán đơn giản, mỗi phiên một lần.

1. Chạy `sa backtest` cho champion, rồi `sa monitor calibrate`. Chưa làm hai bước này thì không có cảnh báo suy giảm.
2. Xem số đo bằng `sa monitor status`.
3. Có cảnh báo `degradation` thì xem lại mô hình, rồi đóng bằng `sa alerts ack <số>`. Việc theo dõi bắt đầu lại từ đầu.

Đặt `monitoring.sequential.trigger_safe_mode: true` để cảnh báo này bật luôn safe mode. Tùy chọn chỉ có tác dụng khi champion bật tự học. Cách tính ở [monitoring.md](../specs/002-daily-evaluation-dashboard/contracts/monitoring.md).

## Thông báo qua Telegram hoặc email

Mặc định tắt. Để bật:

1. Đặt biến môi trường trong `.env` trên máy chủ. Tên các biến ở [deploy/server.env.example](../deploy/server.env.example). Không ghi giá trị vào file cấu hình.
2. Thêm vào `config/local.yaml`:

   ```yaml
   alerting:
     push:
       enabled: true
       telegram: {enabled: true}
   ```

3. Trong `/opt/stock-analysis/release`, chạy `docker compose up -d --force-recreate app` để container đọc biến mới, rồi `docker compose exec app sa config validate`. Lệnh sau nêu tên biến còn thiếu.

Giới hạn cần biết:

- **Chỉ `sa run loop` gửi thông báo.** `sa run auto`, lệnh mà lịch của Windows gọi, không gửi.
- **Máy chủ ngừng thì không gửi được gì,** kể cả tin báo máy chủ ngừng. Vẫn nên xem dashboard hoặc `sa health` định kỳ.
- Mặc định chỉ gửi cảnh báo mức `alert`; đổi bằng `min_severity`. Mỗi cảnh báo chỉ gửi một lần cho mỗi kênh.

## Dữ liệu bổ sung

`data_source.extra` (khối ngoại, độ rộng toàn sàn, số liệu quý) đang tắt vì chưa có nguồn miễn phí nào được xác nhận, xem [research.md](../specs/003-ml-ensemble-promotion/research.md). Bật khi chưa có nguồn chỉ tạo cảnh báo `extra_data_missing`, không làm hỏng phiên.

## Dashboard

Dashboard là trang web **chỉ đọc**: xem dự báo, giải thích, hiệu quả thực tế và bản chờ duyệt. Duyệt vẫn làm bằng dòng lệnh. Mặc định dashboard tắt. Route, API và quy tắc bảo mật xem [contracts/dashboard.md](../specs/002-daily-evaluation-dashboard/contracts/dashboard.md).

### Bật dashboard

Làm trên máy của bạn, trong cùng cửa sổ PowerShell đã đặt ba biến `STOCK_*`.

1. Tạo bản băm mật khẩu (ít nhất 12 ký tự, gõ ẩn): `uv run sa auth hash-password`.
2. Tạo khóa API: `uv run sa auth new-api-key`. Khóa chỉ hiện một lần, hãy cất vào trình quản lý mật khẩu.
3. Đặt ba biến. Dùng **nháy đơn**, vì bản băm có ký tự `$`:

   ```powershell
   $env:DASHBOARD_USER = '<tên đăng nhập>'
   $env:DASHBOARD_PASSWORD_HASH = '<bản băm ở bước 1>'
   $env:API_KEY_HASH = '<bản băm ở bước 2>'
   ```

4. Chọn cách truy cập ở bảng dưới, rồi chạy `uv run python scripts/deploy.py`.

Công cụ tự tạo khóa ký phiên và giữ nó khi cài lại. Lần cài sau không cần đặt lại các biến này.

### Bật không cần mật khẩu

Khi chỉ xem qua đường hầm SSH, có thể bỏ qua ba biến trên:

```powershell
$env:DASHBOARD_NO_LOGIN = '1'
uv run python scripts/deploy.py
```

Dashboard khi đó chỉ mở được ở `localhost`. Ai đăng nhập được vào máy chủ đều xem được. Trước khi mở ra ngoài, hãy đặt `DASHBOARD_NO_LOGIN = '0'` cùng ba biến đăng nhập; công cụ từ chối mở cổng khi chưa có đăng nhập.

### Chọn cách truy cập

| Cách | Đặt thêm | Mở bằng | Lưu ý |
|---|---|---|---|
| Đường hầm SSH (mặc định, kín nhất) | Không | `ssh -L 8000:127.0.0.1:8000 <người dùng>@<máy chủ>`, rồi `http://localhost:8000` | Không mở cổng nào. Dùng Chrome, Edge hoặc Firefox; Safari không gửi cookie bảo mật qua `http` |
| **Dùng chung nginx có sẵn** (cách dự án đang chọn) | Không | `https://stock.aidd-solution.com` | Không mở thêm cổng. Xem mục “Dùng chung nginx có sẵn” |
| HTTPS, chứng chỉ tự ký | `DASHBOARD_PORT=8443` | `https://<máy chủ>:8443` | Trình duyệt cảnh báo chứng chỉ ở lần đầu |
| HTTPS, tên miền | `DASHBOARD_DOMAIN` và `DASHBOARD_PORT=443` | `https://<tên miền>` | Tên miền phải trỏ về máy chủ, cổng 443 phải trống |

Ba cách sau cho **cả Internet** thấy trang đăng nhập. Tường lửa `ufw` không chặn được cổng do Docker mở; muốn giới hạn người vào thì dùng tường lửa của nhà cung cấp VPS.

**Trên Windows, mở nhanh qua đường hầm SSH:** bấm đúp `scripts\dashboard.cmd`. Script lấy thông tin đăng nhập từ ba biến `STOCK_*`, tự mở trình duyệt, và đóng đường hầm khi bạn bấm Ctrl+C. Cổng 8000 đã có phần mềm khác dùng thì chạy `.\scripts\dashboard.cmd -Port 8001`.

### Dùng chung nginx có sẵn

Cổng 80 và 443 của máy chủ thuộc về nginx của dự án japanese-learning. Nginx đó nhận HTTPS cho cả hai dự án, bằng chứng chỉ Cloudflare Origin của `*.aidd-solution.com`, rồi chọn dịch vụ theo tên miền:

| Tên miền | Trả lời |
|---|---|
| `stock.aidd-solution.com` | Các trang của dashboard. `/api` trả 404 |
| `stock-api.aidd-solution.com` | Chỉ `/api/...` (cần khóa API) và `/healthz`. Đường dẫn khác trả 404 |

Hai dự án gặp nhau ở mạng Docker `edge`; nginx gọi dashboard bằng tên `stock-web`. `deploy.py` tự tạo mạng này. Khai báo hai tên miền nằm ở `frontend/nginx-https.conf` của japanese-learning, nên muốn đổi tên miền thì sửa bên đó.

**Thứ tự cài lần đầu:**

1. Trong cửa sổ PowerShell đã đặt ba biến `STOCK_*` và ba biến đăng nhập ở mục “Bật dashboard”, chạy:

   ```powershell
   $env:DASHBOARD_NO_LOGIN = '0'   # bắt buộc nếu trước đó đã bật không cần mật khẩu
   uv run python scripts/deploy.py --dry-run
   uv run python scripts/deploy.py
   ```

2. Triển khai japanese-learning bản có hai tên miền trên.
3. Kiểm tra (`<khóa API>` là khóa gốc, không phải bản băm):

   ```powershell
   curl.exe -i https://stock.aidd-solution.com/healthz        # 200, {"status":"alive"}
   curl.exe -i https://stock-api.aidd-solution.com/login      # 404
   curl.exe -i https://stock-api.aidd-solution.com/api/health # 401
   curl.exe -i -H "X-API-Key: <khóa API>" https://stock-api.aidd-solution.com/api/health # 200
   ```

Dashboard chạy không cần mật khẩu thì hai tên miền trả 403, trừ `/healthz`.

### Đổi mật khẩu, xoay khóa, tắt

| Việc | Cách làm |
|---|---|
| Đổi mật khẩu | Làm lại bước 1, đặt `DASHBOARD_PASSWORD_HASH`, chạy lại `scripts/deploy.py` |
| Xoay khóa API | Làm lại bước 2, đặt `API_KEY_HASH`, chạy lại `scripts/deploy.py`. Khóa cũ hết hiệu lực ngay |
| Đăng xuất mọi thiết bị | Đặt `DASHBOARD_SESSION_SECRET` bằng một chuỗi ngẫu nhiên mới từ 32 ký tự, chạy lại `scripts/deploy.py`. Nên làm cả khi đổi mật khẩu vì lộ |
| Ngừng mở ra ngoài qua nginx chung | Trên máy chủ: `docker network disconnect edge release-web-1`. Lần cài sau sẽ nối lại; muốn bỏ hẳn thì xóa hai tên miền ở japanese-learning |
| Đóng cổng ra ngoài | Trên máy chủ: `docker compose stop proxy`, rồi xóa `DASHBOARD_PORT`, `DASHBOARD_DOMAIN` và sửa `COMPOSE_PROFILES='dashboard'` trong `.env` |
| Tắt hẳn | Trên máy chủ: `docker compose stop web proxy`, rồi xóa các dòng `DASHBOARD_*`, `API_KEY_HASH`, `COMPOSE_PROFILES` trong `.env` |

Quên mật khẩu thì đặt mật khẩu mới; không có cách xem lại mật khẩu cũ. Log riêng của dashboard nằm ở `data/logs/web/`, có ghi địa chỉ của mỗi lần đăng nhập sai.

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
| `refit_rejected` | Ứng viên tái học không đạt rào chắn; vẫn dùng bản cũ | Đọc lý do trong thông báo; thường không phải làm gì |
| `approval_overdue` | Có trạng thái học chờ duyệt quá lâu | Duyệt hoặc từ chối, xem “Tự học” |
| `data_revised` | Nguồn đã sửa giá quá khứ của một mã | Kiểm tra giá, rồi `sa alerts ack <số>` |
| `drift` | Một số đo vượt ngưỡng nhiều phiên liên tiếp | Theo dõi; riêng drift không bật safe mode |
| `safe_mode` | Hệ thống đang ở safe mode | Xem “Safe mode” |
| `degradation_warn`, `degradation` | Champion đang kém dần so với cách đoán đơn giản | Xem “Cảnh báo mô hình kém dần” |
| `challenger_failed` | Một challenger lỗi hoặc không còn khớp bản đã đăng ký; champion không bị ảnh hưởng | Đọc lý do; không sửa được thì `sa challenger close <spec>` |
| `training_failed` | Mô hình học máy không học được; vẫn dùng bản cũ | Đọc lý do trong thông báo |
| `notify_failed` | Một kênh thông báo không gửi được | Kiểm biến môi trường và mạng |
| `extra_data_missing` | Thiếu dữ liệu bổ sung | Xem “Dữ liệu bổ sung” |

`pipeline_missed` và `data_revised` không tự đóng: phiên lỡ không tự lành, còn giá bị sửa cần có người xem.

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

Schema cơ sở dữ liệu nay ở phiên bản 16 (Phase 2 dừng ở 11, Phase 3 thêm 12 đến 15, Phase 4 thêm 16 cho mô phỏng). **Sao lưu cơ sở dữ liệu trước** (`sa backup run`), vì migration không đảo ngược được.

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
| Dashboard báo “đang bị chiếm” cổng khi cài | Phần mềm khác đang dùng cổng đó; chọn `DASHBOARD_PORT` khác |
| Tên miền hiện trang của japanese-learning | japanese-learning chưa được triển khai bản có hai tên miền của stock |
| Tên miền báo lỗi 502 | Dashboard đang dừng hoặc chưa vào mạng `edge`: xem `docker compose ps web` và `docker network inspect edge` |
| Dashboard trả trang lỗi 500 | `docker compose logs web`; thường do cơ sở dữ liệu chưa nâng cấp, chạy `docker compose exec app sa db migrate` |
| Đăng nhập đúng vẫn bị báo thử quá nhiều lần | Chờ `delivery.dashboard.login_window_minutes` phút (mặc định 10) |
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
- [ ] **SC-004:** một lần tái học tự chạy qua rào chắn, được duyệt, được áp dụng; đã thử khôi phục. Cách đếm phiên ở mục “Tự học”.
- [ ] **Dựng lại image:** dữ liệu còn nguyên sau khi dựng lại container; job `docker` ở CI xanh.
- [ ] **Dashboard:** đăng nhập được từ ngoài qua cách đã chọn; trang mở dưới 2 giây và đọc được trên điện thoại thật.
- [ ] **SC-006:** dừng container `app`, sau một phiên banner báo dữ liệu cũ.
- [ ] **RAM:** `docker stats` cho thấy `web` và `proxy` còn xa giới hạn (512 MB và 128 MB).
