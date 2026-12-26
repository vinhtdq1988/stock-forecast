"""Sổ đăng ký plugin: đăng ký và tạo nguồn dữ liệu, chỉ báo, phương pháp, cách tổng hợp, kênh xuất
báo cáo và kênh gửi thông báo theo `id`.

Plugin có thuộc tính lớp `Params` (model pydantic) nhận một đối tượng tham số đã kiểm tra.
Plugin không có `Params` nhận tham số dạng từ khóa. Sai tham số là lỗi ngay khi khởi tạo.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

import pandas as pd
from pydantic import ValidationError

from stock_analysis.core.errors import ConfigError

Kind = Literal["datasource", "indicator", "analyzer", "aggregator", "exporter", "notifier"]
BUILTIN = "builtin"


@dataclass(frozen=True)
class PluginEntry:
    """Một plugin đã đăng ký. `origin` là `builtin`, thư mục hoặc entry point."""

    kind: Kind
    id: str
    version: str
    factory: Any
    origin: str = BUILTIN


@dataclass(frozen=True)
class IndicatorDefinition:
    """Khai báo của một chỉ báo (`contracts/plugins.md`)."""

    id: str
    version: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    function: Callable[..., pd.DataFrame]
    min_lookback: Callable[[Mapping[str, Any]], int]
    defaults: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BoundIndicator:
    """Chỉ báo cùng tham số đã chốt."""

    definition: IndicatorDefinition
    params: Mapping[str, Any]

    @property
    def min_lookback(self) -> int:
        return self.definition.min_lookback(self.params)

    def compute(self, bars: pd.DataFrame) -> pd.DataFrame:
        return self.definition.function(bars, **self.params)


class Registry:
    """Sổ đăng ký plugin theo loại và `id`; từ chối `id` trùng hoặc lạ."""

    def __init__(self) -> None:
        self._entries: dict[tuple[Kind, str], PluginEntry] = {}

    def register(self, kind: Kind, plugin_id: str, factory: Any, *, origin: str = BUILTIN) -> None:
        if (kind, plugin_id) in self._entries:
            known = self._entries[kind, plugin_id].origin
            raise ConfigError(f"Trùng id {kind} “{plugin_id}”: đã đăng ký từ {known}")
        version = getattr(factory, "version", None)
        if not isinstance(version, str) or not version:
            raise ConfigError(f"Plugin {kind} “{plugin_id}” không khai báo version")
        self._entries[kind, plugin_id] = PluginEntry(kind, plugin_id, version, factory, origin)

    def unregister(self, kind: Kind, plugin_id: str) -> None:
        self._entries.pop((kind, plugin_id), None)

    def entries(self, kind: Kind | None = None) -> list[PluginEntry]:
        found = [e for e in self._entries.values() if kind is None or e.kind == kind]
        return sorted(found, key=lambda e: (e.kind, e.id))

    def ids(self, kind: Kind) -> list[str]:
        return [entry.id for entry in self.entries(kind)]

    def get(self, kind: Kind, plugin_id: str) -> PluginEntry:
        try:
            return self._entries[kind, plugin_id]
        except KeyError:
            valid = ", ".join(self.ids(kind)) or "(chưa có)"
            raise ConfigError(f"Không có {kind} “{plugin_id}”. Các id hợp lệ: {valid}") from None

    def create(
        self,
        kind: Kind,
        plugin_id: str,
        params: Mapping[str, Any] | None = None,
        *,
        enabled: bool = True,
        **dependencies: Any,
    ) -> Any:
        """Tạo plugin. Trả `None` khi plugin đang tắt."""
        if not enabled:
            return None
        factory = self.get(kind, plugin_id).factory
        values = dict(params or {})
        if isinstance(factory, IndicatorDefinition):
            unknown = sorted(set(values) - set(factory.defaults))
            if unknown:
                raise ConfigError(f"Chỉ báo “{plugin_id}” không có tham số: {', '.join(unknown)}")
            return BoundIndicator(factory, {**factory.defaults, **values})
        try:
            model = getattr(factory, "Params", None)
            if model is not None:
                return factory(model.model_validate(values), **dependencies)
            return factory(**values, **dependencies)
        except (ValidationError, TypeError) as error:
            raise ConfigError(f"Sai tham số của {kind} “{plugin_id}”: {error}") from error


default_registry = Registry()


def register(kind: Kind, plugin_id: str, factory: Any, *, origin: str = BUILTIN) -> None:
    default_registry.register(kind, plugin_id, factory, origin=origin)


def create(
    kind: Kind,
    plugin_id: str,
    params: Mapping[str, Any] | None = None,
    *,
    enabled: bool = True,
    **dependencies: Any,
) -> Any:
    return default_registry.create(kind, plugin_id, params, enabled=enabled, **dependencies)


def _class_decorator[T](kind: Kind, plugin_id: str, registry: Registry | None) -> Callable[[T], T]:
    def decorate(factory: T) -> T:
        target = default_registry if registry is None else registry
        target.register(kind, plugin_id, factory)
        return factory

    return decorate


def register_analyzer[T](plugin_id: str, *, registry: Registry | None = None) -> Callable[[T], T]:
    return _class_decorator("analyzer", plugin_id, registry)


def register_aggregator[T](plugin_id: str, *, registry: Registry | None = None) -> Callable[[T], T]:
    return _class_decorator("aggregator", plugin_id, registry)


def register_datasource[T](plugin_id: str, *, registry: Registry | None = None) -> Callable[[T], T]:
    return _class_decorator("datasource", plugin_id, registry)


def register_exporter[T](plugin_id: str, *, registry: Registry | None = None) -> Callable[[T], T]:
    """Đăng ký một kênh xuất báo cáo hằng ngày (`core.ports.Exporter`)."""
    return _class_decorator("exporter", plugin_id, registry)


def register_notifier[T](plugin_id: str, *, registry: Registry | None = None) -> Callable[[T], T]:
    """Đăng ký một kênh gửi thông báo (`core.notification.Notifier`)."""
    return _class_decorator("notifier", plugin_id, registry)


def register_indicator(
    *,
    id: str,
    version: str,
    inputs: tuple[str, ...],
    outputs: tuple[str, ...],
    min_lookback: Callable[[Mapping[str, Any]], int],
    defaults: Mapping[str, Any] | None = None,
    registry: Registry | None = None,
) -> Callable[[Callable[..., pd.DataFrame]], Callable[..., pd.DataFrame]]:
    """Đăng ký một hàm chỉ báo `f(bars, **params) -> DataFrame`."""

    def decorate(function: Callable[..., pd.DataFrame]) -> Callable[..., pd.DataFrame]:
        definition = IndicatorDefinition(
            id=id,
            version=version,
            inputs=inputs,
            outputs=outputs,
            function=function,
            min_lookback=min_lookback,
            defaults=dict(defaults or {}),
        )
        target = default_registry if registry is None else registry
        target.register("indicator", id, definition)
        return function

    return decorate
