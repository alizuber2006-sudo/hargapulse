"""Step 6. Forecast each item's typical weekly price 4 weeks ahead.

Four methods are compared:
  last price      the price will be the same as this week (very hard to beat)
  recent average  the average of the last 4 weeks
  regression      ridge regression on recent changes, the time of year and festivals
  boosting        gradient boosted trees on the same information

How we avoid cheating (data leakage):
  - every input is known at the end of the week the forecast is made
  - a model making a forecast in week t only learns from weeks whose answer was known by week t
  - the method is chosen using the backtest, BEFORE looking at the final test weeks

The backtest and the final test (June to November 2026) were run once and are now FROZEN. Their
saved results are only read, never worked out again, and a test checks that they have not changed.
The monthly update only makes a new forecast with the method that was already chosen. That method
learns from the newest prices, but nothing about it is chosen or tuned again.
"""

import json
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from hargapulse.config import (BOOTSTRAPS, FINAL_TEST_LAST_WEEK, FINAL_TEST_WEEK,
                               FIRST_BACKTEST_WEEK, HORIZON, REFERENCE, REPORTS, SEED)  # fmt: skip
from hargapulse.database import connect, save_summary, save_table
from hargapulse.festivals import festival_week

METHODS = ["last price", "recent average", "regression", "boosting"]
REFIT_EVERY = 4  # weeks between refits, as a real monthly update would do
WEEK = np.timedelta64(7, "D")


def load_prices() -> pd.DataFrame:
    """One row per week and one column per item, holding the typical price in Malaysia."""
    tracked = pd.read_csv(REFERENCE / "tracked_items.csv")
    wanted = tracked[tracked.in_forecast == 1].item_code.tolist()
    with connect() as con:
        rows = con.sql(
            "SELECT week, item_code, median_price FROM weekly_prices WHERE area = 'Malaysia'"
        ).df()
    table = rows.pivot(index="week", columns="item_code", values="median_price")[wanted]
    return table.asfreq("7D").ffill(limit=2)  # a short gap takes the last known price


def festival_weeks() -> dict[str, set]:
    dates = pd.read_csv(REFERENCE / "festivals.csv")
    return {name: {festival_week(day) for day in days}
            for name, days in dates.groupby("festival").date}  # fmt: skip


def make_examples(prices: pd.DataFrame) -> pd.DataFrame:
    """One row per item and week, holding what was known that week and the answer (if known).

    'answer' is the change in log price over the next 4 weeks. It is the only column that
    looks forward. Festival dates and the time of year are known in advance.
    """
    festivals = festival_weeks()
    frames = []
    for item in prices.columns:
        log = np.log(prices[item])
        frame = pd.DataFrame(index=prices.index)
        for weeks in (1, 2, 4, 8, 13):
            frame[f"change_{weeks}"] = log - log.shift(weeks)
        for weeks in (4, 13, 26):
            frame[f"above_average_{weeks}"] = log - log.rolling(weeks).mean()
        frame["wobble_13"] = log.diff().rolling(13).std()
        target = prices.index + HORIZON * WEEK
        # What happened over the same 4 weeks last year (already known)
        frame["same_weeks_last_year"] = log.shift(52 - HORIZON) - log.shift(52)
        angle = 2 * np.pi * target.dayofyear.to_numpy() / 365.25
        frame["season_sin"], frame["season_cos"] = np.sin(angle), np.cos(angle)
        for name, weeks in festivals.items():
            near = weeks | {week - WEEK for week in weeks}
            frame[f"{name} then"] = target.isin(near).astype(float)
            frame[f"{name} now"] = prices.index.isin(near).astype(float)
        for other in prices.columns:
            frame[f"item_{other}"] = float(item == other)
        frame.insert(0, "item_code", item)
        frame.insert(1, "target_week", target)
        frame.insert(2, "last_price", prices[item])
        frame.insert(3, "recent_average", prices[item].rolling(4).mean())
        frame.insert(4, "actual", prices[item].shift(-HORIZON))
        frame.insert(5, "answer", log.shift(-HORIZON) - log)
        frames.append(frame.rename_axis("week").reset_index())
    return pd.concat(frames, ignore_index=True).sort_values(["week", "item_code"])


