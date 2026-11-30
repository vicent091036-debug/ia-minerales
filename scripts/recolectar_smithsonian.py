"""Paso 2b: fotos de la colección de minerales del Smithsonian (Washington), todas CC0.

Son fotos de museo con el nombre del mineral puesto por expertos, así que las etiquetas
son muy fiables. Hace falta una clave gratuita de api.data.gov guardada como secreto
SMITHSONIAN_API_KEY en GitHub. Sin clave, este paso no hace nada.
"""
import datetime
import os
import re
import time
import unicodedata
import urllib.parse

from comun import WIKIDATA_API, api, escribir_csv, leer_csv, pedir
from recolectar import CAMPOS, CAMPOS_DESC, es_prueba

CLAVE = os.environ.get("SMITHSONIAN_API_KEY", "").strip()
SI_API = "https://api.si.edu/openaccess/api/v1.0/search"
MAX_POR_PIEDRA = int(os.environ.get("IA_MAX_POR_PIEDRA_SI", "60"))
MAX_DIA = int(os.environ.get("IA_MAX_DIA_SI", "1500"))
MAX_MINUTOS = float(os.environ.get("IA_MAX_MINUTOS_SI", "25"))


def norm(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def nombres_en(piedras):
    """Nombre en inglés de cada piedra, sacado de Wikidata (se guarda en datos/nombres_en.csv)."""
    hechos = {r["slug"]: r["nombre_en"] for r in leer_csv("nombres_en.csv")}
    faltan = [p for p in piedras if p["slug"] not in hechos and p.get("qid")]
    for i in range(0, len(faltan), 50):
        lote = faltan[i:i + 50]
        try:
            r = api(WIKIDATA_API, action="wbgetentities", ids="|".join(p["qid"] for p in lote),
                    props="labels", languages="en")
        except Exception as e:  # un lote que falla se intenta mañana
            print(f"  aviso nombres en inglés: {e}")
            continue
        for p in lote:
            hechos[p["slug"]] = r.get("entities", {}).get(p["qid"], {}).get("labels", {}) \
                .get("en", {}).get("value", "")
    escribir_csv("nombres_en.csv", [{"slug": k, "nombre_en": v} for k, v in sorted(hechos.items())],
                 ["slug", "nombre_en"])
    return hechos


def buscar(nombre, inicio):
    q = f'"{nombre}" AND unit_code:NMNHMINSCI AND online_media_type:Images'
    url = SI_API + "?" + urllib.parse.urlencode({"q": q, "rows": "100", "start": str(inicio),
                                                 "api_key": CLAVE})
    return pedir(url).get("response", {}).get("rows", [])


def titulo_encaja(titulo, nombre):
    t, n = norm(titulo), norm(nombre)
    return t == n or t.endswith(" var " + n) or t == n + "s"


def main():
    if not CLAVE:
        print("Sin clave SMITHSONIAN_API_KEY: se salta el Smithsonian.")
        return
    inicio = time.time()
    hoy = datetime.date.today().isoformat()
    piedras = [p for p in leer_csv("piedras.csv") if p.get("qid") and p.get("estado") != "repetida"]
    en = nombres_en(piedras)
    fotos = leer_csv("fotos.csv")
    descartadas = leer_csv("descartadas.csv")
    vistas = {f["pageid"] for f in fotos} | {d["pageid"] for d in descartadas}
    ya = {}
    for f in fotos:
        if f["pageid"].startswith("si:"):
            ya[f["slug"]] = ya.get(f["slug"], 0) + 1
    # Primero las piedras con menos fotos del Smithsonian.
    piedras.sort(key=lambda p: ya.get(p["slug"], 0))
    nuevas = 0
    for p in piedras:
        nombre = en.get(p["slug"])
        if not nombre or nuevas >= MAX_DIA or (time.time() - inicio) / 60 > MAX_MINUTOS:
            continue
        hoy_piedra = 0
        try:
            for pos in range(0, 500, 100):
                filas = buscar(nombre, pos)
                for fila in filas:
                    c = fila.get("content", {})
                    titulo = fila.get("title", "")
                    if not titulo_encaja(titulo, nombre):
                        continue
                    medios = c.get("descriptiveNonRepeating", {}).get("online_media", {}).get("media", [])
                    for k, m in enumerate(medios):
                        pid = f"si:{fila.get('id')}:{k}"
                        if pid in vistas or m.get("type") != "Images":
                            continue
                        vistas.add(pid)
                        acceso = (m.get("usage") or {}).get("access", "")
                        if acceso != "CC0":
                            descartadas.append({"pageid": pid, "titulo": titulo,
                                                "motivo": f"licencia Smithsonian: {acceso or 'sin indicar'}",
                                                "fecha": hoy})
                            continue
                        url = m.get("content") or m.get("thumbnail") or ""
                        if "deliveryService" in url:
                            url += "&max=400"
                        elif m.get("thumbnail"):
                            url = m["thumbnail"]
                        fotos.append({
                            "pageid": pid, "slug": p["slug"], "titulo": f"{pid} {titulo}",
                            "url_foto": url,
                            "url_pagina": c.get("descriptiveNonRepeating", {}).get("record_link", ""),
                            "autor": "Smithsonian Institution, National Museum of Natural History",
                            "licencia": "CC0", "url_licencia": "https://creativecommons.org/publicdomain/zero/1.0/",
                            "ancho": "", "alto": "", "grupo": "prueba" if es_prueba(pid) else "entreno",
                            "fecha": hoy,
                        })
                        nuevas += 1
                        hoy_piedra += 1
                    if hoy_piedra >= MAX_POR_PIEDRA:
                        break
                if len(filas) < 100 or hoy_piedra >= MAX_POR_PIEDRA:
                    break
        except Exception as e:
            print(f"  aviso {p['slug']}: {e}")
    escribir_csv("fotos.csv", fotos, CAMPOS)
    escribir_csv("descartadas.csv", descartadas, CAMPOS_DESC)
    print(f"Smithsonian: {nuevas} fotos CC0 nuevas.")
    with open(os.environ.get("GITHUB_STEP_SUMMARY", os.devnull), "a") as f:
        f.write(f"- Fotos nuevas del Smithsonian (CC0): **{nuevas}**\n")


if __name__ == "__main__":
    main()
