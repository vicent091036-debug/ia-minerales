"""Reproduce el índice científico a partir de la lista oficial IMA-CNMNC."""
import argparse
import csv
import hashlib
import pathlib
import re
import unicodedata
from collections import Counter

EDICION = '2026-11'
FUENTE = 'https://cnmnc.units.it/files/editor/IMA_Master_List_(2026-11).pdf'
BASE = pathlib.Path(__file__).resolve().parent
LISTA = BASE / 'especies.csv'
ESTADOS = {'A', 'G', 'Rd', 'Rn', 'Q'}


def clave(nombre):
    # Mantener diacríticos y sufijos que distinguen especies.
    return unicodedata.normalize('NFC', ' '.join(nombre.split())).casefold()


def indice(ruta=LISTA):
    with open(ruta, encoding='utf-8', newline='') as f:
        filas = list(csv.DictReader(f))
    por_nombre = {clave(r['nombre_ima']): r for r in filas}
    if not filas or len(filas) != len(por_nombre) or any(
        x['estado'] not in ESTADOS or not x['nombre_ima'] for x in filas
    ):
        raise ValueError('Catálogo IMA vacío, duplicado o con estados desconocidos')
    return por_nombre


def extraer(ruta):
    import pymupdf
    doc = pymupdf.open(ruta)
    intro = ' '.join(doc[0].get_text().split())
    total = int(re.search(r'on the (\d+) currently valid species', intro)[1])
    if 'Updated: November 2026' not in intro or total != 6252:
        raise ValueError('La edición cambió. Comprobar estructura, licencia y recuento.')
    registros = []
    for pagina in range(2, len(doc)):
        items = doc[pagina].get_text('words')
        estados = [w for w in items if 362 < w[0] < 391.4 and w[4] in ESTADOS]
        for col in estados:
            partes = sorted(w for w in items if w[0] < 165.5 and abs(w[1]-col[1]) < 4)
            if not partes or not 17 < partes[0][0] < 20:
                raise ValueError(f'Fila incompleta en página {pagina + 1}')
            # La tabla separa visualmente los sufijos de los politipos.
            nombre = ''.join(w[4] for w in partes)
            if nombre == 'BaumhaueriteII':
                nombre = 'Baumhauerite II'
            registros.append((unicodedata.normalize('NFC', nombre), col[4], pagina+1))
    cantidades = Counter(r[1] for r in registros)
    if (len(registros) != total or len({clave(r[0]) for r in registros}) != total
            or cantidades != {'A':4325, 'G':1128, 'Rd':413, 'Rn':290, 'Q':96}):
        raise ValueError(f'Extracción incompleta. {cantidades}')
    return registros


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pdf', type=pathlib.Path)
    p.add_argument('--salida', type=pathlib.Path, default=LISTA)
    args = p.parse_args()
    rows = extraer(args.pdf)
    with args.salida.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['nombre_ima', 'estado', 'pagina_pdf'])
        writer.writerows(rows)
    print(f'{len(rows)} nombres únicos. PDF {hashlib.sha256(args.pdf.read_bytes()).hexdigest()}')
