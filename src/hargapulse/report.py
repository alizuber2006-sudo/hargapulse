"""Step 8. Write the one-page report for readers who are not data people.

Every number is filled in from the saved results, so the report cannot drift from the data.
Open reports/one_page_report.html in a browser. The PDF is the same page, printed.
"""

import json

import pandas as pd

from hargapulse.config import REPORTS

STYLE = """
@page { size: A4; margin: 14mm 16mm }
body { font: 10.6pt/1.45 'Segoe UI', Arial, sans-serif; color: #191919; max-width: 178mm; margin: 0 auto }
h1 { font-size: 21pt; line-height: 1.15; margin: 0 0 2mm } h2 { font-size: 12.5pt; margin: 5mm 0 1mm }
p { margin: 0 0 2mm } .soft { color: #595959; font-size: 9pt }
table { border-collapse: collapse; width: 100% } td { padding: .7mm 0; vertical-align: middle }
.bar { background: #257de0; height: 4mm; border-radius: 0 1mm 1mm 0 }
.name { width: 42mm } .value { width: 24mm; text-align: right }
"""


def read(name: str) -> dict:
    return json.loads((REPORTS / f"{name}_summary.json").read_text(encoding="utf-8"))


def bars(table: pd.DataFrame) -> str:
    """A plain bar chart made from a table. Bars start at RM0, so their lengths are honest."""
    names = {"Hypermarket": "Hypermarket", "Pasar Raya / Supermarket": "Supermarket",
             "Pasar Mini": "Mini market", "Pasar Basah": "Wet market",
             "Kedai Runcit": "Small grocery shop"}  # fmt: skip
    top = table.cost.max()
    return "<table>" + "".join(
        f'<tr><td class="name">{names[row.shop_type]}</td>'
        f'<td><div class="bar" style="width:{100 * row.cost / top:.1f}%"></div></td>'
        f'<td class="value">RM{row.cost:.2f}</td></tr>' for row in table.itertuples()
    ) + "</table>"  # fmt: skip


def main() -> None:
    clean, basket, trends = read("cleaning"), read("basket"), read("trends")
    festivals, forecast = read("festival"), read("forecast")
    state, year = basket["state"], trends["changes"]["1 year"]
    second = pd.read_csv(REPORTS / "basket_by_state.csv").iloc[1]
    tomato = next(row for row in festivals["Chinese New Year"]["items_that_stand_out"]
                  if row["name"] == "Tomatoes")  # fmt: skip
    scores, chosen = forecast["final_test"]["scores"], forecast["chosen_in_backtest"]
    kinds = bars(pd.read_csv(REPORTS / "basket_by_shop_type.csv").round(2))
    page = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><title>HargaPulse: one-page report</title>
<style>{STYLE}</style>
<h1>The kind of shop changes the bill at least as much as the state you live in</h1>
<p class="soft">HargaPulse: a look at {clean['rows_kept'] / 1e6:.0f} million grocery prices recorded by
the Malaysian government, January 2022 to November 2026</p>

<h2>The same 20 items cost less in bigger shops</h2>
<p>We priced one basket of 20 everyday items, including chicken, eggs, vegetables, sugar and cooking
oil, from June to November 2026.</p>
{kinds}

<h2>Prices are highest in Sarawak and lowest in Perak and Kedah</h2>
<p>The basket costs RM{state['dearest_cost']:.2f} in {state['dearest']} and
RM{state['cheapest_cost']:.2f} in {state['cheapest']}, a gap of RM{state['gap_rm']:.2f}.
{second.state} is RM{second.cost:.2f}, too close to {state['cheapest']} to say which is cheaper.
Labuan is not ranked, because too few shops there were recorded.</p>

<h2>Most prices barely moved in a year, but vegetables and onions did</h2>
<p>{year['items_no_clear_change']} of {year['items_compared']} items showed no clear change between
September to November 2025 and the same months in 2026. Tomatoes rose most, by about
{year['rises'][0]['same_shop_change']:.0f}%. Broccoli fell most, by about
{abs(year['falls'][0]['same_shop_change']):.0f}%.</p>

<h2>Tomatoes are dearer before Chinese New Year</h2>
<p>In all {tomato['years']} years we could measure, tomatoes cost {tomato['lowest_year']:.0f}% to
{tomato['highest_year']:.0f}% more in the two weeks before Chinese New Year than in nearby normal weeks.
This may be about the season, not the festival. Most other items showed no clear festival pattern.</p>

<h2>Prices four weeks ahead are hard to predict</h2>
<p>Our best forecast was wrong by {scores[chosen]['error_percent']:.1f}% on average. Simply assuming the
price will not change was wrong by {scores['last price']['error_percent']:.1f}%. That small
improvement could be luck.</p>

<h2>What to keep in mind</h2>
<p>The recorded shops were chosen by the government and are not a random sample. Quality and freshness
differ between shops. Rice is not in the basket, because no single rice product was recorded everywhere.
This is not a measure of inflation, and it does not judge any shop.</p>

<p class="soft">Data: PriceCatcher, by KPDN and the Department of Statistics Malaysia (DOSM), CC BY 4.0.
An independent portfolio project, not endorsed by either.</p>
</html>
"""
    (REPORTS / "one_page_report.html").write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
