"""Prueba temporal: ver cómo vienen los minerales del Museo de Historia Natural de Londres."""
import json
import urllib.parse

from comun import pedir

BASE = "https://data.nhm.ac.uk/api/3/action/"
RES = "05ff2255-c38a-40c9-b657-4ccb55ab2feb"  # recurso «Specimens»

for filtros in ({"collectionCode": "MIN"}, {"collectionCode": "min"}, {}):
    url = BASE + "datastore_search?" + urllib.parse.urlencode(
        {"resource_id": RES, "q": "amethyst", "limit": "3", "filters": json.dumps(filtros)})
    try:
        r = pedir(url)
        res = r.get("result", {})
        print("FILTROS", filtros, "total", res.get("total"))
        for rec in res.get("records", [])[:3]:
            print(json.dumps({k: v for k, v in rec.items() if v}, ensure_ascii=False)[:1500])
    except Exception as e:
        print("FILTROS", filtros, "error", e)
