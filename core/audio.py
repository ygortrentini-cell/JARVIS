"""Sistema de captura e reconhecimento de áudio do J.A.R.V.I.S."""

import os
import time
import queue
import threading
import unicodedata
from collections import deque

import numpy as np

from config import (
    AUDIO_DEVICE,
    AUDIO_DEVICE_NOME,
    MODELO_WHISPER,
    MODO_VOZ_RAPIDA,
    TEMPO_ESPERA_FALA,
    DURACAO_MAXIMA_FALA,
    LIMIAR_VOZ,
    PAUSA_FINAL,
    PRE_AUDIO_MS,
    LIMIAR_PALMA_PICO,
    LIMIAR_PALMA_CREST,
)

# Compatibilidade com versões anteriores da configuração.
MODELO_WHISPER_ATIVO = (
    getattr(
        __import__("config"),
        "MODELO_WHISPER_ATIVO",
        "tiny" if MODO_VOZ_RAPIDA else MODELO_WHISPER,
    )
)

COMANDO_DUAS_PALMAS = "__DUAS_PALMAS__"

TAXA_AMOSTRAGEM = 16000
CANAIS = 1
TAMANHO_BLOCO = 1024
INTERVALO_PALMAS = 1.5


class Audio:
    """Gerencia o microfone e transforma fala em texto."""

    def __init__(self):
        print("Carregando Whisper...")

        self.modelo = None
        self.sd = None
        self.erro = None

        self._stream = None
        self._fila = queue.Queue()
        self._lock = threading.RLock()
        self._encerrando = False

        self._ultimo_gesto = 0.0
        self._primeira_palma = None

        try:
            import sounddevice as sd
            import torch
            import whisper

            self.sd = sd

            try:
                torch.set_num_threads(
                    max(1, min(4, (os.cpu_count() or 4) // 2))
                )
            except Exception:
                pass

            try:
                self.modelo = whisper.load_model(
                    MODELO_WHISPER_ATIVO
                )
                modelo_carregado = MODELO_WHISPER_ATIVO

            except Exception:
                if MODELO_WHISPER_ATIVO == MODELO_WHISPER:
                    raise

                self.modelo = whisper.load_model(MODELO_WHISPER)
                modelo_carregado = MODELO_WHISPER

                print(
                    f"⚠ Modelo alternativo carregado: "
                    f"Whisper {MODELO_WHISPER}."
                )

            print(
                f"✓ Sistema de reconhecimento carregado "
                f"(Whisper {modelo_carregado})."
            )

        except Exception as erro:
            self.erro = str(erro)
            print(f"⚠ Reconhecimento de áudio indisponível: {erro}")

    # ==========================================================
    # DISPONIBILIDADE
    # ==========================================================

    @property
    def modulos_disponiveis(self):
        """Indica se os módulos de reconhecimento foram carregados."""
        return self.modelo is not None and self.sd is not None

    @property
    def disponivel(self):
        """Verifica se existe um dispositivo de entrada utilizável."""
        if not self.modulos_disponiveis:
            return False

        try:
            dispositivos = self.sd.query_devices()

            return any(
                dispositivo.get("max_input_channels", 0) > 0
                for dispositivo in dispositivos
            )

        except Exception:
            return False

    def listar_microfones(self):
        """Retorna os dispositivos que possuem entrada de áudio."""
        if self.sd is None:
            return []

        try:
            dispositivos = self.sd.query_devices()

            return [
                dispositivo
                for dispositivo in dispositivos
                if dispositivo.get("max_input_channels", 0) > 0
            ]

        except Exception:
            return []

    # ==========================================================
    # DISPOSITIVO
    # ==========================================================

    def _selecionar_dispositivos(self):
        """Organiza os dispositivos possíveis para captura."""

        dispositivos = self.listar_microfones()
        candidatos = []

        nome_configurado = str(AUDIO_DEVICE_NOME or "").casefold()

        # Primeiro tenta localizar pelo nome.
        if nome_configurado:
            for dispositivo in dispositivos:
                nome = str(dispositivo.get("name", "")).casefold()

                if nome_configurado in nome:
                    candidatos.append(dispositivo["index"])

        # Depois tenta pelo índice configurado.
        try:
            indice = int(AUDIO_DEVICE)

            for dispositivo in dispositivos:
                if dispositivo["index"] == indice:
                    candidatos.append(indice)
                    break

        except (TypeError, ValueError):
            pass

        # Por último, tenta os demais microfones disponíveis.
        for dispositivo in dispositivos:
            indice = dispositivo["index"]

            if indice not in candidatos:
                candidatos.append(indice)

        # None representa o dispositivo padrão do sistema.
        candidatos.append(None)

        return candidatos

    def _abrir_stream(self):
        """Abre o microfone usando o primeiro dispositivo compatível."""

        if not self.modulos_disponiveis:
            raise RuntimeError(
                "Os módulos de reconhecimento de áudio não estão disponíveis."
            )

        with self._lock:
            if self._stream is not None:
                return

            self._fila = queue.Queue()

            ultimo_erro = None

            for dispositivo in self._selecionar_dispositivos():
                try:
                    stream = self.sd.InputStream(
                        samplerate=TAXA_AMOSTRAGEM,
                        channels=CANAIS,
                        dtype="float32",
                        blocksize=TAMANHO_BLOCO,
                        device=dispositivo,
                        callback=self._receber_audio,
                    )

                    stream.start()
                    self._stream = stream
                    self.erro = None

                    return

                except Exception as erro:
                    ultimo_erro = erro

            self.erro = str(ultimo_erro or "Nenhum microfone disponível.")

            raise RuntimeError(
                f"Não foi possível abrir o microfone: {self.erro}"
            )

    def _receber_audio(self, entrada, quantidade, tempo, status):
        """Recebe os blocos de áudio enviados pelo SoundDevice."""

        if self._encerrando:
            return

        if status:
            pass

        try:
            bloco = np.asarray(entrada, dtype=np.float32).copy()

            if bloco.ndim > 1:
                bloco = bloco.mean(axis=1)

            self._fila.put_nowait(bloco)

        except queue.Full:
            pass

    # ==========================================================
    # CONTROLE DO STREAM
    # ==========================================================

    def pausar(self):
        """Fecha a captura atual sem encerrar o reconhecimento."""

        with self._lock:
            stream = self._stream
            self._stream = None

        if stream is not None:
            try:
                stream.stop()
            except Exception:
                pass

            try:
                stream.close()
            except Exception:
                pass

    def parar(self):
        """Encerra definitivamente a captura de áudio."""

        self._encerrando = True
        self.pausar()

        while not self._fila.empty():
            try:
                self._fila.get_nowait()
            except queue.Empty:
                break

    # ==========================================================
    # DETECÇÃO DE PALMAS
    # ==========================================================

    def _detectar_palma(self, bloco):
        """Detecta duas palmas separadas por um intervalo curto."""

        agora = time.monotonic()

        pico = float(np.max(np.abs(bloco)))
        rms = float(np.sqrt(np.mean(np.square(bloco))))

        if rms <= 0:
            return False

        crest = pico / max(rms, 0.000001)

        if (
            pico < LIMIAR_PALMA_PICO
            or crest < LIMIAR_PALMA_CREST
        ):
            if (
                self._primeira_palma is not None
                and agora - self._primeira_palma > INTERVALO_PALMAS
            ):
                self._primeira_palma = None

            return False

        if (
            self._primeira_palma is not None
            and agora - self._primeira_palma <= INTERVALO_PALMAS
        ):
            self._primeira_palma = None
            self._ultimo_gesto = agora
            return True

        self._primeira_palma = agora
        return False

    # ==========================================================
    # RECONHECIMENTO
    # ==========================================================

    def _normalizar_texto(self, texto):
        """Remove espaços desnecessários e normaliza a transcrição."""

        texto = str(texto or "").strip()
        texto = " ".join(texto.split())

        return texto

    def _transcrever(self, audio):
        """Converte o áudio gravado em texto usando Whisper."""

        if self.modelo is None:
            return ""

        audio = np.asarray(audio, dtype=np.float32)

        if len(audio) < int(TAXA_AMOSTRAGEM * 0.25):
            return ""

        try:
            resultado = self.modelo.transcribe(
                audio,
                language="pt",
                fp16=False,
                task="transcribe",
                condition_on_previous_text=False,
                verbose=False,
            )

            texto = resultado.get("text", "")
            return self._normalizar_texto(texto)

        except Exception as erro:
            print(f"⚠ Erro na transcrição: {erro}")
            return ""

    def ouvir(self, continuar=None, ao_processar=None):
        """
        Escuta o microfone até detectar o fim de uma fala.

        continuar:
            Função que informa se a captura deve continuar.

        ao_processar:
            Função chamada quando uma fala é detectada.
        """

        if continuar is None:
            continuar = lambda: True

        if not self.modulos_disponiveis:
            raise RuntimeError(
                "O reconhecimento de áudio não foi inicializado."
            )

        self._abrir_stream()

        pre_audio_blocos = max(
            1,
            int(
                (PRE_AUDIO_MS / 1000)
                * TAXA_AMOSTRAGEM
                / TAMANHO_BLOCO
            ),
        )

        pre_audio = deque(maxlen=pre_audio_blocos)
        gravacao = []

        falando = False
        inicio_fala = None
        ultimo_som = None

        while continuar():
            try:
                bloco = self._fila.get(timeout=0.2)
            except queue.Empty:
                continue

            if self._detectar_palma(bloco):
                return COMANDO_DUAS_PALMAS

            rms = float(np.sqrt(np.mean(np.square(bloco))))
            agora = time.monotonic()

            pre_audio.append(bloco)

            if not falando:
                if rms >= LIMIAR_VOZ:
                    falando = True
                    inicio_fala = agora
                    ultimo_som = agora

                    gravacao.extend(list(pre_audio))

                    if ao_processar:
                        try:
                            ao_processar()
                        except Exception:
                            pass

                continue

            gravacao.append(bloco)

            if rms >= LIMIAR_VOZ:
                ultimo_som = agora

            duracao = agora - inicio_fala
            silencio = agora - ultimo_som

            if (
                silencio >= PAUSA_FINAL
                or duracao >= DURACAO_MAXIMA_FALA
            ):
                break

        if not continuar() or not gravacao:
            return ""

        audio_completo = np.concatenate(gravacao)

        return self._transcrever(audio_completo)