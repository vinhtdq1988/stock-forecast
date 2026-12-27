"""Trình tự cài lên máy chủ: đúng thứ tự, không cần can thiệp, cài lại không đụng `data/`
và `config/`."""

import re

import pytest

from stock_analysis.ops.deploy.flow import ROOT_DIR, DeployOptions, Release, deploy
from stock_analysis.ops.deploy.preflight import Requirements, SupportedOs
from stock_analysis.ops.deploy.remote import DeployError
from stock_analysis.ops.deploy.server_env import parse_env
from tests.helpers.fake_remote import GIB_KB, SS_FREE, FakeRemote, healthy_server

REQUIREMENTS = Requirements(
    min_cpus=2,
    min_ram_gib=4.0,
    ram_tolerance_gib=0.5,
    min_free_disk_gib=20.0,
    supported_os=(SupportedOs(id="ubuntu", version_id="24.04", name="Ubuntu Server 24.04 LTS"),),
    ports_free=(80, 443),
    timezone="Asia/Ho_Chi_Minh",
)
COMMIT = "0123456789abcdef0123456789abcdef01234567"  # pragma: allowlist secret
RELEASE = Release(commit=COMMIT, archive=b"tar-gz-bytes")
RESTIC = {
    "RESTIC_REPOSITORY": "s3:https://kho.example/bucket",
    "RESTIC_PASSWORD": "mk-kho-9x",  # pragma: allowlist secret
}
DATA = f"{ROOT_DIR}/data"
CONFIG = f"{ROOT_DIR}/config"


def run(remote: FakeRemote, **options: bool) -> None:
    deploy(
        remote,
        requirements=REQUIREMENTS,
        release=RELEASE,
        env_values=RESTIC,
        options=DeployOptions(**options),
    )


# --- trình tự ----------------------------------------------------------------------------------


def test_the_steps_run_in_the_required_order() -> None:
    remote = healthy_server()

    run(remote)

    order = [
        remote.index_of("/etc/os-release"),  # preflight
        remote.index_of(f"mkdir -p {DATA} {CONFIG}"),
        remote.index_of("stock-analysis-release.tar.gz"),
        remote.index_of("tar -xzf"),
        remote.index_of("[ -e"),  # chép config chỉ khi thiếu
        remote.index_of(f"install -m 600 /tmp/stock-analysis-server.env {ROOT_DIR}/.env"),
        remote.index_of("docker compose build"),
        remote.index_of("docker compose up -d"),
        remote.index_of("sa db migrate"),
        remote.index_of("--status running"),
    ]
    assert all(index >= 0 for index in order), order
    assert order == sorted(order)
    assert len(set(order)) == len(order)


def test_the_code_comes_from_the_archive_and_the_commit_is_passed_to_the_build() -> None:
    remote = healthy_server()

    run(remote)

    assert remote.files["/tmp/stock-analysis-release.tar.gz"][0] == b"tar-gz-bytes"
    build = next(command for command in remote.commands if "compose build" in command)
    assert f"GIT_COMMIT={COMMIT}" in build


def test_no_step_waits_for_a_person() -> None:
    remote = healthy_server()

    run(remote)

    for command in remote.commands:
        assert "read " not in command
        if "apt-get install" in command:
            assert " -y" in command


def test_the_env_file_is_written_with_mode_600_and_holds_the_values_quoted() -> None:
    remote = healthy_server()

    run(remote)

    staged = next(path for path in remote.files if path.endswith(".env"))
    data, mode = remote.files[staged]
    assert mode == 0o600
    text = data.decode("utf-8")
    assert "RESTIC_REPOSITORY='s3:https://kho.example/bucket'\n" in text
    assert "RESTIC_PASSWORD='mk-kho-9x'\n" in text  # pragma: allowlist secret
    assert remote.ran(f"install -m 600 {staged} {ROOT_DIR}/.env")


