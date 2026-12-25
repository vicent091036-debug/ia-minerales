# Reconocimiento abierto de minerales para Reloj Astral

Prueba independiente. Conserva la predicción original de 380 clases y añade una salida de 1.280 valores para comparar la fotografía con ejemplares de museo. Una especie puede entrar en la galería sin tener una ficha en la app. Cada una necesita al menos una referencia fiable. El índice científico y la cobertura fotográfica se contabilizan por separado.

## Uso

Desde la raíz del proyecto con Python 3.12 en Linux, instalar las dependencias de este experimento en un entorno separado. El modelo original y el orden de etiquetas corresponden a la [versión del 20 de diciembre](https://github.com/vicent091036-debug/ia-minerales/releases/tag/modelo-20261220-0533).

```sh
python -m pip install -r universal/requirements.txt
python -m unittest discover -s universal -v
python universal/experimento.py minerales.tflite resultado
python universal/motor.py resultado foto.jpg
```

La construcción de la galería consulta el Smithsonian Open Access con la clave existente en SMITHSONIAN_API_KEY. Sin ella se usa la cuota pública DEMO_KEY. La última orden funciona sin red. El modo predeterminado ensaya una selección de nombres. Para recorrer cualquier especie IMA presente en la colección, usar por ejemplo `--paginas 10 --inicio 0 --limite 400` al construir una galería nueva. Cada página contiene hasta 100 registros. El número de especies incorporadas depende del material disponible. Los lotes se generan por separado.

## Condiciones del ensayo

- Una referencia por registro de museo, imagen CC0, nombre oficial completo, sin entradas dudosas. Se excluyen los registros históricos del Smithsonian recogidos en datos/fotos.csv. Se descartan copias exactas tras preparar los píxeles. Pueden quedar copias entre instituciones.
- Se reservan entre uno y tres ejemplares cuando hay al menos tres por especie. Los demás forman la galería. El criterio de ranking es la máxima similitud coseno por especie. Las puntuaciones solo expresan semejanza.
- Los ejemplos de validación pertenecen a especies con referencia. Antes de activar la búsqueda en la app hacen falta pruebas independientes con móviles, piezas ajenas y objetos cotidianos, además de calibrar el rechazo. No se debe mostrar una semejanza como probabilidad.
- Ver FUENTE.md para la licencia de la lista de especies. Mantener los créditos originales de la versión, el nuevo creditos-galeria.csv y la atribución de la IMA junto a los archivos generados.

El ensayo de GitHub Actions se limita a la rama experimento/especies-ima, es de solo lectura y guarda un artefacto temporal. No cambia el entrenamiento ni publica versiones.

## Wikimedia y visor Android

El piloto de GitHub usa `python universal/experimento.py base.tflite resultado --fuente commons`. La fuente alternativa del Smithsonian queda disponible de forma local. El primer intento del museo devolvió 403 desde Actions. Para Commons, se exige coincidencia entre categoría directa y título, autor, licencia aprobada y tamaño de origen. Se descartan archivos de la lista histórica y se limita el peso de series del mismo autor. Son filtros conservadores y pueden quedar fotos incorrectas o tomas de la misma piedra. La atribución individual y el enlace de licencia van en creditos-galeria.csv.

La orden `python universal/cobertura.py cobertura.csv` comprueba todas las entradas salvo las dudosas en lotes de 50 categorías. La columna archivos_directos incluye cualquier tipo de archivo y solo mide disponibilidad potencial. Los nombres internacionales no siempre coinciden con la categoría de Commons. Un cero no demuestra que no existan fotos. El marcador [inventario] en un commit de la rama de prueba selecciona solo este modo para no repetir las descargas del piloto.

Para construir referencias de Commons sin depender de las fichas de Reloj Astral, se puede indicar `--fuente commons --paginas 1 --inicio 0` al experimento. Cada página representa 100 nombres elegibles de la IMA en el orden de la lista. El parámetro `--limite` acota las fotos que se descargarán. Un lote es una galería propia. Para ampliar la cobertura real hace falta incorporar y validar más lotes.

### Integración prevista

El móvil carga el TFLite de dos salidas, el orden original de etiquetas y los dos archivos de la galería. Hay que corregir la orientación EXIF, escalar el lado corto a 288 y recortar el centro en RGB float32 de 0 a 255. En Java, usar runForMultipleInputsOutputs con la salida 0 para las 380 puntuaciones y la salida 1 para la huella de 1.280 valores.

El script comparar.js proporciona la función `galeriaIMA(meta, buffer, shaModelo, shaDatos)`. Recibe el JSON de referencias, el ArrayBuffer de huellas.i8 y los dos SHA-256 calculados por Android. Devuelve una función de búsqueda sobre un vector de 1.280 valores. Una especie sin ficha muestra el nombre IMA y su procedencia sin forzarla a ser una de las 380 originales. La app deberá mostrar las dos rutas por separado hasta medirlas en validación. La función devuelve como máximo tres propuestas y admite un mínimo opcional de semejanza. No hay un umbral fiable antes de la calibración. Ejecutar `node universal/test_comparar.js` para comprobar los cálculos.

El código del visor es una pieza de integración. No se ha modificado la aplicación ni compilado una APK.
