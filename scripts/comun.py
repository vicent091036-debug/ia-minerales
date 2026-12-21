"""Piezas compartidas: rutas, acceso educado a Wikimedia y lectura/escritura de CSV."""
import csv
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, "datos")
CACHE = os.environ.get("IA_CACHE", os.path.join(RAIZ, "cache"))
FOTOS_DIR = os.path.join(CACHE, "fotos")
MODELO_DIR = os.path.join(RAIZ, "modelo")

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"

# Wikimedia pide que cada robot se identifique con un nombre y una forma de contacto.
# En GitHub Actions usamos la dirección del propio repositorio.
_repo = os.environ.get("GITHUB_REPOSITORY", "")
_contacto = f"https://github.com/{_repo}" if _repo else "proyecto personal"
USER_AGENT = f"IA-minerales/0.1 ({_contacto}) python-urllib"

PAUSA = float(os.environ.get("IA_PAUSA", "0.5"))  # segundos entre peticiones
_ultima = [0.0]


def _esperar():
    falta = PAUSA - (time.time() - _ultima[0])
    if falta > 0:
        time.sleep(falta)
    _ultima[0] = time.time()


def pedir(url, intentos=6, binario=False):
    """GET con pausa entre peticiones y reintentos con espera creciente (429, 5xx, maxlag)."""
    espera = 5
    for n in range(intentos):
        _esperar()
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                datos = r.read()
            if binario:
                return datos
            j = json.loads(datos)
            if "error" in j and j["error"].get("code") == "maxlag":
                time.sleep(espera)
                espera *= 2
                continue
            return j
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and n < intentos - 1:
                ra = e.headers.get("Retry-After")
                time.sleep(min(int(ra), 120) if ra and ra.isdigit() else espera)
                espera *= 2
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if n < intentos - 1:
                time.sleep(espera)
                espera *= 2
                continue
            raise
    raise RuntimeError(f"Sin respuesta tras {intentos} intentos: {url}")


def api(base, **params):
    params.setdefault("format", "json")
    params.setdefault("formatversion", "2")
    # Wikidata suele ir con más retraso que Commons; con 5 s se rechazaban las peticiones.
    params.setdefault("maxlag", "30" if "wikidata" in base else "5")
    return pedir(base + "?" + urllib.parse.urlencode(params))


def leer_csv(nombre):
    ruta = os.path.join(DATOS, nombre)
    if not os.path.exists(ruta):
        return []
    with open(ruta, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def escribir_csv(nombre, filas, campos):
    ruta = os.path.join(DATOS, nombre)
    tmp = ruta + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        for fila in filas:
            w.writerow(fila)
    os.replace(tmp, ruta)


def sin_html(texto):
    texto = re.sub(r"<[^>]+>", " ", texto or "")
    texto = texto.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"\s+", " ", texto).strip()
