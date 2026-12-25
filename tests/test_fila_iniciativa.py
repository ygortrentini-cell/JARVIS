import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.fila_autorizada import FilaAutorizada
from core.iniciativa import Iniciativa
from core.instancia import InstanciaUnica
from modules import gestao_arquivos


class TesteAutonomia(unittest.TestCase):
    def test_transferencia_confirmada_sem_sobrescrever(self):
        with tempfile.TemporaryDirectory() as pasta, patch(
            "modules.gestao_arquivos._permitido", side_effect=lambda p: Path(p)
        ):
            origem, destino = Path(pasta) / "a.txt", Path(pasta) / "b.txt"
            origem.write_text("conteúdo", encoding="utf-8")
            confirmacao = Mock()
            confirmacao.pedir.return_value = False
            self.assertIn("cancelada", gestao_arquivos.transferir_arquivo(origem, destino, "copiar", confirmacao))
            self.assertFalse(destino.exists())
            confirmacao.pedir.return_value = True
            self.assertIn("copiado", gestao_arquivos.transferir_arquivo(origem, destino, "copiar", confirmacao))
            self.assertIn("existente", gestao_arquivos.transferir_arquivo(origem, destino, "mover", confirmacao))
            self.assertTrue(origem.exists())

    def test_fila_confirmacao_persistencia(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "fila.json"
            confirmacao = Mock()
            confirmacao.pedir.return_value = False
            fila = FilaAutorizada(caminho)
            self.assertFalse(fila.autorizar("estado_sistema", confirmacao))
            confirmacao.pedir.return_value = True
            self.assertTrue(fila.autorizar("estado_sistema", confirmacao))
            nova = FilaAutorizada(caminho)
            self.assertEqual(nova.executar_pendentes({"estado_sistema": lambda: "OK"}), ["OK"])
            self.assertEqual(nova.executar_pendentes({"estado_sistema": lambda: "OK"}), [])

    def test_aviso_sem_repeticao(self):
        iniciativa = Iniciativa()
        itens = [{"id": "1", "descricao": "Projeto pendente"}]
        self.assertEqual(len(iniciativa.avaliar(itens)), 1)
        self.assertEqual(iniciativa.avaliar(itens), [])

    def test_trava(self):
        with tempfile.TemporaryDirectory() as pasta:
            from PySide6.QtCore import QLockFile
            arquivo = str(Path(pasta) / "instancia.lock")
            primeira, segunda = QLockFile(arquivo), QLockFile(arquivo)
            self.assertTrue(primeira.tryLock(0))
            self.assertFalse(segunda.tryLock(0))
            primeira.unlock()
            self.assertTrue(segunda.tryLock(0))
            segunda.unlock()
