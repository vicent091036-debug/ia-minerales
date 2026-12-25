"""Control de calidad con modelos de imagen y texto. No modifica fotos ni etiquetas."""
import argparse
import csv
import hashlib
from pathlib import Path
import time

import numpy as np
from PIL import Image
import torch
import open_clip

from extraer import DESTINO, guardar
from lote import cargar, recorte, registros
from museo import descargar


PROMPTS = [
    "a close-up photo of a mineral specimen",
    "a photo of a natural rock or stone",
    "a crystalline mineral on a rock matrix",
    "a photo of a moth or butterfly",
    "a photo of an insect",
    "a photo of a flowering plant",
    "a photo of a tree or shrub",
]
MODELOS = {"mobileclip": ("MobileCLIP-S1", "datacompdr"),
           "siglip": ("ViT-B-16-SigLIP", "webli")}


def controles():
    with Path(__file__).with_name("controles.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    imagenes = []
    for r in filas:
        assert r["autor"] and r["licencia"] in {
            "CC BY 2.0","CC BY-SA 3.0","CC BY-SA 4.0","Public domain",
            "CC0","CC BY-SA 2.0","CC BY 3.0","CC BY 4.0"}
        for intento in range(3):
            try:
                im = recorte(descargar(r["url_foto"]))
                break
            except Exception:
                if intento == 2:
                    raise
                time.sleep(3)
        imagenes.append(im)
    assert len(set(r["pageid"] for r in filas)) == 42
    return filas, imagenes


@torch.inference_mode()
def medir(nombre, entradas, extras):
    modelo, pesos = MODELOS[nombre]
    red, _, prep = open_clip.create_model_and_transforms(modelo, pretrained=pesos)
    red.eval()
    texto = red.encode_text(open_clip.get_tokenizer(modelo)(PROMPTS), normalize=True)
    vectores, tiempos = [], []
    for i in range(0, len(entradas), 8):
        x = torch.stack([prep(Image.fromarray(a)) for a in entradas[i:i+8]])
        t = time.perf_counter()
        v = red.encode_image(x, normalize=True)
        tiempos.append(1000*(time.perf_counter()-t)/len(x))
        vectores.append(v)
    y = torch.cat(vectores)
    parecidos = (y @ texto.T).cpu().numpy()
    margen = parecidos[:, :3].max(axis=1)-parecidos[:, 3:].max(axis=1)
    guardar(nombre, y[:230].numpy(), np.median(tiempos),
            sum(p.nelement()*p.element_size() for p in red.parameters()),
            f"OpenCLIP · {modelo} · {pesos}", margen=margen,
            controles=np.array([hashlib.sha256(a.tobytes()).hexdigest() for a in extras]))
    print("Minerales que conservaría", int((margen[173:230]>=0).sum()), "de 57")
    print("Controles que marcaría", int((margen[230:]<0).sum()), "de 42")


if __name__ == "__main__":
    torch.set_num_threads(2)
    p = argparse.ArgumentParser()
    p.add_argument("modelos", nargs="+", choices=list(MODELOS))
    args = p.parse_args()
    DESTINO.mkdir(exist_ok=True)
    filas, extras = controles()
    entradas = [cargar(r) for r in registros()] + extras
    assert len({hashlib.sha256(a.tobytes()).hexdigest() for a in entradas}) == 272
    fallos = []
    for opcion in args.modelos:
        try:
            medir(opcion, entradas, extras)
        except Exception as exc:
            print("Fallo", opcion, type(exc).__name__, str(exc).split("https://")[0][:400])
            fallos.append(opcion)
    if fallos:
        raise RuntimeError(f"No se han medido {fallos}")
