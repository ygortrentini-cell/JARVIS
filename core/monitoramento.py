"""Monitoramento proativo e leve do computador e dos workers do J.A.R.V.I.S."""

import threading
import time
import shutil
import subprocess
from pathlib import Path
from urllib.request import urlopen

from PySide6.QtCore import QObject, Signal

try:
    import psutil
except ImportError:
    psutil = None


class MonitoramentoSistema(QObject):
    """Observa indicadores locais sem consultar o modelo a cada ciclo."""

    evento = Signal(object)

    def __init__(self, worker_audio=None, thread_ia=None, thread_voz=None,
                 intervalo=30, espera_inicial=60):
        super().__init__()
        self.worker_audio = worker_audio
        self.thread_ia = thread_ia
        self.thread_voz = thread_voz
        self.intervalo = max(10, int(intervalo))
        self.espera_inicial = max(0, int(espera_inicial))
        self._parar = threading.Event()
        self._thread = None
        self._contadores = {"cpu": 0, "ram": 0}
        self._alertas_ativas = set()
        self._estado_ollama = None
        self._ultimo_evento = {}
        self._contadores["gpu"] = 0
        self._gpu_executavel = shutil.which("nvidia-smi")

    def iniciar(self):
        if self._thread and self._thread.is_alive():
            return
        self._parar.clear()
        self._thread = threading.Thread(
            target=self._executar,
            name="jarvis-monitoramento",
            daemon=True,
        )
        self._thread.start()

    def parar(self):
        self._parar.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _executar(self):
        if self._parar.wait(self.espera_inicial):
            return
        while not self._parar.is_set():
            try:
                for evento in self._avaliar(self._coletar()):
                    self.evento.emit(evento)
            except Exception as erro:
                print(f"Falha no monitoramento do JARVIS: {erro}")
            self._parar.wait(self.intervalo)

    def _coletar(self):
        dados = {}
        if psutil is not None:
            try:
                dados["cpu"] = float(psutil.cpu_percent(interval=0.5))
                memoria = psutil.virtual_memory()
                dados["ram"] = float(memoria.percent)
                disco = psutil.disk_usage(Path.home().anchor or "C:\\")
                dados["disco_livre_gb"] = disco.free / (1024 ** 3)
                bateria = psutil.sensors_battery()
                if bateria is not None:
                    dados["bateria"] = float(bateria.percent)
                    dados["carregando"] = bool(bateria.power_plugged)
            except (OSError, ValueError, AttributeError, NotImplementedError):
                pass
            try:
                processos = sorted(
                    ((p.info.get("name") or "?", p.info.get("memory_info").rss)
                     for p in psutil.process_iter(["name", "memory_info"])
                     if p.info.get("memory_info")), key=lambda x: x[1], reverse=True
                )
                dados["processos_memoria"] = [(nome, round(rss / 1024**2)) for nome, rss in processos[:3]]
            except (OSError, psutil.Error):
                pass
            if hasattr(psutil, "sensors_temperatures"):
                try:
                    temperaturas = psutil.sensors_temperatures() or {}
                    valores = [s.current for sensores in temperaturas.values() for s in sensores
                               if s.current is not None and 0 < s.current < 130]
                    if valores:
                        dados["temperatura_max"] = max(valores)
                except (OSError, NotImplementedError):
                    pass
            if hasattr(psutil, "win_service_get"):
                try:
                    dados["servicos"] = {nome: psutil.win_service_get(nome).status()
                                         for nome in ("Audiosrv", "AudioEndpointBuilder")}
                except (OSError, psutil.Error):
                    pass
        if self._gpu_executavel:
            try:
                saida = subprocess.run(
                    [self._gpu_executavel, "--query-gpu=utilization.gpu,temperature.gpu",
                     "--format=csv,noheader,nounits"], capture_output=True, text=True,
                    timeout=3, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                valores = [linha.split(",") for linha in saida.stdout.splitlines()]
                if saida.returncode == 0 and valores:
                    dados["gpu"] = max(float(v[0].strip()) for v in valores)
                    dados["temperatura_gpu"] = max(float(v[1].strip()) for v in valores)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass

        try:
            with urlopen("http://127.0.0.1:11434/api/tags", timeout=1) as resposta:
                dados["ollama_online"] = resposta.status == 200
        except Exception:
            dados["ollama_online"] = False

        dados["worker_audio_ativo"] = bool(
            self.worker_audio is not None and self.worker_audio.isRunning()
        )
        dados["thread_ia_ativa"] = bool(
            self.thread_ia is not None and self.thread_ia.isRunning()
        )
        dados["thread_voz_ativa"] = bool(
            self.thread_voz is not None and self.thread_voz.isRunning()
        )
        return dados

    @staticmethod
    def _evento(tipo, nivel, descricao, metricas=None):
        return {
            "tipo": tipo,
            "nivel": nivel,
            "descricao": descricao,
            "metricas": metricas or {},
            "origem": "monitoramento_local",
        }

    def _emitir_uma_vez(self, chave, evento, eventos, reset=False):
        if reset:
            self._alertas_ativas.discard(chave)
        elif chave not in self._alertas_ativas:
            self._alertas_ativas.add(chave)
            eventos.append(evento)

    def _permitir_evento(self, evento, intervalo=180):
        chave = str(evento.get("tipo", "evento"))
        agora = time.monotonic()
        if agora - self._ultimo_evento.get(chave, 0) < intervalo:
            return False
        self._ultimo_evento[chave] = agora
        return True

    def _avaliar(self, dados):
        eventos = []

        temperatura = max((dados.get("temperatura_max", 0), dados.get("temperatura_gpu", 0)))
        if temperatura >= 90:
            self._emitir_uma_vez("temperatura_alta",
                self._evento("temperatura", "atencao",
                             f"Um sensor registrou {temperatura:.0f} °C. Verifique a refrigeração.",
                             {"temperatura": temperatura}), eventos)
        elif temperatura and temperatura < 82:
            self._alertas_ativas.discard("temperatura_alta")
        for nome, estado in dados.get("servicos", {}).items():
            chave = "servico_" + nome
            if estado != "running":
                self._emitir_uma_vez(chave, self._evento("servico", "atencao",
                    f"O serviço de áudio {nome} está {estado}."), eventos)
            else:
                self._alertas_ativas.discard(chave)

        for chave, limite, recuperacao in (("cpu", 92, 80), ("ram", 92, 85)):
            valor = dados.get(chave)
            if valor is None:
                continue
            if valor >= limite:
                self._contadores[chave] += 1
            elif valor < recuperacao:
                self._contadores[chave] = 0
                self._alertas_ativas.discard(f"{chave}_alto")
            if self._contadores[chave] >= 3:
                nome = "processador" if chave == "cpu" else "memoria_ram"
                descricao = (
                    f"O uso do processador permanece elevado ({valor:.0f}%)."
                    if chave == "cpu" else
                    f"O uso da memória RAM permanece elevado ({valor:.0f}%)."
                )
                self._emitir_uma_vez(
                    f"{chave}_alto",
                    self._evento(nome, "atencao", descricao, {chave: round(valor, 1)}),
                    eventos,
                )

        livre = dados.get("disco_livre_gb")
        if livre is not None:
            if livre < 10:
                self._emitir_uma_vez(
                    "disco_baixo",
                    self._evento("armazenamento", "critico",
                                 f"Restam apenas {livre:.1f} GB livres na unidade do sistema.",
                                 {"disco_livre_gb": round(livre, 1)}),
                    eventos,
                )
            elif livre > 15:
                self._alertas_ativas.discard("disco_baixo")

        bateria = dados.get("bateria")
        if bateria is not None:
            baixa = bateria <= 12 and not dados.get("carregando", False)
            if baixa:
                self._emitir_uma_vez(
                    "bateria_baixa",
                    self._evento("energia", "atencao",
                                 f"A bateria está em {bateria:.0f}% e o computador não está carregando.",
                                 {"bateria": round(bateria, 1)}),
                    eventos,
                )
            elif bateria > 20 or dados.get("carregando", False):
                self._alertas_ativas.discard("bateria_baixa")

        ollama = dados.get("ollama_online")
        if self._estado_ollama is True and ollama is False:
            evento = self._evento(
                "inteligencia", "critico",
                "O serviço local do Ollama deixou de responder.",
            )
            if self._permitir_evento(evento):
                eventos.append(evento)
        elif self._estado_ollama is False and ollama is True:
            evento = self._evento(
                "inteligencia", "recuperado",
                "O serviço local do Ollama voltou a responder.",
            )
            if self._permitir_evento(evento):
                eventos.append(evento)
        if ollama is not None:
            self._estado_ollama = ollama

        for chave, descricao in (
            ("worker_audio_ativo", "O worker de áudio do JARVIS não está em execução."),
            ("thread_ia_ativa", "A thread de inteligência do JARVIS não está em execução."),
            ("thread_voz_ativa", "A thread de síntese de voz do JARVIS não está em execução."),
        ):
            if dados.get(chave) is False:
                self._emitir_uma_vez(
                    chave,
                    self._evento("integridade_interna", "critico", descricao),
                    eventos,
                )
            else:
                self._alertas_ativas.discard(chave)

        return eventos
