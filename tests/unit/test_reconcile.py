"""`compare`: so giá gốc và khối lượng của hai nguồn, số tính tay (FR-023)."""

from datetime import date, timedelta

import pandas as pd

from stock_analysis.config.schema import ReconcileConfig
from stock_analysis.core.reconcile import RawBar, compare, points_from_frame

DAYS = [date(2026, 12, d) for d in (1, 2, 3, 4, 7, 8, 9, 10, 11, 14)]


def series(closes: float = 100.0, volume: float = 1000.0, days: list[date] = DAYS) -> dict:
    return {day: RawBar(closes, volume) for day in days}


def settings(**changes: float) -> ReconcileConfig:
    return ReconcileConfig(**changes)  # type: ignore[arg-type]  # kwargs số cho các trường số


def test_missing_days_price_and_volume_are_counted_separately() -> None:
    a = series()
    b = series()
    del b[date(2026, 12, 3)]  # chỉ có ở a
    b[date(2026, 12, 8)] = RawBar(101.0, 1000.0)  # giá lệch 1% > 0,5%
    b[date(2026, 12, 9)] = RawBar(100.0, 1100.0)  # khối lượng lệch 10% > 5%

    result = compare(a, b, DAYS, settings())

    assert result.sessions == 10
    assert result.compared == 9
    assert (result.only_a, result.only_b) == (1, 0)
    assert result.close_mismatch == 1
    assert result.volume_mismatch == 1
    assert result.missing_rate == 0.1  # 1 / 10
    assert result.mismatch_rate == 2 / 9  # hai ngày khác nhau lệch / 9 ngày so được
    assert result.verdict == "FAIL"
    assert (result.date_from, result.date_to) == (date(2026, 12, 1), date(2026, 12, 14))


def test_a_day_only_in_b_is_counted_on_the_other_side() -> None:
    a = series()
    b = series()
    del a[date(2026, 12, 10)]

    result = compare(a, b, DAYS, settings())

    assert (result.only_a, result.only_b, result.compared) == (0, 1, 9)


def test_identical_data_passes() -> None:
    result = compare(series(), series(), DAYS, settings())

    assert result.verdict == "PASS"
    assert (result.only_a, result.only_b, result.close_mismatch, result.volume_mismatch) == (0,) * 4
    assert result.worst == ()
    assert result.median_ratio == 1.0


def test_a_difference_exactly_at_the_tolerance_is_not_a_mismatch() -> None:
    a = series()
    b = series()
    b[date(2026, 12, 1)] = RawBar(101.0, 1000.0)  # đúng 1%

    exact = compare(a, b, DAYS, settings(close_rel_tol=0.01))
    over = compare(a, b, DAYS, settings(close_rel_tol=0.009))

    assert exact.close_mismatch == 0
    assert over.close_mismatch == 1


def test_the_volume_tolerance_boundary_is_not_a_mismatch() -> None:
    a = series()
    b = series()
    b[date(2026, 12, 1)] = RawBar(100.0, 1100.0)  # đúng 10%

    assert compare(a, b, DAYS, settings(volume_rel_tol=0.1)).volume_mismatch == 0
    assert compare(a, b, DAYS, settings(volume_rel_tol=0.09)).volume_mismatch == 1


def test_a_mismatch_rate_equal_to_the_limit_passes_and_above_it_fails() -> None:
    a = series()
    one = series()
    one[date(2026, 12, 1)] = RawBar(110.0, 1000.0)
    two = dict(one)
    two[date(2026, 12, 2)] = RawBar(110.0, 1000.0)
    limit = settings(max_mismatch_rate=0.1)

    assert compare(a, one, DAYS, limit).verdict == "PASS"  # 1/10 = đúng ngưỡng
    assert compare(a, two, DAYS, limit).verdict == "FAIL"  # 2/10 vượt


def test_a_missing_rate_equal_to_the_limit_passes_and_above_it_fails() -> None:
    a = series()
    # Bỏ ngày ở giữa (không phải ngày đầu hay cuối) để khoảng chung của hai nguồn không đổi.
    one = series()
    del one[date(2026, 12, 4)]
    two = dict(one)
    del two[date(2026, 12, 7)]
    limit = settings(max_missing_rate=0.1)

    assert compare(a, one, DAYS, limit).verdict == "PASS"  # 1/10
    assert compare(a, two, DAYS, limit).verdict == "FAIL"  # 2/10


