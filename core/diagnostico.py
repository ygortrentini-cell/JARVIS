"""Verificações leves e somente de leitura dos componentes do JARVIS."""

import json
import time
from urllib.request import urlopen


class DiagnosticoSistema:
    """Reúne evidências reais antes da apresentação de inicialização."""

    def __init__(self, audio, inteligencia, voz):
        self.audio = audio
        self.inteligencia = inteligencia
        self.voz = voz

    def _verificar_ollama(self):
        modelo_configurado = str(getattr(self.inteligencia, "modelo", "") or "").strip()
        if not modelo_configurado:
            return {"status": "erro", "detalhe": "Nenhum modelo de IA foi configurado."}

        # O aquecimento do modelo já começa em segundo plano no construtor da IA.
        for tentativa in range(10):
            try:
                with urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as resposta:
                    dados = json.loads(resposta.read().decode("utf-8"))
                modelos = dados.get("models", [])
                nomes = [str(item.get("name", "")) for item in modelos if isinstance(item, dict)]
                encontrado = any(
                    nome.casefold() == modelo_configurado.casefold()
                    for nome in nomes
                )
                if ":" not in modelo_configurado:
                    encontrado = encontrado or any(
                        nome.split(":", 1)[0].casefold() == modelo_configurado.casefold()
                        for nome in nomes
                    )
                if encontrado:
                    return {"status": "ok", "detalhe": f"Ollama conectado; modelo {modelo_configurado} disponível."}
                return {
                    "status": "erro",
                    "detalhe": f"Ollama está ativo, mas o modelo {modelo_configurado} não aparece na lista instalada.",
                }
            except Exception as erro:
                if tentativa < 9:
                    time.sleep(0.5)
                    continue
                return {"status": "erro", "detalhe": f"Não foi possível acessar o Ollama: {erro}"}

    def _verificar_audio(self):
        disponivel = bool(getattr(self.audio, "disponivel", False))
        if disponivel:
            return {"status": "ok", "detalhe": "Módulo de captura de áudio inicializado."}
        erro = str(getattr(self.audio, "erro", "Dispositivo de entrada indisponível.") or "Dispositivo de entrada indisponível.")
        return {"status": "erro", "detalhe": f"Microfone indisponível: {erro}"}

    def _verificar_voz(self):
        # A síntese/reprodução só pode ser confirmada durante uma fala real.
        script = getattr(self.voz, "script", None)
        script_ok = bool(script and getattr(script, "is_file", lambda: False)())
        modelos = getattr(self.voz, "modelos_piper", []) or []
        piper_ok = any(getattr(caminho, "is_file", lambda: False)() for _, caminho in modelos)
        if script_ok or piper_ok:
            return {
                "status": "ok",
                "detalhe": "Mecanismo de voz configurado; a reprodução será validada na primeira fala.",
            }
        return {
            "status": "atencao",
            "detalhe": "Não localizei os arquivos de voz configurados. A síntese poderá falhar.",
        }

    def executar(self):
        verificacoes = {
            "inteligencia": self._verificar_ollama(),
            "audio": self._verificar_audio(),
            "voz": self._verificar_voz(),
        }
        try:
            from modules.sistema import obter_resumo_sistema
            resumo = obter_resumo_sistema()
        except Exception as erro:
            resumo = f"Não foi possível consultar os indicadores do computador: {erro}"
            verificacoes["sistema"] = {"status": "atencao", "detalhe": resumo}
        else:
            verificacoes["sistema"] = {"status": "ok", "detalhe": resumo}

        return {
            "verificacoes": verificacoes,
            "resumo_sistema": resumo,
            "tudo_ok": all(item["status"] == "ok" for item in verificacoes.values()),
        }