def input_columns(examples: pd.DataFrame) -> list[str]:
    known = {"week", "item_code", "target_week", "last_price", "recent_average", "actual", "answer"}
    return [column for column in examples.columns if column not in known]


def make_models() -> dict:
    return {
        "regression": make_pipeline(StandardScaler(), Ridge(alpha=30.0)),
        "boosting": HistGradientBoostingRegressor(
            loss="absolute_error", max_iter=150, learning_rate=0.05, max_leaf_nodes=8,
            min_samples_leaf=30, l2_regularization=1.0, random_state=SEED,
        ),
    }  # fmt: skip


def training_rows(examples: pd.DataFrame, today: pd.Timestamp) -> pd.DataFrame:
    """Rows we could really have learned from today: their 4 weeks are already over."""
    ready = examples.dropna(subset=["answer", "same_weeks_last_year", "above_average_26"])
    return ready[ready.target_week <= today]


def forecast_weeks(examples: pd.DataFrame, weeks: list[pd.Timestamp]) -> pd.DataFrame:
    """Forecast from each given week, learning only from what was known at that time."""
    inputs = input_columns(examples)
    results, models = [], {}
    for number, today in enumerate(weeks):
        if number % REFIT_EVERY == 0:
            past = training_rows(examples, today)
            models = make_models()
            for model in models.values():
                model.fit(past[inputs], past.answer)
        now = examples[examples.week == today]
        result = now[["item_code", "week", "target_week", "last_price", "actual"]].copy()
        result["last price"] = now.last_price
        result["recent average"] = now.recent_average
        for name, model in models.items():
            result[name] = now.last_price * np.exp(model.predict(now[inputs]))
        results.append(result)
    return pd.concat(results, ignore_index=True)


