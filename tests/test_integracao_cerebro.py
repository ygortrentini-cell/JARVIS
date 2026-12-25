import unittest
from unittest.mock import patch

from core.cerebro import Cerebro
from core.processador import Processador


class IA:
    confirmacao = None

    def perguntar(self, texto, origem_voz=False):
        return "Resposta natural de teste."


class Integracao(unittest.TestCase):
    def setUp(self):
        self.experiencias = patch("core.cerebro.Experiencias")
        exp = self.experiencias.start().return_value
        self.addCleanup(self.experiencias.stop)
        exp.guardar_fato.return_value = None
        exp.registrar_feedback.return_value = None
        exp.consultar.return_value = None
        exp.esquecer.return_value = None
        exp.fatos.return_value = []
        self.tarefas = patch("core.processador.GestorTarefas")
        self.tarefas.start()
        self.addCleanup(self.tarefas.stop)
        self.processo = Processador(IA())
        self.cerebro = Cerebro(self.processo)

    def test_fluxo_local_e_modelo(self):
        for pedido in ("Olá, JARVIS.", "Como você está?", "Vamos conversar sobre um projeto."):
            with self.subTest(pedido=pedido):
                self.assertEqual(self.cerebro.perguntar(pedido), "Resposta natural de teste.")
        self.assertIn("100", self.cerebro.perguntar("Quanto é 25 vezes 4?"))
        with patch("core.processador.executar_comando", return_value="Programa aberto.") as abrir:
            self.assertEqual(self.cerebro.perguntar("Abra o Brave"), "Programa aberto.")
            abrir.assert_called_once()
        self.assertIn("Qual ação", self.cerebro.perguntar("Faça isso"))

    def test_memoria(self):
        with patch("core.cerebro.carregar_memoria", return_value={"time": "Santos"}):
            self.assertIn("Santos", self.cerebro.perguntar("O que você sabe sobre mim?"))
