import pandas as pd
import pyarrow.parquet as pq

stores = pq.read_table(
    r"E:\business-hours-data\stores.parquet",
    columns=["longitude", "latitude", "country", "source", "business_type"],
).to_pandas()
fill = pd.read_parquet(r"E:\business-hours-data\work\missing_country_fill.parquet")
missing = stores["country"].isna() | (stores["country"].astype(str).str.len() == 0)
print("missing", int(missing.sum()))
unfilled_idx = fill.index[fill["country_ne"].isna()]
print("unfilled", len(unfilled_idx))
u = stores.loc[unfilled_idx]
print(u["source"].value_counts().to_string())
print("lon", u["longitude"].describe().to_string())
print("lat", u["latitude"].describe().to_string())
print(u.head(8).to_string())
print("bbox samples")
print(u.sample(min(12, len(u)), random_state=1)[["longitude", "latitude", "source", "business_type"]].to_string())
