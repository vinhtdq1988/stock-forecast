"""Quy tắc khi tải file (`contracts/cafef-files.md`), với máy chủ giả trong bộ nhớ."""

from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

import httpx
import pytest

from stock_analysis.adapters.datasource.cafef_download import CafefDownloader
from stock_analysis.adapters.datasource.cafef_names import download_url
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import Dataset
from tests.helpers.clock import VIETNAM, FakeClock

BASE = "https://cafef.test/ami_data"
SESSION = date(2024, 6, 28)
PREVIOUS = date(2024, 6, 27)
DATASETS: tuple[Dataset, ...] = ("raw", "adjusted", "index")
HOLIDAYS = Path(__file__).resolve().parents[2] / "config" / "holidays_vn.yaml"
LAST_MODIFIED = "Fri, 28 Jun 2024 14:40:00 GMT"


class FakeCafef:
    """Máy chủ giả: trả file đã khai báo, hoặc mã lỗi được đặt trước."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.last_modified: str | None = LAST_MODIFIED
        self.statuses: list[int | type[httpx.TransportError]] = []
        self.requests: list[httpx.Request] = []

    def publish(self, day: date = SESSION, datasets: tuple[Dataset, ...] = DATASETS) -> None:
        for dataset in datasets:
            self.files[download_url(BASE, dataset, day)] = f"{dataset} {day}".encode()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.statuses:
            status = self.statuses.pop(0)
            if isinstance(status, type):
                raise status("lỗi mạng giả", request=request)
            return httpx.Response(status)
        content = self.files.get(str(request.url))
        if content is None:
            return httpx.Response(404)
        headers = {"Content-Length": str(len(content))}
        if self.last_modified:
            headers["Last-Modified"] = self.last_modified
        body = content if request.method == "GET" else b""
        return httpx.Response(200, headers=headers, content=body)

    def calls(self, method: str) -> list[str]:
        return [str(r.url).rsplit("/", 1)[1] for r in self.requests if r.method == method]


@pytest.fixture
def server() -> FakeCafef:
    return FakeCafef()


@pytest.fixture
def waits() -> list[float]:
    return []


@pytest.fixture
def store(tmp_path: Path) -> FileRawStore:
    return FileRawStore(tmp_path / "raw")


@pytest.fixture
def build(
    server: FakeCafef, waits: list[float], store: FileRawStore
) -> Callable[..., CafefDownloader]:
    def make(
        *, auto_download: bool = True, check: Callable[..., None] | None = None
    ) -> CafefDownloader:
        return CafefDownloader(
            base_url=BASE,
            auto_download=auto_download,
            max_attempts=3,
            store=store,
            calendar=TradingCalendar.from_yaml(HOLIDAYS),
            clock=FakeClock(datetime(2024, 6, 28, 22, tzinfo=VIETNAM)),
            client=httpx.Client(transport=httpx.MockTransport(server)),
            sleep=waits.append,
            check=check or (lambda content, dataset, day: None),
        )

    return make


def test_published_files_are_stored(
    server: FakeCafef, store: FileRawStore, build: Callable[..., CafefDownloader]
) -> None:
    server.publish()

    result = build().fetch(SESSION)

    assert result.status == "ready"
    assert result.files is not None
    assert [f.dataset for f in result.files.files()] == list(DATASETS)
    assert [store.read(f) for f in result.files.files()] == [
        f"{d} {SESSION}".encode() for d in DATASETS
    ]
    saved = result.files.files()[0]
    assert (saved.origin, saved.file_date, saved.last_modified) == (
        "download",
        SESSION,
        LAST_MODIFIED,
    )
    assert server.calls("HEAD")
    assert server.calls("GET")
    assert server.requests[0].method == "HEAD"


def test_only_the_program_name_is_sent(
    server: FakeCafef, build: Callable[..., CafefDownloader]
) -> None:
    server.publish()
    build().fetch(SESSION)

    assert {r.headers["user-agent"] for r in server.requests} == {"stock-analysis"}
    assert not any("cookie" in r.headers or "from" in r.headers for r in server.requests)


def test_404_while_the_previous_session_exists_means_not_published(
    server: FakeCafef, build: Callable[..., CafefDownloader]
) -> None:
    server.publish(PREVIOUS)

    result = build().fetch(SESSION)

    assert result.status == "not_published"
    assert server.calls("GET") == []
    assert server.calls("HEAD")[-1] == "CafeF.Index.Upto27062024.zip"


def test_404_for_both_sessions_reports_a_changed_address(
    server: FakeCafef, build: Callable[..., CafefDownloader]
) -> None:
    result = build().fetch(SESSION)

    assert result.status == "failed"
    assert result.reason is not None
    assert download_url(BASE, "raw", SESSION) in result.reason
    assert "--file" in result.reason
    assert build().fetch(SESSION).status == "failed", "lần gọi sau vẫn thử lại"


def test_unchanged_file_is_not_downloaded_again(
    server: FakeCafef, build: Callable[..., CafefDownloader]
) -> None:
    server.publish()
    first = build().fetch(SESSION)
    server.requests.clear()

    again = build().fetch(SESSION)

    assert again == first
    assert server.calls("GET") == []


def test_reposted_file_is_downloaded_and_kept_as_another_raw_file(
    server: FakeCafef, store: FileRawStore, build: Callable[..., CafefDownloader]
) -> None:
    server.publish()
    build().fetch(SESSION)
    server.files[download_url(BASE, "raw", SESSION)] = b"raw, posted again"
    server.requests.clear()

    result = build().fetch(SESSION)

    assert server.calls("GET") == ["CafeF.SolieuGD.Raw.Upto28062024.zip"]
    assert result.files is not None
    assert result.files.raw is not None
    assert store.read(result.files.raw) == b"raw, posted again"
    assert len(store.list(dataset="raw")) == 2


def test_missing_last_modified_still_works(
    server: FakeCafef, build: Callable[..., CafefDownloader]
) -> None:
    server.publish()
    server.last_modified = None

    assert build().fetch(SESSION).status == "ready"
    server.requests.clear()
    assert build().fetch(SESSION).status == "ready"
    assert server.calls("GET") == []


@pytest.mark.parametrize("failure", [500, 503, httpx.ReadTimeout, httpx.ConnectError])
def test_temporary_errors_are_retried_with_growing_waits(
    server: FakeCafef,
    waits: list[float],
    build: Callable[..., CafefDownloader],
    failure: int | type[httpx.TransportError],
) -> None:
    server.publish()
    server.statuses = [failure, failure]

    assert build().fetch(SESSION).status == "ready"
    assert len(waits) == 2
    assert waits[0] < waits[1]


def test_gives_up_after_max_attempts(
    server: FakeCafef, waits: list[float], build: Callable[..., CafefDownloader]
) -> None:
    server.publish()
    server.statuses = [503] * 3

    result = build().fetch(SESSION)

    assert result.status == "failed"
    assert "503" in str(result.reason)
    assert len(server.requests) == 3
    assert len(waits) == 2


@pytest.mark.parametrize("status", [403, 429])
def test_refusal_stops_at_once(
    server: FakeCafef, waits: list[float], build: Callable[..., CafefDownloader], status: int
) -> None:
    server.publish()
    server.statuses = [status]

    result = build().fetch(SESSION)

    assert result.status == "failed"
    assert str(status) in str(result.reason)
    assert len(server.requests) == 1
    assert waits == []


def test_truncated_download_is_not_stored(store: FileRawStore, waits: list[float]) -> None:
    def server(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"Content-Length": "100"},
            content=b"short" if request.method == "GET" else b"",
        )

    downloader = CafefDownloader(
        base_url=BASE,
        auto_download=True,
        max_attempts=1,
        store=store,
        calendar=TradingCalendar.from_yaml(HOLIDAYS),
        clock=FakeClock(datetime(2024, 6, 28, 22, tzinfo=VIETNAM)),
        client=httpx.Client(transport=httpx.MockTransport(server)),
        sleep=waits.append,
        check=lambda content, dataset, day: None,
    )

    result = downloader.fetch(SESSION)

    assert result.status == "failed"
    assert store.list() == []


def test_file_that_fails_the_content_check_is_not_stored(
    server: FakeCafef, store: FileRawStore, build: Callable[..., CafefDownloader]
) -> None:
    def check(content: bytes, dataset: Dataset, day: date) -> None:
        raise SourceDataError("sai tiêu đề")

    server.publish()

    result = build(check=check).fetch(SESSION)

    assert (result.status, store.list()) == ("failed", [])
    assert "sai tiêu đề" in str(result.reason)


def test_switched_off_downloading_never_calls_the_server(
    server: FakeCafef, build: Callable[..., CafefDownloader]
) -> None:
    server.publish()
    result = build(auto_download=False).fetch(SESSION)

    assert result.status == "failed"
    assert "--file" in str(result.reason)
    assert server.requests == []
    build().fetch(SESSION)
    server.requests.clear()
    assert build(auto_download=False).fetch(SESSION).status == "ready"
    assert server.requests == []
