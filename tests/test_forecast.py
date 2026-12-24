"""The most important tests: the forecasts must never see the future."""

import numpy as np
import pandas as pd
import pytest

from hargapulse.forecast import (HORIZON, WEEK, forecast_weeks, input_columns, make_examples,
                                 score, training_rows)  # fmt: skip


@pytest.fixture(scope="module")
def prices():
    weeks = pd.date_range("2022-01-03", periods=150, freq="7D")
    rng = np.random.default_rng(3)
    steps = rng.normal(0, 0.03, size=(150, 3)).cumsum(axis=0)
    return pd.DataFrame(10 * np.exp(steps), index=weeks, columns=[1, 2, 3])


@pytest.fixture(scope="module")
def examples(prices):
    return make_examples(prices)


def test_inputs_do_not_change_when_the_future_does(prices, examples):
    today = prices.index[120]
    changed = prices.copy()
    changed.loc[changed.index > today] *= 7  # rewrite the future
    after = make_examples(changed)
    inputs = [*input_columns(examples), "last_price", "recent_average"]
    pd.testing.assert_frame_equal(
        examples.loc[examples.week <= today, inputs], after.loc[after.week <= today, inputs]
    )


def test_forecasts_do_not_change_when_the_future_does(prices, examples):
    today = prices.index[120]
    changed = prices.copy()
    changed.loc[changed.index > today] *= 7
    methods = ["last price", "recent average", "regression", "boosting"]
    before = forecast_weeks(examples, [today])[methods]
    after = forecast_weeks(make_examples(changed), [today])[methods]
    pd.testing.assert_frame_equal(before, after)


def test_training_uses_only_answers_already_known(prices, examples):
    today = prices.index[120]
    past = training_rows(examples, today)
    assert past.target_week.max() == today
    assert past.week.max() == today - HORIZON * WEEK


def test_the_answer_is_not_an_input(examples):
    assert not {"answer", "actual", "target_week"} & set(input_columns(examples))


def test_answer_is_the_price_four_weeks_later(prices, examples):
    row = examples[(examples.week == prices.index[60]) & (examples.item_code == 2)].iloc[0]
    assert row.actual == prices[2].iloc[64]
    assert row.last_price * np.exp(row.answer) == pytest.approx(row.actual)


def test_error_sums():
    rows = pd.DataFrame({"item_code": [1, 1], "actual": [10.0, 20.0], "last price": [11.0, 18.0],
                         "recent average": [10.0, 20.0], "regression": [10.0, 20.0],
                         "boosting": [10.0, 20.0]})  # fmt: skip
    result = score(rows).set_index("method")
    assert result.loc["last price", "mae_rm"] == 1.5
    assert result.loc["last price", "error_percent"] == pytest.approx(10)
    assert result.loc["boosting", "mae_rm"] == 0
