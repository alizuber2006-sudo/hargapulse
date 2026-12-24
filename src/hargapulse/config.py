"""Every setting and folder in one place, so nothing is hidden inside the other files."""

import os
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# "python -m hargapulse.run_all --small" uses the last 6 complete months only. It has its own
# database and reports folder, so a quick test can never overwrite the real results.
SMALL = os.environ.get("HARGAPULSE_SMALL") == "1"

RAW = ROOT / "data" / "raw"  # downloaded files (not in Git)
REFERENCE = ROOT / "data" / "reference"  # small hand-checked files (in Git)
APP_DATA = ROOT / "data" / "app"  # small ready-made files for the dashboard (in Git)
DATABASE = ROOT / "data" / ("small.duckdb" if SMALL else "hargapulse.duckdb")  # not in Git
SQL = ROOT / "sql"
REPORTS = ROOT / "reports" / "small" if SMALL else ROOT / "reports"

# Official links, copied from the catalogue pages on data.gov.my.
BASE_URL = "https://storage.data.gov.my/pricecatcher"
LOOKUPS = ["lookup_item", "lookup_premise"]


def shift_month(month: str, by: int) -> str:
    """Move a month such as '2026-11' forwards or backwards."""
    count = int(month[:4]) * 12 + int(month[5:]) - 1 + by
    return f"{count // 12}-{count % 12 + 1:02d}"


def month_days(first: str, last: str) -> tuple[str, str]:
    """The first day of one month and the last day of another."""
    return f"{first}-01", f"{last}-{monthrange(int(last[:4]), int(last[5:]))[1]}"


# The newest complete month. The monthly update moves this file on, and every period below
# follows it. Nothing else has to be changed by hand.
LAST_MONTH = (REFERENCE / "last_month.txt").read_text(encoding="utf-8").strip()
FIRST_MONTH = shift_month(LAST_MONTH, -5) if SMALL else "2022-01"


def months(first: str = FIRST_MONTH, last: str = LAST_MONTH) -> list[str]:
    """List every month from first to last, such as ['2026-10', '2026-11']."""
    result = []
    while first <= last:
        result.append(first)
        first = shift_month(first, 1)
    return result


# State borders from the Department of Statistics Malaysia, fixed to one exact version.
MAP_URL = ("https://raw.githubusercontent.com/dosm-malaysia/data-open/"
           "21a78e98efd4cd9b022a27a1bf67d167076b7591/datasets/geodata/administrative_1_state.geojson")  # fmt: skip

SEED = 42  # makes every random step repeatable


def last_full_week_end(last_day: str) -> str:
    """The Monday after the last full week. Weeks run from Monday to Sunday."""
    after = date.fromisoformat(last_day) + timedelta(days=1)
    return str(after - timedelta(days=after.weekday()))


# Basket comparison: the last 6 complete months
BASKET_FIRST_DAY, BASKET_LAST_DAY = month_days(shift_month(LAST_MONTH, -5), LAST_MONTH)
MIN_SHOPS_STATE = 10  # shops needed for EVERY basket item before an area gets a total
MIN_SHOPS_DISTRICT = 5
BOOTSTRAPS = 1000

# Weekly prices: full weeks only
FIRST_WEEK = "2022-01-03"
WEEKS_BEFORE = last_full_week_end(BASKET_LAST_DAY)

# Price changes: the last 3 months against the same months earlier, so seasons do not mislead us
TREND_PERIODS = {
    label: tuple(month_days(shift_month(LAST_MONTH, -2 - ago), shift_month(LAST_MONTH, -ago))
                 for ago in (months_ago, 0))
    for label, months_ago in {"1 year": 12, "4 years": 48}.items()
}  # fmt: skip
MIN_MATCHED_SHOPS = 100
UNUSUAL_FROM = month_days(shift_month(LAST_MONTH, -11), LAST_MONTH)[0]  # the last 12 months

# Forecasts
HORIZON = 4  # weeks ahead
FIRST_BACKTEST_WEEK = "2024-01-01"  # first week we forecast in the backtest
# The final test was run once, on these weeks. It is frozen: see forecast.py.
FINAL_TEST_WEEK = "2026-06-01"
FINAL_TEST_LAST_WEEK = "2026-11-23"
