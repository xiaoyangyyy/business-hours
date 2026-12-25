"""Summarize coverage gaps in the current hours atlas."""

from __future__ import annotations

import duckdb

con = duckdb.connect()
con.execute("SET memory_limit='768MB'")
p = "E:/business-hours-data/stores.parquet"

print("countries_low")
print(
    con.execute(
        f"""
        SELECT country, count(*) n
        FROM read_parquet('{p}')
        GROUP BY 1
        ORDER BY n ASC
        LIMIT 25
        """
    ).fetchall()
)
print("countries_top")
print(
    con.execute(
        f"""
        SELECT country, count(*) n
        FROM read_parquet('{p}')
        GROUP BY 1
        ORDER BY n DESC
        LIMIT 15
        """
    ).fetchall()
)
print("thin_major")
print(
    con.execute(
        f"""
        SELECT country, count(*) n
        FROM read_parquet('{p}')
        WHERE country IN ('China','India','Brazil','Nigeria','Indonesia','Mexico','Japan','South Africa','Egypt','Pakistan')
        GROUP BY 1
        ORDER BY n
        """
    ).fetchall()
)
print("source_by_type")
print(
    con.execute(
        f"""
        SELECT business_type, source, count(*) n
        FROM read_parquet('{p}')
        GROUP BY 1,2
        ORDER BY 1,2
        """
    ).fetchall()
)
print("holiday", con.execute(f"SELECT count(*) FROM read_parquet('{p}') WHERE holiday_open IS NOT NULL").fetchone())
print("unparsed", con.execute(f"SELECT count(*) FROM read_parquet('{p}') WHERE NOT hours_parsed").fetchone())
print(
    "za_food",
    con.execute(
        f"""
        SELECT count(*) FROM read_parquet('{p}')
        WHERE country = 'South Africa' AND business_type = 'Supermarket'
        """
    ).fetchone(),
)
print(
    "br_super",
    con.execute(
        f"""
        SELECT count(*) FROM read_parquet('{p}')
        WHERE country = 'Brazil' AND business_type = 'Supermarket'
        """
    ).fetchone(),
)
