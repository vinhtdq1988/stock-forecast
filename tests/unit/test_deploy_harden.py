"""Gia cố SSH: thứ tự an toàn, và không bao giờ tắt mật khẩu khi khóa chưa dùng được."""

import pytest

from stock_analysis.ops.deploy.harden import harden
from stock_analysis.ops.deploy.remote import DeployError, Remote
from tests.helpers.fake_remote import FakeRemote, healthy_server

PUBLIC_KEY = (
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKhoaKhoaKhoaKhoaKhoaKhoaKhoaKhoaKhoaKho nguoi-van-hanh"
)
CONF = "/etc/ssh/sshd_config.d/00-stock-analysis-hardening.conf"


class KeyLogin:
    """Kết nối mới bằng khóa. Ghi vào nhật ký của kết nối cũ để kiểm thứ tự."""

    def __init__(self, main: FakeRemote, *, works: bool = True) -> None:
        self.main = main
        self.works = works
        self.opened = 0
        self.fresh: list[FakeRemote] = []

    def __call__(self) -> Remote:
        self.opened += 1
        self.main.events.append(("connect", "key-login"))
        if not self.works:
            raise DeployError("Không đăng nhập được vào máy chủ bằng khóa")
        remote = healthy_server()
        self.fresh.append(remote)
        return remote


def run(remote: FakeRemote, login: KeyLogin, *, confirmed: bool = True) -> list[str]:
    return harden(remote, public_key=PUBLIC_KEY, open_with_key=login, confirmed=confirmed)


# --- thứ tự ------------------------------------------------------------------------------------


def test_without_confirmation_nothing_runs_at_all() -> None:
    remote = healthy_server()
    login = KeyLogin(remote)

    with pytest.raises(DeployError, match="xác nhận"):
        run(remote, login, confirmed=False)

    assert remote.events == []
    assert login.opened == 0


def test_the_steps_run_in_the_safe_order() -> None:
    remote = healthy_server()
    login = KeyLogin(remote)

    run(remote, login)

    order = [
        remote.index_of("authorized_keys"),  # 1. cài khóa công khai
        remote.index_of("key-login"),  # 2. đăng nhập thử bằng khóa ở kết nối mới
        remote.index_of(CONF),  # 3. ghi cấu hình tắt mật khẩu
        remote.index_of("sshd -t"),  # 4. kiểm cấu hình
        remote.index_of("reload ssh"),  # 5. nạp lại sshd
        remote.index_of("ufw allow 22/tcp"),  # 6. mở cổng 22
        remote.index_of("ufw --force enable"),  # 7. rồi mới bật tường lửa
        remote.index_of("install -y fail2ban"),  # 8. fail2ban
    ]
    assert all(index >= 0 for index in order), order
    assert order == sorted(order)


def test_the_public_key_is_installed_once_even_if_the_command_is_repeated() -> None:
    remote = healthy_server()

    run(remote, KeyLogin(remote))

    install = next(command for command in remote.commands if "authorized_keys" in command)
    assert "grep -qxF" in install
    assert "chmod 600" in install


def test_the_ssh_config_turns_off_passwords_and_sorts_before_cloud_init() -> None:
    remote = healthy_server()

    run(remote, KeyLogin(remote))

    staged = next(path for path in remote.files if path.startswith("/tmp/"))
    text = remote.files[staged][0].decode("utf-8")
    assert "PasswordAuthentication no" in text
    assert "KbdInteractiveAuthentication no" in text
    # sshd lấy giá trị đầu tiên đọc được, mà `50-cloud-init.conf` có thể bật lại mật khẩu.
    assert CONF.rsplit("/", 1)[1] < "50-cloud-init.conf"
    assert any(CONF in command for command in remote.commands)


def test_the_firewall_opens_port_22_before_it_is_enabled() -> None:
    remote = healthy_server()

    run(remote, KeyLogin(remote))

    assert remote.index_of("ufw allow 22/tcp") < remote.index_of("ufw --force enable")
    assert not any("ufw allow 80" in command for command in remote.commands)


