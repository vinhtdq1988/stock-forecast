"""Xác thực của dashboard: băm mật khẩu và khóa API, token phiên, giới hạn đăng nhập sai.

Đây là nơi **duy nhất** biết cách băm (constitution: bí mật chỉ nằm ở biến môi trường, dưới dạng
bản băm). Mật khẩu, khóa API và khóa ký không bao giờ được ghi vào log, thông báo lỗi hay cấu hình.

- Bản băm: `scrypt$<n>$<r>$<p>$<muối base64>$<băm base64>`, muối ngẫu nhiên cho mỗi lần băm.
- So sánh luôn bằng `hmac.compare_digest` (hằng thời gian).
- Token phiên: `<phần thân base64url>.<chữ ký HMAC-SHA256 base64url>`; thân chỉ có tên người dùng
  và hạn.
"""

import base64
import binascii
import hashlib
import hmac
import json
import secrets
from collections import deque
from collections.abc import Callable
from datetime import datetime, timedelta

_SCHEME = "scrypt"
_N, _R, _P = 2**14, 8, 1
_SALT_BYTES, _KEY_BYTES = 16, 32
# Chặn bản băm giả đòi bộ nhớ hoặc thời gian lớn bất thường.
_MAX_N, _MAX_R, _MAX_P = 2**20, 16, 4
_MAX_MEMORY = 256 * 1024 * 1024
_API_KEY_BYTES = 32


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"), validate=True)


def _scrypt(secret: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        secret.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=_KEY_BYTES, maxmem=_MAX_MEMORY
    )


def hash_password(password: str) -> str:
    """Bản băm `scrypt` của `password` (hoặc của một khóa API), với muối ngẫu nhiên."""
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = _scrypt(password, salt, _N, _R, _P)
    return f"{_SCHEME}${_N}${_R}${_P}${_b64(salt)}${_b64(digest)}"


def _parse(stored: str) -> tuple[int, int, int, bytes, bytes] | None:
    """`(n, r, p, muối, băm)`, hoặc `None` khi bản băm hỏng định dạng hay đòi quá nhiều bộ nhớ."""
    try:
        scheme, n_text, r_text, p_text, salt_text, digest_text = stored.split("$")
        n, r, p = int(n_text), int(r_text), int(p_text)
        salt, expected = _unb64(salt_text), _unb64(digest_text)
    except (ValueError, binascii.Error):
        return None
    if (
        scheme != _SCHEME
        or not (1 < n <= _MAX_N and n & (n - 1) == 0)
        or not (1 <= r <= _MAX_R)
        or not (1 <= p <= _MAX_P)
        or not salt
        or len(expected) != _KEY_BYTES
    ):
        return None
    return n, r, p, salt, expected


def is_hash(stored: str) -> bool:
    """`stored` có đúng dạng bản băm mà `hash_password` tạo ra không."""
    return _parse(stored) is not None


def verify_password(password: str, stored: str) -> bool:
    """Mật khẩu có khớp bản băm không. Bản băm hỏng định dạng thì trả `False`, không ném lỗi."""
    parsed = _parse(stored)
    if parsed is None:
        return False
    n, r, p, salt, expected = parsed
    try:
        actual = _scrypt(password, salt, n, r, p)
    except (ValueError, MemoryError):
        return False
    return hmac.compare_digest(actual, expected)


def verify_login(user: str, password: str, *, expected_user: str, stored: str) -> bool:
    """Đúng cả tên và mật khẩu. Luôn băm mật khẩu, kể cả khi sai tên, để thời gian trả lời không
    cho biết tên nào có thật."""
    same_user = hmac.compare_digest(user.encode("utf-8"), expected_user.encode("utf-8"))
    return verify_password(password, stored) and same_user


def new_api_key() -> str:
    """Khóa API ngẫu nhiên, đủ dài để không đoán được."""
    return secrets.token_urlsafe(_API_KEY_BYTES)


def verify_api_key(key: str, stored: str) -> bool:
    """Khóa API có khớp bản băm đã lưu không (cùng định dạng với mật khẩu)."""
    return verify_password(key, stored)


# --- token phiên ------------------------------------------------------------------------------


def _urlsafe(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _from_urlsafe(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(body: str, secret: str) -> str:
    mac = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256)
    return _urlsafe(mac.digest())


def create_session(user: str, secret: str, *, now: datetime, hours: int) -> str:
    """Token phiên cho `user`, hết hạn sau `hours` giờ kể từ `now`."""
    if not secret:
        raise ValueError("Thiếu khóa ký phiên")
    expires = int((now + timedelta(hours=hours)).timestamp())
    body = _urlsafe(json.dumps({"user": user, "exp": expires}, separators=(",", ":")).encode())
    return f"{body}.{_sign(body, secret)}"


def verify_session(token: str, secret: str, *, now: datetime) -> str | None:
    """Tên người dùng nếu token đúng chữ ký và chưa hết hạn, ngược lại `None`."""
    if not secret:
        return None
    body, separator, signature = token.partition(".")
    if not separator or not body or not signature:
        return None
    if not hmac.compare_digest(_sign(body, secret), signature):
        return None
    try:
        claims = json.loads(_from_urlsafe(body))
        user, expires = claims["user"], claims["exp"]
    except (ValueError, KeyError, TypeError, binascii.Error):
        return None
    if not isinstance(user, str) or not isinstance(expires, int) or now.timestamp() > expires:
        return None
    return user


# --- giới hạn đăng nhập sai -------------------------------------------------------------------


class LoginLimiter:
    """Chặn một máy sau `max_attempts` lần đăng nhập sai trong cửa sổ trượt `window`.

    Đăng nhập đúng không bị tính và xóa các lần sai trước đó. Đồng hồ được tiêm vào để test.
    """

    def __init__(
        self, *, max_attempts: int, window: timedelta, now: Callable[[], datetime]
    ) -> None:
        self._max = max_attempts
        self._window = window
        self._now = now
        self._failures: dict[str, deque[datetime]] = {}

    def _recent(self, client: str) -> deque[datetime]:
        failures = self._failures.get(client)
        if failures is None:
            return deque()
        cutoff = self._now() - self._window
        while failures and failures[0] <= cutoff:
            failures.popleft()
        if not failures:
            del self._failures[client]
        return failures

    def blocked(self, client: str) -> bool:
        return len(self._recent(client)) >= self._max

    def record_failure(self, client: str) -> None:
        self._forget_old()
        self._failures.setdefault(client, deque()).append(self._now())

    def record_success(self, client: str) -> None:
        self._failures.pop(client, None)

    def _forget_old(self) -> None:
        """Bỏ các máy đã hết cửa sổ để bộ nhớ không phình mãi."""
        for client in list(self._failures):
            self._recent(client)

    def tracked_clients(self) -> int:
        """Số máy đang có lần sai còn trong cửa sổ."""
        self._forget_old()
        return len(self._failures)
