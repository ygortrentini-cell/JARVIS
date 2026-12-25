import json
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.modelos_3d import importar
from core.visao import Visao, codificar_imagem
from core.gestos import DetectorGestos
from core.dispositivos import Dispositivos
from core.ponte_visual import PonteVisual


class TesteModelos(unittest.TestCase):
    def test_obj_stl(self):
        with tempfile.TemporaryDirectory() as tmp:
            obj = Path(tmp) / "triangulo.obj"
            obj.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
            malha = importar(obj)
            self.assertEqual(len(malha["arestas"]), 3)
            self.assertEqual(malha["dimensoes"], [1, 1, 0])
            stl = Path(tmp) / "triangulo.stl"
            stl.write_text("solid t\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\nendsolid", encoding="utf-8")
            self.assertEqual(len(importar(stl)["vertices"]), 3)

    def test_invalido(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.obj"
            p.write_text("v 0 0 0\nf 1 2 9", encoding="utf-8")
            with self.assertRaises(ValueError):
                importar(p)


class TesteVisao(unittest.TestCase):
    def test_sem_autorizacao_nao_captura(self):
        v = Visao("modelo")
        v.captura = Mock()
        self.assertIn("cancelada", v.analisar("tela", None))
        v.captura.chamar.assert_not_called()

    def test_modelo_sem_visao(self):
        from PySide6.QtGui import QImage
        v = Visao("texto")
        v.captura = Mock()
        imagem = QImage(10, 10, QImage.Format.Format_RGB32)
        imagem.fill(0)
        v.captura.chamar.return_value = codificar_imagem(imagem)
        v._api = Mock(return_value={"capabilities": ["completion"]})
        c = Mock()
        c.pedir.return_value = True
        self.assertIn("não informou", v.analisar("tela", c))
        self.assertEqual(v._api.call_count, 1)

    def test_analise_local(self):
        from PySide6.QtGui import QImage
        imagem = QImage(10, 10, QImage.Format.Format_RGB32)
        imagem.fill(0)
        v = Visao("visao")
        v.captura = Mock()
        v.captura.chamar.return_value = codificar_imagem(imagem)
        v._api = Mock(side_effect=[{"capabilities": ["vision"]}, {"message": {"content": "Tela de teste."}}])
        c = Mock()
        c.pedir.return_value = True
        self.assertEqual(v.analisar("tela", c), "Tela de teste.")
        self.assertTrue(v._api.call_args.args[1]["messages"][0]["images"][0])


class TesteGestosDispositivos(unittest.TestCase):
    def test_movimento(self):
        import numpy as np
        detector = DetectorGestos()
        a = np.zeros((120, 160, 3), dtype=np.uint8)
        detector.analisar_quadro(a, 2)
        b = a.copy()
        b[30:45, 10:30] = 255
        detector.analisar_quadro(b, 2.1)
        c = b.copy()
        c[30:45, 90:110] = 255
        self.assertEqual(detector.analisar_quadro(c, 2.2), "direita")

    def test_dispositivo_autorizado(self):
        d, adaptador = Dispositivos(), Mock()
        adaptador.enviar.return_value = True
        self.assertFalse(d.registrar("oculos", adaptador, False))
        self.assertTrue(d.registrar("oculos", adaptador, True))
        self.assertFalse(d.enviar("oculos", "texto", "Olá", False))
        self.assertTrue(d.enviar("oculos", "texto", "Olá", True))
