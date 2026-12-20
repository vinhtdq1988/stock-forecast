# Implementation Plan: PoC dự báo xu thế cho 5 mã cổ phiếu (Phase 1)

**Branch**: `001-trend-forecast-poc` (chưa tạo) | **Date**: 2026-12-19 | **Spec**: [spec.md](./spec.md)

## Summary

Xây một chương trình dòng lệnh `sa` chạy trên máy cá nhân. Nó nạp giá từ file CafeF cho 5 mã, kiểm tra và điều chỉnh giá, dự báo xu thế h5 và h20, kiểm định trên quá khứ, và tự lưu dự báo thật sau mỗi phiên.

Các lựa chọn kỹ thuật chính (lý do ở [research.md](./research.md)):

- Một gói Python, lõi tách khỏi adapter. Dữ liệu nằm trong SQLite; file gốc giữ nguyên trên đĩa.
- Backtest và chạy hằng ngày dùng **chung một đường tính toán**, nên cùng một ngày cho cùng kết quả.
- Giá được điều chỉnh lại cho từng đoạn giữa hai sự kiện, để không dùng thông tin tương lai.
- Windows Task Scheduler gọi một lệnh ngắn nhiều lần; lệnh tự biết có việc cần làm hay không.

## Technical Context

**Language/Version**: Python 3.13, ghim bằng `.python-version` và `uv.lock`

**Primary Dependencies**: numpy, pandas, pydantic, PyYAML, typer, httpx, pyarrow, matplotlib, jinja2, tzdata

**Storage**: SQLite (`sqlite3` có sẵn); file zip gốc; Parquet cho kết quả backtest

**Testing**: pytest, pytest-cov, pytest-socket, pytest-xdist; TA-Lib làm giá trị tham chiếu, chỉ dùng trong test

**Target Platform**: Windows 10 trở lên (máy chạy thật); Linux phải đạt cùng bộ test, vì Phase 2 chạy trên VPS

**Project Type**: Chương trình dòng lệnh, một gói duy nhất

**Performance Goals**: Một ngày phân tích dưới 5 phút (SC-004); backtest 10 năm × 5 mã dưới 15 phút trên 2 vCPU, 4 GB RAM (SC-005)

**Constraints**: Dữ liệu miễn phí; không dùng thông tin sau ngày *t*; chạy lại cho cùng kết quả; phân tích và backtest chạy không cần mạng

**Scale/Scope**: 5 mã, khoảng 23.000 dòng giá, khoảng 77 ngày sự kiện từ năm 2015 (tự suy ra, nhập tay là tùy chọn), khoảng 20.000 dự báo mỗi backtest, một người dùng

Không còn mục NEEDS CLARIFICATION.

## Constitution Check

*Kiểm tra hai lần theo [constitution](../../.specify/memory/constitution.md) v1.0.0: trước nghiên cứu và sau thiết kế.*

