"""Kho kết quả backtest trên đĩa: `<artifacts_dir>/backtests/<run_id>/`.

Thư mục được ghi vào chỗ tạm rồi đổi tên một lần, nên không bao giờ có kết quả dở dang.
"""

import hashlib
import json
import shutil
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

_FORECASTS = "forecasts.parquet"
_LEARNED = "learned_forecasts.parquet"
_METRICS = "metrics.json"
_CONFIG = "config.yaml"
_REPORT = "report.md"
_SIGNALS = "signals.parquet"
_FIGURES = "figures"
_SUMMARY = "summary.json"
# Các khóa của `metrics.json` và của mỗi cửa sổ được đưa vào `result_hash`.
_HASHED_KEYS = ("data_hash", "horizons", "next_step")
_HASHED_WINDOW_KEYS = ("id", "start", "end", "actual_sessions")


class FileArtifactStore:
    """Lưu kết quả backtest thành file trong thư mục `artifacts_dir`."""

    def __init__(self, artifacts_dir: Path) -> None:
        self.root = artifacts_dir / "backtests"
        self._simulations = artifacts_dir / "simulations"

    def backtest_dir(self, run_id: str) -> Path:
        return self.root / run_id

    def result_hash(self, forecasts: pd.DataFrame, metrics: Mapping[str, Any]) -> str:
        """SHA-256 của dự báo (trừ `run_id`) và bốn khóa của `metrics.json`."""
        kept: dict[str, Any] = {key: metrics[key] for key in _HASHED_KEYS}
        kept["windows"] = [
            {key: window[key] for key in _HASHED_WINDOW_KEYS} for window in metrics["windows"]
        ]
        table = forecasts.drop(columns="run_id", errors="ignore")
        text = table.to_csv(index=False, lineterminator="\n")
        text += json.dumps(kept, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def save_backtest(
        self,
        run_id: str,
        *,
        forecasts: pd.DataFrame,
        metrics: Mapping[str, Any],
        config_yaml: str,
        report: str,
        figures: Mapping[str, bytes],
        signals: pd.DataFrame | None = None,
        extra_reports: Mapping[str, str] | None = None,
        learned_forecasts: pd.DataFrame | None = None,
    ) -> str:
        """`signals` ghi thành `signals.parquet`; `extra_reports` là `{tên file: nội dung}`, ví
        dụ `ablation.md`. `learned_forecasts` ghi thành `learned_forecasts.parquet`. Cả ba không
        vào `result_hash`."""
        target = self.backtest_dir(run_id)
        if target.exists():
            raise FileExistsError(f"Đã có kết quả của lần chạy {run_id}: {target}")
        temporary = target.with_name(f".{run_id}.tmp")
        shutil.rmtree(temporary, ignore_errors=True)
        temporary.mkdir(parents=True)
        try:
            forecasts.to_parquet(temporary / _FORECASTS, index=False)
            content = json.dumps(metrics, ensure_ascii=False, indent=2, allow_nan=False)
            self._write(temporary / _METRICS, content)
            self._write(temporary / _CONFIG, config_yaml)
            self._write(temporary / _REPORT, report)
            if signals is not None:
                signals.to_parquet(temporary / _SIGNALS, index=False)
            if learned_forecasts is not None:
                learned_forecasts.to_parquet(temporary / _LEARNED, index=False)
            for name, text in (extra_reports or {}).items():
                self._write(temporary / name, text)
            if figures:
                (temporary / _FIGURES).mkdir()
                for name, image in figures.items():
                    (temporary / _FIGURES / name).write_bytes(image)
            temporary.rename(target)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
        return target.as_posix()

    def simulation_dir(self, run_id: str) -> Path:
        return self._simulations / run_id

    def save_simulation(
        self,
        run_id: str,
        *,
        tables: Mapping[str, pd.DataFrame],
        summary: Mapping[str, Any],
        reports: Mapping[str, str],
    ) -> str:
        """Ghi `<tên bảng>.parquet`, `summary.json` và các báo cáo của một lần mô phỏng."""
        target = self.simulation_dir(run_id)
        if target.exists():
            raise FileExistsError(f"Đã có kết quả của lần mô phỏng {run_id}: {target}")
        temporary = target.with_name(f".{run_id}.tmp")
        shutil.rmtree(temporary, ignore_errors=True)
        temporary.mkdir(parents=True)
        try:
            for name, table in tables.items():
                table.to_parquet(temporary / f"{name}.parquet", index=False)
            content = json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)
            self._write(temporary / _SUMMARY, content)
            for name, text in reports.items():
                self._write(temporary / name, text)
            temporary.rename(target)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
        return target.as_posix()

    def load_simulation_summary(self, run_id: str) -> dict[str, Any] | None:
        path = self.simulation_dir(run_id) / _SUMMARY
        if not path.is_file():
            return None
        found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return found

    def load_simulation_table(self, run_id: str, name: str) -> pd.DataFrame:
        return pd.read_parquet(self.simulation_dir(run_id) / f"{name}.parquet")

    @staticmethod
    def _write(path: Path, text: str) -> None:
        path.write_text(text, encoding="utf-8", newline="\n")

    def load_forecasts(self, run_id: str) -> pd.DataFrame:
        return self._table(run_id, _FORECASTS)

    def load_learned_forecasts(self, run_id: str) -> pd.DataFrame | None:
        if not (self.backtest_dir(run_id) / _LEARNED).is_file():
            return None
        return self._table(run_id, _LEARNED)

    def _table(self, run_id: str, name: str) -> pd.DataFrame:
        frame = pd.read_parquet(self.backtest_dir(run_id) / name)
        if "as_of_date" in frame and len(frame):
            frame["as_of_date"] = [
                day if isinstance(day, date) else pd.Timestamp(day).date()
                for day in frame["as_of_date"]
            ]
        return frame

    def _read(self, run_id: str, name: str) -> str | None:
        path = self.backtest_dir(run_id) / name
        return path.read_text(encoding="utf-8") if path.is_file() else None

    def load_metrics(self, run_id: str) -> dict[str, Any] | None:
        text = self._read(run_id, _METRICS)
        if text is None:
            return None
        found: dict[str, Any] = json.loads(text)
        return found

    def load_report(self, run_id: str) -> str | None:
        return self._read(run_id, _REPORT)
