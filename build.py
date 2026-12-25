"""Build the store hours table and city atlas."""

from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.spatial import cKDTree

from hours import parse_hours

RAW = Path(r"E:\business-hours-data\raw")
WORK = Path(r"E:\business-hours-data\work")
OUT = Path(r"E:\business-hours-data")
REPO_DATA = Path(r"D:\qu\q\social\business-hours\data")
OBSERVED = "2026-12-24"
MAX_CITY_KM = 40.0
CHUNK = 8_000
SOURCES = [WORK / "atp_hours.parquet", WORK / "osm_hours.parquet"]


def load_countries() -> dict[str, str]:
    names = {}
    path = RAW / "countryInfo.txt"
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 5:
            names[parts[0]] = parts[4]
    return names


def load_cities() -> pd.DataFrame:
    zpath = RAW / "cities15000.zip"
    with zipfile.ZipFile(zpath) as zf:
        inner = [n for n in zf.namelist() if n.endswith(".txt")][0]
        with zf.open(inner) as fh:
            rows = []
            text = (line.decode("utf-8") for line in fh)
            for parts in csv.reader(text, delimiter="\t"):
                if len(parts) < 9:
                    continue
                try:
                    rows.append(
                        {
                            "city": parts[1],
                            "latitude": float(parts[4]),
                            "longitude": float(parts[5]),
                            "country_code": parts[8],
                        }
                    )
                except ValueError:
                    continue
    return pd.DataFrame(rows)


