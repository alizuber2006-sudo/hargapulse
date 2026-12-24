# HargaPulse 🛒

<!-- LIVE LINK: after deploying, replace "coming soon" on the next line with the website address. -->
> ### 🔗 Live dashboard: coming soon

<!-- auto:intro -->
What do everyday groceries cost across Malaysia? HargaPulse answers this with **129,232,660 price records** from the government's [PriceCatcher](https://open.dosm.gov.my/data-catalogue/pricecatcher) data, covering January 2022 to November 2026.
<!-- /auto:intro -->

[![Overview page of the dashboard](docs/overview.png)](docs/overview.png)

<details>
<summary><b>See the other five pages</b> (full screenshots, using data up to November 2026)</summary>

| Compare Areas | My Basket |
|---|---|
| [![Compare Areas page](docs/compare_areas.png)](docs/compare_areas.png) | [![My Basket page](docs/my_basket.png)](docs/my_basket.png) |

| Item Trends | Insights | Forecasts |
|---|---|---|
| [![Item Trends page](docs/item_trends.png)](docs/item_trends.png) | [![Insights page](docs/insights.png)](docs/insights.png) | [![Forecasts page](docs/forecasts.png)](docs/forecasts.png) |

</details>

## What I found

<!-- auto:findings -->
### Sarawak has the most expensive basket

This compares the typical cost of the same 20 everyday items, June to November 2026.

- Sarawak has the most expensive basket both across all shops (RM148.04) and in hypermarkets and supermarkets only (RM145.10). When we re-picked the shops at random 1,000 times, Sarawak was the most expensive in 68% of tries with all shops, and in 92% with big shops only.
- The cheapest state depends on the shops compared: Perak across all shops (RM130.58), but Kedah in hypermarkets and supermarkets only (RM123.25). When we re-picked the shops at random 1,000 times, Perak was the cheapest in 47% of tries with all shops, and Kedah in 31% with big shops only (Pulau Pinang in 37%).
- Across all shops, the gap between Sarawak and Perak is **RM17.47** (95% interval RM14.50 to RM20.47).

| Question | Answer |
|---|---|
| **Does the kind of shop matter?** | The kind of shop matters at least as much as the state. The basket costs RM125.46 in a typical hypermarket and RM148.65 in a typical small grocery shop. |
| **What changed most in a year?** | 208 of 275 items showed no clear change in a year. The biggest rise was tomatoes, about 50%. The biggest fall was broccoli, about 19%. |
| **Do prices differ around festivals?** | 8 of 96 item and festival pairs stood out. The clearest case is tomatoes, which cost 27% to 55% more in the two weeks before Chinese New Year than in nearby normal weeks, in all 4 years we could measure. |
| **Can we forecast 4 weeks ahead?** | Four weeks ahead, our model was wrong by 6.59% on average. Just assuming the price stays the same was wrong by 7.03%. The gain is so small that it could be luck. |
<!-- /auto:findings -->

These are typical prices. They are not a measure of inflation, and they do not judge any shop.

Read more: [one-page report](reports/one_page_report.pdf) · [analysis notebook](notebooks/analysis.ipynb) · [everything explained simply](EXPLAIN.md) · [decisions I made](DECISIONS.md)

## How it works

```mermaid
flowchart LR
    A[Monthly files<br>from data.gov.my] --> B[Clean and flag<br>DuckDB + SQL]
    B --> C[Basket<br>by area]
    B --> D[Price changes<br>same shops only]
    B --> E[Festivals against<br>normal weeks]
    B --> F[4-week<br>forecasts]
    C & D & E & F --> G[Small result files] --> H[Streamlit dashboard]
```

<!-- auto:data -->
| The data | |
|---|---|
| Monthly files | 59 |
| Rows downloaded | 130,941,645 |
| Rows kept after cleaning | 129,232,660 |
| Items and shops | 602 items, 2,980 shops |
| Shops in the basket comparison | 2,189 |
| Items where the simple year-on-year method was 5 or more points off | 33 of 275 |
<!-- /auto:data -->

