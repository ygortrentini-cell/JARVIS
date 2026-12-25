import json
import sys
import os
import unicodedata
from datetime import datetime
from pathlib import Path
from threading import Thread

from PySide6.QtCore import QObject, QSettings, QThread, QTimer, Signal, Slot
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon
from PySide6.QtGui import QAction
from PySide6.QtCore import QEvent

from config import NOME_USUARIO
from core.audio import Audio
from core.voz import Voz
from core.inteligencia import Inteligencia
from core.processador import Processador
from core.cerebro import Cerebro
from core.ponte_visual import PonteVisual
from core.dispositivos import Dispositivos
from core.logger import log
from core.confirmacao import Confirmacao
from core.diagnostico import DiagnosticoSistema
from core.monitoramento import MonitoramentoSistema
from core.iniciativa import Iniciativa
from modules.sistema import obter_resumo_sistema
from modules.noticias import carregar_descobertas, carregar_manchetes
from modules.aprendizado import registrar_descobertas
from modules.atualizador import Atualizador
from modules.midia import tocar_back_in_black

from core.worker_audio import WorkerAudio
from core.worker_ia import WorkerIA
from core.worker_voz import WorkerVoz

from interface.janela import JanelaJarvis
from interface.engenharia_holografica import EngenhariaHolografica


