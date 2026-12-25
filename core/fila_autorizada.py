"""Fila persistente de consultas locais explicitamente autorizadas."""
import json
from pathlib import Path
from threading import Lock
from datetime import datetime

ARQUIVO = Path(__file__).resolve().parents[1] / "dados" / "fila_autorizada.json"


class FilaAutorizada:
    TIPOS = {"estado_sistema", "projetos"}

    def __init__(self, arquivo=ARQUIVO):
        self.arquivo = Path(arquivo)
        self._lock = Lock()

    def _ler(self):
        try:
            dados = json.loads(self.arquivo.read_text(encoding="utf-8"))
            return dados if isinstance(dados, list) else []
        except FileNotFoundError:
            return []

    def _salvar(self, dados):
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados[-100:], ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.arquivo)

    def autorizar(self, tipo, confirmacao):
        if tipo not in self.TIPOS or not confirmacao or not confirmacao.pedir(
            "Agendar consulta", "Autorizar esta consulta em segundo plano?", tipo
        ):
            return False
        with self._lock:
            dados = self._ler()
            dados.append({"tipo": tipo, "status": "pendente",
                          "data": datetime.now().isoformat(timespec="seconds")})
            self._salvar(dados)
        return True

    def executar_pendentes(self, executores):
        resultados = []
        with self._lock:
            dados = self._ler()
            for item in dados:
                tipo = item.get("tipo")
                if item.get("status") != "pendente" or tipo not in self.TIPOS or tipo not in executores:
                    continue
                try:
                    resultado = str(executores[tipo]())
                    item.update(status="concluida", resultado=resultado[:2000])
                    resultados.append(resultado)
                except Exception as erro:
                    item.update(status="falhou", resultado=str(erro)[:300])
                self._salvar(dados)
        return resultados
