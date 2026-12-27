"""Route HTML của dashboard (FR-015…FR-019): đăng nhập, chỉ đọc, tiêu đề bảo mật, miễn trừ."""

import html
import re
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from stock_analysis.core.challenger import ChallengerEvent, Promotion
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.web.views import figure_path
from tests.helpers.promotion_world import EXPERIMENT
from tests.helpers.report_world import GENERATED_AT, SESSION, SPEC, open_repository, symbols
from tests.helpers.web_world import API_KEY, CANDIDATE, PASSWORD, USER, WebWorld, login
from tests.unit.test_web_render import DIACRITICS
from tests.unit.test_web_views import SIGNALS, detailed_forecasts

# Vòng lặp asyncio trên Windows cần một cặp socket nội bộ; TestClient không mở cổng nào.
pytestmark = pytest.mark.enable_socket

REVIEW_PAGES = ("/history", "/comparison", "/weights", "/reports", "/backtests")
PAGES = ("/", "/symbols/MBB", "/performance", "/approvals", *REVIEW_PAGES)
PUBLIC = {"/healthz", "/login"}


@pytest.fixture
def world(tmp_path: Path) -> WebWorld:
    found = WebWorld(tmp_path)
    found.seed()
    return found


def routes(app: FastAPI) -> list[tuple[str, frozenset[str]]]:
    """(đường dẫn, phương thức) của mọi route, từ mô tả của chính FastAPI."""
    found = [
        (path, frozenset(method.upper() for method in item))
        for path, item in app.openapi()["paths"].items()
    ]
    hidden = [
        (route.path, frozenset(route.methods or ()))
        for route in app.routes
        if isinstance(route, APIRoute) and not route.include_in_schema
    ]
    assert found, "không tìm thấy route nào"
    return found + hidden


def concrete(path: str) -> str:
    values = {
        "{symbol}": "MBB",
        "{day}": SESSION.isoformat(),
        "{forecast_id}": "x",
        "{run_id}": "x",
    }
    for name, value in values.items():
        path = path.replace(name, value)
    assert "{" not in path, path
    return path


def has_disclaimer(text: str) -> bool:
    plain = html.unescape(text)
    return VIETNAMESE in plain and ENGLISH in plain


# --- kiểm quyền -------------------------------------------------------------------------------


def test_every_route_but_two_needs_a_login(world: WebWorld) -> None:
    app = world.app()
    client = world.client(app)
    checked = 0
    for path, methods in routes(app):
        if path in PUBLIC:
            continue
        for method in methods:
            answer = client.request(method, concrete(path))
            assert answer.status_code == 401, (method, path)
            assert has_disclaimer(answer.text), path
            if path.startswith("/api"):
                assert answer.headers["content-type"] == "application/json"
            else:
                assert 'name="password"' in answer.text
            checked += 1
    assert checked >= 18


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json", "/khong-co", "/api/khong-co"])
def test_paths_that_do_not_exist_look_the_same_to_a_stranger(world: WebWorld, path: str) -> None:
    assert world.client().get(path).status_code == 401
    assert world.signed_in().get(path).status_code == 404


def test_healthz_says_only_that_it_is_alive(world: WebWorld) -> None:
    answer = world.client().get("/healthz")

    assert answer.status_code == 200
    assert answer.json() == {"status": "alive"}
    assert world.repositories == []


def test_a_correct_login_opens_every_page(world: WebWorld) -> None:
    client = world.signed_in()

    assert {path: client.get(path).status_code for path in PAGES} == dict.fromkeys(PAGES, 200)


@pytest.mark.parametrize(
    ("user", "password"),
    [(USER, "sai-mat-khau"), ("nguoi-la", PASSWORD), ("", ""), (f"{USER} ", PASSWORD)],
)
def test_a_wrong_login_never_says_which_part_is_wrong(
    world: WebWorld, user: str, password: str
) -> None:
    client = world.client()

    answer = login(client, user, password)

    assert answer.status_code == 401
    assert "Đăng nhập không thành công." in html.unescape(answer.text)
    assert "sa_session" not in answer.headers.get("set-cookie", "")
    assert client.get("/").status_code == 401


def test_too_many_wrong_logins_are_blocked_even_with_the_right_password(world: WebWorld) -> None:
    client = world.client()
    for _ in range(world.config.delivery.dashboard.login_max_attempts):
        assert login(client, password="sai").status_code == 401

    assert login(client).status_code == 429

    minutes = world.config.delivery.dashboard.login_window_minutes
    world.later(GENERATED_AT + timedelta(minutes=minutes, seconds=1))
    assert login(client).status_code == 303


