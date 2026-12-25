/** Comparador sin red para el visor de Reloj Astral.
 * Recibe la salida 1 de TFLite. Las similitudes no son probabilidades.
 * La salida 0 permanece disponible con el diccionario original de etiquetas.
 */
(function (host) {
  "use strict";
  function galeriaIMA(meta, bytes, shaModelo, shaDatos) {
    const n = meta.dimensiones;
    const raw = bytes instanceof Int8Array ? bytes : new Int8Array(bytes);
    if (meta.version !== 1 || n !== 1280 || !meta.referencias.length ||
        meta.modelo_sha256 !== shaModelo || meta.indice_sha256 !== shaDatos ||
        raw.length !== n * meta.referencias.length) {
      throw new Error("Modelo o galería de referencia incompatible");
    }
    const normas = meta.referencias.map((_, i) => {
      let suma = 0;
      for (let k = i * n; k < (i+1) * n; k++) suma += raw[k] * raw[k];
      if (!suma) throw new Error("Referencia vacía");
      return Math.sqrt(suma);
    });
    function comparar(vector, minimo = null) {
      if (vector.length !== n || (minimo !== null &&
        (!Number.isFinite(minimo) || minimo < -1 || minimo > 1))) {
        throw new Error("Longitud o umbral incorrecto");
      }
      let norma = 0;
      for (let k = 0; k < n; k++) norma += vector[k] * vector[k];
      if (!(norma > 0) || !Number.isFinite(norma)) return [];
      norma = Math.sqrt(norma);
      const resultados = new Map();
      for (let i=0; i<meta.referencias.length; i++) {
        const ref = meta.referencias[i];
        let producto = 0;
        for (let j=0; j<n; j++) producto += raw[i*n+j] * vector[j];
        const similitud = producto / (norma * normas[i]);
        if (minimo !== null && similitud < minimo) continue;
        const previo = resultados.get(ref.nombre_ima);
        if (!previo || similitud > previo.similitud) {
          resultados.set(ref.nombre_ima, {
            nombre_ima: ref.nombre_ima, similitud, fuente: ref.url_pagina,
          });
        }
      }
      return [...resultados.values()].sort((a,b) => b.similitud-a.similitud).slice(0,3);
    }
    return comparar;
  }
  if (typeof module !== "undefined" && module.exports) module.exports = galeriaIMA;
  else host.galeriaIMA = galeriaIMA;
})(globalThis);
