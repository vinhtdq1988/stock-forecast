"""Báo cáo `ablation.md`: bảng, nhãn “âm rõ”, khối cảnh báo bắt buộc và tuyên bố miễn trừ."""

from typing import Any

import pytest

from stock_analysis.reporting import disclaimer
from stock_analysis.reporting.ablation_report import render_ablation_report

WARNINGS = [
    "5 mã được chọn từ VN30 hiện tại, nên quá khứ có thể trông đẹp hơn thực tế.",
    "Điểm tin cậy chưa được hiệu chỉnh, chưa phải xác suất; Brier chỉ để tham khảo.",
]


def delta(value: float, low: float, high: float) -> dict[str, Any]:
    return {"value": value, "ci": [low, high]}


def ablation() -> dict[str, Any]:
    useful = {
        "brier": delta(0.0123, 0.004, 0.02),
        "balanced_accuracy": {**delta(0.05, 0.02, 0.08), "p": 0.005, "p_adj": 0.02},
        "hit_rate": delta(0.04, 0.01, 0.07),
        "significant": True,
    }
    harmful = {
        "brier": delta(-0.02, -0.03, -0.01),
        "balanced_accuracy": {**delta(-0.06, -0.09, -0.03), "p": 1.0, "p_adj": 1.0},
        "hit_rate": delta(-0.05, -0.08, -0.02),
        "significant": False,
    }
    unsure = {
        "brier": delta(-0.001, -0.01, 0.01),
        "balanced_accuracy": {**delta(-0.004, -0.03, 0.02), "p": 0.7, "p_adj": 1.0},
        "hit_rate": delta(0.0, -0.02, 0.02),
        "significant": False,
    }
    solo = {
        "good": {
            "brier": 0.6,
            "balanced_accuracy": 0.55,
            "hit_rate": 0.5,
            "n_effective": 12.5,
            "p": 0.01,
            "p_adj": 0.04,
            "significant": True,
        },
        "bad": {
            "brier": 0.8,
            "balanced_accuracy": 0.3,
            "hit_rate": 0.4,
            "n_effective": 12.5,
            "p": 0.9,
            "p_adj": 1.0,
            "significant": False,
        },
        "meh": {
            "brier": 0.7,
            "balanced_accuracy": None,
            "hit_rate": None,
            "n_effective": 12.5,
            "p": 0.5,
            "p_adj": 1.0,
            "significant": False,
        },
    }
    return {
        "alpha": 0.05,
        "m": 6,
        "skipped": {"broken": "RuntimeError: lỗi giả"},
        "horizons": {
            "h5": {
                "n_days": 250,
                "block": 20,
                "full": {"brier": 0.65, "balanced_accuracy": 0.41, "hit_rate": 0.45},
                "solo": solo,
                "drop": {"good": useful, "bad": harmful, "meh": unsure},
                "negative": ["bad", "meh"],
                "clearly_negative": ["bad"],
                "correlation": {
                    "ids": ["bad", "good", "meh"],
                    "matrix": [[1.0, -0.25, None], [-0.25, 1.0, 0.1], [None, 0.1, 1.0]],
                },
            }
        },
    }


def render(**changes: Any) -> str:
    arguments: dict[str, Any] = {
        "run_id": "run-1",
        "experiment_id": "exp-1",
        "symbols": 5,
        "n_variants": 4,
        "n_variants_total": 9,
        "warnings": WARNINGS,
    }
    return render_ablation_report(ablation(), **(arguments | changes))


def test_report_has_the_ranking_the_delta_table_and_the_correlation() -> None:
    text = render()

    assert "## Khung h5" in text
    # Xếp hạng riêng lẻ: good (0,55) trước bad (0,30); không tính được xếp cuối.
    ranking = text.split("Xếp hạng riêng lẻ")[1].split("###")[0]
    assert ranking.index("good") < ranking.index("bad") < ranking.index("meh")
    assert "0.550" in ranking
    assert "không tính được" in ranking
    # Δ có khoảng tin cậy.
    deltas = text.split("Δ khi bỏ từng phương pháp")[1].split("###")[0]
    assert "[0.020; 0.080]" in deltas
    assert "[-0.090; -0.030]" in deltas
    # Tương quan.
    correlation = text.split("Tương quan")[1]
    assert "-0.25" in correlation
    assert "không xác định" in correlation


def test_report_states_m_and_the_variant_count_and_the_five_symbols_warning() -> None:
    text = render()

    assert "m = 6" in text
    assert "n_variants_total" in text
    assert "9" in text.split("n_variants_total")[1].splitlines()[0]
    assert "5 mã không độc lập" in text
    assert "RuntimeError: lỗi giả" in text


def test_report_labels_clearly_negative_methods_and_only_suggests() -> None:
    text = render()
    deltas = text.split("Δ khi bỏ từng phương pháp")[1].split("###")[0]
    rows = {line.split("|")[1].strip(): line for line in deltas.splitlines() if "|" in line}

    assert "âm rõ" in rows["bad"]
    assert "âm rõ" not in rows["meh"]
    assert "âm" in rows["meh"]
    assert "âm" not in rows["good"].split("|")[-2]
    assert "chỉ là đề xuất, không tự tắt" in text


def test_report_always_has_the_warning_block_and_the_disclaimer() -> None:
    text = render()

    for line in WARNINGS:
        assert line in text
    assert disclaimer.VIETNAMESE in text
    assert disclaimer.ENGLISH in text


def test_report_without_the_warning_block_fails() -> None:
    with pytest.raises(ValueError, match="cảnh báo"):
        render(warnings=[])


def pattern_entry(**changes: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "direction": 1,
        "occurrences": 40,
        "enough": True,
        "hit_rate": 0.6,
        "mean_return": 0.01,
        "excess": 0.008,
        "ci": [0.002, 0.014],
        "p": 0.001,
        "p_adj": 0.01,
        "significant": True,
    }
    return entry | changes


def test_pattern_table_is_shown_only_when_there_are_pattern_stats() -> None:
    rare = pattern_entry(enough=False, p=None, occurrences=3)
    stats = {"h5": {"CANDLE_HAMMER": pattern_entry(), "CANDLE_HARAMI_BULL": rare}}

    text = render(pattern_stats=stats)

    section = text.split("Thống kê từng mô hình")[1]
    assert "CANDLE_HAMMER" in section
    assert "chưa đủ mẫu" in section
    assert "đủ bằng chứng để cân nhắc bật" in section
    assert "Thống kê từng mô hình" not in render()


def test_patterns_without_a_significant_code_are_not_ready_to_enable() -> None:
    stats = {"h5": {"CANDLE_HAMMER": pattern_entry(significant=False, p_adj=0.5)}}

    section = render(pattern_stats=stats).split("Thống kê từng mô hình")[1]

    assert "chưa đủ bằng chứng" in section
    assert "đủ bằng chứng để cân nhắc bật" not in section
