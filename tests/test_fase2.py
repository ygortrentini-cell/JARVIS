import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.memoria_inteligente import MemoriaInteligente
from core.experiencias import Experiencias
from core.cerebro import Cerebro
from core.monitoramento import MonitoramentoSistema
from core.instancia import InstanciaUnica
from core import agente_codigo
from modules import windows


class TesteMemoria(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.banco = Path(self.tmp.name) / "memoria.db"
        self.mem = MemoriaInteligente(self.banco)

    def test_persistencia_busca_deduplicacao(self):
        self.assertTrue(self.mem.registrar("fato", "Meu projeto usa Python e PySide6", "codigo", "jarvis"))
        self.mem.registrar("fato", "Meu projeto usa Python e PySide6", "codigo", "jarvis")
        itens = MemoriaInteligente(self.banco).buscar("projeto Python")
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["usos"], 2)
        self.assertFalse(self.mem.registrar("fato", "Minha senha é um segredo"))

    def test_feedback_e_fato(self):
        exp = Experiencias(self.mem)
        self.assertIn("Guardei", exp.guardar_fato("Lembre que o projeto usa Python"))
        self.assertIn("falha", exp.registrar_feedback("Não funcionou"))
        self.assertTrue(exp.estrategia("Feedback do usuário"))

    def test_cerebro_registra(self):
        motor = Mock()
        motor.projetos = None
        motor.perguntar.return_value = "A resposta está pronta."
        c = Cerebro(motor)
        c.experiencias = Experiencias(self.mem)
        c.perguntar("Explique programação Python")
        self.assertTrue(self.mem.buscar("programação Python"))


class TesteMonitoramento(unittest.TestCase):
    def test_alertas_sem_repeticao(self):
        m = MonitoramentoSistema()
        dados = {"temperatura_gpu": 95, "servicos": {"Audiosrv": "stopped"}}
        self.assertEqual(len(m._avaliar(dados)), 2)
        self.assertEqual(m._avaliar(dados), [])
        m._avaliar({"temperatura_gpu": 70, "servicos": {"Audiosrv": "running"}})
        self.assertEqual(len(m._avaliar(dados)), 2)

    def test_janela_exige_confirmacao(self):
        with patch("modules.windows.janelas", return_value=[{"id": 42, "titulo": "Teste"}]):
            confirmacao = Mock()
            confirmacao.pedir.return_value = False
            self.assertEqual(windows.focar_janela(42, confirmacao), "Ação cancelada.")


class TesteEdicao(unittest.TestCase):
    def test_sintaxe_backup_reversao(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(agente_codigo, "RAIZ_PROJETO", Path(pasta)), \
             patch("subprocess.run", return_value=Mock(returncode=0, stdout="", stderr="OK")):
            alvo = Path(pasta) / "teste.py"
            alvo.write_text("valor = 1", encoding="utf-8")
            confirmacao = Mock()
            confirmacao.pedir.return_value = True
            self.assertIn("recusada", agente_codigo.gravar_arquivo("teste.py", "def (", confirmacao))
            self.assertEqual(alvo.read_text(), "valor = 1")
            resultado = agente_codigo.gravar_arquivo("teste.py", "valor = 2", confirmacao)
            self.assertIn("Alteração gravada", resultado)
            ident = resultado.split()[-1]
            self.assertIn("revertida", agente_codigo.reverter_alteracao(ident, confirmacao))
            self.assertEqual(alvo.read_text(), "valor = 1")

    def test_teste_falhou_reverte_automaticamente(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(agente_codigo, "RAIZ_PROJETO", Path(pasta)), \
             patch("subprocess.run", return_value=Mock(returncode=1, stdout="", stderr="falha")):
            alvo = Path(pasta) / "teste.py"
            alvo.write_text("valor = 1", encoding="utf-8")
            confirmacao = Mock()
            confirmacao.pedir.return_value = True
            self.assertIn("revertida", agente_codigo.gravar_arquivo("teste.py", "valor = 2", confirmacao))
            self.assertEqual(alvo.read_text(), "valor = 1")


if __name__ == "__main__":
    unittest.main()
