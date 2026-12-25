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
