"""Phần lõi của thông báo đẩy: khóa chống trùng, lọc theo mức, nội dung song ngữ (US6)."""

from datetime import date, datetime
from typing import get_args

from stock_analysis.core.models import LANGUAGES, Alert, AlertKind, Language
from stock_analysis.core.notification import compose, notification_key, wanted
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.locales import load_locales

ZONE = "Asia/Ho_Chi_Minh"
TEXTS = {lang: load_locales().section(lang, "notify") for lang in LANGUAGES}
DISCLAIMERS: dict[Language, str] = {"vi": VIETNAMESE, "en": ENGLISH}


def alert(
    kind: AlertKind = "pipeline_missed",
    subject: str = "2026-12-21",
    message: str = "Phiên 2026-12-21 bị lỡ",
    opened: str = "2026-12-22T09:00:00+07:00",
) -> Alert:
    at = datetime.fromisoformat(opened)
    return Alert(kind=kind, subject=subject, message=message, first_seen_at=at, last_seen_at=at)


def test_the_key_uses_the_vietnam_day_the_alert_was_opened() -> None:
    # 17:30 UTC ngày 21 là 00:30 ngày 22 ở Việt Nam.
    key = notification_key(alert(opened="2026-12-21T17:30:00+00:00"), "telegram", timezone=ZONE)

    assert (key.day, key.kind, key.subject, key.channel) == (
        date(2026, 12, 22),
        "pipeline_missed",
        "2026-12-21",
        "telegram",
    )


def test_an_alert_seen_again_later_keeps_its_key() -> None:
    first = alert()
    later = first.model_copy(
        update={"last_seen_at": datetime.fromisoformat("2026-12-24T09:00:00+07:00")}
    )

    assert notification_key(first, "email", timezone=ZONE) == notification_key(
        later, "email", timezone=ZONE
    )


def test_only_alerts_from_the_minimum_level_are_wanted() -> None:
    high, middle, low = alert(), alert("drift", "x"), alert("extra_data_missing", "y")

    assert wanted([high, middle, low], "alert") == [high]
    assert wanted([high, middle, low], "warn") == [high, middle]
    assert wanted([high, middle, low], "info") == [high, middle, low]


def test_a_failed_channel_is_never_reported_through_the_channels() -> None:
    """Nếu gửi cả `notify_failed` thì một kênh hỏng sẽ tự sinh thêm tin."""
    assert wanted([alert("notify_failed", "telegram")], "info") == []


def test_the_message_is_bilingual_short_and_has_the_disclaimer() -> None:
    message = compose([alert()], texts=TEXTS, disclaimers=DISCLAIMERS)

    assert "Phiên 2026-12-21 bị lỡ" in message.body
    assert TEXTS["vi"]["kinds"]["pipeline_missed"] in message.body
    assert TEXTS["en"]["kinds"]["pipeline_missed"] in message.body
    assert VIETNAMESE in message.body
    assert ENGLISH in message.body
    assert "\n" not in message.title


def test_many_long_alerts_still_fit_in_one_telegram_message() -> None:
    many = [alert(subject=f"s{number}", message="chi tiết " * 200) for number in range(60)]

    message = compose(many, texts=TEXTS, disclaimers=DISCLAIMERS)

    assert len(f"{message.title}\n\n{message.body}") <= 4096
    assert "60" in message.title
    # Phần không liệt kê được nói rõ, và miễn trừ không bao giờ bị cắt.
    assert "50" in message.body
    assert ENGLISH in message.body


def test_every_kind_of_alert_has_a_name_in_both_languages() -> None:
    for lang in LANGUAGES:
        assert set(TEXTS[lang]["kinds"]) == set(get_args(AlertKind))
