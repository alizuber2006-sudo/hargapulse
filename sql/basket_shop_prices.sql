-- The typical price of each basket item in each shop during the basket period.
-- One row per shop and item, so every shop counts once however often it was visited.

SELECT
    p.item_code,
    p.premise_code,
    s.state,
    s.district,
    s.shop_type,
    median(p.price) AS price,
    count(*)        AS visits
FROM prices AS p
JOIN tracked AS t ON t.item_code = p.item_code AND t.in_basket = 1
JOIN shops   AS s ON s.premise_code = p.premise_code
WHERE p.date BETWEEN CAST($first_day AS DATE) AND CAST($last_day AS DATE)
  AND NOT ($skip_extreme AND p.is_extreme)   -- only true for the check without flagged prices
GROUP BY p.item_code, p.premise_code, s.state, s.district, s.shop_type
ORDER BY p.premise_code, p.item_code;
