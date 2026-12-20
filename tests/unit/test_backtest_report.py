"""Báo cáo backtest: chín mục bắt buộc, lệnh chạy lại và hình đi kèm."""

import re

import pytest

from stock_analysis.reporting.backtest_report import render_report, replay_command
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.figures import backtest_figures
from tests.helpers.backtest_report_data import DIRECTORY, RUN_ID, report_data

SECTIONS = (
    "## 1. Kết luận",
    "## 2. Hai chỉ số chính",
    "## 3. Từng cửa sổ, từng năm và từng mã",
    "## 4. Chỉ số khác",
    "## 5. Nhóm chắc chắn và không chắc chắn",
    "## 6. Dữ liệu",
    "## 7. Cảnh báo",
    "## 8. Thông tin chạy lại",
    "## 9. Tuyên bố miễn trừ",
)


@pytest.fixture(scope="module")
def report() -> str:
    return render_report(report_data())


def section(report: str, number: int) -> str:
    start = report.index(SECTIONS[number - 1])
    end = report.index(SECTIONS[number]) if number < len(SECTIONS) else len(report)
    return report[start:end]


def test_all_nine_sections_are_there_in_order(report: str) -> None:
    positions = [report.index(title) for title in SECTIONS]

    assert positions == sorted(positions)


def test_the_conclusion_names_each_horizon_and_why_there_is_no_next_step(report: str) -> None:
    text = section(report, 1)

    assert "h5" in text
    assert "better" in text
    assert "Thiếu cửa sổ trước mốc khóa: 2017H1" in text


def test_the_two_main_numbers_are_compared_with_every_baseline(report: str) -> None:
    text = section(report, 2)

    for name in ("random", "majority", "persistence", "buy_hold", "climatology"):
        assert name in text
    assert "Số mẫu hiệu dụng" in text
    assert "95%" in text
    assert "Cửa sổ tốt hơn" in text


def test_the_hit_rate_always_comes_with_coverage_and_base_rate(report: str) -> None:
    for line in report.splitlines():
        if line.startswith("|") and "Đúng hướng" in line:
            assert "Độ phủ" in line, line
            assert "Tỷ lệ nền" in line, line


def test_a_window_without_up_or_down_forecasts_says_so() -> None:
    data = report_data()
    data.horizons["h5"]["by_window"]["2019H2"].update(coverage=0.0, hit_rate=None, base_rate=None)

    assert "không tính được" in section(render_report(data), 3)


def test_the_breakdown_covers_windows_years_and_symbols(report: str) -> None:
    text = section(report, 3)

    for expected in ("2019H2", "2020H1", "| 2019 |", "| 2020 |", "AAA", "BBB", "Số phiên thật"):
        assert expected in text


def test_the_other_metrics_and_the_figures_are_there(report: str) -> None:
    text = section(report, 4)

    for expected in ("Brier", "Precision", "Recall", "F1", "Bảng nhầm lẫn", "Log-loss", "ECE"):
        assert expected in text
    assert "](figures/reliability_h5.png)" in text
    assert "http" not in report


def test_the_certainty_groups_are_reference_only(report: str) -> None:
    assert "chỉ để tham khảo" in section(report, 5)


def test_the_data_section_describes_each_symbol(report: str) -> None:
    text = section(report, 6)

    assert "2015-01-05" in text
    assert "VN30" in text
    for expected in ("Phiên thiếu", "Phiên quy đổi", "Lệch so với CafeF", "Đã xác minh"):
        assert expected in text
    assert "Phân phối nhãn" in text


def test_the_warning_block_has_nine_points(report: str) -> None:
    bullets = [line for line in section(report, 7).splitlines() if line.startswith("- ")]

    assert len(bullets) == 9


def test_the_reproduction_section_has_what_is_needed(report: str) -> None:
    text = section(report, 8)

    for expected in (
        RUN_ID,
        "d" * 64,
        "2026-12-19T22:00:00+07:00",
        "abc123abc123",
        "def456def456",
        "0123456789ab",
        "có thay đổi chưa commit",
        "pandas 3.0.0",
        "seed",
    ):
        assert expected in text


def test_the_disclaimer_is_bilingual(report: str) -> None:
    assert VIETNAMESE in section(report, 9)
    assert ENGLISH in section(report, 9)


def test_a_holdout_run_is_labelled_as_confirmation_only() -> None:
    note = "chỉ để xác nhận; một cửa sổ có ít mẫu nên khoảng tin cậy rất rộng"

    assert note in render_report(report_data(holdout=True))
    assert note not in render_report(report_data())


@pytest.mark.parametrize("holdout", [False, True])
def test_the_replay_command_never_opens_a_window(holdout: bool) -> None:
    data = report_data(holdout=holdout)

    command = replay_command(data.directory, data.experiment_id, data.replay_range)

    assert command == (
        f'sa backtest --config "{DIRECTORY}/config.yaml" --experiment phase1 '
        "--from 2019-07-01 --to 2020-06-30"
    )
    report = render_report(data)
    assert command in report
    assert "--open-holdout" not in report


def test_a_region_with_gaps_is_replayed_without_bounds() -> None:
    command = replay_command(DIRECTORY, "phase1", None)

    assert "--from" not in command
    assert "--to" not in command
    assert "--open-holdout" not in command


def test_the_figures_are_png_files_named_in_the_report() -> None:
    data = report_data()

    figures = backtest_figures(data.horizons)

    assert {"reliability_h5.png", "windows_h5.png", "years_h5.png"} <= set(figures)
    assert all(content.startswith(b"\x89PNG") for content in figures.values())
    assert all(re.fullmatch(r"[a-z0-9_]+\.png", name) for name in figures)


def test_a_horizon_with_nothing_to_score_still_renders() -> None:
    data = report_data()
    empty = data.horizons["h5"] | {
        "n": 0,
        "by_window": {},
        "by_year": {},
        "by_symbol": {},
        "by_certainty": {},
        "calibration": [],
        "label_distribution": {},
    }
    data.horizons["h5"] = empty

    assert backtest_figures(data.horizons) == {}
    assert SECTIONS[8] in render_report(data)
