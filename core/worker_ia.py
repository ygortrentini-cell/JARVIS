from PySide6.QtCore import QObject, Signal, Slot


class WorkerIA(QObject):
    resposta = Signal(str)
    manchetes = Signal(object)
    pensando = Signal()
    erro = Signal(str)

    def __init__(self, inteligencia):
        super().__init__()
        self.inteligencia = inteligencia

    @Slot(str)
    def processar(self, comando):
        self._processar(comando, origem_voz=False)

    @Slot(str)
    def processar_voz(self, comando):
        self._processar(comando, origem_voz=True)

    def _processar(self, comando, origem_voz):
        if not comando:
            return

        try:
            self.pensando.emit()

            resposta = self.inteligencia.perguntar(comando, origem_voz=origem_voz)

            processador = getattr(self.inteligencia, "motor", self.inteligencia)
            if getattr(processador, "atualizou_manchetes", False):
                self.manchetes.emit(processador.ultimas_manchetes)

            self.resposta.emit(resposta or "Não consegui interpretar esse pedido. Qual resultado você espera?")

        except Exception as e:
            print(f"Erro na inteligência: {e}")
            self.erro.emit(str(e))
