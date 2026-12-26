/** Perfiles visuales locales. Usa solo la segunda salida de la copia TFLite. */
(function(host) {
  "use strict";
  function crearPerfiles(meta, datos, ajuste) {
    const n = meta.dimensiones, pesos = ajuste.pesos;
    const refs = meta.referencias, x = new Int8Array(datos);
    if (n !== 1280 || x.length !== refs.length*n || pesos.length !== n ||
        ajuste.indice_sha256 !== meta.indice_sha256 || ajuste.modelo_sha256 !== meta.modelo_sha256 ||
        !pesos.every(t => Number.isFinite(t) && t>0)) throw new Error("Perfiles incompatibles");
    function unidad(v, ponderar) {
      if (v.length!==n) throw new Error("Longitud incorrecta");
      const a = Float64Array.from(v,(s,j)=>ponderar?s*pesos[j]:s);
      const norma = Math.hypot(...a);
      if (!Number.isFinite(norma) || norma<=0) throw new Error("Huella incorrecta");
      return a.map(t=>t/norma);
    }
    function producto(a,b) {
      let d=0;
      for(let j=0;j<n;j++) d+=a[j]*b[j];
      return d;
    }
    const base=refs.map((r,i)=>({...r,v:unidad(x.subarray(i*n,(i+1)*n),true)}));
    return function calcular(huella, personales=[]) {
      const consulta=unidad(huella,true);
      const grupos=new Map();
      for (const r of [...base,...personales.map(p=>({...p,v:unidad(p.h,true)}))]) {
        if(!grupos.has(r.nombre_ima)) grupos.set(r.nombre_ima,
          {suma:new Float64Array(n), mejor:-Infinity});
        const g=grupos.get(r.nombre_ima);
        for(let j=0;j<n;j++)g.suma[j]+=r.v[j];
        const sim=producto(consulta,r.v);
        if(sim>g.mejor){g.mejor=sim;g.referencia=r}
      }
      const lista=[];
      for (const [nombre_ima,g] of grupos) {
        const similitud=producto(consulta,unidad(g.suma,false));
        lista.push({nombre_ima,similitud,fuente:g.referencia.url_pagina,
                    autor:g.referencia.h?g.referencia.autor:undefined});
      }
      return lista.sort((a,b)=>b.similitud-a.similitud).slice(0,3);
    };
  }
  if(typeof module!=="undefined" && module.exports) module.exports=crearPerfiles;
  else host.crearPerfiles=crearPerfiles;
})(globalThis);
