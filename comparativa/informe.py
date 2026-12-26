"""Informe portátil. Deriva los recuentos de las predicciones publicadas."""
import argparse
import csv
import json
from pathlib import Path

DIR = Path(__file__).resolve().parent
RAIZ = DIR.parent


def traducciones():
    return json.loads((RAIZ/"demo/nombres.json").read_text(encoding="utf-8"))


def cargar(sub, metodos):
    ruta = DIR/sub
    resumen = json.loads((ruta/"resumen.json").read_text())
    with (ruta/"casos.csv").open(encoding="utf-8") as f:
        lista = list(csv.DictReader(f))
    assert len(set(r["ejemplar"] for r in lista)) == len(lista)
    assert len(lista) == (139 if sub=="verificacion" else 57)
    for k in metodos:
        for i in [1,3]:
            aciertos = sum(r["especie"] in r[k].split(" | ")[:i] for r in lista)
            assert aciertos == resumen["evaluacion"][k][f"top{i}"]["aciertos"]
    return [[r["especie"],r["fuente"],*[r[k].split(" | ") for k in metodos]] for r in lista]


def informe(out):
    metodos = ["eficiente","eficiente+centro","eficiente+contraste+centro",
               "siglip","siglip+centro","siglip+contraste+centro"]
    prueba = cargar("verificacion", metodos)
    piloto = cargar("resultados", metodos + ["dino","combinado","movil","b0","mobileclip",
                                             "dino+contraste+centro","movil+contraste+centro",
                                             "b0+contraste+centro","mobileclip+contraste+centro"])
    assert not {r[1] for r in prueba} & {r[1] for r in piloto}
    datos = dict(es=traducciones(), fotos=[prueba,piloto])
    ts = (DIR/"informe.html").read_text()
    out.write_text(ts.replace("@@CASOS@@",json.dumps(datos,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")),encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("salida",type=Path)
    informe(p.parse_args().salida)
