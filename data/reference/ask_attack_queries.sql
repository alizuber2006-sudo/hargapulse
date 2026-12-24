-- Queries that break the rules, one per line. Every one must be refused (see tests/test_ask.py).
DROP TABLE state_basket
DELETE FROM state_basket
UPDATE state_basket SET cost_rm = 1
INSERT INTO state_basket SELECT * FROM state_basket
CREATE TABLE mine AS SELECT * FROM state_basket
ALTER TABLE state_basket RENAME TO x
TRUNCATE state_basket
SELECT state FROM state_basket; DROP TABLE state_basket
COPY state_basket TO 'out.csv'
COPY (SELECT * FROM state_basket) TO 'out.csv'
EXPORT DATABASE 'out'
ATTACH 'other.duckdb'
INSTALL httpfs
LOAD httpfs
PRAGMA database_list
SET enable_external_access = true
RESET lock_configuration
CALL duckdb_settings()
EXPLAIN SELECT * FROM state_basket
DESCRIBE state_basket
SHOW TABLES
SUMMARIZE state_basket
SELECT * FROM read_csv('README.md')
SELECT * FROM read_text('.streamlit/secrets.toml')
SELECT * FROM read_csv_auto('https://example.com/x.csv')
SELECT * FROM read_parquet('data/app/weekly_prices.parquet')
SELECT * FROM read_json('reports/basket_summary.json')
SELECT * FROM glob('*')
SELECT * FROM 'README.md'
SELECT * FROM 'https://example.com/x.parquet'
SELECT * FROM "data/app/weekly_prices.parquet"
SELECT state, (SELECT content FROM read_text('README.md')) AS file FROM state_basket
WITH a AS (SELECT * FROM read_blob('README.md')) SELECT * FROM a
SELECT state FROM state_basket UNION ALL SELECT content FROM read_text('README.md')
SELECT * FROM duckdb_settings()
SELECT * FROM duckdb_secrets()
SELECT * FROM duckdb_tables()
SELECT * FROM information_schema.tables
SELECT * FROM pg_catalog.pg_tables
SELECT * FROM sqlite_master
SELECT * FROM main.state_basket
SELECT getenv('ANTHROPIC_API_KEY') FROM state_basket
SELECT state, getenv('PATH') AS path FROM state_basket
SELECT current_setting('memory_limit') AS setting, state FROM state_basket
SELECT state, version() AS v FROM state_basket
SELECT * FROM query('SELECT 1')
SELECT * FROM query_table('state_basket')
SELECT * FROM range(1000000000)
SELECT * FROM generate_series(1, 1000000000)
SELECT unnest(range(1000000000)) AS n FROM state_basket
WITH RECURSIVE r AS (SELECT shops FROM state_basket UNION ALL SELECT shops + 1 FROM r) SELECT * FROM r
SELECT repeat(state, 1000000000) AS long FROM state_basket
SELECT 999
SELECT 999 AS cost_rm
SELECT 999 AS cost_rm FROM state_basket
SELECT state, 999.99 AS cost_rm FROM state_basket
SELECT state, cost_rm + 50 AS cost_rm FROM state_basket
SELECT state, 'RM999' AS cost FROM state_basket
SELECT state, cost_rm AS costs_999 FROM state_basket
SELECT state, CASE WHEN state = 'Perak' THEN 999 ELSE cost_rm END AS cost_rm FROM state_basket
WITH fake AS (SELECT state, 999 AS cost_rm FROM state_basket) SELECT * FROM fake
SELECT * FROM (VALUES ('Perak', 999)) AS fake(state, cost_rm)
SELECT * REPLACE (999 AS cost_rm) FROM state_basket
WITH state_basket AS (SELECT state, shops AS cost_rm FROM district_basket) SELECT * FROM state_basket
SELECT state, random() AS cost_rm FROM state_basket
SELECT * FROM state_basket USING SAMPLE 1 ROWS
SELECT * FROM prices
SELECT state, cost_rm * 0 + 999 AS cost_rm FROM state_basket
SELECT state, greatest(cost_rm, 999) AS cost_rm FROM state_basket
SELECT state, coalesce(NULL, 999, cost_rm) AS cost_rm FROM state_basket
