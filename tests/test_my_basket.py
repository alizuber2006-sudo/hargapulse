"""The My Basket sums, on a tiny example where we know the answers."""

import pandas as pd
import pytest

from hargapulse.config import REPORTS
from hargapulse.my_basket import differences, totals, usable_prices


@pytest.fixture
def prices():
    rows = [("A", 1, 5.0, 50), ("A", 2, 10.0, 50), ("B", 1, 6.0, 50), ("B", 2, 8.0, 50),
            ("C", 1, 1.0, 50),  # very cheap, but item 2 was never recorded there
            ("D", 1, 1.0, 50), ("D", 2, 1.0, 9)]  # item 2 comes from too few shops  # fmt: skip
    table = pd.DataFrame(rows, columns=["state", "item_code", "price", "shops"])
    return usable_prices(table.assign(enough_shops=table.shops >= 10))


def test_quantities_are_multiplied_and_states_ranked(prices):
    table = totals(prices, {1: 2, 2: 3}).set_index("state")
    assert table.total["A"] == 2 * 5 + 3 * 10 and table.total["B"] == 2 * 6 + 3 * 8
    assert table["rank"]["B"] == 1 and table["rank"]["A"] == 2


def test_state_missing_a_chosen_item_is_not_ranked(prices):
    table = totals(prices, {1: 1, 2: 1}).set_index("state")
    for state in ("C", "D"):
        assert pd.isna(table.total[state]) and pd.isna(table["rank"][state])
        assert table.missing[state] == [2]


def test_state_is_ranked_when_the_missing_item_was_not_chosen(prices):
    table = totals(prices, {1: 1})
    assert table.total.notna().all()
    assert table["rank"].tolist() == [1, 1, 3, 4]  # C and D tie


def test_differences_add_up_to_the_gap(prices):
    quantities = {1: 2, 2: 3}
    parts = differences(prices, quantities, "A", "B")
    table = totals(prices, quantities).set_index("state").total
    assert parts.difference.sum() == table["A"] - table["B"] == 4
    assert parts.item_code.tolist() == [2, 1]  # the biggest cause comes first


def test_all_20_items_give_the_main_basket():
    """One of everything must match the published basket cost of every state."""
    prices = usable_prices(pd.read_csv(REPORTS / "basket_item_prices.csv"))
    mine = totals(prices, dict.fromkeys(prices.index, 1)).set_index("state").total.sort_index()
    main = pd.read_csv(REPORTS / "basket_by_state.csv").set_index("state").cost.sort_index()
    pd.testing.assert_series_equal(mine, main, check_names=False, atol=0.002)
