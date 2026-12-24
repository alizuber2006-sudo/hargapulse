"""Step 2. Clean the monthly files and load them into one DuckDB database.

    python -m hargapulse.clean            every complete month
    python -m hargapulse.clean --small    the last 6 complete months

The rules are in sql/clean_month.sql. Every row left out is counted, with a reason, in
reports/cleaning_log.csv.
"""

import argparse

import duckdb

from hargapulse.config import DATABASE, RAW, SMALL_RUN_FIRST_MONTH, months
from hargapulse.database import connect, read_sql, save_summary, save_table

NOT_RETAIL = ("Restoran Melayu", "Restoran India Muslim", "Restoran Cina", "Medan Selera",
              "Foodcourt", "Borong")  # fmt: skip

SETUP = """
-- The official list has a few broken symbols: 'b<tab>%' should be the "at least" sign and
-- 'b<tab>$' the "at most" sign, as in "at least 11 fish per kilogram".
CREATE TABLE items AS
SELECT item_code,
       replace(replace(item, 'b' || chr(9) || '%', '≥'), 'b' || chr(9) || '$', '≤') AS item, unit, item_group, item_category
FROM read_parquet('{raw}/lookup_item.parquet')
WHERE item_code > 0 AND item IS NOT NULL;

-- trim() matters: some rows say 'Pasar Basah ' with a space at the end
CREATE TABLE shops AS
SELECT premise_code, trim(premise_type) AS shop_type, trim(state) AS state,
       trim(district) AS district, trim(premise_type) NOT IN {not_retail} AS is_retail
FROM read_parquet('{raw}/lookup_premise.parquet')
WHERE premise_code > 0 AND premise_type IS NOT NULL AND state IS NOT NULL AND district IS NOT NULL;

CREATE TABLE cleaning_log (month VARCHAR, label VARCHAR, rows BIGINT);
CREATE TABLE prices (date DATE, premise_code INTEGER, item_code INTEGER, price DOUBLE,
                     is_extreme BOOLEAN);
"""


def build(con: duckdb.DuckDBPyConnection, wanted: list[str], raw=RAW) -> None:
    """Create the tables, then clean one month at a time so memory use stays low."""
    con.execute(SETUP.replace("{raw}", raw.as_posix()).replace("{not_retail}", str(NOT_RETAIL)))
    clean_month = read_sql("clean_month").replace(RAW.as_posix(), raw.as_posix())
    for month in wanted:
        con.execute(clean_month.replace("{month}", month))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--small", action="store_true", help="only the last 6 complete months")
    small = parser.parse_args().small
    wanted = months(SMALL_RUN_FIRST_MONTH) if small else months()

    DATABASE.unlink(missing_ok=True)  # always rebuilt from the downloaded files
    with connect(read_only=False) as con:
        build(con, wanted)
        log = con.sql("SELECT * FROM cleaning_log ORDER BY month, label").df()
        totals = log.groupby("label").rows.sum().astype(int)
        facts = con.sql(
            """SELECT count(*) AS rows_kept, count(DISTINCT item_code) AS items,
                      count(DISTINCT premise_code) AS shops, min(date) AS first_day,
                      max(date) AS last_day, count(*) FILTER (WHERE is_extreme) AS extreme_flagged
               FROM prices"""
        ).df().iloc[0].to_dict()  # fmt: skip
    save_table(log, "cleaning_log")
    save_summary(
        {
            "months": len(wanted),
            "raw_rows": int(totals.sum()),
            **facts,
            "extreme_percent": round(100 * facts["extreme_flagged"] / facts["rows_kept"], 4),
            "rows_left_out": totals.drop("keep").sort_values(ascending=False).to_dict(),
        },
        "cleaning_summary",
    )
    print(f"Kept {facts['rows_kept']:,} of {totals.sum():,} rows from {len(wanted)} months")


if __name__ == "__main__":
    main()
