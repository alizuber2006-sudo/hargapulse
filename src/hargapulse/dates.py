"""Small date helpers shared by the dashboard, the README and the report."""

from datetime import date, datetime, timedelta, timezone

import pandas as pd

MALAYSIA = timezone(timedelta(hours=8))


def malaysia_today() -> date:
    """Today's date in Malaysia. Web servers usually run on another time zone."""
    return datetime.now(MALAYSIA).date()


def period_text(first, last) -> str:
    """'June to November 2026', or 'December 2026 to May 2027' when it crosses a new year."""
    first, last = pd.Timestamp(first), pd.Timestamp(last)
    start = f"{first:%B}" if first.year == last.year else f"{first:%B %Y}"
    return f"{start} to {last:%B %Y}"


def day_text(day) -> str:
    """'9 March 2027', without the zero in '09'."""
    day = pd.Timestamp(day)
    return f"{day.day} {day:%B %Y}"


def week_has_passed(week, today: date) -> bool:
    """A week starts on its Monday and has passed once its Sunday is over."""
    return today > (pd.Timestamp(week) + timedelta(days=6)).date()
