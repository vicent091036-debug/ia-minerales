"""Verificar que el código del visor devuelve el mismo orden que Python."""
import csv
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from evaluar import BASE, N, leer

BASE_DIR = Path(__file__).resolve().parent
CODIGO = """
const fs=require('node:fs'), assert=require('node:assert/strict');
const crear=require('./perfiles.js');
const original=require('../universal/comparar.js');
const meta=require('../demo/piloto/referencias.json');
const datos=fs.readFileSync('../demo/piloto/huellas.i8');
const config=require('./resultados/perfiles.json');
const a=original(meta,datos,meta.modelo_sha256,meta.indice_sha256);
const b=crear(meta,datos,{...config,pesos:config.pesos.map(()=>1)});
const c=crear(meta,datos,config);
const casos=JSON.parse(fs.readFileSync(0,'utf-8'));
for(const [x,r] of casos){
 for(const [i,f] of [a,b,c].entries())assert.deepEqual(f(x).map(v=>v.nombre_ima),r[i]);
}
assert.throws(()=>crear(meta,datos,{...config,indice_sha256:'incorrecto'}));
assert.throws(()=>b(new Array(1280).fill(0)));
assert.equal(c(casos[0][0],[{nombre_ima:'Prueba',autor:'Ejemplo',h:casos[0][0]}])[0].nombre_ima,'Prueba');
console.log(casos.length+' consultas coincidentes en los tres métodos de galería');
"""


def casos(archivo, vectores):
    with archivo.open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    assert len(filas) == len(vectores)
    claves = [BASE, BASE + "+centro", BASE + "+contraste+centro"]
    return [[x.tolist(), [r[k].split(" | ") for k in claves]] for x, r in zip(vectores, filas)]


if __name__ == "__main__":
    _, x = leer(Path(sys.argv[1]), BASE)
    pruebas = casos(BASE_DIR / "resultados/casos.csv", x[N:])
    if len(sys.argv)>2:
        nueva = Path(sys.argv[2])
        with np.load(nueva / "consultas.npz", allow_pickle=False) as z:
            pruebas += casos(nueva / "casos.csv", z["huellas"])
    subprocess.run(["node", "-e", CODIGO], input=json.dumps(pruebas),
                   text=True, cwd=BASE_DIR, check=True)
