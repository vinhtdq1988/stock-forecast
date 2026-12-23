"""Đa ngôn ngữ của dashboard (FR-018): `t()`, chọn ngôn ngữ, và mọi khóa trong template phải có."""

from importlib import resources

import jinja2
import pytest
from jinja2 import nodes

from stock_analysis.core.errors import ConfigError
from stock_analysis.reporting.locales import Locales, flat_keys, load_locales
from stock_analysis.web.i18n import Translator, pick_language

LOCALES = Locales(
    {
        "vi": {"ui": {"hello": "Chào {name}", "plain": "Xin chào", "braces": "{{không đổi}}"}},
        "en": {"ui": {"hello": "Hello {name}", "plain": "Hi", "braces": "{{unchanged}}"}},
    }
)


# --- Translator.t -----------------------------------------------------------------------------


def test_t_returns_the_text_of_the_language() -> None:
    assert Translator(LOCALES, "vi").t("plain") == "Xin chào"
    assert Translator(LOCALES, "en").t("plain") == "Hi"


def test_t_fills_in_the_values() -> None:
    assert Translator(LOCALES, "vi").t("hello", name="Vinh") == "Chào Vinh"
    assert Translator(LOCALES, "en").t("hello", name="Vinh") == "Hello Vinh"


def test_a_missing_key_is_an_error_and_never_an_empty_string() -> None:
    with pytest.raises(ConfigError, match="ui.khong_co"):
        Translator(LOCALES, "vi").t("khong_co")


def test_a_missing_value_is_an_error() -> None:
    with pytest.raises(ConfigError, match="name"):
        Translator(LOCALES, "vi").t("hello")


def test_braces_without_a_name_are_left_alone_only_when_doubled() -> None:
    assert Translator(LOCALES, "vi").t("braces") == "{không đổi}"


def test_the_translator_knows_its_language() -> None:
    assert Translator(LOCALES, "en").lang == "en"


# --- chọn ngôn ngữ ----------------------------------------------------------------------------


def test_the_query_beats_the_cookie_and_the_default() -> None:
    assert pick_language(query="en", cookie="vi", default="vi") == "en"


def test_the_cookie_beats_the_default() -> None:
    assert pick_language(query=None, cookie="en", default="vi") == "en"


def test_the_default_is_used_when_nothing_else_is_given() -> None:
    assert pick_language(query=None, cookie=None, default="en") == "en"


@pytest.mark.parametrize("junk", ["fr", "", "VI ", "../etc", "vi;en"])
def test_an_unknown_value_falls_through_to_the_next_source(junk: str) -> None:
    assert pick_language(query=junk, cookie="en", default="vi") == "en"
    assert pick_language(query=None, cookie=junk, default="en") == "en"
    assert pick_language(query=junk, cookie=junk, default="vi") == "vi"


# --- mọi khóa trong template ------------------------------------------------------------------


def template_keys() -> dict[str, list[str]]:
    """Khóa của mọi lời gọi `t('…')` trong `web/templates/`; lời gọi không có chuỗi hằng bị gom
    dưới khóa rỗng để test báo lỗi."""
    environment = jinja2.Environment()
    found: dict[str, list[str]] = {}
    directory = resources.files("stock_analysis.web") / "templates"
    for file in sorted(directory.iterdir(), key=lambda item: item.name):
        if not file.name.endswith(".j2"):
            continue
        tree = environment.parse(file.read_text(encoding="utf-8"))
        for call in tree.find_all(nodes.Call):
            if isinstance(call.node, nodes.Name) and call.node.name == "t":
                first = call.args[0] if call.args else None
                key = first.value if isinstance(first, nodes.Const) else ""
                found.setdefault(file.name, []).append(str(key))
    return found


def test_the_templates_exist_and_use_t() -> None:
    names = set(template_keys())

    assert {"base.html.j2", "login.html.j2", "overview.html.j2", "symbol.html.j2"} <= names
    assert {"performance.html.j2", "approvals.html.j2", "error.html.j2"} <= names


def test_every_t_call_in_a_template_uses_a_literal_key() -> None:
    dynamic = [name for name, keys in template_keys().items() if "" in keys]

    assert dynamic == []


def test_every_key_used_in_a_template_exists_in_both_languages() -> None:
    locales = load_locales()
    problems = []
    for name, keys in template_keys().items():
        for key in keys:
            for lang in ("vi", "en"):
                try:
                    locales.lookup(lang, f"ui.{key}")
                except ConfigError:
                    problems.append(f"{name}: ui.{key} thiếu ở {lang}.yaml")

    assert problems == []


def test_the_ui_section_has_the_same_keys_in_both_files() -> None:
    locales = load_locales()

    vi = flat_keys(locales.section("vi", "ui"))
    en = flat_keys(locales.section("en", "ui"))

    assert vi == en
    assert vi  # có chuỗi giao diện thật
