import duckdb

con = duckdb.connect()
con.execute("SET memory_limit='512MB'")
p = "E:/business-hours-data/stores.parquet"
rows = con.execute(
    f"""
    SELECT name, brand, city, latitude, longitude, opening_hours, source
    FROM read_parquet('{p}')
    WHERE lower(coalesce(brand,'')) LIKE '%assa%'
       OR lower(coalesce(name,'')) LIKE 'assaí%'
       OR lower(coalesce(name,'')) LIKE 'assai%'
    """
).fetchall()
print("n", len(rows))
for row in rows[:15]:
    print(row)
