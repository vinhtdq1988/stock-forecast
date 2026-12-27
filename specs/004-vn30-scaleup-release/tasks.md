# Tasks: Mở rộng toàn VN30, mô phỏng chiến lược và chuẩn bị phát hành (Phase 4)

**Đầu vào**: [spec.md](./spec.md), [plan.md](./plan.md). Tiêu chí gốc: [features.md](../../docs/features.md) mục 3.

## Ba nhóm việc

| Nhóm | Task | Khi nào được làm |
|---|---|---|
| **A. Làm được ngay** | T001–T068: code của US2 trên 5 mã | Ngay bây giờ |
| **B. Đang chờ** | T069–T175: ghi quyết định, US1, US3, US5, US4. Ghi “(chờ)”, cố ý không có checkbox | Khi điều kiện ghi ở đầu từng phần đã đạt và chủ dự án đã mở phần đó |
| **C. Việc của chủ dự án** | C1–C13, ở cuối file, không có checkbox | Theo cột “Khi nào” của bảng |

**Không có checkbox không có nghĩa là đã xong.** Mọi dòng ghi “(chờ)” đều là việc chưa làm.

**Quy tắc dừng.** Lượt implement này chỉ làm T001–T068. Xong T068 thì dừng, và ghi rõ trong `implement-report.md` rằng nhóm B chưa làm và Phase 4 chưa nghiệm thu.

**Cách mở một phần của nhóm B.** Khi điều kiện của phần đó đã đạt:

1. Chủ dự án thêm checkbox trống và bỏ chữ “(chờ)” ở các dòng của phần đó, để chúng giống mẫu task của nhóm A.
2. Chủ dự án chạy một lượt implement mới. Lượt đó chỉ làm các dòng có checkbox.

Dòng nào có điều kiện riêng (T120, T132–T136, T174) thì chỉ mở khi điều kiện riêng đó cũng đã đạt.

## Cách đọc

Mẫu task làm được ngay: `- [ ] T### <việc> (<file>) [S#]`. Mẫu task đang chờ: `- T### (chờ) <việc> (<file>) [S#]`. `S1`–`S5` là User Story 1–5 của spec.

- **Làm theo thứ tự trong file.** US2 đứng trước US1, theo mục “Thứ tự giao” của plan.
- **Mỗi task sửa một file.** Ngoại lệ là `pyproject.toml` đi cùng `uv.lock`. Task ghi “không sửa file” chỉ chạy lệnh hoặc đọc.
- **Test đứng trước code.** Chạy test mới và thấy nó đỏ vì **chưa có code** rồi mới viết code. Test ghi “bảo vệ” được phép xanh ngay.
- **“Tiêu chí n”** là số thứ tự trong “Tiêu chí chấp nhận” của story mà task phục vụ.
- **“Kiểm nhanh”** gồm `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy` và các file test của phần vừa làm. Kiểm nhanh không thay được `scripts/check.py`; lệnh đó do chủ dự án chạy (C1, C8).
- Con số, quy ước khớp lệnh, bảng dữ liệu và khóa cấu hình nằm ở [plan.md](./plan.md). Task không chép lại.
- Đường dẫn trong ngoặc tính từ thư mục gốc của dự án.

### Điều phải giữ đúng

1. **Không chạm cơ sở dữ liệu thật.** Test dùng kho tạm. Lệnh chạy trên dữ liệu thật hoặc trên bản sao nằm ở nhóm C.
2. **Không mở cửa sổ khóa.**
3. **Mô hình đang chạy không đổi.** Không thêm khóa vào `analysis`, `aggregator`, `labels`, `corporate_actions`, `learning`. `model_spec_version` và `tests/golden/expected.json` giữ nguyên.
4. **AI không đặt `verified: true`, không ký cổng phát hành và không điền trạng thái của bảng C.**
5. **Không chỉnh con số mô phỏng theo kết quả.** Muốn đổi thì đăng ký thí nghiệm mới.
6. **Giá trị kỳ vọng trong test phải tính tay**, có ghi phép tính. Không chép từ đầu ra của code.
7. **Test không gọi mạng và không dùng giờ hệ thống.**
8. **Lệnh CLI mới có trợ giúp hai ngôn ngữ** qua `bilingual()`.

### File cần sửa thêm so với plan

Khi rà lại code, có bốn file plan chưa liệt kê nhưng cần sửa. Duyệt `tasks.md` là đồng ý thêm chúng vào phạm vi.

| File | Vì sao | Task |
|---|---|---|
| `src/stock_analysis/pipeline/backtest.py` | Chế độ thăm dò (`exploration`) hiện chỉ cảnh báo khi cấu hình khác bản đăng ký; plan đòi từ chối khi chạy trên 30 mã | T105 |
| `deploy/server.env.example` | File mẫu liệt kê mọi biến môi trường, nên phải có biến của tài khoản người xem | T170 |
| `tests/contract/test_repository_monitoring.py` | Nơi có sẵn để test phần lưu số đo từng phiên | T088 |
| `tests/unit/test_deploy_flow.py` | Nơi có sẵn để test việc ghi `.env` lên máy chủ | T167 |

`tests/unit/test_check_script.py` không phải sửa: test này tự tìm các file `test_*_performance.py`.

---

# Nhóm A – Làm được ngay

## Bước 0: Lấy mốc

T001 là mốc để agent bắt đầu. Không phải chờ C1 mới làm T002–T068.

- [x] T001 Kiểm nhanh trên code hiện tại với `tests/unit` (chạy `-n auto`), `tests/contract`, `tests/lookahead` và `tests/golden`; ghi kết quả thật làm mốc. Có test đỏ thì dừng và báo, không sửa lẫn vào phase này (specs/004-vn30-scaleup-release/implement-report.md) [S2]

## Bước 1: US2 – Mô phỏng chiến lược (P1)

**Kiểm độc lập**: trên dữ liệu giả, tạo bản sao, đăng ký, chạy backtest rồi `sa simulate run`. Kết quả là một báo cáo đủ mục và một dòng quyết định, còn file cơ sở dữ liệu gốc không đổi một byte.

### 1A. Quy tắc thị trường theo ngày hiệu lực

