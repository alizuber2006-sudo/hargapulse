import numpy as np
import pandas as pd

from hargapulse.config import REFERENCE
from hargapulse.festivals import change_at, false_alarm_limit, festival_week


def test_festival_week_is_the_shopping_week():
    # Deepavali 2026 was a Sunday: its own week counts
    assert festival_week("2026-11-08") == pd.Timestamp("2026-11-02")
    # Deepavali 2025 was a Monday: the week that had just ended counts
    assert festival_week("2025-10-20") == pd.Timestamp("2025-10-13")


def test_steady_inflation_is_not_a_festival_effect():
    weeks = np.arange(40)[:, None]
    logs = np.repeat(np.log(10) + 0.01 * weeks, 150, axis=1)  # up 1% every week, no festival
    change, shops = change_at(logs, 20, busy=set())
    # Before and after cancel out. The two festival weeks sit half a week early, so about -0.5%.
    assert abs(change) < 0.6 and shops == 150


def test_a_real_festival_rise_is_found():
    logs = np.full((40, 150), np.log(10))
    logs[19:21] = np.log(12)
    assert abs(change_at(logs, 20, busy={19, 20, 21})[0] - 20) < 1e-6


def test_too_few_shops_gives_no_answer():
    assert np.isnan(change_at(np.zeros((40, 5)), 20, busy=set())[0])


def test_luck_is_filtered_out():
    p_values = pd.Series([0.0001, 0.04, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0])
    assert false_alarm_limit(p_values).tolist() == [True] + [False] * 9


def test_reference_files_agree():
    """Every festival has a source, and falls inside its price-control period."""
    festivals = pd.read_csv(REFERENCE / "festivals.csv", parse_dates=["date"])
    controls = pd.read_csv(REFERENCE / "price_controls.csv", parse_dates=["start", "end"])
    festivals["year"] = festivals.date.dt.year
    joined = festivals.merge(controls, on=["festival", "year"], suffixes=("", "_control"))
    # Price controls were looked up for 2022 to 2026. Later festivals only need a date and a source.
    assert len(joined) == len(controls) == (festivals.year <= 2026).sum() == 15
    assert joined.date.between(joined.start, joined.end).all()
    assert festivals.source.str.startswith("https://").all()
