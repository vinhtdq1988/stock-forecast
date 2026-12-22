"""`Remote` thật bằng SSH (thư viện `paramiko`), cổng 22. Đây là file duy nhất biết tới SSH.

`paramiko` được nhập **chậm** (trong hàm) nên test và phần còn lại của ứng dụng không cần thư viện
này. Khóa máy chủ lần đầu được ghi vào `~/.stock-analysis/known_hosts` kèm cảnh báo; lần sau mà khóa
khác thì dừng (chống kẻ đứng giữa). Địa chỉ máy chủ trong file đó được băm, không ghi nguyên văn.

Mọi lỗi kết nối được đổi thành `DeployError` **không mang theo thông báo gốc** của thư viện, vì
thông báo đó thường chứa địa chỉ máy chủ (FR-009).
"""

import base64
import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from stock_analysis.ops.deploy.remote import SERVER, CommandOutput, DeployError
from stock_analysis.ops.deploy.settings import DeploySettings

SSH_PORT = 22
CONNECT_TIMEOUT = 30.0
_POLL_SECONDS = 0.05
_CHUNK = 65536
KNOWN_HOSTS = Path.home() / ".stock-analysis" / "known_hosts"


@dataclass(frozen=True)
class HostKeyResult:
    """`recorded`: đây là lần đầu thấy máy chủ nên khóa vừa được ghi lại."""

    recorded: bool
    fingerprint: str


def fingerprint(key_base64: str) -> str:
    """Dấu vân tay kiểu OpenSSH: `SHA256:` và băm của khóa, base64 không có `=` ở cuối."""
    digest = hashlib.sha256(base64.b64decode(key_base64)).digest()
    return "SHA256:" + base64.b64encode(digest).decode("ascii").rstrip("=")


def _host_id(host: str) -> str:
    return "sha256:" + hashlib.sha256(host.encode("utf-8")).hexdigest()


def verify_host_key(path: Path, host: str, key_type: str, key_base64: str) -> HostKeyResult:
    """Lần đầu: ghi khóa. Lần sau: cùng khóa thì qua, khác khóa thì `DeployError`."""
    host_id = _host_id(host)
    known: tuple[str, str] | None = None
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] == host_id:
                known = (parts[1], parts[2])
                break
    if known is None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"{host_id} {key_type} {key_base64}\n")
        return HostKeyResult(recorded=True, fingerprint=fingerprint(key_base64))
    if known == (key_type, key_base64):
        return HostKeyResult(recorded=False, fingerprint=fingerprint(key_base64))
    raise DeployError(
        f"Khóa của {SERVER} khác với khóa đã ghi ở lần kết nối đầu "
        f"(đã ghi {fingerprint(known[1])}, nay là {fingerprint(key_base64)}). "
        "Có thể máy chủ vừa được dựng lại, hoặc có người đứng giữa đường truyền. "
        f"Hãy xác minh, rồi chỉ khi chắc chắn mới xóa dòng của máy chủ trong {path}"
    )


def _make_policy(
    paramiko: Any, known_hosts: Path, on_new_host: Callable[[str], None] | None
) -> Any:
    """Chính sách khóa máy chủ của paramiko, gọi `verify_host_key`."""

    class Policy(paramiko.MissingHostKeyPolicy):
        """Gặp máy chủ lạ thì ghi khóa (lần đầu) hoặc từ chối (khóa khác lần trước)."""

        def missing_host_key(self, client: Any, hostname: str, key: Any) -> None:
            result = verify_host_key(known_hosts, hostname, key.get_name(), key.get_base64())
            if result.recorded and on_new_host is not None:
                on_new_host(result.fingerprint)

    return Policy()


class ParamikoRemote:
    """Một kết nối SSH. Đăng nhập bằng mật khẩu, hoặc bằng khóa nếu có `key_filename`."""

    def __init__(
        self,
        settings: DeploySettings,
        *,
        known_hosts: Path = KNOWN_HOSTS,
        key_filename: str | None = None,
        on_new_host: Callable[[str], None] | None = None,
    ) -> None:
        try:
            import paramiko  # nhập chậm: chỉ máy người vận hành mới cần
        except ImportError as error:
            raise DeployError(
                "Chưa cài thư viện SSH (paramiko). Chạy `uv sync --group deploy` rồi thử lại"
            ) from error
        self._paramiko = paramiko
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(_make_policy(paramiko, known_hosts, on_new_host))
        try:
            if key_filename is None:
                client.connect(
                    settings.host,
                    port=SSH_PORT,
                    username=settings.user,
                    password=settings.password,
                    look_for_keys=False,
                    allow_agent=False,
                    timeout=CONNECT_TIMEOUT,
                )
            else:
                client.connect(
                    settings.host,
                    port=SSH_PORT,
                    username=settings.user,
                    key_filename=key_filename,
                    look_for_keys=False,
                    allow_agent=False,
                    timeout=CONNECT_TIMEOUT,
                )
        except DeployError:
            client.close()
            raise
        except paramiko.AuthenticationException as error:
            client.close()
            raise DeployError(
                f"Đăng nhập vào {SERVER} không thành công (sai người dùng, mật khẩu hoặc khóa)"
            ) from error
        except Exception as error:
            # Lỗi nào của thư viện cũng phải được che: thông báo gốc thường chứa địa chỉ máy chủ.
            client.close()
            raise DeployError(
                f"Không kết nối được tới {SERVER} ({type(error).__name__})"
            ) from error
        self._client = client

    def run(self, command: str, *, timeout: float | None = None) -> CommandOutput:
        deadline = None if timeout is None else time.monotonic() + timeout
        transport = self._client.get_transport()
        channel = transport.open_session()
        channel.exec_command(command)
        out = bytearray()
        err = bytearray()
        while True:
            moved = False
            if channel.recv_ready():
                out += channel.recv(_CHUNK)
                moved = True
            if channel.recv_stderr_ready():
                err += channel.recv_stderr(_CHUNK)
                moved = True
            if moved:
                continue
            if channel.exit_status_ready():
                break
            if deadline is not None and time.monotonic() > deadline:
                channel.close()
                raise DeployError(f"Một lệnh trên {SERVER} chạy quá {timeout:.0f} giây nên bị dừng")
            time.sleep(_POLL_SECONDS)
        while channel.recv_ready():
            out += channel.recv(_CHUNK)
        while channel.recv_stderr_ready():
            err += channel.recv_stderr(_CHUNK)
        code = channel.recv_exit_status()
        channel.close()
        return CommandOutput(
            command,
            code,
            out.decode("utf-8", errors="replace"),
            err.decode("utf-8", errors="replace"),
        )

    def put(self, data: bytes, path: str, *, mode: int = 0o644) -> None:
        sftp = self._client.open_sftp()
        try:
            handle = sftp.open(path, "wb")
            try:
                # Đặt quyền khi file còn rỗng, để nội dung bí mật không có lúc nào bị đọc rộng hơn.
                sftp.chmod(path, mode)
                handle.write(data)
            finally:
                handle.close()
        finally:
            sftp.close()

    def close(self) -> None:
        self._client.close()
