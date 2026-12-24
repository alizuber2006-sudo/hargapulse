# HargaPulse 🛒

What do everyday groceries cost across Malaysia, and can we tell where prices are going? HargaPulse answers this with **129,232,660 price records** from the government's [PriceCatcher](https://open.dosm.gov.my/data-catalogue/pricecatcher) data, covering January 2022 to November 2026.

| Overview | Compare areas | Item trends | Forecasts |
|---|---|---|---|
| ![Overview page](docs/overview.png) | ![Compare areas page](docs/compare.png) | ![Item trends page](docs/trends.png) | ![Forecasts page](docs/forecasts.png) |

## What I found

| Question | Answer |
|---|---|
| **Where is the same basket cheapest?** | 20 items cost RM130.58 in Perak and RM148.04 in Sarawak, a gap of RM17.47 (95% interval RM14.50 to RM20.47). Perak and Kedah are too close to call. |
| **Does the kind of shop matter?** | At least as much as the state: RM125.46 in a typical hypermarket, RM148.64 in a typical small grocery shop. |
| **What changed most in a year?** | 208 of 275 items showed no clear change. Tomatoes rose most, by about 50%. Broccoli fell most, by about 19%. |
| **Do prices differ around festivals?** | Mostly not. 8 of 96 item and festival pairs stood out. Tomato prices were 27% to 55% higher before Chinese New Year than in nearby normal weeks, in all four years we could measure. |
| **Can we forecast 4 weeks ahead?** | Only slightly better than guessing. The best model was off by 6.59% on average, against 7.03% for "the price stays the same". The difference could be luck. |

These are typical prices. They are not a measure of inflation, and they do not judge any shop.

Read more: [one-page report](reports/one_page_report.pdf) · [analysis notebook](notebooks/analysis.ipynb) · [everything explained simply](EXPLAIN.md) · [decisions I made](DECISIONS.md)

## How it works

```mermaid
flowchart LR
    A[59 monthly files<br>130.9 million rows] --> B[Clean and flag<br>DuckDB + SQL]
    B --> C[Basket<br>by area]
    B --> D[Price changes<br>same shops only]
    B --> E[Festivals against<br>normal weeks]
    B --> F[4-week<br>forecasts]
    C & D & E & F --> G[Small result files] --> H[Streamlit dashboard]
```

- **Cleaning.** Of 130,941,645 raw rows, 129,232,660 were kept. Every row left out is counted with a reason in [cleaning_log.csv](reports/cleaning_log.csv). Extreme prices are flagged, not deleted.
- **Basket.** Each shop counts once per item. An area is only ranked if all 20 items were recorded in enough shops (10 for a state, 5 for a district), so missing items can never make an area look cheap. The intervals come from 1,000 bootstrap samples of shops.
- **Price changes.** Around 500 shops were added to the data in July 2025, which can fake a price change. I compare each shop only with itself. The simple method would have been at least 5 percentage points off for 33 of 275 items.
- **Festivals.** The two weeks before a festival are compared with normal weeks on both sides. The change must also be larger than almost all changes in ordinary weeks.
- **Forecasts.** The method was chosen in a rolling backtest (January 2024 to May 2026), then tested once on June to November 2026. Tests check that changing the future never changes a forecast.

## Forecast results

Average over 10 items, 4 weeks ahead, on 260 forecasts for June to November 2026:

| Method | Average error (RM) | Average error (%) |
|---|---|---|
| **Gradient boosting** (chosen in the backtest) | RM0.54 | 6.59% |
| Last price (simple guess) | RM0.57 | 7.03% |
| Ridge regression | RM0.62 | 7.30% |
| Average of the last 4 weeks (simple guess) | RM0.67 | 8.16% |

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
python -m hargapulse.run_all           # all 59 months
python -m pytest
```

If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first.

## Limitations

- **Not a random sample.** The government chooses which shops to visit, so results describe the recorded shops.
- **Typical prices hide differences** in quality, size and freshness, especially for vegetables and fish.
- **Rice is not in the basket.** No single rice product was recorded in enough shops in every state.
- **Labuan is not ranked**, and neither are 88 of 166 districts, because too few shops were recorded.
- **Festivals and seasons overlap.** Chinese New Year always falls in January or February, so the tomato result may be about the season. Maximum prices were also set for some items at all 15 festivals studied.
- **Two festivals could not be measured:** Chinese New Year 2022 and Deepavali 2026, because the data has no normal weeks on one side.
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
