"""Ghép số liệu một lần backtest vào mẫu báo cáo (`contracts/backtest-report.md`)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import jinja2

from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.reporting import disclaimer

NOT_COMPUTABLE = "không tính được"
NEXT_STEP_TEXT = {
    "phase_2_full": "sang Phase 2 đầy đủ (`phase_2_full`)",
    "revise_analyzers": "sửa các phương pháp phân tích trước (`revise_analyzers`)",
    "collect_live_forecasts": "tiếp tục thu thập dự báo thật (`collect_live_forecasts`)",
}
_VERDICT_TEXT = {
    "better": "better – tốt hơn",
    "not_better": "not_better – không tốt hơn",
    "inconclusive": "inconclusive – chưa đủ dữ liệu",
}
_CERTAINTY_TEXT = {"certain": "chắc chắn", "uncertain": "không chắc chắn"}


@dataclass(frozen=True)
class SymbolFacts:
    """Tình trạng dữ liệu của một mã, tính đến ngày cắt."""

    symbol: str
    first_date: str | None
    last_date: str | None
    missing_sessions: int
    derived_sessions: int
    mismatches: int
    verified_events: int
    unverified_events: int


@dataclass(frozen=True)
class ReportData:
    """`figures` là `{tên: đường dẫn tương đối trong thư mục kết quả}`.

    `replay_range` là `(ngày đầu, ngày cuối)` cho `--from`, `--to`; trống khi các cửa sổ không
    liền nhau, lúc đó thí nghiệm tự chạy đúng `data_region` của nó.
    """

    run_id: str
    experiment_id: str
    created_at: datetime
    windows: tuple[EvaluationWindow, ...]
    horizons: dict[str, dict[str, Any]]
    next_step: str | None
    next_step_reason: str | None
    holdout: bool
    symbols: tuple[SymbolFacts, ...]
    missing_data: tuple[str, ...]
    warnings: Sequence[str]
    config_version: str
    model_spec_version: str
    data_hash: str
    raw_files_until: str
    code_commit: str
    code_dirty: bool
    seed: int
    libraries: Mapping[str, str]
    directory: str
    replay_range: tuple[str, str] | None
    result_hash: str
    figures: Mapping[str, str]
    # Số phiên của mỗi khung, để ghi độ dài dữ liệu tính theo số khung không chồng nhau.
    horizon_sessions: Mapping[str, int] = field(default_factory=dict)


def replay_command(directory: str, experiment_id: str, replay_range: tuple[str, str] | None) -> str:
    """Lệnh chạy lại. Không bao giờ có `--open-holdout`: cửa sổ đã mở nay chạy lại được, còn
    lặp lại tùy chọn đó sẽ mở mất cửa sổ khóa kế tiếp."""
    name = f'"{experiment_id}"' if any(c.isspace() for c in experiment_id) else experiment_id
    command = f'sa backtest --config "{directory}/config.yaml" --experiment {name}'
    if replay_range is not None:
        command += f" --from {replay_range[0]} --to {replay_range[1]}"
    return command


def percent(value: float | None) -> str:
    return NOT_COMPUTABLE if value is None else f"{value:.1%}"


def points(value: float | None) -> str:
    """Chênh lệch giữa hai tỷ lệ, tính bằng điểm phần trăm."""
    return NOT_COMPUTABLE if value is None else f"{value * 100:+.1f} điểm %"


def _decimal(value: float | None) -> str:
    return NOT_COMPUTABLE if value is None else f"{value:.3f}"


def _interval(ci: Sequence[float] | None, form: Any = percent) -> str:
    return NOT_COMPUTABLE if ci is None else f"{form(ci[0])} đến {form(ci[1])}"


def _with_interval(value: float | None, ci: Sequence[float] | None, form: Any = percent) -> str:
    return f"{form(value)} (khoảng tin cậy 95%: {_interval(ci, form)})"


def _group(group: Mapping[str, Any]) -> list[str]:
    """Các cột chung của bảng theo cửa sổ, năm và mã."""
    found = [value for value in group["baselines"].values() if value is not None]
    return [
        str(group["n"]),
        percent(group["balanced_accuracy"]),
        percent(max(found, default=None)),
        percent(group["hit_rate"]),
        percent(group["coverage"]),
        percent(group["base_rate"]),
    ]


def _title(data: ReportData, horizon: str) -> str:
    sessions = data.horizon_sessions.get(horizon)
    return f"Khung {horizon}" + ("" if sessions is None else f" ({sessions} phiên)")


def _main(data: ReportData, horizon: str, result: Mapping[str, Any]) -> dict[str, Any]:
    sessions = data.horizon_sessions.get(horizon)
    length = f"{result['sessions']} phiên được chấm"
    if sessions:
        length += f", bằng {result['sessions'] / sessions:.0f} đoạn {sessions} phiên không chồng"
    directional = result["directional"]
    windows = len(result["by_window"])
    effective = result["n_effective"]
    return {
        "title": _title(data, horizon),
        "balanced": _with_interval(
            result["balanced_accuracy"]["value"], result["balanced_accuracy"]["ci"]
        ),
        "effective": NOT_COMPUTABLE if effective is None else str(effective),
        "n": result["n"],
        "sessions": length,
        "directional": [
            percent(directional["hit_rate"]),
            percent(result["coverage"]),
            percent(directional["base_rate"]),
            points(directional["diff"]),
            _interval(directional["ci"], points),
        ],
        "baselines": [
            [
                name,
                percent(item["balanced_accuracy"]),
                points(item["diff"]),
                _interval(item["ci"], points),
                f"{item['windows_better']}/{windows}",
                _VERDICT_TEXT[item["verdict"]],
            ]
            for name, item in result["baselines"].items()
        ],
    }


def _breakdown(data: ReportData, horizon: str, result: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "title": _title(data, horizon),
        "windows": [
            [name, str(group["actual_sessions"]), *_group(group)]
            for name, group in result["by_window"].items()
        ],
        "years": [[name, *_group(group)] for name, group in result["by_year"].items()],
        "symbols": [[name, *_group(group)] for name, group in result["by_symbol"].items()],
        "figures": [
            data.figures[name]
            for name in (f"windows_{horizon}", f"years_{horizon}")
            if name in data.figures
        ],
    }


def _other(data: ReportData, horizon: str, result: Mapping[str, Any]) -> dict[str, Any]:
    scopes = [
        [
            "Gộp",
            _with_interval(result["accuracy"]["value"], result["accuracy"]["ci"]),
            _with_interval(result["brier"]["value"], result["brier"]["ci"], _decimal),
        ]
    ]
    scopes += [
        [
            symbol,
            _with_interval(group["accuracy"], group["accuracy_ci"]),
            _with_interval(group["brier"], group["brier_ci"], _decimal),
        ]
        for symbol, group in result["by_symbol"].items()
    ]
    climatology = result["baselines"]["climatology"].get("brier")
    scopes.append(["Baseline `climatology` (gộp)", "—", _decimal(climatology)])
    return {
        "title": _title(data, horizon),
        "scopes": scopes,
        "classes": [
            [
                label,
                percent(item["precision"]),
                percent(item["recall"]),
                percent(item["f1"]),
                f"{item['support']:.0f}",
            ]
            for label, item in result["per_class"].items()
        ],
        "confusion": [
            [label, *(f"{value:.0f}" for value in row)]
            for label, row in zip(result["per_class"], result["confusion"], strict=True)
        ],
        "log_loss": _decimal(result["log_loss"]),
        "ece": _decimal(result["ece"]),
        "calibration": [
            [
                f"{item['low']:.1f} – {item['high']:.1f}",
                str(item["n"]),
                percent(item["confidence"]),
                percent(item["accuracy"]),
            ]
            for item in result["calibration"]
        ],
        "figure": data.figures.get(f"reliability_{horizon}"),
    }


def _environment() -> jinja2.Environment:
    return jinja2.Environment(
        loader=jinja2.PackageLoader("stock_analysis.reporting", "templates"),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
        autoescape=False,  # đầu ra là Markdown, không phải HTML
    )


def render_report(data: ReportData) -> str:
    horizons = data.horizons.items()
    certainty = [
        [
            horizon,
            _CERTAINTY_TEXT[name],
            str(group["n"]),
            percent(group["balanced_accuracy"]),
            percent(group["hit_rate"]),
            percent(group["coverage"]),
            percent(group["base_rate"]),
        ]
        for horizon, result in horizons
        for name, group in result["by_certainty"].items()
    ]
    labels = [
        [horizon, symbol, year, str(found["UP"]), str(found["SIDEWAYS"]), str(found["DOWN"])]
        for horizon, result in horizons
        for symbol, years in result["label_distribution"].items()
        for year, found in years.items()
    ]
    data_rows = [
        [
            item.symbol,
            item.first_date or "—",
            item.last_date or "—",
            str(item.missing_sessions),
            str(item.derived_sessions),
            str(item.mismatches),
            str(item.verified_events),
            str(item.unverified_events),
        ]
        for item in data.symbols
    ]
    body = (
        _environment()
        .get_template("backtest_report.md.j2")
        .render(
            data=data,
            conclusions=[
                [
                    _title(data, name).removeprefix("Khung "),
                    str(result["n"]),
                    _VERDICT_TEXT[result["verdict"]],
                ]
                for name, result in horizons
            ],
            next_step_text=NEXT_STEP_TEXT.get(data.next_step or ""),
            main=[_main(data, name, result) for name, result in horizons],
            breakdown=[_breakdown(data, name, result) for name, result in horizons],
            other=[_other(data, name, result) for name, result in horizons],
            certainty=certainty,
            data_rows=data_rows,
            labels=labels,
            libraries=", ".join(f"{name} {version}" for name, version in data.libraries.items()),
            command=replay_command(data.directory, data.experiment_id, data.replay_range),
        )
    )
    return disclaimer.add_to_markdown(body)
