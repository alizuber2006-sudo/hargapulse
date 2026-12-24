"""Step 5. Do prices differ around the big festivals, compared with nearby normal weeks?

For one item and one festival:
  - festival weeks: the two weeks leading up to the festival
  - normal weeks:   4 to 7 weeks before it and 4 to 7 weeks after it, skipping any week that
                    belongs to another festival
  - each shop is compared with ITSELF, then we take the typical (median) shop

Using normal weeks on both sides cancels out a steady rise or fall.

Prices wobble all the time, so we also repeat the sum for ordinary weeks with no festival. A
festival only stands out if its change is bigger than almost all of those. Even then we say
"associated with", because weather, supply and price controls change at the same time.
"""

from datetime import timedelta

import numpy as np
import pandas as pd

from hargapulse.config import REFERENCE, SEED
from hargapulse.database import connect, save_summary, save_table
from hargapulse.stats import median_down

FESTIVAL_WEEKS = [-1, 0]
NORMAL_BEFORE = [-7, -6, -5, -4]
NORMAL_AFTER = [4, 5, 6, 7]
MIN_SHOPS = 100
RANDOM_SETS = 5000


def festival_week(day: pd.Timestamp) -> pd.Timestamp:
    """The Monday of the week holding the last days of festival shopping.

    We look 3 days before the festival. For a festival on a Monday this gives the week that
    has just ended, not the week that is mostly after it.
    """
    day = pd.Timestamp(day).date() - timedelta(days=3)
    return pd.Timestamp(day - timedelta(days=day.weekday()))


def change_at(logs: np.ndarray, centre: int, busy: set[int]) -> tuple[float, int]:
    """Typical percent change at one week, and the number of shops behind it.

    logs has one row per week and one column per shop, holding log prices. busy holds the
    weeks that belong to any festival, which can never count as normal.
    """

    def typical(offsets, allowed=None):
        weeks = [centre + offset for offset in offsets]
        weeks = [w for w in weeks if 0 <= w < len(logs) and (allowed is None or w not in busy)]
        if not weeks:
            return np.full(logs.shape[1], np.nan)
        return median_down(logs[weeks])

    during = typical(FESTIVAL_WEEKS)
    normal = (typical(NORMAL_BEFORE, "normal") + typical(NORMAL_AFTER, "normal")) / 2
    difference = (during - normal)[~np.isnan(during - normal)]
    if len(difference) < MIN_SHOPS:
        return np.nan, len(difference)
    return 100 * (np.exp(np.median(difference)) - 1), len(difference)


def false_alarm_limit(p_values: pd.Series, rate: float = 0.05) -> pd.Series:
    """Benjamini-Hochberg: which results still stand out after testing many items at once?"""
    ordered = p_values.sort_values()
    limits = rate * np.arange(1, len(ordered) + 1) / len(ordered)
    passing = np.flatnonzero(ordered.to_numpy() <= limits)
    cutoff = ordered.iloc[passing[-1]] if len(passing) else -1
    return p_values <= cutoff


def main() -> None:
    festivals = pd.read_csv(REFERENCE / "festivals.csv", parse_dates=["date"])
    festivals["week"] = festivals.date.map(festival_week)
    tracked = pd.read_csv(REFERENCE / "tracked_items.csv")
    with connect() as con:
        shop_week = con.sql("SELECT * FROM shop_week").df()
    weeks = pd.date_range(shop_week.week.min(), shop_week.week.max(), freq="7D")
    # The file also lists festivals after our data ends (the forecasts need them). Skip those here.
    festivals["position"] = (festivals.week - weeks[0]).dt.days // 7
    festivals = festivals[festivals.position < len(weeks)]
    # A week counts as festive if it is in any festival window, or is the week just after
    busy = {p + offset for p in festivals.position for offset in (-1, 0, 1)}
    ordinary = [w for w in range(7, len(weeks) - 7) if w not in busy and w - 1 not in busy]

    rng = np.random.default_rng(SEED)
    yearly, overall = [], []
    for item in tracked.itertuples():
        rows = shop_week[shop_week.item_code == item.item_code]
        table = rows.pivot(index="week", columns="premise_code", values="price").reindex(weeks)
        logs = np.log(table.to_numpy())
        normal_changes = np.array([change_at(logs, week, busy)[0] for week in ordinary])
        normal_changes = normal_changes[~np.isnan(normal_changes)]
        for festival, dates in festivals.groupby("festival"):
            changes = []
            for row in dates.itertuples():
                change, shops = change_at(logs, row.position, busy)
                yearly.append({"item_code": item.item_code, "name": item.name,
                               "festival": festival, "year": row.date.year, "shops": shops,
                               "change": change})  # fmt: skip
                changes.append(change)
            changes = np.array(changes)[~np.isnan(changes)]
            if len(changes) < 4 or len(normal_changes) < 50:
                continue  # too few years to say anything
            # How often do the same number of random ordinary weeks differ at least this much?
            random_sets = rng.choice(normal_changes, size=(RANDOM_SETS, len(changes))).mean(axis=1)
            centre = normal_changes.mean()
            at_least = np.abs(random_sets - centre) >= abs(changes.mean() - centre)
            overall.append({
                "item_code": item.item_code, "name": item.name, "pack": item.pack,
                "festival": festival, "years": len(changes),
                "average_change": changes.mean(), "lowest_year": changes.min(),
                "highest_year": changes.max(), "years_up": int((changes > 0).sum()),
                "years_down": int((changes < 0).sum()),
                "ordinary_week_average": centre,
                "ordinary_week_spread": normal_changes.std(),
                "chance_in_ordinary_weeks": (at_least.sum() + 1) / (RANDOM_SETS + 1),
            })  # fmt: skip
    yearly, overall = pd.DataFrame(yearly), pd.DataFrame(overall)
    same_direction = overall[["years_up", "years_down"]].max(axis=1) >= overall.years - 1
    overall["stands_out"] = false_alarm_limit(overall.chance_in_ordinary_weeks) & same_direction
    overall = overall.sort_values(["festival", "average_change"], ascending=[True, False])
    save_table(yearly.round(3), "festival_changes_by_year")
    save_table(overall.round(4), "festival_changes")

    summary = {"items": int(overall.item_code.nunique()), "comparisons": len(overall),
               "stand_out": int(overall.stands_out.sum()),
               "ordinary_weeks_used": len(ordinary)}  # fmt: skip
    for festival, rows in overall.groupby("festival"):
        clear = rows[rows.stands_out]
        columns = ["name", "average_change", "lowest_year", "highest_year", "years_up", "years",
                   "chance_in_ordinary_weeks"]  # fmt: skip
        summary[festival] = {
            "median_item_change": round(rows.average_change.median(), 2),
            "items_that_stand_out": clear[columns].round(3).to_dict("records"),
        }
    save_summary(summary, "festival_summary")


if __name__ == "__main__":
    main()
