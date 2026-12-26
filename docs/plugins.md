# Thêm phương pháp, chỉ báo, nguồn dữ liệu hoặc kênh xuất báo cáo

Plugin là một module Python bạn viết thêm để chương trình có thêm một phương pháp phân tích, một chỉ báo, một nguồn giá hoặc một kênh xuất báo cáo. Bạn không phải sửa file nào trong `src/`.

Đặc tả đầy đủ của từng giao diện ở [contracts/plugins.md](../specs/001-trend-forecast-poc/contracts/plugins.md).

## Ba bước

1. Viết một module và đăng ký nó bằng một `id`.
2. Đặt module vào thư mục `plugins/` ở gốc dự án.
3. Khai báo trong `config/local.yaml`.

Sau đó kiểm tra:

```powershell
uv run sa plugins list
uv run pytest tests/lookahead
```

`sa plugins list` cho biết plugin đã được tìm thấy, lấy từ đâu và đang bật hay tắt. Lệnh `pytest` chạy bộ kiểm tra chung trên plugin của bạn, không cần viết thêm test.

**Lưu ý an toàn:** mọi code trong `plugins/` chạy mỗi khi bạn gọi `sa`. Chỉ đặt vào đó code bạn tin.

## Quy tắc chung

- Trong `plugins/`, mỗi file `.py` và mỗi thư mục có `__init__.py` là một plugin. Tên bắt đầu bằng `_` hoặc `.` bị bỏ qua.
- Plugin gồm nhiều file thì gom vào một thư mục và import nhau bằng đường dẫn tương đối (`from .helpers import ...`).
- Mỗi plugin có `version`. **Kết quả đổi thì tăng `version`.** Chương trình không tự phát hiện việc này cho plugin ngoài.
- `id` không được trùng với plugin khác.
- Sai `id` hoặc sai tham số thì mọi lệnh `sa` dừng ngay với mã thoát 2 và nêu khóa sai, ví dụ `analyzers.3.params`.

## Phương pháp phân tích

Ví dụ `plugins/above_sma.py`: báo tăng khi giá đóng cửa nằm trên đường trung bình, báo giảm khi nằm dưới.

```python
from pydantic import BaseModel, ConfigDict

from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Reason, Signal
from stock_analysis.registry import register_analyzer


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)  # gõ sai tên tham số là lỗi

    n: int = 20  # tham số nào cũng phải có giá trị mặc định


@register_analyzer("above_sma")
class AboveSma:
    id = "above_sma"
    version = "1"
    Params = Params

    def __init__(self, params: Params) -> None:
        self.params = params
        self.requires = DataRequirements(indicators=("sma",), min_sessions=params.n)

    def analyze(self, ctx: AnalysisContext):
        close = float(ctx.bars["close"].iloc[-1])
        average = float(ctx.indicator("sma", n=self.params.n)["sma"].iloc[-1])
        direction = 1 if close > average else -1 if close < average else 0
        reason = Reason(
            code="ABOVE_SMA",
            text=f"Giá {close:,.0f} so với trung bình {self.params.n} phiên {average:,.0f}",
            values={"close": close, "sma": average},
        )
        return [
            Signal(
                symbol=ctx.symbol,
                as_of_date=ctx.as_of,
                analyzer_id=self.id,
                analyzer_version=self.version,
                horizon=horizon,
                direction=direction,
                strength=0.5 if direction else 0.0,
                confidence=0.5 if direction else 0.0,
                rationale=(reason,) if direction else (),
            )
            for horizon in ctx.horizons
        ]
```

Khai báo trong `config/local.yaml`. Danh sách trong cấu hình bị **thay cả**, nên phải ghi lại ba phương pháp có sẵn:

```yaml
analyzers:
  - {id: trend, enabled: true, weight: 1.0}
  - {id: momentum, enabled: true, weight: 1.0}
  - {id: volatility_breakout, enabled: true, weight: 1.0}
  - {id: above_sma, enabled: true, weight: 1.0, params: {n: 20}}
```

Một phương pháp phải tuân theo:

- Chỉ đọc dữ liệu qua `ctx`. Đọc ngày sau ngày đang phân tích gây `LookAheadError`.
- Không dùng thuộc tính bắt đầu bằng `_` của `ctx`. Chúng có thể chứa giá tương lai, và bộ kiểm tra chung không phát hiện được.
- Trả đúng một `Signal` cho mỗi khung. Không có ý kiến thì `direction = 0`, `strength = 0`.
- Có hướng thì phải có ít nhất một lý do.
- `min_sessions` không quá 250.

