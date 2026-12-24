"""Step 3a. Build the weekly tables that the basket, festival and forecast steps share."""

from hargapulse.config import FIRST_WEEK, REFERENCE, WEEKS_BEFORE
from hargapulse.database import connect, query, read_sql, save_table


def main() -> None:
    with connect(read_only=False) as con:
        con.execute(
            "CREATE OR REPLACE TABLE tracked AS SELECT * FROM read_csv(?)",
            [(REFERENCE / "tracked_items.csv").as_posix()],
        )
        weeks = read_sql("tracked_weekly").replace("{first_week}", FIRST_WEEK)
        con.execute(weeks.replace("{weeks_before}", WEEKS_BEFORE))
        weekly = query(con, "weekly_prices")
        con.execute("CREATE OR REPLACE TABLE weekly_prices AS SELECT * FROM weekly")
    malaysia = weekly[weekly.area == "Malaysia"].drop(columns="area")
    save_table(malaysia.round(4), "weekly_prices_malaysia")


if __name__ == "__main__":
    main()
