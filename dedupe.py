"""Deduplicate assigned stores without loading the full table."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from build import STORE_SCHEMA

WORK = Path(r"E:\business-hours-data\work")
OUT = Path(r"E:\business-hours-data")
ASSIGNED = WORK / "stores_assigned.parquet"
KEEP = WORK / "keep_ids.npy"
DB = WORK / "dedupe.sqlite"
STORES = OUT / "stores.parquet"
CHUNK = 20_000
OUT_SCHEMA = pa.schema([f for f in STORE_SCHEMA if f.name not in {"lat_r", "lon_r"}])


def build_keep_ids() -> np.ndarray:
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.execute("PRAGMA journal_mode=OFF")
    con.execute("PRAGMA synchronous=OFF")
    con.execute(
        """
        CREATE TABLE keys (
          row_id INTEGER PRIMARY KEY,
          business_type TEXT,
          lat_r REAL,
          lon_r REAL,
          source_rank INTEGER,
          parsed_rank INTEGER
        )
        """
    )
    offset = 0
    pf = pq.ParquetFile(ASSIGNED)
    for batch in pf.iter_batches(
        batch_size=CHUNK,
        columns=["business_type", "lat_r", "lon_r", "source", "hours_parsed"],
    ):
        rows = []
        btypes = batch.column(0).to_pylist()
        lats = batch.column(1).to_pylist()
        lons = batch.column(2).to_pylist()
        sources = batch.column(3).to_pylist()
        parsed = batch.column(4).to_pylist()
        for i in range(batch.num_rows):
            rows.append(
                (
                    offset + i,
                    btypes[i],
                    lats[i],
                    lons[i],
                    0 if sources[i] == "alltheplaces" else 1,
                    0 if parsed[i] else 1,
                )
            )
        con.executemany("INSERT INTO keys VALUES (?,?,?,?,?,?)", rows)
        offset += batch.num_rows
        print(f"keys {offset}", flush=True)
    con.commit()
    keep = [
        r[0]
        for r in con.execute(
            """
            SELECT row_id FROM (
              SELECT row_id,
                     row_number() OVER (
                       PARTITION BY business_type, lat_r, lon_r
                       ORDER BY source_rank, parsed_rank, row_id
                     ) AS rn
              FROM keys
            )
            WHERE rn = 1
            ORDER BY row_id
            """
        )
    ]
    con.close()
    arr = np.array(keep, dtype=np.int64)
    np.save(KEEP, arr)
    print(f"keep {len(arr)} / {offset}", flush=True)
    return arr


def write_stores(keep: np.ndarray) -> None:
    keep_arr = pa.array(keep.astype(np.int64))
    writer = pq.ParquetWriter(STORES, OUT_SCHEMA, compression="zstd")
    offset = 0
    written = 0
    pf = pq.ParquetFile(ASSIGNED)
    for batch in pf.iter_batches(batch_size=CHUNK):
        n = batch.num_rows
        ids = pa.array(np.arange(offset, offset + n, dtype=np.int64))
        mask = pc.is_in(ids, value_set=keep_arr)
        offset += n
        table = pa.Table.from_batches([batch]).filter(mask)
        if table.num_rows == 0:
            continue
        table = table.drop(["lat_r", "lon_r"])
        table = table.select(OUT_SCHEMA.names).cast(OUT_SCHEMA)
        writer.write_table(table)
        written += table.num_rows
        if written % 200000 < CHUNK:
            print(f"wrote stores {written}", flush=True)
    writer.close()
    print(f"stores {written} -> {STORES}", flush=True)


def main() -> None:
    keep = np.load(KEEP) if KEEP.exists() else build_keep_ids()
    write_stores(keep)


if __name__ == "__main__":
    main()
