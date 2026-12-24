# Decisions

The choices I made while building this, and why.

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

## Dashboard
- **Plain shapes for the map.** Plotly's own map type first downloads a world map from another website, so the page would depend on it.
- **Page links at the top of every page**, because Streamlit hides its menu behind a small arrow on phones.
- **Exact library versions**, so a new release cannot break the website.

## Git
- **Commits use a GitHub no-reply email address**, so a personal address does not become public.
