# HargaPulse in simple words

**In one sentence:** I took 129,232,660 supermarket, market and shop prices collected by the Malaysian government, cleaned them, and used them to compare areas, spot price changes, check festivals and forecast 4 weeks ahead.

## Where the data comes from
Government staff visit shops and write down prices. Each row says: on this day, in this shop, this item cost this much. There were 130,941,645 rows in 59 monthly files. I removed rows with unknown item codes, cooked meals, restaurants, wholesalers and exact copies, and counted each kind. Very strange prices were marked, not deleted.

## 1. Where is the same basket cheapest?
I picked 20 common items that are recorded nearly everywhere. For each area I found the **median** price of each item (the middle price, so one crazy price cannot spoil it) and added them up.

- Perak: RM130.58. Sarawak: RM148.04. The gap is RM17.47.
- Hypermarkets: RM125.46. Small grocery shops: RM148.64.

**The trap:** if an area has no chicken prices, its total looks cheap. So an area with any missing item gets no total at all.

**Bootstrap interval:** I re-picked the shops at random 1,000 times to see how much each answer wobbles. Perak and Kedah wobble into each other, so I call that a tie.

## 2. What changed most?
208 of 275 items showed no clear change in a year. Tomatoes rose about 50%.

**The trap:** if cheap shops join the data, the average falls even though nobody cut a price. So I compare each shop only with itself.

## 3. Do festivals matter?
I compared the two weeks before each festival with normal weeks before and after it. Only 8 of 96 checks stood out. Tomatoes were 27% to 55% dearer before Chinese New Year, in all four years measured.

I say "associated with", not "caused by", because Chinese New Year is always in the same season, and the government limits some festive prices.

## 4. Can we forecast?
The simplest guess is "the price will stay the same". A forecast is only useful if it beats that.

| Method | Average error | In ringgit |
|---|---|---|
| Gradient boosting (many small decision trees) | 6.59% | RM0.54 |
| Price stays the same | 7.03% | RM0.57 |

The improvement is so small that it could be luck, and I say so.

**Data leakage** means accidentally letting a model see the future, which makes it look brilliant. To prevent it, each forecast learns only from weeks that were already over. One test multiplies all future prices by 7 and checks that the forecast does not change. I also kept the last six months hidden until the end.

## How the pieces fit
1. `download.py` gets the files. `clean.py` cleans them into a DuckDB database (a fast database in one file).
2. `basket.py`, `trends.py`, `festivals.py` and `forecast.py` answer one question each and save small files in `reports/`.
3. `app.py` only reads those small files, which is why the dashboard opens quickly.

## If someone asks...
- **Is this inflation?** No. The shops are not a random sample. DOSM's Consumer Price Index is for that.
- **Is Sarawak overcharging?** The data cannot say that. Transport, supply and quality differ.
- **Why the median, not the average?** One typing mistake of RM5,390 for onions would ruin an average.
- **What was hardest?** Noticing that about 500 shops were added in July 2025, which would have faked price changes.
- **What would you do next?** Add weather data, because it may explain sudden vegetable prices.
