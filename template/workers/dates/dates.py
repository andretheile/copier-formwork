"""Which day somebody meant."""

from datetime import date, datetime, time

import dateparser

_LONGEST = 100


def meant(words: str, today: date) -> date | None:
    """The day that these words mean where it is `today`, or None when nobody could tell.

    They may be in most languages. A day without a year is the last one before `today`.
    """
    # Nobody needs that many letters for a day, and the library would look at them for seconds.
    if len(words) > _LONGEST:
        return None
    now = datetime.combine(today, time())
    found = dateparser.parse(words, settings={"RELATIVE_BASE": now, "PREFER_DATES_FROM": "past"})
    return found.date() if found else None
