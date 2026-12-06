# IA de minerales

Modelo pequeño (TFLite, unos 6 MB) que reconoce piedras desde una foto, dentro del móvil y sin internet.
Se entrena solo cada día en GitHub Actions, con fotos de licencia libre de Wikimedia Commons.

## Qué hace cada día

Se ejecuta solo cada noche a las 3 (hora de España). También se puede lanzar a mano desde la pestaña *Actions* → *Run workflow*.

0. **Piedras nuevas** (`scripts/actualizar_catalogo.py`): si existe el secreto `CATALOGO_TOKEN` (token de GitHub de solo lectura del repo de la app), trae el catálogo más reciente. Las piedras nuevas se buscan en Commons y entran en el modelo en cuanto tienen fotos suficientes.

1. **Une piedras con Commons** (`scripts/mapear_piedras.py`): busca en Wikidata la categoría de Commons de cada piedra de `datos/catalogo.csv`. Resultado en `datos/piedras.csv`. Si una fila está mal, se corrige a mano y se pone `manual` en `estado`.
2. **Busca fotos nuevas** (`scripts/recolectar.py`): mira las fotos marcadas en Commons como «representa: esta piedra» y la categoría de la piedra con hasta tres niveles de subcategorías, empezando cada día por las piedras que lleva más tiempo sin revisar. Solo acepta CC0, CC BY, CC BY-SA y dominio público, leyendo la licencia oficial de cada archivo. Sin licencia clara, sin autor o con restricciones, se descarta. Todo queda en `datos/fotos.csv` (autor, licencia y enlace) y `datos/descartadas.csv` (con el motivo).
2b. **Smithsonian** (`scripts/recolectar_smithsonian.py`): fotos CC0 de la colección de minerales del museo de Historia Natural del Smithsonian, con el nombre puesto por sus expertos. Necesita una clave gratuita de api.data.gov guardada como secreto `SMITHSONIAN_API_KEY` (Settings → Secrets and variables → Actions). Sin clave, se salta.
3. **Descarga** las fotos nuevas en tamaño pequeño (330 px) a la caché de Actions. Las fotos no se guardan en el repo.
4. **Entrena** (`scripts/entrenar.py`) sobre MobileNetV3: primero solo la última capa y después un ajuste fino de la parte alta del modelo base con las fotos giradas, recortadas y con otra luz, que se guarda y continúa cada noche. Se queda con el que más acierte, mide aciertos con las fotos de prueba (el 20 % de cada piedra, que nunca se usan para entrenar) y exporta `minerales.tflite`.
5. Si el modelo es igual o mejor que el anterior, o reconoce más piedras, se publica como *Release* con `etiquetas.txt`, `info.json` y `creditos.csv`.

El informe del último día está en `datos/informe.md` y la evolución en `datos/historial.csv`.

## Para la app

- Entrada: foto RGB de 288 × 288 (modelo EfficientNetV2-S desde el 06-12-2026; antes MobileNetV3 a 224), valores 0-255 en float32, sin normalizar.
- Salida: probabilidad de cada piedra, en el orden de `etiquetas.txt` (son los `slug` del catálogo).
- Mostrar las 5 más probables. Los créditos de las fotos (`creditos.csv`) deben ir en la app.

## Ritmo y límites

Los límites del día están arriba del archivo del workflow (`IA_MAX_DIA`, `IA_MAX_POR_PIEDRA`...).
El robot se identifica ante Wikimedia con la dirección de este repositorio y hace una petición cada medio segundo.
Commons tiene un número limitado de fotos por piedra: al principio entran cientos al día y después el ritmo baja.

## Fuentes que no se usan, y por qué

- **Pexels y Unsplash:** sus condiciones prohíben la descarga masiva y el uso para aprendizaje automático, y su licencia no es Creative Commons.
- **Mindat:** las fotos tienen derechos de sus autores.
- **Pixabay:** licencia propia, no Creative Commons; fuera de las reglas del proyecto.
