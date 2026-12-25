import json
import io
import subprocess
import time
import wave
import re
from pathlib import Path

from config import VELOCIDADE_VOZ, TONALIDADE_VOZ


class Voz:
    """Síntese Piper local, com fallback para o sintetizador do Windows."""

    def __init__(self):
        self.processo = None
        self.script = Path(__file__).with_name("voz_windows.ps1")
        pasta_modelos = Path(__file__).parents[1] / "assets" / "voz"
        self.modelos_piper = [
            ("Cadu", pasta_modelos / "pt_BR-cadu-medium.onnx"),
            ("Faber", pasta_modelos / "pt_BR-faber-medium.onnx"),
        ]
        self.voz_piper = None
        self.config_sintese = None
        self.nome_voz_piper = None
        self._piper_tentado = False
        print("✓ Sistema de voz carregado.")

    def _carregar_piper(self):
        if self._piper_tentado:
            return self.voz_piper is not None

        self._piper_tentado = True
        try:
            from piper import PiperVoice
            from piper.config import SynthesisConfig
        except Exception as erro:
            print(f"⚠ Não foi possível iniciar o Piper: {erro}")
            return False

        for nome, modelo in self.modelos_piper:
            config = modelo.with_suffix(modelo.suffix + ".json")
            if not modelo.is_file() or not config.is_file():
                continue

            try:
                self.voz_piper = PiperVoice.load(
                    str(modelo), config_path=str(config)
                )
                velocidade = max(float(VELOCIDADE_VOZ), 0.1)
                self.config_sintese = SynthesisConfig(length_scale=1.0 / velocidade)
                self.nome_voz_piper = nome
                print(f"✓ Voz neural Piper {nome} carregada.")
                return True
            except Exception as erro:
                print(f"⚠ Não foi possível carregar a voz Piper {nome}: {erro}")

        self.voz_piper = None
        return False

    def _falar_piper(self, texto):
        audio_buffer = io.BytesIO()
        with wave.open(audio_buffer, "wb") as arquivo_audio:
            self.voz_piper.synthesize_wav(
                texto, arquivo_audio, syn_config=self.config_sintese
            )

        # O mapeador do Windows acompanha a saída padrão do sistema. Evita
        # selecionar um dispositivo S/PDIF apenas porque consta no PortAudio.
        try:
            import winsound
            winsound.PlaySound(
                audio_buffer.getvalue(),
                winsound.SND_MEMORY | winsound.SND_SYNC | winsound.SND_NODEFAULT,
            )
            return
        except Exception as erro:
            print(f"⚠ Saída padrão do Windows falhou; tentando PortAudio: {erro}")

        import sounddevice as sd
        import soundfile as sf

        audio_buffer.seek(0)
        audio, taxa = sf.read(audio_buffer, dtype="float32")
        dispositivo_padrao = None
        nome_preferido = None
        dispositivos_info = []
        try:
            dispositivo_padrao = sd.default.device[1]
            if dispositivo_padrao is not None and dispositivo_padrao >= 0:
                nome_preferido = sd.query_devices(dispositivo_padrao)["name"]

            hostapis = sd.query_hostapis()
            prioridades_api = {"wasapi": 0, "directsound": 1, "mme": 2}
            for indice, info in enumerate(sd.query_devices()):
                if int(info.get("max_output_channels", 0)) < 1:
                    continue
                hostapi = int(info.get("hostapi", -1))
                nome_api = (
                    str(hostapis[hostapi].get("name", ""))
                    if 0 <= hostapi < len(hostapis)
                    else ""
                )
                nome = str(info.get("name", ""))
                combina = bool(
                    nome_preferido
                    and (
                        str(nome_preferido).casefold() in nome.casefold()
                        or nome.casefold() in str(nome_preferido).casefold()
                    )
                )
                prioridade = next(
                    (
                        valor
                        for chave, valor in prioridades_api.items()
                        if chave in nome_api.casefold()
                    ),
                    3,
                )
                dispositivos_info.append((0 if combina else 1, prioridade, indice))
            dispositivos_info.sort()
        except Exception:
            # A lista pode falhar quando o Windows atualiza os dispositivos;
            # ainda tentamos a saída padrão logo abaixo.
            dispositivos_info = []

        ordem = [item[2] for item in dispositivos_info if item[0] == 0]
        if dispositivo_padrao is not None and dispositivo_padrao >= 0:
            ordem.append(dispositivo_padrao)
        ordem.extend(item[2] for item in dispositivos_info)
        dispositivos = []
        for dispositivo in ordem:
            if dispositivo not in dispositivos:
                dispositivos.append(dispositivo)
        dispositivos.append(None)

        duracao = len(audio) / float(taxa) if taxa else 0.0
        limite_espera = max(6.0, duracao * 1.5 + 3.0)
        erros = []
        for dispositivo in dispositivos:
            inicio = time.monotonic()
            try:
                sd.play(audio, taxa, device=dispositivo)
                while True:
                    if time.monotonic() - inicio > limite_espera:
                        sd.stop()
                        raise TimeoutError("A reprodução da voz demorou além do limite.")

                    stream = sd.get_stream()
                    if not stream.active:
                        if time.monotonic() - inicio < 0.15:
                            raise RuntimeError("A saída de áudio parou logo após iniciar.")
                        return
                    time.sleep(0.05)
            except Exception as erro:
                erros.append(erro)
                try:
                    sd.stop()
                except Exception:
                    pass

        raise RuntimeError(
            f"Não consegui reproduzir pela saída de áudio: {erros[-1] if erros else 'sem dispositivo disponível'}"
        )

    def _falar_windows(self, texto):
        if self.processo is None or self.processo.poll() is not None:
            self._iniciar()

        pedido = json.dumps(
            {
                "texto": texto,
                "velocidade": VELOCIDADE_VOZ,
                "tonalidade": TONALIDADE_VOZ,
            },
            ensure_ascii=False,
        )
        self.processo.stdin.write(pedido + "\n")
        self.processo.stdin.flush()

        resultado = self.processo.stdout.readline().strip()
        if resultado != "OK":
            raise RuntimeError(resultado.removeprefix("ERROR:").strip() or "Falha ao sintetizar a fala.")

    def _iniciar(self):
        self.processo = subprocess.Popen(
            [
                "powershell.exe",
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-STA",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(self.script),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        pronto = self.processo.stdout.readline().strip()
        if pronto != "READY":
            self._encerrar_processo()
            raise RuntimeError(pronto or "O sintetizador de voz do Windows não iniciou.")

    def falar(self, texto):
        if not texto:
            return

        texto = re.sub(r"`([^`]+)`", r"\1", str(texto))
        texto = re.sub(r"https?://\S+", "endereço disponível na tela", texto)
        texto = re.sub(r"(?m)^\s*[-*#]+\s*", "", texto).replace("**", "")
        texto = " ".join(texto.split())
        if not texto: return

        if self._carregar_piper():
            try:
                self._falar_piper(texto)
                return
            except Exception as erro:
                print(f"⚠ A voz Piper falhou; usando a voz do Windows: {erro}")
                self.voz_piper = None

        self._falar_windows(texto)

    def _encerrar_processo(self):
        if self.processo is None:
            return

        try:
            if self.processo.poll() is None:
                self.processo.terminate()
                self.processo.wait(timeout=2)
        except Exception:
            pass
        finally:
            self.processo = None

    def parar(self):
        if self.voz_piper is not None:
            try:
                import sounddevice as sd
                sd.stop()
            except Exception:
                pass
        self._encerrar_processo()
