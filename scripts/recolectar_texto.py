"""Paso 2c: fotos de variedades y nombres comerciales sin categoría propia en Wikimedia Commons.

Busca por texto el nombre en inglés entre comillas y solo acepta la foto si ese nombre aparece
en el título o en la descripción de la foto y la licencia es libre. Así no se cuelan fotos de
otra piedra. Los nombres en inglés están en datos/nombres_en_variedades.csv.
"""
import datetime
import os
import re
import time

from comun import COMMONS_API, api, escribir_csv, leer_csv, sin_html
from recolectar import (CAMPOS, CAMPOS_DESC, MIME_OK, TITULO_MALO, es_prueba, licencia_valida)

MAX_POR_PIEDRA = int(os.environ.get("IA_MAX_POR_PIEDRA_TEXTO", "120"))
MAX_DIA = int(os.environ.get("IA_MAX_DIA_TEXTO", "2500"))
MAX_MINUTOS = float(os.environ.get("IA_MAX_MINUTOS_TEXTO", "40"))


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def buscar(frase):
    r = api(COMMONS_API, action="query", list="search", srnamespace="6", srlimit="100",
            srsearch=f"{frase} filetype:bitmap", srprop="")
    return [str(x["pageid"]) for x in r.get("query", {}).get("search", [])]


def detalles(pids):
    r = api(COMMONS_API, action="query", pageids="|".join(pids), prop="imageinfo", iiprop="url|mime|size|extmetadata",
            iiurlwidth="330",
            iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Credit|Restrictions|ImageDescription|ObjectName")
    return r.get("query", {}).get("pages", [])


def main():
    inicio = time.time()
    hoy = datetime.date.today().isoformat()
    nombres = {r["slug"]: r["nombre_en"] for r in leer_csv("nombres_en_variedades.csv")}
    piedras = [p for p in leer_csv("piedras.csv") if p["slug"] in nombres and p.get("estado") == "sin_categoria"]
    fotos = leer_csv("fotos.csv")
    descartadas = leer_csv("descartadas.csv")
    vistas = {f["pageid"] for f in fotos} | {d["pageid"] for d in descartadas}
    ya = {}
    for f in fotos:
        ya[f["slug"]] = ya.get(f["slug"], 0) + 1
    piedras.sort(key=lambda p: ya.get(p["slug"], 0))  # primero las que tienen menos
    nuevas = 0
    for p in piedras:
        if nuevas >= MAX_DIA or (time.time() - inicio) / 60 > MAX_MINUTOS:
            break
        frase = nombres[p["slug"]]
        palabras = norm(frase).split()
        try:
            pids = [x for x in buscar(frase) if x not in vistas]
            hoy_piedra = 0
            for i in range(0, len(pids), 50):
                for pg in detalles(pids[i:i + 50]):
                    pid = str(pg.get("pageid"))
                    vistas.add(pid)
                    titulo = pg.get("title", "")
                    info = (pg.get("imageinfo") or [{}])[0]
                    meta = info.get("extmetadata", {})
                    texto = norm(titulo + " " + sin_html(meta.get("ImageDescription", {}).get("value", "")) +
                                 " " + sin_html(meta.get("ObjectName", {}).get("value", "")))
                    motivo = None
                    if not all(w in texto.split() or w in texto for w in palabras):
                        motivo = "las palabras del nombre no aparecen en el título ni la descripción"
                    elif TITULO_MALO.search(titulo):
                        motivo = "no parece una foto de la piedra"
                    elif info.get("mime") not in MIME_OK:
                        motivo = f"formato {info.get('mime')}"
                    elif min(info.get("width", 0), info.get("height", 0)) < 300:
                        motivo = "foto demasiado pequeña"
                    lic, extra = (None, None) if motivo else licencia_valida(meta)
                    if not motivo and not lic:
                        motivo = extra
                    autor = sin_html(meta.get("Artist", {}).get("value", "")) or \
                        sin_html(meta.get("Credit", {}).get("value", ""))
                    if not motivo and not autor:
                        motivo = "sin autor"
                    if motivo:
                        descartadas.append({"pageid": pid, "titulo": titulo, "motivo": motivo, "fecha": hoy})
                        continue
                    if hoy_piedra >= MAX_POR_PIEDRA:
                        continue
                    fotos.append({
                        "pageid": pid, "slug": p["slug"], "titulo": titulo,
                        "url_foto": info.get("thumburl") or info.get("url"),
                        "url_pagina": info.get("descriptionurl", ""), "autor": autor[:300],
                        "licencia": lic, "url_licencia": extra or "",
                        "ancho": info.get("width"), "alto": info.get("height"),
                        "grupo": "prueba" if es_prueba(titulo) else "entreno", "fecha": hoy,
                    })
                    nuevas += 1
                    hoy_piedra += 1
        except Exception as e:
            print(f"  aviso {p['slug']}: {e}")
    escribir_csv("fotos.csv", fotos, CAMPOS)
    escribir_csv("descartadas.csv", descartadas, CAMPOS_DESC)
    print(f"Variedades por texto: {nuevas} fotos nuevas.")
    with open(os.environ.get("GITHUB_STEP_SUMMARY", os.devnull), "a") as f:
        f.write(f"- Fotos nuevas de variedades (búsqueda por texto): **{nuevas}**\n")


if __name__ == "__main__":
    main()
