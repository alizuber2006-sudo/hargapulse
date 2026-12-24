"""Check that the saved results agree with each other, and with what the documents say."""

import json
import re

import pandas as pd
import pytest

from hargapulse.config import FINAL_TEST_WEEK, REPORTS, ROOT, months
from hargapulse.stats import to_sen


def summary(name):
    return json.loads((REPORTS / f"{name}_summary.json").read_text(encoding="utf-8"))


def evaluation():
    return json.loads((REPORTS / "forecast_evaluation.json").read_text(encoding="utf-8"))


def test_every_raw_row_is_explained():
    clean = summary("cleaning")
    log = pd.read_csv(REPORTS / "cleaning_log.csv")
    assert log.rows.sum() == clean["raw_rows"]
    assert clean["rows_kept"] + sum(clean["rows_left_out"].values()) == clean["raw_rows"]
    assert log.month.nunique() == clean["months"] == len(months())


def test_sql_and_python_baskets_agree():
    python = pd.read_csv(REPORTS / "basket_by_state.csv").set_index("state").cost
    sql = pd.read_csv(REPORTS / "basket_by_state_sql.csv").set_index("state").cost
    pd.testing.assert_series_equal(python.sort_index(), sql.sort_index(), atol=0.001)


def test_final_test_came_after_the_backtest():
    backtest = pd.read_csv(REPORTS / "forecast_backtest.csv")
    final = pd.read_csv(REPORTS / "forecast_final_test.csv")
    assert backtest.target_week.max() < FINAL_TEST_WEEK <= final.target_week.min()


def test_chosen_method_was_best_in_the_backtest():
    forecast = evaluation()
    errors = {k: v["error_percent"] for k, v in forecast["backtest"]["scores"].items()}
    assert forecast["chosen_in_backtest"] == min(errors, key=errors.get)


def test_no_shop_is_named():
    for path in REPORTS.glob("*.csv"):
        columns = set(pd.read_csv(path, nrows=1).columns)
        assert not columns & {"premise", "premise_code", "address"}, path.name


def expected_numbers():
    """The headline numbers, written the way the documents write them."""
    clean, basket = summary("cleaning"), summary("basket")
    trends, forecast = summary("trends"), evaluation()
    year = trends["changes"]["1 year"]
    final = forecast["final_test"]["scores"]
    return [
        f"{clean['rows_kept']:,}", f"{clean['raw_rows']:,}", f"RM{basket['state']['gap_rm']:.2f} more in",
        *[f"RM{end:.2f}" for end in basket["state"]["gap_rm_95_interval"]],
        f"RM{basket['state']['cheapest_cost']:.2f}", f"RM{basket['state']['most_expensive_cost']:.2f}",
        f"RM{basket['state_big_shops_only']['cheapest_cost']:.2f}",
        f"RM{basket['state_big_shops_only']['most_expensive_cost']:.2f}",
        f"RM{basket['shop_type']['cheapest_cost']:.2f}",
        f"RM{basket['shop_type']['most_expensive_cost']:.2f}",
        f"{year['items_no_clear_change']} of {year['items_compared']}",
        f"{final['boosting']['error_percent']:.2f}%", f"{final['last price']['error_percent']:.2f}%",
        f"RM{final['boosting']['mae_rm']:.2f}", f"RM{final['last price']['mae_rm']:.2f}",
    ]  # fmt: skip


@pytest.mark.parametrize("name", ["README.md", "EXPLAIN.md"])
def test_documents_quote_the_real_numbers(name):
    text = re.sub(r"\s+", " ", (ROOT / name).read_text(encoding="utf-8"))
    missing = [number for number in expected_numbers() if number not in text]
    assert not missing, f"{name} is missing or misquotes: {missing}"


def test_report_quotes_the_headline_and_has_a_pdf():
    text = re.sub(r"\s+", " ", (REPORTS / "one_page_report.html").read_text(encoding="utf-8"))
    basket = summary("basket")
    for shops in ("state", "state_big_shops_only"):
        assert f"RM{basket[shops]['most_expensive_cost']:.2f}" in text
    assert f"<h1>The same {basket['items']} items cost RM{basket['state']['gap_rm']:.2f} more" in text
    pdf = (REPORTS / "one_page_report.pdf").read_bytes()
    assert pdf.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page\b", pdf)) == 1  # it is called a one-page report


def test_every_linked_file_exists():
    for name in ["README.md", "EXPLAIN.md", "DECISIONS.md"]:
        for link in re.findall(r"\]\(([^)#]+)\)", (ROOT / name).read_text(encoding="utf-8")):
            assert link.startswith("http") or (ROOT / link).exists(), f"{name}: {link}"


def test_half_a_sen_always_rounds_up():
    assert [to_sen(x) for x in (130.575, 148.645, 125.455, 130.574, 2.0)] == [130.58, 148.65, 125.46, 130.57, 2.0]


def test_headline_costs_match_the_tables():
    """The text and the charts must round a cost the same way."""
    basket = summary("basket")
    for name in ("state", "state_big_shops_only", "shop_type", "district"):
        costs = pd.read_csv(REPORTS / f"basket_by_{name}.csv").cost.dropna().map(to_sen)
        found = basket[name]["cheapest_cost"], basket[name]["most_expensive_cost"]
        assert found == (costs.iloc[0], costs.iloc[-1]), name
