"""`sa analyze` với dữ liệu mẫu."""

import json
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner, Result

from stock_analysis.adapters.code_version import CodeVersion
from stock_analysis.cli.app import app
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.cafef_zip import build_zip

SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]
DATE = ["--date", "2024-06-28"]


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def ingested(temp_config: Path, tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> Path:
    fixed_clock(datetime(2026, 12, 18, 22))  # noqa: DTZ001 - giờ Việt Nam
    args = []
    for dataset in ("raw", "adjusted", "index"):
        args += ["--file", str(build_zip(dataset, date(2026, 12, 18), tmp_path / "in"))]
    assert sa(temp_config, "ingest", *args).exit_code == 0
    return temp_config


def check(config: Path, *symbols: str) -> None:
    chosen = ["--symbols", ",".join(symbols)] if symbols else []
    assert sa(config, "quality", *chosen).exit_code == 0
    assert sa(config, "adjust", *chosen).exit_code == 0


def test_ten_forecasts_with_contributions_and_no_events_entered(ingested: Path) -> None:
    check(ingested)

    code, payload = sa_json(ingested, "analyze", *DATE)

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    items = payload["items"]
    assert sorted((i["symbol"], i["horizon"]) for i in items) == sorted(
        (symbol, horizon) for symbol in SYMBOLS for horizon in ("h5", "h20")
    )
    for item in items:
        assert item["date"] == "2024-06-28"
        assert [c["analyzer_id"] for c in item["contributions"]] == [
            "trend",
            "momentum",
            "volatility_breakout",
        ]
    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}
    assert payload["run_id"]


def test_the_screen_says_confidence_points_and_carries_the_disclaimer(ingested: Path) -> None:
    check(ingested)

    result = sa(ingested, "analyze", *DATE)

    assert result.exit_code == 0
    assert "điểm tin cậy" in result.stdout
    assert "xác suất" not in result.stdout
    assert VIETNAMESE in result.stdout
    assert ENGLISH in result.stdout
    assert "hỗ trợ" in result.stdout
    assert "đóng góp" in result.stdout
    assert "run_id:" in result.stdout


def test_json_has_the_explanation_in_both_languages(ingested: Path) -> None:
    check(ingested)

    _, payload = sa_json(ingested, "analyze", *DATE)

    for item in payload["items"]:
        assert set(item["explanation"]) == {"vi", "en"}
        assert item["symbol"] in item["explanation"]["vi"]
        assert "điểm tin cậy" in item["explanation"]["vi"]
        assert "confidence score" in item["explanation"]["en"]
        assert "xác suất" not in item["explanation"]["vi"]


def test_the_screen_prints_the_explanation_in_the_delivery_language(
    ingested: Path, tmp_path: Path
) -> None:
    check(ingested)

    vietnamese = sa(ingested, "analyze", *DATE).stdout
    english_config = tmp_path / "english.yaml"
    english_config.write_text(
        f"{ingested.read_text(encoding='utf-8')}\ndelivery: {{language: en}}\n", encoding="utf-8"
    )
    english = sa(english_config, "analyze", *DATE).stdout

    assert "giải thích:" in vietnamese
    assert "điểm tin cậy" in vietnamese
    assert "explanation:" in english
    assert "confidence score" in english
    assert "xác suất" not in english.split("explanation:")[1].split("\n")[0]


def test_a_skipped_symbol_makes_the_result_partial(ingested: Path) -> None:
    check(ingested, "MBB", "SSI", "STB", "VCB")

    code, payload = sa_json(ingested, "analyze", *DATE)

    assert (code, payload["status"]) == (1, "partial")
    assert len(payload["items"]) == 8
    [error] = payload["errors"]
    assert (error["symbol"], error["step"]) == ("VNM", "analyze")
    assert "sa quality" in error["message"]


