-- Clean one month of price records. clean.py runs this once per month.
-- {month} is filled in by clean.py, such as 2026-11.
--
-- Every raw row gets exactly one label:
--   'keep', or the FIRST reason that applies for leaving it out.
-- Extreme prices are kept and flagged, never deleted.

CREATE OR REPLACE TEMP TABLE labelled AS
WITH raw AS (
    SELECT
        CAST(date AS DATE)            AS date,
        CAST(premise_code AS INTEGER) AS premise_code,
        CAST(item_code AS INTEGER)    AS item_code,
        CAST(price AS DOUBLE)         AS price
    FROM read_parquet('{raw}/pricecatcher_{month}.parquet')
)
SELECT
    raw.*,
    CASE
        WHEN raw.price IS NULL OR NOT isfinite(raw.price) OR raw.price <= 0 THEN 'invalid price'
        WHEN raw.date IS NULL OR strftime(raw.date, '%Y-%m') <> '{month}'   THEN 'wrong date'
        WHEN items.item_code IS NULL                  THEN 'item code not in official list'
        WHEN shops.premise_code IS NULL               THEN 'shop code not in official list'
        WHEN items.item_group = 'MAKANAN SIAP MASAK'  THEN 'not a grocery: cooked meals'
        WHEN NOT shops.is_retail                      THEN 'not a retail shop: eating places and wholesalers'
        -- The same shop, item, day and price recorded again
        WHEN row_number() OVER (
                PARTITION BY raw.date, raw.premise_code, raw.item_code, raw.price
             ) > 1                                    THEN 'exact duplicate'
        ELSE 'keep'
    END AS label
FROM raw
LEFT JOIN items USING (item_code)      -- LEFT JOIN keeps rows with missing codes so we can count them
LEFT JOIN shops USING (premise_code);

INSERT INTO cleaning_log
SELECT '{month}' AS month, label, count(*) AS rows
FROM labelled
GROUP BY label;

-- Flag a price as extreme when BOTH are true:
--   1. it is at least double, or at most half, the item's typical price that month
--   2. it is more than 5 "normal spreads" away, so items that naturally vary are not flagged
-- The normal spread is the median absolute deviation (MAD) of the log price, times 1.4826.
INSERT INTO prices
WITH kept AS (
    SELECT date, premise_code, item_code, price, ln(price) AS log_price
    FROM labelled
    WHERE label = 'keep'
),
middle AS (
    SELECT item_code, median(log_price) AS log_median
    FROM kept
    GROUP BY item_code
),
spread AS (
    SELECT item_code, any_value(log_median) AS log_median,
           1.4826 * median(abs(log_price - log_median)) AS normal_spread
    FROM kept
    JOIN middle USING (item_code)
    GROUP BY item_code
)
SELECT
    kept.date, kept.premise_code, kept.item_code, kept.price,
    abs(log_price - log_median) >= ln(2)
        AND abs(log_price - log_median) > 5 * normal_spread AS is_extreme
FROM kept
JOIN spread USING (item_code)
ORDER BY item_code, premise_code, date;
