"""Step 3. Compare the cost of the same 20-item basket by state, district and shop type.

How an area's basket is worked out:
  1. take each shop's typical (median) price for each item over the period
  2. take the median of those shops in the area
  3. add up the 20 items

An area only gets a total when EVERY item was recorded in enough shops. Otherwise a missing
item would make it look cheap.

The 95% interval comes from a bootstrap: pick the area's shops again at random (with repeats)
1,000 times and see how much the total moves.
"""

import numpy as np
import pandas as pd

from hargapulse.config import (BASKET_FIRST_DAY, BASKET_LAST_DAY, BOOTSTRAPS, MIN_SHOPS_DISTRICT,
                               MIN_SHOPS_STATE, REFERENCE, REPORTS, SEED)  # fmt: skip
from hargapulse.database import connect, query, save_summary, save_table
from hargapulse.stats import median_down, to_sen

BIG_SHOPS = ["Hypermarket", "Pasar Raya / Supermarket"]


def bootstrap_totals(prices: np.ndarray, rng: np.random.Generator, times: int) -> np.ndarray:
    """Basket totals from re-picked shops. Rows are shops, columns are items."""
    shops = len(prices)
    picks = rng.integers(0, shops, size=(times, shops))
    return np.array([median_down(prices[pick]).sum() for pick in picks])


def compare(shop_prices: pd.DataFrame, by: list[str], min_shops: int, items: list[int],
            times: int = BOOTSTRAPS) -> tuple[pd.DataFrame, dict]:  # fmt: skip
    """Return one row per area, plus the bootstrap totals for areas with a full basket."""
    rng = np.random.default_rng(SEED)
    rows, draws = [], {}
    for area, group in shop_prices.groupby(by):
        table = group.pivot(index="premise_code", columns="item_code", values="price")
        table = table.reindex(columns=items)
        shops_per_item = table.notna().sum()
        covered = shops_per_item >= min_shops
        row = dict(zip(by, area)) | {
            "shops": len(table),
            "items_covered": int(covered.sum()),
            "fewest_shops_for_an_item": int(shops_per_item.min()),
        }
        if covered.all():
            values = table.to_numpy()
            totals = bootstrap_totals(values, rng, times)
            totals = totals[~np.isnan(totals)]
            draws[area] = totals
            row["cost"] = median_down(values).sum()
            row["low"], row["high"] = np.quantile(totals, [0.025, 0.975])
        rows.append(row)
    result = pd.DataFrame(rows)
    if "cost" not in result:
        result[["cost", "low", "high"]] = np.nan
    return result.sort_values(["cost", *by], na_position="last").reset_index(drop=True), draws


def gap(table: pd.DataFrame, draws: dict, by: list[str]) -> dict:
    """Cheapest against most expensive area, with a 95% interval for the difference in RM."""
    ranked = table.dropna(subset="cost")
    first, last = ranked.iloc[0], ranked.iloc[-1]
    cheap, costly = draws[tuple(first[by])], draws[tuple(last[by])]
    size = min(len(cheap), len(costly))
    low, high = np.quantile(costly[:size] - cheap[:size], [0.025, 0.975])
    return {
        "cheapest": ", ".join(first[by]), "cheapest_cost": to_sen(first.cost),
        "most_expensive": ", ".join(last[by]), "most_expensive_cost": to_sen(last.cost),
        "gap_rm": to_sen(last.cost - first.cost),
        "gap_rm_95_interval": [round(low, 2), round(high, 2)],
        "gap_percent": round(100 * (last.cost / first.cost - 1), 1),
        "areas_ranked": len(ranked), "areas_without_enough_data": len(table) - len(ranked),
    }  # fmt: skip


def how_often(draws: dict, place: str) -> dict:
    """How often each area came out 'cheapest' or 'most expensive' in the bootstrap, in percent."""
    size = min(map(len, draws.values()))
    totals = pd.DataFrame({", ".join(area): values[:size] for area, values in draws.items()})
    winners = totals.idxmin(axis=1) if place == "cheapest" else totals.idxmax(axis=1)
    share = winners.value_counts(normalize=True) * 100
    return share.round(1).to_dict()


def main() -> None:
    tracked = pd.read_csv(REFERENCE / "tracked_items.csv")
    items = tracked[tracked.in_basket == 1].item_code.tolist()
    period = {"first_day": BASKET_FIRST_DAY, "last_day": BASKET_LAST_DAY}
    with connect() as con:
        prices = query(con, "basket_shop_prices", skip_extreme=False, **period)
        calm = query(con, "basket_shop_prices", skip_extreme=True, **period)
        save_table(query(con, "basket_by_state", min_shops=MIN_SHOPS_STATE, **period).round(4),
                   "basket_by_state_sql")  # fmt: skip

    summary = {"period": period, "items": len(items), "shops": int(prices.premise_code.nunique()),
               "price_records": int(prices.visits.sum())}  # fmt: skip
    versions = {  # name: (prices to use, areas, fewest shops allowed)
        "state": (prices, ["state"], MIN_SHOPS_STATE),
        "district": (prices, ["state", "district"], MIN_SHOPS_DISTRICT),
        "shop_type": (prices, ["shop_type"], MIN_SHOPS_STATE),
        # A check: do states still differ when only one kind of shop is compared?
        "state_big_shops_only": (prices[prices.shop_type.isin(BIG_SHOPS)], ["state"],
                                 MIN_SHOPS_STATE),
    }  # fmt: skip
    for name, (rows, by, min_shops) in versions.items():
        table, draws = compare(rows, by, min_shops, items)
        save_table(table.round(4), f"basket_by_{name}")
        summary[name] = gap(table, draws, by)
        summary[name]["chance_of_being_cheapest_percent"] = how_often(draws, "cheapest")
        summary[name]["chance_of_being_most_expensive_percent"] = how_often(draws, "most expensive")

    # A check: does leaving out the flagged extreme prices change anything?
    all_costs = pd.read_csv(REPORTS / "basket_by_state.csv").set_index("state").cost
    calm_costs = calm.groupby(["state", "item_code"]).price.median().groupby("state").sum()
    summary["largest_state_change_without_extreme_prices_rm"] = round((calm_costs - all_costs).abs().max(), 2)

    # Which items make up the gap between two states?
    by_item = prices.groupby(["state", "item_code"]).price.agg(["median", "count"]).reset_index()
    by_item = by_item.rename(columns={"median": "price", "count": "shops"})
    by_item["enough_shops"] = by_item.shops >= MIN_SHOPS_STATE
    by_item = by_item.merge(tracked[["item_code", "name", "pack", "kind"]], on="item_code")
    save_table(by_item.sort_values(["item_code", "state"]).round(4), "basket_item_prices")

    # Do all states rank much the same with big shops only? 1 means the same order.
    both = [pd.read_csv(REPORTS / f"basket_by_{n}.csv").set_index("state").cost
            for n in ("state", "state_big_shops_only")]  # fmt: skip
    joined = pd.concat(both, axis=1).dropna()
    summary["rank_agreement_with_big_shops_only"] = round(
        joined.rank().corr().iloc[0, 1], 3
    )
    save_summary(summary, "basket_summary")


if __name__ == "__main__":
    main()
