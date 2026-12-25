import json
import urllib.parse
import urllib.request

queries = [
    "Assaí Bangu, Rio de Janeiro, Brazil",
    "Rua Francisco Real 2050, Rio de Janeiro, Brazil",
    "Assai Bangu",
]
for q in queries:
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": q, "format": "json", "limit": 1}
    )
    req = urllib.request.Request(url, headers={"User-Agent": "BusinessHoursAtlas/1.0 (research; public store hours)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            print("OK", q, raw[:300])
    except Exception as exc:
        print("ERR", q, type(exc).__name__, exc)
