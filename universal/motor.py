"""Comparación con ejemplares de la IMA. Las similitudes no son probabilidades."""
import hashlib
import json
from pathlib import Path

import numpy as np
from ai_edge_litert.interpreter import Interpreter
from PIL import Image, ImageOps

from catalogo import indice, clave


def unidad(x):
    x = np.asarray(x, dtype=np.float32)
    norma = np.linalg.norm(x, axis=-1, keepdims=True)
    if np.any(~np.isfinite(norma)) or np.any(norma < 1e-8):
        raise ValueError('Huella no válida')
    return x / norma


def preparar(imagen):
    im = ImageOps.exif_transpose(imagen).convert('RGB')
    w, h = im.size
    escala = 288 / min(w, h)
    w, h = max(288, round(w * escala)), max(288, round(h * escala))
    im = im.resize((w,h), Image.Resampling.BILINEAR)
    x,y = (w-288)//2,(h-288)//2
    return np.asarray(im.crop((x,y,x+288,y+288)), dtype=np.float32)


class Motor:
    def __init__(self, modelo):
        self.firma = hashlib.sha256(Path(modelo).read_bytes()).hexdigest()
        self.motor = Interpreter(model_path=str(modelo), num_threads=2)
        self.motor.allocate_tensors()
        self.entrada = self.motor.get_input_details()[0]['index']
        self.salidas = self.motor.get_output_details()
        if len(self.salidas) != 2 or list(self.salidas[1]['shape']) != [1,1280]:
            raise ValueError('Se requiere el modelo ampliado de dos salidas')

    def calcular(self, pixels):
        self.motor.set_tensor(self.entrada, pixels[None])
        self.motor.invoke()
        p, h = [self.motor.get_tensor(t['index'])[0] for t in self.salidas]
        return p, unidad(h)


def guardar(carpeta, firma, muestras):
    # Una fila por ejemplar. Cuantización simétrica por fila.
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    if not muestras:
        raise ValueError('Faltan referencias de museo')
    filas = [r for r,_ in muestras]
    mat = unidad([x for _,x in muestras])
    if mat.shape != (len(filas),1280):
        raise ValueError('Dimensión incompatible')
    ancho = np.max(np.abs(mat),axis=1,keepdims=True)
    cuant = np.rint(127 * mat / ancho).clip(-127,127).astype(np.int8)
    datos = cuant.tobytes()
    meta = dict(version=1, modelo_sha256=firma, dimensiones=1280,
                indice_sha256=hashlib.sha256(datos).hexdigest(), referencias=filas)
    (carpeta/'huellas.i8').write_bytes(datos)
    (carpeta/'referencias.json').write_text(json.dumps(meta,ensure_ascii=False),encoding='utf-8')


class Galeria:
    def __init__(self, carpeta, firma):
        carpeta = Path(carpeta)
        meta = json.loads((carpeta/'referencias.json').read_text(encoding='utf-8'))
        blob = (carpeta/'huellas.i8').read_bytes()
        if (meta['version']!=1 or meta['dimensiones']!=1280 or meta['modelo_sha256'] != firma
                or meta['indice_sha256'] != hashlib.sha256(blob).hexdigest()):
            raise ValueError('Galería corrupta o incompatible con este modelo')
        self.filas = meta['referencias']
        validas = indice()
        for r in self.filas:
            if validas[clave(r['nombre_ima'])]['estado'] == 'Q':
                raise ValueError('Especie en duda')
        self.matriz = unidad(np.frombuffer(blob, dtype=np.int8).reshape(len(self.filas),1280))

    def buscar(self, huella, limite=3, minimo=None):
        scores = self.matriz @ unidad(huella)
        nombres = set()
        candidatos = []
        for i in np.argsort(-scores, kind='stable'):
            if minimo is not None and scores[i] < minimo:
                break
            fila = self.filas[i]
            nombre = fila['nombre_ima']
            if nombre in nombres:
                continue
            candidatos.append({'nombre_ima':nombre, 'similitud':float(scores[i]),
                               'fuente':fila['url_pagina']})
            nombres.add(nombre)
            if len(nombres) >= limite:
                break
        return candidatos


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('carpeta', type=Path)
    p.add_argument('foto', type=Path)
    p.add_argument('--minimo', type=float, help='Solo usar tras calibración independiente')
    args = p.parse_args()
    red = Motor(args.carpeta/'minerales-ima.tflite')
    banco = Galeria(args.carpeta,red.firma)
    with Image.open(args.foto) as foto:
        _, vector = red.calcular(preparar(foto))
    print(json.dumps({'modo':'semejanza experimental, sin confirmar',
                      'candidatas':banco.buscar(vector,minimo=args.minimo)},ensure_ascii=False,indent=2))
