"""Step 0 of the monthly update. Is a newer complete month ready? If so, move on to it.

    python -m hargapulse.next_month

It prints 'month=2026-12' when there is something new, or 'month=' when there is not. The rest of
the pipeline then follows data/reference/last_month.txt.
"""

from datetime import date, datetime, timedelta, timezone

import duckdb

from hargapulse.config import LAST_MONTH, LOOKUPS, RAW, REFERENCE, month_days, shift_month
from hargapulse.download import download

MALAYSIA = timezone(timedelta(hours=8))
# Prices are not collected every single day, so a finished month can end a day or two early
DAYS_EARLY = 3


def newest_finished_month(today: date) -> str:
    """The calendar month before this one."""
    return shift_month(f"{today:%Y-%m}", -1)


def reaches_the_end(month: str, last_date: date) -> bool:
    """Does the file run to the end of its month, or was it still being filled?"""
    last_day = date.fromisoformat(month_days(month, month)[1])
    return last_date > last_day - timedelta(days=DAYS_EARLY)


def main() -> None:
    month = newest_finished_month(datetime.now(MALAYSIA).date())
    if month <= LAST_MONTH:
        print("month=")
        return
    name = f"pricecatcher_{month}"
    file = RAW / f"{name}.parquet"
    file.unlink(missing_ok=True)  # never trust a copy saved while the month was still going
    result = download(name)
    if result != "downloaded":
        raise SystemExit(f"{month} could not be downloaded ({result}). Try again in a few days.")
    last_date = duckdb.sql(f"SELECT max(date)::DATE FROM read_parquet('{file.as_posix()}')").fetchone()[0]
    if not reaches_the_end(month, last_date):
        file.unlink()
        raise SystemExit(f"{month} only runs to {last_date}, so it is not finished. Try again in a few days.")
    for lookup in LOOKUPS:  # new shops and items are added to these lists, so fetch them again
        (RAW / f"{lookup}.parquet").unlink(missing_ok=True)
    (REFERENCE / "last_month.txt").write_text(f"{month}\n", encoding="utf-8", newline="\n")
    print(f"month={month}")


if __name__ == "__main__":
    main()
