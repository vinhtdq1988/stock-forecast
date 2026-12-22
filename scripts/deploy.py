"""Triển khai hệ thống lên máy chủ: `python scripts/deploy.py --help`.

Vỏ mỏng; mã nằm ở `src/stock_analysis/ops/deploy/` để test được.
"""

import io
import sys

from stock_analysis.ops.deploy.cli import main

if __name__ == "__main__":
    # Console Windows mặc định không phải UTF-8, nên chữ tiếng Việt sẽ bị lỗi.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
