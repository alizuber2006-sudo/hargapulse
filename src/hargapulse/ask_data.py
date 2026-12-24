"""The small tables that "Ask HargaPulse" may read, and nothing else.

They are copies of the saved results in reports/, held in memory with clear names. Column endings
carry the unit, so the app can write RM and % itself: _rm is ringgit, _percent is percent. Prices are
kept exact here and only rounded on the screen, so a gap is the same as on every other page.
"""

import json
from datetime import date

import duckdb
import pandas as pd

from hargapulse.config import APP_DATA, REFERENCE, REPORTS
from hargapulse.dates import week_has_passed
from hargapulse.story import SHOP_TYPES

# What the AI is told about each table. Nothing outside this list can be read.
TABLES = {
    "state_basket": "Cost of the same 20-item basket in each state, for the main period (the last 6 months). "
                    "shop_group is 'all shops' or 'big shops only' (hypermarkets and supermarkets); ALWAYS filter on it, "
                    "using 'all shops' unless asked. low_rm and high_rm are the likely range. cost_rm is NULL when a "
                    "state has too little data. chance_*_percent: how often the state came first when shops were re-picked.",
    "district_basket": "The same basket cost for each district. cost_rm is NULL when there is too little data.",
    "shop_type_basket": "The same basket cost for each kind of shop.",
    "item_prices": "Typical price of each of the 20 basket items in each state, for the main period, for one 'pack'. "
                   "price_rm is NULL when too few shops were recorded.",
    "weekly_prices": "Typical price of 32 items in each week (week = its Monday), for each area. area is a state, or "
                     "'Malaysia' for the whole country; ALWAYS filter on area. low_rm to high_rm holds the middle half of shops.",
    "state_quarters": "Cost of the same 20-item basket in each state for each quarter since 2022, using the same shops. "
                      "quarter_name looks like '2024 Q3'. cost_rm is NULL when there is too little data.",
    "price_changes": "How much 200+ items changed in price. period is '1 year' or '4 years'; ALWAYS filter on it. "
                     "change_percent compares each shop with itself. clear_change is false when it could be luck. "
                     "item is English where known; item_malay is the official Malay name; category is in Malay.",
    "festival_changes": "How much prices in the two weeks before a festival differ from nearby normal weeks, on average over "
                        "the years. stands_out is true only when it is unlikely to be luck.",
    "festival_years": "The same festival difference for each single year.",
    "forecasts": "Forecast typical price in Malaysia for one future week (week = its Monday), for 10 items only. "
                 "Empty when there is no current forecast.",
    "forecast_errors": "Average error of each forecasting method in the final test. 'boosting' is the method we use, and "
                       "'last price' just assumes nothing changes.",
    "rain_tomatoes": "Study of heavy highland rain and tomato prices: the extra price change 1 to 8 weeks after heavy rain. "
                     "rain_record is ERA5 (main) or MERRA-2 (check). linked is true only if it passed our test.",
    "data_facts": "One row about the data itself: dates covered, and how many price records, shops and items.",
}  # fmt: skip


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(REPORTS / f"{name}.csv")


