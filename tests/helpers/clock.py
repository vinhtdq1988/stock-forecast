"""Đồng hồ giả cho test: thời gian chỉ đổi khi test yêu cầu."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

VIETNAM = ZoneInfo("Asia/Ho_Chi_Minh")


class FakeClock:
    """Đồng hồ đứng yên; dùng `set` để đặt giờ và `advance` để tua."""

    def __init__(self, now: datetime, timezone: ZoneInfo = VIETNAM) -> None:
        self._timezone = timezone
        self.set(now)

    def now(self) -> datetime:
        """Thời điểm hiện tại, có múi giờ của đồng hồ."""
        return self._now

    def set(self, now: datetime) -> None:
        """Đặt thời điểm mới. Giờ không kèm múi giờ được hiểu theo múi giờ của đồng hồ."""
        if now.tzinfo is None:
            self._now = now.replace(tzinfo=self._timezone)
        else:
            self._now = now.astimezone(self._timezone)

    def advance(self, delta: timedelta) -> None:
        """Tua tới một khoảng thời gian. Muốn lùi giờ thì dùng `set`."""
        if delta < timedelta(0):
            raise ValueError(f"chỉ tua tới được, nhận {delta}")
        self._now += delta
