"""Genera huellas de los mismos recortes, sin acceder a etiquetas durante la inferencia."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image

from lote import HASH, RAIZ, cargar, registros

sys.path.insert(0,str(RAIZ/"universal"))
DESTINO = Path("mediciones")
VERSION_DINO = "7764ea0f912e53c92e82eb78a2a1631e92725fc8"


def normalizar(x):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim != 2 or not np.isfinite(x).all():
        raise ValueError("Huella no válida")
    n=np.linalg.norm(x,axis=1,keepdims=True)
    if np.min(n)<1e-8:
        raise ValueError("Huella vacía")
    return x/n


def guardar(nombre, huellas, ms, tam, procedencia, **otros):
    vector=normalizar(huellas)
    if len(vector)!=230:
        raise ValueError("Lote incompleto")
    metadatos=dict(modelo=nombre, dimensiones=vector.shape[1], fotos=len(vector),
                   manifiesto=HASH, ms_por_foto=float(ms), bytes_modelo=tam,
                   origen=procedencia)
    print(metadatos,flush=True)
    np.savez_compressed(DESTINO/f"{nombre}.npz", huellas=vector,
                        info=json.dumps(metadatos), **otros)


def lite(nombre,ruta,x,origen):
    from ai_edge_litert.interpreter import Interpreter
    red=Interpreter(model_path=str(ruta),num_threads=2)
    red.allocate_tensors()
    ent=red.get_input_details()[0]
    sal=red.get_output_details()[-1]
    y=[]
    tiempos=[]
    for im in x:
        lado=int(ent["shape"][1])
        if lado!=im.shape[0]:
            im=np.asarray(Image.fromarray(im).resize((lado,lado),Image.Resampling.BICUBIC))
        red.set_tensor(ent["index"], im[None].astype(np.float32))
        inicio=time.perf_counter()
        red.invoke()
        tiempos.append((time.perf_counter()-inicio)*1000)
        y.append(red.get_tensor(sal["index"])[0])
    guardar(nombre,y,np.median(tiempos),ruta.stat().st_size,origen,
            sha256=hashlib.sha256(ruta.read_bytes()).hexdigest())


def originales(x):
    from extraer_modelo import ampliar
    ruta=Path("actual.tflite")
    ampliar("base.tflite",ruta)
    lite("eficiente",ruta,x,"Reloj Astral · EfficientNetV2-S · modelo-20261220-0533")


def ligero(x,nombre):
    import tensorflow as tf
    import keras
    tf.random.set_seed(7)
    if nombre=="movil":
        clase=keras.applications.MobileNetV3Large
    else:
        clase=keras.applications.EfficientNetV2B0
    base=clase(include_top=False, weights="imagenet", pooling="avg",
               input_shape=(224,224,3), include_preprocessing=True)
    base.trainable=False
    base.export("modelo_guardado",verbose=False)
    conv=tf.lite.TFLiteConverter.from_saved_model("modelo_guardado")
    conv.optimizations=[tf.lite.Optimize.DEFAULT]
    conv.target_spec.supported_types=[tf.float16]
    out=Path(nombre+".tflite")
    out.write_bytes(conv.convert())
    lite(nombre,out,x,clase.__name__+" · ImageNet · TFLite FP16")


def dino(x):
    import torch
    torch.set_num_threads(2)
    origen=f"facebookresearch/dinov2:{VERSION_DINO}"
    try:
        # Código oficial fijado a una revisión concreta. Solo pesos del autor.
        net=torch.hub.load(origen,"dinov2_vits14",trust_repo=True,
                           skip_validation=True,pretrained=True).eval()
    except Exception as exc:
        print("Fallo en repositorio oficial",type(exc).__name__,str(exc)[:180])
        import timm
        origen="timm/vit_small_patch14_dinov2.lvd142m"
        net=timm.create_model("vit_small_patch14_dinov2.lvd142m",pretrained=True,
                              num_classes=0,img_size=280).eval()
    inputs=np.stack([np.asarray(Image.fromarray(im).resize((280,280),Image.Resampling.BICUBIC))
                     for im in x])
    X=torch.from_numpy(inputs).permute(0,3,1,2).float()/255
    X=(X-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
    salida=[]
    tiempos=[]
    with torch.inference_mode():
        for entrada in X.split(8):
            t=time.perf_counter()
            res=net(entrada)
            tiempos.append(1000*(time.perf_counter()-t)/len(entrada))
            salida.append(res.cpu().numpy())
    guardar("dino",np.vstack(salida),np.median(tiempos),
            sum(p.nelement()*p.element_size() for p in net.parameters()),origen)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("modelo",choices=["eficiente","movil","b0","dino"])
    args=p.parse_args()
    DESTINO.mkdir(exist_ok=True)
    imgs=[cargar(r) for r in registros()]
    if args.modelo=="eficiente":
        originales(imgs)
    elif args.modelo=="dino":
        dino(imgs)
    else:
        ligero(imgs,args.modelo)
