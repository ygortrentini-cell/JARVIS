import unittest
from core.comandos_bancada import interpretar, resolver


class TesteComandosBancada(unittest.TestCase):
    def test_comandos_naturais(self):
        self.assertEqual(interpretar("Jarvis, abra o modelo"),("explodir",""))
        self.assertEqual(interpretar("Volte ao original"),("montar",""))
        self.assertEqual(interpretar("Isso vai funcionar?"),("avaliar",""))
        self.assertEqual(interpretar("Coloque em funcionamento"),("iniciar",""))
        self.assertEqual(interpretar("Aumente o pistão 2x"),("escalar",("o pistao",2)))
        self.assertIsNone(interpretar("Como funciona um motor?"))

    def test_selecao(self):
        itens=[{"name":"Pistão"},{"name":"Motor"}]
        self.assertEqual(resolver(itens,"o pistão"),[0])
        self.assertEqual(resolver(itens,"essa peça",1),[1])
