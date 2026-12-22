"""Port `Remote`: cách duy nhất để công cụ triển khai nói chuyện với máy chủ.

Test dùng `Remote` giả (`tests/helpers/fake_remote.py`); chỉ `paramiko_remote.py` dùng SSH thật.
"""

from dataclasses import dataclass
from typing import Protocol

from stock_analysis.core.errors import StockAnalysisError

# Chỉ có trong thông báo gửi người vận hành; không bao giờ là địa chỉ hay tên người dùng thật.
SERVER = "máy chủ"


class DeployError(StockAnalysisError):
    """Việc triển khai dừng lại. Thông báo chỉ gọi nơi đích là “máy chủ”."""


@dataclass(frozen=True)
class CommandOutput:
    """Kết quả một lệnh chạy trên máy chủ."""

    command: str
    exit_code: int
    stdout: str = ""
    stderr: str = ""

    @property
    def ok(self) -> bool:
        return self.exit_code == 0


class Remote(Protocol):
    """Một phiên làm việc với máy chủ."""

    def run(self, command: str, *, timeout: float | None = None) -> CommandOutput:
        """Chạy một lệnh. Lệnh thoát với mã khác 0 **không** ném lỗi: người gọi tự xét `ok`."""
        ...

    def put(self, data: bytes, path: str, *, mode: int = 0o644) -> None:
        """Ghi `data` vào `path` trên máy chủ. `mode` có hiệu lực trước khi nội dung được ghi."""
        ...

    def close(self) -> None:
        """Đóng kết nối."""
        ...


def privilege_prefix(remote: Remote) -> str:
    """Tiền tố cho lệnh cần quyền root: rỗng nếu đang là root, nếu không thì `sudo -n `.

    `-n` để `sudo` không bao giờ hỏi mật khẩu: người dùng không có `sudo` không cần mật khẩu sẽ
    thấy lệnh lỗi rõ ràng thay vì treo.
    """
    done = remote.run("id -u")
    return "" if done.ok and done.stdout.strip() == "0" else "sudo -n "


def require(done: CommandOutput, what: str) -> CommandOutput:
    """Lệnh phải thành công, nếu không thì dừng với lý do (chỉ phần cuối đầu ra, không cả lệnh)."""
    if done.ok:
        return done
    detail = (done.stderr or done.stdout).strip().splitlines()
    tail = detail[-1] if detail else f"mã thoát {done.exit_code}"
    raise DeployError(f"Không {what} được trên {SERVER}: {tail}")
