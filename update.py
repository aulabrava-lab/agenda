#!/usr/bin/env python3
"""Actualización diaria automática.
1) Descarga las agendas oficiales con API pública (The Events Calendar) de
   turismo.sanjavier.es y deportes.sanjavier.es -> data/auto.json
2) Descarta eventos ya terminados de data/curated.json (las entradas revisadas a mano)
3) Escribe data/meta.json con la fecha de la última actualización.
Solo usa la biblioteca estándar de Python."""
import json, re, html, urllib.request, datetime, zoneinfo, os
TZ = zoneinfo.ZoneInfo("Europe/Madrid")
now = datetime.datetime.now(TZ)
today = now.date().isoformat()
FEEDS = [
 ("San Javier", "https://turismo.sanjavier.es/wp-json/tribe/events/v1/events", "Turismo San Javier (agenda oficial)"),
 ("San Javier", "https://deportes.sanjavier.es/wp-json/tribe/events/v1/events", "San Javier Deportes (agenda oficial)"),
]
FAMILY = re.compile(r"musical|infantil|cerditos|hansel|ni[ñn]os|familia|carrera del ni|papá noel|reyes|belén|taller|cuento|timón|pumba|beach soccer|tenis|torneo", re.I)
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (agenda-aulabrava)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)
def clean(t): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()
auto, status = [], []
for town, base, source in FEEDS:
    try:
        end = (now.date() + datetime.timedelta(days=120)).isoformat()
        page, got = 1, 0
        while True:
            d = get(f"{base}?per_page=50&page={page}&start_date={today}&end_date={end}")
            for e in d.get("events", []):
                st, en = e["start_date"], e["end_date"]
                tm = st[11:16] if st[11:16] != "00:00" else ""
                venue = e.get("venue") or {}
                cost = clean(e.get("cost", ""))
                title = clean(e["title"])
                desc = clean(e.get("description", ""))[:240]
                if re.search(r"entradas", desc, re.I) and not cost:
                    cost = "Entradas a la venta (el precio está en la web de venta)"
                auto.append(dict(town=town, title=title, start=st[:10], end=en[:10], time=tm,
                  place=venue.get("venue", "") if isinstance(venue, dict) else "",
                  price=cost, free=(True if re.search(r"gratuit|gratis", title+" "+cost, re.I) else (False if "Entradas a la venta" in cost else None)),
                  family=bool(FAMILY.search(title)), desc=desc, url=e["url"], source=source))
                got += 1
            if page >= int(d.get("total_pages", 1)): break
            page += 1
        status.append(dict(source=source, ok=True, count=got))
    except Exception as ex:
        status.append(dict(source=source, ok=False, error=str(ex)[:120]))
# Si una fuente falla, conserva lo que había de ella en el fichero anterior
prev = []
if os.path.exists("auto.json"):
    prev = json.load(open("auto.json")).get("items", [])
failed = {s["source"] for s in status if not s["ok"]}
auto += [p for p in prev if p["source"] in failed and p["end"] >= today]
# Evita duplicados con las entradas curadas (mismo día y título parecido)
cur = json.load(open("curated.json"))["items"]
cur = [c for c in cur if c["end"] >= today]
json.dump({"items": cur}, open("curated.json", "w"), ensure_ascii=False, indent=1)
json.dump({"items": sorted(auto, key=lambda e: (e["start"], e["time"]))}, open("auto.json", "w"), ensure_ascii=False, indent=1)
meta = dict(auto_updated=now.isoformat(timespec="minutes"), feeds=status)
old = json.load(open("meta.json")) if os.path.exists("meta.json") else {}
old.update(meta)
json.dump(old, open("meta.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(meta, ensure_ascii=False))
