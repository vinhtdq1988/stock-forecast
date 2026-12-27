"""Dựng báo cáo mô phỏng từ `summary.json` (spec 004, FR-008).

Mọi chuỗi hiển thị nằm ở mục `simulation` của `locales/`; bố cục nằm ở
`templates/simulation_report.md.j2`.
"""

from collections.abc import Mapping, Sequence
from typing import Any

import jinja2

from stock_analysis.config.schema import MAIN_COST, MAIN_VARIANT
from stock_analysis.reporting import disclaimer

_PERCENT = ("total_return", "annual_return", "max_drawdown", "win_rate")
_NUMBER = ("sharpe", "sortino", "profit_factor", "turnover", "holding_sessions")
# Các chỉ số có ở cả chiến lược lẫn mốc so sánh.
_SHARED = ("total_return", "annual_return", "sharpe", "sortino", "max_drawdown")
_ALL = (*_SHARED, "win_rate", "profit_factor", "trades", "turnover", "holding_sessions")


def _format(name: str, value: float | None) -> str:
    if value is None:
        return "—"
    if name in _PERCENT:
        return f"{value:.2%}"
    return f"{value:.2f}" if name in _NUMBER else f"{value:g}"


def _difference(found: Mapping[str, Any]) -> str:
    text = f"{found['value']:+.2%}"
    if found["ci"] is None:
        return text
    return f"{text} [{found['ci'][0]:+.2%}; {found['ci'][1]:+.2%}]"


def _metric_rows(
    names: Sequence[str], columns: Sequence[Mapping[str, Any] | None], t: Mapping[str, Any]
) -> list[list[str]]:
    """Một dòng cho mỗi chỉ số, một cột cho mỗi mục của `columns`."""
    return [
        [t["metrics"][name], *("—" if c is None else _format(name, c[name]) for c in columns)]
        for name in names
    ]


def _comparison(
    summary: Mapping[str, Any], other: str, t: Mapping[str, Any]
) -> list[list[str]] | None:
    """Cấu hình chính và biến thể `other`, ở từng mức chi phí; không có biến thể đó thì `None`."""
    if other not in summary["results"]:
        return None
    return [
        [
            t["costs"].get(cost, cost),
            t["variants"].get(name, name),
            *(_format(key, found[cost][key]) for key in _SHARED),
            _difference(found[cost]["difference"]),
        ]
        for cost in summary["benchmarks"]
        for name in (MAIN_VARIANT, other)
        for found in [summary["results"][name]]
    ]


def _notes(summary: Mapping[str, Any], t: Mapping[str, Any]) -> list[str]:
    """Các ghi chú phụ thuộc dữ liệu của lần chạy."""
    vn30, notes = summary["vn30"], []
    if vn30["source"] is None:
        notes.append(t["vn30_none"])
    else:
        notes.append(t[f"vn30_{vn30['source']}"])
        if vn30["missing"]:
            days = ", ".join(
                first if count == 1 else t["vn30_range"].format(first=first, last=last, count=count)
                for first, last, count in vn30["missing_ranges"]
            )
            notes.append(t["vn30_missing"].format(count=len(vn30["missing"]), days=days))
    if summary["breadth_missing"]:
        notes.append(
            t["breadth_missing"].format(
                count=summary["breadth_missing"], sessions=summary["sessions"]
            )
        )
    if any(item["approximate"] for found in summary["results"].values() for item in found.values()):
        notes.append(t["approximate"])
    return notes


def render_simulation_report(summary: Mapping[str, Any], texts: Mapping[str, Any]) -> str:
    """Nội dung báo cáo theo ngôn ngữ của `texts` (mục `simulation` của một file ngôn ngữ)."""
    t = texts
    results, benchmarks = summary["results"], summary["benchmarks"]
    main, group = results[MAIN_VARIANT][MAIN_COST], benchmarks[MAIN_COST]["group"]
    decision = summary["decision"]
    pairs = [(variant, cost) for variant in results for cost in results[variant]]
    # Dòng của bảng quyết định mà các cấu hình khác rơi vào, chỉ để tham khảo.
    others = {(item["variant"], item["cost"]): item["row"] for item in decision["others"]}
    reasons = sorted({name for v, c in pairs for name in results[v][c]["blocked"]})
    environment = jinja2.Environment(
        loader=jinja2.PackageLoader("stock_analysis.reporting", "templates"),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
        autoescape=False,  # đầu ra là Markdown, không phải HTML
    )
    pilot = len(summary["symbols"]) <= 5
    body = environment.get_template("simulation_report.md.j2").render(
        t=t,
        s=summary,
        disclaimers=(disclaimer.VIETNAMESE, disclaimer.ENGLISH),
        capital=f"{summary['settings']['capital']:,.0f}",
        notes=_notes(summary, t),
        difference=_difference(main["difference"]),
        conclusion=t["conclusions"][decision["row"]],
        next_step=t["next_steps"][decision["row"]] if pilot else t["keep_list"],
        costs=[
            [
                t["costs"].get(item["name"], item["name"]),
                f"{item['fee']:.2%}",
                f"{item['slippage']:.2%}",
            ]
            for item in summary["settings"]["costs"]
        ],
        cost_names=[t["costs"].get(cost, cost) for cost in benchmarks],
        main_rows=[
            *_metric_rows(_ALL, list(results[MAIN_VARIANT].values()), t),
            [
                t["exposure"],
                *(f"{item['exposure']:.2%}" for item in results[MAIN_VARIANT].values()),
            ],
            [
                t["difference"],
                *(_difference(item["difference"]) for item in results[MAIN_VARIANT].values()),
            ],
        ],
        benchmark_names=[
            t["group"],
            t["vn30"],
            *(t["hold_symbol"].format(symbol=name) for name in summary["symbols"]),
        ],
        benchmark_rows=_metric_rows(
            _SHARED,
            [
                group,
                benchmarks[MAIN_COST]["vn30"],
                *(benchmarks[MAIN_COST]["symbols"][name] for name in summary["symbols"]),
            ],
            t,
        ),
        shared=[t["metrics"][name] for name in _SHARED],
        risk_rows=_comparison(summary, "no_risk", t),
        index_rows=_comparison(summary, "index_filter", t),
        variant_rows=[
            [
                t["variants"].get(variant, variant),
                t["costs"].get(cost, cost),
                _difference(results[variant][cost]["difference"]),
                f"{results[variant][cost]['exposure']:.2%}",
                t["rows"][others[variant, cost]] if (variant, cost) in others else t["used"],
            ]
            for variant, cost in pairs
        ],
        blocked_names=[t["variants"].get(name, name) for name in results],
        blocked_rows=[
            [
                t["reasons"].get(reason, reason),
                *(str(results[v][MAIN_COST]["blocked"].get(reason, 0)) for v in results),
            ]
            for reason in reasons
        ],
        year_rows=[
            [year, f"{value:.2%}", f"{group['by_year'][year]:.2%}"]
            for year, value in main["by_year"].items()
        ],
        sector_rows=[
            [
                name,
                str(found["trades"]),
                f"{found['pnl']:,.0f}",
                _format("win_rate", found["win_rate"]),
            ]
            for name, found in main["by_sector"].items()
        ],
    )
    return disclaimer.add_to_markdown(body)
