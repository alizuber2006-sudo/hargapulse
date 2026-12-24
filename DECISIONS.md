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

- **Lead with the gap in ringgit and its likely range.** The gap between Sarawak and Perak is clearly above zero (RM14.50 to RM20.47). Sarawak being first is less sure (68% of tries), so the page says "probably, not certainly". It no longer shows Sarawak in two boxes.
- **The headline says how sure it is.** I count how often each state comes first in the 1,000 bootstrap samples. These are the same samples as before, so no estimate changed.
- **Wording comes from the results.** `story.py` writes the main sentences for the dashboard, README and report. If new data stops supporting a claim, the sentence changes too.

- **The gap is worked out before rounding**, so it can differ by one sen from the two rounded totals.

## Price Map
- **Quarters, not months**, so that more states have enough shops.
- **Start from today's basket and work backwards.** For each item I take the middle price change among shops recorded both then and now, and apply it to today's price. So the newest quarter is close to the main basket, and shops joining or leaving cannot create a change.
- **The weak point:** only shops still recorded today count. Shops that closed are not in the map.
- **At least 10 such shops for every item**, or the state is grey. Labuan is always grey. Sabah is grey until 2025 Q3 and Putrajaya until 2025 Q1. Sarawak is grey in 2023 Q1 and Q3.
- **One colour scale for all quarters**, so a colour always means the same price.
- **The sentence compares the same quarter in two years**, so seasons do not mislead.

## Ask HargaPulse
- **The AI writes a query, never an answer.** Its sentence has blanks, which the app fills from the result. If it types a number itself, the answer is refused.
- **An allowlist, not a blocklist.** DuckDB turns the query into a tree, and every part, table and function in it must be on my list. A blocklist would miss tricks I have not thought of. The database itself also has files and internet switched off, as a second lock.
- **Numbers cannot be slipped in through the SQL either.** A quantity from the question, such as "3 kg", may only multiply a price.
- **Claude Opus 5.6**, through the official library, at low effort because the queries are short. It needs an account with 30-day data retention.
- **10 questions per visit and 100 a day.** Both counts are kept in memory, so reloading the page or restarting the app resets one of them. The real protection is a spending limit in the Anthropic Console.
- **No key means 8 saved questions**, which run through the same checks. The page is then called "Quick Questions", because nobody can ask their own.
- **The score is only ever a real one.** The 50-question test costs money, so it runs only with `--paid`. Until then the file says "not measured". The checked answers were worked out separately with pandas.

## Rain and tomatoes
- **The plan came first.** [docs/rain_plan.md](docs/rain_plan.md) and the code were committed before the study was run on real prices.
- **ERA5 is the main record.** I first tried the finer ERA5-Land, but it returned no data. MERRA-2 is only a check.
- **No clear link, and I left it there.** ERA5 showed nothing that stands out. MERRA-2 did at 1 to 2 weeks, so the two disagree. Switching to the record with the better story would break my own rule.
- **A one-off study.** It is not repeated each month, because testing until something shows up would be cheating. It is never used in the forecast.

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
- **One look:** pandan green, chilli orange and warm paper, with a price-tag logo. The two main colours were checked for colour-blind readers.
- **One extra font, for headings only.** It is 22 KB and stored here, so the page contacts no other website for it.
- **A dot on every quarter**, so a quarter between two gaps can still be seen.
- **Plain shapes for the map.** Plotly's own map type first downloads a world map from another website, so the page would depend on it.
- **Page links at the top of every page**, because Streamlit hides its menu behind a small arrow on phones.
- **Exact library versions**, so a new release cannot break the website.

## Git
- **Commits use a GitHub no-reply email address**, so a personal address does not become public.
