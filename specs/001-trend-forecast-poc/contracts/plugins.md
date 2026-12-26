# Hợp đồng mở rộng (plugin)

Chữ ký dưới đây là đặc tả giao diện, không phải code hoàn chỉnh. Kiểu `Signal`, `Forecast`, `CorporateAction` ở [features.md](../../../docs/features.md) mục F0.07.

## Cách thêm một plugin

1. Viết một module và đăng ký bằng `id`.
2. Đặt module trong `plugins/`, hoặc khai báo entry point `stock_analysis.<loại>`.
3. Thêm một đoạn trong cấu hình.

Không sửa file nào trong `src/stock_analysis/core/`. Trùng `id` là lỗi khi khởi động. Plugin đang tắt không được khởi tạo.

Mỗi plugin có `version`. **Đầu ra đổi thì phải tăng `version`**; golden test sẽ thất bại nếu quên.

## Nguồn dữ liệu

```python
class MarketDataSource(Protocol):
    id: str
    def fetch(self, session: date) -> FetchResult: ...        # đưa file mới vào kho thô, hoặc báo chưa có
    def add_file(self, path: Path, *, store: bool = True) -> RawFile: ...  # file nạp tay; store=False chỉ kiểm tra
    def read_bars(self, files: RawFileSet, symbols: Sequence[str]) -> BarBatch: ...
    def read_adjusted_bars(self, files: RawFileSet, symbols: Sequence[str]) -> BarBatch: ...
    def read_index_bars(self, files: RawFileSet, codes: Sequence[str]) -> BarBatch: ...

class CorporateActionSource(Protocol):
    id: str
    def load(self, symbols: Sequence[str]) -> Sequence[CorporateAction]: ...
```

- `FetchResult` là một trong ba loại: `ready`, `not_published`, `failed` (kèm lý do).
- `BarBatch` gồm bảng giá đúng schema chung, danh sách dòng lỗi (số dòng, giá trị) và lỗi theo từng mã.
- `CorporateActionSource` có hai bản cài đặt: đọc file nhập tay và suy ra từ giá điều chỉnh của nguồn. Lõi hợp nhất hai bên, ưu tiên nhập tay.
- Tách `fetch` khỏi `read_…` để `sa reprocess` chạy được mà không cần mạng.
- Giao diện này thay `fetch_daily(symbol, start, end)` minh họa ở `requirements.md` mục 9, vì CafeF trả một file cho mọi mã. Nguồn theo từng mã ở Phase 2 vẫn dùng được: `fetch` lưu từng phản hồi vào kho thô.

**Contract test chung:** đúng schema; đơn vị là đồng; `derived` luôn sai; đọc hai lần cho cùng kết quả; file hỏng không trả dòng nào.

## Chỉ báo

```python
@register_indicator(id="rsi", version="1", inputs=("close",), outputs=("rsi",), defaults={"n": 14},
                    min_lookback=lambda p: p["n"] + 1)
def rsi(bars: DataFrame, n: int) -> DataFrame: ...
```

- Trả `NaN` ở mọi dòng trước `min_lookback`.
- Chỉ dùng dữ liệu đến dòng hiện tại.
- Không chia cho 0: khi khối lượng bằng 0 hoặc giá không đổi, trả `NaN` hoặc giá trị quy ước ghi trong docstring.

## Phương pháp phân tích

```python
class Analyzer(Protocol):
    id: str
    version: str
    Params: type[BaseModel]
    requires: DataRequirements            # chỉ báo cần dùng và số phiên tối thiểu
    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]: ...
```

`AnalysisContext` chỉ cho đọc:

| Thuộc tính | Nội dung |
|---|---|
| `symbol`, `as_of`, `horizons` | |
| `bars` | Giá các phiên ≤ `as_of`, điều chỉnh bằng sự kiện có ngày không hưởng quyền ≤ `as_of` |
| `index_bars` | VNINDEX đến `as_of` |
| `indicator(id, **params)` | Chỉ báo đến `as_of`, có lưu đệm |
| `model(horizon)` | Mô hình học máy đã duyệt của khung; `None` khi chưa có hoặc mốc học sau `as_of` |
| `extra` | Dữ liệu bổ sung đã biết tại `as_of`: `flows`, `breadth`, `reports`. Rỗng khi không có |

Phương pháp dùng `extra` phải khai báo `needs_extra_data = True`. Dữ liệu này chỉ được nạp khi có ít nhất một phương pháp đang bật khai báo như vậy. Nhờ đó, dấu vân tay dữ liệu của các mô hình khác không đổi.

Đọc ngày sau `as_of` gây lỗi `LookAheadError`. Phương pháp không nhận đối tượng nào có thể gọi mạng hoặc cơ sở dữ liệu.

