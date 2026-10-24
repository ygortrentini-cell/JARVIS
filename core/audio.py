import re
import time
from collections import Counter

import numpy as np
import config as configuracao

from config import (
    AUDIO_DEVICE,
    IDIOMA,
    LIMIAR_VOZ,
    MODELO_WHISPER,
    PAUSA_FINAL,
    TEMPO_GRAVACAO,
)
from modules.util import corrigir_transcricao


COMANDO_DUAS_PALMAS = "__JARVIS_DUAS_PALMAS__"
LIMIAR_PALMA_PICO = float(getattr(configuracao, "LIMIAR_PALMA_PICO", 0.06))
LIMIAR_PALMA_CREST = float(getattr(configuracao, "LIMIAR_PALMA_CREST", 3.0))
INTERVALO_PALMAS = float(getattr(configuracao, "INTERVALO_PALMAS", 1.5))
MODO_VOZ_RAPIDA = bool(getattr(configuracao, "MODO_VOZ_RAPIDA", False))
MODELO_WHISPER_ATIVO = "base" if MODO_VOZ_RAPIDA else MODELO_WHISPER


class Audio:

    def __init__(self):

        print("Carregando Whisper...")
        self.modelo = None
        self.sd = None
        self.erro = None

        try:
            import sounddevice as sd
            import whisper

            self.sd = sd
            try:
                self.modelo = whisper.load_model(MODELO_WHISPER_ATIVO)
                modelo_carregado = MODELO_WHISPER_ATIVO
            except Exception:
                if MODELO_WHISPER_ATIVO == MODELO_WHISPER:
                    raise
                self.modelo = whisper.load_model(MODELO_WHISPER)
                modelo_carregado = MODELO_WHISPER
                print(f"⚠ Whisper base indisponível; usando Whisper {MODELO_WHISPER}.")
            print(f"✓ Sistema de áudio carregado (Whisper {modelo_carregado}).")
        except Exception as erro:
            self.erro = str(erro)
            print(f"Áudio indisponível: {erro}")

    @property
    def disponivel(self):
        return self.modelo is not None and self.sd is not None

    @staticmethod
    def _pontuacao_transcricao(resultado):
        segmentos = resultado.get("segments") or []
        confiancas = [
            float(segmento["avg_logprob"])
            for segmento in segmentos
            if segmento.get("avg_logprob") is not None
        ]
        silencios = [
            float(segmento["no_speech_prob"])
            for segmento in segmentos
            if segmento.get("no_speech_prob") is not None
        ]
        if not confiancas:
            return None
        media = sum(confiancas) / len(confiancas)
        media_silencio = sum(silencios) / len(silencios) if silencios else 0.0
        return media - (0.25 * media_silencio)

    @staticmethod
    def _transcricao_repetitiva(texto):
        palavras = re.findall(r"\w+", str(texto).casefold())
        if len(palavras) < 12:
            return False

        contagens = Counter(palavras)
        if contagens.most_common(1)[0][1] >= max(8, len(palavras) * 0.4):
            return True

        pares = Counter(zip(palavras, palavras[1:]))
        return any(
            repeticoes >= 4 and repeticoes * 2 >= len(palavras) * 0.5
            for repeticoes in pares.values()
        )

    def ouvir(self):

        if not self.disponivel:
            raise RuntimeError(self.erro or "Os módulos de áudio não estão disponíveis.")

        print("\n🎤 Ouvindo...")
        taxa = 16000
        duracao_bloco = 0.02
        quadros_bloco = int(taxa * duracao_bloco)
        # O valor local pode ser alto para microfones de baixo volume; limite-o
        # para que a fala baixa continue iniciando a gravação.
        limiar_voz = min(LIMIAR_VOZ, 0.0025)
        pausa_final = min(PAUSA_FINAL, 0.85)
        espera_inicial = 4.0
        blocos = []
        pre_audio = []
        falando = False
        blocos_inicio_fala = 0
        silencio = 0.0
        ruido_ambiente = 0.0
        blocos_calibracao = 0
        inicio_gravacao = time.monotonic()
        primeira_palma = None
        ignorar_voz_ate = 0.0

        # Mede o ruído do ambiente e guarda áudio anterior à fala para preservar
        # o começo de palavras, mesmo quando o volume da voz é baixo.
        with self.sd.InputStream(
            samplerate=taxa,
            channels=1,
            dtype="float32",
            device=AUDIO_DEVICE,
            blocksize=quadros_bloco,
        ) as stream:
            while time.monotonic() - inicio_gravacao < TEMPO_GRAVACAO:
                bloco, _ = stream.read(quadros_bloco)
                bloco = bloco.reshape(-1).copy()
                energia = float(np.sqrt(np.mean(bloco * bloco)))
                pico = float(np.max(np.abs(bloco)))
                agora = time.monotonic()

                if blocos_calibracao >= 6:
                    limiar_pico = max(
                        LIMIAR_PALMA_PICO,
                        ruido_ambiente * 5,
                        limiar_voz * 20,
                    )
                    limiar_energia = max(0.003, ruido_ambiente * 1.5, limiar_voz * 1.2)
                    crista = pico / max(energia, 1e-6)
                    impulso = (
                        pico >= limiar_pico
                        and energia >= limiar_energia
                        and crista >= LIMIAR_PALMA_CREST
                    )
                    if impulso:
                        intervalo = (
                            agora - primeira_palma
                            if primeira_palma is not None
                            else None
                        )
                        if primeira_palma is None or intervalo > INTERVALO_PALMAS:
                            primeira_palma = agora
                        elif intervalo >= 0.18:
                            return COMANDO_DUAS_PALMAS

                        # Não deixe o estalo isolado virar fala para o Whisper.
                        blocos.clear()
                        pre_audio.clear()
                        falando = False
                        silencio = 0.0
                        ignorar_voz_ate = agora + 0.10
                        continue

                    if (
                        primeira_palma is not None
                        and agora - primeira_palma > INTERVALO_PALMAS
                    ):
                        primeira_palma = None

                if agora < ignorar_voz_ate:
                    continue

                if not falando:
                    pre_audio.append(bloco)
                    pre_audio = pre_audio[-15:]

                    if blocos_calibracao < 6:
                        if energia < limiar_voz:
                            ruido_ambiente = (
                                energia
                                if blocos_calibracao == 0
                                else (ruido_ambiente * 0.7) + (energia * 0.3)
                            )
                        blocos_calibracao += 1
                    elif energia < limiar_voz:
                        ruido_ambiente = (ruido_ambiente * 0.95) + (energia * 0.05)

                    limiar_inicio = max(limiar_voz, ruido_ambiente * 2.2)
                    if energia >= limiar_inicio:
                        blocos_inicio_fala += 1
                        # Um estalo ou clique isolado não deve iniciar uma
                        # gravação; 60 ms de energia contínua confirmam fala.
                        if blocos_inicio_fala >= 3:
                            blocos.extend(pre_audio)
                            falando = True
                    else:
                        blocos_inicio_fala = 0
                else:
                    blocos.append(bloco)
                    limiar_fim = max(limiar_voz * 0.55, ruido_ambiente * 1.35)
                    if energia < limiar_fim:
                        silencio += duracao_bloco
                    else:
                        silencio = 0.0

                    if silencio >= pausa_final:
                        break

                if (
                    not falando
                    and agora - inicio_gravacao >= espera_inicial
                    and primeira_palma is None
                ):
                    break

        if not blocos:
            print("⚠ Nenhuma fala reconhecida.")
            return ""

        audio = np.concatenate(blocos).astype(np.float32, copy=False)
        duracao_audio = len(audio) / taxa
        if duracao_audio < 0.18:
            print("⚠ Áudio curto demais para transcrever; ignorando este trecho.")
            return ""

        tempo_gravacao = round(time.monotonic() - inicio_gravacao, 2)
        print(f"⏱ Tempo de gravação: {tempo_gravacao}s")

        inicio_whisper = time.monotonic()

        try:

            opcoes = {
                "language": IDIOMA,
                "fp16": False,
                "condition_on_previous_text": False,
                "no_speech_threshold": 0.6,
                "logprob_threshold": -1.0,
            }
            resultado = self.modelo.transcribe(
                audio,
                **opcoes,
                temperature=0.0,
            )

            pontuacao = self._pontuacao_transcricao(resultado)
            segmentos = resultado.get("segments") or []
            segmentos_fala = [
                segmento
                for segmento in segmentos
                if segmento.get("no_speech_prob") is None
                or float(segmento["no_speech_prob"]) < 0.85
            ]
            texto_bruto = (
                " ".join(segmento.get("text", "") for segmento in segmentos_fala).strip()
                if segmentos
                else resultado.get("text", "").strip()
            )
            probabilidades_silencio = [
                float(segmento["no_speech_prob"])
                for segmento in segmentos
                if segmento.get("no_speech_prob") is not None
            ]
            media_silencio = (
                sum(probabilidades_silencio) / len(probabilidades_silencio)
                if probabilidades_silencio
                else 0.0
            )
            if (
                not texto_bruto
                or media_silencio >= 0.85
                or pontuacao is not None and pontuacao < -1.05
                or self._transcricao_repetitiva(texto_bruto)
            ):
                texto_bruto = ""
                print("⚠ Transcrição incerta, sem fala ou repetitiva; ignorando o áudio.")

            texto = corrigir_transcricao(texto_bruto)

        except Exception as erro:

            print(f"❌ Erro no Whisper: {erro}")

            texto = ""

        finally:
            tempo_whisper = round(time.monotonic() - inicio_whisper, 2)

        print(f"🧠 Tempo do Whisper: {tempo_whisper}s")

        if texto:

            print(f"👤 Você: {texto}")

        else:

            print("⚠ Nenhuma fala reconhecida.")

        return texto
