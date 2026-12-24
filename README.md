# HargaPulse 🛒

> ### 🔗 Live dashboard: [hargapulse.streamlit.app](https://hargapulse.streamlit.app/)

<!-- auto:intro -->
What do everyday groceries cost across Malaysia? HargaPulse answers this with **129,232,660 price records** from the government's [PriceCatcher](https://open.dosm.gov.my/data-catalogue/pricecatcher) data, covering January 2022 to November 2026.
<!-- /auto:intro -->

[![Overview page of the dashboard](docs/overview.png)](docs/overview.png)

<details>
<summary><b>See the other seven pages</b> (full screenshots, using data up to November 2026)</summary>

| Quick Questions | Price Map | Compare Areas | My Basket |
|---|---|---|---|
| [![Quick Questions page](docs/quick_questions.png)](docs/quick_questions.png) | [![Price Map page](docs/price_map.png)](docs/price_map.png) | [![Compare Areas page](docs/compare_areas.png)](docs/compare_areas.png) | [![My Basket page](docs/my_basket.png)](docs/my_basket.png) |

| Item Trends | Insights | Forecasts |
|---|---|---|
| [![Item Trends page](docs/item_trends.png)](docs/item_trends.png) | [![Insights page, rain tab](docs/insights.png)](docs/insights.png) | [![Forecasts page](docs/forecasts.png)](docs/forecasts.png) |

</details>

## What I found

<!-- auto:findings -->
### The same 20 items cost RM17.47 more in Sarawak than in Perak

**The gap is likely to be between RM14.50 and RM20.47.** This compares the typical cost of the same everyday items, June to November 2026. Perak costs RM130.58 and Sarawak costs RM148.04.

- Sarawak is probably, not certainly, the most expensive state. When we re-picked the shops at random 1,000 times, it came first in 68% of tries, and W.P. Putrajaya in 27%.
- The cheapest state depends on the shops compared: Perak across all shops (RM130.58), but Kedah in hypermarkets and supermarkets only (RM123.25). When we re-picked the shops at random 1,000 times, Perak was the cheapest in 47% of tries with all shops, and Kedah in 31% with big shops only (Pulau Pinang in 37%).
- The most expensive state stays the same with big shops only (RM145.10, first in 92% of tries).

| Question | Answer |
|---|---|
| **Does the kind of shop matter?** | The kind of shop matters at least as much as the state. The basket costs RM125.46 in a typical hypermarket and RM148.65 in a typical small grocery shop. |
| **How has the basket changed over time?** | From 2022 Q3 to 2026 Q3, the same basket went up in all 13 states with enough data. The typical change was +5.0%, and the biggest was in Kelantan (+7.9%). |
| **What changed most in a year?** | 208 of 275 items showed no clear change in a year. The biggest rise was tomatoes, about 50%. The biggest fall was broccoli, about 19%. |
| **Do prices differ around festivals?** | 8 of 96 item and festival pairs stood out. The clearest case is tomatoes, which cost 27% to 55% more in the two weeks before Chinese New Year than in nearby normal weeks, in all 4 years we could measure. |
| **Does heavy rain come before tomato price rises?** | We found no clear link between heavy rain in the highlands and tomato prices in the next 8 weeks. Our two rain records disagree: the second one shows a rise after 1 to 2 weeks, but the main one does not. |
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
    W[Weekly rain<br>ERA5 and NASA] --> R[Rain and<br>tomato study]
    B --> R
    C & D & E & F & R --> G[Small result files] --> H[Streamlit dashboard]
    G --> S[Safety check<br>in code] --> H
    Q[Question in<br>English or Malay] --> L[Claude writes<br>one SQL query] --> S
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
- **Price Map.** Each state's price today is moved back in time using only shops recorded both then and now, for the same 20 items. A state is grey if any item has fewer than 10 such shops.
- **Price changes.** Around 500 shops were added to the data in July 2025, which can fake a price change. I compare each shop only with itself.
- **Festivals.** The two weeks before a festival are compared with normal weeks on both sides. The change must also be larger than almost all changes in ordinary weeks.
- **Forecasts.** The method was chosen in a rolling backtest (January 2024 to May 2026), then tested once on June to November 2026. That test is now frozen. Tests check that changing the future never changes a forecast.
- **Rain.** The time lags and rules were [written down](docs/rain_plan.md) and committed before I looked at any result. The study is a one-off and is never used in the forecast.