def test_one_machine_does_not_lock_out_another(world: WebWorld) -> None:
    app = world.app()
    stranger = world.client(app, client=("198.51.100.7", 1000))
    for _ in range(world.config.delivery.dashboard.login_max_attempts + 1):
        login(stranger, password="sai")

    assert login(stranger).status_code == 429
    assert login(world.client(app, client=("198.51.100.8", 1000))).status_code == 303


def test_a_session_expires(world: WebWorld) -> None:
    client = world.signed_in()
    hours = world.config.delivery.dashboard.session_hours

    world.later(GENERATED_AT + timedelta(hours=hours, seconds=1))

    assert client.get("/").status_code == 401


def test_a_forged_session_is_refused(world: WebWorld) -> None:
    client = world.client()
    client.cookies.set("sa_session", "eyJ1c2VyIjoiYSIsImV4cCI6OTk5OTk5OTk5OX0.AAAA")

    assert client.get("/").status_code == 401


def test_logout_clears_the_session(world: WebWorld) -> None:
    client = world.signed_in()

    answer = client.post("/logout")

    assert answer.status_code == 303
    assert answer.headers["location"] == "/login"
    assert client.get("/").status_code == 401


def test_the_api_key_does_not_open_pages(world: WebWorld) -> None:
    assert world.client().get("/", headers={"X-API-Key": API_KEY}).status_code == 401


# --- quay lại trang đang xem ------------------------------------------------------------------


def test_login_returns_to_the_page_that_was_asked_for(world: WebWorld) -> None:
    client = world.client()

    page = client.get("/symbols/MBB")
    answer = login(client, next="/symbols/MBB")

    assert 'name="next" value="/symbols/MBB"' in page.text
    assert answer.headers["location"] == "/symbols/MBB"


@pytest.mark.parametrize(
    "target",
    ["https://evil.example", "//evil.example", "/\\evil.example", "/\t/evil.example", "x", ""],
)
def test_login_never_sends_the_reader_to_another_site(world: WebWorld, target: str) -> None:
    assert login(world.client(), next=target).headers["location"] == "/"


def test_a_huge_login_form_is_refused(world: WebWorld) -> None:
    answer = world.client().post("/login", content=b"user=" + b"a" * 100_000)

    assert answer.status_code == 413


# --- cookie và tiêu đề ------------------------------------------------------------------------


def test_the_session_cookie_is_locked_down(world: WebWorld) -> None:
    cookie = login(world.client()).headers["set-cookie"].lower()

    assert cookie.startswith("sa_session=")
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "secure" in cookie
    assert f"max-age={world.config.delivery.dashboard.session_hours * 3600}" in cookie


def answers(world: WebWorld) -> list[Any]:
    known, stranger = world.signed_in(), world.client()
    return [
        *(known.get(path) for path in (*PAGES, "/khong-co", "/api/health", "/api/khong-co")),
        *(stranger.get(path) for path in ("/", "/login", "/healthz", "/api/health")),
        login(stranger, password="sai"),
    ]


def test_every_answer_has_the_security_headers(world: WebWorld) -> None:
    for answer in answers(world):
        policy = answer.headers["content-security-policy"]
        assert "script-src 'none'" in policy
        assert "default-src 'none'" in policy
        assert "frame-ancestors 'none'" in policy
        assert answer.headers["x-content-type-options"] == "nosniff"
        assert answer.headers["referrer-policy"] == "no-referrer"
        assert answer.headers["cache-control"] == "no-store"


def test_a_reason_with_html_is_escaped(tmp_path: Path) -> None:
    world = WebWorld(tmp_path)
    world.seed(forecasts=detailed_forecasts(), signals=SIGNALS)

    page = world.signed_in().get("/symbols/MBB").text

    assert "<b>nhanh</b>" not in page
    assert "&lt;b&gt;nhanh&lt;/b&gt;" in page
    assert "<script" not in page


# --- hình -------------------------------------------------------------------------------------


def draw(world: WebWorld, symbol: str = "MBB", lang: Any = "vi", text: str = "<svg/>") -> None:
    path = figure_path(world.reports_dir, SESSION, lang, symbol)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_a_drawn_figure_is_served_as_an_image_in_the_language_of_the_reader(
    world: WebWorld,
) -> None:
    draw(world, lang="vi", text="<svg>vi</svg>")
    draw(world, lang="en", text="<svg>en</svg>")
    client = world.signed_in()
    url = f"/figures/{SESSION}/MBB.svg"

    first = client.get(url)

    assert first.headers["content-type"] == "image/svg+xml"
    assert first.text == "<svg>vi</svg>"
    assert url in client.get("/symbols/MBB?lang=en").text
    assert client.get(url).text == "<svg>en</svg>"


