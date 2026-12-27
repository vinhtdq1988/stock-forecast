# Kế hoạch

**Spec**: [spec.md](spec.md) · **Plan phase trước**: [plan 003](../003-ml-ensemble-promotion/plan.md) · **Constitution**: v1.0.0

**Spec không có mâu thuẫn phải dừng.** Các chỗ spec để ngỏ được chốt ở bảng bên dưới. Những điểm cần chủ dự án xác nhận nằm ở cuối tài liệu, kèm giá trị tạm dùng.

**Tình trạng cổng.** Code Phase 3 đã xong, nhưng Phase 2 và Phase 3 đều chưa nghiệm thu. Vì vậy hiện chỉ US2 trên 5 mã được làm, theo ngoại lệ ở `requirements.md` mục 11. US1, US3, US4 và US5 chờ Phase 3 nghiệm thu.

## Cách tiếp cận

Làm mô phỏng trước, vì kết quả của nó quyết định có mở ra 30 mã hay không. Mô phỏng đọc lại dự báo của `sa backtest` rồi khớp lệnh bằng các hàm thuần (hàm chỉ tính từ đầu vào, không đọc file hay cơ sở dữ liệu). Cách này không phải chạy lại mô hình và dễ kiểm bằng ví dụ tính tay. Mọi lần mô phỏng dùng một bản sao cố định của cơ sở dữ liệu, nên dữ liệu thật không đổi và số biến thể được đếm đủ. Các phần sau tận dụng cấu trúc đang có: giữ SQLite, thêm mã bằng cấu hình, thêm nguồn và phương pháp bằng plugin, và đặt cổng phát hành ngay lúc khởi động dashboard.

### Cách hiểu spec

| Chỗ để ngỏ | Cách chốt |
|---|---|
| Thế nào là một biến thể | Một bộ quy tắc mua bán. Ba mức chi phí là điều kiện đo, không phải biến thể. Chạy lại bộ quy tắc cũ không làm tăng số đếm. |
| “Điểm tin cậy chưa hiệu chỉnh” (FR-018) | Dự báo từ backtest không có dấu đã hiệu chỉnh, nên luôn coi là chưa. Quy tắc không được dùng `confidence`, `p_up`, `p_side`, `p_down`, `agreement` và `uncertain`. |
| Khi nào bán ở khung 5 phiên | Khi có dự báo `DOWN`, chạm cắt lỗ, hoặc hết 5 phiên kể từ dự báo `UP` gần nhất. |
| Bản sao dùng đến khi nào | Dùng cho mọi lần mô phỏng của Phase 4, kể cả lần chạy lại trên 30 mã. |
| “60 dự báo” khi có mã rời rổ | Số mã còn trong rổ × 2 khung. Mã đã rời rổ chỉ được chấm điểm dự báo cũ. |
| “Can thiệp tay” ở SC-001 | Phiên có dự báo sinh ra từ lệnh chạy tay thay vì `sa run loop`. |
| US4 | Đề xuất bỏ, ghi quyết định và lý do. Spec cho phép và không ảnh hưởng nghiệm thu. |

### Quyết định chính

| Vấn đề | Chọn | Lý do |
|---|---|---|
| Kho lưu trữ cho 30 mã | Giữ SQLite, đo trước rồi mới tối ưu | Không đổi kho thì không có rủi ro chuyển dữ liệu; FR-003 không phát sinh việc |
| Quy tắc thị trường theo ngày | File riêng `config/trading_rules_vn.yaml` | `market_rules` hiện chỉ có một giá trị, không có ngày hiệu lực |
| Khoảng tin cậy | Dùng lại `backtest/bootstrap.py`, lấy mẫu theo khối 20 phiên | Cùng cách với các báo cáo đã có |
| Trạng thái cổng phát hành | `config/release_gate.yaml`; `docs/release-gate.md` là hướng dẫn cho người ký | Image Docker không chứa `docs/`, nên máy chủ không đọc được file ở đó |

### Con số đề xuất cho mô phỏng

Các số này được đăng ký cùng thí nghiệm **trước** lần chạy đầu và không được chỉnh theo kết quả.

