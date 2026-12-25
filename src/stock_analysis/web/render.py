"""Dựng trang HTML của dashboard từ view-model (FR-015…FR-019). Không biết FastAPI.

Mọi chữ giao diện đi qua `t()` (mục `ui` của `locales/<ngôn ngữ>.yaml`); mọi giá trị chèn vào trang
được Jinja thoát ký tự đặc biệt (autoescape bật cho `.html.j2`). Mỗi trang, kể cả trang đăng nhập
và trang lỗi, đều có chân trang miễn trừ trách nhiệm song ngữ và không có thẻ `<script>`.
"""

from typing import Any

import jinja2

from stock_analysis.core.models import Language
from stock_analysis.reporting.disclaimer import add_to_html
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.scorecard_report import ScorecardView
from stock_analysis.web.banner import Banner
from stock_analysis.web.i18n import Translator
from stock_analysis.web.views import ApprovalView, OverviewView, SymbolView

_PAGES = ("overview", "performance", "approvals")


class _Text:
    """Các chuỗi dùng chung của mọi trang: nhãn xu thế, tên điểm số, ngày."""

    def __init__(self, locales: Locales, lang: Language) -> None:
        self._locales = locales
        self.lang = lang
        self.translator = Translator(locales, lang)

    def t(self, key: str, **values: object) -> str:
        return self.translator.t(key, **values)

    def label(self, label: str) -> str:
        return self._locales.lookup(self.lang, f"explain.labels.{label}")

    def term(self, *, calibrated: bool) -> str:
        """“xác suất” chỉ khi điểm đã hiệu chỉnh; còn lại luôn là “điểm tin cậy”."""
        name = "probability" if calibrated else "confidence"
        return self._locales.lookup(self.lang, f"explain.score_term.{name}")


def _environment() -> jinja2.Environment:
    environment = jinja2.Environment(
        loader=jinja2.PackageLoader("stock_analysis.web", "templates"),
        autoescape=jinja2.select_autoescape(["html", "j2"], default=True),
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    environment.filters["pct"] = lambda value: f"{value:.0%}"
    environment.filters["price"] = lambda value: f"{value:,.0f}"
    environment.filters["day"] = lambda value: "—" if value is None else value.isoformat()
    return environment


class Renderer:
    """Dựng từng trang của dashboard ở ngôn ngữ cho trước."""

    def __init__(self, locales: Locales, *, with_logout: bool = True) -> None:
        self._locales = locales
        self._with_logout = with_logout
        self._environment = _environment()

    def _page(
        self, name: str, lang: Language, *, path: str, banner: Banner | None, **variables: Any
    ) -> str:
        text = _Text(self._locales, lang)
        template = self._environment.get_template(f"{name}.html.j2")
        other: Language = "en" if lang == "vi" else "vi"
        html = template.render(
            lang=lang,
            other_lang=other,
            path=path,
            page=name,
            pages=_PAGES,
            banner=banner,
            with_logout=self._with_logout,
            t=text.t,
            label=text.label,
            term=text.term,
            **variables,
        )
        return add_to_html(html)

    def login(self, lang: Language, *, error: str | None = None, next_path: str = "/") -> str:
        """Trang đăng nhập. `error` là khóa `ui.*` của thông báo lỗi (không bao giờ nói rõ
        sai tên hay sai mật khẩu)."""
        return self._page("login", lang, path="/login", banner=None, error=error, next=next_path)

    def overview(self, lang: Language, view: OverviewView, banner: Banner) -> str:
        return self._page(
            "overview",
            lang,
            path="/",
            banner=banner,
            view=view,
            by_cell={(cell.symbol, cell.horizon): cell for cell in view.cells},
            absent={item.symbol: item for item in view.missing},
        )

    def symbol(self, lang: Language, view: SymbolView, banner: Banner) -> str:
        return self._page("symbol", lang, path=f"/symbols/{view.symbol}", banner=banner, view=view)

    def performance(self, lang: Language, view: ScorecardView, banner: Banner) -> str:
        return self._page("performance", lang, path="/performance", banner=banner, view=view)

    def approvals(self, lang: Language, view: ApprovalView, banner: Banner) -> str:
        return self._page("approvals", lang, path="/approvals", banner=banner, view=view)

    def error(self, lang: Language, status: int, *, banner: Banner | None = None) -> str:
        """Trang lỗi 401/403/404/429/500; mã khác dùng câu chung. Không nêu chi tiết nội bộ."""
        return self._page("error", lang, path="/", banner=banner, status=status)
