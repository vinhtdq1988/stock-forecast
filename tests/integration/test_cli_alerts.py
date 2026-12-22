"""`sa alerts list|check|ack` và cảnh báo đang mở trong `sa health`."""

import json
from collections.abc import Callable
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.cli.composition import AppContext
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.clock import VIETNAM, FakeClock

FRIDAY, MONDAY = date(2024, 6, 28), date(2024, 7, 1)


class FakeDisk:
    def __init__(self) -> None:
        self.percent = 10.0

    def used_percent(self) -> float:
        return self.percent


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def disk(
    temp_config: Path,
    clock: FakeClock,
    fixed_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
) -> FakeDisk:
    """Máy chạy từ thứ Sáu 28/06/2024; bây giờ là sáng thứ Hai, chưa có lần chạy nào."""
    data = yaml.safe_load(temp_config.read_text(encoding="utf-8"))
    data["schedule"] = {"active_from": FRIDAY}
    temp_config.write_text(yaml.safe_dump(data), encoding="utf-8")
    fixed_clock(datetime.combine(MONDAY, time(9, 30), VIETNAM))
    fake = FakeDisk()
    monkeypatch.setattr(AppContext, "disk_probe", lambda self: fake)
    return fake


def kinds(payload: dict[str, Any]) -> list[str]:
    return sorted(item["kind"] for item in payload["items"])


def test_list_on_a_new_database_is_empty_and_says_so(temp_config: Path, disk: FakeDisk) -> None:
    code, payload = sa_json(temp_config, "alerts", "list")
    screen = sa(temp_config, "alerts", "list")

    assert (code, payload["status"], payload["items"]) == (0, "ok", [])
    assert "Không có cảnh báo nào đang mở" in screen.stdout


def test_check_runs_the_monitor_now_and_lists_what_it_found(
    temp_config: Path, disk: FakeDisk
) -> None:
    disk.percent = 95

    code, payload = sa_json(temp_config, "alerts", "check")

    assert (code, payload["status"]) == (0, "ok")
    assert kinds(payload) == ["data_stale", "disk_high", "pipeline_missed"]
    by_kind = {item["kind"]: item for item in payload["items"]}
    assert by_kind["pipeline_missed"]["subject"] == "2024-06-28"
    assert by_kind["disk_high"]["status"] == "open"
    assert "95" in by_kind["disk_high"]["message"]


def test_check_twice_keeps_one_alert_per_condition(temp_config: Path, disk: FakeDisk) -> None:
    sa(temp_config, "alerts", "check")
    sa(temp_config, "alerts", "check")

    _, payload = sa_json(temp_config, "alerts", "list")

    assert kinds(payload) == ["data_stale", "pipeline_missed"]
    assert {item["occurrences"] for item in payload["items"]} == {2}


def test_check_closes_an_alert_whose_condition_is_gone(temp_config: Path, disk: FakeDisk) -> None:
    disk.percent = 95
    sa(temp_config, "alerts", "check")
    disk.percent = 50

    sa(temp_config, "alerts", "check")

    _, opened = sa_json(temp_config, "alerts", "list")
    _, everything = sa_json(temp_config, "alerts", "list", "--all")
    assert "disk_high" not in kinds(opened)
    [closed] = [item for item in everything["items"] if item["kind"] == "disk_high"]
    assert (closed["status"], closed["resolution"]) == ("resolved", "auto")


def test_ack_closes_the_alert_with_ack(temp_config: Path, disk: FakeDisk) -> None:
    sa(temp_config, "alerts", "check")
    _, opened = sa_json(temp_config, "alerts", "list")
    [missed] = [item for item in opened["items"] if item["kind"] == "pipeline_missed"]

    code, payload = sa_json(temp_config, "alerts", "ack", str(missed["alert_id"]))

    assert (code, payload["status"]) == (0, "ok")
    [item] = payload["items"]
    assert (item["alert_id"], item["status"], item["resolution"]) == (
        missed["alert_id"],
        "resolved",
        "ack",
    )
    _, after = sa_json(temp_config, "alerts", "list")
    assert "pipeline_missed" not in kinds(after)
    _, everything = sa_json(temp_config, "alerts", "list", "--all")
    assert "pipeline_missed" in kinds(everything)


def test_a_missed_session_stays_closed_after_ack_until_it_is_seen_again(
    temp_config: Path, disk: FakeDisk
) -> None:
    sa(temp_config, "alerts", "check")
    _, opened = sa_json(temp_config, "alerts", "list")
    [missed] = [item for item in opened["items"] if item["kind"] == "pipeline_missed"]
    sa(temp_config, "alerts", "ack", str(missed["alert_id"]))

    sa(temp_config, "alerts", "check")

    _, after = sa_json(temp_config, "alerts", "list")
    [again] = [item for item in after["items"] if item["kind"] == "pipeline_missed"]
    assert again["alert_id"] != missed["alert_id"]


def test_ack_with_an_unknown_id_is_a_usage_error(temp_config: Path, disk: FakeDisk) -> None:
    code, payload = sa_json(temp_config, "alerts", "ack", "999")

    assert (code, payload["status"]) == (2, "failed")
    assert "999" in payload["errors"][0]["message"]


def test_ack_needs_a_number(temp_config: Path, disk: FakeDisk) -> None:
    assert sa(temp_config, "alerts", "ack", "abc").exit_code == 2


def test_every_alerts_command_has_the_disclaimer(temp_config: Path, disk: FakeDisk) -> None:
    for args in (("list",), ("check",)):
        _, payload = sa_json(temp_config, "alerts", *args)
        assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}
        assert VIETNAMESE in sa(temp_config, "alerts", *args).stdout


def test_the_screen_shows_id_kind_subject_and_message(temp_config: Path, disk: FakeDisk) -> None:
    disk.percent = 95

    screen = sa(temp_config, "alerts", "check")

    assert screen.exit_code == 0
    assert "[disk_high] disk:" in screen.stdout
    assert "[pipeline_missed] 2024-06-28:" in screen.stdout


# --- sa health -------------------------------------------------------------------------------


def test_health_prints_open_alerts_and_has_them_in_the_json_summary(
    temp_config: Path, disk: FakeDisk
) -> None:
    disk.percent = 95
    sa(temp_config, "alerts", "check")

    screen = sa(temp_config, "health")
    code, payload = sa_json(temp_config, "health")

    assert "Cảnh báo đang mở: 3" in screen.stdout
    assert "[disk_high] disk" in screen.stdout
    summary = payload["items"][0]
    assert sorted(a["kind"] for a in summary["alerts"]) == [
        "data_stale",
        "disk_high",
        "pipeline_missed",
    ]
    assert code == 1  # phiên lỡ vẫn làm kết quả của health là `partial`


def test_health_without_alerts_says_so_and_has_an_empty_list(
    temp_config: Path, disk: FakeDisk
) -> None:
    screen = sa(temp_config, "health")
    _, payload = sa_json(temp_config, "health")

    assert "Cảnh báo đang mở: 0" in screen.stdout
    assert payload["items"][0]["alerts"] == []