| Tham số | Giá trị |
|---|---|
| Vốn ban đầu | 1 tỷ đồng |
| Tỷ trọng mục tiêu | 1 / số mã |
| Tỷ trọng tối đa | 20% mỗi mã, 40% mỗi ngành |
| Cắt lỗ | Giá mua trừ 2,0 × ATR 14 phiên, không dời theo giá |
| Giới hạn thanh khoản | Mỗi lệnh tối đa 5% giá trị giao dịch bình quân 20 phiên, tính đến phiên *t* |
| Bộ lọc VN-Index | Chỉ mua khi chỉ số đóng cửa từ trung bình 50 phiên trở lên |
| Bộ lọc độ rộng | Thêm điều kiện: tỷ lệ mã tăng trên tổng mã tăng và giảm, trung bình 5 phiên, từ 0,5 trở lên |

| Mức chi phí | Phí mỗi chiều | Trượt giá mỗi chiều | Thuế bán | Một vòng mua bán |
|---|---|---|---|---|
| Thấp | 0,10% | 0,05% | 0,1% | 0,4% |
| Giữa (cấu hình chính) | 0,15% | 0,10% | 0,1% | 0,6% |
| Cao | 0,25% | 0,20% | 0,1% | 1,0% |

Có bốn biến thể, mỗi biến thể chạy ở cả ba mức chi phí:

1. `main`: khung 5 phiên, có quản trị rủi ro, không có bộ lọc. Đây là biến thể duy nhất dùng để quyết định.
2. `no_risk`: như `main` nhưng bỏ quản trị rủi ro.
3. `index_filter`: thêm bộ lọc VN-Index.
4. `index_breadth_filter`: thêm bộ lọc VN-Index và độ rộng thị trường.

### Quy ước khớp lệnh

- Tín hiệu ở phiên *t* khớp ở giá mở cửa *t+1*. Giá trần, sàn tính từ giá tham chiếu của phiên và làm tròn theo bước giá.
- Nhiều lệnh mua cùng phiên vượt vốn hoặc vượt trần ngành thì giảm theo cùng tỷ lệ rồi làm tròn xuống theo lô. Không ưu tiên mã nào.
- Trong phiên chạm cắt lỗ thì khớp ở mức cắt lỗ. Giá mở cửa đã nhảy qua mức đó thì khớp ở giá mở cửa.
- Chạm cắt lỗ mà chưa bán được thì chờ phiên bán được đầu tiên. Sau cắt lỗ, phải có dự báo `UP` mới thì mới mua lại.
- Có mức chốt lời tùy chọn, mặc định tắt. Phần này cần để kiểm trường hợp một ngày chạm cả hai mức.
- Cuối giai đoạn, cả chiến lược lẫn mua và giữ đều bán hết ở giá đóng cửa và chịu cùng chi phí.
- Tiền mặt không sinh lãi, và Sharpe dùng lãi phi rủi ro 0%.
- Mốc mua và giữ dùng cùng vốn và cùng mức chi phí; mốc cả nhóm chia đều vốn cho các mã.
- Sự kiện quyền thật thì cộng đúng tiền hoặc cổ phiếu. Sự kiện suy ra thì dùng lợi suất điều chỉnh, áp dụng như nhau cho hai bên, và báo cáo ghi là gần đúng. Cả 133 sự kiện đang lưu đều là suy ra.

### Thứ tự giao

| Bước | Việc | Điều kiện để qua bước sau |
|---|---|---|
| 0 | Chạy `scripts/check.py` lấy mốc | Đạt toàn bộ |
| 1 | US2: bảng quy tắc theo ngày, hàm khớp lệnh, chỉ số, bản sao, lệnh, báo cáo | Test đạt; văn bản luật đã được đối chiếu |
| 2 | Tạo bản sao, đăng ký thí nghiệm, chạy backtest rồi mô phỏng 5 mã | Có quyết định theo FR-016 |
| 3 | **Chờ Phase 3 nghiệm thu** | Chủ dự án xác nhận |
| 4 | US1, rồi chạy lại US2 trên 30 mã | Quyết định cho phép mở rộng |
| 5 | US3 | Commit bổ sung không sửa file lõi |
| 6 | US5 | Cổng từ chối đúng mọi trường hợp thiếu |
| 7 | Ghi quyết định bỏ US4 | Có lý do trong tài liệu |

