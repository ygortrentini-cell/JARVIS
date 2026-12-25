"""Memória local pesquisável de conversas, fatos e resultados."""
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from modules.util import normalizar_comando

BANCO = Path(__file__).resolve().parents[1] / "dados" / "memoria_inteligente.sqlite3"
_STOP = set("a o as os de da do das dos e em no na nos nas um uma que para por com eu voce meu minha me se sobre qual como".split())
_SEGREDO = re.compile(r"(?:senha|password|api.?key|token|chave secreta|cpf|cartao de credito)", re.I)


def termos(texto):
    return {p for p in normalizar_comando(texto).split() if len(p) > 2 and p not in _STOP}


class MemoriaInteligente:
    def __init__(self, caminho=BANCO):
        self.caminho = Path(caminho)

    @contextmanager
    def _conectar(self):
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        conexao = sqlite3.connect(self.caminho, timeout=5)
        conexao.row_factory = sqlite3.Row
        conexao.execute("""CREATE TABLE IF NOT EXISTS registros (
            id INTEGER PRIMARY KEY, tipo TEXT NOT NULL, categoria TEXT NOT NULL,
            projeto TEXT NOT NULL, conteudo TEXT NOT NULL, chave TEXT UNIQUE NOT NULL,
            criado TEXT NOT NULL, usos INTEGER NOT NULL DEFAULT 1)""")
        try:
            with conexao:
                yield conexao
        finally:
            conexao.close()

    def registrar(self, tipo, conteudo, categoria="geral", projeto=""):
        conteudo = str(conteudo or "").strip()[:4000]
        if len(conteudo) < 12 or _SEGREDO.search(conteudo):
            return False
        chave = json.dumps([tipo, categoria, projeto, normalizar_comando(conteudo)], ensure_ascii=False)
        with self._conectar() as db:
            db.execute("""INSERT INTO registros(tipo,categoria,projeto,conteudo,chave,criado)
                VALUES(?,?,?,?,?,?) ON CONFLICT(chave) DO UPDATE SET usos=usos+1""",
                (tipo, categoria, str(projeto or ""), conteudo, chave, datetime.now().isoformat(timespec="seconds")))
            db.execute("""DELETE FROM registros WHERE id IN
                (SELECT id FROM registros ORDER BY id DESC LIMIT -1 OFFSET 1500)""")
        return True

    def buscar(self, consulta, projeto="", limite=5, tipos=()):
        palavras = termos(consulta)
        if not palavras and not projeto and not tipos:
            return []
        with self._conectar() as db:
            linhas = db.execute("SELECT * FROM registros ORDER BY id DESC LIMIT 1500").fetchall()
        resultados = []
        for linha in linhas:
            if tipos and linha["tipo"] not in tipos:
                continue
            pontos = len(palavras & termos(linha["conteudo"]))
            if projeto and linha["projeto"] == projeto:
                pontos += 2
            if not palavras and tipos:
                pontos = 1
            if pontos:
                resultados.append((pontos, linha["id"], dict(linha)))
        resultados.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [item[2] for item in resultados[:max(1, min(limite, 10))]]

    def avaliar(self, pedido, resultado, sucesso, projeto=""):
        estado = "funcionou" if sucesso else "falhou"
        return self.registrar("experiencia", f"Pedido: {pedido}\nResultado: {estado}. {resultado}",
                              "sucesso" if sucesso else "erro", projeto)

    def apagar(self, identificador):
        with self._conectar() as db:
            cursor = db.execute("DELETE FROM registros WHERE id=?", (int(identificador),))
            return cursor.rowcount == 1
