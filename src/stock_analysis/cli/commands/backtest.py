"""`sa backtest`: kiểm định mô hình trên quá khứ và ghi báo cáo."""

from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

import typer

from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, ErrorItem, JsonOption
from stock_analysis.config.overlay import read_overlay
from stock_analysis.core.models import EXPLORATION
from stock_analysis.pipeline.backtest import BacktestOutcome, BacktestRequest, run_backtest
from stock_analysis.reporting.backtest_report import percent

_DATE_FORMATS = ["%Y-%m-%d"]


def _confirm(window: EvaluationWindow, remaining: int) -> bool:
    try:
        return typer.confirm(
            f"Mở cửa sổ khóa {window.window_id} ({window.start} đến {window.end})? "
            f"Đang còn {remaining} cửa sổ khóa; mở rồi không đóng lại được",
            default=False,
            err=True,
        )
    except typer.Abort:  # không có ai trả lời được, ví dụ chạy trong script
        return False


def _item(outcome: BacktestOutcome) -> dict[str, Any]:
    run, metrics = outcome.run, outcome.metrics
    directory = run.artifacts_path
    return {
        "run_id": run.run_id,
        "experiment_id": run.experiment_id,
        "windows": list(run.windows),
        "status": run.status,
        "result_hash": run.result_hash,
        "verdicts": {name: result["verdict"] for name, result in metrics["horizons"].items()},
        "next_step": metrics["next_step"],
        "next_step_reason": metrics["next_step_reason"],
        "n_variants": metrics["n_variants"],
        "n_variants_total": metrics["n_variants_total"],
        "holdout_remaining": outcome.holdout_remaining,
        "report_path": None if directory is None else str(Path(directory) / "report.md"),
        "ablation_path": _ablation_path(outcome),
        "comparison": metrics.get("comparison"),
    }


def _comparison_lines(outcome: BacktestOutcome) -> list[str]:
    """So với champion hiện tại; mức cải thiện dương nghĩa là ứng viên tốt hơn."""
    comparison = outcome.metrics.get("comparison")
    if comparison is None:
        return []
    lines = [
        f"So với champion {comparison['champion_spec']} (Brier, ngưỡng p "
        f"{comparison['threshold']:.2g} sau {comparison['n_variants_total']} biến thể):"
    ]
    for name, found in comparison["horizons"].items():
        if found["improvement"] is None or found["ci"] is None:
            lines.append(f"  {name}: không có dự báo nào ghép cặp được")
            continue
        low, high = found["ci"]
        verdict = "có ý nghĩa" if found["significant"] else "chưa có ý nghĩa"
        lines.append(
            f"  {name}: cải thiện {found['improvement']:+.4f} (khoảng {low:+.4f} đến "
            f"{high:+.4f}), p = {found['p']:.2g}, {verdict}; {found['sessions']} phiên"
        )
    return lines


def _ablation_path(outcome: BacktestOutcome) -> str | None:
    directory = outcome.run.artifacts_path
    if directory is None or "ablation" not in outcome.metrics:
        return None
    return str(Path(directory) / "ablation.md")


def _ablation_lines(outcome: BacktestOutcome) -> list[str]:
    """Tóm tắt ablation: phương pháp nào âm, phương pháp nào có ý nghĩa, và nơi đọc báo cáo."""
    ablation = outcome.metrics.get("ablation")
    if ablation is None:
        return []
    lines = [f"Ablation: {ablation['m']} kiểm định có p, mức alpha {ablation['alpha']}"]
    for name, found in ablation["horizons"].items():
        negative = ", ".join(found["negative"]) or "không có"
        clearly = ", ".join(found["clearly_negative"]) or "không có"
        useful = (
            ", ".join(id_ for id_, entry in found["drop"].items() if entry["significant"])
            or "không có"
        )
        lines.append(
            f"  {name}: đóng góp âm: {negative}; âm rõ: {clearly}; có ích và có ý nghĩa: {useful}"
        )
    for name, why in sorted(ablation["skipped"].items()):
        lines.append(f"  Bỏ qua {name}: {why}")
    lines.append("Kết quả chỉ là đề xuất, không tự tắt phương pháp nào.")
    path = _ablation_path(outcome)
    if path is not None:
        lines.append(f"Báo cáo ablation: {path}")
    return lines