def xyz(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    lat_r = np.radians(lat)
    lon_r = np.radians(lon)
    return np.column_stack(
        (np.cos(lat_r) * np.cos(lon_r), np.cos(lat_r) * np.sin(lon_r), np.sin(lat_r))
    )


def unique_hours() -> list[str]:
    seen: set[str] = set()
    for path in SOURCES:
        pf = pq.ParquetFile(path)
        for batch in pf.iter_batches(batch_size=CHUNK, columns=["opening_hours"]):
            for value in batch.column(0).to_pylist():
                if value:
                    seen.add(value)
        print(f"unique so far {len(seen)} after {path.name}", flush=True)
    return sorted(seen)


HOUR_FIELDS = [
    "hours_parsed",
    "hours_unknown",
    "weekly_hours",
    "overnight",
    "open_3am",
    "holiday_open",
    "monday_open",
    "monday_close",
    "monday_closed",
    "tuesday_open",
    "tuesday_close",
    "tuesday_closed",
    "wednesday_open",
    "wednesday_close",
    "wednesday_closed",
    "thursday_open",
    "thursday_close",
    "thursday_closed",
    "friday_open",
    "friday_close",
    "friday_closed",
    "saturday_open",
    "saturday_close",
    "saturday_closed",
    "sunday_open",
    "sunday_close",
    "sunday_closed",
    "opening_hours",
]


def normalize_parsed(raw: str) -> dict:
    parsed = parse_hours(raw) or {}
    row = {k: parsed.get(k) for k in HOUR_FIELDS}
    row["opening_hours"] = raw
    row["hours_parsed"] = bool(parsed.get("hours_parsed"))
    return row


STORE_SCHEMA = pa.schema(
    [
        ("source", pa.string()),
        ("source_id", pa.string()),
        ("name", pa.string()),
        ("brand", pa.string()),
        ("business_type", pa.string()),
        ("country_code", pa.string()),
        ("source_city", pa.string()),
        ("longitude", pa.float64()),
        ("latitude", pa.float64()),
        ("opening_hours", pa.string()),
        ("website", pa.string()),
        ("city", pa.string()),
        ("country", pa.string()),
        ("hours_parsed", pa.bool_()),
        ("hours_unknown", pa.bool_()),
        ("weekly_hours", pa.float64()),
        ("overnight", pa.bool_()),
        ("open_3am", pa.bool_()),
        ("holiday_open", pa.bool_()),
        ("monday_open", pa.string()),
        ("monday_close", pa.string()),
        ("monday_closed", pa.bool_()),
        ("tuesday_open", pa.string()),
        ("tuesday_close", pa.string()),
        ("tuesday_closed", pa.bool_()),
        ("wednesday_open", pa.string()),
        ("wednesday_close", pa.string()),
        ("wednesday_closed", pa.bool_()),
        ("thursday_open", pa.string()),
        ("thursday_close", pa.string()),
        ("thursday_closed", pa.bool_()),
        ("friday_open", pa.string()),
        ("friday_close", pa.string()),
        ("friday_closed", pa.bool_()),
        ("saturday_open", pa.string()),
        ("saturday_close", pa.string()),
        ("saturday_closed", pa.bool_()),
        ("sunday_open", pa.string()),
        ("sunday_close", pa.string()),
        ("sunday_closed", pa.bool_()),
        ("observed_date", pa.string()),
        ("lat_r", pa.float64()),
        ("lon_r", pa.float64()),
    ]
)


def parse_hours_table() -> Path:
    out = WORK / "hours_parsed.parquet"
    if out.exists() and out.stat().st_size > 0:
        print(f"reuse {out}", flush=True)
        return out
    values = unique_hours()
    print(f"unique opening_hours {len(values)}", flush=True)
    rows = []
    out = WORK / "hours_parsed.parquet"
    writer = None
    for i, raw in enumerate(values, 1):
        rows.append(normalize_parsed(raw))
        if len(rows) >= 20000:
            table = pa.Table.from_pylist(rows)
            if writer is None:
                writer = pq.ParquetWriter(out, table.schema, compression="zstd")
            writer.write_table(table)
            rows = []
            print(f"parsed hours {i}/{len(values)}", flush=True)
    if rows:
        table = pa.Table.from_pylist(rows)
        if writer is None:
            writer = pq.ParquetWriter(out, table.schema, compression="zstd")
        writer.write_table(table)
    if writer:
        writer.close()
    print(f"wrote {out}", flush=True)
    return out


def assign_and_write(hours_path: Path, cities: pd.DataFrame, countries: dict[str, str]) -> Path:
    tree = cKDTree(xyz(cities["latitude"].to_numpy(), cities["longitude"].to_numpy()))
    city_names = cities["city"].to_numpy()
    city_cc = cities["country_code"].to_numpy()
    hours_pf = pq.ParquetFile(hours_path)
    hour_cols = [c for c in hours_pf.schema_arrow.names if c != "opening_hours"]
    hours_map = {}
    for batch in hours_pf.iter_batches(batch_size=20000):
        cols = {name: batch.column(name).to_pylist() for name in batch.schema.names}
        for i, raw in enumerate(cols["opening_hours"]):
            hours_map[raw] = tuple(cols[name][i] for name in hour_cols)
    print(f"hours map {len(hours_map)}", flush=True)
    assigned = WORK / "stores_assigned.parquet"
    writer = None
    kept = 0
    if assigned.exists() and assigned.stat().st_size > 10_000_000:
        kept = pq.ParquetFile(assigned).metadata.num_rows
        print(f"reuse {assigned} rows {kept}", flush=True)
    else:
      for path in SOURCES:
        pf = pq.ParquetFile(path)
        for batch in pf.iter_batches(batch_size=CHUNK):
            chunk = batch.to_pandas()
            chunk = chunk[np.isfinite(chunk["latitude"]) & np.isfinite(chunk["longitude"])].copy()
            if chunk.empty:
                continue
            chunk["country_code"] = chunk["country_code"].astype("string")
            pts = xyz(chunk["latitude"].to_numpy(), chunk["longitude"].to_numpy())
            dist, idx = tree.query(pts, k=1, workers=-1)
            km = 2 * 6371.0 * np.arcsin(np.clip(dist / 2.0, 0, 1))
            near = km <= MAX_CITY_KM
            source_city = chunk["source_city"].to_numpy()
            chunk["city"] = np.where(near, city_names[idx], source_city)
            geo_cc = np.where(near, city_cc[idx], None)
            cc = chunk["country_code"].astype("string")
            bad = cc.isna() | (cc.str.len() != 2)
            chunk.loc[bad, "country_code"] = pd.Series(geo_cc, index=chunk.index)[bad]
            chunk["country"] = chunk["country_code"].map(countries).fillna(chunk["country_code"])
            parsed_rows = [hours_map.get(raw) for raw in chunk["opening_hours"].tolist()]
            parsed = pd.DataFrame(parsed_rows, columns=hour_cols)
            chunk = pd.concat([chunk.reset_index(drop=True), parsed], axis=1)
            chunk["observed_date"] = OBSERVED
            chunk["hours_parsed"] = chunk["hours_parsed"].fillna(False)
            chunk["lat_r"] = chunk["latitude"].round(4)
            chunk["lon_r"] = chunk["longitude"].round(4)
            for field in STORE_SCHEMA:
                if field.name not in chunk.columns:
                    chunk[field.name] = None
            table = pa.Table.from_pandas(chunk[STORE_SCHEMA.names], schema=STORE_SCHEMA, preserve_index=False)
            if writer is None:
                writer = pq.ParquetWriter(assigned, STORE_SCHEMA, compression="zstd")
            writer.write_table(table)
            kept += len(chunk)
            print(f"assigned {kept} from {path.name}", flush=True)
    if writer:
        writer.close()

    from dedupe import build_keep_ids, write_stores

    keep = build_keep_ids()
    write_stores(keep)
    out = OUT / "stores.parquet"
    print(f"deduped {kept} -> {len(keep)}", flush=True)
    return out


def city_atlas(stores: Path) -> dict:
    tmp = WORK / "duckdb_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='768MB'")
    con.execute("SET threads=2")
    con.execute(f"SET temp_directory='{tmp.as_posix()}'")
    stores_p = stores.as_posix()
    city = con.execute(
        f"""
        SELECT
          country,
          city,
          count(*) AS stores,
          count(DISTINCT business_type) AS business_types,
          median(weekly_hours) AS median_weekly_hours,
          median(monday_open_min) AS median_monday_open_min,
          median(CASE WHEN monday_open_min BETWEEN 240 AND 720 THEN monday_open_min END) AS median_wake_min,
          median(monday_close_min) AS median_monday_close_min,
          avg(CASE WHEN sunday_closed THEN 1.0 ELSE 0.0 END) AS sunday_closed_share,
          avg(CASE WHEN overnight THEN 1.0 ELSE 0.0 END) AS overnight_share,
          avg(CASE WHEN open_3am THEN 1.0 ELSE 0.0 END) AS open_3am_share,
          count(holiday_open) AS holiday_known,
          avg(CASE WHEN holiday_open THEN 1.0 WHEN holiday_open = FALSE THEN 0.0 END) AS holiday_open_share,
          sum(CASE WHEN business_type = 'Convenience' THEN 1 ELSE 0 END) AS convenience_n,
          sum(CASE WHEN business_type = 'Pharmacy' THEN 1 ELSE 0 END) AS pharmacy_n,
          sum(CASE WHEN business_type = 'Fuel' THEN 1 ELSE 0 END) AS fuel_n,
          sum(CASE WHEN business_type IN ('Convenience','Pharmacy','Fuel','Supermarket') THEN 1 ELSE 0 END) AS basic_stores,
          avg(CASE WHEN business_type IN ('Convenience','Pharmacy','Fuel','Supermarket') AND open_3am THEN 1.0
                   WHEN business_type IN ('Convenience','Pharmacy','Fuel','Supermarket') THEN 0.0 END) AS basic_open_3am_share
        FROM (
          SELECT
            *,
            CASE
              WHEN monday_open IS NULL THEN NULL
              WHEN monday_open = '24:00' THEN 1440
              ELSE CAST(substr(monday_open, 1, 2) AS INTEGER) * 60 + CAST(substr(monday_open, 4, 2) AS INTEGER)
            END AS monday_open_min,
            CASE
              WHEN monday_close IS NULL THEN NULL
              WHEN monday_close LIKE '%+1' THEN 1440 + CAST(substr(monday_close, 1, 2) AS INTEGER) * 60 + CAST(substr(monday_close, 4, 2) AS INTEGER)
              WHEN monday_close = '24:00' THEN 1440
              ELSE CAST(substr(monday_close, 1, 2) AS INTEGER) * 60 + CAST(substr(monday_close, 4, 2) AS INTEGER)
            END AS monday_close_min
          FROM read_parquet('{stores_p}')
          WHERE hours_parsed AND city IS NOT NULL AND country IS NOT NULL
        )
        GROUP BY country, city
        """
    ).df()

    def fmt_open(m):
        if pd.isna(m):
            return None
        m = int(round(m))
        return f"{m // 60:02d}:{m % 60:02d}"

    def fmt_close(m):
        if pd.isna(m):
            return None
        m = int(round(m))
        if m == 1440:
            return "24:00"
        if m > 1440:
            extra = m - 1440
            return f"{extra // 60:02d}:{extra % 60:02d}+1"
        return f"{m // 60:02d}:{m % 60:02d}"

    city["median_monday_open"] = city["median_monday_open_min"].map(fmt_open)
    city["median_wake"] = city["median_wake_min"].map(fmt_open)
    city["median_monday_close"] = city["median_monday_close_min"].map(fmt_close)
    city.to_parquet(OUT / "cities.parquet", index=False)
    REPO_DATA.mkdir(parents=True, exist_ok=True)
    city.to_csv(REPO_DATA / "cities.csv", index=False)
    print(f"wrote cities {len(city)}", flush=True)

    ranked = city[city["stores"] >= 200].copy()
    summary = {
        "observed_date": OBSERVED,
        "stores": int(con.execute(f"SELECT count(*) FROM read_parquet('{stores_p}')").fetchone()[0]),
        "stores_parsed": int(
            con.execute(f"SELECT count(*) FROM read_parquet('{stores_p}') WHERE hours_parsed").fetchone()[0]
        ),
        "stores_with_city": int(
            con.execute(
                f"SELECT count(*) FROM read_parquet('{stores_p}') WHERE hours_parsed AND city IS NOT NULL AND country IS NOT NULL"
            ).fetchone()[0]
        ),
        "cities": int(len(city)),
        "cities_ranked": int(len(ranked)),
        "countries": int(
            con.execute(
                f"SELECT count(DISTINCT country) FROM read_parquet('{stores_p}') WHERE country IS NOT NULL"
            ).fetchone()[0]
        ),
        "sources": dict(con.execute(f"SELECT source, count(*) FROM read_parquet('{stores_p}') GROUP BY 1").fetchall()),
        "business_types": dict(
            con.execute(f"SELECT business_type, count(*) FROM read_parquet('{stores_p}') GROUP BY 1").fetchall()
        ),
        "earliest_monday_open": ranked.dropna(subset=["median_wake_min"]).nsmallest(15, "median_wake_min")[
            ["country", "city", "stores", "median_wake"]
        ].to_dict("records"),
        "latest_monday_close": ranked.nlargest(15, "median_monday_close_min")[
            ["country", "city", "stores", "median_monday_close"]
        ].to_dict("records"),
        "sunday_quiet": ranked.nlargest(15, "sunday_closed_share")[
            ["country", "city", "stores", "sunday_closed_share"]
        ].to_dict("records"),
        "open_3am_basic": ranked[ranked["basic_stores"].fillna(0) >= 40]
        .nlargest(15, "basic_open_3am_share")[["country", "city", "basic_stores", "basic_open_3am_share"]]
        .to_dict("records"),
    }
    (OUT / "status.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (REPO_DATA / "status.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    sample = con.execute(f"SELECT * FROM read_parquet('{stores_p}') USING SAMPLE 2000").df()
    sample.to_csv(REPO_DATA / "stores_sample.csv", index=False)
    print(
        json.dumps({k: summary[k] for k in ["stores", "stores_parsed", "cities", "countries"]}, ensure_ascii=False),
        flush=True,
    )
    return summary


def build() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    REPO_DATA.mkdir(parents=True, exist_ok=True)
    countries = load_countries()
    cities = load_cities()
    print(f"geonames cities {len(cities)} countries {len(countries)}", flush=True)
    hours_path = parse_hours_table()
    stores = assign_and_write(hours_path, cities, countries)
    city_atlas(stores)


if __name__ == "__main__":
    build()
