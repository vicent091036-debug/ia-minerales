"""Verifica SigLIP con imágenes nuevas y los perfiles fijados en la primera prueba."""
import csv
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image
import torch
import open_clip

from evaluar import BASE, N, particion, predecir, recuento, leer
from lote import cargar, recorte, verificar
from museo import descargar
from texto import MODELOS, PROMPTS

ARCHIVOS = Path("mediciones")


def imagen(fila):
    for i in range(3):
        try:
            a = recorte(descargar(fila["url_foto"]))
            verificar(a, fila)
            return a
        except Exception:
            if i == 2:
                raise
            time.sleep(2)


@torch.inference_mode()
def ejecutar():
    torch.set_num_threads(2)
    filas, nombres, y = particion()
    with (ARCHIVOS/"creditos.csv").open(encoding="utf-8") as f:
        nuevas = list(csv.DictReader(f))
    assert {r["ejemplar"] for r in nuevas}.isdisjoint(r["ejemplar"] for r in filas)
    _, original = leer(ARCHIVOS, "siglip")
    _, e = leer(ARCHIVOS, BASE)
    nombre, pesos = MODELOS["siglip"]
    red, _, prep = open_clip.create_model_and_transforms(nombre, pretrained=pesos)
    red.eval()
    texto = red.encode_text(open_clip.get_tokenizer(nombre)(PROMPTS), normalize=True)
    imgs = [cargar(r) for r in filas[:8]]+[imagen(r) for r in nuevas]
    x = torch.stack([prep(Image.fromarray(a)) for a in imgs])
    vectores = torch.cat([red.encode_image(batch, normalize=True) for batch in x.split(8)])
    np.testing.assert_allclose((vectores.numpy()[:8]*original[:8]).sum(axis=1), 1, atol=.0001)
    consultas = vectores[8:].numpy()
    sim = (vectores[8:] @ texto.T).numpy()
    marcadas = sim[:, :3].max(axis=1) < sim[:, 3:].max(axis=1)
    ef = np.load(ARCHIVOS / "consultas.npz", allow_pickle=False)["huellas"]
    assert ef.shape[0] == len(nuevas)
    resultados = {}
    predecir(np.vstack([e[:N], ef]), y[:N], BASE, resultados)
    predecir(np.vstack([original[:N], consultas]), y[:N], "siglip", resultados)
    real = np.array([nombres.index(r["nombre_ima"]) for r in nuevas])
    recuentos = recuento(resultados, real)
    anterior = json.loads((ARCHIVOS/"resumen.json").read_text())
    for k, v in anterior["evaluacion"].items():
        assert recuentos[k] == v
    out = Path("verificacion")
    out.mkdir(exist_ok=True)
    with (out / "casos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ejemplar","especie","fuente",*resultados,"marcada"])
        for i, r in enumerate(nuevas):
            w.writerow([r["ejemplar"],r["nombre_ima"],r["url_pagina"],
                        *(" | ".join(nombres[c] for c in p[i]) for p in resultados.values()),
                        int(marcadas[i])])
    anterior.update(evaluacion=recuentos, fotos_marcadas=int(marcadas.sum()),
                    segundo_metodo="siglip+contraste+centro")
    (out/"resumen.json").write_text(json.dumps(anterior, indent=2, ensure_ascii=False)+"\n")
    np.savez_compressed(out/"consultas-siglip.npz",huellas=consultas)
    print("Total", len(real), "Marcadas", int(marcadas.sum()))
    for k, v in recuentos.items():
        print(k, v["top1"]["aciertos"], v["top3"]["aciertos"])


if __name__ == "__main__":
    ejecutar()
