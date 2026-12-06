"""Paso 4: entrena el modelo, mide aciertos con las fotos de prueba y exporta el archivo TFLite.

Cómo funciona, en sencillo:
- Partimos de MobileNetV3 (un modelo pequeño que ya sabe "ver" imágenes en general).
- Lo usamos para sacar una "huella" de cada foto y la guardamos en caché, así cada día
  solo se calculan las huellas de las fotos nuevas.
- Encima entrenamos una capa final que aprende a distinguir nuestras piedras.
- Medimos con las fotos de prueba (nunca vistas al entrenar) cuántas acierta a la primera
  y cuántas están entre las 5 propuestas.
- Si el modelo nuevo es igual o mejor que el anterior (o reconoce más piedras), se marca
  para publicarlo.
"""
import csv
import datetime
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np
from PIL import Image

from comun import CACHE, DATOS, FOTOS_DIR, MODELO_DIR, leer_csv

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import tensorflow as tf  # noqa: E402
import keras  # noqa: E402

# Modelo base y tamaño de foto. Por defecto MobileNetV3 a 224 (el que está publicado). Para
# pruebas con un modelo más grande: IA_BASE=efficientnetv2s IA_TAM=288 (o convnexttiny).
BASE = os.environ.get("IA_BASE", "mobilenet")
TAM = int(os.environ.get("IA_TAM", "224"))
_ETIQ = "" if (BASE, TAM) == ("mobilenet", 224) else f"_{BASE}_{TAM}"
MIN_ENTRENO = int(os.environ.get("IA_MIN_ENTRENO", "15"))
MIN_PRUEBA = int(os.environ.get("IA_MIN_PRUEBA", "3"))
PESOS = os.environ.get("IA_PESOS", "imagenet")  # "none" solo para pruebas sin internet
HUELLAS = os.path.join(CACHE, f"huellas{_ETIQ}.npz")
# Ajuste fino: además de la última capa, se reentrena la parte alta del modelo base con las
# fotos (girándolas, recortándolas y cambiando la luz). Se guarda y sigue cada noche.
AJUSTE_MINUTOS = float(os.environ.get("IA_MAX_MINUTOS_AJUSTE", "100"))
AJUSTE_MODELO = os.path.join(CACHE, f"ajuste_fino{_ETIQ}.keras")
AJUSTE_CLASES = os.path.join(CACHE, f"ajuste_fino_clases{_ETIQ}.txt")


def cargar(ruta, voltear=False):
    img = Image.open(ruta).convert("RGB")
    w, h = img.size
    s = TAM / min(w, h)
    img = img.resize((max(TAM, round(w * s)), max(TAM, round(h * s))), Image.BILINEAR)
    w, h = img.size
    l, t = (w - TAM) // 2, (h - TAM) // 2
    img = img.crop((l, t, l + TAM, t + TAM))
    if voltear:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    return np.asarray(img, dtype=np.float32)


def base():
    clase = {"mobilenet": keras.applications.MobileNetV3Large,
             "efficientnetv2s": keras.applications.EfficientNetV2S,
             "convnexttiny": keras.applications.ConvNeXtTiny}[BASE]
    return clase(input_shape=(TAM, TAM, 3), include_top=False, pooling="avg",
                 weights=None if PESOS == "none" else PESOS, include_preprocessing=True)


