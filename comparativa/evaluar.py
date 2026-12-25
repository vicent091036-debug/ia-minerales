"""Prueba emparejada. Entrenamiento local solo con las 173 referencias."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np

from contraste import ajustar, test_grad
from extraer import normalizar
from lote import HASH, PILOTO, registros

N = 173
MODELOS = ["eficiente", "dino", "movil", "b0"]
BASE = "eficiente"
DUO = "combinado"


def empaquetar(x):
    return np.rint(127 * x / np.abs(x).max(axis=1, keepdims=True)).clip(-127,127).astype(np.int8)


def leer(ruta, modelo):
    with np.load(ruta / (modelo + ".npz"), allow_pickle=False) as archivo:
        meta = json.loads(str(archivo["info"]))
        x = archivo["huellas"]
        if "sha256" in archivo:
            meta["sha256"] = str(archivo["sha256"])
    if (meta["manifiesto"] != HASH or meta["modelo"] != modelo
            or x.shape != (230, meta["dimensiones"])):
        raise ValueError(f"{modelo} no corresponde al lote fijado")
    np.testing.assert_allclose(np.linalg.norm(x, axis=1), 1, atol=1e-5)
    return meta, x


def particion():
    filas = registros()
    if [r["grupo"] for r in filas] != ["galeria"] * N + ["prueba"] * 57:
        raise ValueError("Orden de evaluación incorrecto")
    meta = json.loads((PILOTO / "referencias.json").read_text())
    for i, ref in enumerate(meta["referencias"]):
        if any(filas[i][k] != ref[k] for k in ("pixeles_sha256", "nombre_ima", "ejemplar")):
            raise ValueError("Orden incompatible con la galería original")
    clases = list(dict.fromkeys(r["nombre_ima"] for r in filas[:N]))
    y = np.array([clases.index(r["nombre_ima"]) for r in filas])
    assert len(clases) == 32 and len(set(y[N:])) == 29
    return filas, clases, y


def por_especie(sim, y):
    return np.stack([sim[:, y == c].max(axis=1) for c in range(max(y)+1)], axis=1)


def candidatos(scores):
    if not np.isfinite(scores).all():
        raise ValueError("Puntuación indefinida")
    return np.argsort(-scores, axis=1, kind="stable")[:, :3]


def transferir(x, profe):
    """Regresión ridge al espacio del profesor, solo con los pares de referencia."""
    g = x[:N]
    a = np.linalg.solve(g @ g.T + np.eye(N), profe[:N])
    return normalizar((x[N:] @ g.T) @ a)


def predecir(x, y, nombre, salida):
    galeria = normalizar(empaquetar(x[:N]))
    sim = x[N:] @ galeria.T
    salida[nombre] = candidatos(por_especie(sim, y))
    for metodo, w in (("centro", 1.0), ("contraste", ajustar(galeria, y))):
        g, t = normalizar(galeria*w), normalizar(x[N:]*w)
        centros = normalizar(np.eye(max(y)+1)[y].T @ g)
        if metodo == "contraste":
            salida[nombre+"+contraste"] = candidatos(por_especie(t @ g.T, y))
            metodo += "+centro"
        salida[nombre+"+"+metodo] = candidatos(t @ centros.T)
    return sim


def recuento(pred, y):
    r = {}
    for nombre, p in pred.items():
        valores = {}
        for k in (1, 3):
            acierto = (p[:, :k] == y[:, None]).any(axis=1)
            ref = (pred[BASE][:, :k] == y[:, None]).any(axis=1)
            valores[f"top{k}"] = dict(aciertos=int(acierto.sum()),
                ganadas=int((acierto & ~ref).sum()), perdidas=int((ref & ~acierto).sum()),
                media_especies=round(float(np.mean([acierto[y == c].mean() for c in np.unique(y)])), 5))
        r[nombre] = valores
    return r


def evaluar(archivos, carpeta):
    test_grad()
    filas, clases, y = particion()
    etiquetas = y[:N]
    pred, sim, metadatos, x = {}, {}, {}, {}
    filtros, firmas = {}, None
    opcionales = ["mobileclip","siglip"] if (archivos / "mobileclip.npz").is_file() else []
    for nombre in MODELOS + opcionales:
        info, vectores = leer(archivos, nombre)
        metadatos[nombre], x[nombre] = info, vectores
        if nombre in opcionales:
            with np.load(archivos / (nombre+".npz"), allow_pickle=False) as z:
                m, hashes = z["margen"], z["controles"]
                assert m.shape == (272,) and np.isfinite(m).all()
                if firmas is not None:
                    np.testing.assert_array_equal(firmas, hashes)
                firmas = hashes
                filtros[nombre] = dict(minerales_retenidos=int((m[173:230]>=0).sum()),
                              polillas_detectadas=int((m[230:251]<0).sum()),
                              plantas_detectadas=int((m[251:]<0).sum()))
        sim[nombre] = predecir(vectores, etiquetas, nombre, pred)
    # Regla principal predefinida. Primero promediar el parecido de cada foto.
    # Luego usar la referencia con mayor parecido de cada especie.
    juntos = (sim[BASE] + sim["dino"]) * .5
    pred[DUO] = candidatos(por_especie(juntos, etiquetas))

    for alumno in ("movil", "b0", "eficiente"):
        salida = transferir(x[alumno], x["dino"])
        pares = salida @ normalizar(empaquetar(x["dino"][:N])).T
        pred[alumno + "+profesor"] = candidatos(por_especie(pares, etiquetas))

    anteriores = json.loads((PILOTO / "evaluacion.json").read_text())
    for i, a in enumerate(anteriores):
        assert a["ejemplar"] == filas[N+i]["ejemplar"]
    orden = [[clases.index(b["nombre_ima"]) for b in a["propuestas"]] for a in anteriores]
    original = np.fromfile(PILOTO / "huellas.i8", dtype=np.int8).reshape(N, -1)
    coincidencia = (normalizar(original)*x[BASE][:N]).sum(axis=1)
    if np.min(coincidencia) < .95:
        raise ValueError(f"Revisar referencias {np.where(coincidencia<.95)}")
    verificacion = dict(coseno_minimo=float(coincidencia.min()),
                         ternas_identicas=int((pred[BASE] == orden).all(axis=1).sum()))

    tabla = recuento(pred, y[N:])
    carpeta.mkdir(exist_ok=True, parents=True)
    resumen = dict(archivos=metadatos, evaluacion=tabla, verificacion=verificacion, filtros=filtros)
    (carpeta / "resumen.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False)+"\n")
    with (carpeta / "casos.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["ejemplar", "especie", "fuente", *pred])
        for i, r in enumerate(filas[N:]):
            out.writerow([r["ejemplar"], r["nombre_ima"], r["url_pagina"],
                          *(" | ".join(clases[c] for c in p[i]) for p in pred.values())])
    print("Cotejo con el ensayo anterior", verificacion)
    print("Método                        Primero   Entre tres   Gana   Pierde")
    for nombre, t in tabla.items():
        a = t["top3"]
        print(f'{nombre:30} {t["top1"]["aciertos"]:3}        {a["aciertos"]:3}      {a["ganadas"]:3}    {a["perdidas"]:3}')
    return resumen


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archivos", type=Path, help="Carpeta con los archivos .npz")
    p.add_argument("salida", type=Path)
    args = p.parse_args()
    evaluar(args.archivos, args.salida)
