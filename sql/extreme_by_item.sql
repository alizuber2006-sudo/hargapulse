-- Which items have the largest share of flagged extreme prices? (Rule: see clean_month.sql)

SELECT
    i.item, i.unit, i.item_category,
    count(*)                                               AS records,
    count(*) FILTER (WHERE p.is_extreme)                   AS flagged,
    100.0 * count(*) FILTER (WHERE p.is_extreme) / count(*) AS flagged_percent,
    rank() OVER (ORDER BY flagged_percent DESC)            AS position
FROM prices AS p
JOIN items AS i USING (item_code)
WHERE p.date >= CAST($first_day AS DATE)
GROUP BY i.item_code, i.item, i.unit, i.item_category
HAVING count(*) >= 1000
ORDER BY position, i.item;
