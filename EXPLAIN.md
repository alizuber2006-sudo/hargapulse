# HargaPulse in simple words

**In one sentence:** I cleaned the government's grocery price records and used them to compare areas, spot price changes, check festivals and forecast 4 weeks ahead.

<!-- auto:facts -->
I took **129,232,660** supermarket, market and shop prices collected by the Malaysian government (January 2022 to November 2026). They came from 130,941,645 rows in 59 monthly files.
<!-- /auto:facts -->

## Where the data comes from
Government staff visit shops and write down prices. Each row says: on this day, in this shop, this item cost this much. I removed rows with unknown item codes, cooked meals, restaurants, wholesalers and exact copies, and counted each kind. Very strange prices were marked, not deleted.

## 1. Where does the same basket cost most and least?
I picked 20 common items that are recorded nearly everywhere. For each area I found the **median** price of each item (the middle price, so one crazy price cannot spoil it) and added them up.

<!-- auto:basket -->
- Sarawak has the most expensive basket both across all shops (RM148.04) and in hypermarkets and supermarkets only (RM145.10).
- The cheapest state depends on the shops compared: Perak across all shops (RM130.58), but Kedah in hypermarkets and supermarkets only (RM123.25).
- The kind of shop matters at least as much as the state. The basket costs RM125.46 in a typical hypermarket and RM148.65 in a typical small grocery shop.

**How sure am I?** When we re-picked the shops at random 1,000 times, Sarawak was the most expensive in 68% of tries with all shops, and in 92% with big shops only. For the cheapest state, Perak was the cheapest in 47% of tries with all shops, and Kedah in 31% with big shops only (Pulau Pinang in 37%).
<!-- /auto:basket -->

**The trap:** if an area has no chicken prices, its total looks cheap. So an area with any missing item gets no total at all.

**Bootstrap:** re-picking the shops at random 1,000 times shows how much each answer wobbles. The most expensive state holds up much better than the cheapest one, so I lead with that.

**Why check big shops separately?** Some states have more small shops, which usually cost more. Comparing only hypermarkets and supermarkets is a fairer check.

## 2. What changed most?
<!-- auto:changes -->
208 of 275 items showed no clear change in a year. The biggest rise was tomatoes, about 50%. The biggest fall was broccoli, about 19%.
<!-- /auto:changes -->

**The trap:** if cheap shops join the data, the average falls even though nobody cut a price. So I compare each shop only with itself.

## 3. Do festivals matter?
I compared the two weeks before each festival with normal weeks before and after it. 

<!-- auto:festivals -->
8 of 96 item and festival pairs stood out. The clearest case is tomatoes, which cost 27% to 55% more in the two weeks before Chinese New Year than in nearby normal weeks, in all 4 years we could measure.
<!-- /auto:festivals -->

I say "associated with", not "caused by", because Chinese New Year is always in the same season, and the government limits some festive prices.

## 4. Can we forecast?
The simplest guess is "the price will stay the same". A forecast is only useful if it beats that.

| Method | Average error | In ringgit |
|---|---|---|
| Gradient boosting (many small decision trees) | 6.59% | RM0.54 |
| Price stays the same | 7.03% | RM0.57 |

The improvement is so small that it could be luck, and I say so.

**Data leakage** means accidentally letting a model see the future, which makes it look brilliant. To prevent it, each forecast learns only from weeks that were already over. One test multiplies all future prices by 7 and checks that the forecast does not change. I also kept June to November 2026 hidden until the end.

**Frozen test:** I used those six months once. The result is now locked, and a test fails if it changes. New months only feed the next forecast. They never choose or tune the model.

## How the pieces fit
1. `download.py` gets the files. `clean.py` cleans them into a DuckDB database (a fast database in one file).
2. `basket.py`, `trends.py`, `festivals.py` and `forecast.py` answer one question each and save small files in `reports/`.
3. `story.py` turns the saved numbers into sentences. The dashboard, README and report all use it, so they always agree.
4. `app.py` only reads small saved files, which is why it opens quickly.

## My Basket
You pick items, amounts and a state. The page multiplies each typical price by the amount and adds it up for every state. If a state has too few shops for one of your items, it gets no total. These are typical prices, not a quote.

## How it updates itself
On the 5th of each month, GitHub downloads the new month, rebuilds everything and runs the tests. If a test fails, it stops. If all pass, it opens a pull request, and nothing goes live until I merge it.

## If someone asks...
- **Is this inflation?** No. The shops are not a random sample. DOSM's Consumer Price Index is for that.
- **Is Sarawak overcharging?** The data cannot say that. Its typical prices are the highest, but transport, supply and quality differ.
- **Why the median, not the average?** One typing mistake of RM5,390 for onions would ruin an average.
- **What was hardest?** Noticing that about 500 shops were added in July 2025, which would have faked price changes.
- **What would you do next?** Add weather data, because it may explain sudden vegetable prices.
