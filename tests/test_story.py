"""The sentences must follow the numbers, and change when the numbers stop supporting them."""

import copy
import json

import pytest

from hargapulse import documents, story
from hargapulse.config import REPORTS, ROOT


@pytest.fixture(scope="module")
def facts():
    return story.load_facts()


def test_headline_uses_the_saved_numbers(facts):
    basket = json.loads((REPORTS / "basket_summary.json").read_text(encoding="utf-8"))
    told = story.tell(facts)
    for place in ("most_expensive", "cheapest"):
        for shops in ("state", "state_big_shops_only"):
            assert basket[shops][place] in told[place]["text"]
            assert f"RM{basket[shops][f'{place}_cost']:.2f}" in told[place]["text"]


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
