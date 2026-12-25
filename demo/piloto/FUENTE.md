# Procedencia del catálogo

El archivo `especies.csv` es una adaptación de [The New IMA List of Minerals — A Work in Progress, noviembre de 2026](https://cnmnc.units.it/files/editor/IMA_Master_List_(2026-11).pdf), de la [Comisión de Nuevos Minerales, Nomenclatura y Clasificación de la Asociación Mineralógica Internacional](https://cnmnc.units.it/) (IMA-CNMNC). La lista original identifica a sus colaboradores en las páginas 1 y 2.

La fuente y el CSV se distribuyen bajo [Creative Commons Reconocimiento-CompartirIgual 3.0 Unported](https://creativecommons.org/licenses/by-sa/3.0/). Se han extraído el nombre y el estado, conservando el número de página para poder cotejarlos. Se han unido las partes de sufijos tipográficos. Se omiten fórmulas, localidades y referencias. El uso de esta fuente no implica que la IMA avale la herramienta.

Para reproducir el archivo con PyMuPDF 1.26.6, ejecutar `python universal/catalogo.py ruta-al-pdf`. El resumen SHA-256 del PDF usado es `1d601b972af5c90d80e1ba2c7289091cf629a8a38bd4bdc629c26f761a0a6a14`.

La edición incluye 6.252 entradas. A indica aprobación, G indica una especie histórica reconocida, Rd indica redefinición, Rn indica cambio de nombre y Q indica validez dudosa. Las 96 entradas Q se conservan para consulta y se omiten en la propuesta automática. La licencia de la lista es independiente de la de los ejemplares fotografiados y de la del modelo.
