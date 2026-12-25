"""Merge official Food Lover's Market and Assaí rows into the store table."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.spatial import cKDTree

from build import MAX_CITY_KM, load_cities, load_countries, normalize_parsed, xyz
from dedupe import OUT_SCHEMA

STORES = Path(r"E:\business-hours-data\stores.parquet")
TMP = Path(r"E:\business-hours-data\work\stores_with_official.parquet")
BACKUP = Path(r"E:\business-hours-data\work\stores_before_official.parquet")
FLM = Path(r"E:\business-hours-data\work\foodlovers_official.jsonl")
ASSAI = Path(r"E:\business-hours-data\work\assai_official.jsonl")
OBSERVED = "2026-12-24"
BATCH = 20000


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("skip"):
            continue
        if not rec.get("opening_hours"):
            continue
        if rec.get("latitude") is None or rec.get("longitude") is None:
            continue
        rows.append(rec)
    return rows


def official_frame(records: list[dict], source: str) -> pd.DataFrame:
    cities = load_cities()
    countries = load_countries()
    tree = cKDTree(xyz(cities["latitude"].to_numpy(), cities["longitude"].to_numpy()))
    city_names = cities["city"].to_numpy()
    city_cc = cities["country_code"].to_numpy()
    out = []
    for rec in records:
        lat = float(rec["latitude"])
        lon = float(rec["longitude"])
        dist, idx = tree.query(xyz(np.array([lat]), np.array([lon])), k=1)
        km = 2 * 6371.0 * np.arcsin(np.clip(float(dist[0]) / 2.0, 0, 1))
        near = km <= MAX_CITY_KM
        cc = rec.get("country_code")
        city = city_names[int(idx[0])] if near else rec.get("source_city")
        if near and (not cc or len(str(cc)) != 2):
            cc = city_cc[int(idx[0])]
        parsed = normalize_parsed(rec["opening_hours"])
        row = {
            "source": source,
            "source_id": str(rec["id"]),
            "name": rec.get("name"),
            "brand": rec.get("brand"),
            "business_type": rec.get("business_type") or "Supermarket",
            "country_code": cc,
            "source_city": rec.get("source_city"),
            "longitude": lon,
            "latitude": lat,
            "opening_hours": rec["opening_hours"],
            "website": rec.get("website"),
            "city": city,
            "country": countries.get(cc, cc),
            "observed_date": OBSERVED,
        }
        row.update(parsed)
        if rec.get("holiday_open") is not None:
            row["holiday_open"] = rec["holiday_open"]
        out.append(row)
    return pd.DataFrame(out)


def keys_from_frame(df: pd.DataFrame) -> set[tuple]:
    keys = set()
    for rec in df.itertuples(index=False):
        keys.add((rec.business_type, round(float(rec.latitude), 4), round(float(rec.longitude), 4)))
    return keys


def main() -> None:
    records = []
    flm = load_jsonl(FLM)
    assai = load_jsonl(ASSAI)
    print("usable flm", len(flm), "assai", len(assai), flush=True)
    frames = []
    if flm:
        frames.append(official_frame(flm, "foodloversmarket"))
    if assai:
        frames.append(official_frame(assai, "assai"))
    if not frames:
        raise SystemExit("no official rows")
    official = pd.concat(frames, ignore_index=True)
    official = official.drop_duplicates(["business_type", "latitude", "longitude"], keep="first")
    drop_keys = keys_from_frame(official)
    print("official rows", len(official), flush=True)

    pf = pq.ParquetFile(STORES)
    if TMP.exists():
        TMP.unlink()
    writer = pq.ParquetWriter(TMP, OUT_SCHEMA, compression="zstd")
    kept = 0
    dropped = 0
    for batch in pf.iter_batches(batch_size=BATCH):
        df = batch.to_pandas()
        mask = []
        for rec in df.itertuples(index=False):
            key = (rec.business_type, round(float(rec.latitude), 4), round(float(rec.longitude), 4))
            mask.append(key not in drop_keys)
        keep_df = df.loc[mask]
        dropped += int((~pd.Series(mask)).sum())
        table = pa.Table.from_pandas(keep_df[OUT_SCHEMA.names], schema=OUT_SCHEMA, preserve_index=False)
        writer.write_table(table)
        kept += len(keep_df)
        print(f"kept {kept} dropped {dropped}", flush=True)
    official_table = pa.Table.from_pandas(official[OUT_SCHEMA.names], schema=OUT_SCHEMA, preserve_index=False)
    writer.write_table(official_table)
    writer.close()
    if BACKUP.exists():
        BACKUP.unlink()
    STORES.replace(BACKUP)
    TMP.replace(STORES)
    print("merged", kept + len(official), "dropped overlap", dropped, flush=True)


if __name__ == "__main__":
    main()
