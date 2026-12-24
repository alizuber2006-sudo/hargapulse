"""The monthly update: moving on a month must be safe, and the final test must stay frozen."""

import hashlib
import json
from datetime import date

import pandas as pd
import pytest

from hargapulse import config, next_month
from hargapulse.config import REFERENCE, REPORTS, ROOT
from hargapulse.dates import day_text, period_text, week_has_passed
from hargapulse.forecast import METHODS, check_festival_dates, overall

# Fingerprints of the June to November 2026 test and of the backtest that chose the method. If this
# test fails, a frozen result was changed. Put the old file back. Do not update the fingerprint.
FROZEN = {
    "forecast_evaluation.json":
        "c2de830a1bd07cdd562de9d091704126d6bdc8d0a1ff09ed1f04b8eff40ecbc8",
    "forecast_backtest.csv":
        "64cef4128c9e4e72ef0aa3d16469153fdd2d4801bd06c6f899bc92d545f637b4",
    "forecast_backtest_scores.csv":
        "20210c8ce3235b1e8eb1c2794cca474318a0a01d6d31f6c1eaa34358e236d8da",
    "forecast_final_test.csv":
        "9ba752217a5bb788108ac26c4bc1b98740f8171161ae9885eda0c93aac80d14d",
    "forecast_final_scores.csv":
        "0b2c1d1e5aef8819aed35856c0226fa2930644ae0bbc24ba2bbbec646b6db545",
}


@pytest.mark.parametrize("name", FROZEN)
def test_final_test_is_frozen(name):
    text = (REPORTS / name).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(text).hexdigest() == FROZEN[name]


def test_method_was_chosen_without_the_final_test():
    saved = json.loads((REPORTS / "forecast_evaluation.json").read_text(encoding="utf-8"))
    backtest = pd.read_csv(REPORTS / "forecast_backtest_scores.csv")
    averages = overall(backtest)
    assert saved["chosen_in_backtest"] == min(METHODS, key=lambda m: averages[m]["error_percent"])
    assert saved["backtest"]["target_weeks"][1] < saved["final_test"]["target_weeks"][0]


def test_live_forecast_uses_the_chosen_method():
    saved = json.loads((REPORTS / "forecast_evaluation.json").read_text(encoding="utf-8"))
    ahead = pd.read_csv(REPORTS / "forecast_next.csv")
    assert (ahead.forecast == ahead[saved["chosen_in_backtest"]]).all()
    assert (ahead.low < ahead.forecast).all() and (ahead.forecast < ahead.high).all()


def test_months_and_periods():
    assert config.shift_month("2026-11", 2) == "2027-01"
    assert config.shift_month("2027-01", -1) == "2026-12"
    assert config.month_days("2026-12", "2028-02") == ("2026-12-01", "2028-02-29")
    assert config.last_full_week_end("2026-11-30") == "2026-11-30"  # that Monday starts a new week
    assert config.last_full_week_end("2026-12-31") == "2026-12-28"
    assert config.last_full_week_end("2027-01-31") == "2027-02-01"  # the month ends on a Sunday


def test_dates_in_words():
    assert period_text("2026-06-01", "2026-11-30") == "June to November 2026"
    assert period_text("2026-12-01", "2027-05-31") == "December 2026 to May 2027"
    assert day_text("2027-03-09") == "9 March 2027"


def test_forecast_week_has_passed_only_after_its_sunday():
    assert not week_has_passed("2026-12-21", date(2026, 12, 25))
    assert not week_has_passed("2026-12-21", date(2026, 12, 27))
    assert week_has_passed("2026-12-21", date(2026, 12, 28))


def test_only_finished_months_are_used():
    assert next_month.newest_finished_month(date(2027, 1, 5)) == "2026-12"
    assert next_month.reaches_the_end("2026-12", date(2026, 12, 30))
    assert not next_month.reaches_the_end("2026-12", date(2026, 12, 24))


def run_update(monkeypatch, tmp_path, last_date):
    """Run the first update step on a pretend month, in a temporary folder."""
    month = next_month.newest_finished_month(date(2027, 1, 5))

    def pretend_download(name):
        pd.DataFrame({"date": pd.to_datetime([last_date])}).to_parquet(tmp_path / f"{name}.parquet")
        return "downloaded"

    (tmp_path / "last_month.txt").write_text("2026-11\n")
    (tmp_path / "lookup_item.parquet").write_text("old list")
    monkeypatch.setattr(next_month, "RAW", tmp_path)
    monkeypatch.setattr(next_month, "REFERENCE", tmp_path)
    monkeypatch.setattr(next_month, "LAST_MONTH", "2026-11")
    monkeypatch.setattr(next_month, "newest_finished_month", lambda today: month)
    monkeypatch.setattr(next_month, "download", pretend_download)
    next_month.main()


def test_update_moves_on_when_the_month_is_complete(monkeypatch, tmp_path, capsys):
    run_update(monkeypatch, tmp_path, "2026-12-31")
    assert capsys.readouterr().out == "month=2026-12\n"
    assert (tmp_path / "last_month.txt").read_text() == "2026-12\n"
    assert not (tmp_path / "lookup_item.parquet").exists()  # so new shops are picked up


def test_update_stops_when_the_month_is_unfinished(monkeypatch, tmp_path):
    with pytest.raises(SystemExit, match="not finished"):
        run_update(monkeypatch, tmp_path, "2026-12-24")
    assert (tmp_path / "last_month.txt").read_text() == "2026-11\n"


def test_update_does_nothing_when_up_to_date(monkeypatch, capsys):
    monkeypatch.setattr(next_month, "newest_finished_month", lambda today: config.LAST_MONTH)
    next_month.main()
    assert capsys.readouterr().out == "month=\n"


def test_missing_festival_dates_stop_the_update():
    check_festival_dates(pd.Timestamp("2027-01-18"))
    with pytest.raises(SystemExit, match="2035"):
        check_festival_dates(pd.Timestamp("2035-05-07"))


def test_newest_month_has_a_normal_number_of_rows():
    """A half-empty file from the source should stop an update."""
    log = pd.read_csv(REPORTS / "cleaning_log.csv")
    rows = log[log.label == "keep"].set_index("month").rows
    assert rows.iloc[-1] > 0.5 * rows.iloc[-13:-1].median()


def test_workflow_publishes_only_after_the_tests():
    text = (ROOT / ".github" / "workflows" / "monthly-update.yml").read_text(encoding="utf-8")
    rebuild, publish = text.split("\n  publish:\n")
    assert "python -m pytest" in rebuild and "git push" not in rebuild
    assert "needs: rebuild" in publish and "continue-on-error" not in text
    assert "always()" not in text and "gh pr merge" not in text
    assert (REFERENCE / "last_month.txt").exists()
