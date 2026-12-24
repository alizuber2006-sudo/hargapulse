# Rain and tomatoes: the plan, written before looking at the results

**Question:** does heavy rain in the highlands come before a rise in tomato prices?

I committed this plan, and the code that follows it, before comparing any rain with any price. I had
already seen tomato prices (they are higher before Chinese New Year) and news stories blaming rain, so
this is not a blank start. That is why the rules below are fixed.

| Choice | What I picked | Why |
|---|---|---|
| Growing area | Cameron Highlands and Lojing, which share one square of the weather map | Pahang and Kelantan [grew most of Malaysia's tomatoes in 2021](https://www.thestar.com.my/news/nation/2023/08/20/interactive-malaysias-thriving-fruits-and-vegetables) |
| Prices | Shops in Peninsular Malaysia, each compared only with itself | Sabah has its own highland farms, and shops join and leave the data |
| Rain | Weekly total from ERA5, a record by the European weather centre | One consistent record since 1991, with an open licence |
| Heavy rain | More than 90% of weeks at the same time of year, 1991 to 2020 | "Heavy" in a wet month differs from "heavy" in a dry month |
| Price before | The two weeks before the rain week | |
| **Time lags** | **1 to 2 weeks, 3 to 5 weeks, 6 to 8 weeks** | Picking and transport are hit first. Lost flowers show up later, because a tomato takes [about six to eight weeks](https://cvp.cce.cornell.edu/submission.php?id=91) from pollination to ripe |
| Season | Yearly waves in the price model, plus the weeks before festivals | Rain and prices both follow the calendar |
| Chance | Repeat the sum 5,000 times with real rain from the wrong years (1991 to 2021) | Old rain cannot have moved these prices, so it shows what luck looks like |
| Period | January 2022 to November 2026, fixed | Testing again every month until something shows up would be cheating |

**The rule:** I call it a link only if a lag still stands out (below 5%) after correcting for testing
three lags (Holm's method), and NASA's separate rain record (MERRA-2) points the same way.

**Whatever comes out is reported**, including no link. It would be "associated with", not "caused by".
None of this is used in the price forecast or its frozen test.