Thêm một phương pháp làm đổi `model_spec_version`, nên chương trình coi đây là một mô hình mới. Dự báo thật của mô hình cũ vẫn được giữ riêng.

### Mã lý do và giải thích hai ngôn ngữ

Mỗi dự báo có giải thích bằng câu văn tiếng Việt và tiếng Anh (FR-012). Câu được ghép từ `Reason.code` của các tín hiệu, nên mã lý do phải khai báo rõ:

- **Phương pháp có sẵn trong gói** khai báo `REASON_CODES`: bảng `mã → hướng` (`1` nghiêng về tăng, `-1` về giảm, `0` trung tính). Ví dụ `{"BREAKOUT_UP": 1, "BREAKOUT_DOWN": -1}`. Mỗi mã phải có mẫu câu ở **cả hai** file `src/stock_analysis/locales/vi.yaml` và `en.yaml`, mục `explain.reasons.<MÃ>`. Chỗ `{giá_trị}` trong mẫu lấy từ `Reason.values`. `tests/unit/test_locales.py` thất bại nếu thiếu mẫu ở một ngôn ngữ, hoặc nếu phương pháp phát ra mã chưa khai báo.
- **Plugin trong `plugins/`** chưa có chỗ đặt mẫu câu riêng. Giải thích dùng nguyên `Reason.text` và ghi một cảnh báo vào log. Nếu có khai báo `REASON_CODES`, chương trình biết lý do cùng chiều hay ngược chiều với nhãn; không khai báo thì lấy hướng của cả tín hiệu.
- Khai báo `REASON_CODES` hay thêm mẫu câu **không** làm đổi đầu ra của phương pháp, nên không cần tăng `version`.

### Mã sự kiện `metadata["events"]`

Phương pháp muốn được thống kê theo từng mô hình thì ghi vào `metadata["events"]` **danh sách mã sự kiện xuất hiện tại ngày phân tích**, ví dụ `["CANDLE_HAMMER"]`. Ghi cả khi tín hiệu rỗng. Mã không chứa dấu phẩy, vì `signals.parquet` ghép các mã bằng dấu phẩy ở cột `tags`.

## Chỉ báo

Ví dụ `plugins/price_range.py`: biên độ trung bình trong phiên, tính theo tỷ lệ so với giá đóng cửa.

```python
import pandas as pd

from stock_analysis.registry import register_indicator


@register_indicator(
    id="price_range",
    version="1",
    inputs=("high", "low", "close"),
    outputs=("price_range",),
    defaults={"n": 10},
    min_lookback=lambda p: p["n"],
)
def price_range(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    spread = (bars["high"] - bars["low"]) / bars["close"]
    return pd.DataFrame({"price_range": spread.rolling(n).mean()})
```

Phương pháp gọi nó bằng `ctx.indicator("price_range", n=5)`. Muốn đổi tham số mặc định cho mọi nơi dùng thì ghi trong cấu hình:

```yaml
indicators:
  price_range: {n: 20}
```

Một chỉ báo phải tuân theo:

- Trả `NaN` ở mọi dòng trước `min_lookback`.
- Mỗi dòng chỉ dùng dữ liệu đến dòng đó. Ví dụ `shift(-1)` là nhìn trước tương lai và bị bộ kiểm tra phát hiện.
- Không chia cho 0 khi khối lượng bằng 0 hoặc giá không đổi.

Xem chỉ báo đã đăng ký bằng `uv run sa indicators list`. Thêm một chỉ báo cũng làm đổi `model_spec_version`, kể cả khi chưa phương pháp nào dùng nó.

## Nguồn dữ liệu

Ví dụ `plugins/plain_csv.py`: nạp tay ba file CSV tên `raw_20241231.csv`, `adjusted_20241231.csv` và `index_20241231.csv`. Cột là `symbol,date,open,high,low,close,volume`, ngày dạng `2024-12-31`, giá tính bằng đồng.