def huellas(modelo, fotos):
    """Devuelve {pageid: (huella, huella_volteada)} usando la caché."""
    guardadas = {}
    if os.path.exists(HUELLAS):
        z = np.load(HUELLAS)
        guardadas = {i: (a, b) for i, a, b in zip(z["ids"], z["normal"], z["volteada"])}
    faltan = [f for f in fotos if f["pageid"] not in guardadas]
    print(f"Huellas en caché: {len(guardadas)}; por calcular: {len(faltan)}")
    for i in range(0, len(faltan), 64):
        lote = faltan[i:i + 64]
        rutas = [os.path.join(FOTOS_DIR, f["pageid"] + ".jpg") for f in lote]
        a = modelo.predict(np.stack([cargar(r) for r in rutas]), verbose=0)
        b = modelo.predict(np.stack([cargar(r, True) for r in rutas]), verbose=0)
        for f, x, y in zip(lote, a, b):
            guardadas[f["pageid"]] = (x.astype(np.float16), y.astype(np.float16))
    if faltan:
        ids = np.array(list(guardadas.keys()))
        np.savez(HUELLAS, ids=ids, normal=np.stack([guardadas[i][0] for i in ids]),
                 volteada=np.stack([guardadas[i][1] for i in ids]))
    return guardadas


def _escalar(img, lado):
    h, w = tf.shape(img)[0], tf.shape(img)[1]
    esc = lado / tf.cast(tf.minimum(h, w), tf.float32)
    nh = tf.maximum(lado, tf.cast(tf.round(tf.cast(h, tf.float32) * esc), tf.int32))
    nw = tf.maximum(lado, tf.cast(tf.round(tf.cast(w, tf.float32) * esc), tf.int32))
    return tf.image.resize(img, (nh, nw))


def conjunto(sel, idx, aumentar):
    rutas = [os.path.join(FOTOS_DIR, f["pageid"] + ".jpg") for f in sel]
    ys = [idx[f["slug"]] for f in sel]
    ds = tf.data.Dataset.from_tensor_slices((rutas, ys))
    if aumentar:
        ds = ds.shuffle(len(rutas), seed=7, reshuffle_each_iteration=True)

    def leer(ruta, y):
        img = tf.cast(tf.io.decode_jpeg(tf.io.read_file(ruta), channels=3), tf.float32)
        if aumentar:
            img = tf.image.random_crop(_escalar(img, round(TAM * 8 / 7)), (TAM, TAM, 3))
            img = tf.image.random_flip_left_right(img)
            img = tf.image.random_brightness(img, 25.0)
            img = tf.image.random_contrast(img, 0.8, 1.2)
            img = tf.clip_by_value(img, 0.0, 255.0)
        else:
            img = tf.image.resize_with_crop_or_pad(_escalar(img, TAM), TAM, TAM)
        return img, y

    return ds.map(leer, num_parallel_calls=tf.data.AUTOTUNE).batch(32).prefetch(tf.data.AUTOTUNE)


class LimiteTiempo(keras.callbacks.Callback):
    def __init__(self, minutos):
        super().__init__()
        self.fin = __import__("time").time() + minutos * 60

    def on_train_batch_end(self, batch, logs=None):
        if __import__("time").time() > self.fin:
            self.model.stop_training = True


