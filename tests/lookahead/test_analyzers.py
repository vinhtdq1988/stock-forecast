"""Test chung của `contracts/plugins.md`, tự áp dụng cho mọi phương pháp đã đăng ký.

1 và 2: cắt hoặc sửa dữ liệu sau *t* không đổi kết quả tại *t*. 3: thêm sự kiện sau *t* không
đổi tín hiệu và vùng giá. 4: chạy hai lần cho cùng kết quả. 5: đúng schema. 6: không truy cập
mạng (`pytest-socket` chặn mọi kết nối). 7 là golden test ở `tests/golden/`.
"""

from datetime import date
from typing import Any

import numpy as np
import pandas as pd
import pytest

from stock_analysis.cli.composition import load_builtin_plugins
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import CorporateAction, Signal
from stock_analysis.core.ports import Analyzer
from stock_analysis.indicators.engine import IndicatorEngine
from stock_analysis.registry import default_registry
from tests.helpers.analysis import HORIZONS, price_table
from tests.helpers.bars import falling, rising, sideways, squeeze_breakout
from tests.helpers.extra_data import full_extra
from tests.helpers.ml_world import model

load_builtin_plugins()

IDS = default_registry.ids("analyzer")
SERIES = {
    "squeeze": squeeze_breakout(300, squeeze=40, after=20),
    "rising": rising(300),
    "falling": falling(300),
    "sideways": sideways(300),
}
CUTS = (160, 281, 299)
# Mô hình cố định cho phương pháp cần học; các phương pháp khác không đọc.
MODELS = dict.fromkeys(HORIZONS, model(date(2000, 1, 3)))
# Dữ liệu bổ sung kéo dài hết chuỗi giá, nên ngữ cảnh phải tự cắt tại ngày phân tích.
EXTRA = full_extra([day.date() for day in price_table(SERIES["rising"])["date"]])
# Số liệu cơ bản chỉ dùng cho khung dài (FR-015).
ONLY_HORIZONS = {"fundamental": ("h20",)}


def analyzer(analyzer_id: str) -> Analyzer:
    built: Analyzer = default_registry.create("analyzer", analyzer_id)
    return built


def signals(
    analyzer_id: str,
    bars: pd.DataFrame,
    day: date,
    actions: tuple[CorporateAction, ...] = (),
) -> list[dict[str, Any]]:
    context = AnalysisContext.from_raw(
        symbol="MBB",
        as_of=day,
        horizons=HORIZONS,
        bars=bars,
        actions=actions,
        index_bars=bars,
        indicators=IndicatorEngine(),
        models=MODELS,
        extra=EXTRA,
    )
    found = analyzer(analyzer_id).analyze(context)
    assert all(isinstance(signal, Signal) for signal in found)
    return [signal.model_dump(mode="json") for signal in found]


def test_there_is_at_least_one_analyzer() -> None:
    assert IDS, "chưa có phương pháp nào được đăng ký"


@pytest.fixture(params=SERIES)
def bars(request: pytest.FixtureRequest) -> pd.DataFrame:
    return price_table(SERIES[request.param])


@pytest.mark.parametrize("analyzer_id", IDS)
def test_cutting_the_data_at_t_keeps_the_signal_at_t(analyzer_id: str, bars: pd.DataFrame) -> None:
    for cut in CUTS:
        day = bars["date"].iloc[cut - 1].date()

        assert signals(analyzer_id, bars.iloc[:cut], day) == signals(analyzer_id, bars, day)


@pytest.mark.parametrize("analyzer_id", IDS)
def test_changing_data_after_t_keeps_the_signal_at_t(analyzer_id: str, bars: pd.DataFrame) -> None:
    noise = np.random.default_rng(11)
    for cut in CUTS[:2]:
        day = bars["date"].iloc[cut - 1].date()
        changed = bars.copy()
        for name in ("open", "high", "low", "close"):
            changed.loc[cut:, name] *= noise.uniform(0.5, 1.5, len(bars) - cut)

        assert signals(analyzer_id, changed, day) == signals(analyzer_id, bars, day)


@pytest.mark.parametrize("analyzer_id", IDS)
def test_an_event_after_t_changes_no_signal_and_no_price_level(
    analyzer_id: str, bars: pd.DataFrame
) -> None:
    day = bars["date"].iloc[200].date()
    later = CorporateAction(
        symbol="MBB",
        ex_date=bars["date"].iloc[250].date(),
        type="split",
        ratio=1.0,
        source="manual",
    )

    assert signals(analyzer_id, bars, day, (later,)) == signals(analyzer_id, bars, day)


@pytest.mark.parametrize("analyzer_id", IDS)
def test_two_runs_give_the_same_result(analyzer_id: str, bars: pd.DataFrame) -> None:
    day = bars["date"].iloc[-1].date()

    assert signals(analyzer_id, bars, day) == signals(analyzer_id, bars, day)


@pytest.mark.parametrize("analyzer_id", IDS)
def test_the_output_follows_the_contract(analyzer_id: str, bars: pd.DataFrame) -> None:
    subject = analyzer(analyzer_id)
    day = bars["date"].iloc[-1].date()

    found = signals(analyzer_id, bars, day)

    assert subject.requires.min_sessions <= 250
    assert sorted(item["horizon"] for item in found) == sorted(
        ONLY_HORIZONS.get(analyzer_id, HORIZONS)
    )
    for item in found:
        assert (item["symbol"], item["analyzer_id"]) == ("MBB", analyzer_id)
        assert item["analyzer_version"] == subject.version
        levels = item["metadata"].get("key_levels", {"supports": [], "resistances": []})
        close = bars["close"].iloc[-1]
        assert all(level < close for level in levels["supports"])
        assert all(level > close for level in levels["resistances"])