- [x] T002 Viết test tra quy tắc của một ngày và một sàn: đúng ở ngày liền trước và đúng ngày đổi của lô, biên độ, bước giá, thuế, T+; ngày trước mốc đầu tiên thì báo lỗi; giá trần, sàn tính từ giá tham chiếu và làm tròn theo bước giá khớp số tính tay (tests/unit/test_trading_rules.py) [S2]
- [x] T003 Viết kiểu dữ liệu và các hàm thuần cho T002 (src/stock_analysis/core/trading_rules.py) [S2]
- [x] T004 Viết test đọc bảng quy tắc: thiếu văn bản nguồn, chồng ngày, hở ngày hoặc khóa lạ thì báo `ConfigError` nêu đúng dòng; liệt kê được các quy tắc chưa `verified` trong một giai đoạn (tests/unit/test_trading_rules.py) [S2]
- [x] T005 Viết phần đọc và kiểm bảng quy tắc (src/stock_analysis/config/trading_rules.py) [S2]
- [x] T006 Tạo bảng quy tắc, mọi dòng để `verified: false`. Không tự nghĩ ra số hiệu văn bản: chỗ chưa biết ghi “cần chủ dự án bổ sung”. Thêm vào T004 một test đọc được chính file này (config/trading_rules_vn.yaml) [S2]

### 1B. Cấu hình mô phỏng

- [x] T007 Viết test mục `simulation`: đúng mặc định theo bảng số của plan; từ chối tỷ trọng ngoài (0, 1], phí âm, dưới ba mức chi phí, tên biến thể trùng, thiếu biến thể `main`, khóa lạ; file cấu hình cũ thiếu mục này vẫn hợp lệ (tests/unit/test_config_schema.py) [S2]
- [x] T008 Cập nhật test cấu hình mặc định cho mục `simulation`, không nới lỏng phép kiểm nào (tests/unit/test_default_config.py) [S2]
- [x] T009 Viết test bảo vệ: thêm hoặc đổi mục `simulation` không làm đổi `model_spec_version` đang ghim (tests/unit/test_config_version.py) [S2]
- [x] T010 Thêm các lớp cấu hình `simulation`: quy tắc mua bán, rủi ro, bộ lọc, bốn biến thể, ba mức chi phí (src/stock_analysis/config/schema.py) [S2]
- [x] T011 Thêm mục `simulation` (config/default.yaml) [S2]
- [x] T012 Thêm cùng mục vào hợp đồng và ghi đây là các giá trị phải đăng ký; chạy lại T007–T009 cùng `test_config_loader.py` (specs/001-trend-forecast-poc/contracts/config.md) [S2]
- [x] T013 Tạo cấu hình dùng cho mọi lần mô phỏng, trỏ `db_path` và `artifacts_dir` sang vùng của bản sao; thêm vào T008 một test bảo đảm hai đường dẫn này khác đường dẫn của `default.yaml` (config/simulation.yaml) [S2]

### 1C. Lưu trữ

- [x] T014 Viết test migration `0016`: nâng từ schema 15 có dữ liệu thì mọi dòng cũ giữ nguyên; bảng `simulation_runs` chặn sửa, xóa và ghi đè; ghi rồi đọc lại đủ trường (tests/contract/test_simulation_repository.py) [S2]
- [x] T015 Đổi số phiên bản schema đang ghim từ 15 thành 16 (tests/unit/test_migrator.py) [S2]
- [x] T016 Viết test đếm biến thể: thêm một bộ quy tắc mới thì số đếm tăng đúng một; ba mức chi phí chỉ tính một; chạy lại bộ cũ không tăng (tiêu chí 16). Viết test lưu danh sách lệnh và tài sản từng ngày thành Parquet, không ghi đè kết quả đã có (tests/contract/test_simulation_repository.py) [S2]
- [x] T017 Thêm kiểu `SimulationRun` (src/stock_analysis/core/models.py) [S2]
- [x] T018 Thêm cổng đọc, ghi lần mô phỏng và cổng lưu file kết quả (src/stock_analysis/core/ports.py) [S2]
- [x] T019 Viết migration tạo bảng `simulation_runs` kèm trigger chặn sửa, xóa (src/stock_analysis/adapters/storage/sqlite/migrations/0016_simulations.sql) [S2]
- [x] T020 Viết kho đọc, ghi lần mô phỏng (src/stock_analysis/adapters/storage/sqlite/simulations.py) [S2]
- [x] T021 Đếm thêm biến thể mô phỏng trong `count_variants` (src/stock_analysis/adapters/storage/sqlite/experiments.py) [S2]
- [x] T022 Ghép kho mới vào `SqliteRepository` (src/stock_analysis/adapters/storage/sqlite/repository.py) [S2]
- [x] T023 Lưu và đọc file kết quả mô phỏng, ghi vào chỗ tạm rồi đổi tên như phần backtest; chạy lại T014–T016 (src/stock_analysis/adapters/storage/artifacts.py) [S2]

### 1D. Khớp lệnh và quản trị rủi ro

