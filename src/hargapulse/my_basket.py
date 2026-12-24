"""The sums behind the "My Basket" page.

It uses the same typical prices as the main basket (reports/basket_item_prices.csv). A state needs
every chosen item, each recorded in at least 10 shops. Otherwise it gets no total, because leaving
an item out would make it look cheap.
"""

import pandas as pd


def usable_prices(item_prices: pd.DataFrame) -> pd.DataFrame:
    """One row per item, one column per state. Prices from too few shops are left empty."""
    enough = item_prices.price.where(item_prices.enough_shops)
    return item_prices.assign(price=enough).pivot(index="item_code", columns="state", values="price")


def totals(prices: pd.DataFrame, quantities: dict[int, int]) -> pd.DataFrame:
    """The basket total in every state, cheapest first. States missing an item come last."""
    chosen = prices.loc[list(quantities)]
    cost = chosen.mul(pd.Series(quantities), axis=0)
    table = pd.DataFrame({
        "total": cost.sum(skipna=False),  # one missing item means no total
        "missing": [chosen.index[chosen[state].isna()].tolist() for state in chosen],
    })  # fmt: skip
    table["rank"] = table.total.rank(method="min").astype("Int64")
    return table.rename_axis("state").reset_index().sort_values(["total", "state"], ignore_index=True)


def differences(prices: pd.DataFrame, quantities: dict[int, int], mine: str, other: str) -> pd.DataFrame:
    """How much of the gap between two states comes from each item. The parts add up to the gap."""
    table = pd.DataFrame({"quantity": pd.Series(quantities)}).rename_axis("item_code")
    table["mine"], table["other"] = prices[mine], prices[other]
    table["difference"] = table.quantity * (table.mine - table.other)
    return table.reset_index().sort_values("difference", ascending=False, ignore_index=True)