def test_the_test_login_uses_a_new_connection_and_both_are_closed_afterwards() -> None:
    remote = healthy_server()
    login = KeyLogin(remote)

    run(remote, login)

    assert login.opened >= 1
    assert all(fresh.closed for fresh in login.fresh)
    assert not remote.closed  # kết nối cũ do người gọi đóng


def test_a_non_root_user_uses_sudo_for_every_privileged_command() -> None:
    remote = healthy_server(root=False)

    run(remote, KeyLogin(remote))

    for fragment in ("sshd -t", "reload ssh", "ufw allow 22/tcp", "ufw --force enable", "fail2ban"):
        command = next(command for command in remote.commands if fragment in command)
        assert "sudo -n" in command


# --- lỗi: không bao giờ tắt mật khẩu khi chưa an toàn ------------------------------------------


def test_a_failed_key_login_does_not_turn_passwords_off() -> None:
    remote = healthy_server()
    login = KeyLogin(remote, works=False)

    with pytest.raises(DeployError, match="khóa"):
        run(remote, login)

    assert not remote.ran(CONF)
    assert not remote.ran("sshd -t")
    assert not remote.ran("reload ssh")
    assert not remote.ran("ufw")


def test_a_key_login_that_runs_but_fails_also_stops() -> None:
    remote = healthy_server()

    def broken() -> Remote:
        remote.events.append(("connect", "key-login"))
        fresh = healthy_server()
        fresh.prepend("true", stderr="Permission denied", exit_code=255)
        return fresh

    with pytest.raises(DeployError):
        harden(remote, public_key=PUBLIC_KEY, open_with_key=broken, confirmed=True)

    assert not remote.ran(CONF)
    assert not remote.ran("reload ssh")


def test_a_failing_sshd_check_does_not_reload_sshd_and_removes_the_config() -> None:
    remote = healthy_server()
    remote.prepend("sshd -t", stderr="line 3: Bad configuration option", exit_code=255)

    with pytest.raises(DeployError, match="sshd"):
        run(remote, KeyLogin(remote))

    assert not remote.ran("reload ssh")
    assert not remote.ran("ufw")
    assert remote.index_of(f"rm -f {CONF}") > remote.index_of("sshd -t")


def test_if_the_key_stops_working_after_the_reload_the_change_is_rolled_back() -> None:
    remote = healthy_server()
    attempts: list[int] = []

    def flaky() -> Remote:
        attempts.append(1)
        remote.events.append(("connect", "key-login"))
        if len(attempts) == 1:
            return healthy_server()
        raise DeployError("Không đăng nhập được vào máy chủ bằng khóa")

    with pytest.raises(DeployError, match="hoàn lại"):
        harden(remote, public_key=PUBLIC_KEY, open_with_key=flaky, confirmed=True)

    reloads = [index for index, (_, value) in enumerate(remote.events) if "reload ssh" in value]
    assert len(reloads) == 2  # nạp cấu hình mới, rồi nạp lại sau khi gỡ nó
    assert reloads[0] < remote.index_of(f"rm -f {CONF}") < reloads[1]
    assert not remote.ran("ufw --force enable")


def test_a_failing_firewall_step_stops_before_fail2ban() -> None:
    remote = healthy_server()
    remote.prepend("ufw --force enable", stderr="ERROR: không bật được", exit_code=1)

    with pytest.raises(DeployError):
        run(remote, KeyLogin(remote))

    assert not remote.ran("fail2ban")


def test_the_returned_steps_name_what_was_done() -> None:
    remote = healthy_server()

    done = run(remote, KeyLogin(remote))

    assert done == [
        "cài khóa công khai",
        "đăng nhập thử bằng khóa",
        "tắt đăng nhập bằng mật khẩu",
        "bật tường lửa (chỉ cổng 22)",
        "cài fail2ban",
    ]