def test_the_env_file_is_left_alone_when_there_are_no_values() -> None:
    remote = healthy_server()

    deploy(
        remote,
        requirements=REQUIREMENTS,
        release=RELEASE,
        env_values={},
        options=DeployOptions(),
    )

    assert not any(path.endswith(".env") for path in remote.files)
    assert any(
        "chmod 600" in command and f"{ROOT_DIR}/.env" in command for command in remote.commands
    )


@pytest.mark.parametrize("bad", ["có'nháy", "xuống\ndòng"])
def test_a_value_that_cannot_be_written_safely_is_refused_by_name(bad: str) -> None:
    remote = healthy_server()

    with pytest.raises(DeployError) as caught:
        deploy(
            remote,
            requirements=REQUIREMENTS,
            release=RELEASE,
            env_values={"RESTIC_PASSWORD": bad},
            options=DeployOptions(),
        )

    assert "RESTIC_PASSWORD" in str(caught.value)
    assert bad not in str(caught.value)
    assert remote.files == {}


def test_a_non_root_user_runs_privileged_commands_through_sudo() -> None:
    remote = healthy_server(root=False)

    run(remote)

    for fragment in ("mkdir -p", "tar -xzf", "docker compose build", "docker compose up -d"):
        command = next(command for command in remote.commands if fragment in command)
        assert "sudo -n" in command


def test_a_root_user_does_not_need_sudo() -> None:
    remote = healthy_server(root=True)

    run(remote)

    assert not any("sudo" in command for command in remote.commands)


# --- Docker ------------------------------------------------------------------------------------


def test_docker_is_installed_only_when_asked_and_only_when_missing() -> None:
    present = healthy_server()
    run(present, install_docker=True)

    assert not present.ran("install-docker")


def test_install_docker_installs_it_before_the_code_is_synced() -> None:
    remote = healthy_server(docker=False, compose=False)
    remote.after(
        "stock-analysis-install-docker.sh",
        lambda: remote.prepend(
            "docker --version", stdout="Docker version 27.3.1, build x\n"
        ).prepend("docker compose version", stdout="Docker Compose version v2.29.7\n"),
    )

    run(remote, install_docker=True)

    script = remote.files["/tmp/stock-analysis-install-docker.sh"][0].decode("utf-8")
    assert "download.docker.com/linux/ubuntu" in script
    assert "docker-compose-plugin" in script
    assert "-y" in script
    assert remote.index_of("stock-analysis-install-docker.sh") < remote.index_of("tar -xzf")


def test_missing_docker_without_the_option_stops_and_says_how_to_fix_it() -> None:
    remote = healthy_server(docker=False, compose=False)

    with pytest.raises(DeployError) as caught:
        run(remote)

    assert "thiếu Docker" in str(caught.value)
    assert "--install-docker" in str(caught.value)


def test_install_docker_does_not_hide_a_failure_it_cannot_fix() -> None:
    remote = healthy_server(docker=False, compose=False, cpus=1)

    with pytest.raises(DeployError) as caught:
        run(remote, install_docker=True)

    assert "thiếu CPU" in str(caught.value)
    assert not remote.ran("install-docker")


def test_a_failed_docker_install_stops() -> None:
    remote = healthy_server(docker=False, compose=False)
    remote.prepend(
        "stock-analysis-install-docker.sh", stderr="E: không tải được gói", exit_code=100
    )

    with pytest.raises(DeployError):
        run(remote, install_docker=True)

    assert not remote.ran("tar -xzf")


# --- preflight không đạt thì không ghi gì ------------------------------------------------------


@pytest.mark.parametrize(
    "server",
    [
        healthy_server(mem_kib=GIB_KB),
        healthy_server(disk_free_kib=GIB_KB),
        healthy_server(cpus=1),
        healthy_server(docker=False),
    ],
    ids=["ram", "disk", "cpu", "docker"],
)
def test_a_failed_preflight_runs_no_command_that_writes(server: FakeRemote) -> None:
    with pytest.raises(DeployError) as caught:
        run(server)

    assert "thiếu" in str(caught.value)
    assert [kind for kind, _ in server.events] == ["run"] * len(server.events)
    assert not any(
        word in command
        for command in server.commands
        for word in (
            "mkdir",
            "rm ",
            "tar ",
            "apt",
            "compose up",
            "compose build",
            "chown",
            "install ",
        )
    )


