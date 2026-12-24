"""Step 7. Save the small files the dashboard needs, so it opens fast and needs no database."""

import json

import requests

from hargapulse.config import APP_DATA, MAP_URL
from hargapulse.database import connect


def save_weekly_prices() -> None:
    with connect() as con:
        weekly = con.sql(
            """SELECT item_code, area, week, median_price, low_price, high_price, shops
               FROM weekly_prices ORDER BY item_code, area, week"""
        ).df()
    prices = ["median_price", "low_price", "high_price"]
    weekly[prices] = weekly[prices].round(3).astype("float32")
    weekly["area"] = weekly.area.astype("category")
    weekly[["item_code", "shops"]] = weekly[["item_code", "shops"]].astype("int16")
    weekly.to_parquet(APP_DATA / "weekly_prices.parquet", index=False, compression="zstd")


def save_map() -> None:
    """Save the state borders with fewer decimals (about 1 km), so the map draws fast."""
    target = APP_DATA / "states.geojson"
    if target.exists():
        return
    borders = requests.get(MAP_URL, timeout=60)
    borders.raise_for_status()

    def shorten(ring: list) -> list:
        points = [[round(x, 2), round(y, 2)] for x, y in ring]
        return [p for n, p in enumerate(points) if n == 0 or p != points[n - 1]]

    features = []
    for feature in borders.json()["features"]:
        polygons = [[shorten(ring) for ring in polygon] for polygon in feature["geometry"]["coordinates"]]
        polygons = [polygon for polygon in polygons if len(polygon[0]) >= 4]  # drop tiny specks
        features.append({"type": "Feature", "properties": {"state": feature["properties"]["state"]},
                         "geometry": {"type": "MultiPolygon", "coordinates": polygons}})  # fmt: skip
    text = json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":"))
    target.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    APP_DATA.mkdir(parents=True, exist_ok=True)
    save_weekly_prices()
    save_map()


if __name__ == "__main__":
    main()
