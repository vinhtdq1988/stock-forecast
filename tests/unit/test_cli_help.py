"""Trợ giúp dòng lệnh có tiếng Anh (FR-018): mọi lệnh và tùy chọn có phần “EN:”."""

from typing import Any

import typer.main

from stock_analysis.cli.app import app
from stock_analysis.cli.help_text import ENGLISH_MARK, bilingual


def test_bilingual_joins_vietnamese_and_english_in_one_line() -> None:
    assert bilingual("Chạy thử.", "Dry run.") == "Chạy thử. — EN: Dry run."
    assert ENGLISH_MARK in bilingual("a", "b")


def walk(command: Any, path: tuple[str, ...]) -> list[tuple[str, str | None]]:
    """Mọi lệnh và tùy chọn của cây lệnh: (tên đầy đủ, chữ trợ giúp).

    Dùng duck typing vì typer đóng gói click riêng (`typer._click`), không import trực tiếp.
    """
    found: list[tuple[str, str | None]] = [(" ".join(path), command.help)]
    for param in command.params:
        # Tùy chọn `--help` do click tự thêm; tham số vị trí không có chữ trợ giúp.
        if param.param_type_name == "option" and param.name != "help":
            found.append((f"{' '.join(path)} {param.opts[0]}", param.help))
    for name, child in getattr(command, "commands", {}).items():
        if not child.hidden:
            found += walk(child, (*path, name))
    return found


def test_every_command_and_option_has_an_english_part() -> None:
    items = walk(typer.main.get_command(app), ("sa",))

    missing = [name for name, text in items if ENGLISH_MARK not in (text or "")]

    assert len(items) > 50  # cây lệnh thật được duyệt, không phải cây rỗng
    assert missing == [], "Thiếu phần “EN:” ở: " + ", ".join(missing)


def test_the_commands_of_this_phase_are_in_the_tree() -> None:
    names = {name for name, _ in walk(typer.main.get_command(app), ("sa",))}

    assert {"sa explain", "sa scorecard", "sa report", "sa run loop"} <= names


def test_reconcile_and_its_options_have_an_english_part() -> None:
    items = dict(walk(typer.main.get_command(app), ("sa",)))

    assert "sa reconcile" in items
    options = {name for name in items if name.startswith("sa reconcile ")}
    assert {"sa reconcile --sources", "sa reconcile --fetch", "sa reconcile --from"} <= options
    assert all(ENGLISH_MARK in (items[name] or "") for name in items if "reconcile" in name)
