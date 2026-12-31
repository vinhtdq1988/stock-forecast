"""Máy chủ web của dashboard: route HTML, đăng nhập, kiểm quyền và tiêu đề bảo mật (FR-015…FR-019).

Kiểm quyền nằm ở một middleware chung: route mới tự động cần đăng nhập, quên khai báo cũng không
lộ. Chạy không đăng nhập (`credentials` là `None`) thì chỉ nhận yêu cầu gửi tới `localhost`.
Ngoài `POST /login` và `POST /logout`, không route nào nhận phương thức ghi.
"""

import logging
import threading
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import date, timedelta
from http import HTTPStatus
from typing import Annotated, Any, Literal
from urllib.parse import parse_qs, urlencode

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from stock_analysis.core.models import Language
from stock_analysis.reporting.disclaimer import add_to_json
from stock_analysis.web import views
from stock_analysis.web.api import API_PREFIX, create_router
from stock_analysis.web.auth import (
    LoginLimiter,
    create_session,
    verify_api_key,
    verify_login,
    verify_session,
)
from stock_analysis.web.backtests import backtest_view, backtests_view
from stock_analysis.web.banner import Banner
from stock_analysis.web.comparison import comparison_view
from stock_analysis.web.context import DashboardContext
from stock_analysis.web.history import history_view
from stock_analysis.web.i18n import pick_language
from stock_analysis.web.overview_filter import (
    OverviewFilter,
    Trend,
    read_favorites,
    write_favorites,
)
from stock_analysis.web.periodic import PeriodicKind, periodic_view
from stock_analysis.web.render import Renderer
from stock_analysis.web.settings import DashboardCredentials
from stock_analysis.web.weights import weights_view

SESSION_COOKIE = "sa_session"
LANGUAGE_COOKIE = "sa_lang"
FAVORITES_COOKIE = "sa_pins"
API_KEY_HEADER = "X-API-Key"
# Tên được chấp nhận khi chạy không đăng nhập. Trang web lạ có thể trỏ tên miền của nó về máy người
# xem (DNS rebinding); khi đó `Host` là tên miền ấy nên bị từ chối.
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
PUBLIC_PATHS = frozenset({"/healthz", "/login"})
MAX_FORM_BYTES = 8 * 1024
LANGUAGE_COOKIE_SECONDS = 365 * 24 * 3600
FAVORITES_COOKIE_SECONDS = 365 * 24 * 3600
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; script-src 'none'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}

logger = logging.getLogger(__name__)
Handler = Callable[[Request], Awaitable[Response]]


def safe_next(target: str) -> str:
    """Đường dẫn trong chính trang này, để sau khi đăng nhập không bị đưa sang trang khác."""
    inside = target.startswith("/") and not target.startswith("//")
    if not inside or "\\" in target or not target.isprintable():
        return "/"
    return target


