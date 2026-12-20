"""Bộ test chung bắt được phương pháp nhìn trước tương lai (US5-2).

File này không viết phép kiểm tra nào riêng cho phương pháp gian lận: nó chỉ đặt plugin vào
một thư mục plugin rồi để `test_external_plugins.py` chạy bộ test chung trên thư mục đó.
Phương pháp giả hợp lệ đi cùng đường đó và phải đạt, để biết bộ test không đánh trượt mọi
plugin.
"""

from pathlib import Path

import pytest

from stock_analysis.core.errors import LookAheadError
from tests.helpers.plugins import copy_plugin
from tests.lookahead.test_external_plugins import check_external_plugins

LOOKING_AHEAD_INDICATOR = """
from stock_analysis.registry import register_indicator


@register_indicator(
    id="tomorrow",
    version="1",
    inputs=("close",),
    outputs=("tomorrow",),
    min_lookback=lambda params: 1,
)
def tomorrow(bars):
    return bars[["close"]].shift(-1).set_axis(["tomorrow"], axis=1)
"""


def test_the_shared_suite_catches_the_cheating_analyzer(tmp_path: Path) -> None:
    copy_plugin("cheating_analyzer", tmp_path)

    with pytest.raises(LookAheadError) as error:
        check_external_plugins(tmp_path, entry_points=())

    assert any("cheater" in note for note in error.value.__notes__)


def test_the_shared_suite_catches_a_cheating_indicator(tmp_path: Path) -> None:
    (tmp_path / "tomorrow.py").write_text(LOOKING_AHEAD_INDICATOR, encoding="utf-8")

    with pytest.raises(AssertionError) as error:
        check_external_plugins(tmp_path, entry_points=())

    assert any("tomorrow" in note for note in error.value.__notes__)


def test_the_shared_suite_passes_an_honest_plugin(tmp_path: Path) -> None:
    copy_plugin("dummy_analyzer", tmp_path)

    found = check_external_plugins(tmp_path, entry_points=())

    assert found == {"analyzer": ["dummy"], "indicator": []}
