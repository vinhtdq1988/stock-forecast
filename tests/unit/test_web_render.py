"""Trang HTML của dashboard (FR-016…FR-019): thoát ký tự, không script, di động, từ ngữ."""

import html
import re
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.pipeline.scorecard import run_scorecard
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.locales import load_locales
from stock_analysis.reporting.scorecard_report import ScorecardView
from stock_analysis.web.banner import Banner, OpenAlert
from stock_analysis.web.render import Renderer
from stock_analysis.web.views import (
    ApprovalView,
    figure_path,
    overview_view,
    performance_view,
    symbol_view,
)
from tests.helpers.backtest_frames import forecasts as scoring_frame
from tests.helpers.clock import FakeClock
from tests.helpers.report_world import (
    GENERATED_AT,
    PREVIOUS,
    SESSION,
    config,
    default_forecasts,
    forecast,
    open_repository,
    store,
)
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts, store_scored
from tests.unit.test_web_views import CALENDAR, SIGNALS, approvals, detailed_forecasts, store_states

LOCALES = load_locales()
RENDERER = Renderer(LOCALES)
DIACRITICS = re.compile(
    "[ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]", re.I
)
SPEC_A, SPEC_B = "specAAAAAAAA", "specBBBBBBBB"


def banner(**changes: Any) -> Banner:
    fields: dict[str, Any] = {
        "latest_data": SESSION,
        "expected_session": SESSION,
        "sessions_behind": 0,
        "stale": False,
        "missed": (),
        "alerts": (),
        "pending_approvals": 0,
    }
    return Banner(**{**fields, **changes})


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path / "db")
    yield found
    found.close()


def overview_page(repository: SqliteRepository, lang: Any = "vi", **changes: Any) -> str:
    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )
    return RENDERER.overview(lang, view, banner(**changes))


def symbol_page(
    repository: SqliteRepository, lang: Any = "vi", reports_dir: Path | None = None
) -> str:
    store(repository, detailed_forecasts(), signals=SIGNALS)
    view = symbol_view(
        repository=repository,
        config=config(),
        now=GENERATED_AT,
        symbol="MBB",
        lang=lang,
        reports_dir=reports_dir,
    )
    return RENDERER.symbol(lang, view, banner())


def performance_page(repository: SqliteRepository, tmp_path: Path, lang: Any = "vi") -> str:
    store_scored(
        repository,
        {
            SPEC_A: scored_rows(scoring_frame(), spec=SPEC_A),
            SPEC_B: scored_rows(stable_forecasts(10, seed=1), spec=SPEC_B),
        },
    )
    run_scorecard(
        repository=repository,
        artifacts=FileArtifactStore(tmp_path / "artifacts"),
        config=config(),
        clock=FakeClock(GENERATED_AT),
        code_version="abc123",
    )
    view = performance_view(repository=repository, locales=LOCALES, lang=lang)
    return RENDERER.performance(lang, view, banner())


def every_page(repository: SqliteRepository, tmp_path: Path, lang: Any) -> dict[str, str]:
    store(repository, default_forecasts())
    return {
        "login": RENDERER.login(lang),
        "login-failed": RENDERER.login(lang, error="failed"),
        "overview": overview_page(repository, lang),
        "performance": RENDERER.performance(
            lang, performance_view(repository=repository, locales=LOCALES, lang=lang), banner()
        ),
        "approvals": RENDERER.approvals(lang, ApprovalView(), banner()),
        "error-404": RENDERER.error(lang, 404),
        "error-500": RENDERER.error(lang, 500, banner=banner()),
        "error-other": RENDERER.error(lang, 418),
    }


# --- an toàn và di động -----------------------------------------------------------------------


def test_a_reason_with_html_is_escaped(repository: SqliteRepository) -> None:
    page = symbol_page(repository)

    assert "<b>nhanh</b>" not in page
    assert "&lt;b&gt;nhanh&lt;/b&gt;" in page


