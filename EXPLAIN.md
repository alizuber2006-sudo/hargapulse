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
- The same 20 items cost RM17.47 more in Sarawak than in Perak. The gap is likely to be between RM14.50 and RM20.47. Perak costs RM130.58 and Sarawak costs RM148.04.
- The cheapest state depends on the shops compared: Perak across all shops (RM130.58), but Kedah in hypermarkets and supermarkets only (RM123.25).
- The most expensive state stays the same with big shops only (RM145.10, first in 92% of tries).
- The kind of shop matters at least as much as the state. The basket costs RM125.46 in a typical hypermarket and RM148.65 in a typical small grocery shop.

**How sure am I?** Sarawak is probably, not certainly, the most expensive state. When we re-picked the shops at random 1,000 times, it came first in 68% of tries, and W.P. Putrajaya in 27%. For the cheapest state, Perak was the cheapest in 47% of tries with all shops, and Kedah in 31% with big shops only (Pulau Pinang in 37%).
<!-- /auto:basket -->

**The trap:** if an area has no chicken prices, its total looks cheap. So an area with any missing item gets no total at all.

**Bootstrap:** re-picking the shops at random 1,000 times shows how much each answer wobbles. The gap in ringgit is clear, but the exact order of the states is not. So I lead with the gap and its likely range, and say how sure I am about the most expensive state.

**Why check big shops separately?** Some states have more small shops, which usually cost more. Comparing only hypermarkets and supermarkets is a fairer check.

**The Price Map** shows the same basket every three months since 2022.

<!-- auto:time -->
From 2022 Q3 to 2026 Q3, the same basket went up in all 13 states with enough data. The typical change was +5.0%, and the biggest was in Kelantan (+7.9%).
<!-- /auto:time -->

I start from today's price in each state, then ask: "in shops recorded both then and now, how much did this item change?" That way a new shop cannot fake a change. A state turns grey when an item has fewer than 10 such shops.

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

## 4. Does heavy rain come before tomato price rises?
<!-- auto:rain -->
We found no clear link between heavy rain in the highlands and tomato prices in the next 8 weeks. Our two rain records disagree: the second one shows a rise after 1 to 2 weeks, but the main one does not.
<!-- /auto:rain -->

I looked at Cameron Highlands and Lojing, a big tomato-growing area. A week counts as "heavy" if it was wetter than 90% of weeks at the same time of year.

**The trap:** if you try enough time gaps, one will look exciting by luck. So I picked three (1 to 2, 3 to 5 and 6 to 8 weeks) and saved them in Git before looking.

**How do I know what luck looks like?** I repeated the sum 5,000 times using real rain from the wrong years. Old rain cannot have moved these prices.

**Why not just use the record that shows a link?** That would be choosing the answer I like. My rule, set in advance, was that the main record must show it.

## 5. Can we forecast?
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
2. `basket.py`, `quarters.py`, `trends.py`, `festivals.py`, `rain.py` and `forecast.py` answer one question each and save small files in `reports/`.
3. `story.py` turns the saved numbers into sentences. The dashboard, README and report all use it, so they always agree.
4. `ask.py` talks to the AI, `ask_guard.py` is the safety check, and `ask_data.py` lists the approved tables.
5. `app.py` only reads small saved files, which is why it opens quickly.

## Quick Questions
You pick one of 8 ready-made questions. Each runs a real database query, with no AI.

If I add an AI key, the page is called **Ask HargaPulse** and you can type your own question. An AI model turns it into a database query. My code checks the query, runs it and shows the answer.

- **Why not let the AI answer directly?** It could make up a number. Here it only writes the query and a sentence with blanks. The database fills the blanks.
- **How is it kept safe?** The code has a list of what is allowed: 13 small tables and a set of harmless functions. Anything else is refused, even if the AI is tricked into writing it.
- **How good is it?** <!-- auto:ask -->**AI score: not measured**, because no API key has been used yet. The code refused 70 of 70 rule-breaking queries.<!-- /auto:ask -->

## My Basket
You pick items, amounts and a state. The page multiplies each typical price by the amount and adds it up for every state. If a state has too few shops for one of your items, it gets no total. These are typical prices, not a quote.

## How it updates itself
On the 5th of each month, GitHub downloads the new month, rebuilds everything and runs the tests. If a test fails, it stops. If all pass, it opens a pull request, and nothing goes live until I merge it.

## If someone asks...
- **Is this inflation?** No. The shops are not a random sample. DOSM's Consumer Price Index is for that.
- **Is Sarawak overcharging?** The data cannot say that. Its typical prices are probably the highest, but transport, supply and quality differ.
- **Why the median, not the average?** One typing mistake of RM5,390 for onions would ruin an average.
- **What was hardest?** Noticing that about 500 shops were added in July 2025, which would have faked price changes.
- **What would you do next?** Get real farm harvest figures, because the rain records are only estimates and did not agree.
