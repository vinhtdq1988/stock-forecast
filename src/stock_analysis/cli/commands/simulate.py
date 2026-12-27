"""`sa simulate`: tạo bản sao, mô phỏng chiến lược, xem báo cáo và quyết định (spec 004, US2)."""

from dataclasses import asdict
from pathlib import Path
from typing import Annotated

import typer

from stock_analysis.backtest.simulation_decision import SimulationDecision
from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import LANGUAGES, SimulationRun
from stock_analysis.pipeline.simulate import decision_of, load_simulation
from stock_analysis.pipeline.simulation_ledger import create_copy

DECISION_FILE = "docs/simulation-decision.md"
_CONFIG_HINT = "config/simulation.yaml"
_ROWS = {
    "stop": "chênh lệch bằng 0 hoặc âm",
    "expand_more_samples": "chênh lệch dương nhưng khoảng tin cậy 95% còn chứa 0",
    "expand": "chênh lệch dương và khoảng tin cậy 95% nằm hoàn toàn trên 0",
}

simulate_app = typer.Typer(
    help=bilingual(
        "Mô phỏng chiến lược trên bản sao dữ liệu.", "Strategy simulation on a copy of the data."
    ),
    no_args_is_help=True,
)

RunArgument = Annotated[
    str, typer.Argument(help=bilingual("Mã lần mô phỏng.", "Simulation run id."))
]


def _gap(difference: float, ci: tuple[float, float] | None) -> str:
    limits = "không tính được" if ci is None else f"{ci[0]:+.2%} đến {ci[1]:+.2%}"
    return f"{difference:+.2%} mỗi năm (khoảng tin cậy 95%: {limits})"


def _decision_lines(decision: SimulationDecision) -> list[str]:
    return [
        f"Dòng áp dụng: {_ROWS[decision.row]}",
        f"Chênh lệch so với mua và giữ cả nhóm: {_gap(decision.difference, decision.ci)}",
        f"Kết luận: {decision.conclusion}",
        f"Bước tiếp theo: {decision.next_step}",
    ]


def _document(run: SimulationRun, decision: SimulationDecision) -> list[str]:
    """Nội dung để chép vào file quyết định; người và ngày duyệt do chủ dự án điền."""
    return [
        "# Quyết định sau mô phỏng",
        "",
        f"- Lần mô phỏng: `{run.run_id}`, thí nghiệm `{run.experiment_id}`",
        f"- Lần backtest nguồn: `{run.backtest_run_id}`",
        f"- Giai đoạn: {run.period}, {run.metrics['symbols']} mã",
        *(f"- {line}" for line in _decision_lines(decision)),
        "- Người quyết định và ngày: chủ dự án điền",
    ]


@simulate_app.command(
    "init",
    help=bilingual(
        "Tạo bản sao cơ sở dữ liệu để mô phỏng; nguồn chỉ được đọc.",
        "Create the database copy for simulations; the source is only read.",
    ),
)
def init(
    source: Annotated[
        Path,
        typer.Option(
            "--from",
            help=bilingual("Cơ sở dữ liệu nguồn.", "Source database file."),
        ),
    ],
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Tạo bản sao cơ sở dữ liệu để mô phỏng."""

    def action(result: CommandResult) -> None:
        if config is None:
            raise ConfigError(f"Hãy thêm `--config {_CONFIG_HINT}` để không ghi vào dữ liệu thật")
        with open_app(config) as context:
            target = context.repository.path
            create_copy(source, target, at=context.clock.now())
        result.items.append({"source": source.as_posix(), "copy": target.as_posix()})
        result.lines.append(f"Đã tạo bản sao {target.as_posix()}")

    run_command("simulate", as_json=as_json, action=action)


@simulate_app.command(
    "run",
    help=bilingual(
        "Chạy mọi biến thể đã đăng ký trên dự báo của một lần backtest.",
        "Run every registered variant on the forecasts of one backtest.",
    ),
)
def run(
    experiment: Annotated[
        str,
        typer.Option("--experiment", help=bilingual("Mã thí nghiệm.", "Experiment id.")),
    ],
    backtest: Annotated[
        str,
        typer.Option("--backtest", help=bilingual("Mã lần backtest nguồn.", "Source backtest id.")),
    ],
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Chạy mọi biến thể đã đăng ký."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            outcome = context.simulate(
                experiment_id=experiment, backtest_run_id=backtest, run_id=result.run_id
            )
        summary, directory = outcome.summary, Path(outcome.runs[0].artifacts_path)
        report = (directory / "report.vi.md").as_posix()
        result.items.append(
            {
                "run_id": result.run_id,
                "experiment_id": experiment,
                "backtest_run_id": backtest,
                "period": summary["period"],
                "n_variants": summary["n_variants"],
                "n_variants_total": summary["n_variants_total"],
                "row": outcome.decision.row,
                "difference": outcome.decision.difference,
                "ci": outcome.decision.ci,
                "report_path": report,
            }
        )
        result.lines += [
            f"Mô phỏng {len(summary['symbols'])} mã, giai đoạn {summary['period']}",
            *_decision_lines(outcome.decision),
            f"Biến thể đã thử: {summary['n_variants']} (toàn dự án {summary['n_variants_total']})",
            f"Báo cáo: {report}",
        ]

    run_with_disclaimer("simulate", as_json=as_json, action=action)


@simulate_app.command(
    "report",
    help=bilingual("In lại báo cáo của một lần mô phỏng.", "Print the report of a simulation."),
)
def report(
    run_id: RunArgument,
    lang: Annotated[
        str, typer.Option("--lang", help=bilingual("Ngôn ngữ: vi hoặc en.", "Language: vi or en."))
    ] = "vi",
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """In lại báo cáo của một lần mô phỏng."""

    def action(result: CommandResult) -> None:
        if lang not in LANGUAGES:
            raise ConfigError(f"--lang phải là một trong: {', '.join(LANGUAGES)}")
        with open_app(config) as context:
            found = load_simulation(context.open_simulation_copy(), run_id)
        path = Path(found[0].artifacts_path) / f"report.{lang}.md"
        if not path.is_file():
            raise ConfigError(f"Thiếu file báo cáo {path.as_posix()}")
        result.items.append({"run_id": run_id, "report_path": path.as_posix()})
        result.lines.append(path.read_text(encoding="utf-8"))

    run_with_disclaimer("simulate", as_json=as_json, action=action)


@simulate_app.command(
    "decide",
    help=bilingual(
        "In quyết định theo bảng FR-016 và nội dung để ghi vào tài liệu.",
        "Print the decision from the FR-016 table and the text to record.",
    ),
)
def decide(run_id: RunArgument, config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """In quyết định và nội dung để ghi vào tài liệu."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            found = load_simulation(context.open_simulation_copy(), run_id)
        decision = decision_of(found)
        result.items.append({"run_id": run_id, **asdict(decision)})
        result.lines += _decision_lines(decision)
        result.lines += [
            f"  {item.variant}, chi phí {item.cost}: {item.difference:+.2%} ({item.note})"
            for item in decision.others
        ]
        document = "\n".join(_document(found[0], decision)).replace("Dòng áp dụng", "Dòng của bảng")
        result.lines += ["", f"Nội dung để ghi vào {DECISION_FILE}:", "", document]

    run_with_disclaimer("simulate", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(simulate_app, name="simulate")