Nếu quyết định là dừng thì bỏ bước 4. Bước 5 và 6 vẫn làm sau khi Phase 3 nghiệm thu.

Khi viết `tasks.md`, phải tách rõ ba nhóm: việc làm được ngay, việc của chủ dự án (đối chiếu văn bản gốc, xác nhận con số) và việc chờ cổng từ bước 3 trở đi. Không được đánh dấu xong một việc đang chờ, và AI không được tự đặt dấu `verified`.

### Đối chiếu constitution

| Nguyên tắc | Cách tuân thủ |
|---|---|
| I. Đúng thời điểm | Quyết định ở *t* chỉ dùng dữ liệu đến *t*. Có test đổi dữ liệu tương lai. |
| II, III. Test trước, theo loại thành phần | Mỗi quy tắc thị trường có ví dụ tính tay viết trước code. |
| IV. Quy tắc thị trường trong cấu hình | Bảng quy tắc có ngày hiệu lực và nguồn, kiểm khi khởi động. |
| V. Tái lập, đăng ký trước | Từ chối quy tắc chưa đăng ký. Lần mô phỏng chỉ được thêm, không sửa. |
| VI. Lõi độc lập với adapter | Khớp lệnh là hàm thuần. Nguồn và phương pháp mới nằm trong `plugins/`. |

**Complexity Tracking**

| Phần phức tạp thêm | Vì sao cần | Cách đơn giản hơn và lý do không chọn |
|---|---|---|
| Quy tắc thị trường tách khỏi `market_rules` | FR-007 đòi ngày hiệu lực và văn bản nguồn | Một giá trị cố định sẽ sai cho các năm có quy tắc khác |
| Cơ sở dữ liệu thứ hai cho mô phỏng | Spec cấm ghi vào dữ liệu thật trước khi Phase 3 nghiệm thu | Ghi chung sổ sẽ nâng cấu trúc dữ liệu thật |

## File sẽ thêm／sửa

File `.py` và `.sql` trong các gói `core/`, `config/`, `backtest/`, `pipeline/`, `adapters/`, `reporting/`, `web/`, `cli/`, `ops/` và thư mục `locales/` được tính từ `src/stock_analysis/`. Các file còn lại, gồm mọi `config/*.yaml`, `plugins/`, `docs/` và `scripts/`, tính từ thư mục gốc của dự án. File test nằm ở mục Cách kiểm thử.

### US2 – Mô phỏng

**Thêm**

- `config/trading_rules_vn.yaml` — biên độ, lô, bước giá, thuế, T+ theo ngày hiệu lực, kèm văn bản nguồn và dấu `verified`.
- `config/simulation.yaml` — trỏ cơ sở dữ liệu và artifacts sang bản sao; chứa quy tắc mua bán, bốn biến thể và ba mức chi phí.
- `core/trading_rules.py` — kiểu dữ liệu và hàm tra quy tắc của một ngày.
- `config/trading_rules.py` — đọc và kiểm bảng quy tắc.
- `backtest/simulation.py` — khớp lệnh, tiền, T+, sự kiện quyền.
- `backtest/simulation_risk.py` — cắt lỗ, tỷ trọng, giới hạn thanh khoản.
- `backtest/simulation_metrics.py` — các chỉ số FR-008 và khoảng tin cậy của chênh lệch.
- `backtest/simulation_benchmarks.py` — ba mốc so sánh.
- `backtest/simulation_decision.py` — bảng quyết định FR-016.
- `pipeline/simulate.py` — kiểm điều kiện, chạy các biến thể, lưu kết quả.
- `pipeline/simulation_ledger.py` — tạo và nhận diện bản sao.
- `adapters/storage/sqlite/simulations.py` — đọc, ghi các lần mô phỏng.
- `adapters/storage/sqlite/migrations/0016_simulations.sql` — bảng lần mô phỏng.
- `adapters/datasource/cafef_breadth.py` — đếm mã tăng, giảm từ giá điều chỉnh của mọi cổ phiếu trong file toàn sàn, loại quỹ và chứng quyền.
- `reporting/simulation_report.py` và template đi kèm — báo cáo mô phỏng.
- `cli/commands/simulate.py` — nhóm lệnh `sa simulate`. CLI tự nạp mọi module trong `cli/commands/`, nên không phải sửa `cli/app.py`.
- `docs/simulation-decision.md` — quyết định bằng văn bản, viết sau khi chạy.