def test_the_error_names_the_missing_item_with_numbers() -> None:
    with pytest.raises(DeployError) as caught:
        run(healthy_server(mem_kib=int(1.9 * GIB_KB)))

    assert "thiếu RAM: có 1,9 GiB, cần 3,5 GiB" in str(caught.value)


def test_dry_run_only_runs_the_preflight() -> None:
    remote = healthy_server()

    report = deploy(
        remote,
        requirements=REQUIREMENTS,
        release=RELEASE,
        env_values=RESTIC,
        options=DeployOptions(dry_run=True),
    )

    assert report.preflight.ok
    assert report.deployed is False
    assert [kind for kind, _ in remote.events] == ["run"] * len(remote.events)
    assert not any("mkdir" in command or "compose up" in command for command in remote.commands)


# --- cài lại -----------------------------------------------------------------------------------


def touches_data_or_config(command: str) -> bool:
    destructive = re.search(r"\b(rm|mv|rmdir|truncate|shred|dd)\b", command) is not None
    names_them = DATA in command or CONFIG in command
    return destructive and names_them


def test_running_twice_never_deletes_or_replaces_data_or_config() -> None:
    remote = healthy_server()

    run(remote)
    run(remote)

    assert not any(touches_data_or_config(command) for command in remote.commands)
    assert not any(path.startswith((DATA, CONFIG)) for path in remote.files)


def test_config_is_copied_only_for_files_that_are_missing() -> None:
    remote = healthy_server()

    run(remote)

    command = next(command for command in remote.commands if "[ -e" in command)
    assert f'[ -e "{CONFIG}/$f" ] ||' in command
    assert "cp -f" not in command
    assert " -rf " not in command
    assert "--force" not in command


def test_each_run_replaces_only_the_release_directory() -> None:
    remote = healthy_server()

    run(remote)
    run(remote)

    removals = [command for command in remote.commands if re.search(r"\brm\b", command)]
    assert removals
    for command in removals:
        assert f"{ROOT_DIR}/release" in command or "/tmp/stock-analysis-" in command


def test_the_second_run_still_reaches_the_end() -> None:
    remote = healthy_server()

    run(remote)
    run(remote)

    assert sum("docker compose up -d" in command for command in remote.commands) == 2
    assert sum("sa db migrate" in command for command in remote.commands) == 2


# --- sau khi cài -------------------------------------------------------------------------------


def test_a_container_that_is_not_running_is_reported() -> None:
    remote = healthy_server(app_running=False)

    with pytest.raises(DeployError) as caught:
        run(remote)

    assert "container" in str(caught.value).lower()


def test_a_failing_build_stops_before_the_container_is_started() -> None:
    remote = healthy_server()
    remote.prepend("docker compose build", stderr="ERROR: hết bộ nhớ", exit_code=1)

    with pytest.raises(DeployError) as caught:
        run(remote)

    assert "hết bộ nhớ" in str(caught.value)
    assert not remote.ran("docker compose up -d")


def test_the_commit_must_look_like_a_commit() -> None:
    with pytest.raises(DeployError):
        Release(commit="abc; rm -rf /", archive=b"x")


# --- dashboard ---------------------------------------------------------------------------------

DASHBOARD = {
    "DASHBOARD_USER": "chu-du-an",
    "DASHBOARD_PASSWORD_HASH": "scrypt$16384$8$1$bXVvaQ==$YmFt",  # pragma: allowlist secret
    "API_KEY_HASH": "scrypt$16384$8$1$bXVvaQ==$a2hvYQ==",  # pragma: allowlist secret
}
READ_ENV = f"cat {ROOT_DIR}/.env"


def dashboard_server(existing: str = "", running: str = "app\nweb\nproxy\n") -> FakeRemote:
    remote = healthy_server()
    remote.prepend(READ_ENV, stdout=existing)
    remote.prepend("--status running", stdout=running)
    return remote


