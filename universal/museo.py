"""Recupera fichas del Smithsonian. Un ejemplar, una imagen CC0, nombre exacto IMA."""
import csv
import json
import os
from pathlib import Path
import time
import urllib.parse
import urllib.request

from catalogo import BASE, clave, indice

URL = 'https://api.si.edu/openaccess/api/v1.0/search'
PILOTO = ('Sphalerite Gold Silver Copper Bournonite Anatase Cobaltite Bismuthinite '
          'Wurtzite Realgar Gypsum Graphite Corundum Boleite Chalcocite Mimetite Cuprite '
          'Stibnite Halite Pyrite Quartz Fluorite Calcite Malachite Azurite Magnetite').split()
AUTOR = 'Smithsonian Institution, National Museum of Natural History'
LICENCIA = 'https://creativecommons.org/publicdomain/zero/1.0/'
ULTIMA = 0


def descargar(url, max_bytes=8_000_000):
    global ULTIMA
    u = urllib.parse.urlsplit(url)
    if u.scheme != 'https' or u.hostname not in {'api.si.edu','ids.si.edu','thumb.wikimedia.org','upload.wikimedia.org'}:
        raise ValueError('Dominio no aprobado')
    time.sleep(max(0, .55 - (time.monotonic() - ULTIMA)))
    ULTIMA = time.monotonic()
    req = urllib.request.Request(url, headers={'User-Agent':'IA-minerales/0.1 (https://github.com/vicent091036-debug/ia-minerales) python-urllib'})
    with urllib.request.urlopen(req,timeout=20) as f:
        contenido = f.read(max_bytes+1)
    if len(contenido)>max_bytes:
        raise ValueError('Archivo demasiado grande')
    return contenido


def conocidas():
    vistas = set()
    with (BASE.parent/'datos'/'fotos.csv').open(encoding='utf-8',newline='') as f:
        for foto in csv.DictReader(f):
            if foto['pageid'].startswith('si:'):
                vistas.add(foto['pageid'].rsplit(':',1)[0][3:])
                if foto['url_pagina']:
                    vistas.add(foto['url_pagina'].split('://')[-1])
    return vistas


def validar(fila, catalogo):
    ident = fila.get('id')
    titulo = fila.get('title') or ''
    entrada = catalogo.get(clave(titulo))
    if not ident or not entrada or entrada['estado']=='Q':
        return
    c = fila.get('content') or {}
    d = c.get('descriptiveNonRepeating') or {}
    if d.get('unit_code','NMNHMINSCI') != 'NMNHMINSCI':
        return
    pagina = d.get('record_link') or ''
    if not pagina.startswith(('https://','http://')):
        return
    for imagen in (d.get('online_media') or {}).get('media',[]):
        if (imagen.get('type')!='Images' or
                (imagen.get('usage') or {}).get('access') != 'CC0'):
            continue
        url = imagen.get('content') or imagen.get('thumbnail') or ''
        if not url.startswith('https://ids.si.edu/'):
            continue
        if 'deliveryService' in url and 'max=' not in url:
            url+='&max=400'
        return dict(nombre_ima=entrada['nombre_ima'], ejemplar=ident, titulo=titulo,
                    url_pagina=pagina, url_foto=url, autor=AUTOR, licencia='CC0',
                    url_licencia=LICENCIA)


def buscar(consulta, inicio=0):
    params = {'q':consulta, 'rows':100, 'start':inicio,
              'api_key':os.environ.get('SMITHSONIAN_API_KEY') or 'DEMO_KEY'}
    datos = json.loads(descargar(URL+'?'+urllib.parse.urlencode(params),30_000_000))
    if not isinstance(datos.get('response',{}).get('rows'),list):
        raise ValueError('El museo no devolvió resultados válidos')
    return datos['response']


def recuperar(paginas=0, inicio=0, maximo=9):
    catalogo = indice()
    vistas = conocidas()
    consultas = [(f'"{n}" AND unit_code:NMNHMINSCI AND online_media_type:Images',0,n)
                 for n in PILOTO]
    if paginas:
        consultas = [('unit_code:NMNHMINSCI AND online_media_type:Images',100*i,None)
                     for i in range(inicio,inicio+paginas)]
    conteos = {}
    fallos = 0
    for consulta, offset, nombre in consultas:
        try:
            res = buscar(consulta,offset)
        except Exception as e:
            # No incluir URL, parámetros ni credenciales en el registro.
            print('Consulta omitida',nombre or offset,type(e).__name__,getattr(e,'code',''))
            fallos += 1
            if fallos>=3:
                break
            continue
        fallos = 0
        for fila in res['rows']:
            ref = validar(fila,catalogo)
            if ref is None or (nombre and ref['nombre_ima']!=nombre):
                continue
            n=ref['nombre_ima']
            claves = {ref['ejemplar'],ref['url_foto'].split('&max=')[0],
                      ref['url_pagina'].split('://')[-1]}
            if claves & vistas or conteos.get(n,0)>=maximo:
                continue
            vistas.update(claves)
            conteos[n] = conteos.get(n,0)+1
            yield ref
        if paginas and len(res['rows'])<100:
            break
    print('Fichas nuevas por especie',conteos,flush=True)
