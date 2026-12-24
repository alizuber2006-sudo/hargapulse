"""The rain study must find a link that is really there, and not find one that is not."""

import json

import numpy as np
import pandas as pd
import pytest

from hargapulse import rain
from hargapulse.config import REPORTS, ROOT

WEEKS = pd.date_range(rain.FIRST_WEEK, rain.LAST_WEEK, freq="7D")


@pytest.fixture(scope="module")
def wet():
    """Made-up rain with a wet season, from 1991 on."""
    weeks = pd.date_range("1990-12-31", rain.LAST_WEEK, freq="7D")
    rng = np.random.default_rng(1)
    season = 60 + 40 * np.cos(2 * np.pi * rain.time_of_year(weeks) / 365.25)
    return pd.Series(season * rng.gamma(2, 0.5, len(weeks)), weeks)


def made_up_prices(push: np.ndarray, seed: int = 2) -> np.ndarray:
    """150 shops with a shared random walk, a yearly wave, and any extra push we add."""
    rng = np.random.default_rng(seed)
    shared = np.cumsum(rng.normal(0, 0.01, len(WEEKS)))
    wave = 0.1 * np.cos(2 * np.pi * rain.time_of_year(WEEKS) / 365.25)
    return (shared + wave + push)[:, None] + rng.normal(0, 0.03, (len(WEEKS), 150))


def test_finds_a_link_that_is_there(wet):
    heavy = rain.heavy_weeks(wet).reindex(WEEKS).to_numpy().astype(float)
    push = 0.15 * np.maximum(np.roll(heavy, 1), np.roll(heavy, 2))  # up for 2 weeks after rain
    table = rain.study(made_up_prices(push), WEEKS, np.zeros(len(WEEKS), bool), wet, runs=400)
    first, _, last = table.itertuples()
    assert first.chance_after_correction < 0.05 and first.extra_change_percent > 5
    assert last.extra_change_percent < first.extra_change_percent / 2


def test_a_shared_season_is_not_mistaken_for_a_link(wet):
    """Rain and prices both follow the calendar here, but have nothing to do with each other."""
    quiet = np.zeros(len(WEEKS), bool)
    found = sum(
        (rain.study(made_up_prices(0, seed), WEEKS, quiet, wet, runs=200).chance_after_correction < 0.05).any()
        for seed in range(3, 13))  # fmt: skip
    assert found <= 2  # about 1 in 20 is expected from luck


def test_heavy_means_heavy_for_the_time_of_year(wet):
    heavy = rain.heavy_weeks(wet)
    assert heavy["1991":"2020"].mean() == pytest.approx(0.10, abs=0.02)
    by_quarter = heavy.groupby(heavy.index.quarter).mean()
    assert by_quarter.max() < 0.2  # not just "the wet season"


def test_shops_joining_cannot_look_like_a_price_change():
    logs = np.full((len(WEEKS), 300), np.nan)
    logs[:, :150] = np.log(5)
    logs[100:, 150:] = np.log(9)  # 150 expensive shops join later
    changes = rain.price_changes(logs, (1, 2))
    assert np.nanmax(np.abs(changes)) < 1e-9


def test_quick_regression_matches_the_textbook_one(wet):
    changes = rain.price_changes(made_up_prices(0), (3, 5))
    others = rain.controls(WEEKS, np.zeros(len(WEEKS), bool), (3, 5))[:, :5]
    heavy = rain.heavy_weeks(wet).reindex(WEEKS).to_numpy()[:, None]
    known = ~np.isnan(changes)
    textbook = np.linalg.lstsq(np.column_stack([others, heavy])[known].astype(float), changes[known], rcond=None)[0]
    assert rain.effects(changes, others, heavy)[0][0] == pytest.approx(textbook[-1])


def test_pretend_rain_keeps_the_time_of_year(wet):
    """If 'heavy' only ever happened in January, the pretend rain must be in January too."""
    january = pd.Series(wet.index.month == 1, wet.index)
    drawn = rain.pretend_rain(january, WEEKS, np.random.default_rng(0))
    assert (WEEKS[drawn].month == 1).mean() > 0.8


def test_holm_correction():
    assert rain.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_saved_result_follows_the_rule_in_the_plan():
    summary = json.loads((REPORTS / "rain_summary.json").read_text(encoding="utf-8"))
    main, check = summary["lags"], summary["check_lags"]
    assert [row["lag"] for row in main] == list(rain.LAGS) == ["1 to 2 weeks", "3 to 5 weeks", "6 to 8 weeks"]
    linked = [a["lag"] for a, b in zip(main, check) if a["chance_after_correction"] < 0.05
              and a["extra_change_percent"] * b["extra_change_percent"] > 0]  # fmt: skip
    assert summary["linked_lags"] == linked
    plan = (ROOT / "docs" / "rain_plan.md").read_text(encoding="utf-8")
    assert "**1 to 2 weeks, 3 to 5 weeks, 6 to 8 weeks**" in plan


def test_rain_is_never_used_in_the_forecast():
    code = (ROOT / "src" / "hargapulse" / "forecast.py").read_text(encoding="utf-8")
    assert "hargapulse.rain" not in code and "highland_rain" not in code and "import rain" not in code