def test_a_blocked_symbol_shows_the_gate_reason_on_screen_and_in_json(ingested: Path) -> None:
    """US4 tiêu chí 3: mã bị cổng chất lượng chặn (FR-024) phải nêu lý do, không chỉ im lặng."""
    check(ingested)
    day = ["--date", "2026-12-18"]  # dữ liệu mẫu chỉ có một ngày nên cổng chặn các mã

    _, payload = sa_json(ingested, "analyze", *day)
    screen = sa(ingested, "analyze", *day)

    messages = [error["message"] for error in payload["errors"]]
    assert messages, payload
    # Mã không có giá hôm đó bị bỏ qua; mã có giá nhưng thiếu phiên thì bị cổng chặn.
    blocked = [message for message in messages if "bị cổng chất lượng chặn" in message]
    assert blocked, messages
    assert all("Q_MISSING_DAY" in message for message in blocked)
    assert "bị cổng chất lượng chặn" in screen.stdout
    assert "Q_MISSING_DAY" in screen.stdout


def test_skipping_every_symbol_is_a_failure(ingested: Path) -> None:
    code, payload = sa_json(ingested, "analyze", *DATE)

    assert (code, payload["status"], payload["items"]) == (3, "failed", [])
    assert [e["symbol"] for e in payload["errors"]] == SYMBOLS
    assert payload["disclaimer"]["vi"] == VIETNAMESE


def test_options_choose_symbols_horizons_and_analyzers(ingested: Path) -> None:
    check(ingested)
    options = ["--symbols", "mbb", "--horizons", "h5", "--analyzers", "trend"]

    code, payload = sa_json(ingested, "analyze", *DATE, *options)

    assert code == 0
    [item] = payload["items"]
    assert (item["symbol"], item["horizon"]) == ("MBB", "h5")
    assert [c["analyzer_id"] for c in item["contributions"]] == ["trend"]


def code_is(monkeypatch: pytest.MonkeyPatch, *, dirty: bool) -> None:
    monkeypatch.setattr(
        "stock_analysis.cli.composition.read_code_version",
        lambda directory: CodeVersion(commit="abc1234", dirty=dirty),
    )


def gate_off(config: Path) -> None:
    """Dữ liệu mẫu chỉ có một ngày nên cổng chất lượng (FR-024) sẽ chặn; test này kiểm cảnh báo."""
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    data.setdefault("quality", {}).setdefault("gate", {})["enabled"] = False
    config.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def test_a_live_forecast_from_uncommitted_code_shows_a_warning(
    ingested: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate_off(ingested)
    check(ingested)
    code_is(monkeypatch, dirty=True)

    code, payload = sa_json(ingested, "analyze", "--date", "2026-12-18")
    screen = sa(ingested, "analyze", "--date", "2026-12-18")

    # Dữ liệu mẫu chỉ có giá ngày 18/12/2026 cho một số mã nên kết quả có thể là `partial`.
    assert code in (0, 1)
    assert any(item["live_eligible"] for item in payload["items"])
    [warning] = payload["warnings"]
    assert "code chưa commit" in warning
    assert "không truy ngược được" in warning
    assert "Cảnh báo: code chưa commit" in screen.output


def test_clean_code_shows_no_warning(ingested: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    gate_off(ingested)
    check(ingested)
    code_is(monkeypatch, dirty=False)

    _, payload = sa_json(ingested, "analyze", "--date", "2026-12-18")
    screen = sa(ingested, "analyze", "--date", "2026-12-18")

    assert any(item["live_eligible"] for item in payload["items"])
    assert "warnings" not in payload
    assert "Cảnh báo" not in screen.output


@pytest.mark.parametrize(
    "arguments",
    [["--date", "2024-06-29"], ["--date", "không phải ngày"], ["--horizons", "h99"]],
)
def test_wrong_arguments_are_a_usage_error(ingested: Path, arguments: list[str]) -> None:
    assert sa(ingested, "analyze", *arguments).exit_code == 2