def test_a_malicious_alert_message_is_escaped() -> None:
    evil = banner(alerts=(OpenAlert("data", "<script>alert(1)</script>", '"><img src=x>'),))

    page = RENDERER.approvals("vi", ApprovalView(), evil)

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
    assert '"><img src=x>' not in page


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_no_page_has_a_script_tag_and_every_page_is_mobile_friendly(
    repository: SqliteRepository, tmp_path: Path, lang: str
) -> None:
    for name, page in every_page(repository, tmp_path, lang).items():
        assert "<script" not in page.lower(), name
        assert 'name="viewport"' in page, name
        assert f'<html lang="{lang}">' in page, name


def test_tables_scroll_sideways_on_a_narrow_screen(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())

    page = overview_page(repository)

    assert page.count("<table>") >= 1
    assert page.count('<div class="scroll"><table>') == page.count("<table>")


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_every_page_ends_with_the_bilingual_disclaimer(
    repository: SqliteRepository, tmp_path: Path, lang: str
) -> None:
    pages = every_page(repository, tmp_path, lang)

    assert {"login", "error-404", "error-500"} <= set(pages)  # kể cả trang chưa đăng nhập
    for name, page in pages.items():
        assert page.count('class="disclaimer"') == 1, name
        assert html.escape(VIETNAMESE) in page, name
        assert html.escape(ENGLISH) in page, name
        assert page.index('class="disclaimer"') > page.index("</nav>"), name
        assert page.index('class="disclaimer"') < page.index("</body>"), name


def test_the_login_page_has_no_navigation_into_the_data() -> None:
    page = RENDERER.login("vi")

    assert 'action="/login?lang=vi"' in page
    assert 'type="password"' in page
    assert "/performance" not in page
    assert "/logout" not in page


def test_a_failed_login_never_says_which_part_was_wrong() -> None:
    page = RENDERER.login("vi", error="failed")

    assert "Đăng nhập không thành công." in page
    assert "sai mật khẩu" not in page.lower()
    assert "sai tên" not in page.lower()


def test_the_language_switch_keeps_the_page(repository: SqliteRepository) -> None:
    page = symbol_page(repository, "vi")

    assert 'href="/symbols/MBB?lang=en"' in page


def test_the_banner_shows_stale_data_missed_sessions_and_alerts(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts())

    page = overview_page(
        repository,
        stale=True,
        sessions_behind=2,
        expected_session=date(2024, 5, 8),
        missed=(date(2024, 5, 7), date(2024, 5, 8)),
        alerts=(OpenAlert("data_stale", "MBB", "Dữ liệu cũ"),),
        pending_approvals=3,
    )

    assert "chậm 2 phiên" in page
    assert "2024-05-07, 2024-05-08" in page
    assert "Dữ liệu cũ" in page
    assert "3 mục" in page


# --- tổng quan và chi tiết --------------------------------------------------------------------


def test_the_overview_shows_every_symbol_and_horizon(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())

    page = overview_page(repository)

    for symbol in ("MBB", "SSI", "VNM"):
        assert f'href="/symbols/{symbol}?lang=vi"' in page
    assert "<th>h5</th>" in page
    assert "<th>h20</th>" in page


def test_a_missing_symbol_shows_its_reason_in_the_overview(repository: SqliteRepository) -> None:
    store(repository, default_forecasts(skip=["VNM"]))

    page = overview_page(repository)

    assert 'href="/symbols/VNM?lang=vi"' in page
    assert '<td class="muted">' in page  # ô trống có chữ, không để trắng


def test_the_overview_rates_each_symbol_and_shows_the_direction_of_each_method(
    repository: SqliteRepository,
) -> None:
    store(repository, detailed_forecasts(), signals=SIGNALS)

    page = overview_page(repository)

    assert '<strong class="up">Tốt</strong>' in page  # SSI: hai khung đều tăng
    assert "<td>Trái chiều</td>" in page  # MBB: h5 tăng, h20 giảm
    assert "Chưa rõ<br>nghiêng về tốt" in page  # VNM: chỉ có dự báo bất định
    assert 'momentum: <span class="down">giảm</span> · trend: <span class="up">tăng</span>' in page
    assert "không phải lời khuyên mua bán" in page


