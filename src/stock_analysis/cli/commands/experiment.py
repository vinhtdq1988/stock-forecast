"""`sa experiment`: đăng ký, xem, sửa và đóng thí nghiệm."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.config.overlay import read_overlay
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import Experiment
from stock_analysis.pipeline.experiments import (
    close_experiment,
    edit_experiment,
    register_experiment,
    require_experiment,
)

experiment_app = typer.Typer(
    help=bilingual("Sổ thí nghiệm của backtest.", "Experiment log of the backtest."),
    no_args_is_help=True,
)

IdArgument = Annotated[str, typer.Argument(help=bilingual("Mã thí nghiệm.", "Experiment id."))]
HypothesisOption = Annotated[
    str | None, typer.Option("--hypothesis", help=bilingual("Giả thuyết.", "Hypothesis."))
]
CriteriaOption = Annotated[
    str | None,
    typer.Option("--criteria", help=bilingual("Tiêu chí thành công.", "Success criteria.")),
]
SpecDiffOption = Annotated[
    str | None,
    typer.Option(
        "--spec-diff",
        help=bilingual("Khác gì so với mô hình trước.", "How it differs from the previous model."),
    ),
]
RegionOption = Annotated[
    str | None,
    typer.Option(
        "--data-region",
        help=bilingual(
            "Các window_id cách nhau bằng dấu phẩy, ví dụ 2017H1,2017H2.",
            "Comma-separated window_id values, for example 2017H1,2017H2.",
        ),
    ),
]


def _names(value: str | None) -> list[str] | None:
    if value is None:
        return None
    return [part.strip() for part in value.split(",") if part.strip()]


def _run(
    config: ConfigOption,
    as_json: bool,
    action: Callable[[AppContext, CommandResult], None],
) -> None:
    def wrapped(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            action(context, result)

    run_command("experiment", as_json=as_json, action=wrapped)


def _add(result: CommandResult, experiment: Experiment) -> None:
    result.items.append(experiment.model_dump(mode="json"))


def _summary(experiment: Experiment) -> str:
    decision = "" if experiment.decision is None else f" ({experiment.decision})"
    return (
        f"{experiment.experiment_id:<20} {experiment.status}{decision}  "
        f"{experiment.registered_at:%Y-%m-%d}  {experiment.hypothesis}"
    )


def _detail(experiment: Experiment) -> list[str]:
    region = ", ".join(experiment.data_region) or "mọi cửa sổ không khóa lúc chạy"
    lines = [
        _summary(experiment),
        f"tiêu chí: {experiment.success_criteria}",
        f"khác biệt: {experiment.spec_diff or 'không ghi'}",
        f"vùng dữ liệu: {region}",
        f"kết quả: {experiment.result or 'chưa có'}",
    ]
    if experiment.registered_thresholds is None:
        return [*lines, "ngưỡng đã đăng ký: không có"]
    lines.append("ngưỡng đã đăng ký:")
    lines += [f"  {key}: {value}" for key, value in experiment.registered_thresholds.items()]
    return lines


@experiment_app.command(
    "new",
    help=bilingual(
        "Đăng ký thí nghiệm và chụp lại các ngưỡng đang dùng.",
        "Register an experiment and snapshot the thresholds in use.",
    ),
)
def new(
    experiment_id: Annotated[
        str, typer.Option("--id", help=bilingual("Mã thí nghiệm mới.", "New experiment id."))
    ],
    hypothesis: Annotated[
        str, typer.Option("--hypothesis", help=bilingual("Giả thuyết.", "Hypothesis."))
    ],
    criteria: Annotated[
        str,
        typer.Option("--criteria", help=bilingual("Tiêu chí thành công.", "Success criteria.")),
    ],
    spec_diff: SpecDiffOption = None,
    data_region: RegionOption = None,
    analyzers: Annotated[
        str | None,
        typer.Option(
            "--analyzers",
            help=bilingual(
                "Cấu trúc ứng viên: các phương pháp cách nhau bằng dấu phẩy; không sửa cấu hình.",
                "Candidate structure: comma-separated methods; the config is not changed.",
            ),
        ),
    ] = None,
    overlay: Annotated[
        Path | None,
        typer.Option(
            "--overlay",
            help=bilingual(
                "File phủ của mô hình ứng viên; không sửa cấu hình.",
                "Overlay file of a candidate model; the config is not changed.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Đăng ký thí nghiệm và chụp lại các ngưỡng đang dùng."""

    def action(context: AppContext, result: CommandResult) -> None:
        chosen = _names(analyzers)
        if overlay is not None:
            if chosen is not None:
                raise ConfigError("--overlay không dùng cùng --analyzers")
            context = context.with_overlay(read_overlay(overlay))
        experiment = register_experiment(
            context.repository,
            spec_version=(
                context.model_spec_version if chosen is None else context.variant_spec(chosen)
            ),
            config=context.config,
            calendar=context.calendar,
            experiment_id=experiment_id,
            hypothesis=hypothesis,
            criteria=criteria,
            spec_diff=spec_diff or "",
            data_region=_names(data_region),
            now=context.clock.now(),
        )
        _add(result, experiment)
        result.lines.append(f"Đã đăng ký thí nghiệm {experiment.experiment_id}")
        result.lines.append(f"vùng dữ liệu: {', '.join(experiment.data_region)}")

    _run(config, as_json, action)


