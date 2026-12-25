const assert = require("node:assert/strict");
const galeriaIMA = require("./comparar.js");
const meta = {version:1, dimensiones:1280, modelo_sha256:"modelo", indice_sha256:"datos",
  referencias:["Quartz","Quartz","Anatase","Copper","Abellaite"].map(nombre_ima=>({nombre_ima}))};
const datos = new Int8Array(1280*5);
for (let i=0;i<5;i++) datos[1280*i+i]=120;
const buscar=galeriaIMA(meta,datos.buffer,"modelo","datos");
const q = new Float32Array(1280);
q.set([5,4,10,6,9]);
assert.deepEqual(buscar(q).map(x=>x.nombre_ima),["Anatase","Abellaite","Copper"]);
assert.deepEqual(buscar(q,.99),[]);
assert.throws(()=>galeriaIMA(meta,datos.buffer,"otro","datos"));
assert.throws(()=>buscar(new Float32Array(380)));
assert.deepEqual(buscar(new Float32Array(1280)),[]);
console.log("Comparador IMA comprobado");
