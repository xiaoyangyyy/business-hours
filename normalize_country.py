"""Normalize country names from ISO country_code using GeoNames."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

STORES = Path(r"E:\business-hours-data\stores.parquet")
TMP = Path(r"E:\business-hours-data\work\stores_country_normalized.parquet")
BACKUP = Path(r"E:\business-hours-data\work\stores_before_country_normalize.parquet")
INFO = Path(r"E:\business-hours-data\raw\countryInfo.txt")
BATCH = 20000


def load_names() -> dict[str, str]:
    names = {}
    for line in INFO.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 5:
            names[parts[0]] = parts[4]
    return names


def main() -> None:
    names = load_names()
    pf = pq.ParquetFile(STORES)
    schema = pf.schema_arrow
    if TMP.exists():
        TMP.unlink()
    writer = pq.ParquetWriter(TMP, schema, compression="zstd")
    changed = 0
    seen = 0
    for batch in pf.iter_batches(batch_size=BATCH):
        table = pa.Table.from_batches([batch], schema=schema)
        country = table.column("country").to_pylist()
        codes = table.column("country_code").to_pylist()
        dirty = False
        for i, code in enumerate(codes):
            if not code or len(str(code)) != 2:
                continue
            name = names.get(str(code).upper())
            if name and country[i] != name:
                country[i] = name
                dirty = True
                changed += 1
        if dirty:
            arrays = []
            for field in schema.names:
                if field == "country":
                    arrays.append(pa.array(country, type=pa.string()))
                else:
                    arrays.append(table.column(field))
            table = pa.Table.from_arrays(arrays, schema=schema)
        writer.write_table(table)
        seen += table.num_rows
        print(f"wrote {seen} renamed {changed}", flush=True)
    writer.close()
    if BACKUP.exists():
        BACKUP.unlink()
    STORES.replace(BACKUP)
    TMP.replace(STORES)
    print("done renamed", changed, flush=True)


if __name__ == "__main__":
    main()