@pytest.mark.parametrize(
    "path",
    [
        "/figures/..%2f..%2fdb/MBB.svg",
        "/figures/%2e%2e/MBB.svg",
        "/figures/2024-06-28/..%2fMBB.svg",
        "/figures/2024-06-28/..%5cMBB.svg",
        "/figures/2024-06-28/XXX.svg",
        "/figures/2024-06-28/mbb.svg",
        "/figures/20240628/MBB.svg",
        "/figures/khong-phai-ngay/MBB.svg",
        "/figures/2024-06-28/VCB.svg",
    ],
)
def test_a_figure_outside_the_known_days_and_symbols_is_refused(world: WebWorld, path: str) -> None:
    draw(world)

    assert world.signed_in().get(path).status_code == 404


# --- chỉ đọc, miễn trừ, banner, ngôn ngữ ------------------------------------------------------


def test_only_login_and_logout_accept_anything_but_get(world: WebWorld) -> None:
    writers = {path for path, methods in routes(world.app()) if methods - {"GET", "HEAD"}}

    assert writers == {"/login", "/logout"}


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_no_page_or_endpoint_accepts_a_write(world: WebWorld, method: str) -> None:
    client = world.signed_in()

    for path in (*PAGES, "/api/approvals", "/api/forecasts"):
        assert client.request(method, path).status_code == 405, path


def test_every_page_carries_the_disclaimer_and_the_banner(world: WebWorld) -> None:
    client = world.signed_in()

    for path in (*PAGES, "/khong-co", "/symbols/XXX"):
        page = client.get(path).text
        assert has_disclaimer(page), path
        assert 'class="banner' in page, path
    assert has_disclaimer(world.client().get("/login").text)


def test_the_overview_shows_five_symbols_and_two_horizons(world: WebWorld) -> None:
    page = world.signed_in().get("/").text

    for symbol in symbols():
        assert f"/symbols/{symbol}" in page
    assert "h5" in page
    assert "h20" in page


def test_the_language_follows_the_link_then_the_cookie(world: WebWorld) -> None:
    client = world.signed_in()

    assert '<html lang="vi">' in client.get("/").text
    assert '<html lang="en">' in client.get("/?lang=en").text
    assert '<html lang="en">' in client.get("/performance").text
    assert '<html lang="en">' in client.get("/performance?lang=xx").text
    assert '<html lang="vi">' in client.get("/?lang=vi").text


def test_an_unknown_symbol_is_a_404_page(world: WebWorld) -> None:
    answer = world.signed_in().get("/symbols/XXX")

    assert answer.status_code == 404
    assert "text/html" in answer.headers["content-type"]


# --- các trang xem lại (spec 003, US5) --------------------------------------------------------


@pytest.fixture(scope="module")
def months(tmp_path_factory: pytest.TempPathFactory) -> tuple[WebWorld, dict[str, str]]:
    """Dữ liệu ba tháng, và đường dẫn của từng trang mới. Các test chỉ đọc nên dùng chung."""
    found = WebWorld(tmp_path_factory.mktemp("months"))
    run_id = found.seed_months()
    return found, {
        "history": "/history?symbol=MBB&from=2024-05-06&to=2024-06-28",
        "comparison": "/comparison",
        "weights": "/weights",
        "weekly": "/reports?type=weekly&date=2024-06-28",
        "review": "/reports?type=review",
        "backtests": "/backtests",
        "backtest": f"/backtests/{run_id}",
        "approvals": "/approvals",
    }


def with_language(path: str, lang: str) -> str:
    return f"{path}{'&' if '?' in path else '?'}lang={lang}"


