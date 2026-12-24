"""The HargaPulse dashboard. Run it with:  streamlit run app.py

It only reads small ready-made files from reports/ and data/, so it opens fast. Every number shown
was produced by the pipeline in src/hargapulse/.
"""

import html
import json
import sys
from datetime import timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))  # so the app works without installing the project

from hargapulse import ask, charts, my_basket, story  # noqa: E402
from hargapulse.ask_data import open_tables  # noqa: E402
from hargapulse.dates import (day_text, malaysia_today, period_text, week_has_passed)  # noqa: E402
from hargapulse.stats import to_sen  # noqa: E402

CREDIT = (
    "Data: PriceCatcher, by KPDN and the Department of Statistics Malaysia (DOSM), "
    "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Map: DOSM. Rain: ERA5 (contains modified "
    "Copernicus Climate Change Service information) through [Open-Meteo](https://open-meteo.com/), and "
    "[NASA POWER](https://power.larc.nasa.gov/), both CC BY 4.0. "
    "This is an independent portfolio project, not an official one. It does not measure inflation: "
    "for that, use DOSM's Consumer Price Index."
)

QUESTIONS_PER_VISIT = 10
QUESTIONS_PER_DAY = 100  # all visitors together. Can be changed in Streamlit's secrets

# The look: a price tag with a pulse line, warm paper, pandan green and chilli orange.
# The colours and font are in .streamlit/config.toml, and the logo and font files in static/.
STYLE = """
<style>
.hp-brand { display: flex; align-items: center; gap: .6rem; line-height: 1.15 }
.hp-brand b { font: 700 1.45rem Bricolage, sans-serif; letter-spacing: -.01em }
.hp-brand span { color: #5d6663; font-size: .9rem }
[data-testid="stButton"] button p { white-space: normal; overflow: visible }
@media (max-width: 640px) { h1 { font-size: 2.1rem !important } }
.hp-gap { margin: .25rem 0 .5rem }
.hp-track { position: relative; height: 1.1rem; border-radius: .55rem; background: #ece7d8; margin: 2.5rem 0 .4rem }
.hp-likely { position: absolute; top: 0; bottom: 0; border-radius: .55rem; background: #93cdbf }
.hp-best { position: absolute; top: -.35rem; bottom: -.35rem; width: .3rem; margin-left: -.15rem;
           border-radius: .15rem; background: #008573 }
.hp-best i { position: absolute; bottom: 125%; left: 50%; transform: translateX(-50%); white-space: nowrap;
             font: 700 1.15rem Bricolage, sans-serif; color: #00705f }
.hp-ends { position: relative; height: 1.4rem; font-size: .9rem; color: #5d6663 }
.hp-ends span { position: absolute; transform: translateX(-50%); white-space: nowrap }
.hp-ends span:first-child { transform: none; left: 0 }
</style>"""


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


@st.cache_data
def findings() -> dict:
    """The main findings as sentences, worked out from reports/."""
    return story.tell(story.load_facts())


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


def gap_picture(gap: float, low: float, high: float) -> str:
    """A small ruler from RM0, showing the gap and the range it is likely to be in."""
    end = high * 1.18
    place = {name: f"{100 * value / end:.1f}%" for name, value in [("gap", gap), ("low", low), ("high", high)]}
    words = f"The gap is RM{gap:.2f}, and is likely to be between RM{low:.2f} and RM{high:.2f}."
    return f"""<div class="hp-gap" role="img" aria-label="{html.escape(words)}">
      <div class="hp-track">
        <div class="hp-likely" style="left:{place['low']};width:calc({place['high']} - {place['low']})"></div>
        <div class="hp-best" style="left:{place['gap']}"><i>RM{gap:.2f}</i></div>
      </div>
      <div class="hp-ends"><span>RM0</span><span style="left:{place['low']}">RM{low:.2f}</span>
        <span style="left:{place['high']}">RM{high:.2f}</span></div>
    </div>"""


