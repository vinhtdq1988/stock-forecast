"""`Clock` thật: giờ hệ thống theo múi giờ trong cấu hình."""

from datetime import datetime
from zoneinfo import ZoneInfo


class SystemClock:
    """Đồng hồ thật, trả giờ hiện tại theo múi giờ trong cấu hình."""

    def __init__(self, timezone: str) -> None:
        self._timezone = ZoneInfo(timezone)

    def now(self) -> datetime:
        return datetime.now(self._timezone)