- [x] T024 Viết test tính tay cho tiêu chí 1, 2, 3: khớp ở giá mở cửa *t+1*; mở cửa ở trần khi mua hoặc ở sàn khi bán thì không khớp và có lý do; cổ phiếu chưa về thì chưa bán được (tests/unit/test_simulation.py) [S2]
- [x] T025 Viết phần lõi: tiền, vị thế, ngày cổ phiếu về, khớp lệnh, phí, thuế bán, trượt giá (src/stock_analysis/backtest/simulation.py) [S2]
- [x] T026 Viết test cho tiêu chí 4, 5 và cách thoát: `DOWN` chỉ đóng vị thế hoặc đứng ngoài; thiếu tiền mua một lô thì bỏ lệnh và ghi lại; hết 5 phiên kể từ dự báo `UP` gần nhất thì bán; cuối giai đoạn bán hết ở giá đóng cửa và chịu chi phí (tests/unit/test_simulation.py) [S2]
- [x] T027 Thêm quy tắc vào, thoát lệnh và làm tròn lô cho T026 (src/stock_analysis/backtest/simulation.py) [S2]
- [x] T028 Viết test cho tiêu chí 6, 8: hai lệnh ở hai phía ngày đổi quy tắc dùng đúng quy tắc của ngày khớp; sự kiện quyền thật thì cộng đúng tiền hoặc cổ phiếu; sự kiện suy ra thì dùng lợi suất điều chỉnh và đánh dấu “gần đúng” (tests/unit/test_simulation.py) [S2]
- [x] T029 Thêm quy tắc theo ngày khớp và phần xử lý sự kiện quyền (src/stock_analysis/backtest/simulation.py) [S2]
- [x] T030 Viết test cho tiêu chí 7, 14: vượt giới hạn thanh khoản, tỷ trọng mã hoặc tỷ trọng ngành thì giảm khối lượng hoặc bỏ lệnh, có lý do; giá trị giao dịch bình quân chỉ dùng dữ liệu đến phiên *t* (tests/unit/test_simulation_risk.py) [S2]
- [x] T031 Viết các hàm tính khối lượng được phép mua (src/stock_analysis/backtest/simulation_risk.py) [S2]
- [x] T032 Viết test cho tiêu chí 9–13: chạm mức cắt lỗ; giá mở cửa nhảy qua mức cắt lỗ; chưa bán được thì chờ phiên bán được đầu tiên; chỉnh mức cắt lỗ qua ngày không hưởng quyền; một ngày chạm cả hai mức thì lấy trường hợp xấu hơn (tests/unit/test_simulation_risk.py) [S2]
- [x] T033 Viết các hàm cắt lỗ theo ATR và mức chốt lời tùy chọn, mặc định tắt (src/stock_analysis/backtest/simulation_risk.py) [S2]
- [x] T034 Viết test ghép rủi ro vào mô phỏng: nhiều lệnh mua cùng phiên vượt vốn hoặc vượt trần ngành thì giảm cùng tỷ lệ, đổi thứ tự mã không đổi kết quả; sau cắt lỗ phải có `UP` mới thì mới mua lại; `no_risk` bỏ qua mọi quy tắc rủi ro; đếm lệnh bị chặn theo lý do (tests/unit/test_simulation.py) [S2]
- [x] T035 Ghép quản trị rủi ro vào vòng mô phỏng (src/stock_analysis/backtest/simulation.py) [S2]
- [x] T036 Viết test bộ lọc VN-Index và bộ lọc độ rộng: đúng tại biên trung bình 50 phiên và biên 0,5; bộ lọc chỉ chặn mua, không ép bán; chưa đủ dữ liệu để tính thì không mua và ghi lý do (tests/unit/test_simulation.py) [S2]
- [x] T037 Thêm hai bộ lọc (src/stock_analysis/backtest/simulation.py) [S2]
- [x] T038 Viết test chống nhìn trước cho cả bốn biến thể: đổi giá, khối lượng, chỉ số, độ rộng và dự báo sau phiên *t* không làm đổi lệnh đã quyết định đến *t*. Đỏ thì sửa lỗi trước khi đi tiếp (tests/lookahead/test_simulation.py) [S2]

### 1E. Chỉ số, mốc so sánh và quyết định

- [x] T039 Viết test từng chỉ số ở FR-008 trên chuỗi tài sản ngắn tính tay, gồm trường hợp không có lệnh hoặc không có lệnh lỗ; tách theo năm và theo ngành; khoảng tin cậy 95% của chênh lệch lấy mẫu theo khối 20 phiên, cùng seed thì cùng kết quả (tests/unit/test_simulation_metrics.py) [S2]
- [x] T040 Viết các chỉ số, dùng lại `bootstrap.py` (src/stock_analysis/backtest/simulation_metrics.py) [S2]
- [x] T041 Viết test ba mốc: mua và giữ từng mã; cả nhóm chia đều vốn, cùng vốn và cùng chi phí; giữ VN30. Thiếu chỉ số thì dùng `E1VFVN30`, ghi rõ là quỹ, liệt kê ngày thiếu giá và không tự điền (tiêu chí 21) (tests/unit/test_simulation_benchmarks.py) [S2]
- [x] T042 Viết ba mốc so sánh (src/stock_analysis/backtest/simulation_benchmarks.py) [S2]
- [x] T043 Viết test bảng quyết định: ba dòng, đúng tại biên 0 của chênh lệch và của cận dưới; chỉ nhận kết quả `main` ở mức chi phí giữa; cấu hình khác rơi vào dòng khác thì quyết định không đổi và được ghi “chỉ để tham khảo”; trên 30 mã mà chênh lệch bằng 0 hoặc âm thì ghi “chưa hơn mua và giữ sau chi phí” và giữ 30 mã (tiêu chí 22, 24, 25) (tests/unit/test_simulation_decision.py) [S2]
- [x] T044 Viết hàm quyết định theo FR-016 (src/stock_analysis/backtest/simulation_decision.py) [S2]
- [x] T045 Thêm `core/trading_rules.py` và năm file `backtest/simulation*.py` vào phần kiểm hàm thuần (tests/unit/test_architecture.py) [S2]

### 1F. Độ rộng thị trường

- [x] T046 Viết test đếm mã tăng, giảm trên file mẫu nhỏ đếm tay: loại quỹ và chứng quyền; mã đứng giá không tính vào bên nào; đổi danh sách mã theo dõi không đổi kết quả (tests/contract/test_cafef_breadth.py) [S2]
- [x] T047 Viết phần đếm từ giá điều chỉnh của file toàn sàn. Trả về kiểu `BreadthDay` có sẵn trong `src/stock_analysis/core/extra_data.py`, không tạo kiểu mới trùng nghĩa (src/stock_analysis/adapters/datasource/cafef_breadth.py) [S2]
- [x] T048 Thêm cách lấy độ rộng vào nguồn CafeF, không đổi các hàm đang có; chạy lại `test_market_data_source.py` (src/stock_analysis/adapters/datasource/csv_cafef.py) [S2]

### 1G. Đăng ký thí nghiệm

- [x] T049 Viết test bản chụp lúc đăng ký có quy tắc mua bán, quy tắc quyết định và danh sách mã; đổi một trong ba sau khi đăng ký thì bị phát hiện; thí nghiệm cũ thiếu khóa danh sách mã được hiểu là 5 mã pilot, thiếu khóa mô phỏng thì không bị coi là lệch (tests/unit/test_experiments.py) [S2]
- [x] T050 Chụp và so các khóa mới (src/stock_analysis/pipeline/experiments.py) [S2]

### 1H. Bản sao, cả luồng và báo cáo

