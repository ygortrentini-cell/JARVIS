import unittest
from unittest.mock import patch

from core.cerebro import Cerebro
from modules.calculadora import calcular


class MotorSimulado:
    def __init__(self):
        self.pedidos = []

    def perguntar(self, texto, origem_voz=False):
        self.pedidos.append(texto)
        return "Resposta do modelo."


class TesteCerebro(unittest.TestCase):
    def setUp(self):
        self.motor = MotorSimulado()
        self.cerebro = Cerebro(self.motor)
        self.cerebro.experiencias = unittest.mock.Mock()
        self.cerebro.experiencias.guardar_fato.return_value = None
        self.cerebro.experiencias.registrar_feedback.return_value = None
        self.cerebro.experiencias.consultar.return_value = None
        self.cerebro.experiencias.esquecer.return_value = None
        self.cerebro.experiencias.fatos.return_value = []

    def test_intencoes(self):
        casos = {
            "Olá, JARVIS.": "conversa",
            "Como você está?": "pergunta",
            "O que você sabe sobre mim?": "pergunta",
            "Vamos conversar sobre um projeto.": "conversa",
            "Quanto é 25 vezes 4?": "calculo",
            "Abra o Brave": "acao",
            "Faça isso": "ambiguo",
        }
        for pedido, esperado in casos.items():
            with self.subTest(pedido=pedido):
                self.assertEqual(self.cerebro.planejar(pedido).intencao, esperado)

    def test_conversa_usa_motor(self):
        for pedido in ("Olá, JARVIS.", "Como você está?", "Vamos conversar sobre um projeto.", "Abra o Brave"):
            self.assertEqual(self.cerebro.perguntar(pedido), "Resposta do modelo.")
        self.assertEqual(len(self.motor.pedidos), 4)

    def test_memoria_e_ambiguidade(self):
        with patch("core.cerebro.carregar_memoria", return_value={"time": "Santos"}):
            self.assertIn("Santos", self.cerebro.perguntar("O que você sabe sobre mim?"))
        with patch("core.cerebro.obter", return_value=[]):
            self.assertIn("Qual ação", self.cerebro.perguntar("Faça isso"))

    def test_calculo(self):
        self.assertEqual(calcular("Quanto é 25 vezes 4?"), "O resultado é 100.")
        self.assertIsNone(calcular("Vamos conversar sobre um projeto."))
        self.assertIsNone(calcular("Como você está?"))

    def test_resposta_vazia(self):
        self.motor.perguntar = lambda *args: None
        self.assertTrue(self.cerebro.perguntar("Olá"))


if __name__ == "__main__":
    unittest.main()
