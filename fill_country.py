"""Fill missing country from Natural Earth polygons."""

from __future__ import annotations

import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

RAW = Path(r"E:\business-hours-data\raw")
STORES = Path(r"E:\business-hours-data\stores.parquet")
OUT = Path(r"E:\business-hours-data\work\stores_country_filled.parquet")
NE_ZIP = RAW / "ne_110m_admin_0_countries.zip"


def load_countries() -> gpd.GeoDataFrame:
    with zipfile.ZipFile(NE_ZIP) as zf:
        zf.extractall(RAW / "ne_110m")
    shp = next((RAW / "ne_110m").glob("*.shp"))
    gdf = gpd.read_file(shp)
    cols = [c for c in ["ADMIN", "NAME", "ISO_A2", "ISO_A2_EH", "geometry"] if c in gdf.columns]
    gdf = gdf[cols].copy()
    if "ISO_A2_EH" in gdf.columns:
        gdf["iso"] = gdf["ISO_A2_EH"].where(gdf["ISO_A2_EH"] != "-99", gdf.get("ISO_A2"))
    else:
        gdf["iso"] = gdf["ISO_A2"]
    gdf["country_ne"] = gdf["ADMIN"] if "ADMIN" in gdf.columns else gdf["NAME"]
    return gdf[["country_ne", "iso", "geometry"]]


def main() -> None:
    countries = load_countries()
    stores = pd.read_parquet(STORES, columns=["longitude", "latitude", "country", "country_code"])
    missing = stores["country"].isna() | (stores["country"].astype(str).str.len() == 0)
    print("missing", int(missing.sum()), "of", len(stores), flush=True)
    pts = stores.loc[missing, ["longitude", "latitude"]].copy()
    gpts = gpd.GeoDataFrame(
        pts,
        geometry=[Point(xy) for xy in zip(pts["longitude"], pts["latitude"])],
        crs="EPSG:4326",
    )
    joined = gpd.sjoin(gpts, countries, how="left", predicate="within")
    print("filled", int(joined["country_ne"].notna().sum()), flush=True)
    print(joined["country_ne"].value_counts().head(15).to_string(), flush=True)
    joined[["country_ne", "iso"]].to_parquet(Path(r"E:\business-hours-data\work\missing_country_fill.parquet"))


if __name__ == "__main__":
    main()