def test_the_overview_shows_earlier_periods_with_a_link_to_the_history(
    repository: SqliteRepository,
) -> None:
    old = forecast("VNM", date(2024, 5, 2), "h5", "DOWN", uncertain=True)
    store(repository, [*default_forecasts(skip=["VNM"]), old])

    page = overview_page(repository)

    assert page.count('27/06 <span class="up">tăng</span>') == 2  # MBB: h5 và h20
    assert '02/05 <span class="down">giảm?</span>' in page  # đã đáo hạn nhưng vẫn là kỳ trước
    assert 'href="/history?symbol=VNM&amp;lang=vi"' in page


def test_an_inherited_cell_names_the_session_it_comes_from(repository: SqliteRepository) -> None:
    store(repository, [*default_forecasts(skip=["VNM"]), forecast("VNM", PREVIOUS, "h5", "DOWN")])

    page = overview_page(repository)

    assert page.count("Kế thừa từ phiên 2024-06-27, chưa đáo hạn.") == 1
    assert '<strong class="down">Xấu</strong>' in page


def test_an_empty_database_gives_an_empty_overview_page(repository: SqliteRepository) -> None:
    page = overview_page(repository, latest_data=None, expected_session=None)

    assert "Chưa có dự báo thật nào." in page
    assert "Chưa có dữ liệu giá nào." in page


def test_the_symbol_page_has_the_opposing_reasons_and_each_method(
    repository: SqliteRepository,
) -> None:
    page = symbol_page(repository)

    assert "Lý do ngược chiều" in page
    assert "Khối lượng giảm" in page
    assert "trend" in page
    assert "momentum" in page


