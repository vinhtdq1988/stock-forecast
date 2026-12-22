"""Khóa máy chủ SSH: lần đầu ghi và cảnh báo, lần sau cùng khóa thì qua, khóa khác thì dừng."""

import base64
import hashlib
from pathlib import Path

import pytest

from stock_analysis.ops.deploy.paramiko_remote import fingerprint, verify_host_key
from stock_analysis.ops.deploy.remote import DeployError

HOST = "203.0.113.77"
KEY = base64.b64encode(b"khoa-may-chu-thu-nhat").decode()
OTHER = base64.b64encode(b"khoa-may-chu-khac").decode()


@pytest.fixture
def known_hosts(tmp_path: Path) -> Path:
    return tmp_path / ".stock-analysis" / "known_hosts"


def test_the_first_connection_records_the_key_and_says_so(known_hosts: Path) -> None:
    result = verify_host_key(known_hosts, HOST, "ssh-ed25519", KEY)

    assert result.recorded is True
    assert result.fingerprint == fingerprint(KEY)
    assert known_hosts.is_file()


def test_the_same_key_the_second_time_passes_silently(known_hosts: Path) -> None:
    verify_host_key(known_hosts, HOST, "ssh-ed25519", KEY)

    result = verify_host_key(known_hosts, HOST, "ssh-ed25519", KEY)

    assert result.recorded is False


def test_a_different_key_stops_and_does_not_overwrite_the_record(known_hosts: Path) -> None:
    verify_host_key(known_hosts, HOST, "ssh-ed25519", KEY)
    before = known_hosts.read_text(encoding="utf-8")

    with pytest.raises(DeployError) as caught:
        verify_host_key(known_hosts, HOST, "ssh-ed25519", OTHER)

    assert "khóa" in str(caught.value)
    assert fingerprint(KEY) in str(caught.value)
    assert fingerprint(OTHER) in str(caught.value)
    assert known_hosts.read_text(encoding="utf-8") == before


def test_the_same_host_with_another_key_type_is_a_different_key(known_hosts: Path) -> None:
    verify_host_key(known_hosts, HOST, "ssh-ed25519", KEY)

    with pytest.raises(DeployError):
        verify_host_key(known_hosts, HOST, "ssh-rsa", KEY)


def test_another_host_is_recorded_separately(known_hosts: Path) -> None:
    verify_host_key(known_hosts, HOST, "ssh-ed25519", KEY)

    result = verify_host_key(known_hosts, "198.51.100.5", "ssh-ed25519", OTHER)

    assert result.recorded is True


def test_the_file_never_holds_the_address_in_clear(known_hosts: Path) -> None:
    verify_host_key(known_hosts, HOST, "ssh-ed25519", KEY)

    text = known_hosts.read_text(encoding="utf-8")

    assert HOST not in text
    assert hashlib.sha256(HOST.encode()).hexdigest() in text


def test_the_fingerprint_is_the_openssh_sha256_form() -> None:
    expected = "SHA256:" + base64.b64encode(
        hashlib.sha256(base64.b64decode(KEY)).digest()
    ).decode().rstrip("=")

    assert fingerprint(KEY) == expected