def visible(page: str) -> str:
    """Nội dung chính: bỏ phần đầu trang, chân trang, và báo cáo backtest lưu bằng tiếng Việt."""
    body = page[page.index("<h1>") :].partition('<footer class="disclaimer">')[0]
    body = body.replace("mô hình mới tốt hơn", "")  # giả thuyết của thí nghiệm: dữ liệu nguồn
    return re.sub(r"<pre>.*?</pre>", "", body, flags=re.S)


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_every_review_page_is_complete_in_both_languages(
    months: tuple[WebWorld, dict[str, str]], lang: str
) -> None:
    world, paths = months
    client = world.signed_in()
    expected = {
        "history": "2024-06-28",
        "comparison": CANDIDATE,
        "weights": "2024-05-31",
        "weekly": "2024-W26",
        "review": "2024-06",
        "backtests": "ung-vien",
        "backtest": CANDIDATE,
        "approvals": f"sa promote --spec {CANDIDATE}",
    }

    for name, path in paths.items():
        answer = client.get(with_language(path, lang))
        assert answer.status_code == 200, name
        assert has_disclaimer(answer.text), name
        assert expected[name] in visible(answer.text), name
        assert "ui." not in visible(answer.text), name
        assert "<script" not in answer.text, name
        if lang == "en":
            assert DIACRITICS.findall(visible(answer.text)) == [], name


def test_no_review_page_offers_an_approval_or_a_promotion(
    months: tuple[WebWorld, dict[str, str]],
) -> None:
    world, paths = months
    client = world.signed_in()

    for name, path in paths.items():
        content = visible(client.get(path).text)
        assert 'method="post"' not in content, name
        forms = re.findall(r"<form[^>]*>", content)
        assert forms == (['<form method="get" action="/history">'] if name == "history" else [])
        assert content.count("<button") == len(forms), name
        assert not re.search(r'(href|action)="[^"]*(approve|promote)\b', content), name


def test_every_review_page_needs_a_login(months: tuple[WebWorld, dict[str, str]]) -> None:
    world, paths = months
    stranger = world.client()

    for path in paths.values():
        assert stranger.get(path).status_code == 401
        assert CANDIDATE not in stranger.get(path).text


def test_the_menu_leads_to_every_review_page(world: WebWorld) -> None:
    page = world.signed_in().get("/").text

    for path in ("/history", "/comparison", "/weights", "/reports", "/backtests"):
        assert f'href="{path}?lang=vi"' in page


def test_the_language_switch_keeps_the_filters(
    months: tuple[WebWorld, dict[str, str]],
) -> None:
    world, paths = months

    page = html.unescape(world.signed_in().get(paths["history"]).text)

    assert 'href="/history?symbol=MBB&from=2024-05-06&to=2024-06-28&lang=en"' in page


def test_the_stored_report_of_a_backtest_is_escaped(
    months: tuple[WebWorld, dict[str, str]],
) -> None:
    world, paths = months

    page = world.signed_in().get(paths["backtest"]).text

    assert "&lt;b&gt;0,41&lt;/b&gt;" in page
    assert "<b>0,41</b>" not in page


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("/history?symbol=XXX", 404),
        ("/history?from=hom-qua", 422),
        ("/history?page=0", 422),
        ("/history?page=99", 200),
        ("/history?from=&to=", 200),
        ("/reports?type=khac", 422),
        ("/reports?date=hom-qua", 422),
        ("/backtests/khong-co", 404),
        ("/backtests/..%2f..%2fdb", 404),
        ("/backtests?page=abc", 422),
    ],
)
def test_a_bad_address_gives_a_page_not_a_crash(world: WebWorld, path: str, status: int) -> None:
    answer = world.signed_in().get(path)

    assert answer.status_code == status
    assert "text/html" in answer.headers["content-type"]
    assert has_disclaimer(answer.text)


def test_the_review_pages_open_on_an_almost_empty_store(world: WebWorld) -> None:
    client = world.signed_in()

    for path in REVIEW_PAGES:
        assert client.get(path).status_code == 200, path


def test_a_champion_that_learns_shows_its_waiting_states(tmp_path: Path) -> None:
    """Chỉ file phủ của champion bật tự học, cấu hình gốc thì không."""
    world = WebWorld(tmp_path)
    world.seed_months()
    repository = open_repository(world.db_path.parent)
    experiment = repository.get_experiment(EXPERIMENT)
    assert experiment is not None
    repository.save_promotion(
        Promotion(
            old_spec="specCU",
            new_spec=SPEC,
            experiment_id=EXPERIMENT,
            overlay={"learning": {"enabled": True}},
            conditions=(),
            approver="vinh",
            note="bật tự học",
            at=GENERATED_AT - timedelta(days=9),
            effective_from=SESSION - timedelta(days=7),
        ),
        experiment,
        ChallengerEvent(
            model_spec_version=CANDIDATE,
            experiment_id=EXPERIMENT,
            kind="opened",
            actor="vinh",
            at=GENERATED_AT,
        ),
    )
    repository.close()

    page = world.signed_in().get("/approvals").text

    assert "sa state approve state-new" in page
    assert "Có 1 mục đang chờ bạn duyệt." in page


