from pathlib import Path
import base64, json, csv, hashlib
import argparse, shutil
parser = argparse.ArgumentParser(description="Preparar la prueba autónoma de Reloj Astral")
parser.add_argument("pesos", type=Path, help="Carpeta con minerales-ima.tflite, etiquetas.txt y creditos-originales.csv")
parser.add_argument("runtime", type=Path, help="Directorio wasm del paquete @tensorflow/tfjs-tflite")
parser.add_argument("salida", type=Path)
parser.add_argument("--perfiles", action="store_true", help="Incluir el ajuste aprendido con las referencias del piloto")
args=parser.parse_args()
A = Path(__file__).resolve().parent
P = A/"piloto"
C = A.parent
W,T,R = args.runtime, args.pesos, args.salida
R.mkdir(exist_ok=True,parents=True)
(R/"Creditos").mkdir(exist_ok=True)
(R/"Datos").mkdir(exist_ok=True)
for path in [T/"creditos-originales.csv",P/"creditos-galeria.csv",P/"FUENTE.md",A/"Apache-2.0.txt"]:
    shutil.copy(path,R/"Creditos"/path.name)
for path in [P/"cobertura.csv",C/"universal"/"especies.csv",P/"evaluacion.json",P/"informe.md"]:
    shutil.copy(path,R/"Datos"/path.name)
shutil.copy(A/"LEEME.txt", R/"LEEME.txt")
es=json.loads((A/"nombres.json").read_text(encoding="utf-8"))
cat={r['slug']:r['nombre'] for r in csv.DictReader(open(C/'datos/catalogo.csv'))}
names=[cat[x] for x in (T/'etiquetas.txt').read_text().splitlines()]
ima=[[r['nombre_ima'],r['estado'],int(r['archivos_directos'] or 0)] for r in csv.DictReader(open(P/'cobertura.csv',encoding='utf-8'))]
trads={x['nombre_en'].casefold():cat[x['slug']] for x in csv.DictReader(open(C/'datos/nombres_en.csv')) if x['slug'] not in 'calcantita-con-coquimbita cuarzo-con-ajoita cuarzo-rosa cuarzo-serifos enstatita-con-diopsido euclasa-azul iolita piedra-tiffany que-sera realgar-y-oropimente serafinita turmalina-marron turmalina-multicolor turmalina-negra turmalina-uvita-sobre-magnesita valentinita-con-estibnita'.split()}
for n,*_ in ima:
 if n.casefold() in trads:es.setdefault(n,trads[n.casefold()])
