"""`sa report`: in lại báo cáo của một lần backtest."""

from typing import Annotated

import typer

from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.core.errors import ConfigError


def report(
    run_id: Annotated[str, typer.Option("--run-id", help="Mã của lần backtest.")],
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """In lại báo cáo của một lần backtest."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            run = context.repository.get_backtest_run(run_id)
            if run is None:
                raise ConfigError(f"Không có lần backtest nào có mã “{run_id}”")
            text = context.artifact_store().load_report(run_id)
            if text is None:
                raise ConfigError(
                    f"Lần backtest {run_id} không có báo cáo (trạng thái {run.status})"
                )
            result.items.append(
                {"run_id": run_id, "experiment_id": run.experiment_id, "metrics": run.metrics}
            )
            result.lines.append(text.rstrip("\n"))

    # Báo cáo đã có tuyên bố miễn trừ; chỉ kết quả `--json` cần chèn thêm.
    if as_json:
        run_with_disclaimer("report", as_json=True, action=action)
    else:
        run_command("report", as_json=False, action=action)


def register(app: typer.Typer) -> None:
    app.command()(report)