def test_a_missing_figure_says_there_is_no_chart(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    page = symbol_page(repository, reports_dir=tmp_path / "reports")

    assert "chưa có biểu đồ" in page
    assert "<img" not in page


def test_an_existing_figure_is_an_image_tag_not_inline_markup(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    reports = tmp_path / "reports"
    target = figure_path(reports, SESSION, "vi", "MBB")
    target.parent.mkdir(parents=True)
    target.write_text("<svg><script>evil()</script></svg>", encoding="utf-8")

    page = symbol_page(repository, reports_dir=reports)

    assert f'<img src="/figures/{SESSION}/MBB.svg"' in page
    assert "evil()" not in page


def test_the_approvals_page_is_empty_and_points_to_the_command_line() -> None:
    page = RENDERER.approvals("vi", ApprovalView(), banner())

    assert "Chưa có mục nào chờ duyệt." in page
    assert "dòng lệnh" in page


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_a_waiting_state_is_shown_with_the_command_and_without_any_form(
    repository: SqliteRepository, lang: Any
) -> None:
    store_states(repository)

    page = RENDERER.approvals(lang, approvals(repository), banner(pending_approvals=1))
    content = page[page.index("<h1>") :]  # bỏ thanh điều hướng, nơi có nút đăng xuất

    assert "sa state approve waiting" in content
    assert "2024-05-31" in content
    assert "noninferiority" in content
    assert "0.600" in content
    assert "0.500" in content
    assert "<form" not in content
    assert "<button" not in content
    if lang == "en":
        assert DIACRITICS.findall(visible_text(page)) == []


def test_the_text_of_a_waiting_state_is_escaped() -> None:
    evil = "<script>x</script>"
    item = {
        "state_id": evil,
        "cutoff": SESSION,
        "waiting_sessions": 1,
        "weights": [
            {"horizon": evil, "analyzer_id": evil, "before": 0.1, "after": 0.2, "change": 0.1}
        ],
        "guards": [
            {"horizon": evil, "name": evil, "status": "passed", "value": None, "limit": None}
        ],
        "command": f"sa state approve {evil}",
    }

    page = RENDERER.approvals("vi", ApprovalView((item,)), banner())

    assert "<script" not in page
    assert "&lt;script&gt;" in page


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_safe_mode_is_shown_on_every_page_with_a_banner(
    repository: SqliteRepository, lang: Any
) -> None:
    store(repository, default_forecasts())
    warned = {"alerts": (OpenAlert("safe_mode", "safe_mode", "sa monitor resume"),)}
    pages = [
        overview_page(repository, lang, **warned),
        RENDERER.approvals(lang, ApprovalView(), banner(**warned)),
        RENDERER.error(lang, 500, banner=banner(**warned)),
    ]

    for page in pages:
        assert "sa monitor resume" in page
        assert 'class="banner warn"' in page


# --- hiệu quả thực tế -------------------------------------------------------------------------


def test_the_empty_performance_page_says_no_forecast_has_matured(
    repository: SqliteRepository,
) -> None:
    view: ScorecardView = performance_view(repository=repository, locales=LOCALES, lang="vi")

    assert "chưa có dự báo đáo hạn" in RENDERER.performance("vi", view, banner())


def test_a_cell_without_enough_samples_shows_value_and_interval_but_no_good_or_bad_class(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    page = performance_page(repository, tmp_path)

    assert "chưa đủ mẫu" in page
    rows = [line for line in page.splitlines() if "chưa đủ mẫu" in line and line.startswith("<tr>")]
    assert rows
    for row in rows:
        assert "quality-good" not in row
        assert "quality-bad" not in row
    # Ô có mẫu nhưng chưa đủ vẫn hiện giá trị thật và khoảng tin cậy; ô n = 0 không có số nào.
    with_numbers = [row for row in rows if re.search(r"\d\.\d{3}", row)]
    assert with_numbers
    assert all("(" in row for row in with_numbers)


def test_the_performance_page_has_one_section_per_model_spec(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    page = performance_page(repository, tmp_path)

    assert SPEC_A in page
    assert SPEC_B in page


# --- từ ngữ -----------------------------------------------------------------------------------


def test_an_uncalibrated_forecast_is_a_confidence_score_never_a_probability(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts())

    vi = overview_page(repository, "vi")
    en = overview_page(repository, "en")

    assert "điểm tin cậy" in vi
    assert "xác suất" not in vi.lower()
    assert "confidence score" in en
    assert "probability" not in en.lower()


def visible_text(page: str) -> str:
    """Chữ hiển thị, bỏ chân trang miễn trừ (luôn song ngữ)."""
    return re.sub(r'<footer class="disclaimer">.*?</footer>', "", page, flags=re.S)


@pytest.mark.parametrize("name", ["login", "overview", "performance", "approvals", "error-404"])
def test_an_english_page_has_no_vietnamese_letters_outside_the_source_data(
    repository: SqliteRepository, tmp_path: Path, name: str
) -> None:
    page = visible_text(every_page(repository, tmp_path, "en")[name])

    assert DIACRITICS.findall(page) == []


def test_an_english_symbol_page_has_no_vietnamese_letters_outside_the_stored_text(
    repository: SqliteRepository,
) -> None:
    page = visible_text(symbol_page(repository, "en"))
    stored = ("Khối lượng giảm", "Động lượng đang yếu đi")  # lý do của phương pháp: dữ liệu nguồn
    for text in stored:
        page = page.replace(text, "")

    assert DIACRITICS.findall(page) == []


def test_the_alerts_can_be_folded_and_the_summary_names_their_kinds() -> None:
    found = (OpenAlert("safe_mode", "a", "một"), OpenAlert("disk", "b", "hai"))

    page = RENDERER.approvals("vi", ApprovalView(), banner(alerts=found))
    summary = page.split("<summary>")[1].split("</summary>")[0]

    assert "2 cảnh báo đang mở" in summary
    assert "safe_mode, disk" in summary
    assert "một" not in summary
    assert "<details" not in RENDERER.approvals("vi", ApprovalView(), banner())
