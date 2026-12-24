"""Step 8. Write the one-page report for readers who are not data people.

Every number and claim comes from the saved results (see story.py), so the report cannot drift from
the data. The page is saved as HTML and then printed to PDF with Edge or Chrome.
"""

import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from hargapulse import story
from hargapulse.config import REPORTS
from hargapulse.stats import to_sen

STYLE = """
@page { size: A4; margin: 11mm 16mm }
body { font: 9.8pt/1.38 'Segoe UI', Arial, sans-serif; color: #1c2624; max-width: 178mm; margin: 0 auto }
h1 { font-size: 20pt; line-height: 1.15; margin: 0 0 2mm } h2 { font-size: 12pt; margin: 3.8mm 0 .8mm }
p { margin: 0 0 2mm } .soft { color: #595959; font-size: 8.6pt }
table { border-collapse: collapse; width: 100% } td { padding: .7mm 0; vertical-align: middle }
.bar { background: #008573; height: 4mm; border-radius: 0 1mm 1mm 0 }
.name { width: 42mm } .value { width: 24mm; text-align: right }
"""
BROWSERS = ["msedge", "google-chrome", "chromium",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]  # fmt: skip


def bars(table: pd.DataFrame) -> str:
    """A plain bar chart made from a table. Bars start at RM0, so their lengths are honest."""
    top = table.cost.max()
    return "<table>" + "".join(
        f'<tr><td class="name">{story.SHOP_TYPES[row.shop_type]}</td>'
        f'<td><div class="bar" style="width:{100 * row.cost / top:.1f}%"></div></td>'
        f'<td class="value">RM{row.cost:.2f}</td></tr>' for row in table.itertuples()
    ) + "</table>"  # fmt: skip


def page(facts: dict) -> str:
    told = story.tell(facts)
    top, bottom = told["headline"], told["cheapest"]
    kinds = pd.read_csv(REPORTS / "basket_by_shop_type.csv")
    kinds = bars(kinds.assign(cost=to_sen(kinds.cost)))
    unranked = (f" Not ranked, because too few shops were recorded: {story.join(told['unranked_states'])}."
                if told["unranked_states"] else "")  # fmt: skip
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><title>HargaPulse: one-page report</title>
<style>{STYLE}</style>
<h1>{top['title']}</h1>
<p class="soft">HargaPulse: a look at {facts['cleaning_summary']['rows_kept'] / 1e6:.0f} million grocery
prices recorded by the Malaysian government, {told['data_period']}</p>

<p>We priced the same {facts['basket_summary']['items']} everyday items in every state, including chicken,
eggs, vegetables, sugar and cooking oil, for {told['basket_period']}. {top['costs']} <b>{top['range']}</b></p>
<p>{top['sure']}{unranked}</p>

<h2>{bottom['title']}</h2>
<p>{bottom['body']} {bottom['sure']} {top['either_way']}</p>

<h2>The same basket in different kinds of shop</h2>
<p>{told['shop_type']}</p>
{kinds}

<h2>Price changes</h2>
<p>{told['over_time']} {told['year_change']}</p>

<h2>Festivals</h2>
<p>{told['festivals']} This may be about the season, not the festival.</p>

<h2>Rain and tomatoes</h2>
<p>{told['rain']}</p>

<h2>Prices four weeks ahead are hard to predict</h2>
<p>{told['forecast']}</p>

<h2>What to keep in mind</h2>
<p>The recorded shops were chosen by the government and are not a random sample. Quality and freshness
differ between shops. Rice is not in the basket, because no single rice product was recorded everywhere.
This is not a measure of inflation, and it does not judge any shop.</p>

<p class="soft">Data: PriceCatcher, by KPDN and the Department of Statistics Malaysia (DOSM), CC BY 4.0.
Rain: ERA5 (contains modified Copernicus Climate Change Service information, through Open-Meteo) and NASA POWER,
CC BY 4.0. An independent portfolio project, not endorsed by any of them.</p>
</html>
"""


def print_pdf(html: Path, pdf: Path) -> None:
    """Print the page with a browser. Without one, remove the old PDF, so it can never be out of date."""
    pdf.unlink(missing_ok=True)
    browser = next((path for name in BROWSERS if (path := shutil.which(name))), None)
    if browser is None:
        print("No Edge or Chrome found, so the PDF was not made. The HTML report is ready.")
        return
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run",
                        f"--user-data-dir={profile}", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf}", html.as_uri()],
                       check=True, capture_output=True, timeout=120)  # fmt: skip


def main() -> None:
    html, pdf = REPORTS / "one_page_report.html", REPORTS / "one_page_report.pdf"
    text = page(story.load_facts())
    if pdf.exists() and html.exists() and html.read_text(encoding="utf-8") == text:
        return  # nothing changed, so keep the PDF we have
    html.write_text(text, encoding="utf-8", newline="\n")
    print_pdf(html, pdf)


if __name__ == "__main__":
    main()
