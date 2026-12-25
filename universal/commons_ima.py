"""Ruta abierta desde Commons. Etiqueta por categoría directa y título concordante."""
import csv
import re
import sys
from collections import Counter

from catalogo import BASE, clave, indice
from museo import PILOTO

sys.path.insert(0,str(BASE.parent/'scripts'))
from comun import COMMONS_API, api, sin_html
from recolectar import detalles, licencia_valida

# El catálogo solo admite enlaces a una especie concreta. Los elementos con otros
# usos requieren categorías de ejemplares y no se buscan por su nombre genérico.
ESPECIALES = {'Copper':'Native copper', 'Gold':'Native gold', 'Silver':'Native silver'}
APOYO = ['Acanthite','Albite','Alunite','Bismuthinite','Boulangerite','Carrollite',
         'Cerargyrite','Clinozoisite','Columbite-(Fe)','Ferberite','Freibergite',
         'Hessonite','Ilvaite','Linarite','Millerite','Molybdenite','Pyrargyrite',
         'Pyrrhotite','Skutterudite','Sperrylite','Stephanite','Strontianite',
         'Tennantite-(Fe)','Veszelyite','Willemite','Witherite']


def titulo_admisible(titulo,nombre):
    # Exigir el nombre al comienzo como palabra completa. Evitar asociaciones
    # y textos abiertos. Admitir números de inventario y monográficos.
    t=titulo.removeprefix('File:').replace('_',' ').strip()
    if not re.search(r'(?i)\.(?:jpg|jpeg|png)$', t):
        return False
    raiz=t.rsplit('.',1)[0].strip()
    return bool(re.fullmatch(
        r'(?:native )?'+re.escape(nombre)+r'(?:[ -](?:[a-z]{0,4}\d{1,10}[a-z]?))?',
        raiz,flags=re.I))


def referenciar(nombres=None, maximo=8):
    cat = indice()
    with (BASE.parent/'datos'/'fotos.csv').open(encoding='utf-8',newline='') as f:
        vistos = {r['pageid'] for r in csv.DictReader(f)}
    grupos = set()
    conteo = Counter()
    pendientes = list(dict.fromkeys(PILOTO+APOYO)) if nombres is None else nombres
    for nombre in pendientes:
        entrada=cat.get(clave(nombre))
        if not entrada or entrada['estado']=='Q':
            continue
        nombre=entrada['nombre_ima']
        categoria=ESPECIALES.get(nombre,nombre)
        try:
            resp=api(COMMONS_API,action='query',list='categorymembers',
                     cmtitle='Category:'+categoria,cmtype='file',cmlimit='500')
            pids=[str(x['pageid']) for x in resp['query']['categorymembers']
                  if str(x['pageid']) not in vistos and titulo_admisible(x['title'],nombre)]
            if not pids:
                continue
            paginas=detalles(pids[:50])
        except Exception as e:
            print('Categoría omitida',nombre,type(e).__name__,getattr(e,'code',''))
            continue
        for pg in paginas:
            titulo=pg.get('title','')
            info=(pg.get('imageinfo') or [{}])[0]
            meta=info.get('extmetadata') or {}
            licencia,enlace=licencia_valida(meta)
            autor=sin_html(meta.get('Artist',{}).get('value',''))
            foto=info.get('thumburl','')
            pagina=info.get('descriptionurl','')
            ident=str(pg.get('pageid',''))
            if not (titulo_admisible(titulo,nombre) and licencia and autor and pagina
                    and info.get('mime') in {'image/jpeg','image/png'}
                    and min(info.get('width',0),info.get('height',0))>=300
                    and foto.startswith(('https://thumb.wikimedia.org/','https://upload.wikimedia.org/'))
                    and ident not in vistos):
                continue
            if licencia.lower().startswith('cc by') and not enlace:
                continue
            # Conservar una sola toma de series numeradas del mismo autor.
            serie=re.sub(r'(?i)(?:\d{1,3}|(?<=\d)[a-z])?\.[a-z]+$','',titulo).casefold()
            grupo=(autor,serie)
            if grupo in grupos:
                continue
            grupos.add(grupo)
            vistos.add(ident)
            conteo[nombre]+=1
            yield dict(nombre_ima=nombre,ejemplar='commons:'+ident,titulo=titulo,
                       url_pagina=pagina,url_foto=foto,autor=autor,licencia=licencia,url_licencia=enlace)
            if conteo[nombre]>=maximo:
                break
    print('Commons, referencias por especie',dict(conteo),flush=True)
