"""Khối cảnh báo bắt buộc: đủ chín ý, không tắt được (`contracts/backtest-report.md`)."""

import inspect

from stock_analysis.config.schema import AppConfig
from stock_analysis.pipeline.experiments import ThresholdDiff
from stock_analysis.reporting.backtest_warnings import backtest_warnings
from tests.helpers.backtest_report_data import warning_facts


def test_there_are_nine_points_in_the_contract_order() -> None:
    lines = backtest_warnings(warning_facts())

    assert len(lines) == 9
    expected = (
        "VN30 hiện tại",
        "ngân hàng",
        "CafeF",
        "chưa xác minh",
        "cửa sổ khóa",
        "biến thể",
        "đã đăng ký",
        "mã",
        "Brier",
    )
    for line, text in zip(lines, expected, strict=True):
        assert text in line


def test_counts_come_from_the_facts() -> None:
    lines = backtest_warnings(warning_facts())

    assert "3 trong 5 mã là ngân hàng" in lines[1]
    assert "4 trong 5 mã thuộc ngành tài chính" in lines[1]
    assert "7 sự kiện" in lines[3]
    assert "đã mở 1" in lines[4]
    assert "còn lại 2" in lines[4]
    assert "thí nghiệm này: 3" in lines[5]
    assert "toàn dự án: 11" in lines[5]


def test_nothing_differs_and_nothing_is_missing_is_said_out_loud() -> None:
    lines = backtest_warnings(warning_facts())

    assert "Không có" in lines[6]
    assert "Đủ mọi mã" in lines[7]


def test_changed_thresholds_and_seed_are_listed() -> None:
    difference = ThresholdDiff(("aggregator.p_min", "labels.k"), (42, 7))

    line = backtest_warnings(warning_facts(difference=difference))[6]

    for text in ("aggregator.p_min", "labels.k", "42", "7"):
        assert text in line


def test_missing_symbols_are_named_with_the_reason() -> None:
    facts = warning_facts(missing={"HPG": "chưa chạy `sa quality`", "SSI": "không có giá"})

    line = backtest_warnings(facts)[7]

    assert "HPG: chưa chạy `sa quality`" in line
    assert "SSI: không có giá" in line


def test_the_block_cannot_be_switched_off() -> None:
    # Không có tham số nào ngoài số liệu, và cấu hình không có mục nào về cảnh báo.
    assert list(inspect.signature(backtest_warnings).parameters) == ["facts"]
    schema = AppConfig.model_json_schema()
    models = [schema, *schema["$defs"].values()]
    names = {name.lower() for model in models for name in model.get("properties", {})}
    assert not [name for name in names if "warn" in name]
