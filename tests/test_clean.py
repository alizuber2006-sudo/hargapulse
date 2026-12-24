"""Clean a tiny made-up month and check that every row ends up where it should."""

import duckdb
import pandas as pd
import pytest

from hargapulse.clean import build

ITEMS = pd.DataFrame({
    "item_code": [-1, 1, 2, 9], "item": [None, "AYAM", "UDANG (b\t% 61 EKOR)", "NASI LEMAK"],
    "unit": [None, "1kg", "1kg", "1 pinggan"],
    "item_group": [None, "BARANGAN SEGAR", "BARANGAN SEGAR", "MAKANAN SIAP MASAK"],
    "item_category": [None, "AYAM", "BAHAN LAUT", "NASI"],
})  # fmt: skip
SHOPS = pd.DataFrame({
    "premise_code": [-1, *range(1, 22), 50], "premise": "a shop", "address": "somewhere",
    "premise_type": [None, "Pasar Basah ", *["Pasar Mini"] * 20, "Restoran Melayu"],
    "state": [None, *["Perak"] * 22], "district": [None, *["Kinta"] * 22],
})  # fmt: skip


@pytest.fixture
def con(tmp_path):
    day = "2026-11-05"
    rows = [(day, shop, 1, 10.0 + shop / 10) for shop in range(1, 21)]  # 20 normal prices
    rows += [
        (day, 1, 1, 10.1),  # exact duplicate of the first row
        (day, 21, 1, 100.0),  # ten times too high: keep, but flag
        (day, 2, 1, 0.0), (day, 3, 1, -5.0), (day, 4, 1, None), (day, 5, 1, float("nan")),
        (day, 1, 777, 5.0),  # unknown item
        (day, 888, 1, 5.0),  # unknown shop
        (day, 50, 1, 5.0),  # a restaurant
        (day, 1, 9, 5.0),  # a cooked meal
        ("2026-10-31", 1, 1, 10.0),  # belongs to another month
        (day, 1, 2, 30.0),
    ]  # fmt: skip
    month = pd.DataFrame(rows, columns=["date", "premise_code", "item_code", "price"])
    month.to_parquet(tmp_path / "pricecatcher_2026-11.parquet")
    ITEMS.to_parquet(tmp_path / "lookup_item.parquet")
    SHOPS.to_parquet(tmp_path / "lookup_premise.parquet")
    with duckdb.connect() as connection:
        build(connection, ["2026-11"], raw=tmp_path)
        yield connection


def test_every_row_is_counted_once(con):
    log = dict(con.sql("SELECT label, rows FROM cleaning_log").fetchall())
    assert log == {
        "keep": 22, "exact duplicate": 1, "invalid price": 4, "item code not in official list": 1,
        "shop code not in official list": 1, "not a grocery: cooked meals": 1,
        "not a retail shop: eating places and wholesalers": 1, "wrong date": 1,
    }  # fmt: skip
    assert con.sql("SELECT count(*) FROM prices").fetchone()[0] == log["keep"]


def test_extreme_price_is_flagged_not_deleted(con):
    assert con.sql("SELECT price FROM prices WHERE is_extreme").fetchall() == [(100.0,)]


def test_names_are_tidied(con):
    assert con.sql("SELECT item FROM items WHERE item_code = 2").fetchone()[0] == "UDANG (≥ 61 EKOR)"
    assert con.sql("SELECT shop_type FROM shops WHERE premise_code = 1").fetchone()[0] == "Pasar Basah"