def score(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Average error of each method for each item, in RM and in percent."""
    rows = []
    for item, group in forecasts.groupby("item_code"):
        for method in METHODS:
            error = (group[method] - group.actual).abs()
            rows.append({"item_code": item, "method": method, "forecasts": len(group),
                         "mae_rm": error.mean(),
                         "error_percent": 100 * (error / group.actual).mean()})  # fmt: skip
    return pd.DataFrame(rows)


def overall(scores: pd.DataFrame) -> dict:
    """The average over items, so every item counts the same."""
    return scores.groupby("method")[["mae_rm", "error_percent"]].mean().round(3).loc[METHODS].to_dict("index")


def compare_with_last_price(forecasts: pd.DataFrame, method: str) -> dict:
    """Is the method's percentage error really lower than 'last price'?

    Weeks next to each other share errors, so we re-pick blocks of 4 weeks at a time.
    """
    better = ((forecasts["last price"] - forecasts.actual).abs()
              - (forecasts[method] - forecasts.actual).abs()) / forecasts.actual * 100  # fmt: skip
    by_week = better.groupby(forecasts.target_week).mean().to_numpy()
    rng = np.random.default_rng(SEED)
    starts = rng.integers(0, len(by_week) - HORIZON + 1,
                          size=(BOOTSTRAPS, int(np.ceil(len(by_week) / HORIZON))))  # fmt: skip
    picks = (starts[:, :, None] + np.arange(HORIZON)).reshape(BOOTSTRAPS, -1)[:, : len(by_week)]
    low, high = np.quantile(by_week[picks].mean(axis=1), [0.025, 0.975])
    return {"method": method, "points_better_than_last_price": round(better.mean(), 3),
            "95_interval": [round(low, 3), round(high, 3)],
            "clearly_better": bool(low > 0), "clearly_worse": bool(high < 0)}  # fmt: skip


def usual_error(backtest: pd.DataFrame, method: str) -> pd.DataFrame:
    """The range that held 80% of backtest results, as a multiple of the forecast."""
    ratio = backtest.actual / backtest[method]
    return ratio.groupby(backtest.item_code).quantile([0.1, 0.9]).unstack().set_axis(
        ["low", "high"], axis=1
    )


def check_festival_dates(target: pd.Timestamp) -> None:
    """Stop if the festival list is out of date, because the forecast uses those dates."""
    dates = pd.read_csv(REFERENCE / "festivals.csv", parse_dates=["date"])
    year = (target + 2 * WEEK).year
    missing = set(dates.festival) - set(dates[dates.date.dt.year == year].festival)
    if missing:
        raise SystemExit(f"Add the official {year} dates to data/reference/festivals.csv: {sorted(missing)}")


def evaluate(examples: pd.DataFrame, names: pd.DataFrame) -> None:
    """Choose a method in the backtest, then test it once. Only runs if there is no saved result."""
    answered = examples.dropna(subset="actual")

    # Backtest: weeks whose answer falls before the final test period
    in_backtest = (answered.target_week >= FIRST_BACKTEST_WEEK) & (answered.target_week < FINAL_TEST_WEEK)
    backtest = forecast_weeks(examples, sorted(answered[in_backtest].week.unique()))
    backtest_scores = score(backtest)
    averages = overall(backtest_scores)
    chosen = min(METHODS, key=lambda method: averages[method]["error_percent"])

    # Final test: used once, after the method was chosen
    in_test = answered.target_week.between(FINAL_TEST_WEEK, FINAL_TEST_LAST_WEEK)
    final = forecast_weeks(examples, sorted(answered[in_test].week.unique()))
    final_scores = score(final)
    ranges = usual_error(backtest, chosen)
    limits = final.item_code.map(ranges.low), final.item_code.map(ranges.high)
    inside = final.actual.between(final[chosen] * limits[0], final[chosen] * limits[1])

    for table, name in [(backtest, "forecast_backtest"), (final, "forecast_final_test"),
                        (backtest_scores, "forecast_backtest_scores"),
                        (final_scores, "forecast_final_scores")]:  # fmt: skip
        save_table(table.join(names, on="item_code").round(4), name)
    best = final_scores.loc[final_scores.groupby("item_code").error_percent.idxmin()]
    save_summary(
        {
            "items": int(examples.item_code.nunique()), "weeks_ahead": HORIZON,
            "chosen_in_backtest": chosen,
            "backtest": {"target_weeks": [backtest.target_week.min(), backtest.target_week.max()],
                         "forecasts": len(backtest), "scores": averages,
                         "against_last_price": [compare_with_last_price(backtest, m)
                                                for m in METHODS[1:]]},
            "final_test": {"target_weeks": [final.target_week.min(), final.target_week.max()],
                           "forecasts": len(final), "scores": overall(final_scores),
                           "against_last_price": [compare_with_last_price(final, m)
                                                  for m in METHODS[1:]],
                           "items_best_by_method": best.method.value_counts().to_dict(),
                           "inside_80_percent_range": round(100 * inside.mean(), 1)},
        },
        "forecast_evaluation",
    )  # fmt: skip


def main() -> None:
    warnings.filterwarnings("ignore", category=UserWarning)
    names = pd.read_csv(REFERENCE / "tracked_items.csv").set_index("item_code")[["name", "pack"]]
    prices = load_prices()
    check_festival_dates(prices.index[-1] + HORIZON * WEEK)
    examples = make_examples(prices)

    saved = REPORTS / "forecast_evaluation.json"
    if not saved.exists():
        evaluate(examples, names)
    chosen = json.loads(saved.read_text(encoding="utf-8"))["chosen_in_backtest"]
    ranges = usual_error(pd.read_csv(REPORTS / "forecast_backtest.csv"), chosen)

    # The live forecast: made from the last full week of data
    latest = forecast_weeks(examples, [prices.index[-1]])
    latest["forecast"] = latest[chosen]
    latest["low"] = latest.forecast * latest.item_code.map(ranges.low)
    latest["high"] = latest.forecast * latest.item_code.map(ranges.high)
    save_table(latest.drop(columns="actual").join(names, on="item_code").round(4), "forecast_next")


if __name__ == "__main__":
    main()
