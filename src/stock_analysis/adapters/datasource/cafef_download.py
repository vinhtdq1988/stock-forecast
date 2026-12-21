"""Tải file CafeF của một phiên (`contracts/cafef-files.md`, mục “Quy tắc khi tải”).

Luôn hỏi header trước. File đã có trong kho và không đổi thì không tải lại. Bị từ chối
(403, 429) thì dừng ngay, không tìm cách vượt qua.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

import httpx

from stock_analysis.adapters.datasource.cafef_names import download_url, zip_name
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import Dataset, FetchResult, RawFile, RawFileSet
from stock_analysis.core.ports import Clock, RawStore

SOURCE_ID = "csv_cafef"
# Tên chung, không gửi thông tin cá nhân.
USER_AGENT = "stock-analysis"
DATASETS: tuple[Dataset, ...] = ("raw", "adjusted", "index")
_MANUAL_HINT = "Có thể tải bằng trình duyệt rồi nạp bằng `sa ingest --file`."

logger = logging.getLogger(__name__)


class _DownloadError(Exception):
    """Dừng lần lấy này với lý do đã rõ."""


@dataclass(frozen=True)
class _Answer:
    status: int
    length: int | None
    last_modified: str | None
    content: bytes


class CafefDownloader:
    """Tải file CafeF: hỏi header trước, tải theo luồng, thử lại và nhận ra địa chỉ bị đổi."""

    def __init__(
        self,
        *,
        base_url: str,
        auto_download: bool,
        max_attempts: int,
        store: RawStore,
        calendar: TradingCalendar,
        clock: Clock,
        client: httpx.Client,
        sleep: Callable[[float], None],
        check: Callable[[bytes, Dataset, date], None],
    ) -> None:
        self._base_url = base_url
        self._auto_download = auto_download
        self._max_attempts = max_attempts
        self._store = store
        self._calendar = calendar
        self._clock = clock
        self._client = client
        self._sleep = sleep
        self._check = check

    def fetch(self, session: date) -> FetchResult:
        """Bảo đảm kho thô có đủ ba file của `session`."""
        if not self._auto_download:
            return self._from_store(session)
        files: dict[str, RawFile] = {}
        try:
            for dataset in DATASETS:
                found = self._fetch_one(dataset, session)
                if found is None:
                    return self._missing(dataset, session)
                files[dataset] = found
        except _DownloadError as error:
            return FetchResult(status="failed", reason=str(error))
        return FetchResult(status="ready", files=RawFileSet(**files))

    def _from_store(self, session: date) -> FetchResult:
        files = {d: self._stored(d, session) for d in DATASETS}
        if all(files.values()):
            return FetchResult(status="ready", files=RawFileSet(**files))
        return FetchResult(
            status="failed",
            reason=f"Tải tự động đang tắt và kho thô chưa đủ file ngày {session}. {_MANUAL_HINT}",
        )

    def _stored(self, dataset: Dataset, session: date) -> RawFile | None:
        """File tải hoặc nạp gần nhất của đúng ngày này."""
        same_day = [
            f for f in self._store.list(source=SOURCE_ID, dataset=dataset) if f.file_date == session
        ]
        return same_day[-1] if same_day else None

    def _fetch_one(self, dataset: Dataset, session: date) -> RawFile | None:
        """File của một loại dữ liệu, hoặc `None` khi máy chủ trả 404."""
        url = download_url(self._base_url, dataset, session)
        head = self._request("HEAD", url)
        if head.status == 404:
            return None
        known = self._stored(dataset, session)
        if known is not None and self._unchanged(known, head):
            return known

        answer = self._request("GET", url)
        if answer.status == 404:
            return None
        if answer.length is not None and len(answer.content) != answer.length:
            raise _DownloadError(
                f"Tải thiếu dữ liệu: nhận {len(answer.content)}/{answer.length} byte từ {url}"
            )
        try:
            self._check(answer.content, dataset, session)
        except SourceDataError as error:
            raise _DownloadError(f"File từ {url} không dùng được: {error}") from error
        logger.info("đã tải %s", url, extra={"event": "downloaded", "bytes": len(answer.content)})
        return self._store.add(
            source=SOURCE_ID,
            dataset=dataset,
            file_date=session,
            file_name=zip_name(dataset, session),
            content=answer.content,
            fetched_at=self._clock.now(),
            origin="download",
            last_modified=answer.last_modified,
        )

    @staticmethod
    def _unchanged(known: RawFile, head: _Answer) -> bool:
        same_size = head.length is None or head.length == known.size_bytes
        same_time = (
            head.last_modified is None
            or known.last_modified is None
            or head.last_modified == known.last_modified
        )
        return same_size and same_time

    def _missing(self, dataset: Dataset, session: date) -> FetchResult:
        """404: chưa phát hành, hay địa chỉ đã đổi? Hỏi header file chỉ số của phiên trước."""
        url = download_url(self._base_url, dataset, session)
        previous = self._calendar.previous_trading_day(session)
        probe = download_url(self._base_url, "index", previous)
        try:
            answer = self._request("HEAD", probe)
        except _DownloadError as error:
            return FetchResult(status="failed", reason=str(error))
        if answer.status != 404:
            return FetchResult(status="not_published", reason=f"Chưa có {url}")
        return FetchResult(
            status="failed",
            reason=(
                f"Không thấy {url}, và file của phiên {previous} cũng không còn: "
                f"có thể CafeF đã đổi địa chỉ. {_MANUAL_HINT}"
            ),
        )

    def _request(self, method: str, url: str) -> _Answer:
        """Gửi một yêu cầu; lỗi tạm thời thì thử lại với khoảng chờ tăng dần."""
        headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
        problem = ""
        for attempt in range(self._max_attempts):
            if attempt:
                self._sleep(float(2 ** (attempt - 1)))
            try:
                with self._client.stream(method, url, headers=headers) as response:
                    status = response.status_code
                    if status in (403, 429):
                        raise _DownloadError(f"Máy chủ từ chối ({status}): {url}")
                    if status == 200:
                        content = b"".join(response.iter_bytes()) if method == "GET" else b""
                        length = response.headers.get("Content-Length")
                        return _Answer(
                            status,
                            int(length) if length else None,
                            response.headers.get("Last-Modified"),
                            content,
                        )
                    if status == 404:
                        return _Answer(status, None, None, b"")
                    problem = f"mã {status}"
                    if status < 500:
                        break
            except httpx.TransportError as error:
                problem = f"{type(error).__name__}: {error}"
        raise _DownloadError(f"Không lấy được {url} ({problem}). {_MANUAL_HINT}")