def overview() -> None:
    clean, basket, told = report("cleaning_summary.json"), report("basket_summary.json"), findings()
    top, bottom, state = told["headline"], told["cheapest"], basket["state"]

    st.title(top["title"])
    st.html(gap_picture(state["gap_rm"], *state["gap_rm_95_interval"]))
    st.markdown(f"**{top['range']}** That is the shaded part.\n\n{top['sure']}")
    show(charts.state_map(report("basket_by_state.csv"), state_borders()))
    st.caption(f"Typical cost of the basket in each state, {told['basket_period']}, all shops. Darker means "
               f"more expensive. Grey means not enough data.")  # fmt: skip
    with st.container(horizontal=True):
        for page, words, icon in [("ask", "Ask a question" if secret("ANTHROPIC_API_KEY") else "Quick Questions", ":material/forum:"),
                                  ("price_map", "Watch prices over time", ":material/play_circle:"),
                                  ("my_basket_page", "Price my own basket", ":material/shopping_basket:")]:  # fmt: skip
            st.page_link(LINKS[page], label=words, icon=icon)

    st.subheader(bottom["title"])
    st.markdown(f"{bottom['body']} {bottom['sure']}\n\n{top['either_way']}")

    st.subheader("What else we found")
    st.markdown("\n".join(f"- {told[key]}" for key in ("shop_type", "over_time", "year_change", "rain", "forecast")))
    st.info("These are typical prices, not a judgement of any shop. Quality, brands and services differ.")
    st.caption(f"Based on {clean['rows_kept'] / 1e6:.0f} million price records from {clean['shops']:,} shops, collected "
               f"by the government between {told['data_period'].replace(' to ', ' and ')}.")  # fmt: skip


# ---------- Ask HargaPulse ----------

@st.cache_resource
def question_tables(today):
    """Opened once a day, so an old forecast drops out by itself."""
    return open_tables(today)


@st.cache_resource
def asked_today() -> dict:
    """How many questions all visitors asked on each day. Kept only in memory."""
    return {}


def secret(name: str, otherwise=None):
    try:
        return st.secrets.get(name, otherwise)
    except FileNotFoundError:  # there is no secrets file
        return otherwise


@st.cache_resource
def claude(_key: str):
    import anthropic  # slow to load, so only when somebody asks

    return anthropic.Anthropic(api_key=_key, timeout=45, max_retries=1)


def ask_the_ai(question: str, key: str) -> ask.Reply:
    """Ask Claude, and turn its errors into a plain message."""
    import anthropic

    try:
        return ask.reply(claude(key), question_tables(malaysia_today()), question)
    except anthropic.APIError:  # wrong key, no credit, too busy or no connection
        return ask.Reply("error", "The AI is not available right now. The saved questions still work.")


def show_reply(question: str, reply: ask.Reply) -> None:
    st.text(question)  # plain text, so nothing in a question can act as formatting
    if reply.kind != "answer":
        st.warning(reply.text)
        if reply.sql:
            st.code(reply.sql, language="sql", wrap_lines=True)
        return
    st.success(reply.text)
    if reply.chart:
        kind, x, y = reply.chart
        show(charts.simple_chart(reply.table, kind, x, y, ask.label(y)))
    table = reply.table.copy()
    formats = {}
    for column in table:
        if column.endswith("_rm"):
            table[column] = to_sen(table[column].astype(float))
            formats[column] = st.column_config.NumberColumn(ask.label(column), format="%.2f")
        elif column.endswith("_percent"):
            formats[column] = st.column_config.NumberColumn(ask.label(column), format="%.1f")
        elif pd.api.types.is_datetime64_any_dtype(table[column]):
            formats[column] = st.column_config.DateColumn(ask.label(column), format="D MMM YYYY")
        else:
            formats[column] = st.column_config.Column(ask.label(column))
    with st.expander("See the numbers"):
        st.dataframe(table, hide_index=True, width="stretch", column_config=formats)
        if reply.cut_off:
            st.caption(f"Only the first {len(table)} rows are shown.")
    st.markdown("**The SQL query behind this answer**")
    st.code(reply.sql, language="sql", wrap_lines=True)
    st.caption("Every number comes from running this query on our saved results. Typical prices, not a quote.")


