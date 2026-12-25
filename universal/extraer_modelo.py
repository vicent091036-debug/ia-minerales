"""Crea una copia TFLite de dos salidas sin alterar pesos ni orden de etiquetas."""
from pathlib import Path
import argparse

import flatbuffers
import numpy as np
from ai_edge_litert import schema_py_generated as esquema
from ai_edge_litert.interpreter import Interpreter


def abrir(ruta):
    modelo = Interpreter(model_path=str(ruta), num_threads=2)
    modelo.allocate_tensors()
    return modelo


def ampliar(original, destino):
    original, destino = Path(original), Path(destino)
    if original.resolve() == destino.resolve():
        raise ValueError('Usar una ruta nueva para conservar el original')
    datos = original.read_bytes()
    if datos[4:8] != b'TFL3':
        raise ValueError('Formato TFLite no reconocido')
    red = esquema.ModelT.InitFromObj(esquema.Model.GetRootAsModel(datos, 0))
    sub = red.subgraphs[0]
    if len(sub.outputs) != 1:
        raise ValueError('Se esperaba una sola salida')
    productores = {int(t):op for op in sub.operators for t in op.outputs}
    def entrada(tensor, operacion):
        op = productores[int(tensor)]
        if red.operatorCodes[op.opcodeIndex].builtinCode != operacion:
            raise ValueError('Cabecera del modelo incompatible')
        return int(op.inputs[0])
    logits = entrada(sub.outputs[0], esquema.BuiltinOperator.SOFTMAX)
    huella = entrada(logits, esquema.BuiltinOperator.FULLY_CONNECTED)
    t = sub.tensors[huella]
    if list(t.shape) != [1,1280] or t.type != esquema.TensorType.FLOAT32:
        raise ValueError('Se necesita una salida de huellas [1,1280] float32')
    sub.outputs = np.array([int(sub.outputs[0]), huella], dtype=np.int32)
    for firma in red.signatureDefs or []:
        if firma.subgraphIndex == 0:
            salida = esquema.TensorMapT()
            salida.name, salida.tensorIndex = b'huella', huella
            firma.outputs.append(salida)
    b = flatbuffers.Builder(0)
    b.Finish(red.Pack(b), file_identifier=b'TFL3')
    nuevo = bytes(b.Output())
    # Detección de cambios de comportamiento, sin usar fotos de prueba para elegir el modelo.
    a = abrir(original)
    c = Interpreter(model_content=nuevo, num_threads=2)
    c.allocate_tensors()
    if list(c.get_output_details()[1]['shape']) != [1,1280]:
        raise ValueError('El orden de salidas no es el esperado')
    for semilla in range(3):
        x = np.random.default_rng(semilla).integers(
            0,256,(1,288,288,3),dtype=np.uint8).astype('float32')
        for motor in [a,c]:
            motor.set_tensor(motor.get_input_details()[0]['index'], x)
            motor.invoke()
        p, q = [motor.get_tensor(motor.get_output_details()[0]['index']) for motor in (a,c)]
        np.testing.assert_allclose(p, q, rtol=1e-4, atol=1e-6)
        features = c.get_tensor(c.get_output_details()[1]['index'])
        if not np.all(np.isfinite(features)) or np.linalg.norm(features) < 1e-8:
            raise ValueError('Huella inválida')
        print('Diferencia máxima en la salida original',float(np.max(np.abs(p-q))))
    destino.write_bytes(nuevo)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('original')
    p.add_argument('destino')
    args = p.parse_args()
    ampliar(args.original, args.destino)
