"""`RateLimitedClient`: giới hạn tần suất, thử lại có chờ tăng dần, dừng đúng lúc (FR-020).

Không có mạng thật: `httpx.MockTransport` và đồng hồ giả (ngủ thì đồng hồ nhảy tới).
"""

import logging
from datetime import date

import httpx
import pytest

from stock_analysis.adapters.datasource.http_client import RateLimitedClient
from stock_analysis.config.schema import ApiClientConfig
from stock_analysis.core.errors import SourceDataError

START, END = date(2024, 6, 3), date(2024, 6, 7)
SECRET = "SECRET123"
LOGGER = "stock_analysis.adapters.datasource.http_client"


class FakeTime:
    """Đồng hồ giả: `sleep` chỉ cộng thêm vào `now`."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class Server:
    """Máy chủ giả trả lần lượt các phản hồi (hoặc ném lỗi) đã định, ghi lại mọi yêu cầu."""

    def __init__(self, time: FakeTime, *replies: int | Exception) -> None:
        self.time = time
        self.replies = list(replies)
        self.requests: list[httpx.Request] = []
        self.at: list[float] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.at.append(self.time.now)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return httpx.Response(reply, json={"rows": [1, 2, 3]} if reply == 200 else {})


def make(
    *replies: int | Exception,
    per_minute: int = 60_000,
    attempts: int = 3,
) -> tuple[RateLimitedClient, Server, FakeTime]:
    time = FakeTime()
    server = Server(time, *replies)
    settings = ApiClientConfig(
        requests_per_minute=per_minute,
        max_attempts=attempts,
        backoff_base_seconds=1.0,
        timeout_seconds=5.0,
    )
    client = RateLimitedClient(
        settings,
        transport=httpx.MockTransport(server),
        clock=time.clock,
        sleep=time.sleep,
        jitter=lambda: 0.5,
    )
    return client, server, time


def rows(response: httpx.Response) -> int:
    return len(response.json()["rows"])


def fetch(client: RateLimitedClient, params: dict[str, str] | None = None) -> httpx.Response:
    return client.get(
        "https://api.example.test/bars",
        params=params,
        symbol="VNM",
        start=START,
        end=END,
        rows=rows,
    )


def test_a_rate_limited_reply_is_retried_with_a_growing_wait_plus_noise() -> None:
    client, server, time = make(429, 429, 200)

    response = fetch(client)

    assert response.status_code == 200
    assert len(server.requests) == 3
    # chờ = nền × 2^(lần-1) + nhiễu (nhiễu giả = 0,5 × nền)
    assert time.sleeps == [1.5, 2.5]


@pytest.mark.parametrize("failure", [httpx.ReadTimeout("chậm"), httpx.ConnectError("đứt")])
def test_a_timeout_or_connection_error_is_retried_then_reported(failure: Exception) -> None:
    client, server, time = make(failure)

    with pytest.raises(SourceDataError) as error:
        fetch(client)

    assert len(server.requests) == 3
    assert len(time.sleeps) == 2  # không chờ thêm sau lần cuối
    assert time.sleeps == sorted(time.sleeps)
    assert "VNM" in str(error.value)
    assert "2024-06-03" in str(error.value)
    assert "2024-06-07" in str(error.value)
    assert "3 lần" in str(error.value)


def test_a_server_error_is_retried() -> None:
    client, server, _ = make(503, 200)

    assert fetch(client).status_code == 200
    assert len(server.requests) == 2


def test_running_out_of_attempts_names_the_code_and_the_range() -> None:
    client, server, _ = make(429, attempts=2)

    with pytest.raises(SourceDataError) as error:
        fetch(client)

    assert len(server.requests) == 2
    assert "429" in str(error.value)
    assert "VNM" in str(error.value)
    assert "2024-06-03" in str(error.value)


def test_another_client_error_is_not_retried() -> None:
    client, server, time = make(404)

    with pytest.raises(SourceDataError, match="404"):
        fetch(client)

    assert len(server.requests) == 1
    assert time.sleeps == []


def test_a_refusal_stops_at_once_even_with_attempts_left() -> None:
    client, server, time = make(403, attempts=5)

    with pytest.raises(SourceDataError, match="403"):
        fetch(client)

    assert len(server.requests) == 1
    assert time.sleeps == []


def test_requests_are_spaced_to_stay_within_the_limit_per_minute() -> None:
    client, server, _ = make(200, per_minute=60)

    for _ in range(4):
        fetch(client)

    assert server.at == [0.0, 1.0, 2.0, 3.0]


def test_a_retry_also_counts_against_the_limit() -> None:
    client, server, _ = make(500, 200, per_minute=30, attempts=2)

    fetch(client)

    gaps = [later - earlier for earlier, later in zip(server.at, server.at[1:], strict=False)]
    assert all(gap >= 2.0 for gap in gaps)  # 30 yêu cầu mỗi phút = 2 giây mỗi yêu cầu


def test_the_user_agent_is_generic() -> None:
    client, server, _ = make(200)

    fetch(client)

    assert server.requests[0].headers["user-agent"] == "stock-analysis"


def test_every_call_is_logged_with_symbol_range_rows_time_and_attempts(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, _, _ = make(429, 200)

    with caplog.at_level(logging.INFO, logger=LOGGER):
        fetch(client)

    (record,) = [r for r in caplog.records if getattr(r, "event", "") == "api_call"]
    assert record.__dict__["api_symbol"] == "VNM"
    assert (record.__dict__["api_from"], record.__dict__["api_to"]) == ("2024-06-03", "2024-06-07")
    assert record.__dict__["rows"] == 3
    assert record.__dict__["attempts"] == 2
    assert record.__dict__["elapsed_ms"] >= 0


@pytest.mark.parametrize("replies", [(200,), (500,), (httpx.ReadTimeout("chậm"),), (403,)])
def test_the_api_key_never_reaches_the_log_or_the_error(
    replies: tuple[int | Exception, ...], caplog: pytest.LogCaptureFixture
) -> None:
    client, _, _ = make(*replies)
    caught: list[str] = []

    def call() -> None:
        try:
            fetch(client, {"apikey": SECRET})
        except SourceDataError as error:
            caught.append(str(error))

    with caplog.at_level(logging.DEBUG):
        call()

    assert SECRET not in caplog.text
    assert all(SECRET not in text for text in caught)


def test_the_client_can_be_used_as_a_context_manager() -> None:
    client, _, _ = make(200)

    with client as opened:
        assert fetch(opened).status_code == 200


def test_the_hook_that_counts_rows_receives_the_response() -> None:
    client, _, _ = make(200)
    seen: list[int] = []

    def counting(response: httpx.Response) -> int:
        seen.append(response.status_code)
        return 7

    client.get("https://api.example.test/bars", symbol="VNM", start=START, end=END, rows=counting)

    assert seen == [200]