- [x] T051 Viết test tạo bản sao: nguồn mở chỉ đọc và giữ nguyên mã băm; bản sao có dấu nhận diện và ngày tách; đã có bản sao thì từ chối ghi đè; nguồn không tồn tại thì báo lỗi và không để lại file dở (tests/integration/test_simulate.py) [S2]
- [x] T052 Viết phần tạo và nhận diện bản sao (src/stock_analysis/pipeline/simulation_ledger.py) [S2]
- [x] T053 Viết test từ chối, mỗi trường hợp trong danh sách của plan một test: không có dấu bản sao; chưa đăng ký hoặc quy tắc khác bản đăng ký; quy tắc dùng một trong sáu trường điểm tin cậy; quy tắc thị trường chưa `verified`; dữ liệu hoặc mô hình khác lần backtest nguồn; cần cửa sổ khóa (tiêu chí 15, 18). Sau mỗi lần từ chối, kho và thư mục kết quả không đổi (tests/integration/test_simulate.py) [S2]
- [x] T054 Viết phần kiểm điều kiện, chạy trước mọi lệnh ghi (src/stock_analysis/pipeline/simulate.py) [S2]
- [x] T055 Viết test chạy đủ bốn biến thể × ba mức chi phí và lưu kết quả; chạy hai lần cho cùng mã băm kết quả; chạy lại không tăng số biến thể (tiêu chí 16, 17) (tests/integration/test_simulate.py) [S2]
- [x] T056 Viết phần đọc dự báo, giá, `E1VFVN30` và độ rộng, chạy các biến thể rồi lưu (src/stock_analysis/pipeline/simulate.py) [S2]
- [x] T057 Viết test báo cáo theo tiêu chí 19, 20: đủ mọi mục ở FR-008; ba mức chi phí; hai phép so; tỷ lệ vốn đã dùng; số lệnh bị chặn theo lý do; số biến thể đã thử; các ghi chú bắt buộc ở đầu báo cáo và tuyên bố miễn trừ song ngữ (tests/integration/test_simulate.py) [S2]
- [x] T058 Thêm chuỗi tiếng Việt cho báo cáo (src/stock_analysis/locales/vi.yaml) [S2]
- [x] T059 Thêm chuỗi tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S2]
- [x] T060 Viết mẫu báo cáo (src/stock_analysis/reporting/templates/simulation_report.md.j2) [S2]
- [x] T061 Viết phần dựng báo cáo (src/stock_analysis/reporting/simulation_report.py) [S2]
- [x] T062 Nối kho, nguồn giá, bảng quy tắc và phần mô phỏng (src/stock_analysis/cli/composition.py) [S2]
- [x] T063 Viết test bốn lệnh `init`, `run`, `report`, `decide`: mã thoát, thông báo lỗi rõ ràng, `decide` in đúng một dòng của bảng kèm nội dung để ghi vào tài liệu (tests/integration/test_simulate.py) [S2]
- [x] T064 Viết nhóm lệnh `sa simulate`; chạy lại toàn bộ `test_simulate.py` cùng `test_cli_help.py` (src/stock_analysis/cli/commands/simulate.py) [S2]
- [x] T065 Viết test cả luồng, từ tạo bản sao đến quyết định: mã băm của cơ sở dữ liệu gốc và phiên bản schema của nó không đổi (tiêu chí 23) (tests/integration/test_simulate.py) [S2]
- [x] T066 Viết hướng dẫn chạy mô phỏng: trình tự lệnh đều có `--config config/simulation.yaml`, cảnh báo quên `--config` sẽ nâng schema dữ liệu thật, schema 16 (docs/operations.md) [S2]
- [x] T067 Thêm nhóm lệnh `sa simulate` (README.md) [S2]
- [x] T068 Kiểm nhanh cả story: mọi file test của US2, `tests/contract`, `tests/golden`, `test_cli_backtest.py`, `test_cli_experiment.py`. Đối chiếu đủ 25 tiêu chí với test; phần nào chỉ kiểm được sau C6 thì ghi rõ. Ghi thêm rằng nhóm B chưa làm và Phase 4 chưa nghiệm thu (specs/004-vn30-scaleup-release/implement-report.md) [S2]

---

# Nhóm B – Đang chờ

Các dòng dưới đây chưa làm và cố ý không có checkbox. Cách mở từng phần nằm ở mục “Ba nhóm việc”.

## Bước 2: Ghi quyết định sau mô phỏng 5 mã

**Chờ**: C6 xong. Không cần Phase 3 nghiệm thu.

- T069 (chờ) Ghi quyết định từ kết quả thật của `sa simulate decide`: mã lần chạy, thí nghiệm, chênh lệch và khoảng tin cậy của cấu hình chính, dòng áp dụng trong bảng FR-016, các cấu hình khác chỉ để tham khảo (docs/simulation-decision.md) [S2]

## Bước 3: Cổng Phase 3

**Chờ**: C7 ghi “Đã xác nhận”. Khi C7 chưa xác nhận thì mọi phần bên dưới cũng chờ.

- T070 (chờ) Đọc dòng C7, rồi ghi ngày xác nhận và bằng chứng Phase 3 đạt nghiệm thu (specs/004-vn30-scaleup-release/implement-report.md) [S1]

## Bước 4: US1 – Theo dõi toàn bộ VN30 (P2)

**Chờ**: C7 ghi “Đã xác nhận” **và** quyết định ở T069 cho phép mở rộng. Quyết định là dừng thì không mở bước này, giữ nguyên các dòng “(chờ)”, rồi sang Bước 5. Khi đó Phase 4 chưa được nghiệm thu. Riêng T120 chờ thêm C10.

**Kiểm độc lập**: chỉ đổi cấu hình từ 5 lên 30 mã trên dữ liệu giả thì có 60 dự báo.

### 4A. Cấu hình và cổng mở rộng

- T071 (chờ) Viết test `universe.pilot` (mặc định 5 mã hiện tại) và `left_on` của từng mã; mã trong `pilot` phải có trong danh sách theo dõi; hai khóa này không đổi `model_spec_version` (tests/unit/test_config_schema.py) [S1]
- T072 (chờ) Thêm hai khóa trên (src/stock_analysis/config/schema.py) [S1]
- T073 (chờ) Thêm `universe.pilot` (config/default.yaml) [S1]
- T074 (chờ) Thêm hai khóa vào hợp đồng; chạy lại `test_config_loader.py`, `test_default_config.py`, `test_config_version.py` (specs/001-trend-forecast-poc/contracts/config.md) [S1]
- T075 (chờ) Viết test cổng: từ 5 mã trở xuống thì không cần quyết định; nhiều hơn mà thiếu file, thiếu bằng chứng hoặc dòng cuối là dừng thì từ chối; dòng cuối cho phép thì chạy. Viết thêm test mở ứng dụng: cấu hình hơn 5 mã mà thiếu quyết định hoặc quyết định là dừng thì bị từ chối **trước khi** ghi vào kho, file cơ sở dữ liệu không được tạo mới và không đổi; test này chỉ xanh sau T078 (tiêu chí 5) (tests/unit/test_universe_gate.py) [S1]
- T076 (chờ) Viết phần kiểm quyết định (src/stock_analysis/config/universe_gate.py) [S1]
- T077 (chờ) Ghi quyết định của T069 ở dạng máy đọc được, trỏ tới tài liệu và mã lần chạy (config/universe_decision.yaml) [S1]
- T078 (chờ) Gọi cổng khi mở ứng dụng, trước khi mở kho để ghi; chạy lại T075 (src/stock_analysis/cli/composition.py) [S1]
- T079 (chờ) Viết mẫu 30 mã kèm ngành, ghi rõ ở đầu file là phải kiểm lại danh sách trước khi dùng (C9) (config/examples/vn30.yaml) [S1]

