"""Encaminha ações da inteligência à interface Qt sem acessá-la de outra thread."""
from threading import Event
from PySide6.QtCore import QObject, Signal, Slot


class PonteVisual(QObject):
    solicitado = Signal(object)

    def __init__(self, executar):
        super().__init__()
        self.executar = executar
        self.solicitado.connect(self._executar)

    def chamar(self, acao, valor=""):
        pedido = {"acao": acao, "valor": valor, "evento": Event(), "resultado": ""}
        self.solicitado.emit(pedido)
        if not pedido["evento"].wait(120 if acao in {"escolher_imagem", "escolher_janela", "capturar"} else 20):
            pedido["cancelado"] = True
            return "A interface não respondeu a tempo."
        return pedido["resultado"]

    @Slot(object)
    def _executar(self, pedido):
        try:
            if not pedido.get("cancelado"):
                pedido["resultado"] = self.executar(pedido["acao"], pedido["valor"])
        except Exception as erro:
            pedido["resultado"] = f"Falha na bancada: {erro}"
        finally:
            pedido["evento"].set()
