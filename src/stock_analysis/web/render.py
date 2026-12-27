"""Dựng trang HTML của dashboard từ view-model (FR-015…FR-019). Không biết FastAPI.

Mọi chữ giao diện đi qua `t()` (mục `ui` của `locales/<ngôn ngữ>.yaml`); mọi giá trị chèn vào trang
được Jinja thoát ký tự đặc biệt (autoescape bật cho `.html.j2`). Mỗi trang, kể cả trang đăng nhập
và trang lỗi, đều có chân trang miễn trừ trách nhiệm song ngữ và không có thẻ `<script>`.
"""

from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

import jinja2
from markupsafe import Markup

from stock_analysis.core.models import Language
from stock_analysis.reporting.disclaimer import add_to_html
from stock_analysis.reporting.figures import history_svg, weights_svg
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.scorecard_report import ScorecardView
from stock_analysis.web.backtests import BacktestsView, BacktestView
from stock_analysis.web.banner import Banner
from stock_analysis.web.comparison import ComparisonView
from stock_analysis.web.history import HistoryRow, HistoryView
from stock_analysis.web.i18n import Translator
from stock_analysis.web.overview_filter import OverviewFilter, visible_symbols
from stock_analysis.web.periodic import PeriodicView
from stock_analysis.web.views import ApprovalView, OverviewView, SymbolView
from stock_analysis.web.weights import WeightsView

_PAGES = (
    "overview",
    "performance",
    "history",
    "comparison",
    "weights",
    "periodic",
    "backtests",
    "approvals",
)


def _query(values: Mapping[str, object]) -> str:
    """Phần đầu của chuỗi truy vấn, kết thúc bằng `&` để nối thêm tham số khác."""
    return "".join(f"{quote(name)}={quote(str(value))}&" for name, value in values.items())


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
        self,
        name: str,
        lang: Language,
        *,
        path: str,
        banner: Banner | None,
        query: str = "",
        **variables: Any,
    ) -> str:
        """`query` là bộ lọc đang chọn (từ `_query`), để liên kết đổi ngôn ngữ giữ nguyên nó."""
        text = _Text(self._locales, lang)
        template = self._environment.get_template(f"{name}.html.j2")
        other: Language = "en" if lang == "vi" else "vi"
        html = template.render(
            lang=lang,
            other_lang=other,
            path=path,
            query=query,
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

    def overview(
        self,
        lang: Language,
        view: OverviewView,
        banner: Banner,
        *,
        chosen: OverviewFilter | None = None,
        favorites: frozenset[str] = frozenset(),
    ) -> str:
        chosen = chosen or OverviewFilter()
        return self._page(
            "overview",
            lang,
            path="/",
            query=_query(chosen.params()),
            banner=banner,
            view=view,
            chosen=chosen,
            favorites=favorites,
            shown=visible_symbols(view, chosen, favorites),
            by_cell={(cell.symbol, cell.horizon): cell for cell in view.cells},
            absent={item.symbol: item for item in view.missing},
        )

    def symbol(self, lang: Language, view: SymbolView, banner: Banner) -> str:
        return self._page("symbol", lang, path=f"/symbols/{view.symbol}", banner=banner, view=view)

    def performance(self, lang: Language, view: ScorecardView, banner: Banner) -> str:
        return self._page("performance", lang, path="/performance", banner=banner, view=view)

    def approvals(self, lang: Language, view: ApprovalView, banner: Banner) -> str:
        return self._page("approvals", lang, path="/approvals", banner=banner, view=view)

    def history(self, lang: Language, view: HistoryView, banner: Banner) -> str:
        text = _Text(self._locales, lang)
        names = {label: text.label(label) for label in ("UP", "SIDEWAYS", "DOWN")}
        groups: dict[str, list[HistoryRow]] = {}
        for row in view.points:
            groups.setdefault(row.horizon, []).append(row)
        figures = [
            Markup(
                history_svg(
                    [(row.as_of_date, row.label, row.actual, row.hit) for row in rows],
                    names=names,
                    title=text.t("history.figure", symbol=view.symbol or "", horizon=horizon),
                )
            )
            for horizon, rows in groups.items()
        ]
        chosen = {"symbol": view.symbol, "from": view.start, "to": view.end}
        return self._page(
            "history",
            lang,
            path="/history",
            query=_query({name: value for name, value in chosen.items() if value is not None}),
            banner=banner,
            view=view,
            figures=figures,
        )

    def comparison(self, lang: Language, view: ComparisonView, banner: Banner) -> str:
        return self._page("comparison", lang, path="/comparison", banner=banner, view=view)

    def weights(self, lang: Language, view: WeightsView, banner: Banner) -> str:
        text = _Text(self._locales, lang)
        figures = {
            (section.model_spec_version, item.horizon): Markup(
                weights_svg(
                    [row.cutoff for row in item.rows],
                    {name: [row.weights.get(name) for row in item.rows] for name in item.methods},
                    title=text.t("weights.figure", horizon=item.horizon),
                )
            )
            for section in view.sections
            for item in section.horizons
        }
        return self._page(
            "weights", lang, path="/weights", banner=banner, view=view, figures=figures
        )

    def periodic(self, lang: Language, view: PeriodicView, banner: Banner) -> str:
        chosen = {"type": view.kind} | ({} if view.day is None else {"date": view.day})
        return self._page(
            "periodic", lang, path="/reports", query=_query(chosen), banner=banner, view=view
        )

    def backtests(self, lang: Language, view: BacktestsView, banner: Banner) -> str:
        query = _query({"page": view.page})
        return self._page(
            "backtests", lang, path="/backtests", query=query, banner=banner, view=view
        )

    def backtest(self, lang: Language, view: BacktestView, banner: Banner) -> str:
        path = f"/backtests/{view.run.run_id}"
        return self._page("backtest", lang, path=path, banner=banner, view=view)

    def error(self, lang: Language, status: int, *, banner: Banner | None = None) -> str:
        """Trang lỗi 401/403/404/429/500; mã khác dùng câu chung. Không nêu chi tiết nội bộ."""
        return self._page("error", lang, path="/", banner=banner, status=status)
