import json
from pathlib import Path

from crawl_official import geocode, parse_assai_address

# last crawl line may not exist yet; geocode the first store name
print("name", geocode("Assaí Acrissul, Brazil"))
print("plain", geocode("Assai Acrissul"))
p = Path(r"E:\business-hours-data\work\assai_official.jsonl")
if p.exists():
    rec = json.loads(p.read_text(encoding="utf-8").splitlines()[0])
    print(rec)
    if rec.get("address"):
        print("addr", geocode(rec["address"] + ", Brazil"))