es.update({'Gypsum':'Yeso','Quartz':'Cuarzo','Realgar':'Rejalgar','Sphalerite':'Esfalerita','Bismuth':'Bismuto','Sulphur':'Azufre','Pyrite':'Pirita','Ice':'Hielo','Cordierite':'Cordierita','Orpiment':'Oropimente','Iron':'Hierro','Platinum':'Platino','Arsenic':'Arsénico','Mercury':'Mercurio','Nickel':'Níquel','Osmium':'Osmio'})
def b64(path):return base64.b64encode(path.read_bytes()).decode()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
model=T/'minerales-ima.tflite'
datos=P/'huellas.i8'
meta=json.load(open(P/'referencias.json'))
assert sha(T/'etiquetas.txt') == '05083a540dc27085d271ab71c81837aa2b064c2c81e4da4cd4321d9d6821a3e6'
assert meta['modelo_sha256']==sha(model) and meta['indice_sha256']==sha(datos)
assert len(names)==380 and len(ima)==6252
meta['referencias']=[{k:r[k] for k in ('nombre_ima','url_pagina')} for r in meta['referencias']]
pistas={
'Acanthite':'Busca un tono gris oscuro y brillo metálico.',
'Albite':'Observa si hay caras planas con estrías finas y paralelas.',
'Alunite':'Puede formar masas compactas blancas o rosadas.',
'Anatase':'Los cristales suelen parecer dos pirámides unidas por la base.',
'Bismuthinite':'Busca haces de agujas o láminas gris plateado.',
'Boleite':'Busca cubos pequeños de azul intenso.',
'Boulangerite':'Observa si hay fibras metálicas gris plomo.',
'Bournonite':'Algunas maclas parecen pequeñas ruedas dentadas.',
'Chalcocite':'Puede verse gris oscuro, con brillo metálico.',
'Clinozoisite':'Busca cristales alargados y estriados.',
'Cobaltite':'En cristales completos, busca caras metálicas con un ligero matiz rosado.',
'Copper':'El cobre fresco suele tener tonos rojizos y puede mostrar una pátina verde.',
'Corundum':'En bruto, puede formar cristales hexagonales con aspecto de barril.',
'Cuprite':'Observa si en los bordes aparece un rojo profundo.',
'Ferberite':'Busca cristales negros aplanados y estriados.',
'Gold':'Busca amarillo metálico y formas irregulares o ramificadas. La foto no confirma oro.',
'Graphite':'Puede mostrar láminas gris oscuro con brillo metálico.',
'Ilvaite':'Busca prismas oscuros con estrías longitudinales.',
'Millerite':'Busca grupos de agujas finas de tono amarillo latón.',
'Mimetite':'Observa cristales amarillos o anaranjados con sección hexagonal.',
'Pyrargyrite':'En aristas delgadas puede verse rojo oscuro.',
'Pyrrhotite':'Observa si tiene color bronce y brillo metálico.',
'Realgar':'Suele ser anaranjado o rojo. Contiene arsénico. Evita manipularlo o producir polvo.',
'Silver':'Busca formas filiformes o ramificadas. Puede tener zonas ennegrecidas.',
'Skutterudite':'Puede mostrar cristales metálicos de color blanco estaño.',
'Sperrylite':'Puede formar cristales cúbicos de aspecto metálico plateado.',
'Stephanite':'Busca cristales oscuros de aspecto seudohexagonal.',
'Strontianite':'Puede formar grupos radiales de cristales claros.',
'Veszelyite':'Busca diminutos cristales de color azul intenso o azul verdoso.',
'Willemite':'Puede formar prismas hexagonales. El color varía mucho.',
'Witherite':'Busca cristales pálidos con forma de doble pirámide seudohexagonal.',
'Wurtzite':'Puede presentar bandas o agregados fibrosos radiales.',
'Amatista':'En bruto, busca prismas de seis lados con terminaciones en punta.',
'Fluorita':'Puede mostrar caras cúbicas o formas octaédricas.',
'Pirita de Hierro':'Suele formar cubos de color latón con caras estriadas.',
'Calcita':'Puede mostrar caras inclinadas en forma de rombo.',
'Cuarzo':'Busca prismas de seis lados con terminaciones puntiagudas.',
'Malaquita':'Puede presentar bandas verdes curvas o concéntricas.',
'Azurita':'Busca cristales o zonas de color azul intenso.'
}
d=dict(pistas=pistas,meta=meta,ima=ima,es=es,labels=names,huellas=b64(datos),shaModelo=sha(model),shaDatos=sha(datos))
template=(A/'plantilla.html').read_text(encoding='utf-8')
comparador=(C/'universal/comparar.js').read_text()
if args.perfiles:
    comp=C/'comparativa'
    d['ajuste']=json.loads((comp/'resultados/perfiles.json').read_text())
    assert d['ajuste']['modelo_sha256']==sha(model) and d['ajuste']['indice_sha256']==sha(datos)
    comparador+='\n'+(comp/'perfiles.js').read_text()
    shutil.copy(comp/'resultados/perfiles.json',R/'Datos'/'perfiles.json')
    shutil.copy(comp/'resultados/resumen.json',R/'Datos'/'comparacion.json')
    shutil.copy(comp/'resultados/casos.csv',R/'Datos'/'casos.csv')
    shutil.copy(comp/'controles.csv',R/'Creditos'/'controles.csv')
    shutil.copy(comp/'verificacion/creditos.csv',R/'Creditos'/'fotos-nuevas.csv')
    shutil.copy(comp/'verificacion/casos.csv',R/'Datos'/'casos-nuevos.csv')
    shutil.copy(comp/'verificacion/resumen.json',R/'Datos'/'comprobacion.json')
    import sys
    sys.path.insert(0, str(comp))
    from informe import informe
    informe(R/'Resultados.html')
    texto=(comp/'GUIA.txt').read_text(encoding='utf-8')
    (R/'LEEME.txt').write_text(texto+'\n\n'+(A/'LEEME.txt').read_text(encoding='utf-8'),encoding='utf-8')

s=template.replace('@@JSON@@',json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')).replace('@@COMPARAR@@',comparador).replace('@@WASMJS@@',(W/'tflite_web_api_cc_simd.js').read_text()).replace('@@WASM@@',b64(W/'tflite_web_api_cc_simd.wasm')).replace('@@MODEL@@',b64(model))
(R/'Abrir.html').write_text(s)
print(len(s),len(meta['referencias']),len(es))
