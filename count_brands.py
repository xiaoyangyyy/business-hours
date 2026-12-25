import duckdb

con = duckdb.connect()
con.execute("SET memory_limit='512MB'")
p = "E:/business-hours-data/stores.parquet"
print("countries", con.execute(f"SELECT count(DISTINCT country) FROM read_parquet('{p}') WHERE country IS NOT NULL").fetchone())
print("missing", con.execute(f"SELECT count(*) FROM read_parquet('{p}') WHERE country IS NULL OR country=''").fetchone())
print("US names", con.execute(f"SELECT country, count(*) FROM read_parquet('{p}') WHERE country_code='US' GROUP BY 1").fetchall())
print(
    "assai",
    con.execute(
        f"""
        SELECT source, count(*)
        FROM read_parquet('{p}')
        WHERE lower(coalesce(brand,'')) LIKE '%assa%'
           OR lower(coalesce(name,'')) LIKE 'assa%'
           OR lower(coalesce(name,'')) LIKE '% assai%'
        GROUP BY 1
        """
    ).fetchall(),
)
print(
    "food lovers za",
    con.execute(
        f"""
        SELECT source, count(*)
        FROM read_parquet('{p}')
        WHERE (lower(coalesce(brand,'')) LIKE '%food lover%'
           OR lower(coalesce(name,'')) LIKE '%food lover%')
          AND (country_code IN ('ZA','NA','ZW') OR country IN ('South Africa','Namibia','Zimbabwe'))
        GROUP BY 1
        """
    ).fetchall(),
)
