"""Ứng dụng `sa`. Mỗi module trong `cli/commands/` tự gắn lệnh của mình qua `register(app)`."""

import importlib
import io
import pkgutil
import sys

import typer

from stock_analysis.cli import commands
from stock_analysis.cli.help_text import bilingual

app = typer.Typer(
    name="sa",
    help=bilingual(
        "Dự báo xu thế cổ phiếu Việt Nam từ dữ liệu cuối ngày.",
        "Forecast Vietnamese stock trends from end-of-day data.",
    ),
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
)


@app.callback()
def _prepare_console() -> None:
    # Console Windows mặc định không phải UTF-8, nên chữ tiếng Việt sẽ bị lỗi.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")


for _module in pkgutil.iter_modules(commands.__path__, f"{commands.__name__}."):
    importlib.import_module(_module.name).register(app)