### 4B. Mã mới, mã rời rổ và thành phần theo thời điểm

- T080 (chờ) Viết test tra thành phần VN30 của một ngày: đúng ở ngày vào và ngày ra; không có dữ liệu thì trả “không biết”, không coi danh sách hiện tại là quá khứ (tests/unit/test_universe_gate.py) [S1]
- T081 (chờ) Viết hàm tra thành phần theo thời điểm (src/stock_analysis/core/membership.py) [S1]
- T082 (chờ) Viết test tiêu chí 3, 6: mã thiếu lịch sử bị bỏ qua có lý do còn mã khác vẫn chạy; từ ngày `left_on` không có dự báo mới, vẫn nạp giá và vẫn chấm dự báo cũ khi đáo hạn (tests/integration/test_vn30_universe.py) [S1]
- T083 (chờ) Thêm ngày rời rổ vào kiểu dữ liệu của mã; giá trị lấy từ cấu hình, không lưu xuống kho (src/stock_analysis/core/models.py) [S1]
- T084 (chờ) Thêm lý do bỏ qua “đã rời rổ” (src/stock_analysis/core/quality/eligibility.py) [S1]
- T085 (chờ) Coi mã đã rời rổ là bỏ qua có lý do khi xét phiên đã xong hay chưa (src/stock_analysis/pipeline/session_state.py) [S1]
- T086 (chờ) Không chạy lại phiên chỉ vì mã đã rời rổ thiếu dự báo (src/stock_analysis/pipeline/auto_decision.py) [S1]
- T087 (chờ) Chấm tiếp dự báo cũ của mã đã rời rổ; chạy lại T082 (src/stock_analysis/pipeline/evaluate.py) [S1]

### 4C. Đo thời gian, bộ nhớ và đếm chuỗi phiên

- T088 (chờ) Viết test bảng `cycle_measures`: nâng từ schema 16 giữ nguyên dữ liệu; ghi rồi đọc lại đủ phiên, thời gian, bộ nhớ đỉnh, chạy tự động hay chạy tay (tests/contract/test_repository_monitoring.py) [S1]
- T089 (chờ) Đổi số phiên bản schema đang ghim thành 17 (tests/unit/test_migrator.py) [S1]
- T090 (chờ) Viết migration tạo bảng (src/stock_analysis/adapters/storage/sqlite/migrations/0017_cycle_measures.sql) [S1]
- T091 (chờ) Thêm kiểu dữ liệu số đo của một phiên (src/stock_analysis/core/models.py) [S1]
- T092 (chờ) Thêm cổng đọc, ghi số đo (src/stock_analysis/core/ports.py) [S1]
- T093 (chờ) Đọc, ghi số đo (src/stock_analysis/adapters/storage/sqlite/monitoring.py) [S1]
- T094 (chờ) Nối phần đọc, ghi số đo; chạy lại T088, T089 (src/stock_analysis/adapters/storage/sqlite/repository.py) [S1]
- T095 (chờ) Chuyển `psutil` từ nhóm `dev` sang phụ thuộc chạy; `uv run` tự cập nhật file khóa (pyproject.toml, uv.lock) [S1]
- T096 (chờ) Viết test đếm chuỗi: thiếu dự báo không có lý do, có dự báo từ lệnh chạy tay, hoặc vượt ngưỡng thì đếm lại từ đầu; thiếu có lý do thì không đứt; ngày nghỉ không tính; đủ 20 phiên thì đạt (tiêu chí 11) (tests/unit/test_stability.py) [S1]
- T097 (chờ) Viết phần đếm chuỗi (src/stock_analysis/pipeline/stability.py) [S1]
- T098 (chờ) Viết test một chu kỳ ghi đúng một số đo, tính cả bước phụ và tiến trình con; đo lỗi thì không làm hỏng dự báo (tests/integration/test_vn30_universe.py) [S1]
- T099 (chờ) Đo thời gian và bộ nhớ đỉnh của phiên (src/stock_analysis/pipeline/auto.py) [S1]
- T100 (chờ) Gộp số đo của các bước còn lại trong chu kỳ và lưu; chạy lại T098 cùng `test_cycle.py`, `test_auto.py` (src/stock_analysis/pipeline/cycle.py) [S1]
- T101 (chờ) Viết test `sa health` hiện độ dài chuỗi, lý do lần đứt gần nhất và cảnh báo khi bộ nhớ đỉnh từ 2,5 GB (tests/unit/test_stability.py) [S1]
- T102 (chờ) Thêm chuỗi phiên vào dữ liệu sức khỏe (src/stock_analysis/pipeline/health.py) [S1]
- T103 (chờ) In chuỗi phiên; chạy lại `test_health.py` (src/stock_analysis/cli/commands/health.py) [S1]

### 4D. Xem kết quả theo nhóm

- T104 (chờ) Viết test tiêu chí 4, 7, 10: tách được pilot, toàn rổ và từng ngành; thiếu thành phần theo thời điểm thì có cảnh báo thiên lệch; chạy 30 mã bằng thí nghiệm của 5 mã hoặc bằng `exploration` thì bị từ chối trước khi ghi (tests/integration/test_vn30_universe.py) [S1]
- T105 (chờ) Từ chối backtest trên danh sách mã chưa đăng ký, kể cả ở `exploration`; chạy lại `test_cli_backtest.py` (src/stock_analysis/pipeline/backtest.py) [S1]
- T106 (chờ) Tách kết quả backtest theo ba nhóm; có thành phần theo thời điểm thì chỉ tính mã đang trong rổ. Không đổi `result_hash` của lần chạy 5 mã (src/stock_analysis/backtest/evaluate.py) [S1]
- T107 (chờ) Tách bảng điểm dự báo thật theo ba nhóm (src/stock_analysis/backtest/scorecard.py) [S1]
- T108 (chờ) Thêm cảnh báo thiên lệch do chỉ xét các mã hiện tại (src/stock_analysis/reporting/backtest_warnings.py) [S1]
- T109 (chờ) Thêm chuỗi tiếng Việt cho ba nhóm (src/stock_analysis/locales/vi.yaml) [S1]
- T110 (chờ) Thêm chuỗi tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S1]
- T111 (chờ) Đưa ba nhóm vào dữ liệu của trang hiệu quả (src/stock_analysis/web/views.py) [S1]
- T112 (chờ) Hiện ba nhóm; chạy lại T104 cùng `test_web_views.py`, `test_scorecard.py`, `test_evaluate.py` (src/stock_analysis/web/templates/performance.html.j2) [S1]

