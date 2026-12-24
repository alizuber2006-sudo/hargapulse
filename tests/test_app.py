"""Open every dashboard page the way a visitor would, and check nothing breaks."""

from datetime import timedelta

import pytest
from streamlit.testing.v1 import AppTest

import app
from hargapulse import story

PAGES = ["overview", "ask_page", "price_map", "compare_areas", "my_basket_page", "item_trends", "insights", "forecasts"]


def open_page(name: str) -> AppTest:
    if name == "overview":  # the first page, and it links to others, so open the whole site
        return AppTest.from_file(app.__file__, default_timeout=60).run()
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


def test_insights_tabs_work():
    page = open_page("insights")
    assert [tab.label for tab in page.tabs] == ["Changes", "Festivals", "Rain", "Unusual"]
    page.segmented_control[0].set_value("4 years earlier").run()
    assert not page.exception
    for festival in ["Deepavali", "Hari Raya Aidilfitri"]:
        page.segmented_control[1].set_value(festival).run()
        assert not page.exception


def test_overview_leads_with_the_gap():
    page = open_page("overview")
    told = story.tell(story.load_facts())["headline"]
    assert [title.value for title in page.title] == [told["title"]]
    text = " ".join(m.value for m in page.markdown)
    assert told["range"] in text and told["sure"] in text
    assert not page.metric  # the same state is not shown twice


def test_ask_page_without_a_key():
    page = open_page("ask_page")
    assert page.title[0].value == "Quick Questions"
    assert not page.text_input and not page.info  # nothing to type into, and no note about it
    examples = app.ask.load_examples()
    assert [button.label for button in page.button][-8:] == [example["question"] for example in examples]
    for position, example in enumerate(examples):
        page.button[position].click().run()
        assert not page.exception and page.success, example["question"]
        assert page.code[0].value == example["sql"]
    assert not any("safe" in box.label for box in page.expander)  # the box about the AI is hidden
    assert not any("AI" in m.value.split() for m in page.markdown)


@pytest.mark.parametrize("key, menu, link", [("", "Quick Questions", "Quick Questions"),
                                             ("pretend", "Ask", "Ask a question")])  # fmt: skip
def test_the_page_is_only_called_ask_when_there_is_a_key(key, menu, link):
    page = AppTest.from_file(app.__file__, default_timeout=60)
    page.secrets["ANTHROPIC_API_KEY"] = key
    labels = [element.proto.label for element in page.run().get("page_link")]
    assert not page.exception
    assert labels[1] == menu and link in labels[8:]
    assert key or not any(label.startswith("Ask") for label in labels)


@pytest.fixture
def with_a_key(monkeypatch):
    """Pretend there is a key. No question leaves this computer."""
    monkeypatch.setattr(app, "secret", lambda name, otherwise=None: "pretend" if name == "ANTHROPIC_API_KEY" else otherwise)
    asked = []

    def pretend_ai(question, key):
        asked.append(question)
        return app.ask.Reply("not_in_data", "No data.")

    monkeypatch.setattr(app, "ask_the_ai", pretend_ai)
    app.asked_today().clear()
    yield asked
    app.asked_today().clear()


def test_questions_are_limited_per_visit(with_a_key):
    page = open_page("ask_page")
    assert page.title[0].value == "Ask HargaPulse"
    assert "How this stays safe, and how good it is" in [box.label for box in page.expander]
    assert any("AI score: not measured" in m.value for m in page.markdown) or app.report("ask_evaluation.json")["score"] == "measured"
    for number in range(app.QUESTIONS_PER_VISIT):
        page.text_input[0].input(f"Question {number}")
        page.button[0].click().run()
        assert not page.exception and page.warning[0].value == "No data."
    page.run()
    assert page.button[0].disabled and "used all your questions" in page.info[0].value
    assert len(with_a_key) == app.QUESTIONS_PER_VISIT


def test_questions_are_limited_per_day_for_everyone(with_a_key):
    app.asked_today()[str(app.malaysia_today())] = app.QUESTIONS_PER_DAY
    page = open_page("ask_page")
    assert page.button[0].disabled and "used up" in page.info[0].value


def test_an_ai_failure_is_explained_and_hides_the_details(monkeypatch):
    import anthropic
    import httpx2

    def broken(*_):
        raise anthropic.APIConnectionError(message="secret detail", request=httpx2.Request("POST", "http://x"))

    monkeypatch.setattr(app.ask, "reply", broken)
    reply = app.ask_the_ai("Cheapest state?", "pretend")
    assert reply.kind == "error" and "secret detail" not in reply.text


def test_a_missing_quarter_is_a_gap_in_the_line():
    table = app.pd.DataFrame({"quarter_name": ["2022 Q4", "2023 Q2"], "cost_rm": [138.0, 140.0]})
    line = app.charts.simple_chart(table, "line", "quarter_name", "cost_rm", "Cost (RM)").data[0]
    assert list(line.x) == ["2022 Q4", "2023 Q1", "2023 Q2"] and app.pd.isna(line.y[1])
    assert not line.connectgaps


def test_price_map_has_every_quarter_and_greys_out_missing_states():
    table = app.report("basket_by_quarter.csv")
    figure = app.charts.map_through_time(table, app.state_borders())
    assert [frame.name for frame in figure.frames] == sorted(table.quarter_name.unique())
    assert [button.label for button in figure.layout.updatemenus[0].buttons] == ["▶ Play", "❚❚ Pause"]
    states = [feature["properties"]["state"] for feature in app.state_borders()["features"]]
    costs = table.set_index(["quarter_name", "state"]).cost
    for frame in figure.frames:
        for state, shape in zip(states, frame.data):
            missing = app.pd.isna(costs[frame.name, state])
            assert (shape.fillcolor == app.charts.GREY) == missing
            assert ("Not enough data" in shape.text) == missing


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
