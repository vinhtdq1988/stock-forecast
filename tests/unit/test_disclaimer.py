"""Tuyên bố miễn trừ song ngữ (`requirements.md` mục 1.4)."""

import pytest

from stock_analysis.reporting import disclaimer


def test_text_is_in_both_languages() -> None:
    assert "không phải khuyến nghị đầu tư" in disclaimer.VIETNAMESE
    assert "không đảm bảo lợi nhuận" in disclaimer.VIETNAMESE
    assert "not investment advice" in disclaimer.ENGLISH
    assert "does not guarantee" in disclaimer.ENGLISH


@pytest.mark.parametrize("add", [disclaimer.add_to_markdown, disclaimer.add_to_console])
@pytest.mark.parametrize("body", ["# Báo cáo\n\nNội dung.\n", "Nội dung."])
def test_text_outputs_keep_the_body_and_end_with_both_texts(add: object, body: str) -> None:
    assert callable(add)
    result = add(body)

    assert result.startswith(body.rstrip("\n"))
    assert result.endswith("\n")
    assert result.index(disclaimer.VIETNAMESE) < result.index(disclaimer.ENGLISH)


def test_markdown_puts_the_disclaimer_in_its_own_quote_block() -> None:
    tail = disclaimer.add_to_markdown("x").removeprefix("x\n")

    assert tail == f"\n> {disclaimer.VIETNAMESE}\n>\n> {disclaimer.ENGLISH}\n"


def test_html_has_both_texts_in_a_footer_before_the_end_of_the_body() -> None:
    page = "<html><body><h1>Báo cáo</h1></body></html>"

    result = disclaimer.add_to_html(page)

    assert result.startswith("<html><body><h1>Báo cáo</h1>")
    assert result.endswith("</body></html>")
    footer = result[result.index("<footer") : result.index("</footer>")]
    assert 'class="disclaimer"' in footer
    assert footer.index(disclaimer.VIETNAMESE) < footer.index(disclaimer.ENGLISH)
    assert 'lang="vi"' in footer
    assert 'lang="en"' in footer


def test_html_without_a_body_tag_gets_the_footer_at_the_end() -> None:
    result = disclaimer.add_to_html("<p>Nội dung</p>")

    assert result.startswith("<p>Nội dung</p>")
    assert disclaimer.VIETNAMESE in result
    assert disclaimer.ENGLISH in result
    assert result.index("<footer") > result.index("Nội dung")


def test_json_gets_a_disclaimer_field_without_changing_the_input() -> None:
    payload = {"run_id": "a", "items": []}

    result = disclaimer.add_to_json(payload)

    assert result["disclaimer"] == {"vi": disclaimer.VIETNAMESE, "en": disclaimer.ENGLISH}
    assert result["items"] == []
    assert "disclaimer" not in payload