def install(remote: FakeRemote, values: dict[str, str]) -> dict[str, str]:
    """Cài với `values`; trả các biến trong `.env` được ghi (rỗng khi không ghi)."""
    deploy(
        remote,
        requirements=REQUIREMENTS,
        release=RELEASE,
        env_values=values,
        options=DeployOptions(),
    )
    staged = remote.files.get("/tmp/stock-analysis-server.env")
    if staged is None:
        return {}
    assert staged[1] == 0o600
    return parse_env(staged[0].decode("utf-8"))


def test_the_dashboard_is_off_without_its_variables() -> None:
    remote = dashboard_server(running="app\n")

    written = install(remote, RESTIC)

    assert "COMPOSE_PROFILES" not in written
    assert "DASHBOARD_SESSION_SECRET" not in written
    assert not remote.ran("proxy")


def test_the_dashboard_is_on_but_closed_to_the_outside_by_default() -> None:
    remote = dashboard_server(running="app\nweb\n")

    written = install(remote, DASHBOARD)

    assert {name: written[name] for name in DASHBOARD} == DASHBOARD
    assert written["COMPOSE_PROFILES"] == "dashboard"
    assert len(written["DASHBOARD_SESSION_SECRET"]) >= 32
    assert not remote.ran("--force-recreate")


def test_the_shared_network_is_made_before_the_dashboard_starts() -> None:
    remote = dashboard_server(running="app\nweb\n")
    remote.prepend("docker network inspect edge", stderr="No such network", exit_code=1)

    install(remote, DASHBOARD)

    created = remote.index_of("docker network create edge")
    assert 0 <= created < remote.index_of("docker compose up -d")


def test_the_shared_network_is_kept_when_it_exists() -> None:
    remote = dashboard_server(running="app\nweb\n")

    install(remote, DASHBOARD)

    assert remote.ran("docker network inspect edge")
    assert not remote.ran("docker network create")


def test_the_shared_network_is_not_touched_without_the_dashboard() -> None:
    remote = dashboard_server(running="app\n")

    install(remote, RESTIC)

    assert not remote.ran("docker network")


def test_a_port_opens_the_proxy_with_the_new_caddyfile() -> None:
    remote = dashboard_server()

    written = install(remote, {**DASHBOARD, "DASHBOARD_PORT": "8443"})

    assert written["COMPOSE_PROFILES"] == "dashboard,dashboard-public"
    assert remote.index_of("--force-recreate --no-deps proxy") > remote.index_of("up -d")


def test_the_session_secret_is_made_once_and_kept() -> None:
    first = install(dashboard_server(), DASHBOARD)
    existing = "".join(f"{name}='{value}'\n" for name, value in first.items())

    again = dashboard_server(existing)
    changed = install(again, {**DASHBOARD, "DASHBOARD_USER": "ten-moi"})
    unchanged = dashboard_server(existing)

    assert changed["DASHBOARD_SESSION_SECRET"] == first["DASHBOARD_SESSION_SECRET"]
    assert changed["DASHBOARD_USER"] == "ten-moi"
    assert install(unchanged, {}) == {}
    assert unchanged.ran("sa db migrate")


def test_variables_that_are_not_set_this_time_are_kept_word_for_word() -> None:
    own = (
        "# ghi chú\nSA_DATA_SOURCE__X__API_KEY=khoa-cua-toi\n"
        'RESTIC_PASSWORD="cu"\n'  # pragma: allowlist secret
    )
    remote = dashboard_server(own, running="app\n")

    install(remote, RESTIC)

    text = remote.files["/tmp/stock-analysis-server.env"][0].decode("utf-8")
    assert text.startswith("# ghi chú\nSA_DATA_SOURCE__X__API_KEY=khoa-cua-toi\n")
    assert text.count("RESTIC_PASSWORD") == 1
    assert "RESTIC_PASSWORD='mk-kho-9x'\n" in text  # pragma: allowlist secret


