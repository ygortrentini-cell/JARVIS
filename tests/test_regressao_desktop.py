import unittest
from unittest.mock import Mock, patch

from core.cerebro import Cerebro
from core.processador import Processador
from modules.comandos import executar, separar_abertura_pesquisa
from modules.calculadora import calcular


class RegressaoDesktop(unittest.TestCase):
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
        self.ia = Mock()
        self.ia.projetos = Mock()
        self.ia.projetos.contexto_ativo.return_value = None
        self.ia.confirmacao = None
        self.ia.perguntar.return_value = 'Estou funcionando normalmente.'
        self.processo = Processador(self.ia)
        self.cerebro = Cerebro(self.processo)

    def test_conversa_nao_abre_programa_none(self):
        with patch('modules.comandos.abrir_programa') as abrir:
            self.assertIsNone(separar_abertura_pesquisa('Como você está?'))
            self.assertIsNone(executar('Como você está?'))
            self.assertEqual(self.cerebro.perguntar('Como você está?'), 'Estou funcionando normalmente.')
            abrir.assert_not_called()

    def test_abertura_e_pesquisa(self):
        with patch('modules.comandos.abrir_programa', return_value=True) as abrir:
            self.assertIn('Pesquisando', self.cerebro.perguntar('Abra o Brave e pesquise sobre JARVIS'))
            abrir.assert_called_once()

    def test_data_hora_calculo(self):
        self.assertIn('Hoje é', self.cerebro.perguntar('Que dia é hoje?'))
        self.assertIn('Agora são', self.cerebro.perguntar('Que horas são?'))
        self.assertEqual(calcular('Quanto é 25 vezes 4?'), 'O resultado é 100.')

    def test_modelo_fora_do_ar(self):
        self.ia.perguntar.side_effect = ConnectionError('offline')
        self.assertTrue(self.cerebro.perguntar('Explique inteligência artificial.'))


if __name__ == '__main__':
    unittest.main()