class Assistente(QObject):
    comando_manual = Signal(str)
    fala_solicitada = Signal(str)
    manchetes_iniciais = Signal(object)
    descobertas_iniciais = Signal(object, object)
    atualizacao_inicial = Signal(object)
    abertura_pronta = Signal(str)
    alerta_proativo_pronto = Signal(str)
    comando_voz = Signal(str)

    def __init__(self):

        super().__init__()

        print("=" * 45)
        print("          J.A.R.V.I.S.")
        print("=" * 45)

        # -------------------------
        # APLICAÇÃO
        # -------------------------

        self.app = QApplication.instance() or QApplication(sys.argv)
        self.app.setApplicationName("J.A.R.V.I.S.")
        self.aviso_atualizacao = self._ler_atualizacao_pendente()
        self._anunciar_atualizacao_na_abertura = self.aviso_atualizacao is not None

        self.janela = JanelaJarvis()
        self.janela_engenharia = None
        self._falas_pendentes = 0
        self._origem_eh_pendente = False
        self.confirmacao = Confirmacao()
        self.atualizador = Atualizador()
        self.segundo_plano = "--segundo-plano" in sys.argv
        self.bandeja = None
        if not self.segundo_plano:
            self.janela.showFullScreen()
            self.app.processEvents()
        self._preparar_bandeja()
        self.janela.installEventFilter(self)

        # -------------------------
        # MÓDULOS
        # -------------------------

        print("\nCarregando módulos...")

        self.audio = Audio()
        self.ia = Inteligencia(self.confirmacao)
        self.processador = Processador(self.ia)
        self.ponte_visual = PonteVisual(self._executar_visual)
        self.dispositivos = Dispositivos()
        self.processador.ponte_visual = self.ponte_visual
        self.ia.ponte_visual = self.ponte_visual
        self.cerebro = Cerebro(self.processador)
        self.processador.dispositivos = self.dispositivos
        self.processador.verificar_atualizacao_callback = self._solicitar_verificacao_atualizacao
        self.voz = Voz()

        self.diagnostico = DiagnosticoSistema(self.audio, self.ia, self.voz)
        self.resultado_diagnostico = self.diagnostico.executar()
        self.mensagem_abertura = ""
        self.abertura_pronta.connect(self._receber_abertura)

        if not self.audio.disponivel:
            self.janela.marcar_microfone_indisponivel(self.audio.erro)

        # -------------------------
        # WORKER DO ÁUDIO
        # -------------------------

        self.worker_audio = WorkerAudio(self.audio)

        # -------------------------
        # THREAD + WORKER DA IA
        # -------------------------

        self.thread_ia = QThread()
        self.worker_ia = WorkerIA(self.cerebro)

        self.worker_ia.moveToThread(self.thread_ia)

        # -------------------------
        # THREAD + WORKER DA VOZ
        # -------------------------

        self.thread_voz = QThread()
        self.worker_voz = WorkerVoz(self.voz)

        self.worker_voz.moveToThread(self.thread_voz)
        self.fala_solicitada.connect(self.worker_voz.falar)

        # -------------------------
        # ÁUDIO → ASSISTENTE
        # -------------------------

        self.worker_audio.comando.connect(
            self.receber_comando
        )
        self.worker_audio.gesto_palmas.connect(self._ao_detectar_duas_palmas)

        # -------------------------
        # ASSISTENTE → IA
        # -------------------------

        self.comando_voz.connect(self.worker_ia.processar_voz)

        # -------------------------
        # IA → ASSISTENTE
        # -------------------------

        self.worker_ia.resposta.connect(
            self.receber_resposta
        )
        self.worker_ia.manchetes.connect(self.janela.atualizar_manchetes)
        self.manchetes_iniciais.connect(self.janela.atualizar_manchetes)
        self.descobertas_iniciais.connect(self.janela.atualizar_descobertas)
        self.atualizacao_inicial.connect(self._receber_resultado_atualizacao)
        self.janela.enviar_comando.connect(self.receber_texto)
        self.comando_manual.connect(self.worker_ia.processar)

        self.janela.alternar_microfone.connect(
            self._alternar_microfone
        )

        # -------------------------
        # IA → VOZ
        # -------------------------


        # -------------------------
        # ESTADOS DA INTERFACE
        # -------------------------

        self.worker_audio.ouvindo.connect(
            self.janela.estado_ouvindo
        )
        self.worker_audio.processando.connect(
            self.janela.estado_pensando
        )

        self.worker_ia.pensando.connect(
            self.janela.estado_pensando
        )

        self.worker_voz.falando.connect(
            self.janela.estado_falando
        )
        self.worker_voz.falando.connect(lambda: self.worker_audio.definir_escuta(False))

        # -------------------------
        # ERROS
        # -------------------------

        self.worker_audio.erro.connect(self._erro_audio)
        self.worker_audio.recuperado.connect(self._audio_recuperado)
        self.worker_ia.erro.connect(self._erro_ia)
        self.worker_voz.erro.connect(self._erro_voz)

        # -------------------------
        # FIM DA FALA
        # -------------------------

        self.worker_voz.terminou.connect(
            self.fala_terminou
        )

        # -------------------------
        # MONITORAMENTO PROATIVO
        # -------------------------

        self.monitoramento = MonitoramentoSistema(
            worker_audio=self.worker_audio,
            thread_ia=self.thread_ia,
            thread_voz=self.thread_voz,
            intervalo=30,
            espera_inicial=60,
        )
        self.monitoramento.evento.connect(self._ao_evento_monitoramento)
        self.alerta_proativo_pronto.connect(self._receber_alerta_proativo)
        self._alerta_em_processamento = False
        self.iniciativa = Iniciativa()
        self.timer_pendencias = QTimer(self)
        self.timer_pendencias.setInterval(15 * 60 * 1000)
        self.timer_pendencias.timeout.connect(self._verificar_pendencias)
        self.timer_pendencias.start()

        # -------------------------
        # ENCERRAMENTO
        # -------------------------

        self.app.aboutToQuit.connect(
            self.encerrar
        )

        self._solicitar_atualizacao_manchetes()
        self.timer_manchetes = QTimer(self)
        self.timer_manchetes.setInterval(30 * 60 * 1000)
        self.timer_manchetes.timeout.connect(self._solicitar_atualizacao_manchetes)
        self.timer_manchetes.start()
        self._solicitar_verificacao_atualizacao()
        self.timer_atualizacao = QTimer(self)
        self.timer_atualizacao.setInterval(60 * 60 * 1000)
        self.timer_atualizacao.timeout.connect(self._solicitar_verificacao_atualizacao)
        self.timer_atualizacao.start()
        log("J.A.R.V.I.S. iniciado.")

        print("\n✓ J.A.R.V.I.S. carregado.")
        print("✓ Interface pronta.")
        print("✓ Áudio pronto." if self.audio.disponivel else "• Áudio indisponível; entrada por texto disponível.")
        print("✓ Inteligência pronta.")
        print("✓ Voz pronta.")

    def _preparar_bandeja(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            if self.segundo_plano:
                self.janela.showFullScreen()
            return
        self.bandeja = QSystemTrayIcon(self.app.style().standardIcon(
            self.app.style().StandardPixmap.SP_ComputerIcon), self)
        self._menu_bandeja = QMenu()
        abrir = QAction("Abrir JARVIS", self._menu_bandeja)
        abrir.triggered.connect(self._mostrar_janela)
        self._menu_bandeja.addAction(abrir)
        self.pausar_bandeja = QAction("Pausar microfone", self._menu_bandeja)
        self.pausar_bandeja.triggered.connect(self._alternar_pausa_bandeja)
        self._menu_bandeja.addAction(self.pausar_bandeja)
        sair = QAction("Encerrar JARVIS", self._menu_bandeja)
        sair.triggered.connect(self.app.quit)
        self._menu_bandeja.addAction(sair)
        self.bandeja.setContextMenu(self._menu_bandeja)
        self.bandeja.setToolTip("JARVIS")
        self.bandeja.activated.connect(self._ativar_bandeja)
        self.app.setQuitOnLastWindowClosed(False)
        self.bandeja.show()

    def _mostrar_janela(self):
        self.janela.showFullScreen()
        self.janela.raise_()
        self.janela.activateWindow()

    def _alternar_pausa_bandeja(self):
        self._pausa_bandeja = not getattr(self, "_pausa_bandeja", False)
        self.worker_audio.definir_escuta(
            not self._pausa_bandeja and self.janela.microfone_ativo
        )
        self.pausar_bandeja.setText(
            "Retomar microfone" if self._pausa_bandeja else "Pausar microfone"
        )

    def _alternar_microfone(self, habilitado):
        self.worker_audio.definir_escuta(
            bool(habilitado) and not getattr(self, "_pausa_bandeja", False)
        )

    def _ativar_bandeja(self, motivo):
        if motivo == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._mostrar_janela()

    def eventFilter(self, objeto, evento):
        if objeto is self.janela and evento.type() == QEvent.Type.Close and self.bandeja:
            if not getattr(self, "_encerrando", False):
                evento.ignore()
                self.janela.hide()
                return True
        return super().eventFilter(objeto, evento)

    @staticmethod
    def _ler_atualizacao_pendente():
        raiz = Path(__file__).resolve().parents[1]
        arquivo = raiz / "dados" / "ultima_atualizacao.json"
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            dados = None
        if isinstance(dados, dict) and not dados.get("anunciada"):
            return dados

        # Compatibilidade com a v0.2.0, cujo aplicador não guardava as notas
        # junto do pacote: a versão nova leva o resumo em version.json.
        try:
            versao_info = json.loads((raiz / "version.json").read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return None
        versao = str(versao_info.get("version", ""))
        tag = f"v{versao}"
        preferencias = QSettings("JARVIS", NOME_USUARIO or "JARVIS")
        ultima_notificada = str(preferencias.value("atualizacoes/ultima_versao_notificada", ""))
        ultima_anunciada = str(preferencias.value("atualizacoes/ultima_versao_anunciada", ""))
        if ultima_notificada.lstrip("vV") != versao or ultima_anunciada == tag:
            return None
        mudancas = str(versao_info.get("mudancas", "Melhorias e correções."))
        aprendizados = str(
            versao_info.get("aprendizados", "Nenhum aprendizado novo foi especificado.")
        )
        return {
            "versao": tag,
            "mudancas": mudancas,
            "aprendizados": aprendizados,
            "anunciada": False,
        }

    @staticmethod
    def _mensagem_abertura_fallback(resultado, aviso_atualizacao=None):
        hora = datetime.now().hour
        if 5 <= hora < 12:
            saudacao = "Bom dia"
        elif 12 <= hora < 18:
            saudacao = "Boa tarde"
        else:
            saudacao = "Boa noite"

        verificacoes = resultado.get("verificacoes", {})
        problemas = [
            item.get("detalhe", "Componente indisponível.")
            for item in verificacoes.values()
            if item.get("status") in {"erro", "atencao"}
        ]
        if problemas:
            mensagem = f"{saudacao}, senhor {NOME_USUARIO}. Identifiquei um ponto que merece atenção: {problemas[0]}"
        else:
            mensagem = f"{saudacao}, senhor {NOME_USUARIO}. A verificação inicial foi concluída e estou pronto para continuar."

        if aviso_atualizacao:
            versao = aviso_atualizacao.get("versao", "nova")
            mensagem += f" Há também uma atualização preparada, versão {versao}."
        return mensagem

    def _preparar_abertura(self):
        try:
            if self.resultado_diagnostico.get("verificacoes", {}).get("inteligencia", {}).get("status") == "ok":
                mensagem = self.ia.gerar_abertura(
                    self.resultado_diagnostico,
                    self.aviso_atualizacao,
                )
            else:
                mensagem = self._mensagem_abertura_fallback(
                    self.resultado_diagnostico,
                    self.aviso_atualizacao,
                )
        except Exception as erro:
            log(f"Não foi possível gerar a apresentação inteligente: {erro}")
            mensagem = self._mensagem_abertura_fallback(
                self.resultado_diagnostico,
                self.aviso_atualizacao,
            )
        self.abertura_pronta.emit(mensagem)

    @Slot(str)
    def _receber_abertura(self, mensagem):
        self.mensagem_abertura = mensagem
        self.janela.adicionar_mensagem("JARVIS", mensagem)
        if self.segundo_plano:
            self.fala_terminou()
        else:
            self._solicitar_fala(mensagem)

    def _marcar_atualizacao_anunciada(self):
        aviso = self.aviso_atualizacao
        if not aviso:
            return
        arquivo = Path(__file__).resolve().parents[1] / "dados" / "ultima_atualizacao.json"
        temporario = arquivo.with_suffix(".json.tmp")
        try:
            try:
                dados = json.loads(arquivo.read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                dados = {}
            if not isinstance(dados, dict) or str(dados.get("versao", "")) != str(aviso.get("versao", "")):
                dados = {
                    "versao": aviso.get("versao", ""),
                    "mudancas": aviso.get("mudancas", ""),
                    "aprendizados": aviso.get("aprendizados", ""),
                }
            dados["anunciada"] = True
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
            temporario.replace(arquivo)
            preferencias = QSettings("JARVIS", NOME_USUARIO or "JARVIS")
            preferencias.setValue("atualizacoes/ultima_versao_anunciada", str(aviso.get("versao", "")))
            self._anunciar_atualizacao_na_abertura = False
        except (OSError, ValueError, TypeError) as erro:
            log(f"Não foi possível registrar o anúncio da atualização: {erro}")

    def _carregar_manchetes_iniciais(self):
        manchetes = carregar_manchetes(limite=3)
        descobertas = carregar_descobertas(limite=5)
        registrar_descobertas(descobertas)
        novas = []

        if descobertas is not None:
            preferencias = QSettings("JARVIS", NOME_USUARIO or "JARVIS")
            chave_vista = "novidades/descobertas_vistas"
            chave_iniciada = "novidades/primeira_consulta_concluida"
            conhecidas = set(preferencias.value(chave_vista, [], type=list))
            primeira_consulta = not preferencias.value(chave_iniciada, False, type=bool)
            identificadores = {
                f"{item.get('fonte', '')}|{item.get('titulo', '')}".casefold(): item
                for item in descobertas
                if isinstance(item, dict)
            }
            if not primeira_consulta:
                novas = [item for chave, item in identificadores.items() if chave not in conhecidas]
            conhecidas.update(identificadores)
            preferencias.setValue(chave_vista, sorted(conhecidas)[-100:])
            preferencias.setValue(chave_iniciada, True)

        self.manchetes_iniciais.emit(manchetes)
        self.descobertas_iniciais.emit(descobertas, novas)

    @Slot()
    def _solicitar_atualizacao_manchetes(self):
        if getattr(self, "thread_manchetes", None) and self.thread_manchetes.is_alive():
            return
        self.thread_manchetes = Thread(
            target=self._carregar_manchetes_iniciais,
            name="jarvis-atualizar-manchetes",
            daemon=True,
        )
        self.thread_manchetes.start()

    @Slot()
    def _solicitar_verificacao_atualizacao(self):
        if getattr(self, "thread_atualizacao", None) and self.thread_atualizacao.is_alive():
            return
        self.thread_atualizacao = Thread(
            target=self._verificar_atualizacao,
            name="jarvis-verificar-atualizacao",
            daemon=True,
        )
        self.thread_atualizacao.start()

    def _verificar_atualizacao(self):
        resultado = self.atualizador.verificar_e_preparar()
        self.atualizacao_inicial.emit(resultado)

    @Slot(object)
    def _receber_resultado_atualizacao(self, resultado):
        if resultado.get("status") == "pronta":
            self.atualizador.pacote_preparado = resultado.get("arquivo")
            preferencias = QSettings("JARVIS", NOME_USUARIO or "JARVIS")
            chave = "atualizacoes/ultima_versao_notificada"
            ultima_notificada = str(preferencias.value(chave, ""))
            resultado["avisar"] = ultima_notificada != resultado.get("versao")
            if resultado["avisar"]:
                preferencias.setValue(chave, resultado.get("versao", ""))
        self.janela.atualizar_status_atualizacao(resultado)

    # ==================================================
    # RECEBER COMANDO
    # ==================================================

    @staticmethod
    def _normalizar_comando_eh(comando):
        texto = unicodedata.normalize("NFKD", str(comando).lower())
        texto = "".join(c for c in texto if not unicodedata.combining(c))
        return " ".join(texto.replace(".", " ").replace(",", " ").split())

    def _tratar_comando_engenharia(self, comando):
        normalizado = self._normalizar_comando_eh(comando)
        if self.janela_engenharia is not None and self.janela_engenharia.isVisible():
            from core.montagens import normalizar
            from core.comandos_bancada import interpretar
            s=normalizar(comando)
            if interpretar(comando) or s.startswith(("remova ", "remover ", "retire ", "apague ", "exclua ",
                             "desfazer", "desfaca", "crie ", "criar ", "gere ", "adicione ", "coloque ",
                             "monte ", "modele ", "modifique ", "altere ", "melhore ",
                             "busque modelo real", "procure modelo real", "importe modelo real",
                             "verifique a cena", "analise a cena", "monitorar cena")):
                resposta=self.janela_engenharia.controlar_cena(comando)
                if resposta is not None:
                    self.janela_engenharia.exibir_mensagem("JARVIS",resposta)
                    self._solicitar_fala(resposta)
                    return True
        if normalizado in {"abrir modo engenheiro", "abra modo engenheiro", "modo engenheiro"}:
            normalizado = "abrir engenharia holografica"
        menciona_eh = "engenharia holografica" in normalizado or "laboratorio holografico" in normalizado
        if not menciona_eh:
            return False

        if any(palavra in normalizado for palavra in ("fechar", "encerrar", "ocultar", "sair de")):
            if self.janela_engenharia is not None:
                self.janela_engenharia.hide()
            resposta = "Engenharia Holográfica recolhida. Continuo disponível na interface principal."
        elif any(palavra in normalizado for palavra in ("iniciar", "inicie", "abrir", "abra", "ativar", "ative", "mostrar", "mostre", "acessar", "acesse")):
            if self.janela_engenharia is None:
                try:
                    self.janela_engenharia = EngenhariaHolografica()
                    self.janela_engenharia.janela_jarvis = self.janela
                except Exception as erro:
                    self.janela.adicionar_mensagem("JARVIS", f"Não consegui abrir a bancada: {erro}")
                    return True
                self.janela_engenharia.comando_enviado.connect(self.receber_texto_eh)
            self.janela_engenharia.show()
            self.janela_engenharia.showMaximized()
            self.janela_engenharia.raise_()
            self.janela_engenharia.activateWindow()
            resposta = "Engenharia Holográfica aberta. Posso criar montagens conceituais, editar componentes e verificar a cena."
        else:
            return False

        self.janela.adicionar_mensagem("JARVIS", resposta)
        self._solicitar_fala(resposta)
        log(f"Comando da Engenharia Holográfica: {normalizado}")
        return True

    def _executar_visual(self, acao, valor):
        if acao == "escolher_janela":
            from PySide6.QtWidgets import QInputDialog
            from modules.windows import janelas
            itens = janelas()
            nomes = [f"{j['id']} | {j['titulo']}" for j in itens]
            if not nomes:
                return 0
            nome, ok = QInputDialog.getItem(self.janela, "Escolher janela", "Janela para inspeção", nomes, 0, False)
            return int(nome.split(" | ", 1)[0]) if ok and nome in nomes else 0
        if acao == "estado_dispositivos":
            return ", ".join(self.dispositivos.listar()) or "Nenhum dispositivo externo conectado."
        if acao == "escolher_imagem":
            from PySide6.QtWidgets import QFileDialog
            caminho, _ = QFileDialog.getOpenFileName(self.janela, "Escolher imagem para análise", "",
                                                     "Imagens (*.png *.jpg *.jpeg *.bmp *.webp)")
            return caminho
        if acao == "gesto":
            from core.gestos import DetectorGestos
            try:
                gesto = DetectorGestos().capturar()
            except (ImportError, RuntimeError, OSError) as erro:
                return f"Câmera indisponível: {erro}"
            if gesto and self.janela_engenharia and self.janela_engenharia.isVisible():
                self.janela_engenharia.controlar_cena("mova modelo para " + gesto)
            return "Movimento detectado: " + gesto if gesto else "Nenhum movimento direcional detectado."
        if acao == "capturar":
            from core.visao import codificar_imagem
            from PySide6.QtWidgets import QInputDialog
            if valor in ("engenharia", "jarvis"):
                janela=self.janela_engenharia if valor=="engenharia" else self.janela
                if janela is None or not janela.isVisible():
                    return "A janela solicitada não está visível."
                return codificar_imagem(janela.grab().toImage())
            from modules.windows import janelas
            tela = self.app.primaryScreen()
            if not tela:
                return "Tela indisponível."
            itens = janelas()
            opcoes = ["Tela principal"] + [f"{j['id']} | {j['titulo']}" for j in itens]
            escolha, ok = QInputDialog.getItem(self.janela, "Escolher captura", "Selecione a tela ou janela", opcoes, 0, False)
            if not ok:
                return "Captura cancelada."
            identificador = 0 if escolha == opcoes[0] else int(escolha.split(" | ", 1)[0])
            return codificar_imagem(tela.grabWindow(identificador).toImage())
        if acao == "abrir":
            self._tratar_comando_engenharia("abrir engenharia holografica")
            return "Bancada aberta." if self.janela_engenharia else "Não consegui abrir a bancada."
        if not self.janela_engenharia or not self.janela_engenharia.isVisible():
            return "Abra primeiro o modo engenheiro."
        if acao == "controlar":
            return self.janela_engenharia.controlar_cena(valor) or "Comando 3D não reconhecido."
        if acao == "importar":
            from core.modelos_3d import importar
            self.janela_engenharia.adicionar_malha(importar(valor))
            return "Modelo 3D importado."
        return "Ação visual desconhecida."

    @Slot(str)
    def receber_comando(self, comando):

        if not comando:
            return

        print(f"\n👤 Você: {comando}")

        self.janela.adicionar_mensagem(
            "Você",
            comando
        )
        log(f"Comando por voz: {comando}")

        if self._tratar_comando_engenharia(comando):
            return

        comando_simples = comando.lower().strip()
        if self.janela_engenharia is not None and self.janela_engenharia.isVisible() and comando_simples in {
            "voltar", "voltar ao jarvis", "fechar", "sair", "fechar engenharia", "sair da engenharia"
        }:
            self.janela_engenharia.hide()
            resposta = "Engenharia Holográfica recolhida. A interface principal continua ativa."
            self.janela.adicionar_mensagem("JARVIS", resposta)
            self._solicitar_fala(resposta)
            return

        if comando_simples in ["sair", "fechar", "encerrar", "desligar", "tchau"]:
            self.worker_audio.parar()
            self.janela.adicionar_mensagem("JARVIS", f"Até logo, senhor {NOME_USUARIO}.")
            log("J.A.R.V.I.S. encerrado pelo usuário.")
            self.app.quit()
            return

        if self.janela_engenharia is not None and self.janela_engenharia.isVisible():
            self._origem_eh_pendente = True
            self.janela_engenharia.exibir_mensagem("Você (voz)", comando)
            self.comando_voz.emit(comando)
            return

        self.comando_voz.emit(comando)

    @Slot()
    def _ao_detectar_duas_palmas(self):
        if tocar_back_in_black():
            log("Gesto de duas palmas: reprodução de Back In Black solicitada ao Spotify.")
        else:
            log("Gesto de duas palmas detectado, mas o Spotify não foi iniciado.")
        QTimer.singleShot(1800, self._retomar_escuta_apos_gesto)

    @Slot()
    def _retomar_escuta_apos_gesto(self):
        self.worker_audio.definir_escuta(
            self.janela.microfone_ativo and not getattr(self, "_pausa_bandeja", False)
        )

    @Slot(str)
    def receber_texto_eh(self, texto):
        if not texto:
            return
        log(f"Mensagem digitada na Engenharia Holográfica: {texto}")
        if self._tratar_comando_engenharia(texto):
            return
        if texto.lower().strip() in {"fechar eh", "sair da engenharia", "voltar ao jarvis"}:
            if self.janela_engenharia is not None:
                self.janela_engenharia.hide()
            return
        self._origem_eh_pendente = True
        self.worker_audio.definir_escuta(False)
        self.comando_manual.emit(texto)

    @Slot(str)
    def receber_texto(self, texto):
        log(f"Mensagem digitada: {texto}")
        if self._tratar_comando_engenharia(texto):
            return
        if texto.lower().strip() in {
            "sair", "fechar", "encerrar", "desligar", "tchau",
            "desligar jarvis", "fechar jarvis",
        }:
            self.janela.adicionar_mensagem("JARVIS", f"Até logo, senhor {NOME_USUARIO}.")
            QTimer.singleShot(250, self.app.quit)
            return
        self.worker_audio.definir_escuta(False)
        self.comando_manual.emit(texto)

    # ==================================================
    # RECEBER RESPOSTA
    # ==================================================

    @Slot(str)
    def receber_resposta(self, resposta):

        if not resposta:
            return

        print(f"\n🤖 Jarvis: {resposta}")
        ultimo = getattr(self.cerebro.ultimo_plano, "pedido", "").lower()
        if any(t in ultimo for t in ("tela", "imagem", "controle da janela", "inspecione a janela")):
            log("JARVIS: resposta visual exibida na interface.")
        else:
            log(f"JARVIS: {resposta}")

        if self._origem_eh_pendente and self.janela_engenharia is not None:
            self.janela_engenharia.exibir_mensagem("JARVIS", resposta)
            self._origem_eh_pendente = False
        else:
            self.janela.adicionar_mensagem("Jarvis", resposta)
        self._solicitar_fala(resposta)

    def _solicitar_fala(self, texto):
        if not texto or not texto.strip(): return
        self._falas_pendentes += 1
        self._alternar_microfone(False)
        self.fala_solicitada.emit(texto)

    # ==================================================
    # FIM DA FALA
    # ==================================================

    @Slot()
    def fala_terminou(self):
        self._falas_pendentes=max(0,self._falas_pendentes-1)
        if self._falas_pendentes: return

        if self._anunciar_atualizacao_na_abertura:
            self._marcar_atualizacao_anunciada()

        print("\n🎤 Pronto para ouvir novamente.")
        self._alternar_microfone(self.janela.microfone_ativo)
        self.janela.estado_pronto()

    @Slot(str)
    def _erro_audio(self, erro):
        print(f"Erro no módulo de áudio: {erro}")
        self.janela.definir_modulo(1, "RECONECTANDO MICROFONE", False)
        self.janela.estado_erro("Reconectando microfone")
        self.monitoramento.evento.emit({
            "tipo": "microfone",
            "nivel": "atencao",
            "descricao": f"O módulo de áudio encontrou uma falha e está tentando reconectar: {erro}",
            "metricas": {},
            "origem": "worker_audio",
        })

    @Slot()
    def _audio_recuperado(self):
        self.janela.definir_modulo(1, "ÁUDIO ONLINE", True)
        self.janela.estado_pronto()
        self.monitoramento.evento.emit({
            "tipo": "microfone",
            "nivel": "recuperado",
            "descricao": "O módulo de áudio voltou a funcionar após a reconexão.",
            "metricas": {},
            "origem": "worker_audio",
        })

    @Slot(str)
    def _erro_ia(self, erro):
        print(f"Erro no módulo de inteligência: {erro}")
        self.janela.estado_erro("Falha na conexão com a IA")
        self.janela.definir_modulo(0, "IA INDISPONÍVEL", False)
        self._alternar_microfone(self.janela.microfone_ativo)
        self.janela.adicionar_mensagem(
            "JARVIS",
            "Não consegui acessar o modelo local. Verifique se o Ollama está iniciado e se o modelo configurado está disponível.",
        )

    @Slot(str)
    def _erro_voz(self, erro):
        print(f"Erro no módulo de voz: {erro}")
        self.janela.estado_erro("Falha na síntese de voz")
        self.janela.definir_modulo(2, "VOZ INDISPONÍVEL", False)
        self._alternar_microfone(self.janela.microfone_ativo)

    @Slot(object)
    def _ao_evento_monitoramento(self, evento):
        if evento.get("nivel") == "recuperado":
            log("Serviço recuperado: " + str(evento.get("descricao", "")))
            return
        if evento.get("nivel") not in {"atencao", "critico"}:
            return
        if self._alerta_em_processamento:
            return
        self._alerta_em_processamento = True
        Thread(
            target=self._gerar_alerta_proativo,
            args=(evento,),
            name="jarvis-alerta-proativo",
            daemon=True,
        ).start()

    def _gerar_alerta_proativo(self, evento):
        descricao = str(evento.get("descricao", "Uma alteração foi detectada no sistema."))
        mensagem = f"Atenção ao sistema. {descricao}"
        self.alerta_proativo_pronto.emit(mensagem)

    @Slot(str)
    def _receber_alerta_proativo(self, mensagem):
        self._alerta_em_processamento = False
        if not mensagem:
            return
        log(f"Alerta proativo: {mensagem}")
        self.janela.adicionar_mensagem("JARVIS", mensagem)
        if self.janela.isVisible() and not getattr(self, "_pausa_bandeja", False):
            self._solicitar_fala(mensagem)

    @Slot()
    def _verificar_pendencias(self):
        try:
            resultados = self.processador.fila_autorizada.executar_pendentes({
                "estado_sistema": obter_resumo_sistema,
                "projetos": self.processador.projetos.listar,
            })
            for resultado in resultados:
                self.janela.adicionar_mensagem("JARVIS", "Consulta agendada concluída. " + resultado)
            avisos = self.iniciativa.avaliar(self.processador.tarefas.pendentes())
            for aviso in avisos:
                log(aviso)
                self.janela.adicionar_mensagem("JARVIS", aviso)
        except OSError as erro:
            log(f"Não foi possível consultar pendências: {erro}")

    # ==================================================
    # INICIAR
    # ==================================================

    def iniciar(self):

        print("\n🚀 Iniciando threads...")

        # Evita que o microfone transcreva a própria saudação de abertura.
        self.worker_audio.definir_escuta(False)
        self.thread_ia.start()
        self.thread_voz.start()
        self.worker_audio.start()
        self.monitoramento.iniciar()
        if self.segundo_plano:
            self.fala_terminou()
        else:
            self.thread_abertura = Thread(
                target=self._preparar_abertura,
                name="jarvis-apresentacao-inicial",
                daemon=True,
            )
            self.thread_abertura.start()

        print("✓ Threads iniciadas.")
        print("✓ Diagnóstico concluído; preparando apresentação inicial.\n")

        sys.exit(
            self.app.exec()
        )

    # ==================================================
    # ENCERRAR
    # ==================================================

    def encerrar(self):
        self._encerrando = True
        self.timer_pendencias.stop()

        print("\nEncerrando JARVIS...")

        try:
            self.monitoramento.parar()
        except Exception:
            pass

        try:
            self.timer_manchetes.stop()
        except Exception:
            pass

        try:
            self.timer_atualizacao.stop()
        except Exception:
            pass

        try:
            self.worker_audio.parar()
        except Exception:
            pass

        try:
            self.audio.parar()
        except Exception:
            pass

        try:
            self.thread_ia.quit()
            self.thread_ia.wait(2000)
        except Exception:
            pass

        try:
            self.thread_voz.quit()
            self.thread_voz.wait(2000)
        except Exception:
            pass

        try:
            self.voz.parar()
        except Exception:
            pass

        try:
            if self.atualizador.pacote_preparado and self.atualizador.agendar_aplicacao(os.getpid()):
                log("Nova versão preparada; será instalada ao fechar e o JARVIS reiniciará.")
        except Exception as erro:
            log(f"Não foi possível agendar a atualização: {erro}")

        print("✓ JARVIS finalizado.")


if __name__ == "__main__":

    jarvis = Assistente()
    jarvis.iniciar()
