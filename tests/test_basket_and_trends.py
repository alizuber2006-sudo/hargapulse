"""Check the comparisons on small made-up examples where we know the right answer."""

import duckdb
import numpy as np
import pandas as pd
import pytest

from hargapulse.basket import compare, gap, how_often
from hargapulse.database import query
from hargapulse.stats import median_down

ITEMS = [1, 2]


def shops(state, prices, first_code, items=ITEMS):
    """Ten shops in a state, each selling the given items at the given prices."""
    return [{"state": state, "premise_code": first_code + n, "item_code": item, "price": price}
            for n in range(10) for item, price in zip(items, prices)]  # fmt: skip


@pytest.fixture
def prices():
    return pd.DataFrame(
        shops("Cheap", [5, 10], 100) + shops("Costly", [6, 12], 200)
        + shops("Half empty", [1], 300, items=[1])  # very cheap, but item 2 is missing
    )  # fmt: skip


def test_totals_and_gap(prices):
    table, draws = compare(prices, ["state"], 10, ITEMS, times=50)
    costs = table.set_index("state").cost
    assert costs["Cheap"] == 15 and costs["Costly"] == 18
    result = gap(table, draws, ["state"])
    assert (result["cheapest"], result["most_expensive"], result["gap_rm"]) == ("Cheap", "Costly", 3)


def test_how_often_each_state_comes_first():
    draws = {("A",): np.array([1, 1, 1, 9]), ("B",): np.array([2, 2, 2, 2])}
    assert how_often(draws, "cheapest") == {"A": 75, "B": 25}
    assert how_often(draws, "most expensive") == {"B": 75, "A": 25}


def test_missing_items_never_look_cheap(prices):
    table, draws = compare(prices, ["state"], 10, ITEMS, times=50)
    row = table.set_index("state").loc["Half empty"]
    assert np.isnan(row.cost) and row.items_covered == 1
    assert ("Half empty",) not in draws


def test_too_few_shops_is_not_ranked(prices):
    table, _ = compare(prices, ["state"], 11, ITEMS, times=50)
    assert table.cost.isna().all()


def test_interval_holds_the_estimate():
    rng = np.random.default_rng(1)
    rows = pd.DataFrame({"state": "A", "premise_code": np.repeat(range(80), 2),
                         "item_code": ITEMS * 80, "price": rng.normal(10, 1, 160)})  # fmt: skip
    row = compare(rows, ["state"], 10, ITEMS, times=300)[0].iloc[0]
    assert row.low < row.cost < row.high


def test_fast_median_matches_numpy():
    rng = np.random.default_rng(2)
    values = rng.normal(size=(31, 12))
    values[rng.random(values.shape) < 0.3] = np.nan
    np.testing.assert_allclose(median_down(values), np.nanmedian(values, axis=0))


def price_table(rows):
    con = duckdb.connect()
    prices = pd.DataFrame(rows, columns=["date", "premise_code", "item_code", "price"])
    prices["date"] = pd.to_datetime(prices.date)
    items = pd.DataFrame({"item_code": [1], "item": ["TOMATO"], "unit": ["1kg"],
                          "item_category": ["SAYUR"]})  # fmt: skip
    shop_list = pd.DataFrame({"premise_code": range(1, 40), "state": "Perak", "shop_type": "Pasar Mini"})
    con.execute("CREATE TABLE prices AS SELECT * REPLACE (date::DATE AS date) FROM prices")
    con.execute("CREATE TABLE items AS SELECT * FROM items")
    con.execute("CREATE TABLE shops AS SELECT * FROM shop_list")
    return con


def test_new_cheap_shops_do_not_look_like_a_price_fall():
    """No shop changes its price. Cheap shops join later. The honest answer is 'no change'."""
    rows = [(f"{year}-10-05", shop, 1, 10.0) for year in (2025, 2026) for shop in range(1, 11)]
    rows += [("2026-10-05", shop, 1, 5.0) for shop in range(11, 31)]
    result = query(price_table(rows), "price_changes", before_first="2025-09-01", before_last="2025-11-30",
                   after_first="2026-09-01", after_last="2026-11-30", min_matched=5).iloc[0]  # fmt: skip
    assert result.all_shops_change == -50  # the simple comparison is fooled
    assert result.same_shop_change == 0  # ours is not
    assert result.matched_shops == 10


def test_periods_can_cross_a_new_year():
    """November to January has to work too, because the monthly update will get there."""
    rows = [(day, shop, 1, price) for shop in range(1, 11) for day, price in
            [("2025-11-05", 10.0), ("2026-01-05", 10.0), ("2026-06-01", 99.0),
             ("2026-11-05", 12.0), ("2027-01-05", 12.0)]]  # fmt: skip
    result = query(price_table(rows), "price_changes", before_first="2025-11-01",
                   before_last="2026-01-31", after_first="2026-11-01", after_last="2027-01-31",
                   min_matched=5).iloc[0]  # fmt: skip
    assert result.same_shop_change == pytest.approx(20) and result.matched_shops == 10


def test_one_visit_spike_is_found():
    rows = [("2026-10-01", 1, 1, 5.0), ("2026-10-08", 1, 1, 50.0), ("2026-10-15", 1, 1, 5.0),
            # a real price rise that lasts is not a spike
            ("2026-10-01", 2, 1, 5.0), ("2026-10-08", 2, 1, 12.0), ("2026-10-15", 2, 1, 12.0)]  # fmt: skip
    spikes = query(price_table(rows), "unusual_prices", first_day="2026-01-01")
    assert len(spikes) == 1
    assert spikes.price[0] == 50 and spikes.times_usual[0] == pytest.approx(10)
