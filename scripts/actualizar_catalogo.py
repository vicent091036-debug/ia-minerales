"""Paso 0: trae el catálogo de piedras más reciente desde el repo privado de la app.

Necesita el secreto CATALOGO_TOKEN (un token de GitHub de solo lectura). Sin él se usa
la copia que ya hay en datos/catalogo.csv. Las piedras nuevas se buscan en Commons al
día siguiente y entran en el modelo en cuanto tienen fotos suficientes.
"""
import base64
import csv
import json
import os
import urllib.parse
import urllib.request

from comun import DATOS, leer_csv

TOKEN = os.environ.get("CATALOGO_TOKEN", "").strip()
REPO = os.environ.get("CATALOGO_REPO", "vicent091036-debug/app-minerales")
RAMA = os.environ.get("CATALOGO_RAMA", "content/catalogo-640")
RUTA = os.environ.get("CATALOGO_RUTA", "src/data/catalog.generated.ts")


def main():
    if not TOKEN:
        print("Sin CATALOGO_TOKEN: se usa la copia guardada del catálogo.")
        return
    url = f"https://api.github.com/repos/{REPO}/contents/{RUTA}?ref={urllib.parse.quote(RAMA)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        datos = json.loads(r.read())
    texto = base64.b64decode(datos["content"]).decode("utf-8")
    ini = texto.index("= [") + 2
    lista = json.loads(texto[ini:texto.rindex("]") + 1])
    antes = {p["slug"] for p in leer_csv("catalogo.csv")}
    with open(os.path.join(DATOS, "catalogo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["slug", "nombre", "alias", "grupo", "categoria"])
        for e in lista:
            w.writerow([e["slug"], e["name"], "|".join(e.get("aliases", [])), e.get("group", ""),
                        e.get("category", "")])
    nuevas = [e["name"] for e in lista if e["slug"] not in antes]
    print(f"Catálogo: {len(lista)} piedras; nuevas: {len(nuevas)} {nuevas[:20]}")
    with open(os.environ.get("GITHUB_STEP_SUMMARY", os.devnull), "a") as f:
        f.write(f"- Piedras nuevas en el catálogo: **{len(nuevas)}**\n")


if __name__ == "__main__":
    main()