Mỗi lần gọi trả về tối đa một `Signal` cho mỗi khung. Không có ý kiến thì trả `direction = 0`, `strength = 0`. Vùng giá đặt trong `metadata["key_levels"]`.

**Test chung, tự áp dụng cho mọi phương pháp đã đăng ký:**

1. Cắt dữ liệu tại *t* không làm đổi kết quả tại *t*.
2. Sửa ngẫu nhiên dữ liệu sau *t* không làm đổi kết quả tại *t*.
3. Thêm một sự kiện doanh nghiệp sau *t* không làm đổi tín hiệu và vùng giá tại *t*.
4. Chạy hai lần cho cùng kết quả.
5. Đầu ra đúng schema.
6. Không truy cập mạng.
7. Golden test: đầu ra trên dữ liệu mẫu không đổi khi `version` không đổi.

Test 1 và 2 cũng tự áp dụng cho mọi chỉ báo. Bộ test phải có một phương pháp cố tình nhìn trước tương lai, để chứng minh nó bị phát hiện.

## Cách tổng hợp

```python
class Aggregator(Protocol):
    id: str
    version: str
    Params: type[BaseModel]
    def combine(self, signals: Sequence[Signal], weights: Mapping[str, float]) -> Combination: ...
```

`Combination` gồm điểm ba lớp (tổng bằng 1) và trọng số hiệu dụng của từng phương pháp. Nhãn, mức đồng thuận, dấu “không chắc chắn”, vùng giá và phần đóng góp do khung chung tính, nên mọi cách tổng hợp có cùng ý nghĩa. Công thức ở F6.02 và F6.03.

### Cách tổng hợp cần ngữ cảnh

Cách tổng hợp cần biết chế độ thị trường hoặc tham số đã học thì khai báo `needs_extras = True`. Plugin cũ không phải sửa.

```python
class ExtrasAggregator(Protocol):
    id: str
    version: str
    Params: type[BaseModel]
    needs_extras: bool                    # phải là True
    regime_params: RegimeParams           # cách nhận diện chế độ thị trường
    def combine(self, signals, weights, extras: AggregatorExtras | None = None) -> Combination: ...
    def weights_for(self, weights, extras: AggregatorExtras) -> Mapping[str, float]: ...
```

- `AggregatorExtras` có `regime` (chế độ của ngày dự báo) và `params` (tham số đã học của khung). Phần nào chưa có thì là `None`.
- `weights_for` trả trọng số thật sự dùng, để ghi vào phần đóng góp của dự báo.

## Kênh gửi thông báo

```python
@register_notifier("telegram")
class TelegramNotifier:
    version = "1"
    VARIABLES = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")   # biến môi trường cần có
    def __init__(self, values: Mapping[str, str]) -> None: ...
    def send(self, message: Message) -> None: ...
```

- `Message` có `title` (một dòng) và `body` (chữ thuần, đã kèm tuyên bố miễn trừ hai ngôn ngữ).
- Chắc chắn chưa gửi thì báo `NotSentError`; tin sẽ được thử lại. Không rõ đã gửi hay chưa thì báo `UnknownDeliveryError`; tin không được gửi lại.
- Nội dung lỗi không được chứa token, mật khẩu hay địa chỉ.

## Nguồn dữ liệu bổ sung

```python
class ExtraDataSource(Protocol):
    id: str
    def fetch(self, symbols: Sequence[str], start: date, end: date) -> ExtraBatch: ...
```

Một nguồn dữ liệu khai báo có dữ liệu này bằng phương thức `extra_data()` trả về một `ExtraDataSource`. Số liệu quý không rõ ngày công bố thì để trống `report_date`, **không được đoán**; hệ thống sẽ bỏ dòng đó và ghi lý do. Nguồn từ chối hoặc phản hồi không đọc được thì báo `SourceDataError`.

## Lưu trữ, đồng hồ và lịch

| Port | Trách nhiệm |
|---|---|
| `Repository` | Đọc, ghi các bảng ở [data-model.md](../data-model.md). Không có hàm sửa hoặc xóa dự báo và tín hiệu |
| `RawStore` | Lưu file gốc, kiểm mã băm, tìm file sớm nhất hoặc mới nhất có một phiên |
| `Clock` | Cho biết “bây giờ”. Lõi không gọi trực tiếp giờ hệ thống |
| `JobScheduler` | Cài, gỡ, xem tác vụ chạy tự động |
| `RunLock` | Không cho hai lệnh `sa run` chạy cùng lúc; giải phóng khóa của tiến trình đã chết |
| `ArtifactStore` | Ghi, đọc kết quả backtest và tính `result_hash` |

Mỗi port có một bộ contract test dùng chung cho mọi bản cài đặt.
