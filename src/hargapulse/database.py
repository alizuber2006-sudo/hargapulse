"""Small helpers for the database and for saving results."""

import json
from datetime import date

import duckdb
import pandas as pd

from hargapulse.config import DATABASE, RAW, REPORTS, SQL


def connect(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(DATABASE), read_only=read_only)
    con.sql("SET memory_limit = '6GB'")  # leaves room for other programs on a 16 GB laptop
    con.sql("SET enable_progress_bar = false")
    return con


def read_sql(name: str) -> str:
    """Read a query from the sql/ folder. {raw} becomes the folder of downloaded files."""
    return (SQL / f"{name}.sql").read_text(encoding="utf-8").replace("{raw}", RAW.as_posix())


def query(con: duckdb.DuckDBPyConnection, name: str, **values) -> pd.DataFrame:
    """Run one saved query. Values such as $first_day are filled in safely by DuckDB."""
    return con.execute(read_sql(name), values or None).df()


def save_table(table: pd.DataFrame, name: str) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    table.to_csv(REPORTS / f"{name}.csv", index=False, encoding="utf-8", lineterminator="\n")


def save_summary(values: dict, name: str) -> None:
    """Save headline numbers. Everything quoted in the documents comes from these files."""
    REPORTS.mkdir(parents=True, exist_ok=True)

    def plain(value):
        if isinstance(value, (date, pd.Timestamp)):
            return str(value)[:10]
        return value.item() if hasattr(value, "item") else str(value)

    text = json.dumps(values, indent=2, ensure_ascii=False, default=plain)
    (REPORTS / f"{name}.json").write_text(text + "\n", encoding="utf-8", newline="\n")