- **Cleaning.** Every row left out is counted with a reason in [cleaning_log.csv](reports/cleaning_log.csv). Extreme prices are flagged, not deleted.
- **Basket.** Each shop counts once per item. An area is only ranked if all 20 items were recorded in enough shops (10 for a state, 5 for a district), so missing items can never make an area look cheap. The intervals come from 1,000 bootstrap samples of shops.
- **Price changes.** Around 500 shops were added to the data in July 2025, which can fake a price change. I compare each shop only with itself.
- **Festivals.** The two weeks before a festival are compared with normal weeks on both sides. The change must also be larger than almost all changes in ordinary weeks.
- **Forecasts.** The method was chosen in a rolling backtest (January 2024 to May 2026), then tested once on June to November 2026. That test is now frozen. Tests check that changing the future never changes a forecast.

## Forecast results

Average over 10 items, 4 weeks ahead, on 260 forecasts for June to November 2026:

| Method | Average error (RM) | Average error (%) |
|---|---|---|
| **Gradient boosting** (chosen in the backtest) | RM0.54 | 6.59% |
| Last price (simple guess) | RM0.57 | 7.03% |
| Ridge regression | RM0.62 | 7.30% |
| Average of the last 4 weeks (simple guess) | RM0.67 | 8.16% |

These results are frozen: new data never changes them, and they are never used to choose or tune a model.

Boosting was 0.44 percentage points better than the last price, with a 95% interval of -0.93 to 1.66. Because that includes zero, **I cannot claim it is truly better.**

## Run it

You need Windows and Python 3.12. In PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

The results are already included, so the dashboard opens without downloading any data.

To rebuild everything (about 165 MB of downloads, then about 13 minutes on my laptop):

```powershell
pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
python -m hargapulse.run_all --small   # optional quick test on 6 months
python -m hargapulse.run_all           # every month
python -m pytest
```

If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first.

## Monthly update

On the 5th of each month, a [GitHub Action](.github/workflows/monthly-update.yml):

1. checks that the new month of prices is complete
2. downloads the data and rebuilds every result, the notebook, the report and the numbers on this page
3. runs all the tests, and stops if any fail
4. opens a pull request for me to check. **Nothing goes live until I merge it.**

It needs **Settings → Actions → General → Allow GitHub Actions to create and approve pull requests**. Once a year, the new official festival dates must be added to [festivals.csv](data/reference/festivals.csv). The update stops with a message if they are missing.

## Limitations

- **Not a random sample.** The government chooses which shops to visit, so results describe the recorded shops.
- **Typical prices hide differences** in quality, size and freshness, especially for vegetables and fish.
- **Rice is not in the basket.** No single rice product was recorded in enough shops in every state.
<!-- auto:limits -->
- **Not ranked:** W.P. Labuan, and 88 of 166 districts, because too few shops were recorded.
- **Not measured:** Chinese New Year 2022 and Deepavali 2026, because the data has no normal weeks on one side.
<!-- /auto:limits -->
- **Festivals and seasons overlap.** Chinese New Year always falls in January or February, so the tomato result may be about the season. Maximum prices were also set for some items at all 15 festivals from 2022 to 2026.
- **Forecasts cannot see shocks** such as floods or policy changes.

## Built with

Python, DuckDB, SQL, pandas, scikit-learn, Plotly, Streamlit, Jupyter, pytest and Git.

| Folder | What is inside |
|---|---|
| `sql/` | Commented queries: joins, CTEs and window functions |
| `src/hargapulse/` | One small file per step |
| `reports/` | Every result, as CSV and JSON |
| `data/reference/` | Items, festival dates and price controls, with sources |
| `tests/` | Tests for the cleaning, statistics, data leakage and every dashboard page |

## Data credit

- **Prices:** PriceCatcher, by the Ministry of Domestic Trade and Cost of Living (KPDN) and the Department of Statistics Malaysia (DOSM), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). I cleaned and summarised it.
- **Map:** state borders from [DOSM's open data repository](https://github.com/dosm-malaysia/data-open), under its [Open Data License](https://github.com/dosm-malaysia/data-open/blob/main/LICENSE.md). I simplified the shapes.
- **Festival dates:** the Prime Minister's Department's [public holiday lists](https://www.kabinet.gov.my/hari-kelepasan-am/). The 2022 dates come from news reports, listed in [festivals.csv](data/reference/festivals.csv).
- **Price controls:** official pages and news reports, listed in [price_controls.csv](data/reference/price_controls.csv).

This is an independent portfolio project. It is not endorsed by KPDN or DOSM. For inflation, use DOSM's Consumer Price Index.