**Sửa**

- `core/models.py`, `core/ports.py` — kiểu dữ liệu và cổng lưu trữ cho lần mô phỏng.
- `config/schema.py`, `config/default.yaml` — mục `simulation`, có giá trị mặc định.
- `specs/001-trend-forecast-poc/contracts/config.md` — cập nhật cùng `default.yaml`, vì test bắt hai file khớp nhau.
- `pipeline/experiments.py` — chụp quy tắc mua bán, quy tắc quyết định và danh sách mã khi đăng ký.
- `adapters/storage/sqlite/experiments.py` — đếm thêm biến thể mô phỏng.
- `adapters/storage/sqlite/repository.py`, `adapters/storage/artifacts.py`, `cli/composition.py` — nối các phần mới.
- `adapters/datasource/csv_cafef.py` — thêm cách lấy độ rộng thị trường.
- `locales/vi.yaml`, `locales/en.yaml` — chuỗi song ngữ mới. Các story sau cũng thêm chuỗi vào hai file này.

### US1 – 30 mã

**Thêm**

- `config/examples/vn30.yaml` — mẫu 30 mã kèm ngành, chép vào `config/local.yaml` khi được phép mở rộng.
- `config/universe_decision.yaml` — quyết định FR-016 ở dạng máy đọc được. Dòng cuối có hiệu lực.
- `config/universe_gate.py` — kiểm quyết định trước khi cho chạy nhiều hơn 5 mã.
- `core/membership.py` — thành phần VN30 theo thời điểm, khi có dữ liệu.
- `pipeline/stability.py` — đếm chuỗi 20 phiên cho SC-001.
- `adapters/storage/sqlite/migrations/0017_cycle_measures.sql` — thời gian và bộ nhớ đỉnh của từng phiên.

**Sửa**

- `config/schema.py`, `config/default.yaml`, hợp đồng cấu hình của spec 001 — danh sách pilot và ngày rời rổ.
- `core/models.py`, `core/ports.py` — ngày rời rổ của mã; đọc, ghi số đo của từng phiên.
- `adapters/storage/sqlite/repository.py`, `adapters/storage/sqlite/monitoring.py` — lưu số đo của từng phiên.
- `cli/composition.py` — gọi `config/universe_gate.py` lúc mở ứng dụng và nối các phần mới.
- `pipeline/session_state.py`, `pipeline/auto_decision.py`, `core/quality/eligibility.py` — coi mã đã rời rổ là bỏ qua có lý do.
- `pipeline/evaluate.py` — vẫn chấm dự báo cũ của mã đã rời rổ.
- `pipeline/auto.py`, `pipeline/cycle.py` — đo thời gian và bộ nhớ của cả chu kỳ.
- `backtest/evaluate.py`, `backtest/scorecard.py`, `reporting/backtest_warnings.py`, `web/views.py`, `web/templates/performance.html.j2` — tách theo pilot, toàn rổ, ngành; cảnh báo thiên lệch.
- `cli/commands/health.py`, `pipeline/health.py` — hiện chuỗi phiên đạt.
- `pyproject.toml`, `uv.lock` — chuyển `psutil` sang phụ thuộc chạy, vì image không cài phụ thuộc phát triển.
- `scripts/check.py` — thêm test hiệu năng 30 mã vào `SPEED_TESTS`.

### US3 – Khả năng mở rộng

Làm bằng **hai commit** để bằng chứng rõ ràng.

