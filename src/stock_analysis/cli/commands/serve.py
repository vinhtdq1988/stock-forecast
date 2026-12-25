"""`sa serve`: chạy máy chủ web của dashboard chỉ đọc (FR-015, FR-017)."""

import logging
import os
from typing import Annotated, Any

import typer
import uvicorn

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, run_command
from stock_analysis.web.app import create_app
from stock_analysis.web.settings import read_credentials

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
logger = logging.getLogger(__name__)


def run_server(application: Any, **options: Any) -> None:
    """Chạy đến khi bị dừng (Ctrl+C hoặc `docker stop`)."""
    uvicorn.run(application, **options)


def serve(
    host: Annotated[
        str,
        typer.Option(
            "--host",
            help=bilingual(
                "Địa chỉ lắng nghe; mặc định chỉ máy này truy cập được.",
                "Address to listen on; by default only this machine can connect.",
            ),
        ),
    ] = DEFAULT_HOST,
    port: Annotated[
        int,
        typer.Option(
            "--port",
            min=1,
            max=65535,
            help=bilingual("Cổng lắng nghe.", "Port to listen on."),
        ),
    ] = DEFAULT_PORT,
    behind_proxy: Annotated[
        bool,
        typer.Option(
            "--behind-proxy",
            help=bilingual(
                "Tin địa chỉ khách do reverse proxy gửi. Chỉ bật khi mọi kết nối đi qua proxy.",
                "Trust the client address sent by the reverse proxy. "
                "Only when every connection comes through it.",
            ),
        ),
    ] = False,
    config: ConfigOption = None,
) -> None:
    """Chạy dashboard chỉ đọc."""

    def action(result: CommandResult) -> None:
        credentials = read_credentials(os.environ)
        with open_app(config, read_only=True) as context:
            if credentials is None:
                logger.warning(
                    "dashboard chạy không cần đăng nhập, chỉ nhận địa chỉ localhost",
                    extra={"event": "no_login"},
                )
            application = create_app(context.dashboard(credentials))
            logger.info("dashboard chạy ở http://%s:%d", host, port, extra={"event": "serve"})
            run_server(
                application,
                host=host,
                port=port,
                proxy_headers=behind_proxy,
                forwarded_allow_ips="*" if behind_proxy else None,
                server_header=False,
                access_log=False,
            )
        result.lines.append("Đã dừng dashboard.")

    run_command("serve", as_json=False, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Chạy dashboard chỉ đọc. Thông tin đăng nhập đọc từ biến môi trường.",
            "Run the read-only dashboard. Credentials come from environment variables.",
        )
    )(serve)