def test_an_env_file_that_cannot_be_read_is_never_replaced() -> None:
    remote = healthy_server()
    remote.prepend(READ_ENV, stderr="Permission denied", exit_code=1)

    with pytest.raises(DeployError):
        run(remote)

    assert remote.files == {}


@pytest.mark.parametrize(
    ("values", "named"),
    [
        ({"DASHBOARD_USER": "a"}, "DASHBOARD_PASSWORD_HASH, API_KEY_HASH"),
        ({"DASHBOARD_PORT": "8443"}, "DASHBOARD_USER"),
        ({**DASHBOARD, "DASHBOARD_PORT": "cổng"}, "DASHBOARD_PORT"),
        ({**DASHBOARD, "DASHBOARD_PORT": "70000"}, "DASHBOARD_PORT"),
        ({**DASHBOARD, "DASHBOARD_DOMAIN": "a.example"}, "DASHBOARD_PORT=443"),
    ],
)
def test_an_incomplete_dashboard_stops_before_any_change(
    values: dict[str, str], named: str
) -> None:
    remote = dashboard_server()

    with pytest.raises(DeployError, match=named):
        install(remote, values)

    assert remote.files == {}


def test_a_dashboard_port_that_another_program_uses_stops_the_install() -> None:
    remote = dashboard_server()
    remote.prepend("ss -ltn", stdout=SS_FREE + "LISTEN 0 5 0.0.0.0:9443 0.0.0.0:*\n")

    with pytest.raises(DeployError, match="cổng đang bị chiếm: 9443"):
        install(remote, {**DASHBOARD, "DASHBOARD_PORT": "9443"})


def test_installing_again_is_not_blocked_by_its_own_ports() -> None:
    remote = dashboard_server()
    remote.prepend(
        "ss -ltn",
        stdout=SS_FREE + "LISTEN 0 5 127.0.0.1:8000 0.0.0.0:*\nLISTEN 0 5 0.0.0.0:8443 0.0.0.0:*\n",
    )
    remote.prepend(
        "{{.Ports}}",
        stdout="127.0.0.1:8000->8000/tcp\n0.0.0.0:8443->8443/tcp, [::]:8443->8443/tcp\n\n",
    )

    install(remote, {**DASHBOARD, "DASHBOARD_PORT": "8443"})

    assert remote.ran("docker compose up -d")


def test_a_dashboard_container_that_stopped_is_named() -> None:
    with pytest.raises(DeployError, match="web"):
        install(dashboard_server(running="app\n"), DASHBOARD)


def test_the_dashboard_can_run_without_login_behind_the_ssh_tunnel() -> None:
    remote = dashboard_server(running="app\nweb\n")

    written = install(remote, {"DASHBOARD_NO_LOGIN": "1"})

    assert written == {"DASHBOARD_NO_LOGIN": "1", "COMPOSE_PROFILES": "dashboard"}
    assert not remote.ran("proxy")


@pytest.mark.parametrize(
    "values",
    [
        {"DASHBOARD_NO_LOGIN": "1", "DASHBOARD_PORT": "8443"},
        {**DASHBOARD, "DASHBOARD_NO_LOGIN": "1", "DASHBOARD_PORT": "443"},
        {"DASHBOARD_NO_LOGIN": "1", "DASHBOARD_DOMAIN": "a.example"},
        {"DASHBOARD_NO_LOGIN": "yes"},
    ],
)
def test_a_dashboard_without_login_is_never_opened_to_the_outside(values: dict[str, str]) -> None:
    remote = dashboard_server()

    with pytest.raises(DeployError, match="DASHBOARD_NO_LOGIN"):
        install(remote, values)

    assert not remote.files


def test_opening_a_port_later_is_refused_while_the_login_is_off() -> None:
    remote = dashboard_server("DASHBOARD_NO_LOGIN='1'\nCOMPOSE_PROFILES='dashboard'\n")

    with pytest.raises(DeployError, match="DASHBOARD_NO_LOGIN"):
        install(remote, {**DASHBOARD, "DASHBOARD_PORT": "8443"})
