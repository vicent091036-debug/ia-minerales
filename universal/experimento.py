"""Construye una galería portátil y mide la recuperación de otros ejemplares."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import shutil
from pathlib import Path

from PIL import Image

from catalogo import BASE, indice
from motor import Galeria, Motor, guardar, preparar
from museo import recuperar, descargar
from commons_ima import referenciar
from extraer_modelo import ampliar


def salida(out, descripcion):
    print(descripcion, flush=True)
    (out/'informe.md').write_text(descripcion,encoding='utf-8')


def agrupar(fichas, motor, cargar, limite):
    grupos = defaultdict(list)
    vistos = set()
    fallos = 0
    for i,registro in enumerate(fichas):
        if i >= limite:
            break
        try:
            contenido = cargar(registro['url_foto'])
            with Image.open(io.BytesIO(contenido)) as im:
                w,h = im.size
                if min(w,h)<120 or w*h>20_000_000:
                    continue
                foto = preparar(im)
        except Exception as e:
            fallos += 1
            if fallos <= 3:
                print('Foto no disponible',type(e).__name__,getattr(e,'code',''))
            continue
        digest = hashlib.sha256(foto.tobytes()).hexdigest()
        if digest in vistos:
            continue
        vistos.add(digest)
        _,vector = motor.calcular(foto)
        grupos[registro['nombre_ima']].append(({**registro, 'pixeles_sha256':digest},vector))
    print('Descargas fallidas',fallos)
    return grupos


def separar(grupos):
    banco = []
    prueba = []
    for nombre in sorted(grupos):
        elementos = sorted(grupos[nombre],key=lambda t: t[0]['pixeles_sha256'])
        # Los nombres con una sola referencia siguen como distractores.
        n = len(elementos)
        reservar = min(3,n//3)
        banco.extend(elementos[reservar:])
        prueba.extend(elementos[:reservar])
    for campo in ('ejemplar','pixeles_sha256','url_pagina'):
        if {r[campo] for r,_ in banco} & {r[campo] for r,_ in prueba}:
            raise ValueError('Un ejemplar aparece en ambos grupos')
    return banco,prueba


def evaluar(out, firma, grupos):
    banco,prueba = separar(grupos)
    if not banco:
        raise ValueError('Sin referencias válidas. Revisar las fuentes.')
    guardar(out,firma,banco)
    galeria=Galeria(out,firma)
    aciertos=Counter()
    resultado=[]
    for r,vector in prueba:
        top = galeria.buscar(vector)
        opciones = [v['nombre_ima'] for v in top]
        aciertos[1] += r['nombre_ima'] == opciones[0]
        aciertos[3] += r['nombre_ima'] in opciones
        resultado.append(dict(real=r['nombre_ima'],ejemplar=r['ejemplar'],propuestas=top))
    (out/'evaluacion.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
    with (out/'creditos-galeria.csv').open('w',encoding='utf-8',newline='') as f:
        campos = ['grupo',*banco[0][0]]
        w = csv.DictWriter(f,fieldnames=campos)
        w.writeheader()
        for grupo,pares in [('galeria',banco),('prueba',prueba)]:
            for r,_ in pares:
                w.writerow({'grupo':grupo,**r})
    n=len(prueba)
    visibles = sorted(grupos)
    cobertura = len(indice())
    resumen = [
        '# Ensayo de búsqueda por similitud en Reloj Astral','',
        f'Catálogo de {cobertura} entradas IMA. Se excluyen las marcadas Q al buscar referencias.',
        f'Galería con {len(banco)} referencias de {len(visibles)} especies. Se reservaron {n} fotos de {len(set(x["real"] for x in resultado))} especies.',
        '', '## Resultados de recuperación por similitud','']
    if n:
        for k in (1,3):
            resumen.append(f'- Acierto entre las primeras {k} opciones: {aciertos[k]} de {n} ({aciertos[k]/n:.1%}).')
    else:
        resumen.append('Sin suficientes ejemplares distintos para medir aciertos.')
    resumen.extend(['','Cada foto de prueba tiene su especie representada. No se midieron fotos móviles, objetos ajenos ni especies desconocidas. El número de competidoras es el de la galería. Las similitudes no indican probabilidades. Pueden quedar copias entre instituciones o ejemplares con más de una ficha.','', '## Especies representadas','',', '.join(visibles),''])
    salida(out,'\n'.join(resumen))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('original',type=Path)
    p.add_argument('carpeta',type=Path)
    p.add_argument('--paginas',type=int,default=0,help='0 usa la selección piloto. N páginas recorre todas las etiquetas del museo.')
    p.add_argument('--inicio',type=int,default=0)
    p.add_argument('--limite',type=int,default=250)
    p.add_argument('--fuente', choices=['museo','commons'],default='museo')
    args = p.parse_args()
    if args.carpeta.exists() and any(args.carpeta.iterdir()):
        p.error('Usar una carpeta de salida nueva o vacía.')
    out=args.carpeta
    out.mkdir(parents=True,exist_ok=True)
    for nombre in ('especies.csv','FUENTE.md'):
        shutil.copy(BASE/nombre,out/nombre)
    ampliar(args.original,out/'minerales-ima.tflite')
    red=Motor(out/'minerales-ima.tflite')
    if args.fuente=='commons':
        nombres = None
        if args.paginas:
            lista = [r['nombre_ima'] for r in indice().values() if r['estado']!='Q']
            nombres = lista[100*args.inicio:100*(args.inicio+args.paginas)]
        fichas=list(referenciar(nombres))
    else:
        fichas=list(recuperar(args.paginas,args.inicio))
    print('Fotos seleccionadas',len(fichas),flush=True)
    grupos=agrupar(fichas,red,descargar,args.limite)
    evaluar(out,red.firma,grupos)


if __name__ == '__main__':
    main()
