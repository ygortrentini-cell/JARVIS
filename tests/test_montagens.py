import unittest
from core.montagens import validar_montagem, verificar_cena, localizar, verificar_sobreposicoes, gerar_montagem


class TesteMontagens(unittest.TestCase):
    def setUp(self):
        parte={"nome":"Motor","forma":"Cilindro","pos":[0,0,0],
               "rot":[0,0,0],"scale":[1,1,1]}
        self.objetos=validar_montagem({"partes":[parte,dict(parte,nome="Eixo")]}, "Carro")

    def test_componentes_e_grupo(self):
        self.assertEqual(localizar(self.objetos,"motor"),[0])
        self.assertEqual(localizar(self.objetos,"carro"),[0,1])
        self.assertFalse(verificar_cena(self.objetos))
        self.assertEqual(len(verificar_sobreposicoes(self.objetos)),1)

    def test_rejeita_medidas_invalidas(self):
        with self.assertRaises(ValueError):
            validar_montagem({"partes":[{"nome":"X","forma":"Cubo","pos":[float("nan"),0,0],
                                        "scale":[1,1,1]}]},"X")

    def test_rejeita_forma_e_lista_vazia(self):
        with self.assertRaises(ValueError):
            validar_montagem({"partes":[]},"X")
        with self.assertRaises(ValueError):
            validar_montagem({"partes":[{"forma":"arbitraria"}]},"X")

    def test_carro_local_editavel(self):
        nome, partes=gerar_montagem("Crie um carro com motor", "modelo")
        self.assertIn("Carro",nome)
        self.assertGreater(len(partes),15)
        self.assertTrue(localizar(partes,"Cabeçote"))
        self.assertTrue(localizar(partes,"Roda"))
        self.assertEqual(len(localizar(partes,"carro")),len(partes))
        self.assertFalse(verificar_cena(partes))
