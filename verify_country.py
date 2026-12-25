import duckdb

con = duckdb.connect()
con.execute("SET memory_limit='512MB'")
p = "E:/business-hours-data/stores.parquet"
print(
    con.execute(
        f"""
        SELECT count(*) AS n,
               sum(CASE WHEN country IS NULL OR country = '' THEN 1 ELSE 0 END) AS missing,
               count(DISTINCT country) AS countries
        FROM read_parquet('{p}')
        """
    ).fetchall()
)
print(
    con.execute(
        f"""
        SELECT country, count(*)
        FROM read_parquet('{p}')
        WHERE country IN ('Brazil', 'United States of America', 'Russia', 'France', 'United States')
        GROUP BY 1
        ORDER BY 2 DESC
        """
    ).fetchall()
)