def ask_page() -> None:
    key = secret("ANTHROPIC_API_KEY")
    st.title("Ask HargaPulse" if key else "Quick Questions")
    if key:
        st.markdown("Ask about grocery prices in English or Malay. An AI writes a database query, and the "
                    "**numbers come only from the query's result**.")  # fmt: skip
        used, total = st.session_state.get("asked", 0), asked_today()
        today = str(malaysia_today())
        left = QUESTIONS_PER_VISIT - used
        full = total.get(today, 0) >= int(secret("ASK_DAILY_LIMIT", QUESTIONS_PER_DAY))
        with st.form("ask", border=False):
            question = st.text_input("Your question", max_chars=ask.MAX_QUESTION,
                                     placeholder="Berapa harga telur di Sabah?")  # fmt: skip
            sent = st.form_submit_button("Ask", type="primary", disabled=left <= 0 or full)
        if left <= 0:
            st.info("You have used all your questions for this visit. The saved questions below still work.")
        elif full:
            st.info("Today's questions are used up. Please come back tomorrow, or try a saved question.")
        elif sent and question.strip():
            st.session_state.asked = used + 1  # counted before asking, because every try costs money
            total[today] = total.get(today, 0) + 1
            with st.spinner("Writing a query..."):
                st.session_state.reply = (question, ask_the_ai(question, key))
            left -= 1
        st.caption(f"{left} of {QUESTIONS_PER_VISIT} questions left in this visit. Your question is sent to Anthropic, "
                   f"the company behind the AI, so please leave out personal details.")  # fmt: skip
    else:
        st.markdown("Pick a question. Each one runs a real database query on our results.")
    if key:
        st.markdown("**Saved questions** (no AI needed)")
    examples = ask.load_examples()
    for start in range(0, len(examples), 2):
        for column, example in zip(st.columns(2), examples[start:start + 2]):
            if column.button(example["question"], width="stretch"):
                st.session_state.reply = (example["question"],
                                          ask.example_reply(question_tables(malaysia_today()), example))  # fmt: skip
    if "reply" in st.session_state:
        st.divider()
        show_reply(*st.session_state.reply)

    if not key:
        return  # the rest is about the AI, which is not used here
    with st.expander("How this stays safe, and how good it is"):
        result = report("ask_evaluation.json")
        rules = result["safety_rules"]
        if result["score"] == "measured":
            score = f"It got **{result['correct']} of {result['questions']}** test questions right ({result['model']}, {result['date']})."
        else:
            score = f"**AI score: not measured.** {result['questions']} test questions are ready, but no AI key has been used yet."
        st.markdown(
            f"- {score}\n"
            f"- Our code, not the AI, checks every query. It may only read our small result tables. It cannot "
            f"change them, open files or reach the internet.\n"
            f"- We tried {rules['attack_queries']} rule-breaking queries, and {rules['refused']} were refused.\n"
            f"- The AI never sees the result. If it writes a number itself, we throw its sentence away.\n"
            f"- The AI can still misunderstand a question, so check that the query asks what you meant."
        )


# ---------- Price map ----------

@st.cache_data
def animated_map():
    return charts.map_through_time(report("basket_by_quarter.csv"), state_borders())


def price_map() -> None:
    st.title("Prices through time")
    summary = report("quarters_summary.json")
    st.markdown(f"The same {report('basket_summary.json')['items']} items in every state, quarter by quarter. "
                f"Press play, or drag the slider.")  # fmt: skip
    show(animated_map())
    st.caption(
        "Darker means more expensive, on one scale for all quarters. Grey means too little data. Shops join and "
        "leave the data, so each shop is compared only with itself, and only shops still recorded today are used."
    )
    st.subheader("Compare two states")
    table = report("basket_by_quarter.csv")
    states = sorted(table.dropna(subset="cost").state.unique())
    basket = report("basket_summary.json")["state"]
    chosen = st.multiselect("States", states, default=[basket["most_expensive"], basket["cheapest"]],
                            max_selections=2, label_visibility="collapsed")  # fmt: skip
    show(charts.quarter_lines(table, chosen))
    st.caption("Grey lines are the other states. A gap in a line means too little data in that quarter.")
    st.markdown(f"{findings()['over_time']} Both are the same season, so this is a fair comparison.")
    wide = table.pivot(index="quarter_name", columns="state", values="cost").iloc[::-1]
    show_table(to_sen(wide).reset_index().rename(columns={"quarter_name": "quarter"}))
    st.caption(f"The map starts in {summary['map_starts']}. W.P. Labuan never had enough shops."
               if table[table.state == "W.P. Labuan"].cost.isna().all() else f"The map starts in {summary['map_starts']}.")  # fmt: skip


