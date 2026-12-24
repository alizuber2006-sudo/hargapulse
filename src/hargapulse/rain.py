"""Does heavy rain in the highlands come before a rise in tomato prices?

Every choice here was written down in docs/rain_plan.md before the results were seen. Run it with:

    python -m hargapulse.rain

It is a one-off study of a fixed period, so the monthly update does not run it again. Testing every
month until something shows up would not be fair.
"""

from datetime import timedelta

import numpy as np
import pandas as pd
import requests

from hargapulse.config import REFERENCE, SEED
from hargapulse.database import connect, save_summary, save_table
from hargapulse.festivals import festival_week
from hargapulse.stats import median_down

TOMATO = 114
FIRST_WEEK, LAST_WEEK = "2022-01-03", "2026-11-23"  # fixed on purpose
LAGS = {"1 to 2 weeks": (1, 2), "3 to 5 weeks": (3, 5), "6 to 8 weeks": (6, 8)}
BEFORE = (-2, -1)  # the price before the rain week
HEAVY = 0.90
BASELINE = (1991, 2020)
PRETEND_YEARS = range(1991, 2022)
PRETEND_RUNS = 5000
MIN_SHOPS = 100
NOT_PENINSULAR = ("Sabah", "Sarawak", "W.P. Labuan")
SOURCES = {"era5_mm": "ERA5", "merra2_mm": "MERRA-2"}
RAIN_FILE = REFERENCE / "highland_rain.csv"
LATITUDE, LONGITUDE = 4.5, 101.5  # the ERA5 square holding Cameron Highlands and Lojing


# ---------- rain ----------

def download_rain() -> pd.DataFrame:
    """Weekly rain (mm, Monday to Sunday) from two free sources that need no account."""
    era5 = requests.get("https://archive-api.open-meteo.com/v1/archive", timeout=120, params={
        "latitude": LATITUDE, "longitude": LONGITUDE, "start_date": "1990-12-31",
        "end_date": "2026-11-29", "daily": "precipitation_sum", "models": "era5",
        "timezone": "Asia/Kuala_Lumpur"})  # fmt: skip
    era5.raise_for_status()
    days = era5.json()["daily"]
    era5 = pd.Series(days["precipitation_sum"], pd.to_datetime(days["time"]), dtype=float)
    nasa = requests.get("https://power.larc.nasa.gov/api/temporal/daily/point", timeout=120, params={
        "parameters": "PRECTOTCORR", "community": "AG", "latitude": LATITUDE, "longitude": LONGITUDE,
        "start": "19901231", "end": "20261129", "format": "JSON"})  # fmt: skip
    nasa.raise_for_status()
    nasa = pd.Series(nasa.json()["properties"]["parameter"]["PRECTOTCORR"], dtype=float)
    nasa.index = pd.to_datetime(nasa.index)
    daily = pd.DataFrame({"era5_mm": era5, "merra2_mm": nasa.where(nasa >= 0)})
    # A week with a missing day has no total, instead of looking dry
    weekly = daily.resample("W-MON", label="left", closed="left").agg(lambda d: d.sum(min_count=7))
    return weekly.round(1).rename_axis("week").reset_index()


def time_of_year(weeks: pd.DatetimeIndex) -> np.ndarray:
    """The day of the year of each week's Thursday."""
    return (weeks + timedelta(days=3)).dayofyear.to_numpy()


def heavy_weeks(rain: pd.Series) -> pd.Series:
    """True for weeks wetter than 90% of weeks at the same time of year (3 weeks either side)."""
    day = time_of_year(rain.index)
    usual = (rain.index.year >= BASELINE[0]) & (rain.index.year <= BASELINE[1])
    limits = {}
    for d in np.unique(day):
        apart = np.abs(day - d)
        near = np.minimum(apart, 365 - apart) <= 24
        limits[d] = np.nanquantile(rain[usual & near], HEAVY)
    return pd.Series(rain.to_numpy() > np.array([limits[d] for d in day]), rain.index)


def pretend_rain(heavy: pd.Series, weeks: pd.DatetimeIndex, rng: np.random.Generator) -> np.ndarray:
    """Heavy weeks from the wrong years, at the same time of year.

    Each real year gets one whole old year, so the rain keeps its seasons and its wet spells.
    """
    years = weeks.year.unique()
    old = dict(zip(years, rng.choice(list(PRETEND_YEARS), size=len(years), replace=False)))
    position = heavy.index.get_indexer(weeks)
    # Move back a whole number of weeks, to the week nearest the same date in the old year
    back = np.array([round((year - old[year]) * 365.25 / 7) for year in weeks.year])
    return heavy.to_numpy()[position - back]


# ---------- prices ----------

def price_changes(logs: np.ndarray, lag: tuple[int, int]) -> np.ndarray:
    """For every week: how much higher (log) was the typical shop's price some weeks later?

    logs has one row per week and one column per shop. Each shop is compared with itself.
    """
    result = np.full(len(logs), np.nan)
    for week in range(-BEFORE[0], len(logs) - max(last for _, last in LAGS.values())):
        before = median_down(logs[week + BEFORE[0]:week + BEFORE[1] + 1])
        after = median_down(logs[week + lag[0]:week + lag[1] + 1])
        change = (after - before)[~np.isnan(after - before)]
        if len(change) >= MIN_SHOPS:
            result[week] = np.median(change)
    return result


