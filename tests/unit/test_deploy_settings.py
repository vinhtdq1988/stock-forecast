"""Đọc `STOCK_IP`, `STOCK_USER`, `STOCK_PASS`: thiếu biến nào thì nêu **tên**, không nêu giá trị."""

from collections.abc import Iterator

import pytest

from stock_analysis.core.errors import ConfigError
from stock_analysis.logging_setup import clear_secret_values, mask
from stock_analysis.ops.deploy.settings import DeploySettings, read_settings

HOST = "203.0.113.77"
USER = "van-hanh-vien-la"
PASSWORD = "Mat-khau-rat-la-9f3"
FULL = {"STOCK_IP": HOST, "STOCK_USER": USER, "STOCK_PASS": PASSWORD}


@pytest.fixture(autouse=True)
def clean_registry() -> Iterator[None]:
    clear_secret_values()
    yield
    clear_secret_values()


def test_all_three_variables_are_read() -> None:
    settings = read_settings(FULL)

    assert settings == DeploySettings(host=HOST, user=USER, password=PASSWORD)


@pytest.mark.parametrize("missing", ["STOCK_IP", "STOCK_USER", "STOCK_PASS"])
def test_a_missing_variable_stops_and_names_it(missing: str) -> None:
    environ = {name: value for name, value in FULL.items() if name != missing}

    with pytest.raises(ConfigError) as caught:
        read_settings(environ)

    assert missing in str(caught.value)
    for value in environ.values():
        assert value not in str(caught.value)


def test_every_missing_variable_is_named_at_once() -> None:
    with pytest.raises(ConfigError) as caught:
        read_settings({})

    message = str(caught.value)
    assert all(name in message for name in FULL)


def test_a_blank_variable_counts_as_missing() -> None:
    with pytest.raises(ConfigError) as caught:
        read_settings({**FULL, "STOCK_PASS": "   "})

    assert "STOCK_PASS" in str(caught.value)


def test_the_three_values_are_registered_with_the_secret_mask() -> None:
    read_settings(FULL)

    text = mask(f"không nối được tới {HOST} bằng {USER} với {PASSWORD}")

    assert HOST not in text
    assert USER not in text
    assert PASSWORD not in text


def test_the_values_are_not_in_repr_or_str() -> None:
    settings = read_settings(FULL)

    for text in (repr(settings), str(settings)):
        assert HOST not in text
        assert USER not in text
        assert PASSWORD not in text