```python
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

import pandas as pd

from stock_analysis.core.models import BarBatch, FetchResult, RawFile
from stock_analysis.registry import register_datasource

HEADER = b"symbol,date,open,high,low,close,volume\n"
TYPES = {name: "float64" for name in ("open", "high", "low", "close")}
TYPES |= {"symbol": "str", "date": "str", "volume": "int64"}


@register_datasource("plain_csv")
class PlainCsvSource:
    id = "plain_csv"
    version = "1"

    def __init__(self, *, settings, store, calendar, clock, index_codes):
        self._store = store  # kho file gốc
        self._clock = clock

    def fetch(self, session: date) -> FetchResult:
        return FetchResult(status="not_published", reason="Nguồn này chỉ nạp tay")

    def add_file(self, path: Path, *, store: bool = True) -> RawFile:
        dataset, day = path.stem.split("_")
        details = {
            "source": self.id,
            "dataset": dataset,
            "file_date": datetime.strptime(day, "%Y%m%d").date(),
            "fetched_at": self._clock.now(),
        }
        if not store:  # chạy thử: chỉ mô tả, không chép vào kho
            return self._store.describe(path, **details)
        content = path.read_bytes()
        return self._store.add(**details, file_name=path.name, content=content, origin="manual")

    def read_bars(self, files, symbols):
        return self._read(files.raw, symbols)

    def read_adjusted_bars(self, files, symbols):
        return self._read(files.adjusted, symbols)

    def read_index_bars(self, files, codes):
        return self._read(files.index, codes)

    def _read(self, file, symbols) -> BarBatch:
        content = HEADER if file is None else self._store.read(file)
        table = pd.read_csv(BytesIO(content), dtype=TYPES)
        table = table[table["symbol"].isin(symbols)].reset_index(drop=True)
        fetched_at = self._clock.now() if file is None else file.fetched_at
        ingested_at = pd.Series(fetched_at, index=table.index, dtype="datetime64[us, UTC]")
        return BarBatch(
            bars=table.assign(
                date=pd.to_datetime(table["date"], format="%Y-%m-%d"),
                derived=False,
                source=self.id,
                ingested_at=ingested_at,
                file_id="" if file is None else file.file_id,
            )
        )
```

Chọn nguồn này trong cấu hình:

```yaml
data_source:
  primary: plain_csv
```

Rồi nạp file:

```powershell
uv run sa ingest --file raw_20241231.csv --file adjusted_20241231.csv --file index_20241231.csv
```

Một nguồn dữ liệu phải tuân theo:

- Đủ năm hàm như ví dụ. Giá tính bằng đồng, `derived` luôn là sai.
- Lưu file gốc vào kho (`store`) trước, rồi mới đọc từ kho. Nhờ vậy `sa reprocess` dựng lại được dữ liệu mà không cần mạng.
- File hỏng thì không trả dòng nào.

### Tham số tùy chọn `symbols`

Hàm `fetch(session)` không biết cần lấy mã nào. Nguồn gọi API từng mã (khác file CafeF chứa sẵn mọi mã) cần danh sách này, nên có thể khai báo thêm tham số `symbols` ở hàm khởi tạo:

```python
def __init__(self, *, settings, store, calendar, clock, index_codes, symbols):
    self._symbols = tuple(symbols)  # mọi mã trong universe.symbols, theo thứ tự cấu hình
```

Chỉ nguồn khai báo `symbols` mới nhận nó. Nguồn như `plain_csv` ở trên không khai báo thì vẫn chạy như cũ, không phải sửa.

### Nguồn dự phòng

`data_source.fallback` là danh sách `id` nguồn thử theo thứ tự khi nguồn chính **lỗi** (`failed`). Ví dụ `fallback: [backup_api]`.

- Nguồn trả `not_published` (chưa phát hành file) thì hệ thống vẫn chờ, **không** chuyển sang nguồn dự phòng.
- Mỗi dòng giá ghi đúng nguồn đã trả file. Nguồn dự phòng thiếu giá điều chỉnh hoặc chỉ số thì phần thiếu được ghi chú, không phải lỗi.
- `sa ingest --source ID` ép dùng đúng một nguồn và không chuyển dự phòng.
- `sa reprocess` không chọn `--source` thì dựng lại từ file của mọi nguồn đang bật, mỗi file đọc bằng đúng nguồn đã tạo ra nó.

**Giới hạn hiện tại:** nguồn ngoài chưa có mục cấu hình riêng, nên `settings` luôn là `None`. Địa chỉ hay khóa truy cập phải đặt trong module hoặc đọc từ biến môi trường. Đừng ghi khóa bí mật vào file đưa lên git.

### Dữ liệu bổ sung

Nguồn có thêm khối ngoại, độ rộng toàn sàn hoặc số liệu quý thì khai báo phương thức `extra_data()` trả về một đối tượng có `id` và `fetch(symbols, start, end)`. Bật bằng:

```yaml
data_source:
  extra: {enabled: true, source: plain_csv}
```

