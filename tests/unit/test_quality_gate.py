"""Cổng chất lượng `gate_reasons` (FR-024): hàm thuần, số tính tay."""

from datetime import date, timedelta

from stock_analysis.config.schema import QualityGateConfig
from stock_analysis.core.models import QualityIssue, QualityRule, Severity
from stock_analysis.core.quality.gate import gate_reasons

# 30 phiên liên tiếp (bỏ qua ngày nghỉ cho gọn): 2026-11-02 + 0..29 ngày.
SESSIONS = [date(2026, 11, 2) + timedelta(days=offset) for offset in range(30)]
AS_OF = SESSIONS[-1]
SETTINGS = QualityGateConfig(
    enabled=True, lookback_sessions=20, max_error_issues=0, max_missing_rate=0.10
)
# 20 phiên cuối là SESSIONS[10:], tức từ 2026-11-12.
FIRST_IN_WINDOW = SESSIONS[10]


def issue(
    day: date, rule: QualityRule = "Q_OHLC_ORDER", severity: Severity = "ERROR"
) -> QualityIssue:
    return QualityIssue(
        symbol="VCB", date=day, rule=rule, severity=severity, message="vi phạm thử nghiệm"
    )


def test_no_issue_means_no_reason() -> None:
    assert gate_reasons([], SESSIONS, AS_OF, SETTINGS) == []


def test_warnings_alone_never_block() -> None:
    issues = [issue(SESSIONS[-2], "Q_PRICE_JUMP", "WARN"), issue(SESSIONS[-3], "Q_STALE", "INFO")]

    assert gate_reasons(issues, SESSIONS, AS_OF, SETTINGS) == []


def test_error_count_equal_to_the_limit_passes_and_above_it_is_blocked() -> None:
    lenient = SETTINGS.model_copy(update={"max_error_issues": 1})
    one = [issue(SESSIONS[-2])]
    two = [issue(SESSIONS[-2]), issue(SESSIONS[-3], "Q_NON_NEGATIVE")]

    assert gate_reasons(one, SESSIONS, AS_OF, lenient) == []
    [reason] = gate_reasons(two, SESSIONS, AS_OF, lenient)
    assert "ERROR" in reason
    assert "2" in reason
    assert SESSIONS[-3].isoformat() in reason


def test_zero_allowed_errors_blocks_on_the_first_one_and_names_rule_and_date() -> None:
    [reason] = gate_reasons([issue(SESSIONS[-5], "Q_NON_NEGATIVE")], SESSIONS, AS_OF, SETTINGS)

    assert "Q_NON_NEGATIVE" in reason
    assert SESSIONS[-5].isoformat() in reason


def test_an_error_before_the_lookback_window_is_ignored() -> None:
    before_window = issue(SESSIONS[9])
    on_the_edge = issue(FIRST_IN_WINDOW)

    assert gate_reasons([before_window], SESSIONS, AS_OF, SETTINGS) == []
    assert gate_reasons([on_the_edge], SESSIONS, AS_OF, SETTINGS) != []


def test_an_error_after_as_of_is_ignored() -> None:
    earlier = SESSIONS[:-3]
    later = issue(SESSIONS[-1])

    assert gate_reasons([later], earlier, SESSIONS[-4], SETTINGS) == []


def test_disabled_gate_never_blocks() -> None:
    off = SETTINGS.model_copy(update={"enabled": False})
    issues = [issue(SESSIONS[-2]), *[issue(day, "Q_MISSING_DAY", "WARN") for day in SESSIONS[-10:]]]

    assert gate_reasons(issues, SESSIONS, AS_OF, off) == []


def missing(days: list[date]) -> list[QualityIssue]:
    return [issue(day, "Q_MISSING_DAY", "WARN") for day in days]


def test_missing_rate_equal_to_the_limit_passes() -> None:
    # 2 phiên thiếu trên 20 phiên = 0,10 đúng bằng ngưỡng.
    assert gate_reasons(missing(SESSIONS[-4:-2]), SESSIONS, AS_OF, SETTINGS) == []


def test_missing_rate_above_the_limit_is_blocked_with_rule_dates_and_numbers() -> None:
    # 3 phiên thiếu trên 20 phiên = 0,15 > 0,10.
    days = SESSIONS[-5:-2]

    [reason] = gate_reasons(missing(days), SESSIONS, AS_OF, SETTINGS)

    assert "Q_MISSING_DAY" in reason
    assert "3/20" in reason
    assert "15%" in reason
    assert days[0].isoformat() in reason


def test_missing_days_outside_the_window_are_not_counted() -> None:
    old = missing(SESSIONS[:6])

    assert gate_reasons(old, SESSIONS, AS_OF, SETTINGS) == []


def test_a_short_history_uses_all_the_sessions_it_has() -> None:
    # Chỉ có 10 phiên: 2 phiên thiếu = 0,2 > 0,1.
    short = SESSIONS[:10]

    [reason] = gate_reasons(missing(short[3:5]), short, short[-1], SETTINGS)

    assert "2/10" in reason


def test_both_reasons_are_reported_together() -> None:
    issues = [issue(SESSIONS[-2]), *missing(SESSIONS[-6:-2])]

    reasons = gate_reasons(issues, SESSIONS, AS_OF, SETTINGS)

    assert len(reasons) == 2
