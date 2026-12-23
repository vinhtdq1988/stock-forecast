"""Tình trạng của một phiên, đọc từ cơ sở dữ liệu: dùng chung cho `auto` và `health`."""

import re
from datetime import date

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.models import Instrument, RunRecord
from stock_analysis.core.ports import AnalysisRepository
from stock_analysis.pipeline.auto_decision import SymbolFacts, is_settled_skip

MODEL_KEY = "model_spec_version"
# Mở đầu lời nhắn của dòng ghi nhận phiên bị lỡ.
MISSED_PREFIX = "Bị lỡ"
_VERSION = re.compile(rf"^{MODEL_KEY}=(\w+)(?:; )?")


def daily_message(model_spec_version: str, text: str = "") -> str:
    """Lời nhắn của dòng `daily`; mở đầu bằng phiên bản mô hình đã dùng cho phiên đó."""
    return f"{MODEL_KEY}={model_spec_version}" + (f"; {text}" if text else "")


def message_version(message: str | None) -> str | None:
    found = _VERSION.match(message or "")
    return found.group(1) if found else None


def message_text(message: str | None) -> str:
    """Phần lời nhắn không kể phiên bản."""
    return _VERSION.sub("", message or "")


def is_missed_record(run: RunRecord) -> bool:
    """Dòng ghi rằng phiên đã bị lỡ, không phải một lần chạy thật."""
    return run.step == "daily" and message_text(run.message).startswith(MISSED_PREFIX)


class SessionState:
    """Tình trạng từng mã trong một phiên; nhớ ngày có giá để không đọc lại nhiều lần."""

    def __init__(self, repository: AnalysisRepository, config: AppConfig) -> None:
        self._repository = repository
        self._config = config
        self._dates: dict[str, list[date]] = {}

    def facts(
        self, session: date, model_spec_version: str, symbols: list[str] | None = None
    ) -> list[SymbolFacts]:
        """Mỗi mã trong cấu hình (hoặc trong `symbols`) một dòng."""
        live: dict[str, set[str]] = {}
        for forecast in self._repository.scoring_forecasts(
            model_spec_version=model_spec_version, as_of=session
        ):
            live.setdefault(forecast.symbol, set()).add(forecast.horizon)
        blocked = self._blocked_symbols(session)
        result = []
        for item in self._config.universe.symbols:
            if symbols is not None and item.symbol not in symbols:
                continue
            # Mã bị cổng chất lượng chặn cũng là đã xong: lý do (lỗi trong 20 phiên cuối) không
            # mất đi khi thử lại, nên chạy lại cả ngày chỉ sinh thêm `pipeline_failed` trùng.
            settled = item.symbol in blocked or is_settled_skip(
                Instrument.model_validate(item.model_dump()),
                self._price_dates(item.symbol),
                session=session,
                min_history_sessions=self._config.quality.min_history_sessions,
                history_start=self._config.analysis.history_start,
            )
            result.append(SymbolFacts(item.symbol, frozenset(live.get(item.symbol, ())), settled))
        return result

    def _blocked_symbols(self, session: date) -> set[str]:
        """Mã mà dòng `analyze` mới nhất của phiên là `blocked`."""
        latest: dict[str, RunRecord] = {}
        for run in self._repository.list_runs(step="analyze"):
            if run.target_session == session:
                latest[run.symbol] = run
        return {symbol for symbol, run in latest.items() if run.status == "blocked"}

    def _price_dates(self, symbol: str) -> list[date]:
        if symbol not in self._dates:
            self._dates[symbol] = list(self._repository.load_bars(symbol)["date"].dt.date)
        return self._dates[symbol]
