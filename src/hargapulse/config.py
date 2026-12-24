"""Every setting and folder in one place, so nothing is hidden inside the other files."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"  # downloaded files (not in Git)
REFERENCE = ROOT / "data" / "reference"  # small hand-checked files (in Git)
APP_DATA = ROOT / "data" / "app"  # small ready-made files for the dashboard (in Git)
DATABASE = ROOT / "data" / "hargapulse.duckdb"  # built by clean.py (not in Git)
SQL = ROOT / "sql"
REPORTS = ROOT / "reports"

# Official links, copied from the catalogue pages on data.gov.my.
BASE_URL = "https://storage.data.gov.my/pricecatcher"
LOOKUPS = ["lookup_item", "lookup_premise"]

# Complete months only. December 2026 was still being collected when this was built.
FIRST_MONTH = "2022-01"
LAST_MONTH = "2026-11"
SMALL_RUN_FIRST_MONTH = "2026-06"  # "--small" uses the last 6 complete months

SEED = 42  # makes every random step repeatable


def months(first: str = FIRST_MONTH, last: str = LAST_MONTH) -> list[str]:
    """List every month from first to last, such as ['2026-10', '2026-11']."""
    year, month = map(int, first.split("-"))
    result = []
    while f"{year}-{month:02d}" <= last:
        result.append(f"{year}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return result

# Basket comparison
BASKET_FIRST_DAY, BASKET_LAST_DAY = "2026-06-01", "2026-11-30"  # the last 6 complete months
MIN_SHOPS_STATE = 10  # shops needed for EVERY basket item before an area gets a total
MIN_SHOPS_DISTRICT = 5
BOOTSTRAPS = 1000

# Price changes: the same three months are compared, so seasons do not mislead us
TREND_MONTHS = (9, 11)  # September to November
TREND_YEARS = {"1 year": (2025, 2026), "4 years": (2022, 2026)}
MIN_MATCHED_SHOPS = 100

# Forecasts
HORIZON = 4  # weeks ahead
FIRST_BACKTEST_WEEK = "2024-01-01"  # first week we forecast in the backtest
FINAL_TEST_WEEK = "2026-06-01"  # from here on is only used once, for the final test
