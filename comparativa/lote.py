"""Verifica los 230 recortes del ensayo original, con las divisiones intactas."""
import csv
import hashlib
import io
from pathlib import Path
import sys
import time
import urllib.parse
import urllib.request

import numpy as np
from PIL import Image, ImageOps

RAIZ = Path(__file__).resolve().parents[1]
PILOTO = RAIZ / "demo" / "piloto"
MANIFIESTO = PILOTO / "creditos-galeria.csv"
HASH = hashlib.sha256(MANIFIESTO.read_bytes()).hexdigest()
FOTOS = RAIZ / "cache" / "comparativa" / HASH


def registros():
    with MANIFIESTO.open(encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    for columna in ("pixeles_sha256", "ejemplar", "url_pagina"):
        if len(set(r[columna] for r in filas)) != len(filas):
            raise ValueError(f"Referencia duplicada en {columna}")
    galeria = [r for r in filas if r["grupo"] == "galeria"]
    prueba = [r for r in filas if r["grupo"] == "prueba"]
    if (len(filas),len(galeria),len(prueba)) != (230,173,57):
        raise ValueError("Partición distinta de la fijada para este piloto")
    for r in filas:
        url = urllib.parse.urlsplit(r["url_foto"])
        if url.scheme != "https" or url.hostname not in {"thumb.wikimedia.org","upload.wikimedia.org"}:
            raise ValueError("Origen de imagen inesperado")
        if not (r["autor"] and r["licencia"] in {"Public domain","CC BY-SA 3.0","CC BY-SA 4.0","CC BY 2.0","CC BY 3.0"}):
            raise ValueError("Falta crédito o licencia admitida")
    return filas


def recorte(raw):
    with Image.open(io.BytesIO(raw)) as imagen:
        im = ImageOps.exif_transpose(imagen).convert("RGB")
        w, h = im.size
        s = 288 / min(w, h)
        w, h = max(288,round(w*s)), max(288,round(h*s))
        im = im.resize((w,h), Image.Resampling.BILINEAR)
        x,y = (w-288)//2,(h-288)//2
        return np.asarray(im.crop((x,y,x+288,y+288)), dtype=np.uint8)


def firma(im):
    return hashlib.sha256(im.astype("<f4").tobytes()).hexdigest()


def verificar(im, fila):
    if (im.shape!=(288,288,3) or im.dtype != np.uint8
            or firma(im)!=fila["pixeles_sha256"]):
        raise ValueError("Los píxeles han cambiado")


def cargar(fila, descargar=False):
    archivo = FOTOS / (fila["pixeles_sha256"]+".npy")
    if archivo.is_file():
        im = np.load(archivo, allow_pickle=False)
        verificar(im, fila)
        return im
    if not descargar:
        raise FileNotFoundError(fila["ejemplar"])
    req = urllib.request.Request(fila["url_foto"], headers={
        "User-Agent":"IA-minerales/0.1 (https://github.com/vicent091036-debug/ia-minerales) python-urllib"})
    with urllib.request.urlopen(req,timeout=25) as f:
        im = recorte(f.read(8_000_000))
    if firma(im) != fila["pixeles_sha256"]:
        print("Diferencia",fila["ejemplar"],firma(im),flush=True)
    verificar(im, fila)
    np.save(archivo, im, allow_pickle=False)
    return im


def preparar():
    FOTOS.mkdir(parents=True,exist_ok=True)
    faltan=sorted(registros(),key=lambda r:r["ejemplar"] not in
                  {"commons:10429243","commons:10153705","commons:6267165"})
    inicio=0
    for intento in range(3):
        errores=[]
        for i,r in enumerate(faltan):
            if not (FOTOS/(r["pixeles_sha256"]+".npy")).is_file():
                time.sleep(max(0,.55-(time.monotonic()-inicio)))
                inicio=time.monotonic()
            try:
                cargar(r,descargar=True)
            except Exception as e:
                print("Error",r["ejemplar"],type(e).__name__,getattr(e,"code",""))
                errores.append(r)
            if i%50==49:
                print(i+1, "archivos procesados")
        if not errores:
            print("Verificadas las 230 imágenes originales")
            return
        faltan=errores
        time.sleep(4*(intento+1))
    sys.exit(f"Faltan {len(faltan)} fotografías. Comparación cancelada.")


if __name__=="__main__":
    preparar()
