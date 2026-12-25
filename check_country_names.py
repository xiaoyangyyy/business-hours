import duckdb

con = duckdb.connect()
con.execute("SET memory_limit='512MB'")
p = "E:/business-hours-data/stores.parquet"
print("name mismatches")
print(
    con.execute(
        f"""
        SELECT country, country_code, count(*) n
        FROM read_parquet('{p}')
        WHERE country IN (
          'United States of America','Russia','The Bahamas','Czechia',
          'Republic of Serbia','United Republic of Tanzania',
          'Democratic Republic of the Congo','Republic of the Congo',
          'Ivory Coast','East Timor','Swaziland','Macedonia',
          'Bosnia and Herzegovina','South Korea','North Korea'
        )
        GROUP BY 1,2
        ORDER BY n DESC
        """
    ).fetchall()
)
print("codes for US/RU")
print(
    con.execute(
        f"""
        SELECT country, country_code, count(*) n
        FROM read_parquet('{p}')
        WHERE country_code IN ('US','RU','CZ','KR','CD','CG','CI','TZ','BS')
        GROUP BY 1,2
        ORDER BY 2, n DESC
        """
    ).fetchall()
)
