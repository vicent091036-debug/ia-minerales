"""Inventario previo. Las categorías pueden contener archivos inadecuados."""
import csv
from collections import Counter
import json
from pathlib import Path
import sys
import urllib.parse

from catalogo import indice
from commons_ima import ESPECIALES
from comun import COMMONS_API, pedir


def lote(titulos):
    params=dict(action='query',prop='categoryinfo',titles='|'.join(titulos),
                format='json',formatversion=2,maxlag=30)
    res=pedir(COMMONS_API+'?'+urllib.parse.urlencode(params),intentos=2)
    if 'query' not in res:
        raise ValueError('Respuesta sin categorías')
    q=res['query']
    norm={x['from']:x['to'] for x in q.get('normalized',[])}
    datos={x['title']:x.get('categoryinfo',{}).get('files',0) for x in q['pages']}
    return {t:datos.get(norm.get(t,t)) for t in titulos}


def comprobar(destino, consulta=lote):
    filas=list(indice().values())
    titulos=['Category:'+ESPECIALES.get(r['nombre_ima'],r['nombre_ima'])
             for r in filas if r['estado']!='Q']
    n_archivos={}
    fallos=0
    for i in range(0,len(titulos),50):
        try:
            n_archivos.update(consulta(titulos[i:i+50]))
            fallos=0
        except Exception as e:
            print('Lote sin respuesta',i,type(e).__name__,getattr(e,'code',''),flush=True)
            fallos+=1
            if fallos>=3:
                break
        if i%1000==0:
            print('Categorías consultadas',len(n_archivos),flush=True)
    total=Counter()
    with Path(destino).open('w',encoding='utf-8',newline='') as f:
        out=csv.writer(f)
        out.writerow(['nombre_ima','estado','pagina_pdf','categoria_buscada','archivos_directos','situacion'])
        for r in filas:
            nombre=r['nombre_ima']
            cat='Category:'+ESPECIALES.get(nombre,nombre)
            n=n_archivos.get(cat)
            if r['estado']=='Q':
                situacion='dudosa'
            elif n is None:
                situacion='sin_respuesta'
            elif n==0:
                situacion='sin_archivos_directos'
            else:
                situacion='por_filtrar'
            total[situacion]+=1
            out.writerow([nombre,r['estado'],r['pagina_pdf'],cat,n,situacion])
    return total


if __name__=='__main__':
    total=comprobar(sys.argv[1])
    print('Inventario de nombres',dict(total))
    if total['sin_respuesta']>=6156:
        raise RuntimeError('No se pudo consultar Commons')
