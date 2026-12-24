"""Step 4. Which items changed most in price, and which records look unusual?

The change is worked out from shops recorded in BOTH years, each compared with itself. That way
it cannot be caused by different shops being recorded. See sql/price_changes.sql.
"""

import numpy as np
import pandas as pd

from hargapulse.config import (BOOTSTRAPS, MIN_MATCHED_SHOPS, SEED, TREND_MONTHS,
                               TREND_YEARS)  # fmt: skip
from hargapulse.database import connect, query, save_summary, save_table

UNUSUAL_FROM = "2025-12-01"  # the last 12 months


def interval(ratios, rng: np.random.Generator) -> tuple[float, float]:
    """95% interval for the typical change, from re-picking the matched shops at random."""
    ratios = np.sort(ratios)  # a fixed order, so every run gives the same answer
    picks = rng.choice(ratios, size=(BOOTSTRAPS, len(ratios)))
    low, high = np.quantile(np.median(picks, axis=1), [0.025, 0.975])
    return 100 * (low - 1), 100 * (high - 1)


def main() -> None:
    rng = np.random.default_rng(SEED)
    summary = {"months_compared": "September to November", "changes": {}}
    with connect() as con:
        for label, (before, after) in TREND_YEARS.items():
            table = query(con, "price_changes", year_before=before, year_after=after,
                          first_month=TREND_MONTHS[0], last_month=TREND_MONTHS[1],
                          min_matched=MIN_MATCHED_SHOPS)  # fmt: skip
            bounds = [interval(ratios, rng) for ratios in table.pop("ratios")]
            table["low"], table["high"] = zip(*bounds)
            # A big difference means the simple comparison was misled by a change of shops
            table["mix_effect"] = table.all_shops_change - table.same_shop_change
            table["misled_by_shop_mix"] = table.mix_effect.abs() >= 5
            save_table(table.round(3), f"price_changes_{label.replace(' ', '_')}")
            columns = ["item", "unit", "price_before", "price_after", "same_shop_change", "low",
                       "high", "all_shops_change", "matched_shops"]  # fmt: skip
            summary["changes"][label] = {
                "years": [before, after],
                "items_compared": len(table),
                "items_up": int((table.low > 0).sum()),
                "items_down": int((table.high < 0).sum()),
                "items_no_clear_change": int(((table.low <= 0) & (table.high >= 0)).sum()),
                "median_item_change": round(table.same_shop_change.median(), 2),
                "items_misled_by_shop_mix": int(table.misled_by_shop_mix.sum()),
                "rises": table.head(10)[columns].round(2).to_dict("records"),
                "falls": table.tail(10)[::-1][columns].round(2).to_dict("records"),
            }

        spikes = query(con, "unusual_prices", first_day=UNUSUAL_FROM)
        extreme = query(con, "extreme_by_item", first_day=UNUSUAL_FROM)
    save_table(spikes.head(200).round(3), "unusual_spikes_examples")
    save_table(spikes.groupby(["item", "unit"]).size().sort_values(ascending=False)
               .rename("spikes").reset_index(), "unusual_spikes_by_item")  # fmt: skip
    save_table(extreme.round(4), "extreme_prices_by_item")
    summary["unusual"] = {
        "from": UNUSUAL_FROM,
        "records_checked": int(extreme.records.sum()),
        "extreme_flagged": int(extreme.flagged.sum()),
        "one_visit_spikes": len(spikes),
        "spikes_upwards": int((spikes.times_usual > 1).sum()),
        "looks_like_10_times": int(spikes.times_usual.between(9, 11).sum()
                                   + spikes.times_usual.between(1 / 11, 1 / 9).sum()),
    }  # fmt: skip
    save_summary(summary, "trends_summary")


if __name__ == "__main__":
    main()