def test_no_common_range_is_no_data() -> None:
    a = series(days=DAYS[:4])
    b = series(days=DAYS[5:])

    result = compare(a, b, DAYS, settings())

    assert result.verdict == "NO_DATA"
    assert result.compared == 0


def test_an_empty_source_is_no_data() -> None:
    assert compare({}, series(), DAYS, settings()).verdict == "NO_DATA"
    assert compare(series(), {}, DAYS, settings()).verdict == "NO_DATA"


def test_days_outside_the_other_sources_range_are_not_missing() -> None:
    a = series()  # 1/12 đến 14/12
    b = series(days=DAYS[2:8])  # 3/12 đến 10/12

    result = compare(a, b, DAYS, settings())

    assert result.sessions == 6  # chỉ các phiên trong khoảng chung
    assert (result.only_a, result.only_b) == (0, 0)
    assert result.compared == 6
    assert result.verdict == "PASS"
    assert (result.date_from, result.date_to) == (date(2026, 12, 3), date(2026, 12, 10))


def test_only_the_last_window_sessions_are_compared() -> None:
    a = series()
    b = series()
    b[date(2026, 12, 2)] = RawBar(200.0, 1000.0)  # nằm ngoài cửa sổ 5 phiên cuối

    result = compare(a, b, DAYS, settings(window_sessions=5))

    assert result.sessions == 5
    assert result.date_from == date(2026, 12, 8)
    assert result.close_mismatch == 0


def test_the_worst_rows_are_capped_at_twenty_and_sorted_by_size() -> None:
    days: list[date] = []
    day = date(2026, 1, 5)
    while len(days) < 30:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    a = series(days=days)
    # 25 ngày lệch giá k% với k = 1..25; 5 ngày giống nhau.
    b = {d: RawBar(100.0 + k, 1000.0) for k, d in enumerate(days[:25], start=1)}
    b.update(series(days=days[25:]))

    result = compare(a, b, days, settings(window_sessions=30, close_rel_tol=0.0001))

    assert result.close_mismatch == 25
    assert len(result.worst) == 20
    assert result.worst[0].close_rel_diff == 0.25
    assert result.worst[-1].close_rel_diff == 0.06  # k = 6 là nhỏ nhất trong 20 dòng lớn nhất
    diffs = [row.close_rel_diff for row in result.worst]
    assert diffs == sorted(diffs, reverse=True)


def test_the_median_ratio_exposes_a_unit_mismatch() -> None:
    days = DAYS[:3]
    a = {d: RawBar(100.0, 1000.0) for d in days}
    b = {
        days[0]: RawBar(50.0, 1000.0),
        days[1]: RawBar(50.0, 1000.0),
        days[2]: RawBar(100.0, 1000.0),
    }

    result = compare(a, b, days, settings())

    assert result.median_ratio == 2.0  # trung vị của 2, 2, 1


def test_the_thresholds_used_are_kept_in_the_result() -> None:
    result = compare(series(), series(), DAYS, settings(close_rel_tol=0.01))

    assert result.thresholds == {
        "window_sessions": 20.0,
        "close_rel_tol": 0.01,
        "volume_rel_tol": 0.05,
        "max_mismatch_rate": 0.02,
        "max_missing_rate": 0.05,
    }


def frame(days: list[date], adjusted_shift: float) -> pd.DataFrame:
    """Giá gốc giống nhau; cột giá điều chỉnh khác nhau tùy nguồn."""
    return pd.DataFrame(
        {
            "date": pd.to_datetime(days),
            "close": 100.0,
            "volume": 1000.0,
            "adj_close": 90.0 + adjusted_shift,
        }
    )


def test_different_adjusted_prices_do_not_change_the_verdict() -> None:
    a = points_from_frame(frame(DAYS, adjusted_shift=0.0))
    b = points_from_frame(frame(DAYS, adjusted_shift=7.0))
    c = points_from_frame(frame(DAYS, adjusted_shift=-3.0))

    first = compare(a, b, DAYS, settings())
    second = compare(a, c, DAYS, settings())

    assert first.verdict == second.verdict == "PASS"
    assert first.close_mismatch == second.close_mismatch == 0


def test_points_from_frame_reads_only_close_and_volume() -> None:
    points = points_from_frame(frame(DAYS[:2], adjusted_shift=5.0))

    assert points == {DAYS[0]: RawBar(100.0, 1000.0), DAYS[1]: RawBar(100.0, 1000.0)}
