"""Paso 1: une cada piedra del catálogo con su categoría de Wikimedia Commons (vía Wikidata).

Resultado: datos/piedras.csv. Solo se buscan las piedras que aún no tienen categoría,
así que se puede ejecutar cada semana sin repetir trabajo. Se puede corregir a mano:
si una fila tiene estado "manual", el script no la toca.
"""
import datetime
import os
import re
import sys
import time
import unicodedata

from comun import WIKIDATA_API, api, escribir_csv, leer_csv

CAMPOS = ["slug", "nombre", "qid", "categoria", "estado"]

TIPOS_OK = {"Q7946", "Q12089225", "Q8063", "Q83437"}  # mineral, especie mineral, roca, gema
PALABRAS = re.compile(
    r"mineral|roca|piedra|gema|variedad|cuarzo|silicato|carbonato|óxido|sulfuro|sulfato|fosfato|"
    r"feldespato|granate|calcedonia|ágata|jaspe|fósil|resina|meteorito|tectita|vidrio volcánico|"
    r"rock|gem|variety|quartz|silicate|carbonate|oxide|sulfide|sulphide|sulfate|phosphate|feldspar|"
    r"garnet|chalcedony|agate|jasper|fossil|resin|meteorite|tektite|volcanic glass",
    re.I,
)


def norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def ids_de(claims, prop):
    out = set()
    for c in claims.get(prop, []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, dict) and "id" in v:
            out.add(v["id"])
    return out


def buscar(nombre):
    """Devuelve (qid, categoría) o (None, None)."""
    r = api(WIKIDATA_API, action="wbsearchentities", search=nombre, language="es",
            uselang="es", type="item", limit="7")
    candidatos = [x for x in r.get("search", [])
                  if norm(x.get("match", {}).get("text", "")) == norm(nombre)]
    if not candidatos:
        return None, None
    ids = "|".join(x["id"] for x in candidatos)
    ent = api(WIKIDATA_API, action="wbgetentities", ids=ids,
              props="claims|sitelinks|descriptions", languages="es|en").get("entities", {})
    for x in candidatos:
        e = ent.get(x["id"], {})
        claims = e.get("claims", {})
        tipos = ids_de(claims, "P31") | ids_de(claims, "P279")
        desc = " ".join(d.get("value", "") for d in e.get("descriptions", {}).values())
        if not (tipos & TIPOS_OK or PALABRAS.search(desc)):
            continue
        cat = None
        for c in claims.get("P373", []):
            cat = c.get("mainsnak", {}).get("datavalue", {}).get("value")
            if cat:
                break
        if not cat:
            sl = e.get("sitelinks", {}).get("commonswiki", {}).get("title", "")
            if sl.startswith("Category:"):
                cat = sl[len("Category:"):]
        if cat:
            return x["id"], cat
    return None, None


def main():
    catalogo = leer_csv("catalogo.csv")
    previas = {f["slug"]: f for f in leer_csv("piedras.csv")}
    limite = int(sys.argv[1]) if len(sys.argv) > 1 else 10**6
    # Las que no se encontraron se vuelven a intentar solo los lunes.
    reintentar = datetime.date.today().weekday() == 0
    # Tope de tiempo: si Wikidata va lento, se deja el resto para otro día y se entrena igual.
    fin = time.time() + 60 * float(os.environ.get("IA_MAX_MINUTOS_MAPEAR", "15"))
    filas, hechas = [], 0
    for p in catalogo:
        if time.time() > fin and limite > hechas:
            print("Se acabó el tiempo de este paso: el resto se queda como estaba.")
            limite = hechas
        vieja = previas.get(p["slug"])
        if vieja and (vieja["estado"] in ("ok", "manual", "repetida") or hechas >= limite
                      or (vieja["estado"] == "sin_categoria" and not reintentar)):
            filas.append(vieja)
            continue
        if hechas >= limite:
            filas.append({"slug": p["slug"], "nombre": p["nombre"], "estado": "pendiente"})
            continue
        hechas += 1
        qid = cat = None
        for nombre in [p["nombre"]] + [a for a in p["alias"].split("|") if a]:
            try:
                qid, cat = buscar(nombre)
            except Exception as e:  # una piedra que falla no para el resto
                print(f"  aviso {p['slug']}: {e}")
            if cat:
                break
        filas.append({"slug": p["slug"], "nombre": p["nombre"], "qid": qid or "",
                      "categoria": cat or "", "estado": "ok" if cat else "sin_categoria"})
        print(f"{p['slug']}: {cat or '-'}")
    # Si dos piedras caen en la misma categoría (p. ej. «Cuarzo rosa» en «Quartz»), las fotos
    # no sabrían a cuál ir: se queda la de nombre más corto, que suele ser la general.
    por_cat = {}
    for f in filas:
        if f.get("categoria") and f.get("estado") != "manual":
            por_cat.setdefault(f["categoria"], []).append(f)
    for grupo in por_cat.values():
        for f in sorted(grupo, key=lambda f: len(f["nombre"]))[1:]:
            print(f"  {f['slug']} comparte categoría con otra piedra: se deja sin fotos")
            f["categoria"], f["estado"] = "", "repetida"
    escribir_csv("piedras.csv", filas, CAMPOS)
    ok = sum(1 for f in filas if f.get("categoria"))
    print(f"Piedras con categoría en Commons: {ok} de {len(filas)}")


if __name__ == "__main__":
    main()
