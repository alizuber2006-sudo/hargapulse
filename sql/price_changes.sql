-- How much did each item's price change between two years, over the same months?
--
-- The trap: the shops being recorded change over time (about 500 were added in July 2025).
-- If cheaper shops join, the overall median falls even when no shop cut its price.
-- So we work out the change twice:
--   all_shops_change  : the simple comparison, using every shop in each year
--   same_shop_change  : only shops recorded in BOTH years, each compared with itself

WITH shop_year AS (
    SELECT item_code, premise_code, year(date) AS year, median(price) AS price
    FROM prices
    WHERE year(date) IN ($year_before, $year_after)
      AND month(date) BETWEEN $first_month AND $last_month
    GROUP BY item_code, premise_code, year(date)
),
all_shops AS (
    SELECT
        item_code,
        median(price) FILTER (WHERE year = $year_before) AS price_before,
        median(price) FILTER (WHERE year = $year_after)  AS price_after,
        count(*) FILTER (WHERE year = $year_before)      AS shops_before,
        count(*) FILTER (WHERE year = $year_after)       AS shops_after
    FROM shop_year
    GROUP BY item_code
),
same_shops AS (
    SELECT
        item_code,
        count(*)                           AS matched_shops,
        median(after.price / before.price) AS ratio,
        list(after.price / before.price)   AS ratios    -- used for the confidence interval
    FROM shop_year AS before
    JOIN shop_year AS after USING (item_code, premise_code)
    WHERE before.year = $year_before AND after.year = $year_after
    GROUP BY item_code
)
SELECT
    item_code, item, unit, item_category,
    price_before, price_after, shops_before, shops_after, matched_shops,
    100 * (price_after / price_before - 1) AS all_shops_change,
    100 * (ratio - 1)                      AS same_shop_change,
    ratios
FROM all_shops
JOIN same_shops USING (item_code)
JOIN items USING (item_code)
WHERE matched_shops >= $min_matched
ORDER BY same_shop_change DESC, item_code;
