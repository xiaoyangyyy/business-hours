import duckdb

con = duckdb.connect()
con.execute("SET memory_limit='512MB'")
p = "E:/business-hours-data/stores.parquet"
print(
    "china types",
    con.execute(
        f"SELECT business_type, count(*) FROM read_parquet('{p}') WHERE country='China' GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall(),
)
print(
    "missing country sample",
    con.execute(
        f"SELECT source, business_type, longitude, latitude, name FROM read_parquet('{p}') WHERE country IS NULL LIMIT 8"
    ).fetchall(),
)
print(
    "unparsed sample",
    con.execute(
        f"SELECT opening_hours, count(*) n FROM read_parquet('{p}') WHERE NOT hours_parsed GROUP BY 1 ORDER BY n DESC LIMIT 12"
    ).fetchall(),
)
print(
    "food lovers osm",
    con.execute(
        f"""
        SELECT count(*) FROM read_parquet('{p}')
        WHERE lower(coalesce(name,'')) LIKE '%food lover%' OR lower(coalesce(brand,'')) LIKE '%food lover%'
        """
    ).fetchone(),
)
