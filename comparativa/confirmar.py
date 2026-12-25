"""Fotos adicionales de Commons, sin reajustar la galería ni el entrenamiento."""
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image

from evaluar import N, BASE, particion, predecir, recuento
from lote import cargar, recorte, firma, PILOTO
from commons_ima import referenciar
from museo import descargar
from motor import Motor, unidad
from extraer_modelo import ampliar

SALIDA = Path("comprobacion")
TECNICA = "eficiente+contraste+centro"


def serie(r):
    # Igual que en universal/commons_ima.py
    titulo = re.sub(r'(?i)(?:\d{1,3}|(?<=\d)[a-z])?\.[a-z]+$', '', r["titulo"])
    return r["autor"], titulo.casefold()


def dhash(im):
    x = np.asarray(Image.fromarray(im).convert("L").resize((9, 8), Image.Resampling.LANCZOS))
    return int.from_bytes(np.packbits(x[:, 1:] > x[:, :-1]).tobytes(), "big")


def nuevas(filas, nombres):
    comprobadas = {r["ejemplar"] for r in filas}
    urls = {r["url_pagina"] for r in filas}
    series = {serie(r) for r in filas}
    hashes = {r["pixeles_sha256"] for r in filas}
    similitudes = {dhash(cargar(r)) for r in filas}
    parentesco = {r["autor"] for r in filas[:N]}
    candidatas = [r for r in referenciar(nombres, maximo=50)
                  if r["ejemplar"] not in comprobadas and r["url_pagina"] not in urls
                  and serie(r) not in series]
    candidatas.sort(key=lambda r: (r["autor"] in parentesco, r["nombre_ima"], r["ejemplar"]))
    cuenta = Counter()
    print("Candidatas adicionales", len(candidatas))
    for r in candidatas:
        if cuenta[r["nombre_ima"]] >= 6:
            continue
        try:
            im = recorte(descargar(r["url_foto"]))
        except Exception as e:
            print("No se pudo leer", r["ejemplar"], type(e).__name__)
            continue
        sha, h = firma(im), dhash(im)
        if sha in hashes or any((h ^ v).bit_count() <= 5 for v in similitudes):
            continue
        hashes.add(sha)
        similitudes.add(h)
        cuenta[r["nombre_ima"]] += 1
        yield dict(**r, pixeles_sha256=sha, autor_nuevo=int(r["autor"] not in parentesco)), im
    print("Admitidas", dict(cuenta))


def medir(filas, nombres, y, pruebas, consultas, referencias, directorio):
    assert len(consultas) == len(pruebas) and len(consultas) > 0
    assert {r["ejemplar"] for r in pruebas}.isdisjoint(r["ejemplar"] for r in filas)
    assert {r["pixeles_sha256"] for r in pruebas}.isdisjoint(r["pixeles_sha256"] for r in filas)
    pred = {}
    predecir(np.vstack([referencias, consultas]), y[:N], BASE, pred)
    real = np.array([nombres.index(r["nombre_ima"]) for r in pruebas])
    resultados = recuento(pred, real)
    with (directorio / "casos.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["ejemplar", "especie", "fuente", *pred])
        for i, r in enumerate(pruebas):
            out.writerow([r["ejemplar"], r["nombre_ima"], r["url_pagina"],
                          *(" | ".join(nombres[c] for c in p[i]) for p in pred.values())])
    datos = dict(fotos=len(real), especies=len(set(real)),
                 fotos_otros_autores=sum(int(r["autor_nuevo"]) for r in pruebas),
                 metodo_fijado=TECNICA, evaluacion=resultados)
    (directorio / "resumen.json").write_text(json.dumps(datos, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps(datos, indent=2, ensure_ascii=False))


def main():
    SALIDA.mkdir(exist_ok=True)
    filas, nombres, y = particion()
    ruta = Path("referencia.tflite")
    ampliar("base.tflite", ruta)
    red = Motor(ruta)
    assert red.firma == json.loads((PILOTO / "referencias.json").read_text())["modelo_sha256"]
    ref = unidad(np.fromfile(PILOTO / "huellas.i8", dtype=np.int8).reshape(N, -1))
    datos, consultas = [], []
    for r, im in nuevas(filas, nombres):
        datos.append(r)
        consultas.append(red.calcular(im.astype(np.float32))[1])
    if not datos:
        sys.exit("Sin fotos admisibles")
    with (SALIDA / "creditos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(datos[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(datos)
    np.savez_compressed(SALIDA / "consultas.npz", huellas=np.stack(consultas))
    medir(filas, nombres, y, datos, np.stack(consultas), ref, SALIDA)


if __name__ == "__main__":
    main()
