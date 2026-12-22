"""Gia cố máy chủ: chỉ đăng nhập bằng khóa SSH, tường lửa chỉ mở cổng 22, fail2ban.

Rủi ro lớn nhất là tắt mật khẩu khi khóa chưa dùng được: người vận hành mất quyền vào máy chủ. Vì
vậy thứ tự bắt buộc, và bước nào lỗi thì **dừng, không tắt mật khẩu**:

1. cài khóa công khai
2. đăng nhập thử bằng khóa ở **một kết nối mới**
3. ghi cấu hình sshd tắt mật khẩu
4. `sshd -t` (lỗi thì gỡ cấu hình, không nạp lại)
5. nạp lại sshd, rồi đăng nhập thử bằng khóa lần nữa (lỗi thì hoàn lại cấu hình)
6. `ufw`: mở cổng 22 **rồi mới** bật
7. cài fail2ban

Kết nối cũ (đăng nhập bằng mật khẩu) giữ nguyên tới khi xong, nên luôn còn đường quay lại.
"""

import shlex
from collections.abc import Callable

from stock_analysis.ops.deploy.remote import SERVER, DeployError, Remote, privilege_prefix, require

SSHD_CONFIG = "/etc/ssh/sshd_config.d/00-stock-analysis-hardening.conf"
_STAGED_CONFIG = "/tmp/stock-analysis-sshd.conf"
_NONINTERACTIVE = "env DEBIAN_FRONTEND=noninteractive"
_KEY_TYPES = ("ssh-", "ecdsa-", "sk-")

# Tên bắt đầu bằng `00-` để được đọc trước `50-cloud-init.conf`: sshd lấy giá trị đầu tiên đọc
# được, mà cloud-init có thể bật lại đăng nhập bằng mật khẩu.
SSHD_CONFIG_TEXT = """\
# Do scripts/deploy.py --harden ghi. Gỡ file này rồi `systemctl reload ssh` để cho phép lại
# đăng nhập bằng mật khẩu.
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
"""

KeyLogin = Callable[[], Remote]

STEP_KEY = "cài khóa công khai"
STEP_LOGIN = "đăng nhập thử bằng khóa"
STEP_SSHD = "tắt đăng nhập bằng mật khẩu"
STEP_UFW = "bật tường lửa (chỉ cổng 22)"
STEP_FAIL2BAN = "cài fail2ban"


def _check_public_key(public_key: str) -> str:
    key = public_key.strip()
    if "\n" in key or not key.startswith(_KEY_TYPES):
        raise DeployError("Khóa công khai phải là một dòng, ví dụ `ssh-ed25519 AAAA... ghi chú`")
    return key


def _login_with_key(open_with_key: KeyLogin, *, when: str) -> None:
    """Mở một kết nối **mới** chỉ bằng khóa và chạy thử một lệnh."""
    try:
        fresh = open_with_key()
    except DeployError as error:
        raise DeployError(f"Đăng nhập thử bằng khóa không thành công {when}: {error}") from error
    try:
        done = fresh.run("true")
    finally:
        fresh.close()
    if not done.ok:
        raise DeployError(f"Đăng nhập thử bằng khóa không thành công {when}")


def _install_key(remote: Remote, public_key: str) -> None:
    quoted = shlex.quote(public_key)
    script = (
        "mkdir -p ~/.ssh && chmod 700 ~/.ssh && touch ~/.ssh/authorized_keys "
        "&& chmod 600 ~/.ssh/authorized_keys "
        f"&& (grep -qxF {quoted} ~/.ssh/authorized_keys "
        f"|| echo {quoted} >> ~/.ssh/authorized_keys)"
    )
    require(remote.run(script), "cài khóa công khai")


def _disable_passwords(remote: Remote, prefix: str, open_with_key: KeyLogin) -> None:
    remote.put(SSHD_CONFIG_TEXT.encode("utf-8"), _STAGED_CONFIG, mode=0o600)
    install = remote.run(f"{prefix}install -m 644 {_STAGED_CONFIG} {SSHD_CONFIG}")
    remote.run(f"rm -f {_STAGED_CONFIG}")
    require(install, "ghi cấu hình sshd")

    checked = remote.run(f"{prefix}/usr/sbin/sshd -t")
    if not checked.ok:
        remote.run(f"{prefix}rm -f {SSHD_CONFIG}")
        detail = (checked.stderr or checked.stdout).strip().splitlines()
        raise DeployError(
            f"Cấu hình sshd không hợp lệ ({detail[-1] if detail else 'sshd -t lỗi'}). "
            f"Đã gỡ cấu hình mới và chưa nạp lại sshd, nên {SERVER} vẫn cho đăng nhập bằng mật khẩu"
        )
    require(remote.run(f"{prefix}systemctl reload ssh"), "nạp lại sshd")
    try:
        _login_with_key(open_with_key, when="sau khi nạp lại sshd")
    except DeployError as error:
        remote.run(f"{prefix}rm -f {SSHD_CONFIG}")
        remote.run(f"{prefix}systemctl reload ssh")
        raise DeployError(
            f"{error}. Đã hoàn lại cấu hình sshd: {SERVER} vẫn cho đăng nhập bằng mật khẩu"
        ) from error


def _firewall(remote: Remote, prefix: str) -> None:
    require(remote.run(f"{prefix}{_NONINTERACTIVE} apt-get install -y ufw"), "cài ufw")
    require(remote.run(f"{prefix}ufw allow 22/tcp"), "mở cổng 22")
    require(remote.run(f"{prefix}ufw --force enable"), "bật tường lửa")


def _fail2ban(remote: Remote, prefix: str) -> None:
    require(remote.run(f"{prefix}{_NONINTERACTIVE} apt-get install -y fail2ban"), "cài fail2ban")
    require(remote.run(f"{prefix}systemctl enable --now fail2ban"), "bật fail2ban")


def harden(
    remote: Remote, *, public_key: str, open_with_key: KeyLogin, confirmed: bool
) -> list[str]:
    """Gia cố máy chủ. Trả danh sách việc đã làm.

    `open_with_key` mở một kết nối **mới** chỉ bằng khóa (không mật khẩu). Chưa `confirmed` thì
    không chạy lệnh nào.
    """
    if not confirmed:
        raise DeployError(
            f"Chưa có xác nhận gia cố nên không thay đổi gì trên {SERVER}. "
            "Gõ xác nhận khi được hỏi, hoặc thêm --confirm-harden"
        )
    key = _check_public_key(public_key)
    prefix = privilege_prefix(remote)
    done = []
    _install_key(remote, key)
    done.append(STEP_KEY)
    _login_with_key(open_with_key, when="trước khi tắt mật khẩu")
    done.append(STEP_LOGIN)
    _disable_passwords(remote, prefix, open_with_key)
    done.append(STEP_SSHD)
    _firewall(remote, prefix)
    done.append(STEP_UFW)
    _fail2ban(remote, prefix)
    done.append(STEP_FAIL2BAN)
    return done
