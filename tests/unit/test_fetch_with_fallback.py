"""`fetch_with_fallback`: nguồn `failed` thì thử nguồn kế; `not_published` thì chờ (FR-021)."""

from datetime import date
from pathlib import Path
from typing import cast

import pytest

from stock_analysis.core.models import FetchResult, RawFile, RawFileSet
from stock_analysis.core.ports import MarketDataSource
from stock_analysis.pipeline.ingest import FallbackFetch, FetchAttempt, fetch_with_fallback

SESSION = date(2024, 6, 28)


def a_file(source: str) -> RawFile:
    return RawFile(
        file_id=f"{source}-raw",
        source=source,
        dataset="raw",
        file_date=SESSION,
        sha256="0" * 64,
        path=str(Path("raw") / f"{source}.csv"),
        size_bytes=1,
        fetched_at="2024-06-28T22:00:00+07:00",  # type: ignore[arg-type]  # pydantic đổi chuỗi
        origin="download",
    )


class Stub:
    """Nguồn giả chỉ có `id` và `fetch`; ghi lại số lần được gọi."""

    def __init__(self, source_id: str, result: FetchResult | Exception) -> None:
        self.id = source_id
        self._result = result
        self.calls: list[date] = []

    def fetch(self, session: date) -> FetchResult:
        self.calls.append(session)
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def ask(*stubs: Stub) -> FallbackFetch:
    """Điều phối chỉ cần `id` và `fetch`, nên nguồn giả không cần đủ cổng `MarketDataSource`."""
    return fetch_with_fallback(cast("list[MarketDataSource]", list(stubs)), SESSION)


def ready(source: str) -> FetchResult:
    return FetchResult(status="ready", files=RawFileSet(raw=a_file(source)))


def failed(reason: str) -> FetchResult:
    return FetchResult(status="failed", reason=reason)


def not_published() -> FetchResult:
    return FetchResult(status="not_published", reason="Chưa có file")


def test_the_first_source_that_is_ready_is_used_and_the_rest_are_not_asked() -> None:
    first, second = Stub("cafef", ready("cafef")), Stub("backup", ready("backup"))

    found = ask(first, second)

    assert found.source is first
    assert found.result.status == "ready"
    assert found.attempts == (FetchAttempt("cafef", "ready", None),)
    assert second.calls == []


def test_a_failed_source_hands_over_to_the_next_one_in_the_given_order() -> None:
    first = Stub("cafef", failed("HTTP 503"))
    second = Stub("backup", ready("backup"))
    third = Stub("other", ready("other"))

    found = ask(first, second, third)

    assert found.source is second
    assert found.result.files is not None
    assert found.result.files.raw is not None
    assert found.result.files.raw.source == "backup"
    assert found.attempts == (
        FetchAttempt("cafef", "failed", "HTTP 503"),
        FetchAttempt("backup", "ready", None),
    )
    assert third.calls == []


def test_a_source_that_raises_counts_as_failed() -> None:
    first = Stub("cafef", RuntimeError("mất mạng"))
    second = Stub("backup", ready("backup"))

    found = ask(first, second)

    assert found.source is second
    [attempt, _] = found.attempts
    assert (attempt.source_id, attempt.status) == ("cafef", "failed")
    assert attempt.reason is not None
    assert "mất mạng" in attempt.reason


def test_not_published_waits_and_does_not_switch_source() -> None:
    first, second = Stub("cafef", not_published()), Stub("backup", ready("backup"))

    found = ask(first, second)

    assert found.source is None
    assert found.result.status == "not_published"
    assert found.attempts == (FetchAttempt("cafef", "not_published", "Chưa có file"),)
    assert second.calls == []


def test_every_source_failing_reports_each_reason() -> None:
    first, second = Stub("cafef", failed("HTTP 503")), Stub("backup", failed("hết hạn mức"))

    found = ask(first, second)

    assert found.source is None
    assert found.result.status == "failed"
    assert found.result.reason is not None
    assert "cafef: HTTP 503" in found.result.reason
    assert "backup: hết hạn mức" in found.result.reason
    assert [a.source_id for a in found.attempts] == ["cafef", "backup"]


def test_a_not_published_source_after_a_failed_one_still_waits() -> None:
    first, second = Stub("cafef", failed("HTTP 503")), Stub("backup", not_published())

    found = ask(first, second)

    assert found.result.status == "not_published"
    assert [a.status for a in found.attempts] == ["failed", "not_published"]


def test_no_source_at_all_is_a_programming_error() -> None:
    with pytest.raises(ValueError, match="ít nhất một nguồn"):
        fetch_with_fallback([], SESSION)
