"""The sentences must follow the numbers, and change when the numbers stop supporting them."""

import copy
import json

import pytest

from hargapulse import documents, story
from hargapulse.config import REPORTS, ROOT


@pytest.fixture(scope="module")
def facts():
    return story.load_facts()


def test_headline_is_the_gap_and_its_range(facts):
    state = json.loads((REPORTS / "basket_summary.json").read_text(encoding="utf-8"))["state"]
    top, (low, high) = story.tell(facts)["headline"], state["gap_rm_95_interval"]
    assert f"RM{state['gap_rm']:.2f} more in {state['most_expensive']} than in {state['cheapest']}" in top["title"]
    assert f"RM{low:.2f}" in top["range"] and f"RM{high:.2f}" in top["range"]
    share = state["chance_of_being_most_expensive_percent"][state["most_expensive"]]
    assert f"{share:.0f}%" in top["sure"]


@pytest.mark.parametrize("share, words", [(99, "almost certainly"), (67.5, "probably, not certainly,"),
                                          (40, "possibly, but not clearly,")])  # fmt: skip
def test_headline_is_only_as_sure_as_the_data(facts, share, words):
    basket = copy.deepcopy(facts["basket_summary"])
    basket["state"].update(most_expensive="Sabah", chance_of_being_most_expensive_percent={"Sabah": share, "Johor": 100 - share})
    top = story.headline(basket)
    assert f"Sabah is {words} the most expensive state" in top["sure"] and "Johor in" in top["sure"]
    assert "also changes" in top["either_way"]  # Sarawak still leads in big shops


def test_no_gap_is_claimed_when_the_range_includes_zero(facts):
    basket = copy.deepcopy(facts["basket_summary"])
    basket["state"]["gap_rm_95_interval"] = [-1.0, 5.0]
    assert story.headline(basket)["title"].startswith("No clear gap")


def test_rain_sentence_follows_the_result(facts):
    summary = copy.deepcopy(facts["rain_summary"])
    row = {"lag": "1 to 2 weeks", "extra_change_percent": 9.0, "linked": True, "chance_after_correction": 0.01}
    found = story.rain(summary | {"linked_lags": ["1 to 2 weeks"], "lags": [row]})
    assert "associated with higher tomato prices 1 to 2 weeks later" in found and "caus" not in found
    quiet = [row | {"chance_after_correction": 0.5}]
    none = story.rain(summary | {"linked_lags": [], "check_lags": quiet})
    assert "no clear link" in none and "disagree" not in none
    assert "disagree" in story.rain(summary | {"linked_lags": [], "check_lags": [row]})


def test_score_is_never_made_up(facts):
    rules = {"attack_queries": 70, "refused": 70}
    assert "not measured" in documents.ask_score({"score": "not measured", "safety_rules": rules})
    real = {"score": "measured", "correct": 41, "questions": 50, "model": "m", "date": "d", "safety_rules": rules}
    assert "41 of 50" in documents.ask_score(real)


def test_headline_changes_when_the_two_checks_disagree(facts):
    basket = copy.deepcopy(facts["basket_summary"])
    for shops in ("state", "state_big_shops_only"):
        basket[shops]["most_expensive"] = "Sabah"
    assert story.first_place(basket, "most_expensive")["title"] == "Sabah has the most expensive basket"
    basket["state"]["most_expensive"] = "Johor"
    told = story.first_place(basket, "most_expensive")
    assert told["title"] == "The most expensive state depends on the shops compared"
    assert "Johor across all shops" in told["text"] and "Sabah in hypermarkets" in told["text"]


def test_a_more_likely_winner_is_mentioned(facts):
    basket = copy.deepcopy(facts["basket_summary"])
    basket["state"].update(cheapest="Perak", chance_of_being_cheapest_percent={"Kedah": 60, "Perak": 40})
    assert "Perak was the cheapest in 40% of tries with all shops (Kedah in 60%)" in (
        story.first_place(basket, "cheapest")["sure"])  # fmt: skip


def test_festival_sentence_follows_the_table(facts):
    summary, table = facts["festival_summary"], facts["festival_changes"].copy()
    assert "clearest" not in story.festivals(summary, table.assign(stands_out=False))
    one = table.head(1).assign(stands_out=True, name="Eggs", average_change=-9.0, lowest_year=-12.0,
                               highest_year=-5.0, years=4)  # fmt: skip
    assert "eggs, which cost 5% to 12% less" in story.festivals(summary, one)
    mixed = one.assign(highest_year=2.0)
    assert "9% less on average" in story.festivals(summary, mixed)
    assert "in all" not in story.festivals(summary, mixed)


@pytest.mark.parametrize("name", documents.FILES)
def test_documents_are_up_to_date(name, facts):
    text = (ROOT / name).read_text(encoding="utf-8")
    assert "<!-- auto:" in text
    assert documents.fill(text, documents.blocks(facts)) == text, "run: python -m hargapulse.documents"


def test_text_outside_the_markers_is_kept():
    text = "Mine <!-- auto:a -->\nold\n<!-- /auto:a --> also mine"
    assert documents.fill(text, {"a": "new"}) == "Mine <!-- auto:a -->\nnew\n<!-- /auto:a --> also mine"


def test_nobody_says_dearest():
    files = [ROOT / "app.py", *ROOT.glob("*.md"), *(ROOT / "src").rglob("*.py"),
             *REPORTS.glob("*.json"), *REPORTS.glob("*.html"), ROOT / "notebooks" / "analysis.ipynb"]  # fmt: skip
    for file in files:
        text = file.read_text(encoding="utf-8").lower()
        assert "dearest" not in text and "dearer" not in text, file.name