### 4E. Đủ 60 dự báo và hiệu năng

- T113 (chờ) Viết test tiêu chí 1, 2: chép `config/examples/vn30.yaml` vào cấu hình, không sửa gì khác, thì có 60 dự báo (tests/integration/test_vn30_universe.py) [S1]
- T114 (chờ) Viết test hiệu năng trên dữ liệu giả 30 mã từ 2015, tính cả tiến trình con, ở hai trường hợp: chỉ mô hình chính, và đủ ba mô hình thử thách. Ngưỡng 10 phút và 4 GB (tests/integration/test_vn30_performance.py) [S1]
- T115 (chờ) Thêm file trên vào `SPEED_TESTS`; chạy lại `test_check_script.py` (scripts/check.py) [S1]
- T116 (chờ) Chạy T114 lúc máy rảnh và ghi số đo thật. Vượt ngưỡng thì tìm chỗ chậm, thêm task sửa đúng file ngay dưới dòng này, không nới ngưỡng. Lệnh chạy quá giới hạn thời gian của agent thì ghi rõ là chưa đo được và chuyển việc đo cho chủ dự án (specs/004-vn30-scaleup-release/implement-report.md) [S1]
- T117 (chờ) Viết cách mở rộng ra 30 mã, mã rời rổ, schema 17, cách đọc chuỗi phiên và số đo (docs/operations.md) [S1]
- T118 (chờ) Thêm phần mở rộng ra 30 mã (README.md) [S1]
- T119 (chờ) Kiểm nhanh cả story: mọi file test của US1, `tests/contract`, `tests/golden`, `test_cli_run_loop.py` (specs/004-vn30-scaleup-release/implement-report.md) [S1]
- T120 (chờ) Sau C10, ghi kết quả mô phỏng trên 30 mã; chênh lệch bằng 0 hoặc âm thì ghi “chưa hơn mua và giữ sau chi phí” và vẫn giữ 30 mã (docs/simulation-decision.md) [S2]

## Bước 5: US3 – Chứng minh hệ thống mở rộng được (P3)

**Chờ**: C7 ghi “Đã xác nhận”. Không phụ thuộc quyết định ở T069.

**Kiểm độc lập**: commit bổ sung không có file nào trong `src/stock_analysis/` hay `tests/`.

### 5A. Commit chuẩn bị (được sửa lõi)

- T121 (chờ) Cho bộ kiểm tra nguồn dữ liệu nhận nguồn bất kỳ: mỗi nguồn tự khai cách dựng và file mẫu của mình; nguồn trong `plugins/` được tự tìm; bỏ phép kiểm chỉ đúng với lớp `CsvCafefSource`; giữ nguyên các phép kiểm khác cho `csv_cafef` (tests/contract/test_market_data_source.py) [S3]
- T122 (chờ) Viết test `data_source.plugins.<id>`: nhận cấu hình riêng của plugin; mặc định trống; khóa lạ ở chỗ khác vẫn bị từ chối (tests/unit/test_config_schema.py) [S3]
- T123 (chờ) Viết test tổng quát: bật nguồn và phương pháp khai trong `config/examples/plugins.yaml` thì cả hai chạy được; gỡ khỏi cấu hình thì kết quả giống trước khi thêm (tiêu chí 1, 3). File chưa có thì bỏ qua test. `id` không tồn tại thì báo lỗi rõ và không in giá trị cấu hình (tests/integration/test_plugin_extension.py) [S3]
- T124 (chờ) Viết test image có chép `plugins/` (tests/unit/test_container_files.py) [S3]
- T125 (chờ) Thêm khóa `data_source.plugins` (src/stock_analysis/config/schema.py) [S3]
- T126 (chờ) Truyền cấu hình riêng cho nguồn plugin và kiểm nó lúc khởi động (src/stock_analysis/cli/composition.py) [S3]
- T127 (chờ) Chép `plugins/` vào image (Dockerfile) [S3]
- T128 (chờ) Thêm khóa với giá trị trống (config/default.yaml) [S3]
- T129 (chờ) Thêm khóa vào hợp đồng; chạy lại `test_config_loader.py`, `test_default_config.py` (specs/001-trend-forecast-poc/contracts/config.md) [S3]
- T130 (chờ) Viết cách khai cấu hình cho nguồn plugin và cách khai file mẫu để bộ kiểm tra chung tự chạy (docs/plugins.md) [S3]
- T131 (chờ) Kiểm nhanh T121–T129, rồi **dừng chờ chủ dự án commit** phần chuẩn bị (C11) (không sửa file) [S3]

### 5B. Commit bổ sung (không sửa `src/stock_analysis/` và `tests/`)

**Chờ thêm**: phần chuẩn bị đã được commit.

- T132 (chờ) Viết nguồn đọc CSV dạng chung, kèm file mẫu cho bộ kiểm tra chung (plugins/csv_generic_source.py) [S3]
- T133 (chờ) Viết phương pháp theo kênh giá cao nhất và thấp nhất, chỉ dùng dữ liệu đến phiên *t* (plugins/donchian_analyzer.py) [S3]
- T134 (chờ) Viết cấu hình bật hai phần trên; `default.yaml` không đổi nên mặc định chúng vẫn tắt (config/examples/plugins.yaml) [S3]
- T135 (chờ) Chạy `test_market_data_source.py`, `test_external_plugins.py`, `test_plugin_extension.py`, `test_cli_plugins.py` và `tests/golden`. Đỏ thì sửa plugin, không sửa test hay lõi (tiêu chí 2) (không sửa file) [S3]
- T136 (chờ) Ghi danh sách file của commit bổ sung, kết quả kiểm tra thật và lệnh `git diff --name-only` để đối chiếu (docs/extension-proof.md) [S3]

## Bước 6: US5 – Cổng phát hành (P4)

**Chờ**: C7 ghi “Đã xác nhận”. Không phụ thuộc quyết định ở T069.

**Kiểm độc lập**: với dữ liệu giả đủ điều kiện, bỏ lần lượt từng mục hoặc từng chữ ký thì `sa serve` ở chế độ công khai đều từ chối khởi động.

### 6A. Xét cổng

