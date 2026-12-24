# Decisions

The choices I made while building this, and why. Numbers here are from the first build, with data up to November 2026.

## Data
- **All 59 complete months, not just 24.** The files are small (165 MB) and the laptop cleaned them in a few minutes. More years also means more festivals. December 2026 was left out because it was not finished.
- **Shops only.** Restaurants, food courts, cooked meals and wholesalers were left out, since their prices are not grocery shelf prices.
- **Unknown item codes were removed.** 1,445,872 rows used codes that are not in the official item list, so we cannot know what they are.
- **Extreme prices are flagged, not deleted.** A price is flagged if it is at least double or at most half the item's typical price that month AND more than 5 normal spreads away. Leaving them out changes no state's basket by more than RM0.15.

## Basket
- **One of each pack**, not weighted by what families really buy. It is simple and the same everywhere.
- **No rice.** The best-covered rice product was missing from one state and rare in others.
- **The latest 6 complete months**, so that districts have enough shops.
- **Each shop counts once per item**, however often it was visited.
- **10 shops per item for a state, 5 for a district.** Lower limits would rank more areas but make the results less trustworthy.
- **A second check with large shops only**, because states have different mixes of shops. The order stayed similar (rank agreement 0.855), but the cheapest state changed from Perak to Kedah.

- **Lead with the most expensive state, not the cheapest.** Sarawak costs the most whether I compare all shops or only big ones. The cheapest state changes with the shops compared, and it is close to a tie.
- **The headline says how sure it is.** I count how often each state comes first in the 1,000 bootstrap samples. These are the same samples as before, so no estimate changed.
- **Wording comes from the results.** `story.py` writes the main sentences for the dashboard, README and report. If new data stops supporting a claim, the sentence changes too.

## My Basket
- **Same typical prices as the main basket**, so the two always agree.
- **At least 10 shops per item**, the same rule as the main basket. A state missing a chosen item gets no total and no rank.
- **No confidence interval.** That would need every shop's prices, which are too big for the website. The page says to treat small gaps as a tie.

## Trends
- **September to November against the same months**, so seasons do not mislead.
- **Same shops only**, with at least 100 shops in both years.
- **Shops are never named** in the results. An odd price is usually a typing slip, not proof of anything.

## Festivals
- **"Before the festival" means the two weeks leading up to it.** Normal weeks are 4 to 7 weeks away on both sides, skipping other festivals.
- **Compared with ordinary weeks too.** Testing 96 pairs would give some false alarms by luck, so I used the Benjamini-Hochberg correction, and the direction had to match in all years but one.
- **Sources.** Dates for 2023 to 2026 are from the official holiday lists. Hari Raya 2022 was announced as 2 May the night before, although calendars said 3 May. For some price controls I only found news reports of the official announcement, and `price_controls.csv` says which.

## Forecasts
- **One model for all 10 items**, because one item alone has too few weeks to learn from.
- **The method was fixed before the final test.** I did not adjust anything after seeing the final result.
- **The likely range** comes from past errors in the backtest. It was built to hold 80% of prices and held 83.5% in the final test.

- **The final test is frozen.** June to November 2026 was used once. The saved results are only read, and a test compares their fingerprints. If they were rerun every month, it would be tempting to pick whatever looked best.
- **The backtest is frozen too**, because it chose the method. The monthly update keeps that method and only trains it on newer prices.
- **Old forecasts are hidden.** Once the forecast week is over (Malaysian time), the page says there is no current forecast.

## Monthly update
- **One file sets the newest month:** `data/reference/last_month.txt`. Every period follows it: the last 6 months for the basket, the last 3 for trends and the last 12 for unusual prices.
- **A month must be finished.** The data has to reach within 3 days of the month's end, because prices are not collected every day.
- **It opens a pull request and never merges it.** A person should look at new numbers before they go live.
- **Festival dates are added by hand** from the official holiday list each year. The update stops if they are missing, because the forecast uses them.

## Dashboard
- **Plain shapes for the map.** Plotly's own map type first downloads a world map from another website, so the page would depend on it.
- **Page links at the top of every page**, because Streamlit hides its menu behind a small arrow on phones.
- **Exact library versions**, so a new release cannot break the website.

## Git
- **Commits use a GitHub no-reply email address**, so a personal address does not become public.