@experiment_app.command("list", help=bilingual("Liệt kê thí nghiệm.", "List experiments."))
def list_(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Liệt kê thí nghiệm."""

    def action(context: AppContext, result: CommandResult) -> None:
        for experiment in context.repository.list_experiments():
            _add(result, experiment)
            result.lines.append(_summary(experiment))

    _run(config, as_json, action)


@experiment_app.command(
    "show",
    help=bilingual(
        "Xem một thí nghiệm, gồm ngưỡng đã đăng ký.",
        "Show one experiment, including its registered thresholds.",
    ),
)
def show(
    experiment_id: IdArgument, config: ConfigOption = None, as_json: JsonOption = False
) -> None:
    """Xem một thí nghiệm, gồm ngưỡng đã đăng ký."""

    def action(context: AppContext, result: CommandResult) -> None:
        experiment = require_experiment(context.repository, experiment_id)
        _add(result, experiment)
        result.lines += _detail(experiment)
        n_variants, n_total = context.repository.count_variants(experiment_id, adding=())
        result.lines.append(f"cấu trúc đã đăng ký: {experiment.registered_spec or 'không ghi'}")
        result.lines.append(f"biến thể đã thử: {n_variants} (toàn dự án {n_total})")

    _run(config, as_json, action)


@experiment_app.command(
    "edit",
    help=bilingual(
        "Sửa một thí nghiệm chưa có kết quả.",
        "Edit an experiment that has no results yet.",
    ),
)
def edit(
    experiment_id: IdArgument,
    hypothesis: HypothesisOption = None,
    criteria: CriteriaOption = None,
    spec_diff: SpecDiffOption = None,
    data_region: RegionOption = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Sửa một thí nghiệm chưa có kết quả."""

    def action(context: AppContext, result: CommandResult) -> None:
        experiment = edit_experiment(
            context.repository,
            config=context.config,
            calendar=context.calendar,
            experiment_id=experiment_id,
            hypothesis=hypothesis,
            criteria=criteria,
            spec_diff=spec_diff,
            data_region=_names(data_region),
        )
        _add(result, experiment)
        result.lines.append(f"Đã sửa thí nghiệm {experiment.experiment_id}")

    _run(config, as_json, action)


@experiment_app.command(
    "close",
    help=bilingual("Đóng thí nghiệm kèm quyết định.", "Close an experiment with a decision."),
)
def close(
    experiment_id: IdArgument,
    decision: Annotated[
        str | None,
        typer.Option(
            "--decision",
            help=bilingual(
                "accepted, rejected hoặc inconclusive.", "accepted, rejected or inconclusive."
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Đóng thí nghiệm kèm quyết định."""

    def action(context: AppContext, result: CommandResult) -> None:
        experiment = close_experiment(context.repository, experiment_id, decision)
        _add(result, experiment)
        result.lines.append(f"Đã đóng thí nghiệm {experiment_id}: {experiment.decision}")

    _run(config, as_json, action)


def register(app: typer.Typer) -> None:
    app.add_typer(experiment_app, name="experiment")
