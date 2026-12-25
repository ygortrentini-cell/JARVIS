import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from core.catalogo_3d import importar_gltf, avaliar_alteracao, termo_catalogo, _separar


class TesteCatalogo(unittest.TestCase):
    def test_termos(self):
        self.assertEqual(termo_catalogo("Crie uma moto"), "motorcycle")
        self.assertEqual(termo_catalogo("Busque modelo real de avião"), "airplane")

    def test_ilhas(self):
        v=np.array([[0,0,0],[1,0,0],[0,1,0],[3,0,0],[4,0,0],[3,1,0]])
        f=np.array([[0,1,2],[3,4,5]])
        self.assertEqual(len(_separar(v,f)),2)

    def test_gltf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            v=np.array([[0,0,0],[1,0,0],[0,1,0]],dtype="<f4")
            (p/"mesh.bin").write_bytes(v.tobytes())
            doc={"buffers":[{"uri":"mesh.bin","byteLength":36}],
                 "bufferViews":[{"buffer":0,"byteLength":36}],
                 "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3"}],
                 "meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}],
                 "nodes":[{"name":"Peça","mesh":0}],"scenes":[{"nodes":[0]}]}
            (p/"modelo.gltf").write_text(json.dumps(doc),encoding="utf-8")
            partes=importar_gltf(p/"modelo.gltf")
            self.assertEqual(len(partes),1)
            self.assertEqual(len(partes[0]["faces"]),1)
            self.assertIn("indeterminado",avaliar_alteracao(partes,0,remover=True))
            self.assertIn("indeterminado",avaliar_alteracao(partes,0))