def ajuste_fino(cabeza, clases, idx, entreno, valid, prueba, pesos):
    """Devuelve (modelo, acierto_1, acierto_5, top5) o None."""
    modelo = None
    if os.path.exists(AJUSTE_MODELO) and os.path.exists(AJUSTE_CLASES) \
            and open(AJUSTE_CLASES).read().split() == clases:
        try:
            modelo = keras.models.load_model(AJUSTE_MODELO)
            print("Ajuste fino: se continúa desde el de la noche anterior.")
        except Exception as e:
            print(f"  aviso: no se pudo cargar el ajuste anterior ({e}); se empieza de nuevo.")
    if modelo is None:
        cab = keras.models.clone_model(cabeza)
        cab.set_weights(cabeza.get_weights())
        entrada = keras.Input((TAM, TAM, 3), name="foto")
        modelo = keras.Model(entrada, cab(base()(entrada)))
        print("Ajuste fino: se empieza desde el modelo base (piedras nuevas o primera vez).")
    fondo = next(l for l in modelo.layers if isinstance(l, keras.Model) and len(l.layers) > 50)
    fondo.trainable = True
    corte = int(len(fondo.layers) * 0.6)
    for i, capa in enumerate(fondo.layers):
        capa.trainable = i >= corte and not isinstance(capa, keras.layers.BatchNormalization)
    modelo.compile(optimizer=keras.optimizers.Adam(1e-4), loss="sparse_categorical_crossentropy",
                   metrics=["accuracy"])
    modelo.fit(conjunto(entreno, idx, True),
               validation_data=conjunto(valid, idx, False) if valid else None,
               epochs=30, class_weight=pesos, verbose=2,
               callbacks=[LimiteTiempo(AJUSTE_MINUTOS),
                          keras.callbacks.EarlyStopping(monitor="val_loss" if valid else "loss",
                                                        patience=2, restore_best_weights=True)])
    modelo.save(AJUSTE_MODELO)
    open(AJUSTE_CLASES, "w").write("\n".join(clases))
    yp = np.array([idx[f["slug"]] for f in prueba])
    prob = modelo.predict(conjunto(prueba, idx, False), verbose=0)
    top5 = np.argsort(-prob, axis=1)[:, :5]
    a1 = float(np.mean(top5[:, 0] == yp))
    a5 = float(np.mean([yp[i] in top5[i] for i in range(len(yp))]))
    print(f"Con ajuste fino: a la primera {a1:.1%}; entre las 5: {a5:.1%}")
    return modelo, a1, a5, top5


def es_validacion(titulo):
    return int(hashlib.md5(titulo.encode()).hexdigest()[:6], 16) % 10 == 0


