"""Paso 2: busca fotos nuevas en Wikimedia Commons y apunta solo las que tienen licencia libre.

- Mira la categoría de cada piedra y sus subcategorías directas.
- Una foto que sale en dos piedras distintas al mismo nivel se descarta (no sabríamos cuál es).
- Comprueba la licencia en los datos oficiales de cada archivo. Sin licencia clara = fuera.
- Guarda autor, licencia y enlace de cada foto en datos/fotos.csv.
- Las rechazadas van a datos/descartadas.csv con el motivo, para no volver a mirarlas.
- Cada foto queda para siempre en "entreno" o en "prueba" (se decide por su nombre),
  así una foto de prueba nunca se usa para entrenar.
"""
import datetime
import hashlib
import os
import re
import time
from collections import defaultdict

from comun import COMMONS_API, api, escribir_csv, leer_csv, sin_html

MAX_DIA = int(os.environ.get("IA_MAX_DIA", "800"))            # fotos nuevas por día, en total
MAX_POR_PIEDRA = int(os.environ.get("IA_MAX_POR_PIEDRA", "40"))  # fotos nuevas por piedra y día
MAX_MINUTOS = float(os.environ.get("IA_MAX_MINUTOS_RECOLECTAR", "40"))
PORCENTAJE_PRUEBA = 20

CAMPOS = ["pageid", "slug", "titulo", "url_foto", "url_pagina", "autor", "licencia",
          "url_licencia", "ancho", "alto", "grupo", "fecha"]
CAMPOS_DESC = ["pageid", "titulo", "motivo", "fecha"]

# Subcategorías que no son fotos de la piedra en sí.
SUBCAT_MALA = re.compile(
    r"jewel|jewell?ery|necklace|\brings?\b|earring|bead|art\b|artwork|sculpture|carving|stamp|coin|"
    r"logo|map|mine\b|mines\b|quarr|locality|localities|building|people|shop|drawing|diagram|"
    r"structure|model|illustration|text|book|painting|museum.*building|in fiction|in heraldry|"
    r"coat of arms|by country|by locality|by color|deposits|industry|mining",
    re.I,
)
TITULO_MALO = re.compile(r"\.(svg|gif|tiff?|webp|pdf|djvu|ogg|webm|stl)$|diagram|structure|map\b|"
                         r"logo|stamp|drawing|chart|spectrum|graph|lattice|unit cell", re.I)
MIME_OK = {"image/jpeg", "image/png"}

LICENCIA_OK = re.compile(
    r"^(cc0( 1\.0)?|cc[- ]?zero|public domain|pd|cc by( \d\.\d)?( [a-z\-]+)?|cc by-sa( \d\.\d)?( [a-z\-]+)?)$",
    re.I,
)


def es_prueba(titulo):
    h = int(hashlib.sha1(titulo.encode("utf-8")).hexdigest()[:8], 16)
    return h % 100 < PORCENTAJE_PRUEBA


def miembros(categoria, tipo):
    out, cont = [], {}
    while True:
        r = api(COMMONS_API, action="query", list="categorymembers",
                cmtitle="Category:" + categoria, cmtype=tipo, cmlimit="500", **cont)
        out += r.get("query", {}).get("categorymembers", [])
        if "continue" not in r:
            return out
        cont = r["continue"]


def licencia_valida(meta):
    """Devuelve (licencia, url) si es libre y sin restricciones; si no, (None, motivo)."""
    val = lambda k: sin_html(meta.get(k, {}).get("value", ""))
    corta = val("LicenseShortName")
    if not corta:
        return None, "sin licencia indicada"
    if re.search(r"\b(nc|nd)\b|non-?commercial|no-?deriv|fair use|copyrighted", corta, re.I):
        return None, f"licencia no libre: {corta}"
    if not LICENCIA_OK.match(corta.strip()):
        return None, f"licencia fuera de la lista: {corta}"
    if val("Restrictions"):
        return None, f"tiene restricciones: {val('Restrictions')}"
    return corta, val("LicenseUrl")


