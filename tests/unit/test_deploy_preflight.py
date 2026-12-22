"""Kiểm tra cấu hình máy chủ trước khi cài: mỗi ca không đạt nêu đúng mục thiếu cùng số liệu."""

from pathlib import Path

import pytest

from stock_analysis.core.errors import ConfigError
from stock_analysis.ops.deploy.preflight import (
    Check,
    Requirements,
    SupportedOs,
    load_requirements,
    run_preflight,
)
from tests.helpers.fake_remote import (
    GIB_KB,
    OS_RELEASE_DEBIAN_12,
    SS_PORT_80_BUSY,
    FakeRemote,
    healthy_server,
)
from tests.helpers.pipeline_world import ROOT

REQUIREMENTS = Requirements(
    min_cpus=2,
    min_ram_gib=4.0,
    ram_tolerance_gib=0.5,
    min_free_disk_gib=20.0,
    supported_os=(SupportedOs(id="ubuntu", version_id="24.04", name="Ubuntu Server 24.04 LTS"),),
    ports_free=(80, 443),
    timezone="Asia/Ho_Chi_Minh",
)


def by_name(checks: tuple[Check, ...]) -> dict[str, Check]:
    return {check.name: check for check in checks}


def failures(remote: FakeRemote) -> dict[str, Check]:
    report = run_preflight(remote, REQUIREMENTS)
    return {check.name: check for check in report.failures}


# --- ca đạt ------------------------------------------------------------------------------------


def test_a_clean_ubuntu_2404_with_2_vcpu_and_4_gb_passes() -> None:
    report = run_preflight(healthy_server(), REQUIREMENTS)

    assert report.ok
    assert report.failures == ()
    assert report.warnings == ()
    assert set(by_name(report.checks)) == {
        "os",
        "cpu",
        "ram",
        "disk",
        "docker",
        "compose",
        "ports",
        "timezone",
    }


def test_a_4_gb_machine_that_reports_less_than_4_gib_still_passes_thanks_to_the_tolerance() -> None:
    report = run_preflight(healthy_server(mem_kib=int(3.6 * GIB_KB)), REQUIREMENTS)

    assert report.ok
    assert "3,6 GiB" in by_name(report.checks)["ram"].detail


def test_the_facts_are_read_for_the_vps_info_block() -> None:
    report = run_preflight(healthy_server(), REQUIREMENTS)

    assert report.facts.os_name == "Ubuntu 24.04.1 LTS"
    assert report.facts.cpus == 2
    assert report.facts.docker_version == "27.3.1"
    assert report.facts.disk_total_gib == pytest.approx(80.0)


def test_preflight_only_reads_nothing_is_written() -> None:
    remote = healthy_server()

    run_preflight(remote, REQUIREMENTS)

    assert [kind for kind, _ in remote.events] == ["run"] * len(remote.events)
    assert not any(
        word in command for command in remote.commands for word in ("rm ", "mkdir", "apt")
    )


# --- ca không đạt ------------------------------------------------------------------------------


def test_not_enough_ram_names_what_is_there_and_what_is_needed() -> None:
    found = failures(healthy_server(mem_kib=int(1.9 * GIB_KB)))

    assert set(found) == {"ram"}
    assert found["ram"].detail == "thiếu RAM: có 1,9 GiB, cần 3,5 GiB"


def test_not_enough_disk_names_what_is_there_and_what_is_needed() -> None:
    found = failures(healthy_server(disk_free_kib=5 * GIB_KB))

    assert set(found) == {"disk"}
    assert found["disk"].detail == "thiếu đĩa: còn trống 5,0 GiB, cần 20,0 GiB"


def test_too_few_cpus() -> None:
    found = failures(healthy_server(cpus=1))

    assert found["cpu"].detail == "thiếu CPU: có 1 vCPU, cần 2 vCPU"


def test_missing_docker() -> None:
    found = failures(healthy_server(docker=False, compose=False))

    assert set(found) == {"docker", "compose"}
    assert "thiếu Docker" in found["docker"].detail
    assert found["docker"].installable


def test_missing_docker_compose_only() -> None:
    found = failures(healthy_server(compose=False))

    assert set(found) == {"compose"}
    assert "docker compose" in found["compose"].detail
    assert found["compose"].installable


def test_the_wrong_operating_system_names_what_is_found_and_what_is_supported() -> None:
    found = failures(healthy_server(os_release=OS_RELEASE_DEBIAN_12))

    assert set(found) == {"os"}
    assert "Debian GNU/Linux 12 (bookworm)" in found["os"].detail
    assert "Ubuntu Server 24.04 LTS" in found["os"].detail
    assert not found["os"].installable


def test_a_newer_ubuntu_is_not_silently_accepted() -> None:
    release = 'PRETTY_NAME="Ubuntu 22.04.5 LTS"\nVERSION_ID="22.04"\nID=ubuntu\n'

    assert set(failures(healthy_server(os_release=release))) == {"os"}


def test_a_busy_port_is_named() -> None:
    found = failures(healthy_server(listening=SS_PORT_80_BUSY))

    assert set(found) == {"ports"}
    assert found["ports"].detail == "cổng đang bị chiếm: 80"


def test_every_failure_is_reported_at_once() -> None:
    remote = healthy_server(mem_kib=GIB_KB, disk_free_kib=GIB_KB, cpus=1, docker=False)

    assert set(failures(remote)) == {"cpu", "ram", "disk", "docker"}


def test_a_different_timezone_only_warns() -> None:
    report = run_preflight(healthy_server(timezone="Etc/UTC"), REQUIREMENTS)

    assert report.ok
    assert [check.name for check in report.warnings] == ["timezone"]
    assert "Etc/UTC" in report.warnings[0].detail
    assert "Asia/Ho_Chi_Minh" in report.warnings[0].detail


def test_an_unreadable_fact_is_a_failure_not_a_crash() -> None:
    remote = healthy_server()
    remote.prepend("/proc/meminfo", stderr="không đọc được", exit_code=1)

    found = failures(remote)

    assert "ram" in found
    assert "không đọc được" in found["ram"].detail


# --- yêu cầu tối thiểu nằm trong file, không viết cứng -----------------------------------------


def test_the_requirements_file_is_valid_and_matches_the_constants_in_the_plan() -> None:
    requirements = load_requirements(ROOT / "deploy" / "requirements.yaml")

    assert requirements.min_cpus == 2
    assert requirements.min_ram_gib == 2
    assert requirements.min_free_disk_gib == 8
    assert requirements.ports_free == ()
    assert [(item.id, item.version_id) for item in requirements.supported_os] == [
        ("ubuntu", "24.04")
    ]
    assert requirements.timezone == "Asia/Ho_Chi_Minh"
    assert requirements.ram_tolerance_gib > 0


def test_a_requirements_file_with_an_unknown_key_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "requirements.yaml"
    path.write_text("min_cpus: 2\nmin_rams: 4\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="min_rams"):
        load_requirements(path)
