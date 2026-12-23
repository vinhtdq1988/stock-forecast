# Kế hoạch: Chấm điểm hằng ngày, dashboard và mở rộng kiểm định (Phase 2) — đợt US5

**Spec**: [spec.md](spec.md) · **Yêu cầu gốc**: [requirements.md](../../docs/requirements.md), [features.md](../../docs/features.md) (F4.06, F5.05, F5.06, F5.07, F7.05, F7.06, F7.08, F11.05) · **Constitution**: [constitution.md](../../.specify/memory/constitution.md)

## Ghi chú về phạm vi và spec

**Phạm vi plan này: chỉ User Story 5 (US5) — thêm phương pháp và đo phương pháp nào thực sự có ích (FR-025 đến FR-030).** US6 lập plan riêng sau đợt này.

Thuật ngữ dùng trong plan (spec chưa định nghĩa):

| Thuật ngữ | Ý nghĩa |
|---|---|
| Ablation | Bỏ từng phương pháp khỏi bộ tổng hợp rồi đo kết quả đổi bao nhiêu. Phương pháp có ích thì bỏ đi kết quả xấu hơn |
| Block bootstrap | Lấy lại mẫu có hoàn lại theo **khối ngày liên tiếp**, để giữ được sự chồng lấn của nhãn (nhãn h20 của hai ngày liền kề dùng chung 19 phiên giá) |
| Holm | Cách hiệu chỉnh khi kiểm nhiều giả thuyết cùng lúc, để thử càng nhiều thì càng khó kết luận “có ý nghĩa” |
| Biến thể | Một cấu trúc mô hình đã được đo (mỗi `model_spec_version` khác nhau là một biến thể) |

**Trạng thái các đợt**

| Đợt | Trạng thái | Plan cũ |
|---|---|---|
| US1, US2 | Xong | `git show d9d6511:specs/002-daily-evaluation-dashboard/plan.md` |
| US3 lát A–E | Xong | `git show 633a7ac:specs/002-daily-evaluation-dashboard/plan.md` |
| US3 lát F–G (FastAPI, `sa serve`, container) | **Vẫn bị chặn**: `fastapi` và `uvicorn` chưa có trong `pyproject.toml` (đã kiểm ngày 2026-12-23). Chủ dự án cần `uv add fastapi uvicorn` và `uv lock` | như trên |
| US4 lát A–E1, tài liệu | Xong. **Lát E2 (adapter nguồn thứ hai) chờ chủ dự án chọn nguồn** | `git show c8b4d62:specs/002-daily-evaluation-dashboard/plan.md` |
| **US5** | **Plan này** | |

US5 không phụ thuộc lát F–G của US3 hay lát E2 của US4, nên làm ngay được. `tasks.md` và `implement-report.md` đang nằm trong thư mục là của đợt US4; bước tasks sẽ thay chúng, bản cũ còn trong git (`git show de763ce:specs/002-daily-evaluation-dashboard/tasks.md`).

**Spec không mâu thuẫn với constitution, `requirements.md` hay `features.md` ở mức chặn việc lập plan.** Có 10 chỗ spec để plan quyết định hoặc `features.md` lệch với thực tế môi trường. Chủ dự án đổi ý thì sửa plan, không cần sửa spec.

