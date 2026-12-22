"""Các lỗi của dự án. Mỗi lỗi mang theo ngữ cảnh để biết sửa ở đâu: mã, ngày, bước."""

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass


class StockAnalysisError(Exception):
    """Gốc của mọi lỗi do chương trình chủ động báo."""

    def __init__(
        self,
        message: str,
        *,
        symbol: str | None = None,
        date: dt.date | None = None,
        step: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.symbol = symbol
        self.date = date
        self.step = step

    def __str__(self) -> str:
        context = [
            f"{name}={value}"
            for name, value in (("symbol", self.symbol), ("date", self.date), ("step", self.step))
            if value is not None
        ]
        return f"{self.message} [{', '.join(context)}]" if context else self.message


@dataclass(frozen=True)
class ConfigIssue:
    """Một chỗ sai trong cấu hình: đường dẫn khóa (ví dụ `labels.k`) và lý do."""

    path: str
    reason: str


class ConfigError(StockAnalysisError):
    """Cấu hình hoặc tham số sai. Lệnh dừng với mã thoát 2."""

    def __init__(self, message: str, issues: Sequence[ConfigIssue] = ()) -> None:
        lines = [message, *(f"  {issue.path}: {issue.reason}" for issue in issues)]
        super().__init__("\n".join(lines))
        self.issues = tuple(issues)


class CalendarRangeError(ConfigError):
    """Hỏi một ngày nằm ngoài khoảng mà file lịch nghỉ phủ tới."""


class SourceDataError(StockAnalysisError):
    """File hoặc phản hồi từ nguồn dữ liệu không dùng được."""


class LookAheadError(StockAnalysisError):
    """Đọc dữ liệu sau ngày đang phân tích."""


class LockedError(StockAnalysisError):
    """Việc này đang được một tiến trình khác làm."""


class BackupError(StockAnalysisError):
    """Sao lưu, khôi phục hoặc kiểm tra kho sao lưu không làm được."""
