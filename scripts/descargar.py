"""Paso 3: descarga a la caché las fotos apuntadas que aún no están (tamaño pequeño, 330 px)."""
import io
import os
import time

from PIL import Image

from comun import FOTOS_DIR, leer_csv, pedir

MAX_MINUTOS = float(os.environ.get("IA_MAX_MINUTOS_DESCARGAR", "40"))


def main():
    os.makedirs(FOTOS_DIR, exist_ok=True)
    inicio, nuevas, fallos = time.time(), 0, 0
    for f in leer_csv("fotos.csv"):
        ruta = os.path.join(FOTOS_DIR, f["pageid"] + ".jpg")
        if os.path.exists(ruta):
            continue
        if (time.time() - inicio) / 60 > MAX_MINUTOS:
            print("Tiempo agotado descargando; el resto, mañana.")
            break
        try:
            datos = pedir(f["url_foto"], binario=True)
            img = Image.open(io.BytesIO(datos)).convert("RGB")
            img.thumbnail((330, 330))
            img.save(ruta, "JPEG", quality=90)
            nuevas += 1
        except Exception as e:
            fallos += 1
            print(f"  no se pudo bajar {f['titulo']}: {e}")
    total = len([n for n in os.listdir(FOTOS_DIR) if n.endswith(".jpg")])
    print(f"Descargadas hoy: {nuevas} (fallos {fallos}). En caché: {total}.")


if __name__ == "__main__":
    main()