def compare_areas() -> None:
    st.title("Compare areas")
    basket = report("basket_summary.json")
    st.markdown(
        f"The cost of the **same {basket['items']} items, in the same pack sizes, over the same six "
        f"months** ({findings()['basket_period']})."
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
        table["shop_type"] = table.shop_type.map(story.SHOP_TYPES)

    ranked = table.dropna(subset="cost")
    if len(ranked) > 1:
        low, high = ranked.iloc[0], ranked.iloc[-1]
        st.subheader(f"From {low[label]} to {high[label]}: RM{to_sen(high.cost - low.cost):.2f} apart")
        notes = []
        if level == "State":
            chance = found["chance_of_being_most_expensive_percent"].get(high.state, 0)
            notes.append(f"{high.state} is {story.how_certain(chance)} the most expensive.")
        elif ranked.iloc[-2].high >= high.low:
            notes.append(f"{high[label]} and {ranked.iloc[-2][label]} are too close to call.")
        if len(ranked) > 2 and low.high >= ranked.iloc[1].low:
            notes.append(f"{low[label]} and {ranked.iloc[1][label]} are too close to call.")
        st.caption(" ".join(notes))
    show(charts.cost_ranking(table, label))
    st.caption("Dot: basket cost. Line: the range it is likely to be in (95% bootstrap interval).")

    missing = table[table.cost.isna()]
    if len(missing):
        st.warning(
            f"**Not ranked, too little data:** {', '.join(missing[label])}. We need every one of the "
            f"{basket['items']} items in at least {5 if label == 'district' else 10} shops. Leaving items out would "
            f"make an area look cheap when it is not."
        )
    columns = [label, "cost", "low", "high", "shops", "items_covered"]
    show_table(table[columns].assign(**{c: to_sen(table[c]) for c in ("cost", "low", "high")}))

    st.subheader("What is in the basket?")
    if level == "State":
        items = report("basket_item_prices.csv")
        wide = items.pivot(index=["name", "pack"], columns="state", values="price").reset_index()
        pair = [found["cheapest"], found["most_expensive"]]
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
    st.subheader(f"{chosen_item}: RM{latest.median_price:.2f} in the week of {day_text(latest.week)}")
    past = festivals[festivals.date <= latest.week + timedelta(days=6)]
    show(charts.price_history(rows, past[past.festival == marked]))
    if marked != "None":
        st.caption(f"Grey lines mark {marked}.")
    show_table(rows[["week", "median_price", "low_price", "high_price", "shops"]].assign(
        week=rows.week.dt.date)[::-1])  # fmt: skip


def my_basket_page() -> None:
    st.title("My Basket")
    st.markdown("Pick what you buy, and compare the typical cost in each state.")
    saved = report("basket_item_prices.csv")
    prices = my_basket.usable_prices(saved)
    items = saved.drop_duplicates("item_code").set_index("item_code")
    names = items.name.to_dict()
    states = sorted(prices.columns)

    mine = st.selectbox("Your state", states, index=states.index("Selangor"))
    labels = dict(zip(items.name + ", " + items["pack"], items.index))
    start = [label for label, code in labels.items() if code in (1, 1110, 114, 1558, 1601)]
    chosen = st.multiselect("Items", labels, default=start)
    if not chosen:
        st.info("Choose at least one item to see a total.")
        return
    st.markdown("**How many of each?**")
    quantities = {}
    for number, label in enumerate(chosen):
        if number % 2 == 0:
            columns = st.columns(2)  # a new pair each time keeps the order right on phones
        quantities[labels[label]] = columns[number % 2].number_input(
            label, min_value=1, max_value=99, value=1, key=f"quantity_{labels[label]}")  # fmt: skip

    table = my_basket.totals(prices, quantities)
    ranked = table.dropna(subset="total")
    row = table[table.state == mine].iloc[0]
    if pd.isna(row.total):
        st.warning(
            f"**No total for {mine}.** Too few shops there recorded: "
            f"{story.join([names[code] for code in row.missing])}. Leaving items out would make "
            f"{mine} look cheap when it is not."
        )
    else:
        st.metric(f"Typical total in {mine}", f"RM{to_sen(row.total):.2f}",
                  f"Number {row['rank']} of {len(ranked)} states, cheapest first",
                  delta_color="off", delta_arrow="off")  # fmt: skip
    st.caption(
        f"**Typical prices, not a quote.** They are the middle prices recorded in each state, "
        f"{findings()['basket_period']}, across all kinds of shop. Your shop may charge more or less, "
        f"so treat small gaps between states as a tie."
    )
    if ranked.empty:
        return

    st.subheader("All states compared")
    show(charts.basket_ranking(ranked, mine))
    left_out = table[table.total.isna() & (table.state != mine)]
    if len(left_out):
        st.caption("Not ranked, because an item you chose was recorded in too few shops: " + "; ".join(
            f"{state.state} ({', '.join(names[code] for code in state.missing)})"
            for state in left_out.itertuples()) + ".")  # fmt: skip

    others = ranked.state[ranked.state != mine].tolist()
    if pd.isna(row.total) or not others:
        return
    st.subheader("What makes the difference?")
    other = st.selectbox(f"Compare {mine} with", others)
    parts = my_basket.differences(prices, quantities, mine, other)
    parts.insert(1, "name", parts.item_code.map(names))
    gap = parts.difference.sum()
    if abs(gap) < 0.005:
        st.markdown(f"Your basket costs the same in {mine} and {other}.")
    else:
        st.markdown(f"Your basket typically costs **RM{to_sen(abs(gap)):.2f} {'more' if gap > 0 else 'less'}** "
                    f"in {mine} than in {other}.")  # fmt: skip
    if (parts.difference.abs() >= 0.005).any():
        show(charts.basket_differences(parts, mine, other))
        st.caption(f"Orange: costs more in {mine}. Green: costs less in {mine}. The parts add up to the gap.")
    show_table(parts.drop(columns="item_code").round(2).rename(columns={
        "name": "item", "mine": f"price in {mine}", "other": f"price in {other}"}))  # fmt: skip


def biggest_changes() -> None:
    summaries = report("trends_summary.json")["changes"]
    newest = summaries["1 year"]["after"]
    ago = st.segmented_control(f"Compare {period_text(*newest)} with the same months",
                               ["1 year earlier", "4 years earlier"], default="1 year earlier",
                               required=True)  # fmt: skip
    key = ago.removesuffix(" earlier")
    summary, table = summaries[key], named_changes(key.replace(" ", "_"))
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


def festival_prices() -> None:
    names = reference("festivals").festival.unique()
    festival = st.segmented_control("Festival", names, required=True,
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
        "items before every festival from 2022 to 2026."
    )
    show_table(overall[["name", "average_change", "lowest_year", "highest_year", "years",
                        "chance_in_ordinary_weeks", "stands_out"]].round(3))  # fmt: skip


def unusual_prices() -> None:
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


def rain_and_tomatoes() -> None:
    summary, table = report("rain_summary.json"), report("rain_tomato_lags.csv")
    st.markdown("Does heavy rain in Cameron Highlands and Lojing come before a rise in tomato prices?")
    st.markdown(f"**{findings()['rain']}**")
    show(charts.rain_effects(table))
    st.caption(
        f"Dot: how much more tomato prices changed after a week of heavy rain than after other weeks. Grey bar: what "
        f"luck alone gives, from {summary['pretend_runs']:,} tries using rain from the wrong years. A dot inside its bar "
        f"could easily be luck. We also correct for testing three time lags."
    )
    prices = weekly_prices()
    prices = prices[(prices.item_code == 114) & (prices.area == "Malaysia")]
    rain = report("rain_weekly.csv").assign(week=lambda t: pd.to_datetime(t.week))
    show(charts.rain_and_price(prices[prices.week <= rain.week.max()], rain))
    st.caption(
        f"Heavy means wetter than 90% of weeks at the same time of year, 1991 to 2020. The study uses "
        f"{summary['heavy_weeks']} heavy weeks out of {summary['weeks']}, and allows for the season and festivals."
    )
    st.markdown(
        "The time lags and rules were [written down and saved](https://github.com/alizuber2006-sudo/hargapulse/blob/main/docs/rain_plan.md) "
        "before we looked at the results. Even a clear link would only mean rain is *associated with* prices. The "
        "rain is an estimate for an area about 25 km wide, so it can miss a storm over one farm."
    )
    show_table(table[["source", "lag", "extra_change_percent", "luck_low_percent", "luck_high_percent",
                      "chance_from_luck", "chance_after_correction"]].round(3))  # fmt: skip


def insights() -> None:
    st.title("Insights")
    changes, festival, rain, unusual = st.tabs(["Changes", "Festivals", "Rain", "Unusual"])
    with changes:
        biggest_changes()
    with festival:
        festival_prices()
    with rain:
        rain_and_tomatoes()
    with unusual:
        unusual_prices()


def forecasts() -> None:
    st.title("Forecasts")
    summary = report("forecast_evaluation.json")
    chosen = summary["chosen_in_backtest"]
    final = summary["final_test"]
    ahead = report("forecast_next.csv")
    ahead["target_week"] = pd.to_datetime(ahead.target_week)
    week, known = ahead.target_week.iloc[0], pd.Timestamp(ahead.week.iloc[0])
    passed = week_has_passed(week, malaysia_today())
    st.markdown(f"Typical prices in Malaysia **4 weeks ahead**, for {summary['items']} items.")
    if passed:
        st.warning(
            f"**There is no current forecast.** The last one was for the week of {day_text(week)}, "
            f"which has passed. A new one will appear when the next month of prices is added."
        )
    else:
        st.markdown(f"The newest forecast is for the week of **{day_text(week)}**, made using prices "
                    f"up to {day_text(known + timedelta(days=6))}.")  # fmt: skip
    codes = dict(zip(ahead.name + ", " + ahead["pack"], ahead.item_code))
    code = codes[st.selectbox("Item", codes)]
    row = ahead[ahead.item_code == code].iloc[0]
    one, two = st.columns(2)
    one.metric(f"Typical price, week of {day_text(known)}", f"RM{row.last_price:.2f}")
    if not passed:
        two.metric(f"Forecast, week of {day_text(week)}", f"RM{row.forecast:.2f}",
                   f"likely RM{row.low:.2f} to RM{row.high:.2f}", delta_color="off",
                   delta_arrow="off")  # fmt: skip

    tested = period_text(*final["target_weeks"])
    prices = weekly_prices()
    real = prices[(prices.item_code == code) & (prices.area == "Malaysia") & (prices.week >= "2026-01-01")]
    test = report("forecast_final_test.csv")
    test = test[test.item_code == code].assign(target_week=lambda t: pd.to_datetime(t.target_week))
    show(charts.forecast_history(real, test, chosen, None if passed else row))
    st.caption(
        f"The orange line shows forecasts from the final test, {tested}, each made 4 weeks before. "
        f"The likely range held {final['inside_80_percent_range']:.0f}% of the real prices in that "
        f"test. It was built to hold 80%."
    )

    st.header("How good are they?")
    scores = final["scores"]
    better = next(r for r in final["against_last_price"] if r["method"] == chosen)
    show(charts.method_errors(scores, chosen))
    low, high = better["95_interval"]
    verdict = ("a clear improvement" if better["clearly_better"] else
               "too small to be sure it is not luck")  # fmt: skip
    st.markdown(
        f"Average error on {final['forecasts']} forecasts, {tested}. These weeks were kept aside until "
        f"the end and tested once, so this result stays the same when new prices are added. "
        f"Shorter is better.\n\n"
        f"**{chosen.capitalize()}** beat simply repeating the last price by "
        f"{better['points_better_than_last_price']:.2f} percentage points. The likely range is "
        f"{low:.2f} to {high:.2f}, so this is **{verdict}**."
    )
    items = report("forecast_final_scores.csv").pivot(index="name", columns="method",
                                                      values="error_percent")  # fmt: skip
    show_table(items.round(1).reset_index(), "See the error for each item (%)")
    st.warning("Please do not use these for money decisions. Sudden weather or supply changes cannot be forecast from past prices.")


st.set_page_config(page_title="HargaPulse", page_icon=str(ROOT / "static" / "favicon.png"), layout="centered")
# Without an AI key nobody can type a question, so the page is not called "Ask"
ASK_PAGE = ("Ask", "ask") if secret("ANTHROPIC_API_KEY") else ("Quick Questions", "quick-questions")
PAGES = [
    st.Page(overview, title="Overview", default=True),
    st.Page(ask_page, title=ASK_PAGE[0], url_path=ASK_PAGE[1]),
    st.Page(price_map, title="Price Map", url_path="price-map"),
    st.Page(compare_areas, title="Compare Areas", url_path="compare-areas"),
    st.Page(my_basket_page, title="My Basket", url_path="my-basket"),
    st.Page(item_trends, title="Item Trends", url_path="item-trends"),
    st.Page(insights, title="Insights", url_path="insights"),
    st.Page(forecasts, title="Forecasts", url_path="forecasts"),
]
LINKS = {"ask": PAGES[1], "price_map": PAGES[2], "my_basket_page": PAGES[4]}
page = st.navigation(PAGES, position="hidden")
st.html(STYLE)
st.html('<div class="hp-brand"><img src="app/static/logo.svg" width="46" height="46" alt=""><div><b>HargaPulse</b><br><span>Everyday grocery prices across Malaysia</span></div></div>')
# Our own links, because Streamlit hides its menu behind a small arrow on phones
with st.container(horizontal=True, gap="xxsmall"):
    for link in PAGES:
        st.page_link(link)
page.run()
st.divider()
st.caption(CREDIT)
