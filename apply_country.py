"""Write Natural Earth country back onto stores missing country."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

STORES = Path(r"E:\business-hours-data\stores.parquet")
FILL = Path(r"E:\business-hours-data\work\missing_country_fill.parquet")
TMP = Path(r"E:\business-hours-data\work\stores_country_filled.parquet")
BACKUP = Path(r"E:\business-hours-data\work\stores_before_country_fill.parquet")
BATCH = 20000


def main() -> None:
    fill = pq.read_table(FILL)
    idx = fill.column("__index_level_0__").to_pylist()
    countries = fill.column("country_ne").to_pylist()
    isos = fill.column("iso").to_pylist()
    country_map = {i: c for i, c in zip(idx, countries) if c}
    iso_map = {i: c for i, c in zip(idx, isos) if c}
    print("fill rows", len(country_map), flush=True)

    pf = pq.ParquetFile(STORES)
    schema = pf.schema_arrow
    if TMP.exists():
        TMP.unlink()
    writer = pq.ParquetWriter(TMP, schema, compression="zstd")
    filled = 0
    seen = 0
    offset = 0
    for batch in pf.iter_batches(batch_size=BATCH):
        table = pa.Table.from_batches([batch], schema=schema)
        country = table.column("country").to_pylist()
        country_code = table.column("country_code").to_pylist()
        changed = False
        for i in range(table.num_rows):
            row_id = offset + i
            if country[i] not in (None, "") or row_id not in country_map:
                continue
            country[i] = country_map[row_id]
            cc = country_code[i]
            if (cc is None or len(str(cc)) != 2) and row_id in iso_map:
                country_code[i] = iso_map[row_id]
            changed = True
            filled += 1
        if changed:
            arrays = []
            for name in schema.names:
                if name == "country":
                    arrays.append(pa.array(country, type=pa.string()))
                elif name == "country_code":
                    arrays.append(pa.array(country_code, type=pa.string()))
                else:
                    arrays.append(table.column(name))
            table = pa.Table.from_arrays(arrays, schema=schema)
        writer.write_table(table)
        seen += table.num_rows
        offset += table.num_rows
        print(f"wrote {seen} filled {filled}", flush=True)
    writer.close()
    if BACKUP.exists():
        BACKUP.unlink()
    STORES.replace(BACKUP)
    TMP.replace(STORES)
    print("done filled", filled, "backup", BACKUP, flush=True)


if __name__ == "__main__":
    main()
