"""Contrato local de mensagens para futuros dispositivos autenticados."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol


@dataclass(frozen=True)
class MensagemDispositivo:
    dispositivo: str
    tipo: str
    conteudo: str
    instante: str


class AdaptadorDispositivo(Protocol):
    def enviar(self, mensagem: MensagemDispositivo) -> bool: ...


class Dispositivos:
    def __init__(self):
        self._adaptadores = {}

    def registrar(self, identificador, adaptador, autorizacao):
        if not autorizacao or not identificador or not callable(getattr(adaptador, "enviar", None)):
            return False
        self._adaptadores[identificador] = adaptador
        return True

    def listar(self):
        return sorted(self._adaptadores)

    def enviar(self, identificador, tipo, conteudo, autorizacao):
        if not autorizacao or identificador not in self._adaptadores or tipo not in {"texto", "estado"}:
            return False
        mensagem = MensagemDispositivo(identificador, tipo, str(conteudo)[:4000],
                                       datetime.now(timezone.utc).isoformat())
        try:
            return bool(self._adaptadores[identificador].enviar(mensagem))
        except Exception:
            return False

    def receber(self, identificador, tipo, conteudo, confirmacao, cerebro):
        if identificador not in self._adaptadores or tipo != "texto":
            return "Dispositivo ou tipo não autorizado."
        if not confirmacao or not confirmacao.pedir(
            "Mensagem externa", f"Aceitar pedido de {identificador}?",
            str(conteudo)[:500]
        ):
            return "Pedido cancelado."
        return cerebro.perguntar(str(conteudo)[:4000])
