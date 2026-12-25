from PySide6.QtCore import QThread, Signal
import time

from core.audio import COMANDO_DUAS_PALMAS


class WorkerAudio(QThread):

    # Envia o texto reconhecido para o restante do Jarvis
    comando = Signal(str)
    gesto_palmas = Signal()

    # Informa à interface que começou a ouvir
    ouvindo = Signal()
    processando = Signal()

    # Informa quando aconteceu um erro
    erro = Signal(str)
    recuperado = Signal()

    def __init__(self, audio):

        super().__init__()

        self.audio = audio
        self.ativo = True
        self.habilitado = audio.disponivel
        self._falha_continua = False
        self._espera_reconexao = 0.5
        self._ultimo_gesto = 0.0
        self._intervalo_gesto = 4.0

    def run(self):

        while self.ativo:

            try:

                if not self.habilitado:
                    self.audio.pausar()
                    time.sleep(0.1)
                    continue

                # Avisar a interface
                self.ouvindo.emit()

                # Ouvir pelo módulo Audio
                texto = self.audio.ouvir(
                    lambda: self.ativo and self.habilitado,
                    self.processando.emit,
                )

                if self._falha_continua:
                    self._falha_continua = False
                    self._espera_reconexao = 0.5
                    self.recuperado.emit()

                # Se reconheceu alguma coisa
                if texto and self.habilitado and self.ativo:

                    if texto == COMANDO_DUAS_PALMAS:
                        agora = time.monotonic()
                        if agora - self._ultimo_gesto < self._intervalo_gesto:
                            print("⚠ Palmas repetidas durante a pausa; gesto ignorado.")
                            continue
                        self._ultimo_gesto = agora
                        self.gesto_palmas.emit()
                    else:
                        self.comando.emit(texto)
                    self.habilitado = False

                # Sem intervalo cego após uma escuta vazia: reabre o microfone
                # imediatamente para não perder o começo da próxima fala.

            except Exception as e:

                print(f"Erro no áudio: {e}")

                if not self._falha_continua:
                    self.erro.emit(str(e))
                    self._falha_continua = True

                time.sleep(self._espera_reconexao)
                self._espera_reconexao = min(self._espera_reconexao * 2, 5.0)

    def parar(self):

        self.ativo = False

        self.quit()

        self.wait()

    def definir_escuta(self, habilitado):
        self.habilitado = bool(habilitado)