- T137 (chờ) Viết test hàm xét cổng: thiếu lần lượt từng mục, từng bằng chứng, từng người ký, từng ngày thì không đạt và nêu đúng mục; kiểm tra tự động không đạt thì chữ ký không thay được (tiêu chí 2, 3) (tests/unit/test_release_gate.py) [S5]
- T138 (chờ) Viết hàm thuần xét cổng (src/stock_analysis/core/release_gate.py) [S5]
- T139 (chờ) Viết test thu thập số liệu: 249 và 250 phiên; đổi mô hình hoặc thêm mã không đặt lại số đếm; không đếm dự báo chạy bù hay dự báo của mô hình thử thách; một khung chưa hiệu chỉnh thì không đạt; nguồn đang bật, kể cả nguồn dự phòng, nằm ngoài danh sách được phép thì không đạt; sửa câu miễn trừ hoặc điều khoản sau khi duyệt thì không đạt (tiêu chí 3, 4, 8) (tests/unit/test_release_gate.py) [S5]
- T140 (chờ) Viết phần đọc trạng thái cổng và thu thập số liệu, chỉ đọc kho (src/stock_analysis/pipeline/release_gate.py) [S5]
- T141 (chờ) Tạo sáu mục, để trống bằng chứng, người ký, ngày và danh sách nguồn được phép (config/release_gate.yaml) [S5]
- T142 (chờ) Viết test `delivery.public` mặc định `false` và không đổi `model_spec_version` (tests/unit/test_config_schema.py) [S5]
- T143 (chờ) Thêm khóa `delivery.public` (src/stock_analysis/config/schema.py) [S5]
- T144 (chờ) Thêm khóa với giá trị `false` (config/default.yaml) [S5]
- T145 (chờ) Thêm khóa vào hợp đồng; chạy lại `test_config_loader.py`, `test_default_config.py` (specs/001-trend-forecast-poc/contracts/config.md) [S5]
- T146 (chờ) Viết test `sa serve` ở chế độ công khai: thiếu điều kiện, tắt đăng nhập, thiếu tài khoản người xem hoặc cookie không an toàn thì từ chối **trước khi** mở cổng mạng; đủ điều kiện thì chạy; `public: false` thì như hiện nay. Viết test `sa release check` liệt kê mục còn thiếu (tests/integration/test_serve_public.py) [S5]
- T147 (chờ) Nối phần xét cổng vào ứng dụng (src/stock_analysis/cli/composition.py) [S5]
- T148 (chờ) Xét cổng trước khi chạy máy chủ (src/stock_analysis/cli/commands/serve.py) [S5]
- T149 (chờ) Viết lệnh `sa release check` (src/stock_analysis/cli/commands/release.py) [S5]

### 6B. Vai trò và quyền

- T150 (chờ) Viết test tài khoản người xem: đọc từ biến môi trường riêng, thiếu một nửa thì báo tên biến và không in giá trị; trùng tên với chủ hệ thống thì từ chối; `delivery.public: false` thì tài khoản này không đăng nhập được; phiên cũ của chủ hệ thống vẫn dùng được (tests/integration/test_viewer_access.py) [S5]
- T151 (chờ) Đọc tài khoản người xem bằng nhóm biến riêng, giữ nguyên `REQUIRED_VARIABLES` (src/stock_analysis/web/settings.py) [S5]
- T152 (chờ) Kiểm đăng nhập với hai tài khoản, thời gian trả lời không để lộ tên nào có thật (src/stock_analysis/web/auth.py) [S5]
- T153 (chờ) Đưa chế độ công khai và tài khoản người xem vào ngữ cảnh của dashboard (src/stock_analysis/web/context.py) [S5]
- T154 (chờ) Viết test duyệt **mọi** route của ứng dụng với vai trò `viewer`: route ngoài danh sách cho phép đều bị từ chối, kể cả route giả thêm trong test; chưa đăng nhập thì bị chuyển tới trang đăng nhập; vượt giới hạn truy cập thì bị chặn; `owner` như hiện nay (tiêu chí 5, 6) (tests/integration/test_viewer_access.py) [S5]
- T155 (chờ) Viết bảng quyền theo vai trò, mặc định cấm, và phần giới hạn truy cập; không import FastAPI (src/stock_analysis/web/access.py) [S5]
- T156 (chờ) Áp dụng quyền và giới hạn truy cập cho mọi trang; thêm route điều khoản (src/stock_analysis/web/app.py) [S5]
- T157 (chờ) Chặn `viewer` ở mọi API nội bộ (src/stock_analysis/web/api.py) [S5]

### 6C. Nội dung cho người ngoài

- T158 (chờ) Viết test nội dung: mọi trang `viewer` xem được đều có tuyên bố miễn trừ; trang hiệu quả chỉ có dự báo thật, có khoảng tin cậy, tách theo phiên bản mô hình và ghi số phiên của từng mã; không có dải kỳ vọng, số backtest, mô phỏng, trọng số, bí mật hay liên kết tới trang bị cấm (tiêu chí 5, 7, 8) (tests/integration/test_viewer_access.py) [S5]
- T159 (chờ) Thêm chuỗi tiếng Việt cho điều khoản và trang người ngoài, đánh dấu bản nháp chờ duyệt (src/stock_analysis/locales/vi.yaml) [S5]
- T160 (chờ) Thêm chuỗi tiếng Anh tương ứng (src/stock_analysis/locales/en.yaml) [S5]
- T161 (chờ) Viết trang điều khoản và miễn trừ song ngữ (src/stock_analysis/web/templates/terms.html.j2) [S5]
- T162 (chờ) Dựng dữ liệu trang cho người ngoài, bỏ phần nội bộ ngay ở tầng dữ liệu chứ không chỉ ẩn ở mẫu (src/stock_analysis/web/views.py) [S5]
- T163 (chờ) Hiện bản cho người ngoài của trang hiệu quả (src/stock_analysis/web/templates/performance.html.j2) [S5]
- T164 (chờ) Ẩn liên kết theo vai trò, thêm liên kết điều khoản; chạy lại T150, T154, T158 cùng `test_web_app.py`, `test_web_api.py`, `test_architecture.py` (src/stock_analysis/web/templates/base.html.j2) [S5]
- T165 (chờ) Thêm hướng dẫn tạo bản băm mật khẩu cho tài khoản người xem; chạy lại `test_cli_auth.py` (src/stock_analysis/cli/commands/auth.py) [S5]

### 6D. Triển khai và tài liệu

