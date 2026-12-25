"""Repair missing official hours and coordinates."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from crawl_official import geocode, parse_flm_hours, wayback_snapshot

FLM = Path(r"E:\business-hours-data\work\foodlovers_official.jsonl")
ASSAI = Path(r"E:\business-hours-data\work\assai_official.jsonl")


def rewrite(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def repair_flm() -> None:
    rows = [json.loads(line) for line in FLM.read_text(encoding="utf-8").splitlines() if line.strip()]
    changed = 0
    for rec in rows:
        if rec.get("skip") or rec.get("opening_hours") or not rec.get("website"):
            continue
        snap = wayback_snapshot(rec["website"])
        hours = parse_flm_hours(snap[1]) if snap else None
        rec["opening_hours"] = hours
        rec["snapshot"] = snap[0] if snap else rec.get("snapshot")
        changed += 1
        print("flm repair", rec["id"], hours, flush=True)
        time.sleep(1.0)
    if changed:
        rewrite(FLM, rows)
    print("flm repaired", changed, flush=True)


def address_queries(rec: dict) -> list[str]:
    queries = []
    name = rec.get("name")
    addr = rec.get("address") or ""
    addr_norm = re.sub(r"(\d)\.(\d{3})", r"\1\2", addr)
    city = None
    m = re.search(r"-\s*([A-Za-zÀ-ÿ' ]+?)\s+[A-Za-zÀ-ÿ' ]+\s+-\s*\d{5}-?\d{3}", addr)
    if m:
        city = m.group(1).strip()
    if name and city:
        queries.append(f"{name}, {city}, Brazil")
    if addr_norm:
        queries.append(f"{addr_norm}, Brazil")
        if city:
            street = addr_norm.split(" Jardim ")[0].split(" - ")[0]
            queries.append(f"{street}, {city}, Brazil")
    if name:
        queries.append(f"{name}, Brazil")
    # unique preserve order
    out = []
    for q in queries:
        if q not in out:
            out.append(q)
    return out


def repair_assai() -> None:
    if not ASSAI.exists():
        return
    rows = [json.loads(line) for line in ASSAI.read_text(encoding="utf-8").splitlines() if line.strip()]
    changed = 0
    for rec in rows:
        if rec.get("latitude") is not None or not rec.get("opening_hours"):
            continue
        for query in address_queries(rec):
            geo = geocode(query)
            time.sleep(1.1)
            if geo:
                rec["latitude"], rec["longitude"] = geo
                rec["geocode_query"] = query
                changed += 1
                print("assai geo", rec["id"], query, geo, flush=True)
                break
        else:
            print("assai geo fail", rec["id"], rec.get("address"), flush=True)
    rewrite(ASSAI, rows)
    print("assai geocoded", changed, flush=True)


if __name__ == "__main__":
    repair_flm()
    repair_assai()
