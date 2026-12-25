from pathlib import Path

from crawl_official import parse_assai_address, parse_assai_hours, parse_flm_hours

flm = Path(r"E:\business-hours-data\raw\flm_access_id.html").read_text(encoding="utf-8", errors="replace")
print("flm", parse_flm_hours(flm))
assai = Path(r"E:\business-hours-data\raw\assai_bangu_wayback.html").read_text(encoding="utf-8", errors="replace")
print("assai hours", parse_assai_hours(assai))
print("assai addr", parse_assai_address(assai))