| Nguyên tắc | Cách thiết kế đáp ứng | Trước | Sau |
|---|---|---|---|
| I. Đúng thời điểm | `AnalysisContext` chặn đọc dữ liệu sau *t*. Giá điều chỉnh chỉ dùng sự kiện ≤ *t*. Dữ liệu cửa sổ khóa bị cắt trước khi vào engine. Một hàm duy nhất trả về nhãn đã biết tại mốc học | Đạt | Đạt |
| II. Test trước | `tasks.md` phải xếp task test trước task code. Dữ liệu mẫu cắt từ file CafeF thật được chuẩn bị ở lát đầu | Đạt | Đạt |
| III. Test theo thành phần | Bộ test chung tự áp dụng cho mọi chỉ báo và phương pháp đã đăng ký; contract test cho từng port; golden test gắn với `version` ([contracts/plugins.md](./contracts/plugins.md)) | Đạt | Đạt |
| IV. Chất lượng mã | `scripts/check.py` chạy ruff, mypy, pytest; CI gọi đúng lệnh này. Quy tắc thị trường nằm trong cấu hình | Đạt | Đạt |
| V. Bằng chứng trung thực | Trigger chặn sửa dự báo. Ngưỡng phải đăng ký trước backtest. Lần mở cửa sổ khóa được ghi trước khi đọc dữ liệu. Có đủ ba loại kết luận | Đạt | Đạt |
| VI. Lõi độc lập | Lõi chỉ biết port. Một test đọc các lệnh import và báo lỗi nếu lõi dùng adapter, `sqlite3` hoặc `httpx` | Đạt | Đạt |
| Dữ liệu thô, ghi an toàn | Không ghi đè file; nhận diện bằng mã băm; mỗi mã một transaction | Đạt | Đạt |
| Điều khoản nguồn | Mỗi phiên tải một lần, chỉ dùng cá nhân, dừng khi bị từ chối. Không tìm thấy điều khoản nào của CafeF; chủ dự án đã biết và chọn bật mặc định | Đạt | Đạt |
| Không âm thầm thay dữ liệu | Sự kiện suy ra dùng hệ số của nguồn, có dấu “chưa xác minh” và được liệt kê trong báo cáo | Đạt | Đạt |
| Cổng chất lượng dữ liệu | Một mã “đạt” khi `quality` và `adjust` đã chạy xong sau lần nạp gần nhất, với đúng danh sách sự kiện hiện tại, đủ lịch sử, không tạm ngừng và có giá tại ngày phân tích. Dòng có bốn mức giá không hợp lệ vẫn được dùng và được báo cáo, vì đó là giá trị của nguồn (3–7 dòng mỗi mã từ năm 2015). Chặn theo ngưỡng là F3.04, Phase 2 | Đạt | Đạt |
| Tuyên bố miễn trừ | Một hàm chung chèn vào mọi đầu ra; thiếu là test thất bại | Đạt | Đạt |

**Quyết định của chủ dự án ngày 2026-12-19**, để không bước nào phải chờ việc làm tay:

| Việc | Quyết định | Chi tiết |
|---|---|---|
| Thiếu thông tin sự kiện doanh nghiệp | Không chặn. Dùng hệ số suy ra từ CafeF, đánh dấu “chưa xác minh” | [research.md](./research.md) R6 |
| Tải file CafeF | Mặc định tự kiểm tra và tải hằng ngày | R1 |
| Lịch nghỉ 2027 | Theo lịch nghỉ lễ của Nhà nước, không chờ HOSE | R13 |

## Điểm khác với `features.md` đã được duyệt

Plan khác `features.md` v0.6 ở ba điểm dưới đây. Chủ dự án đã duyệt ngày 2026-12-19, và `features.md` v0.7 đã được sửa theo:

| Mục | v0.6 ghi | v0.7 ghi | Lý do |
|---|---|---|---|
| F5.02 bước 6 | `strength = \|score\|` trong mọi trường hợp | Khi nhận định đi ngang và ADX thấp: `strength = 1 − \|score\| / dead_zone` | Nếu giữ nguyên, mô hình hầu như không bao giờ dự báo “đi ngang”, dù nhãn này chiếm khoảng 55% (R11) |
| F7.01 cấu hình | `min_train_sessions: 500` | 400 | Trước cửa sổ đầu tiên chỉ có 499 phiên (R12) |
| F9.02 ví dụ | Chạy lúc 17:30 | 21:45 | File CafeF ra khoảng 21:33–22:16 (R2) |

`features.md` F8.01 cũng đã thêm ba lệnh mới: `sa run auto`, `sa schedule`, `sa experiment edit`. Giao diện `MarketDataSource` ở `requirements.md` mục 9 chỉ là minh họa; bản dùng thật ở [contracts/plugins.md](./contracts/plugins.md).

Sau `/speckit-analyze`, `features.md` lên v0.8 để bổ sung công thức cho ba phương pháp ([research.md](./research.md) R15) và sửa các chỗ mâu thuẫn. Lần phân tích thứ hai đưa `features.md` lên v0.9: bỏ khỏi Phase 1 những mục chưa cần (file `.parquet`, dấu hàng nghìn, điểm chất lượng theo mã, trợ giúp tiếng Anh, cột “người chạy”), và sửa các chỗ lệch với contracts. Danh sách thay đổi ở phần lịch sử của `features.md`.

## Project Structure

### Documentation (this feature)

