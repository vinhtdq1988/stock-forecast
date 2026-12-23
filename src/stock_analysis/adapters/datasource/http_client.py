"""Máy khách HTTP dùng chung cho mọi nguồn API (FR-020).

- Giới hạn tần suất: tối đa `requests_per_minute` yêu cầu mỗi phút (mỗi yêu cầu cách nhau ít nhất
  `60 / requests_per_minute` giây, tính cả các lần thử lại).
- Thử lại lỗi tạm thời (hết giờ, lỗi mạng, 429, 5xx) tối đa `max_attempts` lần, chờ tăng dần:
  `backoff_base_seconds × 2^(lần-1)` cộng nhiễu ngẫu nhiên.
- Lỗi vĩnh viễn (4xx khác) không thử lại. 403 (nguồn từ chối) dừng ngay.
- `User-Agent` chung chung `stock-analysis`; không gửi thông tin nào về người dùng.
- Mỗi lần gọi thành công có một dòng log (mã, khoảng ngày, số dòng, thời gian, số lần thử).
  Log và thông báo lỗi **không** chứa địa chỉ đầy đủ hay tham số, nên không lộ khóa API.

Đồng hồ, hàm ngủ và nhiễu được đưa vào để test không phải chờ thật.
"""

import logging
import random
import time
from collections.abc import Callable, Mapping
from datetime import date
from types import TracebackType
from typing import Self

import httpx

from stock_analysis.config.schema import ApiClientConfig
from stock_analysis.core.errors import SourceDataError

logger = logging.getLogger(__name__)

USER_AGENT = "stock-analysis"
_RETRYABLE_STATUS = frozenset({429})
_REFUSED = 403


def _retryable(status: int) -> bool:
    return status in _RETRYABLE_STATUS or status >= 500


class _HideRequestLines(logging.Filter):
    """Bỏ các dòng log mức thấp của `httpx`: chúng ghi cả địa chỉ kèm tham số, kể cả khóa API."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= logging.WARNING


def _hide_request_lines() -> None:
    for name in ("httpx", "httpcore"):
        target = logging.getLogger(name)
        if not any(isinstance(item, _HideRequestLines) for item in target.filters):
            target.addFilter(_HideRequestLines())


class RateLimitedClient:
    """Bọc `httpx.Client` với giới hạn tần suất và thử lại."""

    def __init__(
        self,
        settings: ApiClientConfig,
        *,
        transport: httpx.BaseTransport | None = None,
        headers: Mapping[str, str] | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._sleep = sleep
        self._jitter = jitter
        self._interval = 60.0 / settings.requests_per_minute
        self._next_at: float | None = None
        _hide_request_lines()
        self._http = httpx.Client(
            transport=transport,
            timeout=settings.timeout_seconds,
            headers={**(headers or {}), "User-Agent": USER_AGENT},
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Đóng kết nối."""
        self._http.close()

    def _wait_for_turn(self) -> None:
        now = self._clock()
        if self._next_at is not None and now < self._next_at:
            self._sleep(self._next_at - now)
            now = self._clock()
        self._next_at = now + self._interval

    def _backoff(self, attempt: int) -> float:
        base = self._settings.backoff_base_seconds
        return base * 2 ** (attempt - 1) + self._jitter() * base

    def get(
        self,
        url: str,
        *,
        symbol: str,
        start: date,
        end: date,
        rows: Callable[[httpx.Response], int],
        params: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        """Gọi `url` cho `symbol` trong khoảng `start`–`end`; `rows` đếm số dòng để ghi log.

        Lỗi nêu mã, khoảng ngày và số lần thử, không nêu địa chỉ hay tham số.
        """
        where = f"{symbol} {start} đến {end}"
        started = self._clock()
        attempts = self._settings.max_attempts
        reason = ""
        for attempt in range(1, attempts + 1):
            self._wait_for_turn()
            try:
                response = self._http.get(url, params=params)
            except httpx.TransportError as error:
                reason = f"lỗi kết nối ({type(error).__name__})"
            else:
                status = response.status_code
                if response.is_success:
                    self._log_call(symbol, start, end, rows(response), started, attempt)
                    return response
                if status == _REFUSED:
                    raise SourceDataError(
                        f"Nguồn từ chối truy cập (HTTP 403) khi lấy {where}; dừng, không thử lại",
                        symbol=symbol,
                    )
                if not _retryable(status):
                    raise SourceDataError(
                        f"Nguồn trả HTTP {status} khi lấy {where}; không thử lại", symbol=symbol
                    )
                reason = f"HTTP {status}"
            logger.warning(
                "gọi API lỗi tạm thời",
                extra={
                    "event": "api_retry",
                    "api_symbol": symbol,
                    "api_from": start.isoformat(),
                    "api_to": end.isoformat(),
                    "attempts": attempt,
                    "reason": reason,
                },
            )
            if attempt < attempts:
                self._sleep(self._backoff(attempt))
        raise SourceDataError(
            f"Không lấy được {where} sau {attempts} lần thử: {reason}", symbol=symbol
        )

    def _log_call(
        self, symbol: str, start: date, end: date, count: int, started: float, attempts: int
    ) -> None:
        logger.info(
            "gọi API xong",
            extra={
                "event": "api_call",
                "api_symbol": symbol,
                "api_from": start.isoformat(),
                "api_to": end.isoformat(),
                "rows": count,
                "elapsed_ms": round((self._clock() - started) * 1000),
                "attempts": attempts,
            },
        )