## Quick Questions

Pick one of 8 ready-made questions, in English or Malay. Each one runs a real database query and shows a short answer, a chart and the SQL. No AI is used.

**With an AI key, this page becomes "Ask HargaPulse"** and visitors can type their own questions. Claude, an AI model by Anthropic, writes one database query. The app checks it, runs it on small result tables, and shows the answer in the same way.

- **The AI never supplies a number.** It writes a sentence with blanks, and the app fills them from the query result.
- **Only safe queries run.** The code allows one `SELECT` on 13 approved tables and refuses everything it does not know. The database cannot open files or websites. A query stops after 3 seconds or 200 rows.
- **If the data cannot answer, it says so.**

<!-- auto:ask -->
**AI score: not measured**, because no API key has been used yet. The code refused 70 of 70 rule-breaking queries.
<!-- /auto:ask -->

The [50 test questions](data/reference/ask_test_questions.json) include 8 that the data cannot answer and 6 attempts to break the rules.

**To add a key**, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and add an [Anthropic API key](https://platform.claude.com/), or paste the same lines into the Secrets box on Streamlit Community Cloud. Each question then costs a little money and is sent to Anthropic, so the page allows 10 per visit and 100 a day. Set a spending limit in the Anthropic Console too. The model used, Claude Opus 5.6, needs an account that keeps data for 30 days.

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

Two steps are not part of `run_all`:

```powershell
python -m hargapulse.rain              # the rain study, fixed to January 2022 to November 2026
python -m hargapulse.ask_eval          # tests the safety rules, free
python -m hargapulse.ask_eval --paid   # also asks the AI all 50 questions, which costs money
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
- **The Price Map only uses shops still recorded today**, so shops that closed are not in it.
- **The rain is an estimate** for an area about 25 km wide. It can miss a storm over one farm, and it covers only one growing area.

## Built with

Python, DuckDB, SQL, pandas, scikit-learn, Plotly, Streamlit, the Claude API, Jupyter, pytest and Git.

| Folder | What is inside |
|---|---|
| `sql/` | Commented queries: joins, CTEs and window functions |
| `src/hargapulse/` | One small file per step |
| `reports/` | Every result, as CSV and JSON |
| `data/reference/` | Items, festival dates, price controls, rain and the Ask test questions |
| `tests/` | Tests for the cleaning, statistics, data leakage, Ask safety rules and every dashboard page |
| `static/` | The logo and the heading font |

## Data credit

- **Prices:** PriceCatcher, by the Ministry of Domestic Trade and Cost of Living (KPDN) and the Department of Statistics Malaysia (DOSM), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). I cleaned and summarised it.
- **Map:** state borders from [DOSM's open data repository](https://github.com/dosm-malaysia/data-open), under its [Open Data License](https://github.com/dosm-malaysia/data-open/blob/main/LICENSE.md). I simplified the shapes.
- **Festival dates:** the Prime Minister's Department's [public holiday lists](https://www.kabinet.gov.my/hari-kelepasan-am/). The 2022 dates come from news reports, listed in [festivals.csv](data/reference/festivals.csv).
- **Rain:** ERA5 through [Open-Meteo](https://open-meteo.com/), under [CC BY 4.0](https://open-meteo.com/en/licence), and MERRA-2 through [NASA POWER](https://power.larc.nasa.gov/). It contains modified Copernicus Climate Change Service information. Neither the European Commission nor ECMWF is responsible for how it is used here. I added it up by week.
- **Heading font:** Bricolage Grotesque, under the [Open Font License](static/bricolage-grotesque-OFL.txt).
- **Price controls:** official pages and news reports, listed in [price_controls.csv](data/reference/price_controls.csv).

This is an independent portfolio project. It is not endorsed by any of these organisations. For inflation, use DOSM's Consumer Price Index.
