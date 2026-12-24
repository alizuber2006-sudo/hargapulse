-- One-visit spikes: a price at least double (or at most half) what the SAME shop charged on the
-- visits just before AND just after, when those two visits roughly agree with each other.
-- These often look like typing or labelling slips. They are not evidence that a shop did
-- anything wrong, so the results never name a shop.

WITH visits AS (
    SELECT
        item_code, premise_code, date, price,
        lag(price)  OVER shop AS price_before,
        lead(price) OVER shop AS price_after
    FROM prices
    WHERE date >= CAST($first_day AS DATE)
    WINDOW shop AS (PARTITION BY item_code, premise_code ORDER BY date)
)
SELECT
    v.date, i.item, i.unit, s.state, s.shop_type,
    v.price_before, v.price, v.price_after,
    v.price / sqrt(v.price_before * v.price_after) AS times_usual
FROM visits AS v
JOIN items AS i USING (item_code)
JOIN shops AS s USING (premise_code)
WHERE v.price_before / v.price_after BETWEEN 0.8 AND 1.25
  AND (   v.price >= 2 * greatest(v.price_before, v.price_after)
       OR v.price <= 0.5 * least(v.price_before, v.price_after))
ORDER BY abs(ln(times_usual)) DESC, v.date, i.item, s.state;
