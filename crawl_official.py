"""Collect official Food Lover's Market and Assaí hours from public pages."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from html import unescape
from pathlib import Path

RAW = Path(r"E:\business-hours-data\raw")
WORK = Path(r"E:\business-hours-data\work")
FLM_AJAX = RAW / "flm_ajax.json"
ASSAI_SITEMAP = RAW / "assai_sitemap.txt"
FLM_OUT = WORK / "foodlovers_official.jsonl"
ASSAI_OUT = WORK / "assai_official.jsonl"
UA = "BusinessHoursAtlas/1.0 (research; public store hours)"
DAY_MAP = {
    "Monday": "Mo",
    "Tuesday": "Tu",
    "Wednesday": "We",
    "Thursday": "Th",
    "Friday": "Fr",
    "Saturday": "Sa",
    "Sunday": "Su",
}
FLM_CC = {"ZA": "ZA", "NAM": "NA", "ZIM": "ZW", "NA": "NA", "ZW": "ZW"}


def fetch(url: str, data: bytes | None = None, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
    req.add_header("User-Agent", UA)
    if data:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_text(url: str, data: bytes | None = None, timeout: int = 60) -> str:
    return fetch(url, data=data, timeout=timeout).decode("utf-8", "replace")


def load_done(path: Path) -> set[str]:
    done = set()
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("id"):
            done.add(str(rec["id"]))
    return done


def append_jsonl(path: Path, rec: dict) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def wayback_snapshot(url: str) -> tuple[str, str] | None:
    q = urllib.parse.urlencode(
        {
            "url": url,
            "output": "json",
            "fl": "timestamp,original,statuscode",
            "filter": "statuscode:200",
            "to": "20261130",
            "limit": "-5",
        }
    )
    last_err = None
    for attempt in range(5):
        try:
            text = fetch_text("https://web.archive.org/cdx/search/cdx?" + q, timeout=90)
            if "Temporarily Offline" in text:
                raise RuntimeError("wayback offline")
            rows = json.loads(text)
            if not rows or len(rows) < 2:
                return None
            timestamp, original, _status = rows[-1]
            snap = f"https://web.archive.org/web/{timestamp}id_/{original}"
            html = fetch_text(snap, timeout=90)
            if "Temporarily Offline" in html:
                raise RuntimeError("wayback offline")
            return timestamp, html
        except Exception as exc:
            last_err = exc
            time.sleep(3 + attempt * 3)
    print("wayback fail", url, last_err, flush=True)
    return None


def parse_flm_hours(html: str) -> str | None:
    if "Festive season" in html:
        return None
    days = re.findall(
        r"<strong>(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)</strong>\s*"
        r"<span class=\"times\"><span>([^<]+)</span>",
        html,
    )
    if len(days) < 7:
        return None
    parts = []
    for day, raw in days:
        text = unescape(raw).strip()
        code = DAY_MAP[day]
        if re.search(r"closed", text, re.I):
            parts.append(f"{code} off")
            continue
        text = text.replace("::", ":")
        match = re.search(r"(\d{1,2}:\d{2})\s*\|\s*(\d{1,2}:\d{2})", text)
        if not match:
            return None
        parts.append(f"{code} {match.group(1)}-{match.group(2)}")
    return "; ".join(parts)


def crawl_foodlovers() -> None:
    payload = b"action=process_store_data&flm_user_latitude=-28.5&flm_user_longitude=24.7"
    stores = json.loads(fetch_text("https://foodloversmarket.co.za/wp-admin/admin-ajax.php", data=payload))
    FLM_AJAX.write_text(json.dumps(stores, ensure_ascii=False), encoding="utf-8")
    done = load_done(FLM_OUT)
    print("foodlovers stores", len(stores), "done", len(done), flush=True)
    for store in stores:
        sid = str(store.get("id"))
        if sid in done:
            continue
        if store.get("store_type") != "Store" or store.get("store_operating_state") != "Open":
            append_jsonl(FLM_OUT, {"id": sid, "skip": store.get("store_operating_state") or store.get("store_type")})
            continue
        url = store.get("permalink")
        snap = wayback_snapshot(url) if url else None
        hours = parse_flm_hours(snap[1]) if snap else None
        rec = {
            "id": sid,
            "name": unescape(store.get("title") or ""),
            "brand": "Food Lover's Market",
            "business_type": "Supermarket",
            "country_code": FLM_CC.get(store.get("country") or "", store.get("country")),
            "source_city": store.get("region"),
            "latitude": float(store["latitude"]) if store.get("latitude") else None,
            "longitude": float(store["longitude"]) if store.get("longitude") else None,
            "website": url,
            "opening_hours": hours,
            "snapshot": snap[0] if snap else None,
            "address": store.get("address"),
        }
        append_jsonl(FLM_OUT, rec)
        print("flm", sid, hours, flush=True)
        time.sleep(1.2)


def assai_urls() -> list[str]:
    text = ASSAI_SITEMAP.read_text(encoding="utf-8", errors="replace")
    urls = sorted(set(re.findall(r"https://www\.assai\.com\.br/loja/[a-z0-9-]+", text)))
    return urls


def parse_assai_hours(html: str) -> tuple[str | None, bool | None]:
    block = re.search(r'class="horario".{0,800}', html, re.I | re.S)
    text = unescape(re.sub(r"<[^>]+>", " ", block.group(0) if block else html))
    text = re.sub(r"\s+", " ", text)
    week = re.search(
        r"Segunda a S[áa]bado:\s*das\s*(\d{1,2}:\d{2})\s*[àa]s\s*(\d{1,2}:\d{2})",
        text,
        re.I,
    )
    weekday = re.search(
        r"Segunda a Sexta:\s*das\s*(\d{1,2}:\d{2})\s*[àa]s\s*(\d{1,2}:\d{2})",
        text,
        re.I,
    )
    saturday = re.search(
        r"S[áa]bados?:\s*das\s*(\d{1,2}:\d{2})\s*[àa]s\s*(\d{1,2}:\d{2})",
        text,
        re.I,
    )
    sunday = re.search(
        r"Domingos?(?: e Feriad\w*)?:\s*das\s*(\d{1,2}:\d{2})\s*[àa]s\s*(\d{1,2}:\d{2})",
        text,
        re.I,
    )
    holiday = re.search(
        r"(?<!e )Feriad\w*:\s*das\s*(\d{1,2}:\d{2})\s*[àa]s\s*(\d{1,2}:\d{2})",
        text,
        re.I,
    )
    closed_holiday = re.search(r"Feriad\w*:\s*fechad", text, re.I)
    parts = []
    if week:
        parts.append(f"Mo-Sa {week.group(1)}-{week.group(2)}")
    elif weekday:
        parts.append(f"Mo-Fr {weekday.group(1)}-{weekday.group(2)}")
        if saturday:
            parts.append(f"Sa {saturday.group(1)}-{saturday.group(2)}")
    else:
        return None, None
    if sunday:
        parts.append(f"Su {sunday.group(1)}-{sunday.group(2)}")
    holiday_open = None
    if holiday:
        parts.append(f"PH {holiday.group(1)}-{holiday.group(2)}")
        holiday_open = True
    elif closed_holiday:
        parts.append("PH off")
        holiday_open = False
    elif sunday and re.search(r"Domingos? e Feriad\w*", text, re.I):
        parts.append(f"PH {sunday.group(1)}-{sunday.group(2)}")
        holiday_open = True
    return "; ".join(parts), holiday_open


def parse_assai_address(html: str) -> tuple[str | None, str | None]:
    name = None
    m = re.search(r'<h3[^>]*class="loja-nome"[^>]*>\s*([^<]+)</h3>', html, re.I)
    if not m:
        m = re.search(r"<h3[^>]*>\s*(Assa[ií][^<]+)</h3>", html, re.I)
    if m:
        name = unescape(m.group(1)).strip()
    addr = None
    m = re.search(r'<p class="endereco">(.*?)</p>', html, re.I | re.S)
    if m:
        addr = unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
        addr = re.sub(r"\s+", " ", addr).strip()
    return name, addr


def geocode(query: str) -> tuple[float, float] | None:
    q = urllib.parse.urlencode({"q": query, "format": "json", "limit": 1})
    url = "https://nominatim.openstreetmap.org/search?" + q
    for attempt in range(4):
        try:
            raw = fetch_text(url, timeout=60)
            rows = json.loads(raw)
            if rows:
                return float(rows[0]["lat"]), float(rows[0]["lon"])
            return None
        except Exception:
            time.sleep(2 + attempt * 2)
    return None


def crawl_assai() -> None:
    urls = assai_urls()
    done = load_done(ASSAI_OUT)
    print("assai urls", len(urls), "done", len(done), flush=True)
    for url in urls:
        sid = url.rsplit("/", 1)[-1]
        if sid in done:
            continue
        snap = wayback_snapshot(url)
        hours, holiday_open = parse_assai_hours(snap[1]) if snap else (None, None)
        name, addr = parse_assai_address(snap[1]) if snap else (None, None)
        lat = lon = None
        queries = []
        if name:
            queries.append(f"{name}, Brazil")
        if addr:
            queries.append(f"{addr}, Brazil")
        for query in queries:
            geo = geocode(query)
            time.sleep(1.1)
            if geo:
                lat, lon = geo
                break
        rec = {
            "id": sid,
            "name": name or sid,
            "brand": "Assaí Atacadista",
            "business_type": "Supermarket",
            "country_code": "BR",
            "source_city": None,
            "latitude": lat,
            "longitude": lon,
            "website": url,
            "opening_hours": hours,
            "holiday_open": holiday_open,
            "snapshot": snap[0] if snap else None,
            "address": addr,
        }
        append_jsonl(ASSAI_OUT, rec)
        print("assai", sid, hours, lat, lon, flush=True)
        time.sleep(1.0)


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    crawl_foodlovers()
    crawl_assai()


if __name__ == "__main__":
    main()