**Lưu ý quan trọng (chỗ #10):** lát D **làm đổi `model_spec_version` của cấu hình mặc định một lần**, dù cả ba phương pháp mới vẫn tắt. Lý do: `CompositionRoot.component_versions` (`src/stock_analysis/cli/composition.py:463`) đưa **mọi chỉ báo đã đăng ký** vào `components`, không lọc theo việc có phương pháp nào dùng, và `model_spec_version` (`config/version.py:66`) băm cả `components`. Lát D đăng ký 7 chỉ báo mới nên mã đổi. Các lát A, B, C, E, F, G **không** làm đổi mã này.

| # | Chỗ chưa rõ | Cách plan xử lý |
|---|---|---|
| 1 | **Mức ý nghĩa** (FR-028): spec giao cho plan chọn và đăng ký trước. | Kiểm định một phía, mức sai toàn nhóm `alpha = 0,05`, hiệu chỉnh Holm. `m` = số kiểm định trong cùng một lần chạy (xem “Quy tắc kiểm định”). Giá trị nằm ở cấu hình `significance` và được chụp vào thí nghiệm khi đăng ký; đổi sau khi thấy kết quả thì thí nghiệm bị từ chối chạy tiếp, phải đăng ký thí nghiệm mới |
| 2 | **Thư viện.** F5.07 nêu `statsmodels` (ADF) và `arch` (GARCH). Cả hai chưa có trong `pyproject.toml`; thêm cần `uv lock` do chủ dự án làm (cùng vướng mắc với `fastapi`). | Không thêm phụ thuộc. ADF tự cài bằng `numpy` và so với giá trị tới hạn MacKinnon (không tính p-value); biến động dùng EWMA; **không có GARCH**. Metadata ghi `adf_stat`, `adf_stationary` thay cho `adf_pvalue`. Đây là lệch so với `features.md`, ghi ở Complexity Tracking để chủ dự án duyệt |
| 3 | Mùa vụ (F5.07 bước 5) “mặc định tắt cho đến khi chứng minh có ý nghĩa”; Diebold–Mariano (F7.06 bước 5) “tùy chọn”. | **Không làm trong đợt này.** Mỗi đặc trưng mùa vụ thêm biến thể phải đếm; không có nó thì FR-025 vẫn đủ. Ghi vào `implement-report.md` như phần chưa làm |
| 4 | Spec và `features.md` không cho số cụ thể của ba phương pháp (ngưỡng spike khối lượng, biên độ “đi ngang”, tỷ lệ thân và bóng nến, độ chênh hai đỉnh). | Mặc định cấu hình được, viết vào `contracts/analysis-methods.md` **trước khi** viết test. Ngưỡng được đóng băng cùng cấu trúc qua `registered_spec` (lát G) |
| 5 | FR-026: “chỉ bật mặc định sau khi đã đánh giá riêng”. | Cả ba phương pháp thêm vào `default.yaml` với `enabled: false`. Bật là thay đổi cấu hình **do chủ dự án làm sau khi** thí nghiệm kết luận `accepted`; việc đó đổi `model_spec_version` (tiêu chí 5). Riêng việc **thêm mục `analyzers` có `enabled: false`** thì không đổi `model_spec_version`, vì `model_spec_version` chỉ băm phương pháp đang bật (`config/version.py:78-80`) và `component_versions` chỉ lấy phương pháp đang bật (có test, xem “Cách kiểm thử”). Còn việc **đăng ký chỉ báo mới** ở lát D thì có đổi (xem #10) |
| 6 | Tiêu chí 2 đòi “phương pháp ngẫu nhiên” và “phương pháp có tín hiệu cài sẵn”. | Là **test double** trong `tests/helpers`, đăng ký vào `Registry` riêng của test. Không đưa phương pháp điều khiển vào sản phẩm |
| 7 | Ablation, thống kê mô hình nến và độ nhạy chạy trên dữ liệu nào? | Chỉ **vùng dữ liệu của thí nghiệm** (cửa sổ không khóa, 2017 đến 2024). Các lệnh mới **không có** `--open-holdout`; muốn mở cửa sổ khóa vẫn phải đi qua `sa backtest --open-holdout` như cũ. Cả ba từ chối chạy dưới thí nghiệm `exploration` (FR-030) |
| 8 | “Lưới tham số được đếm đủ số điểm” (FR-030): lưới không lưu mỗi điểm thành một lần backtest. | Mỗi lần chạy ghi `metrics.variant_specs` (danh sách `model_spec_version` đã đo, gồm cả điểm lưới và biến thể bỏ-từng-cái). `count_variants` lấy hợp của danh sách này với `model_spec_version` của các lần chạy |
| 9 | Ngưỡng cảnh báo overfitting (FR-029) chưa có số. | Mặc định khởi điểm trong cấu hình `sensitivity` (xem phần Dữ liệu), chưa hiệu chỉnh, được chụp vào thí nghiệm khi đăng ký |
| 10 | **Lát D đổi `model_spec_version` của dự báo thật hằng ngày** dù cấu trúc dự báo không đổi (7 chỉ báo mới đi vào `components`). Spec không nói gì về tình huống này; tiêu chí 5 chỉ nói về việc thêm phương pháp làm đổi model spec. | **Chọn cách (a): chấp nhận đổi một lần, có chủ đích, tại lát D.** Dự báo thật trước lát D vẫn được chấm riêng (khớp tiêu chí 5) và scorecard tách làm hai model spec, không gộp. Ghi vào Complexity Tracking, `CHANGELOG.md`, `docs/operations.md`. Lát D vào cùng lúc với việc chủ dự án chấp nhận sự tách này (xem “Việc chờ chủ dự án” #1 và “Thứ tự làm”). Phương án (b) đã cân nhắc và không chọn (xem Complexity Tracking) |

**Việc chờ chủ dự án** (không chặn viết mã)

1. **Chấp nhận việc tách model spec ở lát D** (chỗ #10). Từ lát D trở đi, dự báo thật hằng ngày mang `model_spec_version` mới; các dự báo thật trước đó mang mã cũ, vẫn được chấm và hiện ở scorecard riêng. Hai bên không gộp. Hệ quả cần biết trước khi nhập lát D vào nhánh đang chạy trên máy chủ:
   - Scorecard của spec mới **chưa có dải kỳ vọng** cho đến khi có một lần `sa backtest` `ok` chạy dưới spec mới (`latest_backtest` ở `pipeline/scorecard.py:76` chọn theo đúng `model_spec_version`). Số thống kê của spec mới bắt đầu tích lũy lại từ 0.
   - `sa run auto` tính “phiên đã xong” theo `model_spec_version` (`pipeline/session_state.py:45`). Nếu lát D được triển khai khi phiên mục tiêu đã có dự báo dưới mã cũ thì phiên đó coi như chưa xong dưới mã mới: chạy lại trước hạn thì sinh thêm một bộ dự báo thật dưới mã mới cho cùng phiên; quá hạn thì bị ghi “Bị lỡ” oan. **Cách tránh:** triển khai lát D vào ngày nghỉ, trước giờ mở cửa của phiên kế tiếp, rồi chạy `sa run auto` một lần và kiểm tra (xem `docs/operations.md`).
   - Nếu chủ dự án không chấp nhận, giữ lát D ngoài nhánh chính; các lát khác không phụ thuộc lát D. Phương án thay thế là (b) ở Complexity Tracking.
2. Sau khi công cụ xong: đăng ký thí nghiệm, chạy ablation trên dữ liệu thật, quyết định bật hay giữ tắt từng phương pháp (SC-003). Đây là kết luận về dữ liệu, không phải việc của mã.
3. Chạy `uv run python scripts/check.py` (khoảng 27 phút, vượt giới hạn của step implement) và so số test với mốc cuối đợt US4.
4. Tồn đọng của đợt trước: lát E2 (US4), lát F–G (US3).
5. (Tùy chọn) Nếu muốn GARCH thật: `uv add arch` rồi `uv lock`; làm thành một task riêng sau đợt này.

## Cách tiếp cận

**Làm công cụ đo trước, rồi mới thêm phương pháp.** Công cụ đo gồm hàm kiểm định ý nghĩa thuần, ablation, và lưới độ nhạy. Ba phương pháp mới thêm bằng plugin ở trạng thái tắt, nên không phương pháp nào ảnh hưởng **nội dung** dự báo thật (nhãn, xác suất) cho đến khi được đo và được chủ dự án bật. Riêng **mã** `model_spec_version` thì đổi một lần ở lát D, vì lát D đăng ký 7 chỉ báo mới (chỗ #10). Ablation **không chạy lại phương pháp** cho mỗi biến thể: engine backtest ghi tín hiệu của từng phương pháp một lần, rồi mỗi biến thể được gộp lại bằng chính bộ tổng hợp đang cấu hình. Cách này giữ đúng đường tính của dự báo thật (một bộ tổng hợp duy nhất, không có bản viết lại) và làm lưới độ nhạy rẻ: đổi tham số một phương pháp thì chỉ chạy lại phương pháp đó, tín hiệu các phương pháp còn lại lấy từ bản đã ghi.

| Lát | Nội dung | Yêu cầu | Dùng được khi nào |
|---|---|---|---|
| A | Hàm kiểm định ý nghĩa (bootstrap cặp, hoán vị khối, Holm) và cấu hình `significance` | FR-028 | Độc lập, kiểm bằng mô phỏng |
| B | Engine ghi tín hiệu, `sa backtest --ablation [--analyzers]`, báo cáo `ablation.md`, đếm biến thể | FR-027, FR-030 (đếm) | Đo được ba phương pháp hiện có ngay |
| C | `volume_wyckoff` (giá–khối lượng) | FR-025, FR-026 | Sau B, đo được bằng ablation |
| D | Đặc trưng thống kê (F4.06) và `quant`. **Đổi `model_spec_version` một lần** (chỗ #10) | FR-025, FR-026 | Như C, sau khi chủ dự án chấp nhận tách model spec |
| E | `patterns` (nến và mô hình giá) và bảng thống kê từng mô hình | FR-025, FR-026, FR-028 | Như C |
| F | `sa sensitivity`: lưới tham số, độ ổn định, cảnh báo overfitting, từ chối `k` | FR-029, FR-030 | Sau B |
| G | Gắn thí nghiệm với cấu trúc mô hình (`registered_spec`), tài liệu, nghiệm thu | FR-030 | Cuối đợt |

**Thứ tự làm: A, B, C, E, F, G, rồi D.** Lát D làm sau cùng và là nhóm commit riêng, để việc chủ dự án chấp nhận tách model spec là một quyết định rõ ràng và để có thể bỏ riêng lát D mà không đụng lát khác. Lát C và E chỉ đăng ký **phương pháp** (không phải chỉ báo) nên không đổi `model_spec_version` khi tắt. Thứ tự này không đổi nội dung từng lát.

**Các quyết định chính và lý do**

| Việc | Chọn | Lý do |
|---|---|---|
| Gộp lại tín hiệu cho từng biến thể | Dựng lại `Signal` từ bảng đã ghi (có `probs`, nên `signal_probs` trả đúng giá trị cũ) rồi gọi `aggregator.combine` thật | Không có bản viết lại thứ hai của bộ tổng hợp. Test bắt buộc: gộp đủ bộ phương pháp phải trùng từng cột với dự báo của engine |
| Dùng chung phần quyết định nhãn | Tách hàm `decide_label` từ `build_forecast` (không đổi hành vi, không đổi `FRAME_VERSION`) | Ablation cần cột `label`, `uncertain`, `confidence`, `agreement` mà không cần `Forecast` đầy đủ |
| Bootstrap | Dùng lại `DayResampler` và `block_weights`; mọi biến thể dùng **cùng một bộ trọng số ngày** | Hiệu số cặp có khoảng tin cậy hẹp hơn, và 5 mã luôn được lấy cùng ngày (không coi là 5 mẫu độc lập) |
| Chỉ số có p-value | Chỉ độ chính xác cân bằng. Brier và đúng hướng chỉ có khoảng tin cậy | Giữ `m` nhỏ để Holm không quá khắt khe; khớp “hai chỉ số chính” của F11.01 |
| Chỉ báo của F4.06 | Đặc trưng một chuỗi (lợi suất log, skew, kurt, tự tương quan, Hurst, z-score, hồi quy, EWMA) **đăng ký như chỉ báo**. Đặc trưng hai chuỗi (beta, tương quan, RS với VNINDEX) là **hàm thuần** gọi trong `quant` | Giao diện chỉ báo chỉ nhận một bảng giá. Đăng ký thì được bộ test nhìn trước tương lai tự áp dụng; hàm hai chuỗi có test cắt riêng |
| Báo cáo ablation | File riêng `ablation.md` (cùng thư mục lần chạy), `report.md` chỉ thêm một dòng dẫn khi có | Không đánh lại số mục của báo cáo backtest. File mới vẫn dùng khối cảnh báo và tuyên bố miễn trừ có sẵn |
| Lần chạy `--ablation` hay `sa sensitivity` có tạo `BacktestRun` | Có, **một** dòng cho mỗi lần chạy | Dùng lại sổ thí nghiệm, đếm biến thể và khóa thí nghiệm sẵn có. Điểm lưới và biến thể bỏ-từng-cái nằm trong `metrics.variant_specs` |
| `result_hash` | Không đổi với lần chạy không có `--ablation` | Bản backtest cũ vẫn tái lập; khóa mới nằm ngoài `_HASHED_KEYS` |
| Thống kê mô hình nến | Dùng cùng hàm kiểm định của lát A; cần lợi suất tương lai nên thêm cột `fwd_return` vào bảng tín hiệu | Không đổi cột của `forecasts.parquet` |

## File sẽ thêm／sửa

**Lát A — kiểm định ý nghĩa (FR-028)**

- `src/stock_analysis/config/schema.py` — sửa: thêm `SignificanceConfig` (`alpha`, `correction`, `min_occurrences`, `permutations`) và `AppConfig.significance` có mặc định, để file cấu hình cũ vẫn hợp lệ.
- `config/default.yaml`, `specs/001-trend-forecast-poc/contracts/config.md` — sửa: mục `significance`. Test `test_default_yaml_is_valid_and_matches_the_contract` đòi cả ba nơi khớp từng khóa.
- `src/stock_analysis/backtest/significance.py` — thêm: `paired_bootstrap_p` (H0: hiệu số ≤ 0), `block_permutation_p` (hoán vị khối ngày của nhãn so với dự đoán, mọi mã cùng ánh xạ ngày), `holm`. Hàm thuần, chỉ dùng `numpy`, seed truyền vào.
- `src/stock_analysis/pipeline/experiments.py` — sửa: `thresholds_snapshot` thêm các khóa `significance.*` và `sensitivity.*`; `compare_thresholds` bỏ qua khóa **mới** vắng trong bản đã đăng ký từ trước (hằng `LATE_KEYS`), để thí nghiệm cũ không bị từ chối oan (đã xảy ra với `quality.gate` ở đợt US4).

**Lát B — ablation (FR-027)**

- `src/stock_analysis/backtest/label_series.py` — sửa: `SymbolLabels.returns` (lợi suất tương lai theo phiên và khung, `NaN` khi chưa có). Không đụng `core/labels.py`; test so với `make_labels` để dấu và ngưỡng khớp.
- `src/stock_analysis/backtest/engine.py` — sửa: `run_engine(..., record_signals=False)`; `EngineResult.signals` (bảng tín hiệu, xem phần Dữ liệu); hàm mới `run_signals` chỉ chạy phương pháp và ghi tín hiệu, không tính nhãn và baseline (dùng cho lát F).
- `src/stock_analysis/aggregators/frame.py` — sửa: tách `decide_label` dùng chung với `build_forecast`.
- `src/stock_analysis/backtest/ablation.py` — thêm: `replay_signals` (dựng lại `Signal` một lần), `recombine` (một biến thể), `contributions` (Δ có khoảng tin cậy và p-value), `signal_correlation`, `rank`. Không đọc kho, không ghi file.
- `src/stock_analysis/reporting/ablation_report.py`, `src/stock_analysis/reporting/templates/ablation_report.md.j2` — thêm: bảng xếp hạng, bảng Δ, tương quan, bảng thống kê mô hình nến (lát E), khối cảnh báo bắt buộc và tuyên bố miễn trừ.
- `src/stock_analysis/reporting/figures.py` — sửa: heatmap tương quan giữa các phương pháp.
- `src/stock_analysis/core/ports.py` — sửa: `ArtifactStore.save_backtest` nhận thêm `signals` và `extra_reports`; `ExperimentRepository.count_variants(experiment_id, adding: Collection[str])`.
- `src/stock_analysis/adapters/storage/artifacts.py` — sửa: ghi `signals.parquet`, `ablation.md` và hình kèm; ghi theo kiểu thư mục tạm rồi đổi tên như hiện nay.
- `src/stock_analysis/adapters/storage/sqlite/experiments.py` — sửa: `count_variants` lấy hợp `model_spec_version` và `metrics.variant_specs` của mọi lần chạy.
- `src/stock_analysis/pipeline/backtest.py` — sửa: `BacktestRequest` thêm `ablation` và `analyzers`; `BacktestSetup` thêm hàm `variant_spec(analyzers)`; từ chối `ablation` với `exploration` và với `--open-holdout`; ghi `metrics.ablation` và `metrics.variant_specs`; `_summary` nêu kết luận ablation.
- `src/stock_analysis/pipeline/backtest_extras.py` — thêm: phần việc sau engine của ablation và (lát F) lưới, để `backtest.py` (đã hơn 570 dòng) không phình thêm.
- `src/stock_analysis/cli/composition.py` — sửa: `backtest_setup(analyzers=None)` (giống `analysis_setup`), `variant_spec`.
- `src/stock_analysis/cli/commands/backtest.py` — sửa: `--ablation`, `--analyzers`; in tóm tắt; trợ giúp có tiếng Anh (FR-018).

**Lát C — `volume_wyckoff` (F5.05)**

- `src/stock_analysis/config/schema.py` — sửa: `VolumeWyckoffParams`, thêm vào `BUILTIN_ANALYZER_PARAMS`.
- `src/stock_analysis/analyzers/volume_wyckoff.py` — thêm: dùng chỉ báo `volume_ratio`, `obv`, `chaikin_ad`, `mfi`, `donchian`, `adx` đã có; tái dùng `find_divergence` (truyền OBV và A/D vào chỗ RSI) và `swings`. Không gọi phương pháp khác (nguyên tắc VI).
- `src/stock_analysis/locales/vi.yaml`, `en.yaml` — sửa: mẫu câu cho mỗi mã lý do khai báo trong `REASON_CODES` (FR-012). `test_locales.py` bắt thiếu.
- `config/default.yaml`, `contracts/config.md` — sửa: thêm `{id: volume_wyckoff, enabled: false, ...}`.
- `tests/golden/test_golden.py` — sửa: hàm `_model` hiện dựng mô hình từ **mọi** `config.analyzers`, không lọc `enabled` (khác `composition.py:192`). Thêm mục tắt vào `default.yaml` mà không sửa thì dự báo golden sẽ gộp cả phương pháp tắt và đổi giá trị. Sửa: `_model(data, *, enabled_only)`; `_analyzers` dùng `False` (ghi golden cho từng phương pháp, kể cả đang tắt), `_aggregator` và `_forecast` dùng `True`.
- `tests/golden/expected.json` — sửa: tạo lại bằng `uv run python -m tests.golden.test_golden`. Thêm khóa `analyzer:volume_wyckoff`; `forecast.version` đổi vì chuỗi phiên bản gồm mọi phương pháp. **Trước khi lưu** phải so `values` của `forecast` và ba `analyzer:` cũ giữa bản cũ và bản mới bằng `differences()`, kết quả phải rỗng (vì `forecast.version` đổi nên test thường **không** tự so giá trị chỗ này); ghi kết quả so vào `implement-report.md`.
- `tests/integration/test_cli_plugins.py` — sửa: `test_plugins_list_shows_every_plugin_with_its_columns` (dòng 63–68) đòi đúng ba phương pháp và mọi mục đều `enabled`; `test_plugins_that_are_not_used_are_listed_as_off` (dòng 99–104) đòi đúng bốn id. Cập nhật theo phương pháp mới (và `enabled: false`), mỗi lát C, D, E một lần.
- `tests/unit/test_default_config.py` — thêm: test “thêm mục tắt không đổi `model_spec_version`” (xem “Cách kiểm thử”).

**Lát D — đặc trưng thống kê và `quant` (F4.06, F5.07)**

- `src/stock_analysis/indicators/stat_features.py` — thêm, đăng ký chỉ báo: `log_return`, `moments` (skew, kurt cuốn), `acf` (một độ trễ mỗi lần gọi), `hurst` (R/S, cửa sổ ≥ 100), `zscore`, `linreg` (độ dốc, R², t của độ dốc), `ewma_vol`.
- `src/stock_analysis/indicators/relative.py` — thêm, hàm thuần hai chuỗi: `align_on_common_days` (chỉ ngày chung, không điền), `relative_strength`, `rolling_beta`, `rolling_corr`.
- `src/stock_analysis/indicators/stationarity.py` — thêm: `adf_statistic` (hồi quy `numpy`, số độ trễ cố định theo tham số) và bảng giá trị tới hạn MacKinnon (1%, 5%, 10%).
- `src/stock_analysis/analyzers/quant.py`, `config/schema.py` (`QuantParams`), `locales/*.yaml`, `config/default.yaml`, `contracts/config.md` — thêm hoặc sửa như lát C. Tín hiệu theo chế độ (xem phần Dữ liệu).
- `tests/golden/expected.json` — sửa: tạo lại; thêm `analyzer:quant` và 7 khóa `indicator:*`; `forecast.version` đổi. Cùng quy trình so `values` như lát C (phải không đổi với ba phương pháp cũ).
- `tests/unit/test_default_config.py` — sửa: thêm test ghim rằng khác biệt phiên bản chỉ đến từ 7 chỉ báo mới (xem “Cách kiểm thử”).
- `CHANGELOG.md`, `docs/operations.md` — sửa **trong cùng lát D**, không để đến lát G: ghi rằng từ lát D `model_spec_version` đổi một lần có chủ đích, dự báo thật trước đó vẫn được chấm riêng, scorecard tách làm hai, spec mới chưa có dải kỳ vọng cho đến lần `sa backtest` đầu, và quy trình triển khai vào ngày nghỉ (xem “Việc chờ chủ dự án” #1).

**Lát E — `patterns` và bảng thống kê (F5.06)**

- `src/stock_analysis/analyzers/candles.py` — thêm: nhận diện engulfing, hammer, shooting star, doji, morning star, evening star, harami theo tỷ lệ thân và bóng trong tham số. Hàm thuần theo mảng, chỉ dùng nến đến `t`.
- `src/stock_analysis/analyzers/price_patterns.py` — thêm: double top và double bottom từ swing **đã xác nhận** (dùng `swings.py`), phá đường cổ (neckline) mới tính là có mô hình.
- `src/stock_analysis/analyzers/patterns.py`, `config/schema.py` (`PatternsParams`), `locales/*.yaml`, `config/default.yaml` (`enabled: false`), `contracts/config.md` — thêm hoặc sửa. Mọi mã mô hình xuất hiện tại `t` được ghi vào `metadata["events"]`, kể cả khi tín hiệu rỗng.
- `src/stock_analysis/backtest/pattern_stats.py` — thêm: với mỗi (mã mô hình, khung): số lần xuất hiện, tỷ lệ đúng hướng, lợi suất theo hướng trung bình, mức chênh so với nền (mọi ngày), khoảng tin cậy, p-value (hoán vị khối), p đã hiệu chỉnh Holm. Dưới `min_occurrences` thì ghi “chưa đủ mẫu” và không đưa vào `m`.
- `tests/golden/test_golden.py`, `tests/golden/expected.json`, `tests/integration/test_cli_plugins.py` — sửa như lát C: thêm khóa `analyzer:patterns`, cập nhật danh sách phương pháp.
- `docs/plugins.md` — sửa: quy ước `metadata["events"]` (danh sách mã sự kiện của phương pháp) để thống kê mô hình dùng được cho plugin khác.

**Lát F — độ nhạy tham số (F7.08)**

- `src/stock_analysis/config/schema.py`, `config/default.yaml`, `contracts/config.md` — sửa: mục `sensitivity` (`oos_windows`, `max_is_oos_gap`, `stable_band`, `min_stable_share`, `max_param_ratio`).
- `src/stock_analysis/backtest/sensitivity.py` — thêm: đọc và kiểm tra lưới (từ chối `k` và mọi khóa `labels.*`, khóa không thuộc `Params` của phương pháp, giá trị trùng); chạy từng điểm bằng `run_signals` cho đúng phương pháp bị đổi, gộp với tín hiệu đã ghi của các phương pháp khác; tính chỉ số trong mẫu và ngoài mẫu; đo độ ổn định; sinh cảnh báo.
- `src/stock_analysis/reporting/sensitivity_report.py`, `reporting/templates/sensitivity_report.md.j2`, `reporting/figures.py` — thêm hoặc sửa: bảng và heatmap theo tham số, cảnh báo, số biến thể.
- `src/stock_analysis/pipeline/backtest_extras.py`, `pipeline/backtest.py`, `core/ports.py` — sửa: nhánh lưới của `run_backtest`.
- `src/stock_analysis/cli/commands/sensitivity.py`, `cli/app.py` — thêm: `sa sensitivity --experiment ID --grid FILE [--metric] [--json]`, trợ giúp có tiếng Anh.
- `config/sensitivity.example.yaml` — thêm: lưới mẫu cho `trend` (`fast`, `slow`).

**Lát G — gắn thí nghiệm với cấu trúc, tài liệu (FR-030)**

- `src/stock_analysis/adapters/storage/sqlite/migrations/0010_experiment_spec.sql` — thêm: cột `experiments.registered_spec` (cho phép rỗng) và trigger không cho sửa sau khi đăng ký.
- `src/stock_analysis/core/models.py` — sửa: `Experiment.registered_spec`.
- `src/stock_analysis/pipeline/experiments.py` — sửa: `register_experiment(..., spec_version)`; hàm `require_same_structure` dùng ở `run_backtest` (cùng kiểu với kiểm ngưỡng): thí nghiệm có `registered_spec` mà cấu trúc đang dùng khác thì từ chối, nêu cả hai mã. Thí nghiệm cũ (cột rỗng) không bị kiểm.
- `src/stock_analysis/cli/commands/experiment.py` — sửa: `sa experiment new --analyzers a,b,c` (đăng ký cấu trúc ứng viên mà không phải sửa cấu hình); `sa experiment show` in `registered_spec` và số biến thể.
- `specs/002-daily-evaluation-dashboard/contracts/analysis-methods.md` — thêm: quy tắc tín hiệu và mặc định của ba phương pháp, định nghĩa đặc trưng, ADF, mã lý do.
- `specs/002-daily-evaluation-dashboard/contracts/validation.md` — thêm: khung JSON và báo cáo của `--ablation` và `sa sensitivity`, mã thoát, quy tắc kiểm định.
- `specs/002-daily-evaluation-dashboard/data-model.md`, `quickstart.md`, `CHANGELOG.md` — sửa (phần về `model_spec_version` của lát D đã viết ở lát D; không ghi trùng).
- `docs/operations.md` — sửa: mục “Đánh giá phương pháp” (đăng ký thí nghiệm, chạy ablation, đọc báo cáo, bật phương pháp sau khi `accepted`). Mục về triển khai lát D đã có từ lát D.

## Dữ liệu／giao diện thay đổi

**Cấu hình mới** (đều có mặc định). Thêm các mục này **không đổi `model_spec_version`**: `significance` và `sensitivity` nằm ngoài phần được băm; ba mục `analyzers` có `enabled: false` bị `model_spec_version` bỏ qua. Có test kiểm (xem “Cách kiểm thử”). Điều này **không** có nghĩa là `model_spec_version` bất biến qua cả đợt: lát D đổi nó vì đăng ký chỉ báo (xem phần kế tiếp):

```yaml
significance: {alpha: 0.05, correction: holm, min_occurrences: 30, permutations: 2000}
sensitivity:  {oos_windows: 2, max_is_oos_gap: 0.05, stable_band: 0.01, min_stable_share: 0.25, max_param_ratio: 0.01}
analyzers:    # thêm ba mục, mọi mục `enabled: false`, weight: 1.0
  - {id: volume_wyckoff, ...}
  - {id: quant, ...}
  - {id: patterns, ...}
```

Số trong `sensitivity` là giá trị khởi điểm, **chưa hiệu chỉnh**; chủ dự án đổi trước khi đăng ký thí nghiệm. Chúng vào `LATE_KEYS` nên được chụp khi đăng ký và không đổi được sau khi thấy kết quả.

**Lát D đổi `model_spec_version` (chủ đích, một lần)**

| Việc | Đổi `model_spec_version` của cấu hình mặc định? | Lý do |
|---|---|---|
| Thêm mục `significance`, `sensitivity` | Không | Không nằm trong dữ liệu được băm |
| Thêm mục `analyzers` có `enabled: false` (lát C, E, và `quant` ở D) | Không | Chỉ phương pháp đang bật được băm (`version.py:78-80`) và được đưa vào `components` (`composition.py:467-473`) |
| Đăng ký 7 chỉ báo mới (`log_return`, `moments`, `acf`, `hurst`, `zscore`, `linreg`, `ewma_vol`) ở lát D | **Có** | `component_versions` đưa mọi chỉ báo đã đăng ký vào `components`; `components` được băm |
| Bật một phương pháp mới (chủ dự án làm sau khi thí nghiệm `accepted`) | Có | Cấu trúc dự báo đổi (tiêu chí 5) |

Cách xử lý đã chọn là **(a)**: chấp nhận đổi một lần tại lát D. Dự báo thật tạo trước lát D giữ mã cũ và vẫn được chấm (kết quả đã ghi không sửa được, scorecard theo từng `model_spec_version` đã có sẵn ở `pipeline/scorecard.py:101-106`). Không cần migration và không cần sửa mã chấm điểm. Điều phải làm là tài liệu và test (xem “Cách kiểm thử”), vì **không** có test nào đang ghim mã thật của cấu hình mặc định: các test dùng chuỗi giả (`spec00000001`, `def456def456`…) hoặc so sánh tương đối.

**Migration `0010`** (phiên bản schema 9 thành 10): thêm cột `experiments.registered_spec TEXT`. Mọi dòng cũ giữ nguyên, cột rỗng. Số `9` của phiên bản schema nằm rải rác trong test (`test_migrator.py`, `test_cli_config_db.py`); tìm bằng `rg "\b9\b"` như đã làm ở các đợt trước.

**Bảng tín hiệu `signals.parquet`** (chỉ có khi `--ablation` hoặc `sa sensitivity`): `symbol`, `horizon`, `as_of_date`, `analyzer_id`, `direction`, `strength`, `confidence`, `p_up`, `p_side`, `p_down`, `tags` (các mã `events`, ngăn bằng dấu phẩy), `fwd_return`. `forecasts.parquet` không đổi cột.

**`metrics.json` thêm khóa** (ngoài `_HASHED_KEYS`, nên `result_hash` cũ không đổi):

- `variant_specs`: danh sách `model_spec_version` đã đo (lần chạy thường chỉ có mã của chính nó).
- `ablation`, theo khung: `full`; `solo[id]` (chỉ số, `n_effective`, `p`, `p_adj`, `significant`); `drop[id]` (Δ của Brier, độ chính xác cân bằng, đúng hướng; mỗi Δ có `value`, `ci`; riêng độ chính xác cân bằng có thêm `p`, `p_adj`); `negative`, `clearly_negative`; `correlation`; `m`; `alpha`.
- `pattern_stats`, theo khung và mã mô hình (chỉ khi có `patterns`).
- `sensitivity`: lưới, chỉ số trong và ngoài mẫu từng điểm, `stable_share`, `warnings`.

**Quy tắc kiểm định** (một chỗ, để báo cáo và test cùng dựa vào)

- Mẫu: ngày chung của 5 mã. Khối dài `block_multiple × số phiên của khung` (mặc định 4 lần), không ngắn hơn khung nên nhãn chồng lấn không bị tách rời.
- **Ablation** (Δ so với bỏ một phương pháp): Δ dương nghĩa là phương pháp có ích (Brier tính ngược dấu cho nhất quán). `p` là tỷ lệ mẫu bootstrap có Δ ≤ 0, tính là `(1 + đếm) / (B + 1)`.
- **Riêng lẻ** (solo): `p` từ kiểm định hoán vị khối cho độ chính xác cân bằng của phương pháp đứng một mình.
- **Mô hình nến**: Δ = lợi suất theo hướng tại ngày có mô hình trừ lợi suất theo hướng trung bình của mọi ngày; `p` từ hoán vị khối.
- **Holm** trên mọi `p` của cùng một lần chạy; có ý nghĩa khi `p_adj < alpha`. `m` và `n_variants_total` đều in trong báo cáo.
- “Đóng góp âm” (ứng viên loại) khi Δ độ chính xác cân bằng < 0; thêm nhãn “âm rõ” khi cả khoảng tin cậy < 0. Chỉ là đề xuất, **không tự tắt** phương pháp nào.
- Phương pháp mô hình nến chỉ được báo cáo là “đủ bằng chứng để cân nhắc bật” khi có ít nhất một mã mô hình qua Holm; ngược lại báo cáo ghi “chưa đủ bằng chứng” và cấu hình mặc định giữ tắt (tiêu chí 3).

**Tín hiệu của ba phương pháp** (số cụ thể và mã lý do nằm ở `contracts/analysis-methods.md`)

| Phương pháp | Ý chính |
|---|---|
| `volume_wyckoff` | Khối lượng gấp ≥ 2 lần trung bình 20 phiên cộng với phá vỡ Donchian thì cùng hướng, độ tin cậy cao. Phá vỡ không có khối lượng thì không có ý kiến, `metadata.weak_breakout = true`. Phân kỳ OBV hoặc A/D với giá. Giá đi ngang (ADX thấp, biên độ hẹp) cùng OBV và A/D tăng thì nghiêng tích lũy, giảm thì nghiêng phân phối. MFI quá mua hoặc quá bán chỉ giảm độ tin cậy khi ngược hướng |
| `quant` | Chế độ theo Hurst và ADF: xu hướng (Hurst > 0,55) theo dấu độ dốc hồi quy với độ mạnh theo R²; hồi quy về trung bình (Hurst < 0,45 và chuỗi dừng) thì z ≤ −2 là tăng, z ≥ 2 là giảm; còn lại không có ý kiến. Biến động EWMA cao hơn mức thường lệ thì giảm độ tin cậy. RS so với VNINDEX chỉ làm chứng cứ phụ |
| `patterns` | Mô hình nến chỉ có nghĩa khi hợp với xu hướng ngữ cảnh (hammer sau xu hướng giảm, shooting star sau xu hướng tăng…). Double top hoặc bottom tính khi đã phá đường cổ. Độ mạnh và độ tin cậy là hằng số trong tham số, vì mục đích chính là đo xem mô hình có giá trị không |

**CLI mới hoặc đổi**: `sa backtest --ablation [--analyzers a,b]`; `sa sensitivity --experiment ID --grid FILE`; `sa experiment new --analyzers a,b`. Mã thoát theo `contracts/cli.md` (cấu hình hoặc yêu cầu sai là 2). Chi tiết ở `contracts/validation.md`.

## Cách kiểm thử

Test viết trước mã (constitution II), theo thứ tự lát; mỗi lát có task “xác nhận thất bại” trong `tasks.md`. Không test nào gọi mạng hay dùng giờ hệ thống, trừ test hiệu năng đo thời gian chạy như `test_evaluate_performance.py` đang làm. Giá trị tham chiếu của đặc trưng và kiểm định đến từ phép tính tay hoặc `numpy.corrcoef`, không chép từ đầu ra của chính code (constitution III).

**Ánh xạ tiêu chí chấp nhận của US5**

| Tiêu chí | Cách kiểm |
|---|---|
| 1. Bỏ từng phương pháp: mức đổi, khoảng tin cậy, chỉ ra cái đóng góp âm | `tests/unit/test_ablation.py`: ví dụ 2 phương pháp × vài ngày tính tay (Δ từng chỉ số, dấu của Brier); `test_recombine_matches_engine`: gộp đủ bộ phương pháp trùng từng cột của dự báo engine (sai số ≤ 1e-12); phương pháp luôn nói ngược nhãn có `negative` và `clearly_negative`. `tests/integration/test_backtest_ablation.py`: `sa backtest --ablation` trên dữ liệu mẫu, `ablation.md` có bảng Δ, khoảng tin cậy, khối cảnh báo, tuyên bố miễn trừ; `result_hash` của lần chạy không `--ablation` giống bản cũ |
| 2. Ngẫu nhiên không có ý nghĩa; tín hiệu cài sẵn phân biệt được | `tests/unit/test_significance.py`: mô phỏng nhiều lần với seed cố định. Dự đoán ngẫu nhiên: tỷ lệ dương tính giả quanh `alpha` (nằm trong khoảng cho phép), cả với nhãn chồng lấn. Dự đoán có tín hiệu: phát hiện ở tỷ lệ cao. Holm tính tay. Cùng seed cho cùng p. `tests/integration/test_ablation_controls.py`: hai test double (ngẫu nhiên, tín hiệu cài sẵn) chạy qua engine thật: báo cáo đánh dấu cái thứ hai có ý nghĩa, cái thứ nhất thì không |
| 3. Mô hình nến chưa chứng minh thì cấu hình mặc định tắt | `tests/unit/test_default_config.py`: ba phương pháp mới có `enabled: false`; so cấu hình mặc định **có** và **không có** ba mục này, với **cùng một registry**, thì `component_versions` và `model_spec_version` bằng nhau (chỉ so như vậy mới đúng, vì so với bản trước lát D sẽ lẫn tác động của 7 chỉ báo); `tests/unit/test_pattern_stats.py`: mô hình xuất hiện ngẫu nhiên không qua Holm, báo cáo ghi “chưa đủ bằng chứng”; dưới `min_occurrences` thì “chưa đủ mẫu” và không tính vào `m` |
| 4. Lưới: đếm đủ, không dùng cửa sổ khóa, cảnh báo overfitting | `tests/unit/test_sensitivity.py`: lưới 3×2 cho 6 điểm, `variant_specs` có đủ 6; chuỗi có đỉnh nhọn đơn lẻ và chuỗi phẳng cho `stable_share` và cảnh báo đúng; điểm tốt trong mẫu mà kém ngoài mẫu thì có cảnh báo “trong mẫu hơn hẳn ngoài mẫu”. `tests/integration/test_cli_sensitivity.py`: `holdout_usage` không đổi, mọi cửa sổ dùng đều không khóa, `n_variants` của thí nghiệm tăng đúng bằng số điểm lưới có cấu trúc chưa từng đo (điểm trùng cấu hình hiện tại hoặc điểm đã đo trước đó không đếm đôi) |
| 5. Đổi model spec: dự báo cũ vẫn được chấm, thống kê không gộp | `tests/integration/test_spec_change_scoring.py`: lưu và chấm dự báo dưới spec A, bật `volume_wyckoff` (spec B), chạy tiếp; kết quả của A vẫn được chấm; scorecard của A và B tách riêng (`scoring_rows(model_spec_version=…)`); `n_variants` tăng. Thêm hai ca cho lát D: (i) spec đổi chỉ vì đăng ký chỉ báo (không bật phương pháp nào) cũng cho scorecard tách riêng, spec mới chưa có dải kỳ vọng và scorecard vẫn tạo được; (ii) `SessionState.facts(phiên, spec_mới)` cho phiên đã có dự báo dưới spec cũ thì coi là chưa xong, và `decide` trước hạn trả `run`: ghim hành vi mà quy trình “triển khai vào ngày nghỉ” dựa vào |
| 6. Đưa `k` vào lưới thì bị từ chối | `test_sensitivity.py`: `labels.k` và `k` đều bị từ chối trước khi chạy gì, thông báo nêu lý do (đổi `k` là đổi định nghĩa nhãn); CLI thoát mã 2 và không ghi gì vào kho |

**Kiểm thêm theo constitution III**

- **Chỉ báo mới** (`tests/unit/test_stat_features.py`, `test_stationarity.py`, `test_relative.py`): giá trị tham chiếu tính tay trên chuỗi nhỏ; chưa đủ phiên thì không trả giá trị; chuỗi tổng hợp có tính chất biết trước (bước ngẫu nhiên cho Hurst quanh 0,5, chuỗi xu hướng trên 0,5, chuỗi hồi quy về trung bình dưới 0,5, trong dung sai); ADF phân biệt được bước ngẫu nhiên với AR(1) dừng. Bộ test nhìn trước tương lai của chỉ báo (`tests/lookahead/test_indicators.py`) tự áp dụng cho chỉ báo đã đăng ký; hàm hai chuỗi có test cắt riêng.
- **Phương pháp mới** (`test_volume_wyckoff.py`, `test_quant_analyzer.py`, `test_patterns_analyzer.py`, `test_candles.py`, `test_price_patterns.py`): kịch bản dựng sẵn cho từng thành phần; mỗi mô hình nến một test trên nến tính tay; double top chỉ tính sau khi phá đường cổ. Bộ test chung `tests/lookahead/test_analyzers.py` tự áp dụng (cắt dữ liệu, đổi dữ liệu sau `t`, sự kiện sau `t`, hai lần chạy, đúng schema, `min_sessions` ≤ 250, không mạng). Mỗi mã lý do có mẫu câu ở hai ngôn ngữ (`test_locales.py`). Golden test trên dữ liệu mẫu cho ba phương pháp (`tests/golden/`), tạo bản lưu bằng lệnh có sẵn sau khi tự kiểm số liệu.
- **Không đổi hành vi cũ**: với ba phương pháp mới đang tắt, mọi test hiện có xanh (sau khi cập nhật các test nêu ở mục kế tiếp); dự báo (nhãn, xác suất) trên dữ liệu mẫu không đổi; golden của `trend`, `momentum`, `volatility_breakout` không đổi. **Không** khẳng định `model_spec_version` bất biến qua lát D: mã này đổi một lần ở lát D (chỗ #10).
- **Mã model spec qua lát D** (`tests/unit/test_default_config.py`):
  - *Mục tắt không đổi mã*: cấu hình mặc định có và không có ba mục `analyzers` tắt, cùng registry, cho cùng `model_spec_version`. Chạy từ lát C; bật một trong ba thì mã phải khác.
  - *Chỉ 7 chỉ báo làm đổi mã* (lát D, nếu chọn cách (a)): lấy `component_versions` của cấu hình mặc định, rồi tính lại với bản sao registry đã bỏ đúng 7 chỉ báo (dùng `monkeypatch`, theo cách `tests/helpers/plugins.py` hoàn lại registry). Phần chênh nhau của hai danh sách phải đúng bằng 7 mục `id@version` đó, `model_spec_version` hai bên phải khác nhau. Cộng với test trên, test này ghim rằng khác biệt phiên bản chỉ đến từ các chỉ báo mới, không phải từ phương pháp, cấu hình hay hàm nhãn.
- **Test hiện có phải cập nhật khi từng lát vào** (đã rà bằng `rg model_spec_version tests` và đọc `tests/golden`):

| Test | Cập nhật | Lát |
|---|---|---|
| `tests/golden/expected.json`, `tests/golden/test_golden.py` | Golden dựng `IndicatorEngine` cho **mọi** chỉ báo đã đăng ký (`_indicators`) và mọi phương pháp trong cấu hình (`_model`), và `test_every_component_is_recorded` đòi tập khóa trùng hẳn. Mỗi lát thêm khóa mới (`analyzer:*`; ở lát D thêm 7 `indicator:*`) và `forecast.version` đổi vì chuỗi phiên bản gồm mọi thành phần. Lọc `enabled` trong `_model`, tạo lại bản lưu, và **so tay `values` của `forecast` và ba `analyzer:` cũ trước khi lưu** (không đổi) | C, D, E |
| `tests/integration/test_cli_plugins.py` (dòng 49–68, 93–104) | Danh sách phương pháp và cờ `enabled` | C, D, E |
| `tests/integration/test_plugin_extension.py` (dòng 40–42) | Nối thêm `dummy` vào `default["analyzers"]` nên vẫn đúng; chỉ cần xác nhận xanh | C |
| `tests/lookahead/test_indicators.py`, `tests/lookahead/test_analyzers.py` | Lấy danh sách từ registry nên tự áp dụng cho thành phần mới; không sửa, nhưng thành phần mới phải qua | C, D, E |
| `tests/contract/test_repository_*.py`, `tests/helpers/*` (`report_world.py`, `scorecard_rows.py`, `backtest_report_data.py`), `test_health.py`, `test_scorecard_*.py` | **Không đổi.** Chỉ dùng mã giả (`spec00000001`, `spec-a`, `def456def456`, `OLD`/`NEW`…), không ghim mã thật của cấu hình mặc định | — |
| `tests/integration/test_cli_config_db.py` (dòng 97, 118), `test_rerun.py:137`, `tests/unit/test_analyze_usecase.py` (dòng 199, 209) | **Không đổi.** Chỉ kiểm độ dài 12 ký tự, có trong đầu ra, hoặc so sánh tương đối giữa hai mã | — |
- **Cô lập lỗi**: một phương pháp mới ném lỗi thì các phương pháp khác vẫn ra tín hiệu và `analyzer_errors` ghi đúng (đã có cơ chế, thêm một ca cho phương pháp mới); ablation bỏ qua phương pháp lỗi và nêu lý do.
- **Lưu trữ** (`tests/contract/test_migrator_0010.py`): nâng từ phiên bản 9 có thí nghiệm, mọi dòng còn nguyên, `registered_spec` rỗng; trigger chặn sửa cột này; `exploration` còn nguyên. `test_experiment_variants.py`: `count_variants` lấy hợp `variant_specs`, cùng một biến thể đo hai lần không đếm đôi.
- **Thí nghiệm** (`tests/unit/test_experiments.py` mở rộng): `significance.alpha` đổi sau khi đăng ký thì bị từ chối; thí nghiệm đăng ký trước đợt này (không có khóa mới) không bị từ chối oan; `ablation` và `sa sensitivity` từ chối `exploration`; cấu trúc khác `registered_spec` bị từ chối và nêu cả hai mã.
- **Kiến trúc** (`test_architecture.py`): `backtest/significance.py`, `ablation.py`, `sensitivity.py`, `pattern_stats.py` không import adapter, `reporting/` hay `pipeline/`; phương pháp mới không import phương pháp khác (chỉ module trợ giúp như `swings`, `divergence`, `levels`).
- **Cấu hình** (`test_config_schema.py`): mặc định, từ chối `alpha` ngoài `(0, 1)`, `correction` lạ, số âm; file cấu hình cũ không có mục mới vẫn hợp lệ.
- **Trợ giúp tiếng Anh** (`test_cli_help.py`): `--ablation`, `--analyzers`, `sa sensitivity`, `sa experiment new --analyzers` thiếu phần “EN:” thì thất bại. **Tuyên bố miễn trừ**: `ablation.md` và `sensitivity.md` thiếu thì thất bại.
- **Tái lập**: chạy `--ablation` hai lần với cùng dữ liệu, cấu hình và seed cho cùng `metrics.ablation`.
- **Hiệu năng**: đo `--ablation` và `sa sensitivity` (lưới 6 điểm) trên dữ liệu mẫu 5 mã và ghi thời gian vào `implement-report.md`. Với ba phương pháp mới **bật**, một lần chạy hằng ngày cho 5 mã vẫn dưới 5 phút (SC-008), theo cách `test_evaluate_performance.py` đang đo; khi tắt thì không có chi phí thêm.
- **Chất lượng mã**: `ruff`, `mypy` (strict cho `analyzers`, `indicators`, `backtest`, `aggregators`) và test của lát sau mỗi lát; `uv run python scripts/check.py` do chủ dự án chạy.

**Nghiệm thu thủ công** (ghi vào `implement-report.md`, không tick thay chủ dự án; cần dữ liệu CafeF thật đã nạp): (a) `sa experiment new --analyzers trend,momentum,volatility_breakout,volume_wyckoff,quant,patterns` với giả thuyết và tiêu chí viết trước; (b) `sa backtest --experiment <id> --ablation`, đọc `ablation.md`, kiểm tra từng con số có hợp lý (ví dụ phương pháp cho kết quả tệ hơn bỏ nó đi có được gắn “đóng góp âm” không); (c) `sa sensitivity` cho `trend`; (d) `sa experiment close` với quyết định; (e) chỉ khi `accepted` mới bật phương pháp trong `config/local.yaml`, và xác nhận dự báo thật của spec cũ vẫn được chấm.

## Rủi ro

| Rủi ro | Mức | Cách giảm |
|---|---|---|
| **Thử nhiều, tìm được kết quả đẹp do may.** Ba phương pháp mới và nhiều mã mô hình nến làm số kiểm định tăng mạnh | Cao | Holm trên mọi `p` của lần chạy; `variant_specs` đếm cả biến thể bỏ-từng-cái và điểm lưới; báo cáo in `m` và `n_variants_total`; `alpha` bị khóa khi đăng ký. “Không phương pháp nào có ích” là kết luận hợp lệ (constitution V) |
| Ablation trên 5 mã tương quan cao cho khoảng tin cậy quá rộng, mọi phương pháp đều “chưa kết luận được” | Cao | Đây là kết quả đúng chứ không phải lỗi; báo cáo nêu `n_effective` và cảnh báo “5 mã không độc lập”. Không nới `alpha` để có kết quả |
| Dùng nhầm cửa sổ khóa để chỉnh tham số | Cao | Vùng dữ liệu lấy từ thí nghiệm (không khóa); các lệnh mới không có `--open-holdout`; test đếm `holdout_usage` trước và sau |
| Phương pháp mới vô tình nhìn trước tương lai (Hurst, ADF, z-score, double top dùng swing chưa xác nhận) | Cao | Bộ test cắt và nhiễu của F5.01 tự áp dụng; chỉ báo tính cuốn và chỉ dùng dữ liệu đến dòng hiện tại; swing chỉ dùng khi đã xác nhận; `fwd_return` chỉ dùng để chấm điểm, không bao giờ là đầu vào của phương pháp |
| Gộp lại tín hiệu cho từng biến thể chậm (khoảng 20 nghìn ngày-khung × hơn 10 biến thể, mỗi lần gọi bộ tổng hợp thật) | Trung bình | Dựng `Signal` một lần rồi dùng lại; đo ở lát B và ghi vào báo cáo. Nếu quá chậm thì tối ưu sau khi có số đo, giữ test “gộp đủ bộ trùng engine” làm hàng rào |
| ADF tự cài sai hoặc kém chính xác so với `statsmodels` | Trung bình | Chỉ dùng để phân loại chế độ (vượt hay không vượt giá trị tới hạn 5%), không dùng p-value; test với giá trị tính tay và chuỗi có tính chất biết trước; ghi giới hạn vào `analysis-methods.md` |
| Tín hiệu `quant` nhạy với cửa sổ Hurst (R/S nổi tiếng thiên lệch ở cửa sổ ngắn) | Trung bình | Cửa sổ mặc định ≥ 100 theo F4.06; vì có `sa sensitivity` nên độ nhạy của chính tham số này đo được |
| Đặt ngưỡng ba phương pháp sau khi đã xem kết quả (chỉnh cho đẹp) | Cao | `registered_spec` đóng băng cấu trúc khi đăng ký; đổi ngưỡng là đổi `model_spec_version`, bị từ chối chạy tiếp dưới cùng thí nghiệm |
| Bắt `registered_spec` làm vỡ quy trình của thí nghiệm đang mở | Thấp | Chỉ áp cho thí nghiệm đăng ký **sau** migration `0010`; thí nghiệm cũ có cột rỗng nên không bị kiểm |
| **Lát D tách dự báo thật hằng ngày sang một model spec mới** dù cấu trúc dự báo không đổi: thống kê của spec mới bắt đầu từ 0, chưa có dải kỳ vọng, và `sa run auto` có thể tạo bộ dự báo thứ hai cho cùng phiên hoặc ghi “Bị lỡ” oan nếu triển khai giữa phiên | Trung bình | Chấp nhận có chủ đích (cách (a), Complexity Tracking). Lát D làm cuối và là commit riêng; chủ dự án xác nhận khi nhập. Triển khai vào ngày nghỉ rồi chạy `sa run auto` một lần; chạy `sa backtest` dưới spec mới để có dải kỳ vọng. Ghi trong `CHANGELOG.md` và `docs/operations.md`. Có test ghim hành vi `auto` khi spec đổi và test scorecard tách hai spec |
| Golden test che mất thay đổi của dự báo: `forecast.version` đổi nên `test_outputs_change_only_together_with_the_version` không so giá trị | Trung bình | Quy trình bắt buộc: so `values` cũ và mới bằng `differences()` trước khi tạo lại `expected.json`, kết quả rỗng, ghi vào `implement-report.md`; `_model` lọc `enabled` để phương pháp tắt không lọt vào dự báo golden |
| Test cũ giả định đúng ba phương pháp hoặc đúng 9 phiên bản schema | Thấp | Tìm bằng `rg` ở đầu từng lát (kết quả khảo sát cho thấy `test_registry.py` dùng `Registry` riêng nên không ảnh hưởng); sửa test theo đúng ý nghĩa, không nới lỏng |
| Đổi `thresholds_snapshot` làm mọi thí nghiệm đã đăng ký bị báo “ngưỡng đã đổi” | Trung bình | `LATE_KEYS` bị bỏ qua nếu vắng trong bản cũ; test dựng thí nghiệm với snapshot cũ; bài học từ `quality.gate` ở đợt US4 |
| Kết quả đo sau này khiến cả ba phương pháp bị bỏ, đợt này “không có gì để bật” | Trung bình | Chấp nhận được: SC-003 yêu cầu có ít nhất 4 nguyên lý **hoạt động** kèm đánh giá, không yêu cầu bật; spec nói rõ không có lợi thế vẫn là kết luận hợp lệ |
| `scripts/check.py` quá dài (27 phút) nên lỗi hồi quy chỉ lộ muộn | Trung bình | Chạy test liên quan sau từng lát (`-n auto`), chạy lại các file integration chậm (`test_cli_run.py`, `test_rerun.py`, `test_report_step.py`, `test_cli_run_loop.py`) sau lát B và lát G vì các lát này đụng `pipeline/backtest.py`, `composition.py`, cấu hình |

## Kiểm tra constitution và ngoại lệ

| Nguyên tắc | Đánh giá |
|---|---|
| I. Đúng thời điểm | Chỉ báo mới tính cuốn; swing chỉ dùng khi đã xác nhận; phương pháp chỉ đọc `AnalysisContext` (dữ liệu ≤ `as_of`). Lợi suất tương lai chỉ dùng chấm điểm. Đợt này không học trọng số nên không dùng nhãn tại mốc học (đó là US6) |
| II. Test trước | Mỗi lát bắt đầu bằng test và task “xác nhận thất bại” trong `tasks.md` |
| III. Kiểm theo loại thành phần | Chỉ báo, phương pháp, hàm kiểm định, chỉ số: xem phần kiểm thử. Có golden test cho ba phương pháp; test cắt tự áp dụng; `tests/lookahead` không cần sửa |
| IV. Chất lượng mã | Mọi ngưỡng, cửa sổ và số lần lấy mẫu nằm trong cấu hình; chuỗi hiển thị của báo cáo nằm trong template; mọi lớp công khai có docstring |
| V. Bằng chứng trung thực | `alpha` và cấu trúc bị khóa khi đăng ký; mọi biến thể được đếm; kết quả ghi bằng `BacktestRun` bất biến; không tự tắt phương pháp nào; “không có lợi thế” vẫn được báo cáo |
| VI. Lõi độc lập | Phương pháp mới là plugin, thêm bằng một module cộng một đoạn cấu hình; không gọi nhau; module trợ giúp là hàm thuần. Hàm kiểm định và ablation không import adapter |
| Phụ thuộc | Không thêm thư viện; `uv.lock` không đổi |

**Complexity Tracking** (ngoại lệ cần chủ dự án duyệt)

| Phức tạp thêm hoặc lệch | Vì sao cần | Phương án đơn giản hơn đã cân nhắc |
|---|---|---|
| **Lệch `features.md` F5.07**: tự cài ADF bằng `numpy` (không có p-value), EWMA thay cho GARCH, bỏ mùa vụ | Không có `statsmodels` và `arch` trong `uv.lock`; thêm cần thao tác `uv lock` ngoài tầm của step này, và kéo thêm hai thư viện nặng lên máy chủ 4 GB | Thêm hai thư viện: đúng `features.md` hơn nhưng chặn cả lát D. `features.md` vẫn cho phép “GARCH không hội tụ thì dùng EWMA”, nên đợt này chọn đường đó |
| Engine ghi tín hiệu rồi gộp lại bằng bộ tổng hợp thật (dựng lại `Signal` từ bảng) | Ablation và lưới cần nhiều biến thể mà không chạy lại phương pháp (F7.05 bước 4); phải dùng đúng bộ tổng hợp đang cấu hình | Viết bản vector hóa riêng của `weighted_vote`: nhanh hơn nhưng là bản tính thứ hai phải giữ khớp, và không dùng được với bộ tổng hợp plugin khác |
| Cột `experiments.registered_spec` (migration `0010`) | FR-030 đòi mỗi thay đổi cấu trúc gắn với thí nghiệm đăng ký trước; hiện chỉ có ngưỡng được khóa, cấu trúc thì chưa | Chỉ từ chối `exploration` ở các lệnh mới (đã có) mà không khóa cấu trúc: yếu hơn, ngưỡng của phương pháp mới có thể bị chỉnh sau khi xem kết quả. Lát G tách riêng nên chủ dự án có thể bỏ riêng phần này |
| `metrics.variant_specs` (đếm biến thể nằm trong một lần chạy) | FR-030 “lưới được đếm đủ số điểm”; điểm lưới và biến thể bỏ-từng-cái không phải là `BacktestRun` riêng | Lưu mỗi điểm thành một `BacktestRun`: ghi hàng chục dòng với báo cáo trống, làm nhiễu sổ thí nghiệm |
| **Lát D đổi `model_spec_version` một lần** (đăng ký 7 chỉ báo vào registry toàn cục làm đổi `components`, dù ba phương pháp mới đều tắt). Dự báo thật trước lát D giữ mã cũ, vẫn được chấm riêng (tiêu chí 5), scorecard tách làm hai; spec mới chưa có dải kỳ vọng đến khi có `sa backtest` dưới spec mới | Chỉ báo thống kê (F4.06) cần là chỉ báo đã đăng ký để được `IndicatorEngine` tính cuốn và được bộ test nhìn trước tương lai (`tests/lookahead/test_indicators.py`) tự áp dụng. Spec FR-025 đòi tất cả phương pháp mới đạt kiểm tra này | **(b)** Không đăng ký 7 chỉ báo vào registry toàn cục (gọi như hàm thuần trong `quant`): `model_spec_version` không đổi ở lát D. Không chọn vì: mất bộ test nhìn trước tương lai tự áp dụng (phải viết test cắt riêng cho từng hàm, dễ sót khi thêm hàm mới); `quant` không dùng được `IndicatorEngine` (`indicators/engine.py:35` tạo chỉ báo qua registry) nên mất cả bộ nhớ đệm; chỉ trì hoãn việc tách, vì lúc chủ dự án bật `quant` thì `model_spec_version` vẫn đổi (tiêu chí 5). Đổi ý sang (b) thì sửa lát D, không ảnh hưởng lát khác |
| Hai file báo cáo mới (`ablation.md`, `sensitivity.md`) thay vì thêm mục vào `report.md` | Không đánh lại số mục của báo cáo backtest đang có golden và test hợp đồng | Thêm mục có điều kiện vào `report.md`: ít file hơn nhưng đổi cấu trúc báo cáo cũ |

---

## Phụ lục: các đợt đã xong hoặc đang chờ

- **US1** (chấm điểm hằng ngày): xong. Quy tắc ở [data-model.md](data-model.md) và [contracts/evaluation.md](contracts/evaluation.md).
- **US2** (chạy trên máy chủ): mã và test xong; còn nghiệm thu trên máy chủ thật và đích sao lưu (chủ dự án).
- **US3 lát A–E**: xong. **Lát F–G chờ thư viện** (`fastapi`, `uvicorn`). Một lệch nhỏ cần sửa nếu mở lại: hình biểu đồ nằm ở `reports/daily/<ngày>/<lang>/figures/`, không phải `reports/daily/<ngày>/figures/`.
- **US4**: lát A–E1 và tài liệu xong (cổng chất lượng, nguồn dự phòng, đối chiếu, sự kiện từ nguồn ngoài, hạ tầng HTTP). **Lát E2 (adapter cụ thể) chờ chủ dự án chọn nguồn**; khi đó `GET /api/data-status` của US3 lát F đọc `reconciliation_results`.
- **US6**: chưa lập plan; cần kết quả đánh giá từng phương pháp của đợt này (FR-031 học trọng số dựa trên đóng góp của từng phương pháp).
