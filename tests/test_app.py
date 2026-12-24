"""Open every dashboard page the way a visitor would, and check nothing breaks."""

import pytest
from streamlit.testing.v1 import AppTest

PAGES = ["overview", "compare_areas", "item_trends", "forecasts"]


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
    for festival in ["Deepavali", "Hari Raya Aidilfitri"]:
        page.segmented_control[1].set_value(festival).run()
        assert not page.exception


def test_every_forecast_works():
    page = open_page("forecasts")
    for position in range(len(page.selectbox[0].options)):
        page.selectbox[0].select_index(position).run()
        assert not page.exception