1. **Commit chuẩn bị**, được sửa lõi:
   - `config/schema.py`, `cli/composition.py` — cho nguồn plugin có cấu hình riêng tại `data_source.plugins.<id>`; hiện khóa lạ bị từ chối.
   - `tests/contract/test_market_data_source.py` — nhận nguồn bất kỳ; hiện chỉ chạy cho `csv_cafef`.
   - `Dockerfile` — chép `plugins/` vào image.
2. **Commit bổ sung**, không sửa `src/stock_analysis/` và không sửa bộ kiểm tra:
   - `plugins/csv_generic_source.py` — nguồn đọc CSV dạng chung.
   - `plugins/donchian_analyzer.py` — phương pháp theo kênh giá cao nhất và thấp nhất, tắt mặc định.
   - `config/examples/plugins.yaml` — cấu hình bật hai phần trên.
   - `docs/extension-proof.md` — danh sách file đã đổi và kết quả kiểm tra.

### US5 – Cổng phát hành

**Thêm**

- `config/release_gate.yaml` — sáu mục, mỗi mục có bằng chứng, người ký và ngày. Ban đầu để trống.
- `docs/release-gate.md` — cách kiểm và ký từng mục.
- `core/release_gate.py` — hàm thuần xét cổng, trả về các mục thiếu.
- `pipeline/release_gate.py` — thu thập số liệu để kiểm tự động.
- `cli/commands/release.py` — lệnh `sa release check`.
- `web/access.py` — quyền theo vai trò và giới hạn truy cập.
- `web/templates/terms.html.j2` — trang điều khoản và miễn trừ song ngữ.

**Sửa**

- `config/schema.py`, `config/default.yaml`, hợp đồng cấu hình — `delivery.public`, mặc định `false`.
- `cli/commands/serve.py`, `cli/composition.py` — xét cổng trước khi mở cổng mạng.
- `web/auth.py`, `web/app.py`, `web/api.py` — vai trò `owner` và `viewer`, mặc định cấm.
- `web/settings.py`, `web/context.py` — đọc tài khoản người xem từ biến môi trường; hiện chỉ hỗ trợ một người dùng.
- `web/views.py`, `web/templates/performance.html.j2`, `web/templates/base.html.j2` — bản cho người ngoài.
- `cli/commands/auth.py` — hướng dẫn tạo bản băm mật khẩu cho tài khoản người xem.
- `docker-compose.yml`, `ops/deploy/server_env.py` — truyền biến tài khoản người xem cho dịch vụ `web`.

### US4 và tài liệu chung

- `docs/features.md` — ghi quyết định bỏ F5.11 và trạng thái các tính năng.
- `docs/operations.md`, `docs/plugins.md` — phiên bản cấu trúc dữ liệu mới, biến môi trường mới và cấu hình nguồn plugin.
- `README.md` — hướng dẫn các lệnh mới.

## Dữ liệu／giao diện thay đổi

### Cơ sở dữ liệu

Hai migration chỉ thêm bảng. Dự báo đã lưu không đổi.

| Migration | Bảng | Nội dung |
|---|---|---|
| `0016` | `simulation_runs` | Thí nghiệm, lần backtest nguồn, mã băm của quy tắc, dữ liệu và kết quả, mức chi phí, chỉ số. Cấm sửa và xóa. |
| `0017` | `cycle_measures` | Phiên, thời gian cả chu kỳ, bộ nhớ đỉnh, chạy tự động hay chạy tay |

Danh sách lệnh và tài sản từng ngày lưu thành Parquet trong thư mục artifacts của bản sao.

### Lệnh

| Lệnh | Việc |
|---|---|
| `sa simulate init --from <file>` | Tạo bản sao. Mở nguồn chỉ đọc và từ chối ghi đè bản đã có. |
| `sa simulate run --experiment <id> --backtest <run_id>` | Chạy mọi biến thể đã đăng ký |
| `sa simulate report <run_id>` | Xuất lại báo cáo |
| `sa simulate decide <run_id>` | In dòng quyết định áp dụng và nội dung để ghi vào tài liệu |
| `sa release check` | Liệt kê mục còn thiếu của cổng phát hành |