def _lines(outcome: BacktestOutcome) -> list[str]:
    run, metrics = outcome.run, outcome.metrics
    lines = [
        f"Thí nghiệm {run.experiment_id}: {len(run.windows)} cửa sổ, {run.windows[0]} đến "
        f"{run.windows[-1]}"
    ]
    for name, result in metrics["horizons"].items():
        directional = result["directional"]
        lines.append(
            f"  {name}: {result['verdict']}; đúng hướng {percent(directional['hit_rate'])} "
            f"(độ phủ {percent(result['coverage'])}, tỷ lệ nền "
            f"{percent(directional['base_rate'])}); độ chính xác cân bằng "
            f"{percent(result['balanced_accuracy']['value'])}"
        )
    step = metrics["next_step"] or f"chưa có ({metrics['next_step_reason']})"
    lines.append(f"Bước tiếp theo: {step}")
    lines.append(
        f"Biến thể đã thử: {metrics['n_variants']} (toàn dự án {metrics['n_variants_total']}); "
        f"cửa sổ khóa còn lại: {outcome.holdout_remaining}"
    )
    if run.result_hash is not None:
        lines.append(f"result_hash: {run.result_hash}")
    if run.artifacts_path is not None:
        lines.append(f"Báo cáo: {Path(run.artifacts_path) / 'report.md'}")
    return lines + _comparison_lines(outcome) + _ablation_lines(outcome)


def fill_result(result: CommandResult, outcome: BacktestOutcome) -> None:
    result.status = outcome.run.status
    result.items.append(_item(outcome))
    result.lines += _lines(outcome)
    for symbol, why in sorted(outcome.missing.items()):
        result.errors.append(ErrorItem(f"{symbol}: {why}", symbol=symbol, step="backtest"))


def backtest(
    experiment: Annotated[
        str,
        typer.Option(
            "--experiment",
            help=bilingual("Thí nghiệm ghi nhận lần chạy.", "Experiment that records this run."),
        ),
    ] = EXPLORATION,
    from_: Annotated[
        datetime | None,
        typer.Option(
            "--from",
            formats=_DATE_FORMATS,
            help=bilingual("Ngày đầu của một cửa sổ kiểm tra.", "First day of a test window."),
        ),
    ] = None,
    to: Annotated[
        datetime | None,
        typer.Option(
            "--to",
            formats=_DATE_FORMATS,
            help=bilingual("Ngày cuối của một cửa sổ kiểm tra.", "Last day of a test window."),
        ),
    ] = None,
    open_holdout: Annotated[
        bool,
        typer.Option(
            "--open-holdout",
            help=bilingual(
                "Mở cửa sổ khóa sớm nhất; không đóng lại được.",
                "Open the earliest locked window; it cannot be closed again.",
            ),
        ),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            help=bilingual(
                "Không hỏi lại khi mở cửa sổ khóa.",
                "Do not ask again when opening a locked window.",
            ),
        ),
    ] = False,
    ablation: Annotated[
        bool,
        typer.Option(
            "--ablation",
            help=bilingual(
                "Bỏ từng phương pháp rồi đo; cần thí nghiệm đã đăng ký, không dùng với "
                "--open-holdout.",
                "Drop each method in turn and measure; needs a registered experiment, not "
                "usable with --open-holdout.",
            ),
        ),
    ] = False,
    analyzers: Annotated[
        str | None,
        typer.Option(
            "--analyzers",
            help=bilingual(
                "Các phương pháp cần đo, cách nhau bằng dấu phẩy (kể cả phương pháp đang tắt); "
                "chỉ dùng cùng --ablation.",
                "Comma-separated methods to measure (disabled ones allowed); only with --ablation.",
            ),
        ),
    ] = None,
    overlay: Annotated[
        Path | None,
        typer.Option(
            "--overlay",
            help=bilingual(
                "File phủ của mô hình ứng viên; đo cùng champion hiện tại trên cùng dữ liệu.",
                "Overlay file of a candidate model; measured next to the current champion on the "
                "same data.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Chạy kiểm định trên quá khứ và ghi báo cáo."""
    chosen = (
        None
        if analyzers is None
        else tuple(name.strip() for name in analyzers.split(",") if name.strip())
    )

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            outcome = run_backtest(
                context.backtest_setup(chosen)
                if overlay is None
                else context.challenger_backtest_setup(read_overlay(overlay)),
                repository=context.repository,
                artifacts=context.artifact_store(),
                calendar=context.calendar,
                clock=context.clock,
                manual=context.manual_actions(),
                request=BacktestRequest(
                    experiment_id=experiment,
                    start=None if from_ is None else from_.date(),
                    end=None if to is None else to.date(),
                    open_holdout=open_holdout,
                    ablation=ablation,
                    analyzers=chosen,
                ),
                confirm=None if yes else _confirm,
                run_id=result.run_id,
            )
            fill_result(result, outcome)

    run_with_disclaimer("backtest", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Chạy kiểm định trên quá khứ và ghi báo cáo.",
            "Run a backtest on past data and write a report.",
        )
    )(backtest)
