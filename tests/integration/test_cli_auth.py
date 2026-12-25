"""`sa auth`: mật khẩu nhập ẩn, khóa API in đúng một lần, không để lại trong log."""

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from stock_analysis.cli.app import app
from stock_analysis.web.auth import verify_api_key, verify_password

PASSWORD = "Mat-Khau-Mau-Zq81"  # pragma: allowlist secret
HASH = re.compile(r"scrypt\$\S+")


def test_the_password_is_typed_hidden_and_only_its_hash_is_printed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    done = CliRunner().invoke(app, ["auth", "hash-password"], input=f"{PASSWORD}\n{PASSWORD}\n")

    assert done.exit_code == 0, done.output
    assert PASSWORD not in done.output
    assert PASSWORD not in caplog.text
    found = HASH.search(done.output)
    assert found is not None
    assert verify_password(PASSWORD, found.group(0).rstrip("'"))


def test_the_password_cannot_be_given_as_an_argument() -> None:
    done = CliRunner().invoke(app, ["auth", "hash-password", PASSWORD])

    assert done.exit_code == 2
    assert HASH.search(done.output) is None


def test_a_short_password_is_refused() -> None:
    done = CliRunner().invoke(app, ["auth", "hash-password"], input="ngan\nngan\n")

    assert done.exit_code == 2
    assert HASH.search(done.output) is None


def test_the_api_key_is_shown_once_with_its_hash(
    caplog: pytest.LogCaptureFixture, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    done = CliRunner().invoke(app, ["auth", "new-api-key", "--json"])

    assert done.exit_code == 0, done.output
    item = json.loads(done.output)["items"][0]
    assert verify_api_key(item["api_key"], item["api_key_hash"])
    assert done.output.count(item["api_key"]) == 1
    assert item["api_key"] not in caplog.text
    assert list(tmp_path.rglob("*")) == []


def test_two_keys_are_never_the_same() -> None:
    first, second = (
        json.loads(CliRunner().invoke(app, ["auth", "new-api-key", "--json"]).output)["items"][0]
        for _ in range(2)
    )

    assert first["api_key"] != second["api_key"]
