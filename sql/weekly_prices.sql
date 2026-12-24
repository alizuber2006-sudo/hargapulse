-- Weekly typical price of each tracked item: for all of Malaysia, and for each state.
-- The window function looks back exactly 52 weeks, to find the price a year earlier.

WITH joined AS (
    SELECT item_code, week, price, state
    FROM shop_week
    JOIN shops USING (premise_code)
),
grouped AS (
    SELECT
        item_code,
        coalesce(state, 'Malaysia')  AS area,    -- the ROLLUP row without a state is the total
        week,
        median(price)                AS median_price,
        quantile_cont(price, 0.25)   AS low_price,
        quantile_cont(price, 0.75)   AS high_price,
        count(*)                     AS shops
    FROM joined
    GROUP BY GROUPING SETS ((item_code, week, state), (item_code, week))
)
SELECT
    *,
    -- RANGE counts real days, so a missing week cannot shift the comparison
    first_value(median_price) OVER (
        PARTITION BY item_code, area
        ORDER BY week
        RANGE BETWEEN INTERVAL 364 DAY PRECEDING AND INTERVAL 364 DAY PRECEDING
    ) AS price_a_year_ago
FROM grouped
WHERE shops >= 5
ORDER BY item_code, area, week;