def detalles(pageids):
    r = api(COMMONS_API, action="query", pageids="|".join(map(str, pageids)), prop="imageinfo",
            iiprop="url|mime|size|extmetadata", iiurlwidth="330",
            iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Credit|Restrictions|Copyrighted")
    return r.get("query", {}).get("pages", [])


def main():
    inicio = time.time()
    hoy = datetime.date.today().isoformat()
    piedras = [p for p in leer_csv("piedras.csv") if p.get("categoria")]
    fotos = leer_csv("fotos.csv")
    descartadas = leer_csv("descartadas.csv")
    vistas = {f["pageid"] for f in fotos} | {d["pageid"] for d in descartadas}
    cat_a_slug = {p["categoria"]: p["slug"] for p in piedras}

    # 1) Qué archivos hay en la categoría de cada piedra, y a qué profundidad.
    encontrados = defaultdict(dict)  # pageid -> {slug: profundidad}
    titulos = {}
    for i, p in enumerate(piedras):
        if (time.time() - inicio) / 60 > MAX_MINUTOS * 0.6:
            print(f"Tiempo agotado listando categorías ({i} de {len(piedras)}); seguimos mañana.")
            break
        try:
            niveles = [(p["categoria"], 0)]
            for sc in miembros(p["categoria"], "subcat"):
                nombre = sc["title"].split(":", 1)[1]
                if nombre in cat_a_slug or SUBCAT_MALA.search(nombre):
                    continue  # la de otra piedra se cuenta para esa otra piedra
                niveles.append((nombre, 1))
            for cat, prof in niveles:
                for m in miembros(cat, "file"):
                    pid = str(m["pageid"])
                    titulos[pid] = m["title"]
                    prev = encontrados[pid].get(p["slug"])
                    encontrados[pid][p["slug"]] = prof if prev is None else min(prev, prof)
        except Exception as e:
            print(f"  aviso {p['slug']}: {e}")

    # 2) Cada foto debe pertenecer a una sola piedra.
    nuevas = defaultdict(list)  # slug -> [pageid]
    ambiguas = []
    for pid, sitios in encontrados.items():
        if pid in vistas:
            continue
        mejor = min(sitios.values())
        cuales = [s for s, d in sitios.items() if d == mejor]
        if len(cuales) == 1:
            nuevas[cuales[0]].append(pid)
        else:
            ambiguas.append(pid)
    for pid in ambiguas:
        descartadas.append({"pageid": pid, "titulo": titulos[pid],
                            "motivo": "sale en varias piedras", "fecha": hoy})
        vistas.add(pid)

    # 3) Reparto justo: primero un poco de cada piedra, hasta los límites del día.
    cola = []
    for slug in nuevas:
        for pid in sorted(nuevas[slug], key=int)[:MAX_POR_PIEDRA]:
            if not TITULO_MALO.search(titulos[pid]):
                cola.append((slug, pid))
            else:
                descartadas.append({"pageid": pid, "titulo": titulos[pid],
                                    "motivo": "no parece una foto de la piedra", "fecha": hoy})
    por_piedra = defaultdict(list)
    for slug, pid in cola:
        por_piedra[slug].append(pid)
    repartida = []
    while por_piedra and len(repartida) < MAX_DIA:
        for slug in list(por_piedra):
            repartida.append((slug, por_piedra[slug].pop(0)))
            if not por_piedra[slug]:
                del por_piedra[slug]
            if len(repartida) >= MAX_DIA:
                break

    # 4) Licencia y datos de cada foto, de 50 en 50.
    slug_de = dict((pid, slug) for slug, pid in repartida)
    pids = [pid for _, pid in repartida]
    aceptadas = 0
    for i in range(0, len(pids), 50):
        if (time.time() - inicio) / 60 > MAX_MINUTOS:
            print("Tiempo agotado comprobando licencias; seguimos mañana.")
            break
        try:
            paginas = detalles(pids[i:i + 50])
        except Exception as e:
            print(f"  aviso lote {i}: {e}")
            continue
        for pg in paginas:
            pid = str(pg.get("pageid"))
            titulo = pg.get("title", titulos.get(pid, ""))
            info = (pg.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata", {})
            motivo = None
            if info.get("mime") not in MIME_OK:
                motivo = f"formato {info.get('mime')}"
            elif min(info.get("width", 0), info.get("height", 0)) < 300:
                motivo = "foto demasiado pequeña"
            lic, extra = (None, None) if motivo else licencia_valida(meta)
            if not motivo and not lic:
                motivo = extra
            if motivo:
                descartadas.append({"pageid": pid, "titulo": titulo, "motivo": motivo, "fecha": hoy})
                continue
            autor = sin_html(meta.get("Artist", {}).get("value", "")) or \
                sin_html(meta.get("Credit", {}).get("value", ""))
            if not autor:
                descartadas.append({"pageid": pid, "titulo": titulo, "motivo": "sin autor", "fecha": hoy})
                continue
            fotos.append({
                "pageid": pid, "slug": slug_de[pid], "titulo": titulo,
                "url_foto": info.get("thumburl") or info.get("url"),
                "url_pagina": info.get("descriptionurl", ""), "autor": autor[:300],
                "licencia": lic, "url_licencia": extra or "",
                "ancho": info.get("width"), "alto": info.get("height"),
                "grupo": "prueba" if es_prueba(titulo) else "entreno", "fecha": hoy,
            })
            aceptadas += 1

    escribir_csv("fotos.csv", fotos, CAMPOS)
    escribir_csv("descartadas.csv", descartadas, CAMPOS_DESC)
    print(f"Fotos nuevas aceptadas hoy: {aceptadas}. Total con licencia libre: {len(fotos)}.")
    with open(os.environ.get("GITHUB_STEP_SUMMARY", os.devnull), "a") as f:
        f.write(f"- Fotos nuevas con licencia libre: **{aceptadas}** (total {len(fotos)})\n")


if __name__ == "__main__":
    main()
