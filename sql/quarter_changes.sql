-- How did each basket item's price in each quarter compare with the main basket period?
--
-- Shops join and leave the data all the time. So a shop only counts in a quarter if it was ALSO
-- recorded in the basket period, and it is compared only with itself. A new expensive shop then
-- cannot make a state look as if its prices went up.

WITH shop_quarter AS (
    SELECT p.item_code, p.premise_code, CAST(date_trunc('quarter', p.date) AS DATE) AS quarter,
           median(p.price) AS price
    FROM prices AS p
    JOIN tracked AS t ON t.item_code = p.item_code AND t.in_basket = 1
    WHERE p.date <= CAST($last_quarter_day AS DATE)
    GROUP BY ALL
),
shop_now AS (
    SELECT p.item_code, p.premise_code, median(p.price) AS price
    FROM prices AS p
    JOIN tracked AS t ON t.item_code = p.item_code AND t.in_basket = 1
    WHERE p.date BETWEEN CAST($first_day AS DATE) AND CAST($last_day AS DATE)
    GROUP BY ALL
)
SELECT
    s.state, q.quarter, q.item_code,
    count(*)                    AS same_shops,
    median(q.price / n.price)   AS ratio      -- 0.9 means 10% cheaper than in the basket period
FROM shop_quarter AS q
JOIN shop_now     AS n USING (item_code, premise_code)
JOIN shops        AS s USING (premise_code)
GROUP BY ALL
ORDER BY s.state, q.quarter, q.item_code;
