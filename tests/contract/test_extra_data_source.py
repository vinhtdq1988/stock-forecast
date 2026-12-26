"""Hợp đồng của `ExtraDataSource`, kiểm bằng phản hồi mẫu (spec 003, US4).

Chưa có nguồn miễn phí nào được xác nhận (`specs/003-ml-ensemble-promotion/research.md`), nên hiện
chỉ có nguồn mẫu của test. Adapter thật phải thêm một dòng vào `SOURCES`.
"""

import json
from collections.abc import Callable
from datetime import date

import pytest

from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.extra_data import ExtraBatch, QuarterReport
from stock_analysis.core.ports import ExtraDataSource
from tests.helpers.extra_data import SampleSource

ROW = {
    "symbol": "MBB",
    "quarter": "2023Q4",
    "published": "2024-01-30",
    "net_profit": 10,
    "equity": 100,
}
SOURCES: dict[str, Callable[..., ExtraDataSource]] = {"sample": SampleSource}


@pytest.fixture(params=SOURCES)
def build(request: pytest.FixtureRequest) -> Callable[..., ExtraDataSource]:
    return SOURCES[request.param]


def fetch(source: ExtraDataSource) -> ExtraBatch:
    return source.fetch(["MBB"], date(2024, 1, 1), date(2024, 6, 28))


def response(*rows: dict[str, object]) -> str:
    return json.dumps({"quarters": rows})


def test_a_good_response_is_read_with_its_publication_date(
    build: Callable[..., ExtraDataSource],
) -> None:
    batch = fetch(build(response(ROW, {**ROW, "symbol": "XYZ"})))

    expected = QuarterReport("MBB", "2023Q4", date(2024, 1, 30), net_profit=10.0, equity=100.0)
    assert batch == ExtraBatch(reports=(expected,))


def test_a_missing_publication_date_is_kept_empty_not_guessed(
    build: Callable[..., ExtraDataSource],
) -> None:
    [report] = fetch(build(response({**ROW, "published": None}))).reports

    assert report.report_date is None


def test_a_row_with_a_missing_or_wrong_field_is_reported_and_the_rest_is_kept(
    build: Callable[..., ExtraDataSource],
) -> None:
    missing = {name: value for name, value in ROW.items() if name != "equity"}

    batch = fetch(build(response(missing, {**ROW, "net_profit": "?"}, ROW)))

    assert len(batch.reports) == 1
    assert len(batch.problems) == 2
    assert all("MBB" in text for text in batch.problems)


def test_a_malformed_response_or_a_refused_request_is_a_source_error(
    build: Callable[..., ExtraDataSource],
) -> None:
    with pytest.raises(SourceDataError):
        fetch(build("<html>"))
    with pytest.raises(SourceDataError, match="403"):
        fetch(build("", status=403))
