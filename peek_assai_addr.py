from pathlib import Path
import re
from html import unescape

html = Path(r"E:\business-hours-data\raw\assai_bangu_wayback.html").read_text(encoding="utf-8", errors="replace")
idx = html.find("Horário")
print(html[idx - 1500 : idx + 200])
print("---TEXT---")
chunk = html[idx - 1500 : idx]
text = unescape(re.sub(r"<[^>]+>", "\n", chunk))
for line in text.splitlines():
    line = re.sub(r"\s+", " ", line).strip()
    if line:
        print(repr(line))