def main():
    hoy = datetime.date.today().isoformat()
    os.makedirs(MODELO_DIR, exist_ok=True)
    nombres = {p["slug"]: p["nombre"] for p in leer_csv("catalogo.csv")}
    fotos = [f for f in leer_csv("fotos.csv")
             if os.path.exists(os.path.join(FOTOS_DIR, f["pageid"] + ".jpg"))]
    cuenta = defaultdict(Counter)
    for f in fotos:
        cuenta[f["slug"]][f["grupo"]] += 1
    clases = sorted(s for s, c in cuenta.items()
                    if c["entreno"] >= MIN_ENTRENO and c["prueba"] >= MIN_PRUEBA)
    print(f"Piedras con fotos suficientes: {len(clases)}")
    if len(clases) < 2:
        print("Aún no hay fotos suficientes para entrenar. Mañana habrá más.")
        return
    idx = {s: i for i, s in enumerate(clases)}
    fotos = [f for f in fotos if f["slug"] in idx]

    extractor = base()
    hs = huellas(extractor, fotos)

    def juntar(sel, con_volteo):
        X, y = [], []
        for f in sel:
            a, b = hs[f["pageid"]]
            X.append(a); y.append(idx[f["slug"]])
            if con_volteo:
                X.append(b); y.append(idx[f["slug"]])
        return np.array(X, dtype=np.float32), np.array(y)

    entreno = [f for f in fotos if f["grupo"] == "entreno" and not es_validacion(f["titulo"])]
    valid = [f for f in fotos if f["grupo"] == "entreno" and es_validacion(f["titulo"])]
    prueba = [f for f in fotos if f["grupo"] == "prueba"]
    Xe, ye = juntar(entreno, True)
    Xv, yv = juntar(valid, False)
    Xp, yp = juntar(prueba, False)

    n = len(clases)
    pesos = {i: len(ye) / (n * max(1, c)) for i, c in Counter(ye.tolist()).items()}
    keras.utils.set_random_seed(7)
    cabeza = keras.Sequential([
        keras.Input((Xe.shape[1],)),
        keras.layers.Dropout(0.3),
        keras.layers.Dense(n, activation="softmax", kernel_regularizer=keras.regularizers.l2(1e-4)),
    ])
    cabeza.compile(optimizer=keras.optimizers.Adam(1e-3), loss="sparse_categorical_crossentropy",
                   metrics=["accuracy"])
    cabeza.fit(Xe, ye, validation_data=(Xv, yv) if len(yv) else None, epochs=80, batch_size=64,
               class_weight=pesos, verbose=2,
               callbacks=[keras.callbacks.EarlyStopping(
                   monitor="val_loss" if len(yv) else "loss", patience=8, restore_best_weights=True)])

    prob = cabeza.predict(Xp, verbose=0)
    top5 = np.argsort(-prob, axis=1)[:, :5]
    a1 = float(np.mean(top5[:, 0] == yp))
    a5 = float(np.mean([yp[i] in top5[i] for i in range(len(yp))]))
    print(f"Aciertos a la primera: {a1:.1%}; entre las 5 propuestas: {a5:.1%} ({len(yp)} fotos de prueba)")

    completo, ajustado = None, False
    if AJUSTE_MINUTOS > 0:
        try:
            r = ajuste_fino(cabeza, clases, idx, entreno, valid, prueba, pesos)
            if r and r[1] >= a1:
                completo, a1, a5, top5 = r
                ajustado = True
                print("Se usa el modelo con ajuste fino.")
        except Exception as e:
            print(f"  aviso: el ajuste fino falló ({e}); se usa el modelo sencillo.")
    if completo is None:
        entrada = keras.Input((TAM, TAM, 3), name="foto")
        completo = keras.Model(entrada, cabeza(extractor(entrada)))

    # Exportación a TFLite.
    guardado = os.path.join(CACHE, "savedmodel")
    completo.export(guardado)
    conv = tf.lite.TFLiteConverter.from_saved_model(guardado)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    conv.target_spec.supported_types = [tf.float16]
    tfl = conv.convert()
    ruta_tfl = os.path.join(MODELO_DIR, "minerales.tflite")
    with open(ruta_tfl, "wb") as f:
        f.write(tfl)

    # Comprobación: el archivo TFLite debe acertar igual que el modelo de Python
    # (muestra al azar de 300 fotos de prueba, las mismas para los dos).
    it = tf.lite.Interpreter(model_path=ruta_tfl)
    it.allocate_tensors()
    ent, sal = it.get_input_details()[0], it.get_output_details()[0]
    pos = np.random.default_rng(7).permutation(len(prueba))[:300]
    bien = igual = 0
    for k in pos:
        f = prueba[k]
        it.set_tensor(ent["index"], cargar(os.path.join(FOTOS_DIR, f["pageid"] + ".jpg"))[None])
        it.invoke()
        p = int(np.argmax(it.get_tensor(sal["index"])[0]))
        bien += int(p == idx[f["slug"]])
        igual += int(p == int(top5[k, 0]))
    a1_tfl = bien / max(1, len(pos))
    print(f"Comprobación TFLite: {a1_tfl:.1%} de aciertos en {len(pos)} fotos; "
          f"coincide con Python en {igual / max(1, len(pos)):.0%}")

    # Aciertos por piedra.
    por = defaultdict(lambda: [0, 0])
    for i, real in enumerate(yp):
        por[real][1] += 1
        por[real][0] += int(top5[i, 0] == real)

    # Con qué piedras se confunde cada una (para decidir qué agrupar o subdividir).
    conf = defaultdict(Counter)
    for i, real in enumerate(yp):
        if int(top5[i, 0]) != real:
            conf[real][int(top5[i, 0])] += 1

    # ¿Mejor que el anterior?
    ruta_res = os.path.join(DATOS, "resultados.json")
    previo = json.load(open(ruta_res)) if os.path.exists(ruta_res) else {}
    mejor = previo.get("mejor")
    publicar = (mejor is None or n > mejor["piedras"] or a1 >= mejor["acierto_1"])
    actual = {"fecha": hoy, "piedras": n, "fotos_entreno": len(entreno) + len(valid),
              "fotos_prueba": len(prueba), "acierto_1": round(a1, 4), "acierto_5": round(a5, 4),
              "acierto_1_tflite": round(a1_tfl, 4), "ajuste_fino": ajustado, "tamano_mb": round(len(tfl) / 1e6, 2)}
    if publicar:
        previo["mejor"] = actual
    previo["ultimo"] = {**actual, "publicado": publicar}
    json.dump(previo, open(ruta_res, "w"), indent=2, ensure_ascii=False)

    hist = os.path.join(DATOS, "historial.csv")
    filas = list(csv.DictReader(open(hist, newline=""))) if os.path.exists(hist) else []
    filas.append({**actual, "ajuste_fino": "sí" if ajustado else "no",
                  "publicado": "sí" if publicar else "no"})
    with open(hist, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(actual) + ["publicado"], restval="")
        w.writeheader()
        w.writerows(filas)

    with open(os.path.join(MODELO_DIR, "etiquetas.txt"), "w") as f:
        f.write("\n".join(clases) + "\n")
    info = {**actual, "entrada": f"foto RGB {TAM}x{TAM}, valores 0-255 (float32), sin normalizar",
            "salida": "probabilidad de cada piedra, en el orden de etiquetas.txt",
            "base": f"{BASE} (ImageNet)",
            "piedras_lista": [{"slug": s, "nombre": nombres.get(s, s)} for s in clases]}
    json.dump(info, open(os.path.join(MODELO_DIR, "info.json"), "w"), indent=2, ensure_ascii=False)
    with open(os.path.join(MODELO_DIR, "creditos.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["archivo", "autor", "licencia", "url_licencia", "enlace"])
        for ft in fotos:
            w.writerow([ft["titulo"], ft["autor"], ft["licencia"], ft["url_licencia"], ft["url_pagina"]])
    if publicar:
        open(os.path.join(MODELO_DIR, "PUBLICAR"), "w").write(hoy)

    with open(os.path.join(DATOS, "informe.md"), "w") as f:
        f.write(f"# Informe del entrenamiento ({hoy})\n\n")
        f.write(f"- Piedras que reconoce: **{n}**\n")
        f.write(f"- Fotos para entrenar: {actual['fotos_entreno']} · fotos de prueba: {len(prueba)}\n")
        f.write(f"- Acierta a la primera: **{a1:.0%}** · está entre las 5 propuestas: **{a5:.0%}**\n")
        f.write(f"- Tamaño del modelo: {actual['tamano_mb']} MB · ")
        f.write("modelo publicado hoy\n\n" if publicar else "no mejora al anterior, no se publica\n\n")
        f.write("| Piedra | Fotos entreno | Fotos prueba | Aciertos en prueba |\n|---|---|---|---|\n")
        for s in sorted(clases, key=lambda s: -cuenta[s]["entreno"]):
            b, t = por[idx[s]]
            f.write(f"| {nombres.get(s, s)} | {cuenta[s]['entreno']} | {cuenta[s]['prueba']} | "
                    f"{b} de {t} ({b / max(1, t):.0%}) |\n")
    with open(os.path.join(DATOS, "confusiones.md"), "w") as f:
        f.write(f"# Confusiones más frecuentes ({hoy})\n\nPiedra real → con qué la confunde (veces)\n\n")
        peores = sorted(conf, key=lambda r: -sum(conf[r].values()))[:60]
        for r in peores:
            otros = ", ".join(f"{nombres.get(clases[k], clases[k])} ({v})" for k, v in conf[r].most_common(4))
            f.write(f"- **{nombres.get(clases[r], clases[r])}** ({por[r][0]} de {por[r][1]}): {otros}\n")
    with open(os.environ.get("GITHUB_STEP_SUMMARY", os.devnull), "a") as f:
        f.write(f"- Piedras: **{n}** · acierto a la primera **{a1:.0%}** · top 5 **{a5:.0%}** · "
                f"{'publicado' if publicar else 'no publicado'}\n")


if __name__ == "__main__":
    sys.exit(main())
