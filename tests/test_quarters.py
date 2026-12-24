"""The map through time must not be fooled by shops joining or leaving, or by missing items."""

import duckdb
import pandas as pd
import pytest

from hargapulse.config import MIN_SHOPS_STATE, REPORTS, SQL
from hargapulse.quarters import last_quarter_day, quarter_costs, quarter_name


def make_changes(prices: list[tuple]) -> pd.DataFrame:
    """Run the real SQL on made-up prices: (date, shop, item, price). Every shop is in Perak."""
    con = duckdb.connect()
    rows = pd.DataFrame(prices, columns=["date", "premise_code", "item_code", "price"])
    con.execute("CREATE TABLE prices AS SELECT date::DATE AS date, premise_code, item_code, price FROM rows")
    con.execute("CREATE TABLE tracked AS SELECT DISTINCT item_code, 1 AS in_basket FROM prices")
    con.execute("CREATE TABLE shops AS SELECT DISTINCT premise_code, 'Perak' AS state FROM prices")
    sql = (SQL / "quarter_changes.sql").read_text(encoding="utf-8")
    return con.execute(sql, dict(first_day="2026-06-01", last_day="2026-11-30", last_quarter_day="2026-09-30")).df()


def test_a_new_expensive_shop_does_not_change_the_past():
    old = [(day, shop, 1, 10.0) for day in ("2022-02-01", "2026-07-01") for shop in range(10)]
    new = [("2026-07-01", shop, 1, 90.0) for shop in range(10, 40)]  # joined later
    gone = [("2022-02-01", shop, 1, 1.0) for shop in range(40, 80)]  # left before now
    changes = make_changes(old + new + gone).set_index("quarter")
    assert changes.loc["2022-01-01", "ratio"] == 1 and changes.loc["2022-01-01", "same_shops"] == 10


def test_a_real_change_is_found():
    prices = [("2022-02-01", shop, 1, 8.0) for shop in range(10)] + [("2026-07-01", shop, 1, 10.0) for shop in range(10)]
    assert make_changes(prices).set_index("quarter").loc["2022-01-01", "ratio"] == pytest.approx(0.8)


def test_a_missing_item_means_no_total():
    now = pd.DataFrame({"state": ["Perak"] * 2, "item_code": [1, 2], "price": [10.0, 5.0], "enough_shops": True})
    changes = pd.DataFrame({"state": ["Perak"] * 4, "quarter": ["a", "a", "b", "b"], "item_code": [1, 2, 1, 2],
                            "same_shops": [10, 10, 10, 9], "ratio": [1.0, 0.8, 1.0, 0.8]})  # fmt: skip
    table = quarter_costs(changes, now, items=2, min_shops=10).set_index("quarter")
    assert table.cost["a"] == 14 and pd.isna(table.cost["b"])  # 9 shops are too few


@pytest.mark.parametrize("last_day, expected", [("2026-11-30", "2026-09-30"), ("2026-12-31", "2026-12-31"),
                                                ("2027-01-31", "2026-12-31")])  # fmt: skip
def test_only_complete_quarters(last_day, expected):
    assert last_quarter_day(last_day) == expected


def test_saved_map_follows_the_rules():
    table = pd.read_csv(REPORTS / "basket_by_quarter.csv")
    items = int(pd.read_csv(REPORTS / "basket_item_prices.csv").item_code.nunique())
    shown = table[table.cost.notna()]
    assert (shown.items_covered == items).all() and (shown.fewest_same_shops >= MIN_SHOPS_STATE).all()
    assert (table[table.cost.isna()].items_covered < items).all()
    assert (table.quarter.map(quarter_name) == table.quarter_name).all()
    unranked = set(pd.read_csv(REPORTS / "basket_by_state.csv").query("cost.isna()").state)
    assert not unranked & set(shown.state)  # grey in the main map means grey here too
