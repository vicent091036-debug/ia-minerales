import tempfile
from pathlib import Path
from cobertura import comprobar
import unittest
from unittest.mock import patch
import numpy as np
from catalogo import indice
from commons_ima import titulo_admisible
from experimento import separar
from motor import Galeria,guardar
from museo import recuperar,validar,conocidas


def ficha(nombre, imagen='CC0'):
    return {'id':'prueba','title':nombre,'content':{'descriptiveNonRepeating':{
        'unit_code':'NMNHMINSCI','record_link':'https://n2t.net/ejemplo',
        'online_media':{'media':[{'type':'Images','usage':{'access':imagen},
                                'content':'https://ids.si.edu/ids/ejemplo'}]}}}}


class Pruebas(unittest.TestCase):
    def test_inventario_completo(self):
        with tempfile.TemporaryDirectory() as tmp:
            total=comprobar(Path(tmp)/'todos.csv',lambda t:{i:1 for i in t})
            self.assertEqual(total,{'por_filtrar':6156,'dudosa':96})

    def test_commons(self):
        for titulo in ('File:Quartz-12673.jpg','File:Quartz 12.JPG'):
            self.assertTrue(titulo_admisible(titulo,'Quartz'))
        for titulo in ('File:Quartz-Rutile-123.jpg','File:Quartzit.jpg','File:Quartz mine.jpg',
                       'File:Ruby Tiger.jpg','File:Quartz-overview.png'):
            self.assertFalse(titulo_admisible(titulo,'Quartz'))

    def test_fuente(self):
        lista=indice()
        self.assertEqual(len(lista),6252)
        self.assertEqual(sum(r['estado']=='Q' for r in lista.values()),96)
        self.assertIsNotNone(validar(ficha('Sphalerite'),lista))
        for nombre in ('Golden tiger’s eye','Quartz (var. amethyst)','Adenium','Harpyia milhauseri','Baumhauerite II','Quartz (?)'):
            self.assertIsNone(validar(ficha(nombre),lista))
        self.assertIsNone(validar(ficha('Quartz','CC BY-NC'),lista))
        self.assertGreaterEqual(len(conocidas()),1660)

    def test_catalogo_independiente(self):
        with patch('museo.buscar',return_value={'rows':[ficha('Abellaite')]*2}):
            resultado=list(recuperar(paginas=1))
        self.assertEqual([x['nombre_ima'] for x in resultado],['Abellaite'])

    def test_orden_y_rechazo(self):
        x,y,z = np.eye(3,1280,dtype=np.float32)
        fila=lambda n: dict(nombre_ima=n,url_pagina='https://n2t.net/ficha')
        with tempfile.TemporaryDirectory() as tmp:
            guardar(tmp,'modelo-A',[(fila('Gold'),x),(fila('Gold'),x),(fila('Silver'),y)])
            with self.assertRaises(ValueError):
                Galeria(tmp,'modelo-B')
            banco=Galeria(tmp,'modelo-A')
            self.assertEqual(banco.buscar(y)[0]['nombre_ima'],'Silver')
            self.assertEqual(len(banco.buscar(x)),2)
            self.assertEqual(banco.buscar(z,minimo=.3),[])
            with self.assertRaises(ValueError):
                banco.buscar(x*0)

    def test_separacion(self):
        registros=[({'ejemplar':i,'pixeles_sha256':str(i),'url_pagina':str(i)},i) for i in range(6)]
        banco,prueba=separar({'Quartz':registros})
        self.assertEqual((len(banco),len(prueba)),(4,2))
        registros[3][0]['ejemplar']=0
        with self.assertRaises(ValueError):
            separar({'Quartz':registros})


if __name__=='__main__':
    unittest.main()
