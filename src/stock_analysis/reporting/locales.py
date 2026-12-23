"""Nạp chuỗi hiển thị hai ngôn ngữ từ `locales/vi.yaml` và `locales/en.yaml` (F6.05).

Hai file phải có đúng cùng bộ khóa: lệch khóa là lỗi lúc nạp, nên không thể có câu thiếu bản dịch
mà không bị phát hiện. File được đọc bằng `importlib.resources`, nên chạy được cả khi cài thành
gói. Tra khóa thiếu báo lỗi, không trả chuỗi rỗng.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from importlib import resources
from importlib.resources.abc import Traversable
from typing import Any

import yaml

from stock_analysis.core.errors import ConfigError
from stock_analysis.core.explain import ExplainTemplates
from stock_analysis.core.models import LANGUAGES, Direction, Language

VERSION_LENGTH = 12
_SEPARATOR = "."


def flat_keys(data: Mapping[str, Any], prefix: str = "") -> frozenset[str]:
    """Khóa của mọi chuỗi lá, nối bằng dấu chấm: `explain.reasons.TREND_FLAT`."""
    keys: set[str] = set()
    for name, value in data.items():
        path = f"{prefix}{_SEPARATOR}{name}" if prefix else str(name)
        if isinstance(value, Mapping):
            keys |= flat_keys(value, path)
        else:
            keys.add(path)
    return frozenset(keys)


@dataclass(frozen=True)
class Locales:
    """Chuỗi của mọi ngôn ngữ. `texts[lang]` là nội dung đã nạp của file ngôn ngữ đó."""

    texts: Mapping[Language, Mapping[str, Any]]

    def _of(self, lang: str) -> Mapping[str, Any]:
        """Nội dung của một ngôn ngữ; ngôn ngữ lạ báo lỗi kèm các ngôn ngữ hợp lệ."""
        for name, text in self.texts.items():
            if name == lang:
                return text
        valid = ", ".join(self.texts)
        raise ConfigError(f"Không có ngôn ngữ “{lang}”. Các ngôn ngữ hợp lệ: {valid}")

    def lookup(self, lang: str, key: str) -> str:
        """Chuỗi theo khóa dạng `explain.score_term.confidence`. Thiếu thì báo `ConfigError`."""
        node: Any = self._of(lang)
        for part in key.split(_SEPARATOR):
            if not isinstance(node, Mapping) or part not in node:
                raise ConfigError(f"Thiếu chuỗi “{key}” trong locales/{lang}.yaml")
            node = node[part]
        if not isinstance(node, str):
            raise ConfigError(f"“{key}” trong locales/{lang}.yaml không phải một chuỗi")
        return node

    def section(self, lang: str, name: str) -> Mapping[str, Any]:
        """Một mục lớn như `explain`."""
        section = self._of(lang).get(name)
        if not isinstance(section, Mapping):
            raise ConfigError(f"Thiếu mục “{name}” trong locales/{lang}.yaml")
        return section


def default_source() -> Traversable:
    """Thư mục `locales/` nằm trong gói."""
    return resources.files("stock_analysis") / "locales"


def load_locales(source: Traversable | None = None) -> Locales:
    """Nạp mọi ngôn ngữ; thiếu file hoặc hai file lệch khóa thì báo `ConfigError`."""
    directory = default_source() if source is None else source
    texts: dict[Language, Mapping[str, Any]] = {}
    for lang in LANGUAGES:
        file = directory / f"{lang}.yaml"
        if not file.is_file():
            raise ConfigError(f"Thiếu file ngôn ngữ {lang}.yaml")
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ConfigError(f"{lang}.yaml phải là một bảng khóa–giá trị")
        texts[lang] = data

    reference = flat_keys(texts[LANGUAGES[0]])
    for lang in LANGUAGES[1:]:
        keys = flat_keys(texts[lang])
        missing, extra = sorted(reference - keys), sorted(keys - reference)
        if missing or extra:
            raise ConfigError(
                f"{LANGUAGES[0]}.yaml và {lang}.yaml lệch khóa. "
                f"Thiếu ở {lang}: {', '.join(missing) or '(không)'}. "
                f"Thừa ở {lang}: {', '.join(extra) or '(không)'}"
            )
    return Locales(texts)


def reason_codes_of(analyzer: Any) -> Mapping[str, Direction]:
    """`REASON_CODES` mà một phương pháp khai báo; phương pháp không khai báo thì trả rỗng."""
    codes: Mapping[str, Direction] = getattr(analyzer, "REASON_CODES", {})
    return codes


def explain_templates(
    locales: Locales, reason_directions: Mapping[str, Direction]
) -> ExplainTemplates:
    """Mẫu câu cho `core/explain.py`, kèm mã phiên bản tính từ nội dung mục `explain`."""
    texts = {lang: locales.section(lang, "explain") for lang in LANGUAGES}
    payload = json.dumps(texts, sort_keys=True, ensure_ascii=False, default=str)
    version = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:VERSION_LENGTH]
    return ExplainTemplates(version=version, texts=texts, reason_directions=dict(reason_directions))
