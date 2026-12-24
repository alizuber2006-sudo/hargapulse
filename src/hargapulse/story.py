"""The main findings, written as sentences from the saved results.

The dashboard, README, EXPLAIN.md and one-page report all take their wording from here, so they
always agree. Every number AND every claim is checked against reports/. If next month's data
stops supporting a claim, the sentence changes with it.
"""

import json
from pathlib import Path

import pandas as pd

from hargapulse.config import REFERENCE, REPORTS
from hargapulse.dates import period_text

SHOP_TYPES = {
    "Hypermarket": "Hypermarket", "Pasar Raya / Supermarket": "Supermarket",
    "Pasar Mini": "Mini market", "Pasar Basah": "Wet market", "Kedai Runcit": "Small grocery shop",
}  # fmt: skip
BIG = "hypermarkets and supermarkets only"


def load_facts(folder: Path = REPORTS) -> dict:
    """Read the saved results the sentences need."""
    facts = {name: json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
             for name in ("cleaning_summary", "basket_summary", "trends_summary",
                          "festival_summary", "forecast_evaluation")}  # fmt: skip
    changes = pd.read_csv(folder / "price_changes_1_year.csv")
    english = pd.read_csv(REFERENCE / "english_names.csv")
    changes = changes.merge(english, "left", "item_code")
    facts["changes"] = changes.assign(name=changes.english.fillna(changes["item"].str.title()))
    facts["festival_changes"] = pd.read_csv(folder / "festival_changes.csv")
    facts["festival_years"] = pd.read_csv(folder / "festival_changes_by_year.csv")
    facts["states"] = pd.read_csv(folder / "basket_by_state.csv")
    return facts


def rm(value: float) -> str:
    return f"RM{value:.2f}"


def join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def how_sure(every: dict, big: dict, place: str) -> str:
    """How well first place holds up when the shops are re-picked at random."""
    parts = []
    for result in (every, big):
        chances = result[f"chance_of_being_{place}_percent"]
        named, often = result[place], max(chances, key=chances.get)
        # Someone else can come first more often than the state with the best single estimate
        also = f" ({often} in {chances[often]:.0f}%)" if often != named else ""
        parts.append((named, f"{chances.get(named, 0):.0f}%", also))
    (first, share, also), (second, big_share, big_also) = parts
    second = "" if second == first else f"{second} "
    return (f"When we re-picked the shops at random 1,000 times, {first} was the "
            f"{place.replace('_', ' ')} in {share} of tries with all shops{also}, and {second}in "
            f"{big_share} with big shops only{big_also}.")  # fmt: skip


def first_place(basket: dict, place: str) -> dict:
    """Which state is 'most_expensive' or 'cheapest', and does it depend on the shops compared?"""
    every, big = basket["state"], basket["state_big_shops_only"]
    words = place.replace("_", " ")
    costs = [rm(result[f"{place}_cost"]) for result in (every, big)]
    if every[place] == big[place]:
        title = f"{every[place]} has the {words} basket"
        body = text = (f"{every[place]} has the {words} basket both across all shops ({costs[0]}) and in "
                f"{BIG} ({costs[1]}).")  # fmt: skip
    else:
        title = f"The {words} state depends on the shops compared"
        answer = (f"{every[place]} across all shops ({costs[0]}), but {big[place]} in {BIG} "
                  f"({costs[1]}).")  # fmt: skip
        body, text = f"It is {answer}", f"{title}: {answer}"
    # 'body' is for use under the title, and 'text' stands on its own
    return {"title": title, "body": body, "text": text, "sure": how_sure(every, big, place)}


def shop_type(basket: dict) -> str:
    kind, state = basket["shop_type"], basket["state"]
    low, high = (SHOP_TYPES[kind[place]].lower() for place in ("cheapest", "most_expensive"))
    start = ("The kind of shop matters at least as much as the state."
             if kind["gap_rm"] >= state["gap_rm"] else
             "The kind of shop matters, but less than the state.")  # fmt: skip
    return (f"{start} The basket costs {rm(kind['cheapest_cost'])} in a typical {low} and "
            f"{rm(kind['most_expensive_cost'])} in a typical {high}.")  # fmt: skip


def year_change(trends: dict, changes: pd.DataFrame) -> str:
    year = trends["changes"]["1 year"]
    up, down = changes.iloc[0], changes.iloc[-1]  # the table is sorted from biggest rise to fall
    text = (f"{year['items_no_clear_change']} of {year['items_compared']} items showed no clear "
            f"change in a year.")  # fmt: skip
    if up.same_shop_change > 0:
        text += f" The biggest rise was {up['name'].lower()}, about {up.same_shop_change:.0f}%."
    if down.same_shop_change < 0:
        text += f" The biggest fall was {down['name'].lower()}, about {abs(down.same_shop_change):.0f}%."
    return text


def festivals(summary: dict, table: pd.DataFrame) -> str:
    text = f"{summary['stand_out']} of {summary['comparisons']} item and festival pairs stood out."
    clear = table[table.stands_out]
    if clear.empty:
        return text
    top = clear.loc[clear.average_change.abs().idxmax()]
    low, high = sorted([abs(top.lowest_year), abs(top.highest_year)])
    if top.lowest_year > 0 or top.highest_year < 0:
        way = "more" if top.lowest_year > 0 else "less"
        size = f"{low:.0f}% to {high:.0f}% {way}"
        when = f", in all {top.years} years we could measure"
    else:
        way = "more" if top.average_change > 0 else "less"
        size, when = f"{abs(top.average_change):.0f}% {way} on average", ""
    return (f"{text} The clearest case is {top['name'].lower()}, which cost {size} in the two weeks "
            f"before {top.festival} than in nearby normal weeks{when}.")  # fmt: skip


def not_measured(by_year: pd.DataFrame) -> list[str]:
    """Festivals where no item had normal weeks on both sides."""
    counted = by_year.groupby(["year", "festival"]).change.count()
    return [f"{festival} {year}" for (year, festival), items in counted.items() if items == 0]


def forecast(evaluation: dict) -> str:
    chosen, final = evaluation["chosen_in_backtest"], evaluation["final_test"]
    better = next(r for r in final["against_last_price"] if r["method"] == chosen)
    verdict = "The gain is clear." if better["clearly_better"] else "The gain is so small that it could be luck."
    return (f"Four weeks ahead, our model was wrong by {final['scores'][chosen]['error_percent']:.2f}% "
            f"on average. Just assuming the price stays the same was wrong by "
            f"{final['scores']['last price']['error_percent']:.2f}%. {verdict}")  # fmt: skip


def tell(facts: dict) -> dict:
    """Every finding, ready to print."""
    clean, basket = facts["cleaning_summary"], facts["basket_summary"]
    unranked = facts["states"][facts["states"].cost.isna()].state.tolist()
    return {
        "data_period": period_text(clean["first_day"], clean["last_day"]),
        "basket_period": period_text(basket["period"]["first_day"], basket["period"]["last_day"]),
        "most_expensive": first_place(basket, "most_expensive"),
        "cheapest": first_place(basket, "cheapest"),
        "shop_type": shop_type(basket),
        "year_change": year_change(facts["trends_summary"], facts["changes"]),
        "festivals": festivals(facts["festival_summary"], facts["festival_changes"]),
        "forecast": forecast(facts["forecast_evaluation"]),
        "unranked_states": unranked,
        "festivals_not_measured": not_measured(facts["festival_years"]),
    }
