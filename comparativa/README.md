# Reloj Astral · Comparación de métodos sin conexión

El objetivo era mejorar la búsqueda de tres candidatas con las fotos ya disponibles. La copia de prueba abre el perfil medio de EfficientNetV2-S. Conserva como opciones el ajuste por contraste, la foto más parecida y la salida original para 380 clases. Se ha cambiado el comparador de la rama de prueba. La red original y el entrenamiento diario siguen separados del ensayo.

## Resultados con fotos nuevas

| Método | A la primera | Entre tres |
|---|---:|---:|
| EfficientNetV2-S, foto más parecida | 48/139 | 90/139 |
| EfficientNetV2-S, perfil medio | 62/139 | 92/139 |
| EfficientNetV2-S, perfil ajustado | 62/139 | 91/139 |
| SigLIP, foto más parecida | 49/139 | 76/139 |
| SigLIP, perfil medio | 56/139 | 90/139 |
| SigLIP, perfil ajustado | 56/139 | 88/139 |

El perfil medio de EfficientNetV2-S recuperó 23 primeros puestos y perdió 9 frente al método anterior. En las listas de tres recuperó 15 y perdió 13. El avance principal está en el orden. Para el objetivo de acertar entre tres la diferencia es pequeña. Se eligió el perfil medio para abrir la prueba después de revisar los resultados. El método previamente elegido para la segunda evaluación era el perfil ajustado.

Los 139 ejemplos nuevos de 27 especies se compararon con las mismas 173 fotografías de referencia de 32 especies. 112 de las nuevas fotos llevan el crédito de Robert M. Lavinsky. Se buscaron otras series en las categorías directas de Commons, hasta seis ejemplos por especie, con prioridad para créditos distintos. Se excluyeron los identificadores del inventario de entrenamiento, los del piloto y las coincidencias por serie, píxeles o distancia de hasta 5 bits en un dHash de 64 bits. No se puede descartar que aparezca la misma pieza con otro encuadre. Las etiquetas se dedujeron de categoría y título. No se verificaron mediante un examen mineralógico.

- [Créditos y separación de las 230 fotos iniciales](../demo/piloto/creditos-galeria.csv)
- [Créditos de las 139 consultas adicionales](verificacion/creditos.csv)
- [Predicciones de las 139 consultas](verificacion/casos.csv) y [recuentos](verificacion/resumen.json)
- [Predicciones del piloto](resultados/casos.csv) y [recuentos por método](resultados/resumen.json)

### Comparación inicial

Se reservaron 57 fotos de 29 especies. De ellas, 56 son de un mismo autor. Se comprobó el hash de los 230 recortes y se reprodujo el orden exacto de las tres propuestas originales para las 57 consultas. Cada modelo procesa el recorte común adaptado a su resolución. Con los mismos criterios de búsqueda se obtuvieron los siguientes recuentos.

| Modelo | Primera con foto similar | Entre tres con foto similar | Entre tres con perfil ajustado |
|---|---:|---:|---:|
| EfficientNetV2-S | 28 | 37 | 40 |
| DINOv2 ViT-S/14 | 19 | 26 | 39 |
| MobileNetV3 Large | 19 | 29 | 36 |
| EfficientNetV2-B0 | 18 | 33 | 38 |
| MobileCLIP-S1 | 29 | 39 | 40 |
| SigLIP ViT-B/16 | 29 | 37 | 44 |
| EfficientNetV2-S y DINOv2 al 50 % | 25 | 37 | Sin medir |

La combinación promedia las dos similitudes de una referencia antes de elegir la mejor foto de cada especie. Ganó cinco casos y perdió cinco entre las tres primeras. También se ensayó una proyección lineal regularizada desde cada modelo ligero o el actual hasta DINOv2, con las 173 referencias. Ninguna superó la búsqueda original. No se entrenaron las redes completas. Los modelos genéricos tienen otro preentrenamiento y los tiempos de CPU de los flujos no equivalen a los de un teléfono.

MobileCLIP y SigLIP marcaron los 42 [controles](controles.csv) seleccionados por sus títulos de plantas y polillas. Cada uno marcó además una foto etiquetada como plata entre las 57 y SigLIP señaló una de cobre entre las 139. Son casos seleccionados para comprobar el filtro. La tasa de errores sobre toda la colección sigue sin medirse. No se elimina ninguna foto.

### Funcionamiento

- La galería guarda vectores con cuantización simétrica por fila a 8 bits. La consulta se conserva en coma flotante. Las comparaciones usan similitud coseno.
- El perfil medio normaliza cada referencia, suma las de la especie y normaliza la suma. El perfil ajustado repondera primero los rasgos con aprendizaje contrastivo supervisado, con 20 iteraciones sobre las 173 referencias. Los pesos aprendidos se distribuyen en [perfiles.json](resultados/perfiles.json). Una nueva foto personal actualiza los perfiles en memoria sin volver a entrenar los pesos.
- La lista de especies de la IMA sirve para buscar e incorporar referencias. En las pruebas cada consulta tenía su especie en la galería. Falta medir el rechazo de especies ausentes y el comportamiento en fotos de móviles. Una similitud alta no confirma la composición.

### Reproducción

Los flujos tienen permisos de lectura y se limitan a la rama experimental. Las fotografías proceden de fuentes con licencia libre identificada. Los créditos acompañan a los datos. Los recortes son temporales y los artefactos de las ejecuciones caducan a los siete días. Si faltan, se deben regenerar los flujos previos en orden. Los identificadores de las tres ejecuciones auxiliares son entradas de la última comprobación. La selección de Commons puede cambiar. La copia CSV conserva la selección utilizada.

1. [Verificación de las fotos](https://github.com/vicent091036-debug/ia-minerales/actions/runs/51795430562)
2. [Comparación visual](https://github.com/vicent091036-debug/ia-minerales/actions/runs/51795749719) y [filtros con texto](https://github.com/vicent091036-debug/ia-minerales/actions/runs/51795775314)
3. [Nuevas consultas](https://github.com/vicent091036-debug/ia-minerales/actions/runs/51796050932) y [prueba de SigLIP](https://github.com/vicent091036-debug/ia-minerales/actions/runs/51943075559)

Desde la raíz, tras preparar el entorno y los archivos de la [guía del comparador](../demo/README.md), se puede generar el informe y la copia sin red sin volver a descargar las fotos.

```sh
python comparativa/informe.py modelo/Resultados.html
OPENBLAS_NUM_THREADS=1 python comparativa/entrenar_perfiles.py
python demo/crear.py modelo/ima modelo/ima/node_modules/@tensorflow/tfjs-tflite/wasm modelo/perfiles --perfiles
```

Para repetir los recuentos con los artefactos, descomprimir los seis archivos de huellas de los flujos de comparación y filtros en `modelo/mediciones`, y el artefacto `comprobacion` en `modelo/nuevas`. El último comando verifica el orden de las tres sugerencias con los mismos vectores en Python y JavaScript. No comprueba diferencias entre el decodificador de imágenes del navegador y Pillow.

```sh
OPENBLAS_NUM_THREADS=1 python comparativa/evaluar.py modelo/mediciones modelo/tablas
python comparativa/test_perfiles.py modelo/mediciones modelo/nuevas
```