Số liệu quý phải có ngày công bố thật. Không biết ngày này thì để `report_date=None`; dòng đó sẽ bị bỏ, kèm lý do. Đừng thay bằng ngày kết thúc quý, vì như vậy mô hình thấy số liệu trước khi thị trường biết.

Phương pháp muốn đọc dữ liệu này khai báo `needs_extra_data = True` rồi dùng `ctx.extra`. Không có dữ liệu thì trả danh sách rỗng, đừng báo lỗi.

## Cách tổng hợp cần ngữ cảnh

Cách tổng hợp thường chỉ nhận tín hiệu và trọng số. Nếu cần biết chế độ thị trường của ngày dự báo hoặc tham số đã học, khai báo `needs_extras = True`:

```python
from typing import ClassVar

from stock_analysis.core.regime import RegimeParams
from stock_analysis.registry import register_aggregator


@register_aggregator("my_regime_vote")
class MyRegimeVote:
    id = "my_regime_vote"
    version = "1"
    Params = RegimeParams
    needs_extras: ClassVar[bool] = True

    def __init__(self, params: RegimeParams) -> None:
        self.params = params
        self.regime_params = params

    def weights_for(self, weights, extras): ...          # trọng số thật sự dùng
    def combine(self, signals, weights, extras=None): ...  # trả về Combination
```

`extras.regime` và `extras.params` có thể là `None`, ví dụ khi chưa có bản học nào được duyệt. Xem bản đầy đủ ở `src/stock_analysis/aggregators/regime_weighted.py`. Cách tổng hợp mới nên được thử bằng challenger trước, xem [operations.md](operations.md#thử-mô-hình-mới-và-promotion).

## Kênh gửi thông báo (notifier)

Một kênh gửi là lớp có `version`, `VARIABLES` (tên các biến môi trường cần có) và hàm `send(message)`, đăng ký bằng `register_notifier`. Mẫu ngắn nhất là `src/stock_analysis/adapters/notifier/telegram.py`.

- Chắc chắn tin chưa đi thì báo `NotSentError`. Không rõ thì báo `UnknownDeliveryError`, để hệ thống không gửi trùng.
- Không đưa token, mật khẩu hay địa chỉ vào nội dung lỗi hoặc log.
- Không đặt tên biến bắt đầu bằng `SA_`, vì chương trình đọc các biến đó thành khóa cấu hình.

**Giới hạn hiện tại:** cấu hình `alerting.push` chỉ có công tắc cho `telegram` và `email`. Muốn thêm kênh khác thì phải sửa cả `config/schema.py` và `pipeline/notify.py`.

## Kênh xuất báo cáo (exporter)

Bước `report` dựng báo cáo hằng ngày một lần rồi đưa cho **mọi** exporter đã đăng ký. Muốn thêm một kênh (ví dụ gửi thư), bạn chỉ viết thêm một exporter; không sửa file nào trong `src/`.

```python
# plugins/one_line_summary.py
from pathlib import Path

from stock_analysis.registry import register_exporter


@register_exporter("one_line_summary")
class OneLineSummary:
    version = "1"

    def export(self, report, *, lang, directory, figures):
        target = directory / "summary.txt"
        labels = ", ".join(f"{row.symbol} {row.label}" for row in report.overview)
        target.write_text(f"{report.session}: {labels}\n", encoding="utf-8")
        return [target]
```

- `report` là `DailyReportData`: dữ liệu đã dựng sẵn, bạn không cần đọc cơ sở dữ liệu. Các trường chính: `session`, `overview` (tổng quan từng mã và khung), `symbols`, `scorecard`, `alerts`.
- `directory` là thư mục `reports/daily/<ngày>/<ngôn ngữ>/`. Exporter ghi file của mình vào đó và trả về đường dẫn. Các exporter chạy độc lập, theo thứ tự `id`; đừng dựa vào file của exporter khác.
- `figures` là biểu đồ đã vẽ theo mã (`svg`, `png`).
- Exporter lỗi thì báo cáo của các kênh khác vẫn được ghi; bước `report` ghi lỗi vào `pipeline_runs`.
- Báo cáo luôn kèm tuyên bố miễn trừ song ngữ. Exporter không được bỏ phần này khi gửi đi.

## Cài plugin như một gói riêng

Thay vì đặt vào `plugins/`, gói Python của bạn có thể khai báo entry point trong `pyproject.toml` của nó. Nhóm là `stock_analysis.<loại>`, với loại là `analyzer`, `indicator`, `aggregator`, `datasource` hoặc `exporter`:

```toml
[project.entry-points."stock_analysis.analyzer"]
above_sma = "my_package.above_sma"
```
