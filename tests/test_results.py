"""Check that the saved results agree with each other, and with what the documents say."""

import json
import re

import pandas as pd
import pytest

from hargapulse.config import FINAL_TEST_WEEK, REPORTS, ROOT


def summary(name):
    return json.loads((REPORTS / f"{name}_summary.json").read_text(encoding="utf-8"))


def test_every_raw_row_is_explained():
    clean = summary("cleaning")
    log = pd.read_csv(REPORTS / "cleaning_log.csv")
    assert log.rows.sum() == clean["raw_rows"]
    assert clean["rows_kept"] + sum(clean["rows_left_out"].values()) == clean["raw_rows"]
    assert log.month.nunique() == clean["months"] == 59


def test_sql_and_python_baskets_agree():
    python = pd.read_csv(REPORTS / "basket_by_state.csv").set_index("state").cost
    sql = pd.read_csv(REPORTS / "basket_by_state_sql.csv").set_index("state").cost
    pd.testing.assert_series_equal(python.sort_index(), sql.sort_index(), atol=0.001)


def test_final_test_came_after_the_backtest():
    backtest = pd.read_csv(REPORTS / "forecast_backtest.csv")
    final = pd.read_csv(REPORTS / "forecast_final_test.csv")
    assert backtest.target_week.max() < FINAL_TEST_WEEK <= final.target_week.min()


def test_chosen_method_was_best_in_the_backtest():
    forecast = summary("forecast")
    errors = {k: v["error_percent"] for k, v in forecast["backtest"]["scores"].items()}
    assert forecast["chosen_in_backtest"] == min(errors, key=errors.get)


def test_no_shop_is_named():
    for path in REPORTS.glob("*.csv"):
        columns = set(pd.read_csv(path, nrows=1).columns)
        assert not columns & {"premise", "premise_code", "address"}, path.name


def expected_numbers():
    """The headline numbers, written the way the documents write them."""
    clean, basket = summary("cleaning"), summary("basket")
    trends, forecast = summary("trends"), summary("forecast")
    year = trends["changes"]["1 year"]
    final = forecast["final_test"]["scores"]
    return [
        f"{clean['rows_kept']:,}", f"{clean['raw_rows']:,}",
        f"RM{basket['state']['cheapest_cost']:.2f}", f"RM{basket['state']['dearest_cost']:.2f}",
        f"RM{basket['state']['gap_rm']:.2f}",
        f"RM{basket['shop_type']['cheapest_cost']:.2f}", f"RM{basket['shop_type']['dearest_cost']:.2f}",
        f"{year['items_no_clear_change']} of {year['items_compared']}",
        f"{final['boosting']['error_percent']:.2f}%", f"{final['last price']['error_percent']:.2f}%",
        f"RM{final['boosting']['mae_rm']:.2f}", f"RM{final['last price']['mae_rm']:.2f}",
    ]  # fmt: skip


@pytest.mark.parametrize("name", ["README.md", "EXPLAIN.md"])
def test_documents_quote_the_real_numbers(name):
    text = re.sub(r"\s+", " ", (ROOT / name).read_text(encoding="utf-8"))
    missing = [number for number in expected_numbers() if number not in text]
    assert not missing, f"{name} is missing or misquotes: {missing}"