- T166 (chờ) Cập nhật tập biến của dịch vụ `web`: đúng các biến cũ cộng biến người xem, không thêm biến nào khác (tests/unit/test_container_files.py) [S5]
- T167 (chờ) Viết test ghi biến người xem lên máy chủ: có đủ cặp thì ghi, thiếu một nửa thì dừng, không có thì như hiện nay (tests/unit/test_deploy_flow.py) [S5]
- T168 (chờ) Truyền biến người xem cho dịch vụ `web` (docker-compose.yml) [S5]
- T169 (chờ) Ghi biến người xem vào `.env` của máy chủ (src/stock_analysis/ops/deploy/server_env.py) [S5]
- T170 (chờ) Thêm tên biến người xem, để trống giá trị; chạy lại T166, T167 cùng `test_no_server_credentials.py` (deploy/server.env.example) [S5]
- T171 (chờ) Viết cách kiểm và ký từng mục, nêu rõ mục nào có kiểm tra tự động (docs/release-gate.md) [S5]
- T172 (chờ) Thêm biến môi trường mới, chế độ công khai và `sa release check` (docs/operations.md) [S5]
- T173 (chờ) Kiểm nhanh cả story: mọi file test của US5, `test_cli_serve.py`, `test_web_*.py` (specs/004-vn30-scaleup-release/implement-report.md) [S5]

## Bước 7: US4 và kết thúc phase

**Chờ**: C7 ghi “Đã xác nhận”; T174 chờ thêm C12.

- T174 (chờ) Ghi quyết định bỏ F5.11 và lý do: ba phương pháp thêm gần nhất đều chưa đủ bằng chứng là có ích. Chủ dự án không đồng ý bỏ thì dừng và lập lại plan cho US4 (docs/features.md) [S4]
- T175 (chờ) Cập nhật trạng thái F7.07, F10.04, F8.06 theo việc đã làm thật; việc còn chờ thì ghi là còn chờ (docs/features.md) [S3]

---

# Nhóm C – Việc của chủ dự án

Các việc này **không có checkbox** vì agent không làm thay được. Chỉ chủ dự án sửa cột “Trạng thái”.

| # | Việc | Khi nào | Trạng thái |
|---|---|---|---|
| C1 | Chạy `uv run python scripts/check.py` để kiểm toàn bộ. Mốc để agent bắt đầu là T001, không phải việc này | Lúc nào cũng được, nhưng phải xong trước C5. Không chặn T002–T068 | Đã đạt ngày 2026-12-27: 4168 test đạt, 1 bỏ qua, độ phủ 98% |
| C2 | Xác nhận các con số mô phỏng trong plan | Trước C6 | Chưa xác nhận |
| C3 | Đối chiếu lô, biên độ, bước giá, thuế, T+ với văn bản gốc; bổ sung nguồn và đặt `verified: true` trong `config/trading_rules_vn.yaml` | Sau T006, trước C6 | Chưa làm |
| C4 | Kiểm các ngày thiếu giá của `E1VFVN30` trên file CafeF thật | Trước C6 | Chưa làm |
| C5 | Chọn bản sao lưu nguồn rồi chạy `sa simulate init --from <file>` một lần duy nhất. Làm trên máy không giữ dữ liệu thật đang vận hành | Sau T068, C1 và C8 | Chưa làm |
| C6 | Chạy theo trình tự ở plan, lệnh nào cũng có `--config config/simulation.yaml`: đăng ký thí nghiệm, nạp dữ liệu và backtest, `sa simulate run`, `sa simulate decide` | Sau C2–C5; mở T069 | Chưa làm |
| C7 | Xác nhận Phase 3 đạt nghiệm thu, kèm bằng chứng theo `requirements.md` mục 12.1. Phase 2 phải đạt trước | Mở T070 và mọi bước sau đó | Chưa xác nhận |
| C8 | Chạy `uv run python scripts/check.py` rồi commit | Sau mỗi story | Đã đạt cho US2 (`0b66b1f`, ngày 2026-12-27). Các story sau: chưa làm |
| C9 | Kiểm danh sách VN30 và ngành hiện hành, sao lưu dữ liệu thật, chép mẫu vào `config/local.yaml`, nạp lịch sử | Sau T119, khi quyết định cho phép | Chưa làm |
| C10 | Đăng ký thí nghiệm mới cho 30 mã, chạy lại backtest và mô phỏng trên cùng bản sao | Sau C9; mở T120 | Chưa làm |
| C11 | US3: commit phần chuẩn bị sau T131; commit phần bổ sung sau T136 và kiểm bằng `git diff --name-only` | Trong Bước 5 | Chưa làm |
| C12 | Đồng ý hoặc không đồng ý bỏ US4 | Trước T174 | Chưa trả lời |
| C13 | Theo dõi 20 phiên liên tiếp đạt trên máy chủ (SC-001). Cần hơn 3 GB bộ nhớ thì quyết định nâng `mem_limit` | Sau C9 | Chưa làm |

Ký cổng phát hành, đổi nguồn dữ liệu có giấy phép và chờ đủ 250 phiên thuộc cổng phát hành riêng, không phải điều kiện nghiệm thu Phase 4.

---

# Đối chiếu với spec

| Yêu cầu | Task, việc |
|---|---|
| FR-001, FR-002 | T071–T079, T113–T116 |
| FR-003 | Không phát sinh việc, vì giữ SQLite; T088 kiểm dữ liệu cũ không đổi |
| FR-004, FR-005 | T080, T081, T104–T112 |
| FR-006, FR-007 | T002–T006, T024–T029 |
| FR-008, FR-009 | T039–T042, T053–T057 |
| FR-010 | T121–T136 |
| FR-011 | T174 (đề xuất bỏ) |
| FR-012, FR-013 | T137–T149, T171 |
| FR-014 | T150–T157 |
| FR-015, FR-018 | T016, T021, T049, T050, T053 |
| FR-016 | T043, T044, T069, T077, T120 |
| FR-017, FR-019 | T030–T035, T055 |
| FR-020 | T036, T037, T046–T048 |
| SC-001 | T096–T103, T114, C13 |
| SC-002 | T135, T136, C11 |
| SC-003, SC-005 | T024–T068, C6 |
| SC-004 | T137, T146 |
| SC-006 | T069, T075, T077 |

---

# Việc đang chặn

Không còn. T068 từng bị chặn bởi `tests/contract/test_migrator_0015.py`. Chủ dự án đã đồng ý thêm file này vào phạm vi của [plan.md](./plan.md). Test giờ chỉ nâng đến bản 15, nên không đỏ lại khi có migration mới.