async def read_form(request: Request) -> dict[str, str]:
    """Form đăng nhập (`application/x-www-form-urlencoded`), giới hạn cỡ khi đang đọc."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_FORM_BYTES:
            raise HTTPException(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
    fields = parse_qs(body.decode("utf-8", errors="replace"), keep_blank_values=True)
    return {name: values[0] for name, values in fields.items()}


class Gate:
    """Kiểm mật khẩu và khóa API, có giới hạn số lần sai theo địa chỉ máy gửi.

    Mỗi lần chỉ kiểm một yêu cầu: băm tốn nhiều bộ nhớ, và kiểm song song thì vượt được giới hạn.
    """

    def __init__(self, context: DashboardContext, credentials: DashboardCredentials) -> None:
        settings = context.config.delivery.dashboard
        self._credentials = credentials
        self._lock = threading.Lock()
        self._limiter = LoginLimiter(
            max_attempts=settings.login_max_attempts,
            window=timedelta(minutes=settings.login_window_minutes),
            now=context.clock.now,
        )

    def _check(self, client: str, verify: Callable[[], bool]) -> HTTPStatus:
        with self._lock:
            if self._limiter.blocked(client):
                return HTTPStatus.TOO_MANY_REQUESTS
            if verify():
                self._limiter.record_success(client)
                return HTTPStatus.OK
            self._limiter.record_failure(client)
        logger.warning("đăng nhập sai từ %s", client, extra={"event": "login_failed"})
        return HTTPStatus.UNAUTHORIZED

    def login(self, client: str, user: str, password: str) -> HTTPStatus:
        known = self._credentials
        return self._check(
            client,
            lambda: verify_login(
                user, password, expected_user=known.user, stored=known.password_hash
            ),
        )

    def api_key(self, client: str, key: str) -> HTTPStatus:
        return self._check(client, lambda: verify_api_key(key, self._credentials.api_key_hash))


def client_of(request: Request) -> str:
    return request.client.host if request.client else "?"


def create_app(context: DashboardContext) -> FastAPI:
    """Ứng dụng web chỉ đọc trên `context`."""
    # `/docs` và `/openapi.json` tắt hẳn; `app.openapi()` vẫn dùng được trong test.
    app = FastAPI(title="stock-analysis dashboard", docs_url=None, redoc_url=None, openapi_url=None)
    credentials = context.credentials
    renderer = Renderer(context.locales, with_logout=credentials is not None)
    gate = Gate(context, credentials) if credentials else None
    settings = context.config.delivery.dashboard

    # --- dùng chung ---------------------------------------------------------------------------

    def language(request: Request) -> Language:
        return pick_language(
            query=request.query_params.get("lang"),
            cookie=request.cookies.get(LANGUAGE_COOKIE),
            default=context.config.delivery.language,
        )

    def is_api(request: Request) -> bool:
        path = request.url.path
        return path == API_PREFIX or path.startswith(f"{API_PREFIX}/")

    def set_cookie(response: Response, name: str, value: str, seconds: int) -> None:
        response.set_cookie(
            name,
            value,
            max_age=seconds,
            httponly=True,
            secure=settings.cookie_secure,
            samesite="strict",
        )

    def signed_in(request: Request) -> bool:
        if credentials is None:
            return request.url.hostname in LOCAL_HOSTS
        token = request.cookies.get(SESSION_COOKIE, "")
        user = verify_session(token, credentials.session_secret, now=context.clock.now())
        return user == credentials.user

    def api_error(request: Request, status: int, message: str) -> Response:
        body = add_to_json({"lang": language(request), "error": message})
        return JSONResponse(body, status_code=status)

    def error_banner() -> Banner | None:
        """Banner cho trang lỗi. Chính kho đang lỗi thì trang vẫn phải hiện, không có banner."""
        try:
            with context.open_repository() as repository:
                return context.banner(repository)
        except Exception:
            logger.exception("không dựng được banner", extra={"event": "banner_failed"})
            return None

    async def error(request: Request, status: int) -> Response:
        if is_api(request):
            return api_error(request, status, HTTPStatus(status).phrase)
        banner = None
        if status != HTTPStatus.INTERNAL_SERVER_ERROR and signed_in(request):
            banner = await run_in_threadpool(error_banner)
        return HTMLResponse(renderer.error(language(request), status, banner=banner), status)

    def login_page(
        request: Request, status: int, *, problem: str | None = None, target: str = "/"
    ) -> Response:
        page = renderer.login(language(request), error=problem, next_path=target)
        return HTMLResponse(page, status)

    async def refusal(request: Request) -> Response | None:
        """Phản hồi từ chối, hoặc `None` khi yêu cầu được đi tiếp."""
        if request.url.path in PUBLIC_PATHS or signed_in(request):
            return None
        if gate is None:
            return await error(request, HTTPStatus.FORBIDDEN)
        if not is_api(request):
            target = request.url.path if request.method == "GET" else "/"
            return login_page(request, HTTPStatus.UNAUTHORIZED, target=safe_next(target))
        status = HTTPStatus.UNAUTHORIZED
        if key := request.headers.get(API_KEY_HEADER):
            status = await run_in_threadpool(gate.api_key, client_of(request), key)
        return None if status == HTTPStatus.OK else await error(request, status)

    # --- middleware và lỗi --------------------------------------------------------------------

    @app.middleware("http")
    async def guard(request: Request, call_next: Handler) -> Response:
        try:
            response = await refusal(request) or await call_next(request)
        except Exception:
            # Chi tiết chỉ vào log; người xem nhận trang lỗi chung.
            logger.exception("lỗi khi trả lời yêu cầu", extra={"event": "request_failed"})
            response = await error(request, HTTPStatus.INTERNAL_SERVER_ERROR)
        chosen = request.query_params.get("lang")
        if chosen is not None and chosen == language(request):
            set_cookie(response, LANGUAGE_COOKIE, chosen, LANGUAGE_COOKIE_SECONDS)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, problem: StarletteHTTPException) -> Response:
        return await error(request, problem.status_code)

    @app.exception_handler(views.NotFoundError)
    async def not_found(request: Request, problem: views.NotFoundError) -> Response:
        if is_api(request):
            return api_error(request, HTTPStatus.NOT_FOUND, str(problem))
        return await error(request, HTTPStatus.NOT_FOUND)

    @app.exception_handler(RequestValidationError)
    async def bad_parameter(request: Request, problem: RequestValidationError) -> Response:
        if not is_api(request):
            return await error(request, HTTPStatus.UNPROCESSABLE_ENTITY)
        names = sorted({str(item["loc"][-1]) for item in problem.errors()})
        return api_error(
            request, HTTPStatus.UNPROCESSABLE_ENTITY, f"Tham số không hợp lệ: {', '.join(names)}"
        )

    # --- sống và đăng nhập --------------------------------------------------------------------

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/login", include_in_schema=False)
    def show_login(request: Request) -> Response:
        if gate is None:
            return RedirectResponse("/", HTTPStatus.SEE_OTHER)
        return login_page(request, HTTPStatus.OK)

    @app.post("/login", include_in_schema=False)
    async def submit_login(request: Request) -> Response:
        if gate is None or credentials is None:
            return RedirectResponse("/", HTTPStatus.SEE_OTHER)
        form = await read_form(request)
        target = safe_next(form.get("next", "/"))
        user = form.get("user", "")
        status = await run_in_threadpool(
            gate.login, client_of(request), user, form.get("password", "")
        )
        if status != HTTPStatus.OK:
            problem = "limited" if status == HTTPStatus.TOO_MANY_REQUESTS else "failed"
            return login_page(request, status, problem=problem, target=target)
        response = RedirectResponse(target, HTTPStatus.SEE_OTHER)
        token = create_session(
            user,
            credentials.session_secret,
            now=context.clock.now(),
            hours=settings.session_hours,
        )
        set_cookie(response, SESSION_COOKIE, token, settings.session_hours * 3600)
        return response

    @app.post("/logout", include_in_schema=False)
    def logout() -> Response:
        response = RedirectResponse("/login", HTTPStatus.SEE_OTHER)
        response.delete_cookie(
            SESSION_COOKIE, httponly=True, secure=settings.cookie_secure, samesite="strict"
        )
        return response

    # --- trang --------------------------------------------------------------------------------

    def html(page: str) -> Response:
        return HTMLResponse(page)

    @app.get("/", include_in_schema=False)
    def overview(
        request: Request,
        q: Annotated[str, Query(max_length=64)] = "",
        trend: Trend = "",
        pinned: Literal["", "1"] = "",
        pin: str = "",
        unpin: str = "",
    ) -> Response:
        """`pin` và `unpin` chỉ đổi cookie của trình duyệt, rồi chuyển về địa chỉ không còn hai
        tham số đó để tải lại trang không ghim lại lần nữa."""
        chosen = OverviewFilter(text=q.strip(), trend=trend, pinned_only=bool(pinned))
        symbols = views.configured_symbols(context.config)
        favorites = read_favorites(request.cookies.get(FAVORITES_COOKIE), symbols)
        if pin or unpin:
            if not {pin, unpin} - {""} <= set(symbols):
                raise views.NotFoundError(pin or unpin)
            query = urlencode(chosen.params())
            response = RedirectResponse(f"/?{query}" if query else "/", HTTPStatus.SEE_OTHER)
            kept = write_favorites((favorites | ({pin} - {""})) - {unpin})
            set_cookie(response, FAVORITES_COOKIE, kept, FAVORITES_COOKIE_SECONDS)
            return response
        with context.open_repository() as repository:
            view = views.overview_view(
                repository=repository,
                config=context.config,
                calendar=context.calendar,
                now=context.clock.now(),
            )
            page = renderer.overview(
                language(request),
                view,
                context.banner(repository),
                chosen=chosen,
                favorites=favorites,
            )
            return html(page)

    @app.get("/symbols/{symbol}", include_in_schema=False)
    def symbol_page(request: Request, symbol: str) -> Response:
        lang = language(request)
        with context.open_repository() as repository:
            view = views.symbol_view(
                repository=repository,
                config=context.config,
                now=context.clock.now(),
                symbol=symbol,
                lang=lang,
                reports_dir=context.reports_dir,
            )
            return html(renderer.symbol(lang, view, context.banner(repository)))

    @app.get("/performance", include_in_schema=False)
    def performance(request: Request) -> Response:
        lang = language(request)
        with context.open_repository() as repository:
            view = views.performance_view(repository=repository, locales=context.locales, lang=lang)
            return html(renderer.performance(lang, view, context.banner(repository)))

    @app.get("/approvals", include_in_schema=False)
    def approvals(request: Request) -> Response:
        with context.open_repository() as repository:
            champion = context.champion_version(repository)
            view = views.approvals_view(
                repository=repository,
                config=context.champion_config(repository),
                calendar=context.calendar,
                now=context.clock.now(),
                current_version=champion,
            )
            candidates = views.promotion_candidates(
                repository=repository,
                config=context.config,
                calendar=context.calendar,
                clock=context.clock,
                champion_spec=champion,
                overlay_version=context.overlay_version,
            )
            view = replace(view, candidates=candidates)
            return html(renderer.approvals(language(request), view, context.banner(repository)))

    def day_of(name: str, value: str) -> date | None:
        """Ngày trong địa chỉ trang; form gửi ô trống thì coi như không chọn."""
        if not value:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, name) from None

    @app.get("/history", include_in_schema=False)
    def history(
        request: Request,
        symbol: str = "",
        start: Annotated[str, Query(alias="from")] = "",
        end: Annotated[str, Query(alias="to")] = "",
        page: Annotated[int, Query(ge=1)] = 1,
    ) -> Response:
        with context.open_repository() as repository:
            view = history_view(
                repository=repository,
                config=context.config,
                symbol=symbol or views.configured_symbols(context.config)[0],
                start=day_of("from", start),
                end=day_of("to", end),
                page=page,
            )
            return html(renderer.history(language(request), view, context.banner(repository)))

    @app.get("/comparison", include_in_schema=False)
    def comparison(request: Request) -> Response:
        with context.open_repository() as repository:
            view = comparison_view(
                repository=repository,
                config=context.config,
                calendar=context.calendar,
                clock=context.clock,
                champion_spec=context.champion_version(repository),
            )
            return html(renderer.comparison(language(request), view, context.banner(repository)))

    @app.get("/weights", include_in_schema=False)
    def weights(request: Request) -> Response:
        with context.open_repository() as repository:
            view = weights_view(
                repository=repository, champion_spec=context.champion_version(repository)
            )
            return html(renderer.weights(language(request), view, context.banner(repository)))

    @app.get("/reports", include_in_schema=False)
    def reports(
        request: Request,
        kind: Annotated[PeriodicKind, Query(alias="type")] = "weekly",
        day: Annotated[str, Query(alias="date")] = "",
    ) -> Response:
        lang = language(request)
        with context.open_repository() as repository:
            view = periodic_view(
                repository=repository,
                config=context.champion_config(repository),
                calendar=context.calendar,
                now=context.clock.now(),
                locales=context.locales,
                lang=lang,
                current_version=context.champion_version(repository),
                kind=kind,
                day=day_of("date", day),
            )
            return html(renderer.periodic(lang, view, context.banner(repository)))

    @app.get("/backtests", include_in_schema=False)
    def backtests(request: Request, page: Annotated[int, Query(ge=1)] = 1) -> Response:
        with context.open_repository() as repository:
            view = backtests_view(repository=repository, page=page, page_size=settings.page_size)
            return html(renderer.backtests(language(request), view, context.banner(repository)))

    @app.get("/backtests/{run_id}", include_in_schema=False)
    def backtest(request: Request, run_id: str) -> Response:
        with context.open_repository() as repository:
            view = backtest_view(
                repository=repository, run_id=run_id, backtests_dir=context.backtests_dir
            )
            return html(renderer.backtest(language(request), view, context.banner(repository)))

    @app.get("/figures/{day}/{symbol}.svg", include_in_schema=False)
    def figure(request: Request, day: str, symbol: str) -> Response:
        """Hình đã vẽ sẵn. Đường dẫn được dựng lại từ ngày và mã đã kiểm, không từ chữ gửi lên."""
        try:
            parsed = date.fromisoformat(day)
        except ValueError:
            raise views.NotFoundError(day) from None
        if parsed.isoformat() != day or symbol not in views.configured_symbols(context.config):
            raise views.NotFoundError(symbol)
        path = views.figure_path(context.reports_dir, parsed, language(request), symbol)
        try:
            content: Any = path.read_bytes()
        except FileNotFoundError:
            raise views.NotFoundError(symbol) from None
        return Response(content, media_type="image/svg+xml")

    app.include_router(create_router(context, language))
    return app
