"""The HargaPulse dashboard. Run it with:  streamlit run app.py

It only reads small ready-made files from reports/ and data/, so it opens fast and needs no
database. Every number shown was produced by the pipeline in src/hargapulse/.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))  # so the app works without installing the project

from hargapulse import charts  # noqa: E402

CREDIT = (
    "Data: PriceCatcher, by KPDN and the Department of Statistics Malaysia (DOSM), "
    "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Map: DOSM. "
    "This is an independent portfolio project, not an official one. It does not measure inflation: "
    "for that, use DOSM's Consumer Price Index."
)
SHOP_TYPES = {
    "Hypermarket": "Hypermarket", "Pasar Raya / Supermarket": "Supermarket",
    "Pasar Mini": "Mini market", "Pasar Basah": "Wet market", "Kedai Runcit": "Small grocery shop",
}  # fmt: skip


@st.cache_data
def report(name: str):
    """Read one saved result: a table (CSV) or a set of headline numbers (JSON)."""
    path = ROOT / "reports" / name
    if name.endswith(".json"):
        return json.loads(path.read_text(encoding="utf-8"))
    return pd.read_csv(path)


@st.cache_data
def reference(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / "reference" / f"{name}.csv")


@st.cache_data
def weekly_prices() -> pd.DataFrame:
    return pd.read_parquet(ROOT / "data" / "app" / "weekly_prices.parquet")


@st.cache_data
def state_borders() -> dict:
    return json.loads((ROOT / "data" / "app" / "states.geojson").read_text(encoding="utf-8"))


def show(figure) -> None:
    st.plotly_chart(figure, width="stretch", config=charts.CONFIG)


def show_table(table: pd.DataFrame, title: str = "See the numbers") -> None:
    with st.expander(title):
        st.dataframe(table, hide_index=True, width="stretch")


def named_changes(years: str) -> pd.DataFrame:
    """Price changes, with an English name where we have one."""
    table = report(f"price_changes_{years}.csv").merge(reference("english_names"), "left", "item_code")
    table["name"] = table.english.fillna(table["item"].str.title())
    return table


def overview() -> None:
    clean, basket = report("cleaning_summary.json"), report("basket_summary.json")
    trends, forecast = report("trends_summary.json"), report("forecast_summary.json")
    state, kind = basket["state"], basket["shop_type"]
    year = trends["changes"]["1 year"]
    scores = forecast["final_test"]["scores"]
    chosen = forecast["chosen_in_backtest"]

    st.title("HargaPulse")
    st.markdown(
        f"What do everyday groceries cost across Malaysia? This looks at "
        f"**{clean['rows_kept'] / 1e6:.0f} million** price records from {clean['shops']:,} shops, "
        f"collected by the government between January 2022 and November 2026."
    )
    one, two = st.columns(2)
    one.metric("Cheapest state for the basket", state["cheapest"], f"RM{state['cheapest_cost']:.2f}",
               delta_color="off", delta_arrow="off")  # fmt: skip
    two.metric("Dearest state for the basket", state["dearest"], f"RM{state['dearest_cost']:.2f}",
               delta_color="off", delta_arrow="off")  # fmt: skip

    st.subheader(f"The same 20 items cost RM{state['gap_rm']:.0f} more in {state['dearest']} than in {state['cheapest']}")
    show(charts.state_map(report("basket_by_state.csv"), state_borders()))
    second = report("basket_by_state.csv").iloc[1]
    st.caption(
        f"June to November 2026. Darker means dearer. Grey means not enough data. "
        f"{state['cheapest']} and {second.state} are too close to call: their likely ranges overlap."
    )

    st.subheader("What we found")
    small_shop, big_shop = SHOP_TYPES[kind["dearest"]], SHOP_TYPES[kind["cheapest"]]
    st.markdown(
        f"- **The kind of shop matters at least as much as the state.** The basket costs "
        f"RM{kind['cheapest_cost']:.2f} in a typical {big_shop.lower()} and "
        f"RM{kind['dearest_cost']:.2f} in a typical {small_shop.lower()}, "
        f"{kind['gap_percent']:.0f}% more.\n"
        f"- **Most prices barely moved in a year.** {year['items_no_clear_change']} of "
        f"{year['items_compared']} items showed no clear change, but "
        f"{year['rises'][0]['item'].lower().replace('tomato', 'tomatoes')} rose about "
        f"{year['rises'][0]['same_shop_change']:.0f}%.\n"
        f"- **Forecasting is hard.** Four weeks ahead, our model was wrong by "
        f"{scores[chosen]['error_percent']:.1f}% on average. Just assuming the price stays the "
        f"same was wrong by {scores['last price']['error_percent']:.1f}%, so the gain is small "
        f"and could be luck."
    )
    st.info("These are typical prices, not a judgement of any shop. Quality, brands and services differ.")


def compare_areas() -> None:
    st.title("Compare areas")
    basket = report("basket_summary.json")
    st.markdown(
        "The cost of the **same 20 items, in the same pack sizes, over the same six months** "
        "(June to November 2026)."
    )
    level = st.segmented_control("Compare by", ["State", "District", "Shop type"], default="State",
                                 required=True)  # fmt: skip

    if level == "State":
        big_only = st.toggle("Only hypermarkets and supermarkets", help="A fairer check, because "
                             "some states have more small shops than others.")  # fmt: skip
        table = report("basket_by_state_big_shops_only.csv" if big_only else "basket_by_state.csv")
        found, label = basket["state_big_shops_only" if big_only else "state"], "state"
        show(charts.state_map(table, state_borders()))
    elif level == "District":
        table, found, label = report("basket_by_district.csv"), basket["district"], "district"
        states = sorted(table.dropna(subset="cost").state.unique())
        chosen = st.selectbox("State", states, index=states.index("Selangor"))
        table = table[table.state == chosen]
    else:
        table, found, label = report("basket_by_shop_type.csv"), basket["shop_type"], "shop_type"
        table["shop_type"] = table.shop_type.map(SHOP_TYPES)

    ranked = table.dropna(subset="cost")
    if len(ranked) > 1:
        low, high = ranked.iloc[0], ranked.iloc[-1]
        st.subheader(f"{low[label]} is cheapest, {high[label]} is dearest: RM{high.cost - low.cost:.2f} apart")
        if low.high >= ranked.iloc[1].low:
            st.caption(f"But {low[label]} and {ranked.iloc[1][label]} are too close to call.")
    show(charts.cost_ranking(table, label))
    st.caption("Dot: basket cost. Line: the range it is likely to be in (95% bootstrap interval).")

    missing = table[table.cost.isna()]
    if len(missing):
        st.warning(
            f"**Not ranked, too little data:** {', '.join(missing[label])}. We need every one of the "
            f"20 items in at least {5 if label == 'district' else 10} shops. Leaving items out would "
            f"make an area look cheap when it is not."
        )
    columns = [label, "cost", "low", "high", "shops", "items_covered"]
    show_table(table[columns].round(2))

    st.subheader("What is in the basket?")
    if level == "State":
        items = report("basket_item_prices.csv")
        wide = items.pivot(index=["name", "pack"], columns="state", values="price").reset_index()
        pair = [found["cheapest"], found["dearest"]]
        wide["difference"] = wide[pair[1]] - wide[pair[0]]
        st.caption(f"Typical prices in RM, all shop types. {pair[0]} against {pair[1]}.")
        st.dataframe(wide[["name", "pack", *pair, "difference"]].sort_values("difference", ascending=False),
                     hide_index=True, width="stretch",
                     column_config={c: st.column_config.NumberColumn(format="%.2f")
                                    for c in [*pair, "difference"]})  # fmt: skip
    else:
        items = reference("tracked_items")
        st.dataframe(items.loc[items.in_basket == 1, ["name", "pack", "kind"]], hide_index=True,
                     width="stretch")  # fmt: skip
    st.caption("Rice is not included, because no single rice product was recorded in enough shops in every state.")


def item_trends() -> None:
    st.title("Item trends")
    items = reference("tracked_items")
    codes = dict(zip(items.name + ", " + items["pack"], items.item_code))
    first, second = st.columns(2)
    chosen_item = first.selectbox("Item", codes, index=list(codes.values()).index(114))
    code = codes[chosen_item]
    prices = weekly_prices()
    prices = prices[prices.item_code == code]
    areas = ["Malaysia", *sorted(set(prices.area) - {"Malaysia"})]
    area = second.selectbox("Area", areas)
    festivals = reference("festivals")
    festivals["date"] = pd.to_datetime(festivals.date)
    marked = st.selectbox("Mark a festival on the chart", ["None", *festivals.festival.unique()])

    rows = prices[prices.area == area].sort_values("week")
    latest = rows.iloc[-1]
    st.subheader(f"{chosen_item}: RM{latest.median_price:.2f} in the week of {latest.week:%d %B %Y}")
    show(charts.price_history(rows, festivals[festivals.festival == marked]))
    if marked != "None":
        st.caption(f"Grey lines mark {marked}.")
    show_table(rows[["week", "median_price", "low_price", "high_price", "shops"]].assign(
        week=rows.week.dt.date)[::-1])  # fmt: skip

    st.header("What changed most?")
    years = st.segmented_control("Compare September to November 2026 with the same months in",
                                 ["2025", "2022"], default="2025", required=True)  # fmt: skip
    key = {"2025": "1_year", "2022": "4_years"}[years]
    summary = report("trends_summary.json")["changes"][key.replace("_", " ")]
    table = named_changes(key)
    show(charts.changes(pd.concat([table.head(8), table.tail(8)])))
    st.caption(
        f"{summary['items_compared']} items compared. Each shop is compared only with itself, so a "
        f"change in which shops are recorded cannot cause these results. For "
        f"{summary['items_misled_by_shop_mix']} items, the simple comparison was at least 5 "
        f"percentage points off."
    )
    show_table(table[["name", "item", "unit", "price_before", "price_after", "same_shop_change",
                      "low", "high", "all_shops_change", "matched_shops"]].round(2),
               "See every item (official Malay names)")  # fmt: skip

    st.header("Festivals")
    festival = st.segmented_control("Festival", festivals.festival.unique(), required=True,
                                    default="Chinese New Year", label_visibility="collapsed")  # fmt: skip
    overall = report("festival_changes.csv")
    overall = overall[overall.festival == festival]
    clear = overall[overall.stands_out]
    by_year = report("festival_changes_by_year.csv")
    by_year = by_year[(by_year.festival == festival) & by_year.change.notna()]
    if len(clear):
        shown = by_year[by_year.name.isin(clear.name)] if len(clear) > 1 else by_year[by_year.item_code.isin(clear.item_code)]
        shown = shown.assign(order=shown.name.map(dict(zip(clear.name, clear.average_change))))
        show(charts.festival_years(shown.sort_values("order", ascending=False)))
    st.markdown(
        f"**{len(clear)} of {len(overall)} items** had prices in the two weeks up to {festival} that "
        f"clearly differed from nearby normal weeks. Each dot is one year."
    )
    st.caption(
        "These prices are associated with the festival, but we cannot say it caused them. Seasons, "
        "weather and supply change too, and the government set maximum festive prices for some "
        "items every year."
    )
    show_table(overall[["name", "average_change", "lowest_year", "highest_year", "years",
                        "chance_in_ordinary_weeks", "stands_out"]].round(3))  # fmt: skip

    st.header("Unusual prices")
    unusual = report("trends_summary.json")["unusual"]
    st.markdown(
        f"In the last 12 months, **{unusual['extreme_flagged']:,} of "
        f"{unusual['records_checked'] / 1e6:.1f} million** records were at least double or at most "
        f"half the item's usual price that month, and far outside its normal spread. We flag these "
        f"and keep them."
    )
    st.markdown(
        f"Another check found **{unusual['one_visit_spikes']:,}** one-visit spikes, where a price "
        f"jumped and then went straight back. In {unusual['looks_like_10_times']:,} of them the "
        f"price was about 10 times too high or too low, which looks like a slipped decimal point."
    )
    examples = report("unusual_spikes_examples.csv").head(20)
    show_table(examples[["date", "item", "state", "price_before", "price", "price_after"]],
               "See examples (shops are not named)")  # fmt: skip


def forecasts() -> None:
    st.title("Forecasts")
    summary = report("forecast_summary.json")
    chosen = summary["chosen_in_backtest"]
    final = summary["final_test"]
    ahead = report("forecast_next.csv")
    ahead["target_week"] = pd.to_datetime(ahead.target_week)
    week = pd.Timestamp(summary["next_forecast"]["for_week"])
    st.markdown(
        f"Typical prices in Malaysia **4 weeks ahead**, for {summary['items']} items. "
        f"The newest forecast is for the week of **{week:%d %B %Y}**, made using prices up to "
        f"29 November 2026."
    )
    codes = dict(zip(ahead.name + ", " + ahead["pack"], ahead.item_code))
    code = codes[st.selectbox("Item", codes)]
    row = ahead[ahead.item_code == code].iloc[0]
    one, two = st.columns(2)
    one.metric("Last known price", f"RM{row.last_price:.2f}")
    two.metric("Forecast", f"RM{row.forecast:.2f}", f"likely RM{row.low:.2f} to RM{row.high:.2f}",
               delta_color="off", delta_arrow="off")  # fmt: skip

    prices = weekly_prices()
    real = prices[(prices.item_code == code) & (prices.area == "Malaysia") & (prices.week >= "2026-01-01")]
    test = report("forecast_final_test.csv")
    test = test[test.item_code == code].assign(target_week=lambda t: pd.to_datetime(t.target_week))
    show(charts.forecast_history(real, test, chosen, row))
    st.caption(
        f"The likely range held {final['inside_80_percent_range']:.0f}% of the real prices in the "
        f"final test. It was built to hold 80%."
    )

    st.header("How good are they?")
    scores = final["scores"]
    better = next(r for r in final["against_last_price"] if r["method"] == chosen)
    show(charts.method_errors(scores, chosen))
    low, high = better["95_interval"]
    verdict = ("a clear improvement" if better["clearly_better"] else
               "too small to be sure it is not luck")  # fmt: skip
    st.markdown(
        f"Average error on {final['forecasts']} forecasts from June to November 2026, which were "
        f"kept aside until the end. Shorter is better.\n\n"
        f"**{chosen.capitalize()}** beat simply repeating the last price by "
        f"{better['points_better_than_last_price']:.2f} percentage points. The likely range is "
        f"{low:.2f} to {high:.2f}, so this is **{verdict}**."
    )
    items = report("forecast_final_scores.csv").pivot(index="name", columns="method",
                                                      values="error_percent")  # fmt: skip
    show_table(items.round(1).reset_index(), "See the error for each item (%)")
    st.warning("Please do not use these for money decisions. Sudden weather or supply changes cannot be forecast from past prices.")


st.set_page_config(page_title="HargaPulse", page_icon="🛒", layout="centered")
PAGES = [
    st.Page(overview, title="Overview", default=True),
    st.Page(compare_areas, title="Compare Areas", url_path="compare-areas"),
    st.Page(item_trends, title="Item Trends", url_path="item-trends"),
    st.Page(forecasts, title="Forecasts", url_path="forecasts"),
]
page = st.navigation(PAGES, position="hidden")
# Our own links, because Streamlit hides its menu behind a small arrow on phones
with st.container(horizontal=True):
    for link in PAGES:
        st.page_link(link)
page.run()
st.divider()
st.caption(CREDIT)
