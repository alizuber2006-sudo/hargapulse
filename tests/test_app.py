"""Open every dashboard page the way a visitor would, and check nothing breaks."""

from datetime import timedelta

import pytest
from streamlit.testing.v1 import AppTest

import app
from hargapulse import story

PAGES = ["overview", "compare_areas", "my_basket_page", "item_trends", "insights", "forecasts"]


def open_page(name: str) -> AppTest:
    script = f"import app\napp.{name}()"
    return AppTest.from_string(script, default_timeout=60).run()


@pytest.mark.parametrize("name", PAGES)
def test_page_opens(name):
    page = open_page(name)
    assert not page.exception
    assert page.title


def test_every_comparison_works():
    page = open_page("compare_areas")
    for level in ["District", "Shop type", "State"]:
        page.segmented_control[0].set_value(level).run()
        assert not page.exception
    page.toggle[0].set_value(True).run()
    assert not page.exception


def test_every_district_list_works():
    page = open_page("compare_areas")
    page.segmented_control[0].set_value("District").run()
    for state in page.selectbox[0].options:
        page.selectbox[0].select(state).run()
        assert not page.exception, state


def test_labuan_is_not_ranked():
    """Labuan is missing items, so it must be called out, never shown as cheap."""
    page = open_page("compare_areas")
    assert any("W.P. Labuan" in warning.value for warning in page.warning)


def test_every_item_works():
    page = open_page("item_trends")
    for position in range(len(page.selectbox[0].options)):
        page.selectbox[0].select_index(position).run()
        assert not page.exception
        page.selectbox[2].select("Chinese New Year").run()
        assert not page.exception


def test_insights_has_three_tabs_that_work():
    page = open_page("insights")
    assert [tab.label for tab in page.tabs] == ["Biggest changes", "Festivals", "Unusual prices"]
    page.segmented_control[0].set_value("4 years earlier").run()
    assert not page.exception
    for festival in ["Deepavali", "Hari Raya Aidilfitri"]:
        page.segmented_control[1].set_value(festival).run()
        assert not page.exception


def test_overview_leads_with_the_most_expensive_state():
    page = open_page("overview")
    basket = story.load_facts()["basket_summary"]
    found = [basket[shops] for shops in ("state", "state_big_shops_only")]
    assert [m.value for m in page.metric] == [f["most_expensive"] for f in found]
    assert [m.delta for m in page.metric] == [f"RM{f['most_expensive_cost']:.2f}" for f in found]
    assert "most expensive" in page.header[0].value


def test_my_basket_total_follows_the_quantity():
    page = open_page("my_basket_page")
    page.multiselect[0].set_value(["Tomatoes, 1 kg"]).run()
    one = float(page.metric[0].value.removeprefix("RM"))
    page.number_input[0].set_value(3).run()
    assert not page.exception
    assert float(page.metric[0].value.removeprefix("RM")) == pytest.approx(3 * one, abs=0.02)
    assert any("not a quote" in caption.value for caption in page.caption)


def test_my_basket_does_not_rank_a_state_missing_an_item():
    page = open_page("my_basket_page")
    page.multiselect[0].set_value(["Chicken (standard), 1 kg"]).run()  # too few shops in Labuan
    assert any("W.P. Labuan (Chicken" in caption.value for caption in page.caption)
    page.selectbox[0].select("W.P. Labuan").run()
    assert not page.exception and not page.metric
    assert any("No total for W.P. Labuan" in warning.value for warning in page.warning)


def test_my_basket_works_for_every_state_and_when_empty():
    page = open_page("my_basket_page")
    for state in page.selectbox[0].options:
        page.selectbox[0].select(state).run()
        assert not page.exception, state
    page.multiselect[0].set_value([]).run()
    assert not page.exception and not page.metric


def test_old_forecast_is_hidden_once_its_week_has_passed(monkeypatch):
    week = app.pd.Timestamp(app.report("forecast_next.csv").target_week[0])
    monkeypatch.setattr(app, "malaysia_today", lambda: (week + timedelta(days=6)).date())
    page = open_page("forecasts")
    assert len(page.metric) == 2  # the last price and the forecast
    monkeypatch.setattr(app, "malaysia_today", lambda: (week + timedelta(days=7)).date())
    page = open_page("forecasts")
    assert not page.exception and len(page.metric) == 1
    assert "no current forecast" in page.warning[0].value


def test_every_forecast_works():
    page = open_page("forecasts")
    for position in range(len(page.selectbox[0].options)):
        page.selectbox[0].select_index(position).run()
        assert not page.exception