# --- lỗi trong máy chủ ------------------------------------------------------------------------


def test_a_missing_database_gives_a_plain_error_page(tmp_path: Path) -> None:
    client = WebWorld(tmp_path).signed_in()

    page, data = client.get("/"), client.get("/api/health")

    for answer in (page, data):
        assert answer.status_code == 500
        assert has_disclaimer(answer.text)
        assert "sqlite" not in answer.text.lower()
        assert "script-src 'none'" in answer.headers["content-security-policy"]


def test_every_connection_is_read_only_and_closed(world: WebWorld) -> None:
    client: TestClient = world.signed_in()
    for path in (*PAGES, "/khong-co", "/api/forecasts"):
        client.get(path)

    assert world.repositories
    assert all(item.read_only and item._connection is None for item in world.repositories)


# --- không cần đăng nhập -----------------------------------------------------------------------


@pytest.fixture
def open_world(world: WebWorld) -> WebWorld:
    world.with_login = False
    return world


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:8000", "[::1]:8000"])
@pytest.mark.parametrize("path", [*PAGES, "/api/health"])
def test_without_login_every_page_opens_on_this_machine(
    open_world: WebWorld, host: str, path: str
) -> None:
    shown = open_world.client().get(path, headers={"Host": host})

    assert shown.status_code == 200
    assert "/logout" not in shown.text


@pytest.mark.parametrize("host", ["evil.example", "localhost.evil.example", "203.0.113.5:8000"])
@pytest.mark.parametrize("path", [*PAGES, "/api/health", "/khong-co"])
def test_without_login_any_other_name_is_refused(
    open_world: WebWorld, host: str, path: str
) -> None:
    shown = open_world.client().get(
        path, headers={"Host": host, "X-Forwarded-Host": "localhost", "X-API-Key": API_KEY}
    )

    assert shown.status_code == 403
    assert "MBB" not in shown.text


def test_without_login_the_login_page_leads_to_the_overview(open_world: WebWorld) -> None:
    client = open_world.client()

    for shown in (client.get("/login"), login(client)):
        assert (shown.status_code, shown.headers["location"]) == (303, "/")
        assert "set-cookie" not in shown.headers


# --- lọc và ghim mã ---------------------------------------------------------------------------


def listed(page: str) -> list[str]:
    return re.findall(r'href="/symbols/([A-Z0-9]+)\?', page)


def test_the_overview_filters_by_symbol_and_keeps_the_filter_in_links(world: WebWorld) -> None:
    page = world.signed_in().get("/?q=mb&trend=").text

    assert listed(page) == ["MBB"]
    assert 'href="/?q=mb&amp;lang=en"' in page or 'href="/?q=mb&lang=en"' in page


def test_a_pinned_symbol_comes_first_and_can_be_unpinned(world: WebWorld) -> None:
    client = world.signed_in()
    last = symbols()[-1]

    answer = client.get(f"/?q={last}&pin={last}", follow_redirects=False)

    assert answer.status_code == 303
    assert answer.headers["location"] == f"/?q={last}"
    cookie = answer.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert listed(client.get("/").text) == [last, *symbols()[:-1]]
    assert listed(client.get("/?pinned=1").text) == [last]
    assert client.get(f"/?unpin={last}").headers["location"] == "/"
    assert listed(client.get("/").text) == list(symbols())
    assert listed(client.get("/?pinned=1").text) == []


@pytest.mark.parametrize(
    ("query", "status"),
    [("pin=XXX", 404), ("unpin=%3Cb%3E", 404), ("trend=LEN", 422), ("q=" + "a" * 65, 422)],
)
def test_a_bad_filter_or_pin_is_refused(world: WebWorld, query: str, status: int) -> None:
    answer = world.signed_in().get(f"/?{query}", follow_redirects=False)

    assert answer.status_code == status
    assert "set-cookie" not in answer.headers


def test_a_search_text_is_escaped(world: WebWorld) -> None:
    page = world.signed_in().get("/", params={"q": '"><img src=x>'}).text

    assert "<img" not in page
    assert listed(page) == []


def test_a_stranger_cannot_pin(world: WebWorld) -> None:
    answer = world.client().get("/?pin=MBB", follow_redirects=False)

    assert answer.status_code == 401
    assert "set-cookie" not in answer.headers
