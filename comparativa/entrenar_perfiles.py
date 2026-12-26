"""Entrenamiento para el comparador sin red, sin las fotos reservadas."""
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
from contraste import ajustar, norm
from lote import PILOTO


def entrenar():
    meta = json.loads((PILOTO / "referencias.json").read_text())
    datos = (PILOTO / "huellas.i8").read_bytes()
    if meta["indice_sha256"] != sha256(datos).hexdigest():
        raise ValueError("Galería incompatible")
    x = norm(np.frombuffer(datos, dtype=np.int8).astype(np.float32).reshape(-1,meta["dimensiones"]))
    etiquetas = np.array([r["nombre_ima"] for r in meta["referencias"]])
    assert len(etiquetas) == len(x) == 173
    pesos = ajustar(x, etiquetas)
    assert np.isfinite(pesos).all() and (pesos>0).all()
    return dict(modelo_sha256=meta["modelo_sha256"], indice_sha256=meta["indice_sha256"],
                pesos=pesos.round(7).astype(float).round(7).tolist())


if __name__ == "__main__":
    ruta = Path(__file__).with_name("resultados") / "perfiles.json"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(json.dumps(entrenar(), separators=(",",":"))+"\n")
    print("Ajuste guardado", ruta.stat().st_size, "bytes")
