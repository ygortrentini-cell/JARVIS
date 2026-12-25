"""Contexto e avaliação leve de experiências locais."""
import re
import sqlite3

from core.memoria_inteligente import MemoriaInteligente
from modules.util import normalizar_comando


class Experiencias:
    def __init__(self, memoria=None):
        self.memoria = memoria or MemoriaInteligente()

    def contexto(self, pedido, projeto=""):
        try:
            return self.memoria.buscar(pedido, projeto, tipos=("fato", "conversa", "experiencia"))
        except (OSError, sqlite3.Error):
            return []

    def registrar(self, pedido, resposta, projeto="", sucesso=True):
        try:
            normal = normalizar_comando(pedido)
            if sucesso and len(normal.split()) >= 3 and not normal.startswith(("ola ", "bom dia", "boa tarde", "boa noite")):
                self.memoria.registrar("conversa", f"Usuário: {pedido}\nJARVIS: {resposta}", "conversa", projeto)
            if not sucesso or normalizar_comando(pedido) in {"obrigado", "deu certo", "funcionou"}:
                self.memoria.avaliar(pedido, resposta, sucesso, projeto)
        except (OSError, sqlite3.Error):
            pass  # Falhas de armazenamento não interrompem a conversa.

    def guardar_fato(self, texto, projeto=""):
        correspondencia = re.match(r"^(?:lembre|lembre-se|guarde|memorize)\s+(?:que\s+)?(.+)$", texto, re.I)
        if not correspondencia:
            return None
        try:
            salvo = self.memoria.registrar("fato", correspondencia.group(1), "informacao", projeto)
        except (OSError, sqlite3.Error):
            return "Não consegui salvar essa informação agora."
        return "Guardei essa informação." if salvo else "Não guardei essa informação. Evito salvar dados sensíveis ou muito curtos."

    def registrar_feedback(self, texto, projeto="", pedido=""):
        m = re.match(r"^(?:isso )?(?:funcionou|deu certo|deu errado|nao funcionou|não funcionou)(?:[.! ]+)?(.*)$",
                     texto, re.I)
        if not m:
            return None
        normal = normalizar_comando(texto).removeprefix("isso ")
        sucesso = not normal.startswith(("deu errado", "nao funcionou"))
        try:
            self.memoria.avaliar(pedido or "Feedback do usuário", texto, sucesso, projeto)
        except (OSError, sqlite3.Error):
            return "Não consegui registrar o resultado."
        return "Registrei que funcionou." if sucesso else "Registrei a falha. Qual etapa deu errado?"

    def estrategia(self, pedido, projeto=""):
        registros = self.contexto(pedido, projeto)
        return [r for r in registros if r["tipo"] == "experiencia"][:2]

    def fatos(self, projeto=""):
        try:
            return self.memoria.buscar("", projeto, tipos=("fato",), limite=10)
        except (OSError, sqlite3.Error):
            return []

    def consultar(self, texto, projeto=""):
        m = re.match(r"^(?:pesquise|busque|procure) na mem[oó]ria\s+(?:sobre\s+)?(.+)$", texto, re.I)
        if not m:
            return None
        resultados = self.contexto(m.group(1), projeto)
        if not resultados:
            return "Não encontrei registros relacionados na memória."
        return "Encontrei estes registros: " + " | ".join(
            f"{r['id']}: {r['conteudo'][:250]}" for r in resultados[:3]
        )

    def esquecer(self, texto, confirmacao):
        m = re.fullmatch(r"(?:esqueça|esqueca|apague) (?:o )?registro (\d+)[.!?]?", texto, re.I)
        if not m:
            return None
        if not confirmacao or not confirmacao.pedir("Apagar memória", f"Apagar o registro {m.group(1)}?"):
            return "Exclusão cancelada."
        try:
            return "Registro apagado." if self.memoria.apagar(m.group(1)) else "Registro não encontrado."
        except (OSError, sqlite3.Error):
            return "Não consegui apagar o registro."
