"""Nhật ký JSON: `run_id` chung, ngữ cảnh bước và mã, xoay vòng, che bí mật."""

import io
import json
import logging
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.config.schema import LoggingConfig
from stock_analysis.core import run_context
from stock_analysis.logging_setup import LOG_FILE, setup_logging


def config(directory: Path, **changes: Any) -> LoggingConfig:
    values: dict[str, Any] = {
        "level": "INFO",
        "dir": directory,
        "max_bytes": 1_000_000,
        "backup_count": 3,
    }
    return LoggingConfig.model_validate({**values, **changes})


@pytest.fixture
def screen() -> io.StringIO:
    return io.StringIO()


@pytest.fixture
def log_dir(tmp_path: Path, screen: io.StringIO) -> Iterator[Path]:
    close = setup_logging(config(tmp_path), timezone="Asia/Ho_Chi_Minh", stream=screen)
    yield tmp_path
    close()


def records(directory: Path) -> list[dict[str, Any]]:
    lines = (directory / LOG_FILE).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


log = logging.getLogger("stock_analysis.test")


def test_every_line_of_a_run_has_the_same_run_id(log_dir: Path) -> None:
    run_id = run_context.start_run()
    log.info("một", extra={"event": "first"})
    with run_context.scope(step="ingest", symbol="VCB"):
        log.info("hai")
    log.warning("ba")

    lines = records(log_dir)

    assert uuid.UUID(run_id)
    assert {line["run_id"] for line in lines} == {run_id}
    assert [line["msg"] for line in lines] == ["một", "hai", "ba"]
    assert lines[0]["event"] == "first"
    assert lines[2]["level"] == "WARNING"
    assert lines[0]["ts"].endswith("+07:00")


def test_step_and_symbol_appear_only_inside_their_scope(log_dir: Path) -> None:
    run_context.start_run()
    with run_context.scope(step="quality"):
        with run_context.scope(symbol="MBB"):
            log.info("trong")
        log.info("ngoài mã")
    log.info("ngoài bước")

    inner, middle, outer = records(log_dir)

    assert (inner["step"], inner["symbol"]) == ("quality", "MBB")
    assert (middle["step"], middle["symbol"]) == ("quality", None)
    assert (outer["step"], outer["symbol"]) == (None, None)


def test_extra_fields_and_exceptions_are_recorded(log_dir: Path) -> None:
    try:
        raise ValueError("hỏng")
    except ValueError:
        log.exception("lỗi", extra={"rows": 3})

    (line,) = records(log_dir)

    assert line["rows"] == 3
    assert "ValueError: hỏng" in line["exception"]


@pytest.mark.parametrize(
    "secret",
    [
        "token=abcdef123456",
        "password: hunter2hunter2",
        'api_key="sk-live-0123456789"',
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig",
        "bot 123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw",
    ],
)
def test_secrets_are_masked_in_file_and_on_screen(
    log_dir: Path, screen: io.StringIO, secret: str
) -> None:
    value = secret.split()[-1].split("=")[-1].strip('"')

    log.info("gọi nguồn với %s", secret, extra={"request": secret})

    text = (log_dir / LOG_FILE).read_text(encoding="utf-8") + screen.getvalue()
    assert value not in text
    assert "***" in text


def test_run_ids_are_not_masked(log_dir: Path) -> None:
    run_id = run_context.start_run()
    log.info("lần chạy %s", run_id)

    assert records(log_dir)[0]["msg"] == f"lần chạy {run_id}"


def test_screen_output_is_readable_text(log_dir: Path, screen: io.StringIO) -> None:
    with run_context.scope(step="ingest", symbol="VCB"):
        log.info("đã nạp")

    assert "INFO" in screen.getvalue()
    assert "[ingest VCB] đã nạp" in screen.getvalue()


def test_level_filters_messages(tmp_path: Path) -> None:
    close = setup_logging(
        config(tmp_path, level="WARNING"), timezone="Asia/Ho_Chi_Minh", stream=io.StringIO()
    )
    log.info("bỏ")
    log.warning("giữ")
    close()

    assert [line["msg"] for line in records(tmp_path)] == ["giữ"]


def test_file_rotates_at_the_configured_size(tmp_path: Path) -> None:
    close = setup_logging(
        config(tmp_path, max_bytes=300, backup_count=2),
        timezone="Asia/Ho_Chi_Minh",
        stream=io.StringIO(),
    )
    for number in range(20):
        log.info("dòng %d", number)
    close()

    assert sorted(path.name for path in tmp_path.iterdir()) == [
        LOG_FILE,
        f"{LOG_FILE}.1",
        f"{LOG_FILE}.2",
    ]


def test_setting_up_twice_does_not_duplicate_lines(tmp_path: Path) -> None:
    first = setup_logging(config(tmp_path), timezone="Asia/Ho_Chi_Minh", stream=io.StringIO())
    second = setup_logging(config(tmp_path), timezone="Asia/Ho_Chi_Minh", stream=io.StringIO())
    log.info("một lần")
    second()
    first()

    assert len(records(tmp_path)) == 1