def controls(weeks: pd.DatetimeIndex, festive: np.ndarray, lag: tuple[int, int]) -> np.ndarray:
    """The season (two yearly waves) and festivals, so they are not mistaken for rain."""
    angle = 2 * np.pi * time_of_year(weeks) / 365.25
    share = pd.Series(festive.astype(float), range(len(weeks)))

    def average(first: int, last: int) -> np.ndarray:
        return np.mean([share.shift(-k).fillna(0) for k in range(first, last + 1)], axis=0)

    return np.column_stack([np.ones(len(weeks)), np.sin(angle), np.cos(angle), np.sin(2 * angle),
                            np.cos(2 * angle), average(*lag) - average(*BEFORE)])  # fmt: skip


def effects(changes: np.ndarray, others: np.ndarray, heavy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The extra price change after heavy weeks, and its t value. One column of heavy per try.

    This is ordinary regression. Taking the season out of both sides first gives the same answer
    and lets us do thousands of tries at once.
    """
    known = ~np.isnan(changes)
    y, X, H = changes[known], others[known], heavy[known].astype(float)
    basis, _ = np.linalg.qr(X)
    y = y - basis @ (basis.T @ y)
    H = H - basis @ (basis.T @ H)
    size = (H**2).sum(axis=0)
    effect = (H.T @ y) / size
    left = (y**2).sum() - effect**2 * size
    return effect, effect / np.sqrt(left / (known.sum() - X.shape[1] - 1) / size)


def holm(chances: list[float]) -> list[float]:
    """Holm's correction: testing three lags gives luck three chances, so ask for more."""
    order = np.argsort(chances)
    adjusted, highest = np.empty(len(chances)), 0.0
    for place, index in enumerate(order):
        highest = max(highest, min(1.0, chances[index] * (len(chances) - place)))
        adjusted[index] = highest
    return adjusted.tolist()


def study(logs: np.ndarray, weeks: pd.DatetimeIndex, festive: np.ndarray, rain: pd.Series,
          runs: int = PRETEND_RUNS) -> pd.DataFrame:  # fmt: skip
    """One row per time lag."""
    rng = np.random.default_rng(SEED)
    heavy = heavy_weeks(rain)
    real = heavy.reindex(weeks).to_numpy()[:, None]
    pretend = np.column_stack([pretend_rain(heavy, weeks, rng) for _ in range(runs)])
    rows = []
    for name, lag in LAGS.items():
        changes, others = price_changes(logs, lag), controls(weeks, festive, lag)
        effect, t = (value[0] for value in effects(changes, others, real))
        luck, luck_t = effects(changes, others, pretend)
        low, high = np.quantile(luck, [0.025, 0.975])
        used = ~np.isnan(changes)
        rows.append({
            "lag": name, "weeks": int(used.sum()), "heavy_weeks": int(real[used].sum()),
            "extra_change_percent": 100 * (np.exp(effect) - 1),
            "luck_low_percent": 100 * (np.exp(low) - 1),
            "luck_high_percent": 100 * (np.exp(high) - 1),
            "chance_from_luck": (1 + (np.abs(luck_t) >= abs(t)).sum()) / (runs + 1),
        })  # fmt: skip
    table = pd.DataFrame(rows)
    table["chance_after_correction"] = holm(table.chance_from_luck.tolist())
    return table


def main() -> None:
    if not RAIN_FILE.exists():
        download_rain().to_csv(RAIN_FILE, index=False, lineterminator="\n")
    rain = pd.read_csv(RAIN_FILE, parse_dates=["week"]).set_index("week")
    weeks = pd.date_range(FIRST_WEEK, LAST_WEEK, freq="7D")
    with connect() as con:
        prices = con.execute(
            f"""SELECT week, premise_code, price FROM shop_week JOIN shops USING (premise_code)
                WHERE item_code = {TOMATO} AND state NOT IN {NOT_PENINSULAR}"""
        ).df()
    logs = np.log(prices.pivot(index="week", columns="premise_code", values="price").reindex(weeks).to_numpy())
    days = pd.read_csv(REFERENCE / "festivals.csv", parse_dates=["date"]).date
    centres = pd.DatetimeIndex(days.map(festival_week))
    festive = weeks.isin(centres.union(centres - timedelta(days=7)))

    tables = {column: study(logs, weeks, festive, rain[column]) for column in SOURCES}
    main_table, check = tables["era5_mm"], tables["merra2_mm"]
    main_table["same_direction_in_nasa_record"] = (
        np.sign(main_table.extra_change_percent) == np.sign(check.extra_change_percent))  # fmt: skip
    main_table["linked"] = (main_table.chance_after_correction < 0.05) & main_table.same_direction_in_nasa_record
    result = pd.concat([table.assign(source=SOURCES[column]) for column, table in tables.items()])
    save_table(result.round(4), "rain_tomato_lags")
    heavy = heavy_weeks(rain.era5_mm).reindex(weeks)
    save_table(pd.DataFrame({"week": weeks, "rain_mm": rain.era5_mm.reindex(weeks).to_numpy(),
                             "heavy_rain": heavy.to_numpy()}), "rain_weekly")  # fmt: skip
    save_summary({
        "period": {"first_week": FIRST_WEEK, "last_week": LAST_WEEK},
        "shops": int(prices.premise_code.nunique()),
        "heavy_weeks": int(main_table.heavy_weeks.iloc[0]), "weeks": int(main_table.weeks.iloc[0]),
        "pretend_runs": PRETEND_RUNS,
        "linked_lags": main_table.lag[main_table.linked].tolist(),
        "lags": main_table.round(4).to_dict("records"),
        "check_lags": check.round(4).to_dict("records"),
    }, "rain_summary")  # fmt: skip


if __name__ == "__main__":
    main()
