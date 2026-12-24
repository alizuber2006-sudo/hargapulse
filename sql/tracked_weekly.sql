-- One price per shop, item and week, for the items in data/reference/tracked_items.csv.
-- A shop is visited up to several times a week. Taking its median first means a shop that is
-- visited often does not count more than one visited once.

CREATE OR REPLACE TABLE shop_week AS
SELECT
    item_code,
    premise_code,
    CAST(date_trunc('week', date) AS DATE) AS week,   -- the Monday that starts the week
    median(price)                          AS price
FROM prices
JOIN tracked USING (item_code)
-- Only full weeks: the first Monday in the data, to the last Sunday
WHERE date >= DATE '{first_week}' AND date < DATE '{weeks_before}'
GROUP BY item_code, premise_code, week;
