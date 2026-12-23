"""Cổng chất lượng chặn phân tích (FR-024): hàm thuần, không đọc cơ sở dữ liệu hay mạng.

Mã bị chặn khi trong `lookback_sessions` phiên cuối (tính đến `as_of`) có nhiều lỗi mức `ERROR`
hơn `max_error_issues`, hoặc tỷ lệ phiên thiếu (`Q_MISSING_DAY`) vượt `max_missing_rate`. Vấn đề
có ngày sau `as_of` bị bỏ qua để dựng lại cho cùng kết quả (constitution I).
"""

from collections.abc import Sequence
from datetime import date

from stock_analysis.config.schema import QualityGateConfig
from stock_analysis.core.models import QualityIssue

# Số ví dụ nêu trong lý do, đủ để người đọc tìm ra chỗ sai mà không làm câu quá dài.
_EXAMPLES = 3


def _window(sessions: Sequence[date], as_of: date, size: int) -> list[date]:
    return sorted(day for day in set(sessions) if day <= as_of)[-size:]


def gate_reasons(
    issues: Sequence[QualityIssue],
    sessions: Sequence[date],
    as_of: date,
    settings: QualityGateConfig,
) -> list[str]:
    """Lý do mã bị chặn; danh sách rỗng nghĩa là được qua.

    `sessions` là các phiên giao dịch của mã (đã biết tới `as_of`). Mỗi lý do nêu quy tắc, ngày
    và số liệu.
    """
    if not settings.enabled:
        return []
    window = _window(sessions, as_of, settings.lookback_sessions)
    if not window:
        return []
    start = window[0]
    inside = [issue for issue in issues if start <= issue.date <= as_of]
    reasons = []

    errors = sorted((issue for issue in inside if issue.severity == "ERROR"), key=_by_date)
    if len(errors) > settings.max_error_issues:
        examples = "; ".join(f"{issue.rule} ngày {issue.date}" for issue in errors[:_EXAMPLES])
        reasons.append(
            f"Có {len(errors)} lỗi mức ERROR trong {len(window)} phiên cuối "
            f"(cho phép {settings.max_error_issues}): {examples}"
        )

    missing = sorted({issue.date for issue in inside if issue.rule == "Q_MISSING_DAY"})
    rate = len(missing) / len(window)
    if rate > settings.max_missing_rate:
        reasons.append(
            f"Q_MISSING_DAY: thiếu {len(missing)}/{len(window)} phiên ({rate:.0%}), vượt mức cho "
            f"phép {settings.max_missing_rate:.0%}; sớm nhất ngày {missing[0]}"
        )
    return reasons


def _by_date(issue: QualityIssue) -> tuple[date, str]:
    return issue.date, issue.rule
