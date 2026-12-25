from pathlib import Path

html = Path(r"E:\business-hours-data\raw\assai_bangu_wayback.html").read_text(encoding="utf-8", errors="replace")
print("len", len(html))
for key in ["Horário", "horario", "Segunda", "funcionamento", "maps/embed", "latitude", "Bangu"]:
    print(key, html.lower().find(key.lower()))
idx = html.lower().find("segunda")
print(html[max(0, idx - 80) : idx + 200] if idx >= 0 else "no segunda")
idx = html.find("maps/embed")
print(html[idx : idx + 300] if idx >= 0 else "no maps")
