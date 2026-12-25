"""Extract opening-hours POIs from All The Places and OpenStreetMap."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import ijson
import pyarrow as pa
import pyarrow.parquet as pq

from categories import business_type

RAW = Path(r"E:\business-hours-data\raw")
WORK = Path(r"E:\business-hours-data\work")
ATP_ZIP = RAW / "atp_regular.zip"
OSM_PARQUET = RAW / "osm_pois.parquet"

SCHEMA = pa.schema(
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
    ]
)


def _s(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        value = value[0] if value else None
        if value is None:
            return None
    text = str(value).strip()
    return text or None


def _coords(feature: dict) -> tuple[float | None, float | None]:
    geom = feature.get("geometry") or {}
    coords = geom.get("coordinates") if isinstance(geom, dict) else None
    if not coords or not isinstance(coords, (list, tuple)) or len(coords) < 2:
        return None, None
    try:
        lon = float(coords[0])
        lat = float(coords[1])
    except (TypeError, ValueError):
        return None, None
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        return None, None
    return lon, lat


def _atp_row(feature: dict) -> dict | None:
    props = feature.get("properties") or {}
    hours = _s(props.get("opening_hours"))
    if not hours:
        return None
    if _s(props.get("end_date")):
        return None
    btype = business_type(props)
    if not btype:
        return None
    lon, lat = _coords(feature)
    if lon is None:
        return None
    country = _s(props.get("addr:country"))
    if country:
        country = country.upper()
    return {
        "source": "alltheplaces",
        "source_id": _s(feature.get("id") or props.get("@place_id")),
        "name": _s(props.get("name") or props.get("brand")),
        "brand": _s(props.get("brand")),
        "business_type": btype,
        "country_code": country,
        "source_city": _s(props.get("addr:city")),
        "longitude": lon,
        "latitude": lat,
        "opening_hours": hours,
        "website": _s(props.get("website") or props.get("@source_uri")),
    }


def _write_batch(writer: pq.ParquetWriter, rows: list[dict]) -> None:
    if not rows:
        return
    table = pa.Table.from_pylist(rows, schema=SCHEMA)
    writer.write_table(table)


def _iter_features(zf: zipfile.ZipFile, name: str):
    with zf.open(name) as raw:
        head = raw.read(4096)
    stripped = head.lstrip()
    is_collection = b'"FeatureCollection"' in head or b"'FeatureCollection'" in head
    is_ndjson = stripped.startswith(b"{") and b'"FeatureCollection"' not in head and b"\n{" in head
    with zf.open(name) as raw:
        if is_ndjson:
            for line in raw:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if isinstance(obj, dict) and obj.get("type") == "Feature":
                    yield obj
            return
        if is_collection or stripped.startswith(b"{"):
            try:
                for feat in ijson.items(raw, "features.item"):
                    if isinstance(feat, dict):
                        yield feat
                return
            except Exception:
                pass
        raw.seek(0)
        try:
            obj = json.load(raw)
        except Exception:
            return
        if isinstance(obj, dict) and obj.get("type") == "FeatureCollection":
            for feat in obj.get("features") or []:
                if isinstance(feat, dict):
                    yield feat
        elif isinstance(obj, dict) and obj.get("type") == "Feature":
            yield obj
        elif isinstance(obj, list):
            for feat in obj:
                if isinstance(feat, dict):
                    yield feat


def extract_atp() -> Path:
    WORK.mkdir(parents=True, exist_ok=True)
    out = WORK / "atp_hours.parquet"
    kept = 0
    scanned = 0
    files = 0
    batch: list[dict] = []
    with zipfile.ZipFile(ATP_ZIP) as zf, pq.ParquetWriter(out, SCHEMA, compression="zstd") as writer:
        names = [
            n
            for n in zf.namelist()
            if n.lower().endswith((".geojson", ".json", ".ndjson", ".geojson.gz", ".ndjson.gz"))
            and not n.endswith("/")
        ]
        print(f"ATP zip members {len(names)} sample {names[:5]}", flush=True)
        for name in names:
            files += 1
            for feat in _iter_features(zf, name):
                scanned += 1
                row = _atp_row(feat)
                if not row:
                    continue
                batch.append(row)
                kept += 1
                if len(batch) >= 50000:
                    _write_batch(writer, batch)
                    batch = []
            if files % 200 == 0:
                print(f"ATP files {files}/{len(names)} scanned {scanned} kept {kept}", flush=True)
        _write_batch(writer, batch)
    print(f"ATP done files={files} scanned={scanned} kept={kept} -> {out}", flush=True)
    return out


def extract_osm() -> Path:
    import duckdb

    WORK.mkdir(parents=True, exist_ok=True)
    out = WORK / "osm_hours.parquet"
    con = duckdb.connect()
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{OSM_PARQUET.as_posix()}')").fetchall()]
    print("OSM columns", cols, flush=True)
    name_expr = "CAST(name[1] AS VARCHAR)" if "name" in cols else "NULL"
    brand_expr = "brand" if "brand" in cols else "NULL"
    website_expr = "website" if "website" in cols else "NULL"
    healthcare_expr = "healthcare" if "healthcare" in cols else "NULL"
    office_expr = "office" if "office" in cols else "NULL"
    leisure_expr = "leisure" if "leisure" in cols else "NULL"
    con.execute(
        f"""
        COPY (
          SELECT
            'openstreetmap' AS source,
            CAST(type AS VARCHAR) || '/' || CAST(id AS VARCHAR) AS source_id,
            {name_expr} AS name,
            {brand_expr} AS brand,
            CASE
              WHEN lower(shop) = 'supermarket' THEN 'Supermarket'
              WHEN lower(shop) = 'convenience' THEN 'Convenience'
              WHEN lower(amenity) = 'cafe' OR lower(shop) = 'coffee' THEN 'Cafe'
              WHEN lower(amenity) IN ('restaurant', 'fast_food', 'food_court') THEN 'Restaurant'
              WHEN lower(amenity) = 'pharmacy' OR lower(shop) IN ('chemist', 'pharmacy') OR lower({healthcare_expr}) = 'pharmacy' THEN 'Pharmacy'
              WHEN lower(amenity) = 'bank' THEN 'Bank'
              WHEN lower(amenity) IN ('hospital', 'clinic', 'doctors') OR lower({healthcare_expr}) IN ('hospital', 'clinic', 'doctor', 'centre', 'center') THEN 'Hospital'
              WHEN lower(shop) IN ('mall', 'department_store') THEN 'ShoppingMall'
              WHEN lower({leisure_expr}) IN ('fitness_centre', 'sports_centre') OR lower(amenity) = 'gym' THEN 'Gym'
              WHEN lower(amenity) = 'fuel' THEN 'Fuel'
              WHEN lower(amenity) = 'library' THEN 'Library'
              WHEN lower(amenity) = 'post_office' THEN 'PostOffice'
              WHEN lower(amenity) IN ('townhall', 'courthouse') OR lower({office_expr}) = 'government' THEN 'Government'
              WHEN lower(shop) IN ('hairdresser', 'beauty') THEN 'Hairdresser'
              ELSE NULL
            END AS business_type,
            NULL AS country_code,
            NULL AS source_city,
            (bbox.xmin + bbox.xmax) / 2.0 AS longitude,
            (bbox.ymin + bbox.ymax) / 2.0 AS latitude,
            opening_hours,
            {website_expr} AS website
          FROM read_parquet('{OSM_PARQUET.as_posix()}')
          WHERE opening_hours IS NOT NULL
            AND length(trim(opening_hours)) > 0
            AND (
              lower(shop) IN ('supermarket','convenience','coffee','chemist','pharmacy','mall','department_store','hairdresser','beauty')
              OR lower(amenity) IN ('cafe','restaurant','fast_food','food_court','pharmacy','bank','hospital','clinic','doctors','gym','fuel','library','post_office','townhall','courthouse')
              OR lower({leisure_expr}) IN ('fitness_centre','sports_centre')
              OR lower({healthcare_expr}) IN ('pharmacy','hospital','clinic','doctor','centre','center')
              OR lower({office_expr}) = 'government'
            )
        ) TO '{out.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """
    )
    n = con.execute(f"SELECT count(*) FROM read_parquet('{out.as_posix()}')").fetchone()[0]
    print(f"OSM kept {n} -> {out}", flush=True)
    return out


def main() -> None:
    extract_atp()
    extract_osm()


if __name__ == "__main__":
    main()
