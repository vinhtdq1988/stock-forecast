"""Đa ngôn ngữ của dashboard: `Translator.t()` và cách chọn ngôn ngữ cho một yêu cầu (FR-018)."""

from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import LANGUAGES, Language
from stock_analysis.reporting.locales import Locales

UI_SECTION = "ui"


class Translator:
    """Chuỗi giao diện của một ngôn ngữ, lấy từ mục `ui` của `locales/<ngôn ngữ>.yaml`."""

    def __init__(self, locales: Locales, lang: Language) -> None:
        self._locales = locales
        self.lang = lang

    def t(self, key: str, **values: object) -> str:
        """Chuỗi của `key` (không gồm tiền tố `ui.`), thay `{tên}` bằng `values`.

        Thiếu khóa hoặc thiếu giá trị thì báo `ConfigError`, không bao giờ trả chuỗi rỗng; dấu
        ngoặc nhọn hiển thị viết đôi (`{{` và `}}`).
        """
        text = self._locales.lookup(self.lang, f"{UI_SECTION}.{key}")
        try:
            return text.format_map(values)
        except KeyError as missing:
            raise ConfigError(
                f"Chuỗi ui.{key} cần giá trị {missing.args[0]} nhưng không được truyền vào"
            ) from None


def _valid(value: str | None) -> Language | None:
    for lang in LANGUAGES:
        if lang == value:
            return lang
    return None


def pick_language(*, query: str | None, cookie: str | None, default: Language) -> Language:
    """Ngôn ngữ của yêu cầu: tham số `lang`, rồi cookie, rồi `delivery.language`.

    Giá trị lạ bị bỏ qua và xét nguồn kế tiếp.
    """
    return _valid(query) or _valid(cookie) or default
