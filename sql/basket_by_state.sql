-- Basket cost by state, worked out entirely in SQL.
-- basket.py does the same sum in Python and adds confidence intervals. A test checks they agree.

WITH shop_price AS (            -- 1. typical price in each shop
    SELECT p.item_code, s.state, p.premise_code, median(p.price) AS price
    FROM prices AS p
    JOIN tracked AS t ON t.item_code = p.item_code AND t.in_basket = 1
    JOIN shops   AS s ON s.premise_code = p.premise_code
    WHERE p.date BETWEEN CAST($first_day AS DATE) AND CAST($last_day AS DATE)
    GROUP BY p.item_code, s.state, p.premise_code
),
state_price AS (                -- 2. typical price in each state, and how many shops it is based on
    SELECT state, item_code, median(price) AS price, count(*) AS shops
    FROM shop_price
    GROUP BY state, item_code
),
basket AS (                     -- 3. add the items up, counting only well-covered ones
    SELECT
        state,
        count(*) FILTER (WHERE shops >= $min_shops)   AS items_covered,
        sum(price) FILTER (WHERE shops >= $min_shops) AS cost
    FROM state_price
    GROUP BY state
)
SELECT
    state,
    items_covered,
    -- A state with a missing item gets no total, so it can never look cheap by accident
    CASE WHEN items_covered = (SELECT count(*) FROM tracked WHERE in_basket = 1) THEN cost END AS cost,
    CASE WHEN items_covered = (SELECT count(*) FROM tracked WHERE in_basket = 1)
         THEN rank() OVER (PARTITION BY items_covered ORDER BY cost) END AS cheapest_rank
FROM basket
ORDER BY 3 NULLS LAST, state;
