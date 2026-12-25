import json
from pathlib import Path

for path in [
    Path(r"E:\business-hours-data\work\foodlovers_official.jsonl"),
    Path(r"E:\business-hours-data\work\assai_official.jsonl"),
]:
    if not path.exists():
        print(path.name, "missing")
        continue
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    usable = [
        r
        for r in rows
        if not r.get("skip") and r.get("opening_hours") and r.get("latitude") is not None
    ]
    print(
        path.name,
        "rows",
        len(rows),
        "skip",
        sum(1 for r in rows if r.get("skip")),
        "hours",
        sum(1 for r in rows if r.get("opening_hours")),
        "coords",
        sum(1 for r in rows if r.get("latitude") is not None),
        "usable",
        len(usable),
    )
    missing = [r for r in rows if not r.get("skip") and not r.get("opening_hours")]
    print(" missing hours", len(missing), [r.get("id") for r in missing[:8]])
    nocoord = [r for r in rows if r.get("opening_hours") and r.get("latitude") is None]
    print(" missing coords", len(nocoord), [r.get("id") for r in nocoord[:8]])
