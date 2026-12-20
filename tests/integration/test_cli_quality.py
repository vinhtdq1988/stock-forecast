"""`sa quality` với dữ liệu mẫu và cơ sở dữ liệu tạm."""

import json
import re
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.pipeline import quality as usecase
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.cafef_zip import build_zip

EVERYTHING = date(2026, 12, 18)
SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def loaded(temp_config: Path, tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> Path:
    """Cấu hình của một kho đã nạp toàn bộ dữ liệu mẫu."""
    fixed_clock(datetime(2026, 12, 18, 22))  # noqa: DTZ001 - giờ Việt Nam
    args = []
    for dataset in ("raw", "adjusted", "index"):
        args += ["--file", str(build_zip(dataset, EVERYTHING, tmp_path / "in"))]
    assert sa(temp_config, "ingest", *args).exit_code == 0
    return temp_config


def report(workdir: Path, run_id: str) -> str:
    path = workdir / "artifacts" / "reports" / "quality" / f"{run_id}.md"
    return path.read_text(encoding="utf-8")


def test_report_is_written_per_symbol_and_rule(loaded: Path, workdir: Path) -> None:
    code, payload = sa_json(loaded, "quality")

    assert (code, payload["status"]) == (0, "ok")
    items = {item["symbol"]: item for item in payload["items"]}
    assert sorted(items) == SYMBOLS
    assert items["VCB"]["issues"]["Q_DERIVED"] == 6
    assert items["VCB"]["issues"]["Q_INFERRED_ACTION"] > 0
    text = report(workdir, payload["run_id"])
    for symbol in SYMBOLS:
        assert symbol in text
    for rule in ("Q_MISSING_DAY", "Q_DERIVED", "Q_INFERRED_ACTION", "Q_FILE_DATE_GAP"):
        assert rule in text
    assert "2023-01-05" in text


def test_report_carries_the_disclaimer_and_the_single_source_note(
    loaded: Path, workdir: Path
) -> None:
    _, payload = sa_json(loaded, "quality")

    text = report(workdir, payload["run_id"])

    assert VIETNAMESE in text
    assert ENGLISH in text
    assert "dữ liệu chưa đối chiếu với nguồn độc lập" in text.lower()


def test_running_again_does_not_accumulate(loaded: Path, workdir: Path) -> None:
    _, first = sa_json(loaded, "quality")
    _, second = sa_json(loaded, "quality")

    assert [i["issues"] for i in first["items"]] == [i["issues"] for i in second["items"]]

    def rows(run_id: str) -> int:
        return len(re.findall(r"^\| VCB \| \d{4}-", report(workdir, run_id), re.MULTILINE))

    assert rows(first["run_id"]) == rows(second["run_id"]) > 0


def test_one_failing_symbol_keeps_the_report_of_the_others(
    loaded: Path, workdir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    check = usecase.check_bars

    def broken(bars: Any) -> Any:
        if bars["symbol"].iloc[0] == "VCB":
            raise RuntimeError("hỏng VCB")
        return check(bars)

    monkeypatch.setattr(usecase, "check_bars", broken)

    code, payload = sa_json(loaded, "quality")

    assert (code, payload["status"]) == (1, "partial")
    assert [e["symbol"] for e in payload["errors"]] == ["VCB"]
    text = report(workdir, payload["run_id"])
    assert "hỏng VCB" in text
    for symbol in ("MBB", "SSI", "STB", "VNM"):
        assert f"| {symbol} | 2023-01-05" in text


def test_human_output_names_the_report(loaded: Path) -> None:
    result = sa(loaded, "quality", "--symbols", "MBB")

    assert result.exit_code == 0, result.output
    assert "reports" in result.stdout
    assert "Q_DERIVED" in result.stdout
    assert "VCB" not in result.stdout


def test_date_range_limits_the_reported_days(loaded: Path, workdir: Path) -> None:
    _, payload = sa_json(
        loaded, "quality", "--symbols", "MBB", "--from", "2023-01-01", "--to", "2023-01-31"
    )

    (item,) = payload["items"]
    # Dữ liệu mẫu có khoảng trống: MBB dừng trước ngày chạy (`Q_STALE`, không lọc theo ngày),
    # và phiên 03/01/2023 đứng sau một khoảng trống (`Q_PRICE_JUMP`).
    assert item["issues"] == {
        "Q_DERIVED": 6,
        "Q_FILE_DATE_GAP": 6,
        "Q_PRICE_JUMP": 1,
        "Q_STALE": 1,
    }
    assert "2021-07-12" not in report(workdir, payload["run_id"])


@pytest.mark.parametrize(
    "args", [("--symbols", "ZZZ"), ("--from", "2024-06-28", "--to", "2024-06-01")]
)
def test_wrong_parameters_exit_with_2(loaded: Path, args: tuple[str, ...]) -> None:
    assert sa(loaded, "quality", *args).exit_code == 2


def test_an_empty_database_only_skips(temp_config: Path, fixed_clock: Any) -> None:
    code, payload = sa_json(temp_config, "quality")

    assert code == 0
    assert all("sa ingest" in item["skipped"][0] for item in payload["items"])