def load_tables(today: date) -> dict[str, pd.DataFrame]:
    basket = json.loads((REPORTS / "basket_summary.json").read_text(encoding="utf-8"))
    clean = json.loads((REPORTS / "cleaning_summary.json").read_text(encoding="utf-8"))
    evaluation = json.loads((REPORTS / "forecast_evaluation.json").read_text(encoding="utf-8"))
    tracked = pd.read_csv(REFERENCE / "tracked_items.csv")
    english = pd.read_csv(REFERENCE / "english_names.csv").set_index("item_code").english
    money = {"cost": "cost_rm", "low": "low_rm", "high": "high_rm"}
    tables = {}

    groups = []
    for group, key in [("all shops", "state"), ("big shops only", "state_big_shops_only")]:
        rows = _read(f"basket_by_{key}").rename(columns=money).assign(shop_group=group)
        for place in ("cheapest", "most_expensive"):
            chances = rows.state.map(basket[key][f"chance_of_being_{place}_percent"]).fillna(0.0)
            rows[f"chance_{place}_percent"] = chances.where(rows.cost_rm.notna())
        groups.append(rows)
    tables["state_basket"] = pd.concat(groups)[
        ["state", "shop_group", "cost_rm", "low_rm", "high_rm", "shops", "chance_cheapest_percent",
         "chance_most_expensive_percent"]]  # fmt: skip
    tables["district_basket"] = _read("basket_by_district").rename(columns=money)[
        ["state", "district", "cost_rm", "low_rm", "high_rm", "shops"]]  # fmt: skip
    kinds = _read("basket_by_shop_type").rename(columns=money)
    tables["shop_type_basket"] = kinds.assign(shop_type=kinds.shop_type.map(SHOP_TYPES))[
        ["shop_type", "cost_rm", "low_rm", "high_rm", "shops"]]  # fmt: skip
    prices = _read("basket_item_prices").rename(columns={"name": "item"})
    tables["item_prices"] = prices.assign(price_rm=prices.price.where(prices.enough_shops))[
        ["state", "item", "pack", "kind", "price_rm", "shops"]]  # fmt: skip

    weekly = pd.read_parquet(APP_DATA / "weekly_prices.parquet").merge(tracked, on="item_code")
    weekly = weekly.rename(columns={"median_price": "price_rm", "low_price": "low_rm", "high_price": "high_rm", "name": "item"})
    tables["weekly_prices"] = weekly.assign(area=weekly.area.astype(str))[
        ["item", "pack", "area", "week", "price_rm", "low_rm", "high_rm", "shops"]]  # fmt: skip
    quarters = _read("basket_by_quarter").rename(columns=money)
    tables["state_quarters"] = quarters.assign(quarter=pd.to_datetime(quarters.quarter))[
        ["state", "quarter", "quarter_name", "cost_rm"]]  # fmt: skip

    changes = pd.concat([_read(f"price_changes_{period.replace(' ', '_')}").assign(period=period)
                         for period in ("1 year", "4 years")])  # fmt: skip
    names = changes.item_code.map(tracked.set_index("item_code").name).fillna(changes.item_code.map(english))
    tables["price_changes"] = pd.DataFrame({
        "item": names.fillna(changes["item"].str.title()), "item_malay": changes["item"], "unit": changes.unit,
        "category": changes.item_category, "period": changes.period, "price_before_rm": changes.price_before,
        "price_after_rm": changes.price_after, "change_percent": changes.same_shop_change,
        "low_percent": changes.low, "high_percent": changes.high,
        "clear_change": (changes.low > 0) | (changes.high < 0), "shops": changes.matched_shops,
    })  # fmt: skip
    festival = _read("festival_changes").rename(columns={
        "name": "item", "average_change": "average_change_percent", "lowest_year": "lowest_percent",
        "highest_year": "highest_percent"})  # fmt: skip
    tables["festival_changes"] = festival[["item", "festival", "average_change_percent", "lowest_percent",
                                           "highest_percent", "years", "stands_out"]]  # fmt: skip
    yearly = _read("festival_changes_by_year").dropna(subset="change")
    tables["festival_years"] = yearly.rename(columns={"name": "item", "change": "change_percent"})[
        ["item", "festival", "year", "change_percent"]]  # fmt: skip

    ahead = _read("forecast_next").rename(columns={"name": "item", "forecast": "forecast_rm", "low": "low_rm",
                                                   "high": "high_rm", "last_price": "last_price_rm"})  # fmt: skip
    ahead = ahead.assign(week=pd.to_datetime(ahead.target_week))
    if week_has_passed(ahead.week.iloc[0], today):
        ahead = ahead.iloc[:0]  # the same rule as the Forecasts page: never show an old forecast
    tables["forecasts"] = ahead[["item", "pack", "week", "forecast_rm", "low_rm", "high_rm", "last_price_rm"]]
    tables["forecast_errors"] = pd.DataFrame([
        {"method": method, "average_error_percent": score["error_percent"], "average_error_rm": score["mae_rm"]}
        for method, score in evaluation["final_test"]["scores"].items()])  # fmt: skip
    rain = _read("rain_tomato_lags")
    tables["rain_tomatoes"] = pd.DataFrame({
        "rain_record": rain.source, "weeks_after_rain": rain.lag,
        "extra_change_percent": rain.extra_change_percent, "luck_low_percent": rain.luck_low_percent,
        "luck_high_percent": rain.luck_high_percent,
        "chance_from_luck_percent": 100 * rain.chance_after_correction,
        "linked": rain.linked.eq(True),
    })  # fmt: skip
    tables["data_facts"] = pd.DataFrame([{
        "first_day": pd.Timestamp(clean["first_day"]), "last_day": pd.Timestamp(clean["last_day"]),
        "price_records": clean["rows_kept"], "shops": clean["shops"], "items": clean["items"],
        "main_period_first_day": pd.Timestamp(basket["period"]["first_day"]),
        "main_period_last_day": pd.Timestamp(basket["period"]["last_day"])}])  # fmt: skip
    return tables


def open_tables(today: date) -> duckdb.DuckDBPyConnection:
    """An in-memory database with only these tables, then every way out of it is switched off."""
    con = duckdb.connect(config={"autoinstall_known_extensions": "false", "autoload_known_extensions": "false",
                                 "allow_community_extensions": "false"})  # fmt: skip
    for name, table in load_tables(today).items():
        con.register("incoming", table)
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM incoming")
        con.unregister("incoming")
    for setting in ["python_enable_replacements = false",  # cannot read Python variables
                    "temp_directory = ''", "memory_limit = '256MB'", "threads = 2",
                    "enable_external_access = false",  # no files and no network
                    "lock_configuration = true"]:  # fmt: skip  # and none of this can be undone
        con.execute(f"SET {setting}")
    return con


def describe(con: duckdb.DuckDBPyConnection) -> str:
    """The tables, their columns and the exact names used in them, for the AI's instructions."""
    lines = []
    for name, about in TABLES.items():
        columns = con.execute("SELECT column_name, data_type FROM information_schema.columns "
                              "WHERE table_name = ? ORDER BY ordinal_position", [name]).fetchall()  # fmt: skip
        lines.append(f"{name}({', '.join(f'{column} {kind}' for column, kind in columns)})\n  {about}")
    for title, column, table in [("States", "state", "state_basket"), ("Kinds of shop", "shop_type", "shop_type_basket"),
                                 ("Items in weekly_prices", "item", "weekly_prices"),
                                 ("Items in item_prices (the basket)", "item", "item_prices"),
                                 ("Items in forecasts", "item", "forecasts"),
                                 ("Festivals", "festival", "festival_changes"),
                                 ("Categories in price_changes", "category", "price_changes")]:  # fmt: skip
        values = [row[0] for row in con.execute(f"SELECT DISTINCT {column} FROM {table} ORDER BY 1").fetchall()]
        lines.append(f"{title}: {'; '.join(values)}")
    return "\n".join(lines)
