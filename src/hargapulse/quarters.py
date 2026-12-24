"""Step 3b. What did the same basket cost in each state, quarter by quarter?

The items never change, and each shop is compared only with itself (see sql/quarter_changes.sql):

    price in a quarter = the state's typical price now x the typical change in the same shops

So the map ends at the same prices as the main comparison. A state is left empty in any quarter
where one of the items has fewer than 10 of the same shops.
"""

from datetime import date, timedelta

import pandas as pd

from hargapulse.config import (BASKET_FIRST_DAY, BASKET_LAST_DAY, MIN_SHOPS_STATE, REFERENCE,
                               REPORTS)  # fmt: skip
from hargapulse.database import connect, query, save_summary, save_table
from hargapulse.stats import to_sen


def last_quarter_day(last_day: str) -> str:
    """The end of the last complete quarter. A part-finished quarter is left out."""
    after = date.fromisoformat(last_day) + timedelta(days=1)
    return str(date(after.year, 3 * ((after.month - 1) // 3) + 1, 1) - timedelta(days=1))


def quarter_name(day) -> str:
    day = pd.Timestamp(day)
    return f"{day.year} Q{day.quarter}"


def quarter_costs(changes: pd.DataFrame, prices_now: pd.DataFrame, items: int,
                  min_shops: int = MIN_SHOPS_STATE) -> pd.DataFrame:  # fmt: skip
    """One row per state and quarter. The cost is empty if any item has too few shops."""
    rows = changes.merge(prices_now[["state", "item_code", "price", "enough_shops"]], on=["state", "item_code"])
    covered = rows[(rows.same_shops >= min_shops) & rows.enough_shops]
    covered = covered.assign(cost=covered.price * covered.ratio)
    table = covered.groupby(["state", "quarter"]).agg(
        cost=("cost", "sum"), items_covered=("item_code", "nunique"), fewest_same_shops=("same_shops", "min"))
    every = pd.MultiIndex.from_product([sorted(prices_now.state.unique()), sorted(changes.quarter.unique())],
                                       names=["state", "quarter"])  # fmt: skip
    table = table.reindex(every)
    table["items_covered"] = table.items_covered.fillna(0).astype(int)
    table["fewest_same_shops"] = table.fewest_same_shops.where(table.items_covered == items).astype("Int64")
    table["cost"] = table.cost.where(table.items_covered == items)  # one missing item means no total
    return table.reset_index()


def main() -> None:
    with connect() as con:
        changes = query(con, "quarter_changes", first_day=BASKET_FIRST_DAY, last_day=BASKET_LAST_DAY,
                        last_quarter_day=last_quarter_day(BASKET_LAST_DAY))  # fmt: skip
    tracked = pd.read_csv(REFERENCE / "tracked_items.csv")
    table = quarter_costs(changes, pd.read_csv(REPORTS / "basket_item_prices.csv"), int(tracked.in_basket.sum()))
    table["quarter"] = pd.to_datetime(table.quarter).dt.strftime("%Y-%m-%d")
    table.insert(2, "quarter_name", table.quarter.map(quarter_name))
    save_table(table.round(4), "basket_by_quarter")

    wide = table.pivot(index="state", columns="quarter_name", values="cost")
    last = wide.columns[-1]
    # The same quarter in the first year, so a season cannot look like a trend
    first = next(name for name in wide.columns if name[-2:] == last[-2:])
    both = wide[[first, last]].dropna()
    rise = (100 * (both[last] / both[first] - 1)).sort_values(ascending=False)
    save_summary({
        "map_starts": wide.columns[0], "quarters": wide.shape[1],
        "compared": [first, last],
        "states_in_both": len(both),
        "cost_first": to_sen(both[first]).to_dict(), "cost_last": to_sen(both[last]).to_dict(),
        "change_percent": rise.round(1).to_dict(),
        "typical_change_percent": round(rise.median(), 1),
        "grey_states_per_quarter": wide.isna().sum().to_dict(),
    }, "quarters_summary")  # fmt: skip


if __name__ == "__main__":
    main()