```text
specs/001-trend-forecast-poc/
├── spec.md
├── plan.md                  # file này
├── research.md              # quyết định kỹ thuật và số liệu đã đo
├── data-model.md            # bảng, quy tắc, vòng đời
├── quickstart.md            # các bước kiểm chứng
├── contracts/
│   ├── cli.md               # lệnh và mã thoát
│   ├── config.md            # cấu hình, ngưỡng mặc định, mã phiên bản
│   ├── cafef-files.md       # định dạng và cách tải file CafeF
│   ├── plugins.md           # giao diện mở rộng và test bắt buộc
│   └── backtest-report.md   # nội dung báo cáo và cách ra kết luận
└── tasks.md                 # do /speckit-tasks tạo
```

### Source Code (repository root)

```text
src/stock_analysis/
├── core/                # kiểu dữ liệu, port, context, lịch, nhãn, điều chỉnh giá, quy tắc chất lượng
├── indicators/          # engine và bốn nhóm chỉ báo
├── analyzers/           # trend, momentum, volatility_breakout
├── aggregators/         # khung chung, weighted_vote
├── backtest/            # cửa sổ, engine, baseline, chỉ số, bootstrap, kết luận
├── pipeline/            # use case: ingest, quality, adjust, analyze, daily, auto, health
├── reporting/           # báo cáo Markdown, biểu đồ, tuyên bố miễn trừ
├── adapters/
│   ├── datasource/      # csv_cafef, manual_corporate_actions, inferred_corporate_actions
│   ├── storage/         # sqlite (kèm migrations/*.sql), raw_store, artifacts, run_lock
│   ├── scheduler/       # windows_task
│   ├── system_clock.py  # đồng hồ thật
│   └── code_version.py  # git commit đang chạy
├── config/              # schema, nạp và hợp nhất, mã phiên bản
├── registry.py          # đăng ký và tạo plugin theo id
├── plugin_discovery.py  # tìm plugin trong plugins/ và entry point
├── logging_setup.py     # nhật ký JSON, che bí mật
└── cli/                 # các lệnh typer, nơi duy nhất ghép lõi với adapter
plugins/                 # plugin thêm ngoài
config/                  # default.yaml, holidays_vn.yaml, corporate_actions.yaml, mismatch_notes.yaml
scripts/                 # check.py, benchmark_backtest.py, spike/
tests/
├── fixtures/            # trích đoạn file CafeF thật, đáp án tính tay
├── helpers/             # đồng hồ giả, chuỗi giá giả, đóng zip CafeF
├── unit/
├── contract/            # bộ test chung cho từng port
├── lookahead/           # test tự áp dụng cho mọi chỉ báo và phương pháp
├── golden/
└── integration/         # CLI và pipeline với cơ sở dữ liệu tạm
.github/workflows/check.yml
```

**Structure Decision**: Một gói duy nhất, theo cấu trúc ở `features.md` F0.02. “Lõi” theo nghĩa của constitution (mypy strict, độ phủ ≥ 80%) gồm `core`, `indicators`, `analyzers`, `aggregators` và `backtest`. Các gói này không được import `adapters` hay `cli`. Phần `pipeline` chỉ làm việc qua port.

Trích đoạn dữ liệu CafeF trong `tests/fixtures/` chỉ giữ số dòng tối thiểu. Dự án không phân phối lại dữ liệu, nên cần xem lại thư mục này nếu kho mã là công khai.

## Thiết kế chính

### Luồng một phiên

```text
file CafeF ─> kho thô ─> daily_bars ─> kiểm tra chất lượng ─> điều chỉnh, so với CafeF
                                                    │
  sự kiện nhập tay hoặc suy ra, ngày ≤ t ───────────┤
                                                    v
                        AnalysisContext(t) ─> 3 phương pháp ─> tổng hợp ─> lưu dự báo
```

Backtest dùng lại phần từ `AnalysisContext` đến bước tổng hợp, chỉ khác là lặp qua nhiều ngày và ghi ra Parquet.

### Các điểm dễ sai

