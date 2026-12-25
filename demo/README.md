# Comparador experimental sin conexión

El piloto de Commons produjo 173 referencias de 32 especies y 57 pruebas con 29 especies representadas. Se acertaron 28 primeras opciones y 37 de las listas de tres. De las 57 pruebas, 56 son del mismo fotógrafo. Esta muestra pequeña evalúa recuperación en la galería. No es una medición de campo, ni de las 380 clases, ni de todas las especies IMA.

Las 6.252 entradas científicas contienen 96 especies de validez dudosa. Se admite incorporar a la sesión una referencia propia para cualquiera de las otras 6.156. Las referencias nuevas no se transmiten y se pierden al cerrar. Se exige confirmación de identificación y licencia. El motor y el catálogo son locales. No se ha modificado la APK de Android.

- [Piloto fotográfico](https://github.com/vicent091036-debug/ia-minerales/actions/runs/51791530164)
- [Cobertura por nombres](https://github.com/vicent091036-debug/ia-minerales/actions/runs/51791811044)
- [Verificación de la galería independiente](https://github.com/vicent091036-debug/ia-minerales/actions/runs/51792354973)

El inventario detectó 3.797 nombres con archivos directos en la categoría buscada. Es una pista de búsqueda. Un archivo puede ser un diagrama o una fotografía mal clasificada. Los créditos de cada muestra están en piloto/creditos-galeria.csv y la licencia del inventario en piloto/FUENTE.md. Las huellas de similitud proceden de las fotos de la galería, redimensionadas y recortadas. No se incluyen las imágenes. Los datos adaptados de CC BY-SA conservan las condiciones de sus fuentes.

## Reproducir la prueba en Linux

Partir de la raíz del proyecto con Python 3.12 y npm. La ejecución local solo lee los datos de este piloto. Se requiere conexión para la preparación. El HTML generado se puede usar después sin conexión.

```sh
python -m venv .venv-ima
. .venv-ima/bin/activate
pip install -r universal/requirements.txt
mkdir -p modelo/ima
url=https://github.com/vicent091036-debug/ia-minerales/releases/download/modelo-20261220-0533
curl -fsSL "$url/minerales.tflite" -o modelo/ima/original.tflite
curl -fsSL "$url/etiquetas.txt" -o modelo/ima/etiquetas.txt
curl -fsSL "$url/creditos.csv" -o modelo/ima/creditos-originales.csv
python universal/extraer_modelo.py modelo/ima/original.tflite modelo/ima/minerales-ima.tflite
npm install --prefix modelo/ima --no-audit --ignore-scripts --legacy-peer-deps @tensorflow/tfjs-tflite@0.0.1-alpha.10
python demo/crear.py modelo/ima modelo/ima/node_modules/@tensorflow/tfjs-tflite/wasm modelo/resultado
```

La galería está vinculada al hash del TFLite ampliado. Cualquier cambio de pesos o representación exige volver a generar las huellas. El aviso de parecido débil es orientativo. Una referencia puede ser insuficiente para distinguir variedades o diferentes presentaciones. Se requieren más ejemplares, evaluación independiente y fotografías de móviles.
