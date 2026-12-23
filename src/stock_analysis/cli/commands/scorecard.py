"""`sa scorecard`: xem bảng điểm của dự báo thật đã lưu (FR-019). Chỉ đọc, không tính lại."""

from typing import Annotated

import typer

from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import ScorecardSnapshot
from stock_analysis.reporting.locales import load_locales
from stock_analysis.reporting.scorecard_report import scorecard_markdown, scorecard_view

# `--by` đổi thành loại ô của snapshot: theo model spec là ô tổng, theo mã, theo phương pháp.
_KINDS = {"spec": "all", "symbol": "symbol", "analyzer": "analyzer"}


def _latest_per_spec(snapshots: list[ScorecardSnapshot]) -> list[ScorecardSnapshot]:
    """Snapshot của ngày dữ liệu mới nhất mỗi model spec; `snapshots` theo ngày tăng dần."""
    latest = {snapshot.model_spec_version: snapshot for snapshot in snapshots}
    return sorted(latest.values(), key=lambda snapshot: snapshot.model_spec_version)


def _check_window(value: str | None, valid: tuple[str, ...]) -> None:
    if value is not None and value not in valid:
        raise ConfigError(f"Cửa sổ “{value}” không hợp lệ. Các cửa sổ hợp lệ: {', '.join(valid)}")


def scorecard(
    window: Annotated[
        str | None,
        typer.Option(
            "--window",
            help=bilingual(
                "Chỉ một cửa sổ: số phiên (60, 120, 250) hoặc all.",
                "Only one window: number of sessions (60, 120, 250) or all.",
            ),
        ),
    ] = None,
    horizon: Annotated[
        str | None,
        typer.Option(
            "--horizon",
            help=bilingual("Chỉ một khung dự báo, ví dụ h5.", "Only one horizon, for example h5."),
        ),
    ] = None,
    by: Annotated[
        str,
        typer.Option(
            "--by",
            help=bilingual(
                "Nhóm theo: spec (mặc định), symbol hoặc analyzer.",
                "Group by: spec (default), symbol or analyzer.",
            ),
        ),
    ] = "spec",
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Xem bảng điểm của dự báo thật từ snapshot gần nhất của từng model spec.

    Chưa có dự báo nào đáo hạn thì báo “chưa có dự báo đáo hạn”. Dưới số mẫu hiệu dụng tối thiểu
    thì ghi “chưa đủ mẫu”, vẫn hiện giá trị và khoảng tin cậy, không gắn nhãn tốt hay xấu.
    """

    def action(result: CommandResult) -> None:
        if by not in _KINDS:
            raise ConfigError(f"--by “{by}” không hợp lệ. Các giá trị hợp lệ: {', '.join(_KINDS)}")
        with open_app(config) as context:
            _check_window(
                window,
                (*(str(item) for item in context.config.monitoring.scorecard_windows), "all"),
            )
            if horizon is not None and horizon not in context.config.labels.horizons:
                valid = ", ".join(context.config.labels.horizons)
                raise ConfigError(f"Khung “{horizon}” không hợp lệ. Các khung hợp lệ: {valid}")
            context.repository.migrate()
            snapshots = _latest_per_spec(context.repository.list_snapshots())
            language = context.config.delivery.language
        kind = _KINDS[by]
        for snapshot in snapshots:
            result.items.append(
                {
                    "model_spec_version": snapshot.model_spec_version,
                    "data_day": snapshot.data_day.isoformat(),
                    "backtest_run_id": snapshot.backtest_run_id,
                    "band_reason": snapshot.payload.get("band_reason"),
                    "cells": [
                        cell
                        for cell in snapshot.payload["cells"]
                        if cell["kind"] == kind
                        and (window is None or cell["window"] == window)
                        and (horizon is None or cell["horizon"] == horizon)
                    ],
                }
            )
        locales = load_locales()
        view = scorecard_view(
            snapshots, locales, language, kind=kind, window=window, horizon=horizon
        )
        result.lines.extend(scorecard_markdown(view, locales).splitlines())

    run_with_disclaimer("scorecard", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        name="scorecard",
        help=bilingual(
            "Xem bảng điểm của dự báo thật từ snapshot gần nhất của từng model spec. "
            "Chưa có dự báo đáo hạn thì báo “chưa có dự báo đáo hạn”; dưới số mẫu hiệu dụng "
            "tối thiểu thì ghi “chưa đủ mẫu”, không gắn nhãn tốt hay xấu.",
            "Show the scorecard of live forecasts from the latest snapshot of each model spec. "
            "With no matured forecast it says so; below the minimum effective sample it shows "
            "“insufficient sample” and gives no good or bad label.",
        ),
    )(scorecard)