Trình tự chạy US2, với mọi lệnh sau `init` đều có `--config config/simulation.yaml`: tạo bản sao → đăng ký thí nghiệm → nạp dữ liệu và chạy backtest trên bản sao → mô phỏng → quyết định.

`sa simulate run` từ chối **trước khi ghi** nếu gặp một trong các trường hợp:

- cơ sở dữ liệu không có dấu nhận diện bản sao;
- thí nghiệm chưa đăng ký, hoặc quy tắc khác bản đã đăng ký;
- quy tắc dùng điểm tin cậy chưa hiệu chỉnh;
- quy tắc thị trường trong giai đoạn mô phỏng chưa `verified`;
- dữ liệu hoặc mô hình khác lần backtest nguồn;
- cần dữ liệu của cửa sổ khóa chưa mở.

### Cấu hình

| Khóa | Mặc định | Ghi chú |
|---|---|---|
| `simulation.*` | Bảng con số ở trên | Không nằm trong mã phiên bản mô hình |
| `universe.pilot` | 5 mã hiện tại | Nhiều hơn 5 mã thì phải có quyết định cho phép |
| `universe.symbols[].left_on` | trống | Từ ngày này không dự báo mới, vẫn nạp giá và chấm dự báo cũ |
| `data_source.plugins` | trống | Cấu hình riêng của nguồn plugin |
| `delivery.public` | `false` | Bật thì phải qua cổng |

Không thêm khóa vào `analysis`, `aggregator`, `labels`, `corporate_actions` và `learning`, vì như vậy sẽ đổi mã phiên bản của mô hình đang chạy.

### Thí nghiệm

- Bản chụp lúc đăng ký có thêm danh sách mã. Thí nghiệm cũ không có khóa này được hiểu là 5 mã pilot.
- Đánh giá trên 30 mã bằng thí nghiệm đăng ký cho 5 mã, hoặc chỉ ở chế độ thăm dò, sẽ bị từ chối.

### Báo cáo mô phỏng

Báo cáo gồm mọi mục ở FR-008, ba mức chi phí, hai phép so ở tiêu chí 20 và số biến thể đã thử. Phần đầu báo cáo ghi rõ:

- quy tắc được đặt sau khi đã thấy số liệu, nên đây không phải bằng chứng độc lập;
- chỉ cấu hình chính dùng để quyết định;
- các giả định đơn giản hóa;
- tuyên bố miễn trừ song ngữ.

Thiếu chỉ số VN30 thì dùng quỹ `E1VFVN30`, ghi rõ đây là quỹ và liệt kê ngày thiếu giá, không tự điền.

### Cổng phát hành

Mỗi mục cần đủ bằng chứng, người ký và ngày. Bốn mục có thêm kiểm tra tự động mà chữ ký không thay được:

| Mục | Kiểm tra tự động |
|---|---|
| (b) Nguồn dữ liệu | Mọi nguồn đang bật nằm trong danh sách được phép phân phối lại |
| (d) Miễn trừ, điều khoản | Mã băm nội dung khớp bản đã duyệt |
| (e) 250 phiên | Đếm số ngày khác nhau có dự báo thật của đầu ra chính, không phụ thuộc mô hình hay số mã |
| (f) Hiệu chỉnh | Các dự báo thật mới nhất của mọi khung đều đã hiệu chỉnh |

Với mục (c), chế độ công khai còn từ chối khởi động khi tắt đăng nhập, thiếu tài khoản người xem hoặc cookie không an toàn.

| Vai trò | Được xem | Không được |
|---|---|---|
| `owner` | Như hiện nay | — |
| `viewer` | Tổng quan, trang mã, hiệu quả thật, lịch sử, điều khoản | Duyệt, khôi phục, promotion, so sánh mô hình, trọng số, cấu hình, báo cáo nội bộ, backtest, mô phỏng, API nội bộ |

Trang hiệu quả của `viewer` ẩn dải kỳ vọng, vì dải này lấy từ backtest. Trang tách theo phiên bản mô hình, có khoảng tin cậy và số phiên của từng mã.

