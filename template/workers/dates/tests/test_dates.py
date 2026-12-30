from datetime import date

import pytest

from dates import meant

TODAY = date(2026, 3, 2)


@pytest.mark.parametrize(
    ("words", "day"),
    [
        ("yesterday", date(2026, 3, 1)),
        ("vor drei Tagen", date(2026, 2, 27)),
        ("avant-hier", date(2026, 2, 28)),
        ("вчера", date(2026, 3, 1)),
        ("2026-01-31", date(2026, 1, 31)),
        # Without a year it is the last one.
        ("24 December", date(2025, 12, 24)),
    ],
)
def test_a_day_is_understood_in_many_languages(words: str, day: date) -> None:
    assert meant(words, TODAY) == day


@pytest.mark.parametrize("words", ["", "banana", "yesterday" * 10_000])
def test_what_is_no_day_is_none(words: str) -> None:
    assert meant(words, TODAY) is None
