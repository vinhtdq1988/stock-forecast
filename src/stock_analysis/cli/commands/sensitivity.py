"""`sa sensitivity`: đo độ nhạy tham số của một phương pháp trên dữ liệu không khóa."""

from pathlib import Path
from typing import Annotated, Any

import typer
import yaml

from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, ErrorItem, JsonOption
from stock_analysis.core.errors import ConfigError
from stock_analysis.pipeline.backtest import BacktestOutcome, BacktestRequest, run_backtest


def read_grid(path: Path) -> Any:
    """Nội dung file lưới; file không đọc được là lỗi yêu cầu (mã thoát 2)."""
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ConfigError(f"Không đọc được file lưới {path}: {error}") from None


def _fill(result: CommandResult, outcome: BacktestOutcome) -> None:
    run, metrics = outcome.run, outcome.metrics
    directory = run.artifacts_path
    found = metrics.get("sensitivity")
    path = None if directory is None or found is None else Path(directory) / "sensitivity.md"
    result.status = run.status
    result.items.append(
        {
            "run_id": run.run_id,
            "experiment_id": run.experiment_id,
            "windows": list(run.windows),
            "status": run.status,
            "n_variants": metrics["n_variants"],
            "n_variants_total": metrics["n_variants_total"],
            "sensitivity_path": None if path is None else str(path),
        }
    )
    if found is not None:
        for name, horizon in found["horizons"].items():
            result.lines.append(f"{name}: điểm tốt nhất {horizon['best']}")
            result.lines += [f"  cảnh báo: {line}" for line in horizon["warnings"]]
    result.lines.append(
        f"Biến thể đã thử: {metrics['n_variants']} (toàn dự án {metrics['n_variants_total']})"
    )
    if path is not None:
        result.lines.append(f"Báo cáo độ nhạy: {path}")
    for symbol, why in sorted(outcome.missing.items()):
        result.errors.append(ErrorItem(f"{symbol}: {why}", symbol=symbol, step="backtest"))


def sensitivity(
    experiment: Annotated[
        str,
        typer.Option(
            "--experiment",
            help=bilingual("Thí nghiệm đã đăng ký.", "A registered experiment."),
        ),
    ],
    grid: Annotated[
        Path,
        typer.Option(
            "--grid",
            help=bilingual(
                "File YAML gồm `analyzer` và `params`.", "YAML file with `analyzer` and `params`."
            ),
        ),
    ],
    metric: Annotated[
        str,
        typer.Option(
            "--metric",
            help=bilingual(
                "balanced_accuracy, brier hoặc hit_rate.",
                "balanced_accuracy, brier or hit_rate.",
            ),
        ),
    ] = "balanced_accuracy",
    analyzers: Annotated[
        str | None,
        typer.Option(
            "--analyzers",
            help=bilingual(
                "Cấu trúc ứng viên đã đăng ký, cách nhau bằng dấu phẩy.",
                "Registered candidate structure, comma-separated.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Đo độ nhạy tham số trên dữ liệu không khóa."""
    chosen = (
        None
        if analyzers is None
        else tuple(name.strip() for name in analyzers.split(",") if name.strip())
    )

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            outcome = run_backtest(
                context.backtest_setup(chosen),
                repository=context.repository,
                artifacts=context.artifact_store(),
                calendar=context.calendar,
                clock=context.clock,
                manual=context.manual_actions(),
                request=BacktestRequest(
                    experiment_id=experiment,
                    analyzers=chosen,
                    grid=read_grid(grid),
                    metric=metric,
                ),
                run_id=result.run_id,
            )
            _fill(result, outcome)

    run_with_disclaimer("sensitivity", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Đo độ nhạy tham số trên dữ liệu không khóa.",
            "Measure parameter sensitivity on unlocked data.",
        )
    )(sensitivity)
