"""Step 9. Put the newest numbers into README.md and EXPLAIN.md.

Only the text between two markers is replaced, such as
    <!-- auto:findings --> ... <!-- /auto:findings -->
so everything else can be edited by hand.
"""

import re

from hargapulse import story
from hargapulse.config import ROOT

FILES = ["README.md", "EXPLAIN.md"]


def ask_score(result: dict) -> str:
    """The real score of Ask HargaPulse, or 'not measured'."""
    rules = result["safety_rules"]
    text = f"The code refused {rules['refused']} of {rules['attack_queries']} rule-breaking queries."
    if result["score"] != "measured":
        return f"**AI score: not measured**, because no API key has been used yet. {text}"
    return f"**AI score: {result['correct']} of {result['questions']} questions right** ({result['model']}, {result['date']}). {text}"


def blocks(facts: dict) -> dict[str, str]:
    """The text for every marker."""
    told = story.tell(facts)
    clean, basket = facts["cleaning_summary"], facts["basket_summary"]
    year = facts["trends_summary"]["changes"]["1 year"]
    districts = basket["district"]
    all_districts = districts["areas_ranked"] + districts["areas_without_enough_data"]
    top, bottom = told["headline"], told["cheapest"]
    limits = []
    if told["unranked_states"]:
        limits.append(f"- **Not ranked:** {story.join(told['unranked_states'])}, and "
                      f"{districts['areas_without_enough_data']} of {all_districts} districts, "
                      f"because too few shops were recorded.")  # fmt: skip
    if told["festivals_not_measured"]:
        limits.append(f"- **Not measured:** {story.join(told['festivals_not_measured'])}, because the "
                      f"data has no normal weeks on one side.")  # fmt: skip
    return {
        "intro": (f"What do everyday groceries cost across Malaysia? HargaPulse answers this with "
                  f"**{clean['rows_kept']:,} price records** from the government's "
                  f"[PriceCatcher](https://open.dosm.gov.my/data-catalogue/pricecatcher) data, "
                  f"covering {told['data_period']}."),
        "findings": "\n".join([
            f"### {top['title']}", "",
            f"**{top['range']}** This compares the typical cost of the same everyday items, {told['basket_period']}. "
            f"{top['costs']}", "",
            f"- {top['sure']}",
            f"- {bottom['text']} {bottom['sure']}",
            f"- {top['either_way']}", "",
            "| Question | Answer |", "|---|---|",
            f"| **Does the kind of shop matter?** | {told['shop_type']} |",
            f"| **How has the basket changed over time?** | {told['over_time']} |",
            f"| **What changed most in a year?** | {told['year_change']} |",
            f"| **Do prices differ around festivals?** | {told['festivals']} |",
            f"| **Does heavy rain come before tomato price rises?** | {told['rain']} |",
            f"| **Can we forecast 4 weeks ahead?** | {told['forecast']} |",
        ]),
        "data": "\n".join([
            "| The data | |", "|---|---|",
            f"| Monthly files | {clean['months']} |",
            f"| Rows downloaded | {clean['raw_rows']:,} |",
            f"| Rows kept after cleaning | {clean['rows_kept']:,} |",
            f"| Items and shops | {clean['items']:,} items, {clean['shops']:,} shops |",
            f"| Shops in the basket comparison | {basket['shops']:,} |",
            f"| Items where the simple year-on-year method was 5 or more points off | "
            f"{year['items_misled_by_shop_mix']} of {year['items_compared']} |",
        ]),
        "limits": "\n".join(limits),
        "facts": (f"I took **{clean['rows_kept']:,}** supermarket, market and shop prices collected by "
                  f"the Malaysian government ({told['data_period']}). They came from "
                  f"{clean['raw_rows']:,} rows in {clean['months']} monthly files."),
        "basket": "\n".join([
            f"- {top['title']}. {top['range']} {top['costs']}", f"- {bottom['text']}",
            f"- {top['either_way']}", f"- {told['shop_type']}", "",
            f"**How sure am I?** {top['sure']} For the cheapest state, {bottom['sure'].split('times, ')[1]}",
        ]),
        "time": told["over_time"],
        "rain": told["rain"],
        "ask": ask_score(facts["ask_evaluation"]),
        "changes": told["year_change"],
        "festivals": told["festivals"],
    }  # fmt: skip


def fill(text: str, parts: dict[str, str]) -> str:
    """Replace what is between each pair of markers. Unknown markers are an error."""

    def swap(match: re.Match) -> str:
        name = match[1]
        gap = "\n" if "\n" in match[0] else ""  # a marker on its own line, or inside a sentence
        return f"<!-- auto:{name} -->{gap}{parts[name]}{gap}<!-- /auto:{name} -->"

    return re.sub(r"<!-- auto:(\w+) -->.*?<!-- /auto:\1 -->", swap, text, flags=re.S)


def main() -> None:
    parts = blocks(story.load_facts())
    for name in FILES:
        file = ROOT / name
        file.write_text(fill(file.read_text(encoding="utf-8"), parts), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