## Cách kiểm thử

Viết test trước code. Khi đang làm chỉ chạy file liên quan; trước mỗi commit chạy `uv run python scripts/check.py`. Không chạy hai lượt test cùng lúc.

| Phần | File test | Kiểm gì |
|---|---|---|
| US2 quy tắc | `tests/unit/test_trading_rules.py` | Hai phía của mỗi ngày đổi quy tắc; thiếu nguồn hoặc chồng ngày thì báo lỗi |
| US2 khớp lệnh | `tests/unit/test_simulation.py` | Tiêu chí 1–8, mỗi tiêu chí một kịch bản tính tay |
| US2 rủi ro | `tests/unit/test_simulation_risk.py` | Tiêu chí 9–14 |
| US2 chỉ số, mốc so | `tests/unit/test_simulation_metrics.py`, `test_simulation_benchmarks.py` | So với số tính tay; ngày thiếu giá của quỹ được liệt kê |
| US2 quyết định | `tests/unit/test_simulation_decision.py` | Ba dòng của bảng, đúng tại biên 0; tiêu chí 22, 24, 25 |
| US2 độ rộng thị trường | `tests/contract/test_cafef_breadth.py` | Số mã tăng, giảm khớp số đếm tay trên file mẫu; loại quỹ và chứng quyền; không phụ thuộc danh sách mã theo dõi |
| US2 nhìn trước | `tests/lookahead/test_simulation.py` | Đổi dữ liệu sau phiên *t* không đổi lệnh quyết định đến *t* |
| US2 cả luồng | `tests/integration/test_simulate.py` | Tiêu chí 15–21 và 23; chạy hai lần giống hệt; mã băm cơ sở dữ liệu thật không đổi |
| US2 lưu trữ | `tests/contract/test_simulation_repository.py` | Chỉ thêm, không sửa; nâng cấp từ schema 15 giữ nguyên dữ liệu |
| US1 cấu hình | `tests/unit/test_universe_gate.py` | Thiếu quyết định hoặc quyết định dừng thì từ chối |
| US1 vận hành | `tests/integration/test_vn30_universe.py` | 60 dự báo; mã mới thiếu lịch sử; mã rời rổ vẫn được chấm; tách nhóm; từ chối khi chưa đăng ký |
| US1 hiệu năng | `tests/integration/test_vn30_performance.py` | Dữ liệu giả 30 mã từ 2015, dưới 10 phút và 4 GB, tính cả tiến trình con |
| US1 chuỗi phiên | `tests/unit/test_stability.py` | Ba lý do làm đứt chuỗi; thiếu dự báo có lý do thì không đứt |
| US3 | `tests/contract/`, `tests/lookahead/test_external_plugins.py`, `tests/integration/test_plugin_extension.py` | Plugin qua bộ kiểm tra chung; gỡ ra thì kết quả như cũ |
| US5 cổng | `tests/unit/test_release_gate.py`, `tests/integration/test_serve_public.py` | Bỏ lần lượt từng mục, từng chữ ký đều bị từ chối; đổi mô hình không đặt lại số phiên |
| US5 quyền | `tests/integration/test_viewer_access.py` | Duyệt mọi route của ứng dụng: route không nằm trong danh sách cho phép phải bị từ chối; không lộ bí mật và kết quả backtest |

Có thêm một test ghim `model_spec_version` để chắc cấu hình mới không đổi mô hình đang chạy.

**Test có sẵn phải cập nhật** vì ghim giá trị sẽ đổi. Chỉ đổi giá trị ghim, không nới lỏng điều kiện kiểm:

| File | Lý do |
|---|---|
| `tests/unit/test_migrator.py` | Ghim phiên bản cấu trúc dữ liệu là 15 |
| `tests/contract/test_migrator_0015.py` | Nâng lên bản mới nhất rồi đòi chỉ thêm ba bảng của `0015`; đổi thành chỉ nâng đến bản 15 |
| `tests/unit/test_container_files.py` | Ghim tập biến môi trường của dịch vụ `web` và nội dung image |
| `tests/unit/test_check_script.py` | Kiểm danh sách test đo thời gian, nếu ghim `SPEED_TESTS` |
| `tests/unit/test_config_schema.py`, `tests/unit/test_default_config.py`, `tests/unit/test_experiments.py` | Có khóa cấu hình và khóa đăng ký mới |
| `tests/unit/test_architecture.py` | Thêm các file mô phỏng vào danh sách hàm thuần |

**Việc không kiểm được bằng test tự động:**

- đối chiếu quy tắc thị trường với văn bản gốc;
- kiểm ngày thiếu giá của `E1VFVN30` trên file thật;
- 20 phiên liên tiếp trên máy chủ cho SC-001;
- 250 phiên dự báo thật và chữ ký phát hành.

## Rủi ro

| Rủi ro | Cách giảm |
|---|---|
| Quên `--config` khi chạy backtest cho mô phỏng, làm nâng cấu trúc dữ liệu thật | Lệnh mẫu luôn có `--config`. `sa simulate` từ chối cơ sở dữ liệu không có dấu bản sao. Riêng `sa backtest` và `sa experiment` hiện tự nâng cấu trúc, nên chỉ chạy trên máy không giữ dữ liệu thật đang vận hành. |
| Quy tắc đặt sau khi đã thấy số liệu nên kết quả đẹp hơn thực tế | Một cấu hình chính đăng ký trước, đếm mọi biến thể, ghi cảnh báo trong báo cáo |
| Ngày hiệu lực của quy tắc thị trường sai | Chưa `verified` thì không cho mô phỏng |
| Giờ hàng về làm sai T+: dù hàng về trong chiều T+2 thì lệnh ở giá mở cửa vẫn phải chờ T+3 | Dùng giả định thận trọng, ghi trong báo cáo, đối chiếu cùng văn bản gốc |
| Sự kiện quyền suy ra chỉ gần đúng | Áp dụng như nhau cho chiến lược và mốc so, ghi rõ trong báo cáo |
| Trần ngành 40% làm chiến lược giữ ít cổ phiếu hơn mua và giữ, nhất là khi pilot lệch ngành | Báo cáo tỷ lệ vốn đã dùng và so với `no_risk` |
| Sổ trên bản sao khác sổ trên máy chủ sau khi tách | Lấy bản sao từ sao lưu mới nhất của máy chủ, ghi ngày tách; không gộp ngược |
| 30 mã vượt thời gian hoặc bộ nhớ, nhất là khi có tái học và mô hình thử thách | Đo hai trường hợp: chỉ mô hình chính, và đủ mô hình thử thách. Vượt ngưỡng thì mới tối ưu. |
| Container `app` bị giới hạn 3 GB, thấp hơn ngưỡng 4 GB của spec | Cảnh báo từ 2,5 GB. Cần hơn thì chủ dự án quyết định nâng `mem_limit`. |
| Ngân hàng chiếm nhiều mã trong VN30 nên trần ngành chặn nhiều lệnh | Đếm và báo cáo số lệnh bị chặn theo lý do |
| CafeF không cho phép phân phối lại | Mục (b) không đạt cho tới khi đổi nguồn |
| Thêm route mới mà quên phân quyền | Mặc định cấm, và test duyệt mọi route |

### Cần chủ dự án xác nhận

| Câu hỏi | Giá trị tạm dùng | Cần trước |
|---|---|---|
| Các con số mô phỏng đề xuất có phù hợp không? | Như bảng ở trên | Đăng ký thí nghiệm |
| Ai đối chiếu văn bản gốc về lô, biên độ, thuế và T+? | Chủ dự án; chưa đối chiếu thì chưa chạy | Lần mô phỏng đầu |
| Lấy bản sao từ đâu? | Bản sao lưu mới nhất của máy chủ | Tạo bản sao |
| Danh sách VN30 và ngành hiện hành? | Để mẫu, phải kiểm lại khi mở rộng | US1 |
| Có đồng ý bỏ US4 không? | Bỏ | Kết thúc phase |