| Điểm | Cách xử lý |
|---|---|
| Nhiều sự kiện trong một ngày | Tính gộp một công thức; kiểm bằng ví dụ SSI 08/09/2021 |
| Nhập tay lệch ngày so với CafeF | Không suy ra thêm sự kiện trong vòng 5 phiên quanh đó, để không điều chỉnh hai lần |
| Đếm *N* phiên khi có phiên thiếu | Đếm theo lịch giao dịch, không theo số dòng |
| Nhãn rơi sang cửa sổ khóa | Cắt dữ liệu tại ngày cuối của cửa sổ cuối cùng được chạy, nên nhãn tự thành trống |
| Sự kiện mới làm đổi backtest cũ | Chuỗi giá tính nhãn chỉ điều chỉnh đến ngày cắt, không đọc `adjusted_bars` |
| Sửa sự kiện mà quên chạy lại `sa adjust` | So `actions_hash`; khác thì bỏ qua mã và nêu lệnh cần chạy |
| File được đăng lại cùng tên | Nhận diện bằng mã băm |
| Một mã thiếu phiên mới nhất | Lưu dự báo cho các mã khác; lần gọi sau chỉ tải lại nếu file đổi |
| Dự báo thật bị tính hai lần | View `scoring_forecasts` chỉ lấy bản sớm nhất |
| Chạy lại báo cáo làm mở thêm cửa sổ khóa | Lệnh chạy lại dùng `--from`, `--to`, không có `--open-holdout` |
| File của thứ Sáu ra vào thứ Bảy | Ngày nghỉ không tạo phiên mới nhưng vẫn chạy bù phiên chưa xong |

## Thứ tự triển khai

Theo sáu lát ở `features.md` mục 2, có điều chỉnh để không bị chặn:

| Lát | Nội dung | Cần có trước | User Story |
|---|---|---|---|
| 1.1 | Khung dự án, cấu hình, plugin, nhật ký, kiểu dữ liệu; cơ sở dữ liệu và migration | Không | Nền |
| 1.2 | Kho thô, lịch, tải và nạp file CafeF, sự kiện nhập tay | 1.1 | US1 |
| 1.3 | Chất lượng, sự kiện suy ra, điều chỉnh giá, so với CafeF | 1.2 | US2 |
| 1.4 | Chỉ báo, ba phương pháp, tổng hợp, lưu dự báo | 1.3 | US3, US5 |
| 1.6 | Chạy tự động, lệnh trạng thái | 1.4 | US1, US3 |
| 1.5 | Backtest, baseline, báo cáo, sổ thí nghiệm | 1.4 | US4 |

- Migration chuyển từ lát 1.2 sang 1.1, vì nhật ký chạy và phiên bản cấu hình cần bảng để ghi (review M5).
- Lát 1.6 nên làm trước 1.5, để dự báo thật tích lũy sớm hơn.
- Trước khi cắt dữ liệu mẫu ở lát 1.1, phải đối chiếu 5 mã với danh sách VN30 hiện hành (T315).
- Không lát nào phải chờ nhập sự kiện. Chỉ cần tra công bố cho ít nhất 3 sự kiện để nghiệm thu SC-003.

## Rủi ro chính

| Rủi ro | Giảm thiểu |
|---|---|
| CafeF chặn tải tự động, hoặc đổi địa chỉ | Nạp tay vẫn chạy; phần tải nằm gọn trong một adapter |
| File ra sau 09:00, mất dự báo thật của phiên đó | Ghi lý do. Có 3 trong 20 phiên gần đây có dấu hiệu này, cần theo dõi khi chạy thử (R2) |
| Nhập sai sự kiện | So với giá điều chỉnh của CafeF và báo chỗ lệch |
| CafeF điều chỉnh sai ở ngày chưa nhập tay | Không tự phát hiện được. Báo cáo ghi số sự kiện chưa xác minh; ít nhất 3 sự kiện được đối chiếu tay |
| Khối lượng không được điều chỉnh ở ngày suy ra | Nêu trong báo cáo; nhập tay các đợt chia cổ phiếu lớn nếu cần |
| Kết quả là “chưa đủ dữ liệu” | Đã lường trước: h5 chỉ phát hiện được lợi thế từ khoảng 2,6 điểm % (R10). Quy tắc quyết định có nhánh riêng |
| Kho thô lớn dần, khoảng 22 GB mỗi năm | `sa health` hiển thị dung lượng; quyết định cách lưu trữ ở Phase 2 |

## Complexity Tracking

Không có vi phạm constitution cần giải trình.
