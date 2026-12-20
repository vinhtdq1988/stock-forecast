"""`sa experiment`: đăng ký, xem, sửa và đóng thí nghiệm."""

from collections.abc import Callable
from typing import Annotated

import typer

from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.core.models import Experiment
from stock_analysis.pipeline.experiments import (
    close_experiment,
    edit_experiment,
    register_experiment,
    require_experiment,
)

experiment_app = typer.Typer(help="Sổ thí nghiệm của backtest.", no_args_is_help=True)

IdArgument = Annotated[str, typer.Argument(help="Mã thí nghiệm.")]
HypothesisOption = Annotated[str | None, typer.Option("--hypothesis", help="Giả thuyết.")]
CriteriaOption = Annotated[str | None, typer.Option("--criteria", help="Tiêu chí thành công.")]
SpecDiffOption = Annotated[
    str | None, typer.Option("--spec-diff", help="Khác gì so với mô hình trước.")
]
RegionOption = Annotated[
    str | None,
    typer.Option(
        "--data-region", help="Các window_id cách nhau bằng dấu phẩy, ví dụ 2017H1,2017H2."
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


@experiment_app.command("new")
def new(
    experiment_id: Annotated[str, typer.Option("--id", help="Mã thí nghiệm mới.")],
    hypothesis: Annotated[str, typer.Option("--hypothesis", help="Giả thuyết.")],
    criteria: Annotated[str, typer.Option("--criteria", help="Tiêu chí thành công.")],
    spec_diff: SpecDiffOption = None,
    data_region: RegionOption = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Đăng ký thí nghiệm và chụp lại các ngưỡng đang dùng."""

    def action(context: AppContext, result: CommandResult) -> None:
        experiment = register_experiment(
            context.repository,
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


@experiment_app.command("list")
def list_(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Liệt kê thí nghiệm."""

    def action(context: AppContext, result: CommandResult) -> None:
        for experiment in context.repository.list_experiments():
            _add(result, experiment)
            result.lines.append(_summary(experiment))

    _run(config, as_json, action)


@experiment_app.command("show")
def show(
    experiment_id: IdArgument, config: ConfigOption = None, as_json: JsonOption = False
) -> None:
    """Xem một thí nghiệm, gồm ngưỡng đã đăng ký."""

    def action(context: AppContext, result: CommandResult) -> None:
        experiment = require_experiment(context.repository, experiment_id)
        _add(result, experiment)
        result.lines += _detail(experiment)

    _run(config, as_json, action)


@experiment_app.command("edit")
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


@experiment_app.command("close")
def close(
    experiment_id: IdArgument,
    decision: Annotated[
        str | None, typer.Option("--decision", help="accepted, rejected hoặc inconclusive.")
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
