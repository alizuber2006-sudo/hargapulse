-- How much did each item's price change between two periods, such as the same months in two years?
--
-- The trap: the shops being recorded change over time (about 500 were added in July 2025).
-- If cheaper shops join, the overall median falls even when no shop cut its price.
-- So we work out the change twice:
--   all_shops_change  : the simple comparison, using every shop in each period
--   same_shop_change  : only shops recorded in BOTH periods, each compared with itself

WITH shop_period AS (
    SELECT
        item_code, premise_code,
        CASE WHEN date >= CAST($after_first AS DATE) THEN 'after' ELSE 'before' END AS period,
        median(price) AS price
    FROM prices
    WHERE date BETWEEN CAST($before_first AS DATE) AND CAST($before_last AS DATE)
       OR date BETWEEN CAST($after_first AS DATE) AND CAST($after_last AS DATE)
    GROUP BY item_code, premise_code, period
),
all_shops AS (
    SELECT
        item_code,
        median(price) FILTER (WHERE period = 'before') AS price_before,
        median(price) FILTER (WHERE period = 'after')  AS price_after,
        count(*) FILTER (WHERE period = 'before')      AS shops_before,
        count(*) FILTER (WHERE period = 'after')       AS shops_after
    FROM shop_period
    GROUP BY item_code
),
same_shops AS (
    SELECT
        item_code,
        count(*)                           AS matched_shops,
        median(after.price / before.price) AS ratio,
        list(after.price / before.price)   AS ratios    -- used for the confidence interval
    FROM shop_period AS before
    JOIN shop_period AS after USING (item_code, premise_code)
    WHERE before.period = 'before' AND after.period = 'after'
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
