"""Download public opening-hours sources to E:\\business-hours-data\\raw."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen

RAW = Path(r"E:\business-hours-data\raw")
UA = "business-hours-atlas/0.1 (research; public open data)"
# 2026-12-05 run finished on 2026-12-09, before Christmas-week hour changes.
ATP_REGULAR = {
    "run_id": "2026-12-05-13-32-33",
    "output_url": "https://alltheplaces-data.openaddresses.io/runs/2026-12-05-13-32-33/output.zip",
    "size_bytes": 3229951148,
}

SOURCES = [
    {
        "url": "https://data.openstreetmap.us/layercake/pois.parquet",
        "file": "osm_pois.parquet",
        "size": 4764650109,
    },
    {
        "url": ATP_REGULAR["output_url"],
        "file": "atp_regular.zip",
        "size": ATP_REGULAR["size_bytes"],
    },
    {
        "url": "https://download.geonames.org/export/dump/cities15000.zip",
        "file": "cities15000.zip",
        "size": None,
    },
    {
        "url": "https://download.geonames.org/export/dump/countryInfo.txt",
        "file": "countryInfo.txt",
        "size": None,
    },
]


def download(url: str, dest: Path, expected: int | None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and expected and dest.stat().st_size == expected:
        print(f"skip {dest.name}", flush=True)
        return
    if dest.exists() and expected is None and dest.stat().st_size > 0:
        print(f"skip {dest.name}", flush=True)
        return
    part = dest.with_suffix(dest.suffix + ".part")
    last_error = None
    for attempt in range(1, 16):
        cmd = [
            "curl.exe",
            "-L",
            "--fail",
            "--speed-limit",
            "20000",
            "--speed-time",
            "45",
            "-C",
            "-",
            "-A",
            UA,
            "-o",
            str(part),
            url,
        ]
        print(f"attempt {attempt} {dest.name}", flush=True)
        result = subprocess.run(cmd)
        size = part.stat().st_size if part.exists() else 0
        if result.returncode == 0 and (expected is None or size == expected):
            part.replace(dest)
            print(f"done {dest.name} {size}", flush=True)
            return
        last_error = f"curl {result.returncode} size {size}"
        print(f"retry {dest.name}: {last_error}", flush=True)
    raise RuntimeError(f"download failed {dest.name}: {last_error}")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "atp_regular.json").write_text(json.dumps(ATP_REGULAR, indent=2), encoding="utf-8")
    req = Request("https://data.alltheplaces.xyz/runs/latest.json", headers={"User-Agent": UA})
    with urlopen(req, timeout=120) as resp:
        latest = json.loads(resp.read())
    (RAW / "atp_latest.json").write_text(json.dumps(latest, indent=2), encoding="utf-8")
    print(f"using ATP regular run {ATP_REGULAR['run_id']}; latest is {latest.get('run_id')}", flush=True)
    for item in SOURCES:
        download(item["url"], RAW / item["file"], item["size"])
    print("all downloads finished", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
