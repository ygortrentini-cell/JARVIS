"""Interface HUD do J.A.R.V.I.S."""

from datetime import datetime
import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal, Slot, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

try:
    import psutil
except ImportError:
    psutil = None

from interface.visual import FundoHUD, NucleoEnergetico


class EntradaDiscreta(QLineEdit):
    cancelar = Signal()

    def keyPressEvent(self, evento):
        if evento.key() == Qt.Key.Key_Escape:
            self.cancelar.emit()
            evento.accept()
            return
        super().keyPressEvent(evento)


class JanelaJarvis(QMainWindow):
    """HUD em tela cheia com núcleo, conversa, notícias e telemetria local."""

    enviar_comando = Signal(str)
    alternar_microfone = Signal(bool)
    imagem_manchete_carregada = Signal(str, bytes)

    DIAS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
    MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")

    def __init__(self):
        super().__init__()
        self.setWindowTitle("J.A.R.V.I.S.")
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setMinimumSize(960, 640)

        self._estado = "pronto"
        self._texto_estado = "ESCUTANDO"
        self._microfone_ativo = True
        self._modulos_online = [True, True, True, True]
        self._modulos_detalhes = ["OLLAMA", "WHISPER", "ATIVA", "LOCAL"]
        self._mensagens = []
        self._manchetes = None
        self._descobertas = None
        self._manchetes_indisponiveis = False
        self._descobertas_indisponiveis = False
        self._descobertas_novas = set()
        self._status_atualizacao = {}
        self._modulos_widgets = []
        self.icone_bandeja = None

        self._construir_interface()
        self._timer_relogio = QTimer(self)
        self._timer_relogio.timeout.connect(self._atualizar_relogio)
        self._timer_relogio.start(1000)
        self._timer_telemetria = QTimer(self)
        self._timer_telemetria.timeout.connect(self._atualizar_telemetria)
        self._timer_telemetria.start(2500)
        self._atualizar_relogio()
        self._atualizar_telemetria()

    def _construir_interface(self):
        fundo = FundoHUD()
        self.setCentralWidget(fundo)
        fundo_layout = QVBoxLayout(fundo)
        fundo_layout.setContentsMargins(38, 14, 38, 14)
        fundo_layout.setSpacing(8)

        self.setStyleSheet("""
            QWidget { color: #dcecf4; font-family: 'Segoe UI'; }
            QFrame#painelHUD {
                background-color: rgba(3, 13, 24, 222);
                border: 1px solid rgba(49, 150, 186, 90);
                border-radius: 14px;
            }
            QFrame#cartaoNoticia {
                background-color: rgba(8, 25, 39, 220);
                border: 1px solid rgba(44, 120, 150, 72);
                border-radius: 10px;
            }
            QFrame#cartaoDestaque {
                background-color: rgba(7, 29, 44, 238);
                border: 1px solid rgba(57, 190, 218, 110);
                border-radius: 12px;
            }
            QLabel#marca { color: #f3fbff; font-size: 19px; font-weight: 600; letter-spacing: 5px; }
            QLabel#subMarca { color: #6c9db3; font-size: 9px; letter-spacing: 2px; }
            QLabel#secao { color: #63d7ef; font-size: 10px; font-weight: 600; letter-spacing: 2px; }
            QLabel#metadado { color: #70a4b8; font-size: 9px; letter-spacing: 1px; }
            QLabel#tituloNoticia { color: #e9f5fa; font-size: 15px; font-weight: 600; }
            QLabel#tituloSecundario { color: #d8e8ef; font-size: 12px; font-weight: 500; }
            QLabel#textoSuave { color: #98b2bf; font-size: 10px; }
            QScrollArea { background: transparent; border: none; }
            QScrollArea QWidget { background: transparent; }
            QScrollBar:vertical { background: transparent; width: 6px; margin: 2px; }
            QScrollBar::handle:vertical { background: rgba(79, 172, 201, 130); border-radius: 3px; min-height: 24px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QLineEdit {
                color: #effaff; background: transparent;
                border: none; border-bottom: 1px solid rgba(63, 154, 185, 100);
                border-radius: 0; padding: 9px 4px; font-size: 11px;
                selection-background-color: #176483;
            }
            QLineEdit:focus { border-bottom: 1px solid #54cee7; }
            QPushButton {
                color: #bceaf4; background: rgba(11, 42, 58, 220);
                border: 1px solid rgba(69, 177, 204, 130); border-radius: 9px;
                padding: 9px 12px; font-size: 10px; font-weight: 600; letter-spacing: 1px;
            }
            QPushButton:hover { background: rgba(16, 67, 86, 235); border-color: #5ad9ee; }
            QPushButton#botaoMicrofone { color: #ffd77a; border-color: rgba(255, 176, 56, 155); }
            QPushButton#botaoEnviar { color: #56d6e8; background: transparent; border: none; padding: 6px 2px; }
            QPushButton#botaoEnviar:hover { color: #a4f5ff; background: transparent; }
            QProgressBar { background: rgba(34, 66, 82, 160); border: none; border-radius: 2px; height: 4px; }
            QProgressBar::chunk { background: #55d5e8; border-radius: 2px; }
            QToolButton { color: #9abac7; background: transparent; border: none; font-size: 17px; padding: 3px 8px; }
            QToolButton:hover { color: #ffffff; background: rgba(88, 175, 205, 50); border-radius: 5px; }
        """)

        fundo_layout.addWidget(self._criar_topo())
        principal = QHBoxLayout()
        principal.setContentsMargins(0, 0, 0, 0)
        principal.setSpacing(0)
        principal.addWidget(self._criar_painel_noticias(), 22)
        principal.addStretch(16)
        principal.addWidget(self._criar_nucleo(), 24)
        principal.addStretch(10)
        principal.addWidget(self._criar_painel_conversa(), 26)
        principal.addStretch(2)
        fundo_layout.addLayout(principal, 1)
        fundo_layout.addWidget(self._criar_rodape())
        self._renderizar_feed()

    def _criar_topo(self):
        wrapper = QWidget()
        linha = QHBoxLayout()
        linha.setContentsMargins(0, 0, 0, 8)
        linha.setSpacing(12)

        selo = QLabel("J")
        selo.setFixedSize(42, 42)
        selo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        selo.setStyleSheet("border:1px solid #55bcd7; border-radius:21px; color:#9beafa; font-size:17px;")
        marca = QVBoxLayout()
        nome = QLabel("J.A.R.V.I.S.")
        nome.setObjectName("marca")
        descricao = QLabel("SISTEMA DE ASSISTÊNCIA PESSOAL")
        descricao.setObjectName("subMarca")
        marca.addWidget(nome)
        marca.addWidget(descricao)
        linha.addWidget(selo)
        linha.addLayout(marca)
        linha.addStretch(1)

        online = QLabel("●  ONLINE")
        online.setStyleSheet("color:#72e5bd; font-size:10px; font-weight:600; letter-spacing:2px;")
        linha.addWidget(online)
        separador = QFrame()
        separador.setFrameShape(QFrame.Shape.VLine)
        separador.setStyleSheet("color:rgba(95,171,196,90);")
        separador.setFixedHeight(34)
        linha.addWidget(separador)

        tempo_box = QVBoxLayout()
        self.rotulo_hora = QLabel("--:--:--")
        self.rotulo_hora.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.rotulo_hora.setStyleSheet("color:#e6f5fa; font-size:18px; font-weight:300;")
        self.rotulo_data = QLabel("CARREGANDO DATA")
        self.rotulo_data.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.rotulo_data.setObjectName("metadado")
        tempo_box.addWidget(self.rotulo_hora)
        tempo_box.addWidget(self.rotulo_data)
        linha.addLayout(tempo_box)

        linha_baixa = QVBoxLayout(wrapper)
        linha_baixa.addLayout(linha)
        divisoria = QFrame()
        divisoria.setFixedHeight(1)
        divisoria.setStyleSheet("background:rgba(75,154,184,100); border:none;")
        linha_baixa.addWidget(divisoria)
        return wrapper

    def _criar_painel_noticias(self):
        painel = QWidget()
        layout = QVBoxLayout(painel)
        layout.setContentsMargins(0, 10, 0, 12)
        layout.setSpacing(9)

        cabecalho = QHBoxLayout()
        titulo = QLabel("INFORMAÇÕES EM TEMPO REAL")
        titulo.setObjectName("secao")
        cabecalho.addWidget(titulo)
        cabecalho.addStretch(1)
        self.rotulo_feed_status = QLabel("CONECTANDO")
        self.rotulo_feed_status.setObjectName("metadado")
        self.rotulo_feed_status.hide()
        layout.addLayout(cabecalho)

        self.rotulo_feed_hora = QLabel("AGÊNCIA BRASIL  /  INTERNACIONAL")
        self.rotulo_feed_hora.setObjectName("metadado")
        layout.addWidget(self.rotulo_feed_hora)
        self.rotulo_feed_atualizacao = QLabel("ATUALIZADO  ·  AGUARDANDO FONTES")
        self.rotulo_feed_atualizacao.setObjectName("metadado")
        layout.addWidget(self.rotulo_feed_atualizacao)

        self.feed_scroll = QScrollArea()
        self.feed_scroll.setWidgetResizable(True)
        self.feed_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.feed_conteudo = QWidget()
        self.feed_layout = QVBoxLayout(self.feed_conteudo)
        self.feed_layout.setContentsMargins(0, 2, 8, 2)
        self.feed_layout.setSpacing(9)
        self.feed_scroll.setWidget(self.feed_conteudo)
        layout.addWidget(self.feed_scroll, 1)
        return painel

    def _criar_nucleo(self):
        centro = QWidget()
        centro.setMinimumWidth(300)
        layout = QVBoxLayout(centro)
        layout.setContentsMargins(0, 120, 0, 90)
        layout.setSpacing(8)

        titulo = QLabel("NÚCLEO DE INTELIGÊNCIA")
        titulo.setObjectName("secao")
        titulo.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        subtitulo = QLabel("SISTEMA CONECTADO  ·  PORTUGUÊS")
        subtitulo.setObjectName("metadado")
        subtitulo.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(titulo)
        layout.addWidget(subtitulo)

        moldura = QFrame()
        moldura.setStyleSheet("background:transparent; border:none;")
        moldura_layout = QVBoxLayout(moldura)
        moldura_layout.setContentsMargins(1, 1, 1, 1)
        self.nucleo = NucleoEnergetico()
        self.nucleo.setMinimumSize(260, 260)
        self.nucleo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.nucleo.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.nucleo.alternar_microfone.connect(self._alternar_microfone)
        self.nucleo.solicitar_texto.connect(self._mostrar_entrada_texto)
        moldura_layout.addWidget(self.nucleo)
        layout.addWidget(moldura, 1)

        self.rotulo_estado = QLabel("ESCUTANDO")
        self.rotulo_estado.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.rotulo_estado.setStyleSheet("color:#55e7ce; font-size:13px; font-weight:600; letter-spacing:3px;")
        self.rotulo_microfone = QLabel("●  MICROFONE ATIVO")
        self.rotulo_microfone.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.rotulo_microfone.setObjectName("metadado")
        layout.addWidget(self.rotulo_estado)
        layout.addWidget(self.rotulo_microfone)

        acoes = QHBoxLayout()
        acoes.setSpacing(26)
        self.botao_microfone = QPushButton("PAUSAR MICROFONE")
        self.botao_microfone.setObjectName("botaoMicrofone")
        self.botao_microfone.clicked.connect(self._alternar_microfone)
        self.botao_microfone.hide()
        botao_texto = QLabel("SISTEMA")
        botao_texto.setObjectName("metadado")
        botao_noticias = QLabel("NOTÍCIAS")
        botao_noticias.setObjectName("metadado")
        botao_pesquisar = QLabel("PESQUISAR")
        botao_pesquisar.setObjectName("metadado")
        acoes.addStretch(1)
        acoes.addWidget(botao_texto)
        acoes.addWidget(botao_noticias)
        acoes.addWidget(botao_pesquisar)
        acoes.addStretch(1)
        layout.addLayout(acoes)
        return centro

    def _criar_painel_conversa(self):
        painel = QWidget()
        layout = QVBoxLayout(painel)
        layout.setContentsMargins(0, 10, 0, 12)
        layout.setSpacing(10)

        cabecalho = QHBoxLayout()
        titulo = QLabel("CONVERSA")
        titulo.setObjectName("secao")
        cabecalho.addWidget(titulo)
        cabecalho.addStretch(1)
        modo = QLabel("VOZ / TEXTO")
        modo.setObjectName("metadado")
        cabecalho.addWidget(modo)
        layout.addLayout(cabecalho)

        self.conversa_scroll = QScrollArea()
        self.conversa_scroll.setWidgetResizable(True)
        self.conversa_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.conversa_conteudo = QWidget()
        self.conversa_layout = QVBoxLayout(self.conversa_conteudo)
        self.conversa_layout.setContentsMargins(2, 4, 4, 4)
        self.conversa_layout.setSpacing(10)
        self.rotulo_conversa_vazia = QLabel("Aguardando sua primeira mensagem.")
        self.rotulo_conversa_vazia.setObjectName("textoSuave")
        self.rotulo_conversa_vazia.setWordWrap(True)
        self.conversa_layout.addWidget(self.rotulo_conversa_vazia)
        self.conversa_layout.addStretch(1)
        self.conversa_scroll.setWidget(self.conversa_conteudo)
        layout.addWidget(self.conversa_scroll, 1)

        entrada = QHBoxLayout()
        entrada.setSpacing(8)
        self.campo_mensagem = EntradaDiscreta()
        self.campo_mensagem.setPlaceholderText("Diga ou digite um comando…")
        self.campo_mensagem.setClearButtonEnabled(True)
        self.campo_mensagem.returnPressed.connect(self._enviar_mensagem)
        self.campo_mensagem.cancelar.connect(self._ocultar_entrada_texto)
        botao_enviar = QPushButton("ENVIAR  ↗")
        botao_enviar.setObjectName("botaoEnviar")
        botao_enviar.clicked.connect(self._enviar_mensagem)
        entrada.addWidget(self.campo_mensagem, 1)
        entrada.addWidget(botao_enviar)
        layout.addLayout(entrada)

        return painel

    def _criar_rodape(self):
        rodape = QFrame()
        rodape.setStyleSheet("QFrame { background:transparent; border-top:1px solid rgba(62,145,174,70); }")
        layout = QHBoxLayout(rodape)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(14)

        self._metricas = {}
        metricas = QWidget()
        metricas_layout = QHBoxLayout(metricas)
        metricas_layout.setContentsMargins(0, 0, 0, 0)
        metricas_layout.setSpacing(12)
        for chave, rotulo in (("cpu", "PROCESSADOR"), ("ram", "MEMÓRIA RAM"), ("disco", "ARMAZENAMENTO")):
            metricas_layout.addWidget(self._criar_metrica(chave, rotulo), 1)
        layout.addWidget(metricas, 2)

        separador = QFrame()
        separador.setFrameShape(QFrame.Shape.VLine)
        separador.setStyleSheet("color:rgba(73,143,167,90);")
        separador.setFixedHeight(42)
        layout.addWidget(separador)

        modulos = QHBoxLayout()
        modulos.setSpacing(12)
        for indice in range(len(self._modulos_online)):
            chip = QWidget()
            chip_linha = QHBoxLayout(chip)
            chip_linha.setContentsMargins(0, 0, 0, 0)
            chip_linha.setSpacing(5)
            led = QLabel("●")
            texto = QLabel(self._modulos_detalhes[indice])
            texto.setObjectName("metadado")
            chip_linha.addWidget(led)
            chip_linha.addWidget(texto)
            modulos.addWidget(chip)
            self._modulos_widgets.append((led, texto))
            self._atualizar_chip_modulo(indice)
        layout.addLayout(modulos)

        self.rotulo_atualizacao = QLabel("J.A.R.V.I.S.  ·  SISTEMA LOCAL")
        self.rotulo_atualizacao.setObjectName("metadado")
        self.rotulo_atualizacao.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.rotulo_atualizacao, 6)
        rodape.setFixedHeight(52)
        return rodape

    def _criar_metrica(self, chave, rotulo):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        cabecalho = QHBoxLayout()
        titulo = QLabel(rotulo)
        titulo.setObjectName("metadado")
        valor = QLabel("--")
        valor.setStyleSheet("color:#83e6f4; font-size:10px; font-weight:600;")
        cabecalho.addWidget(titulo)
        cabecalho.addStretch(1)
        cabecalho.addWidget(valor)
        barra = QProgressBar()
        barra.setRange(0, 100)
        barra.setValue(0)
        barra.setTextVisible(False)
        barra.setFixedHeight(3)
        layout.addLayout(cabecalho)
        layout.addWidget(barra)
        self._metricas[chave] = (valor, barra)
        return widget

    def _atualizar_relogio(self):
        agora = datetime.now()
        self.rotulo_hora.setText(agora.strftime("%H:%M:%S"))
        data = f"{self.DIAS[agora.weekday()]}  /  {agora.day:02d} {self.MESES[agora.month - 1]} {agora.year}"
        self.rotulo_data.setText(data.upper())

    def _atualizar_telemetria(self):
        if psutil is None:
            for valor, barra in self._metricas.values():
                valor.setText("N/D")
                barra.setValue(0)
            return
        try:
            valores = {
                "cpu": psutil.cpu_percent(interval=None),
                "ram": psutil.virtual_memory().percent,
                "disco": psutil.disk_usage(Path.home().anchor or os.path.abspath(os.sep)).percent,
            }
        except (OSError, ValueError, AttributeError, NotImplementedError, psutil.Error):
            return
        for chave, percentual in valores.items():
            valor, barra = self._metricas[chave]
            percentual = max(0, min(100, int(percentual)))
            valor.setText(f"{percentual}%")
            barra.setValue(percentual)

    def _atualizar_chip_modulo(self, indice):
        if indice >= len(self._modulos_widgets):
            return
        led, texto = self._modulos_widgets[indice]
        online = self._modulos_online[indice]
        led.setStyleSheet("color:#62e3ae; font-size:8px;" if online else "color:#fa806f; font-size:8px;")
        texto.setText(self._modulos_detalhes[indice])
        texto.setStyleSheet("color:#8fb8c8; font-size:9px;" if online else "color:#d98d83; font-size:9px;")

    def _limpar_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    @staticmethod
    def _dados_artigo(item):
        if isinstance(item, dict):
            return item
        return {"titulo": str(item)}

    def _rotulo_feed(self, texto, objeto="metadado"):
        rotulo = QLabel(str(texto))
        rotulo.setObjectName(objeto)
        rotulo.setWordWrap(True)
        return rotulo

    def _criar_cartao_artigo(self, artigo, destaque=False, novo=False):
        dados = self._dados_artigo(artigo)
        cartao = QWidget()
        layout = QVBoxLayout(cartao)
        layout.setContentsMargins(0, 5, 0, 8)
        layout.setSpacing(5)

        fonte = str(dados.get("fonte") or dados.get("categoria") or "J.A.R.V.I.S.")
        categoria = str(dados.get("categoria") or "ATUALIZAÇÃO")
        marcador = "  ·  NOVO" if novo else ""
        layout.addWidget(self._rotulo_feed(f"{categoria.upper()}  ·  {fonte.upper()}{marcador}", "metadado"))

        titulo = QLabel(str(dados.get("titulo") or "Sem título"))
        titulo.setObjectName("tituloNoticia" if destaque else "tituloSecundario")
        titulo.setWordWrap(True)
        layout.addWidget(titulo)

        resumo = str(dados.get("resumo") or "").strip()
        if resumo:
            if len(resumo) > 430:
                resumo = resumo[:427].rsplit(" ", 1)[0] + "…"
            descricao = QLabel(resumo)
            descricao.setObjectName("textoSuave")
            descricao.setWordWrap(True)
            layout.addWidget(descricao)

        publicado = str(dados.get("publicado") or "").strip()
        if publicado:
            layout.addWidget(self._rotulo_feed(publicado, "metadado"))
        return cartao

    def _renderizar_feed(self):
        self._limpar_layout(self.feed_layout)

        if self._manchetes is None:
            aviso = (
                "Não foi possível carregar as manchetes agora."
                if self._manchetes_indisponiveis
                else "As manchetes aparecerão aqui assim que a conexão estiver pronta."
            )
            self.feed_layout.addWidget(self._criar_cartao_artigo({"categoria": "NOTÍCIAS", "titulo": aviso}, True))
        elif not self._manchetes:
            self.feed_layout.addWidget(self._criar_cartao_artigo({"categoria": "NOTÍCIAS", "titulo": "Nenhuma manchete disponível neste momento."}, True))
        else:
            principal = self._manchetes[0]
            self.feed_layout.addWidget(self._criar_cartao_artigo(principal, True))
            if len(self._manchetes) > 1:
                self.feed_layout.addWidget(self._rotulo_feed("MAIS NOTÍCIAS", "secao"))
                for artigo in self._manchetes[1:]:
                    self.feed_layout.addWidget(self._criar_cartao_artigo(artigo))

        divisoria = QFrame()
        divisoria.setFixedHeight(1)
        divisoria.setStyleSheet("background:rgba(62,132,157,75); border:none;")
        self.feed_layout.addWidget(divisoria)
        self.feed_layout.addWidget(self._rotulo_feed("DESCOBERTAS", "secao"))
        if self._descobertas is None and not self._descobertas_indisponiveis:
            self.feed_layout.addWidget(self._rotulo_feed("Carregando ciência e tecnologia…", "textoSuave"))
        elif self._descobertas_indisponiveis:
            self.feed_layout.addWidget(self._rotulo_feed("Não foi possível atualizar as fontes de ciência e tecnologia.", "textoSuave"))
        elif not self._descobertas:
            self.feed_layout.addWidget(self._rotulo_feed("Nenhuma descoberta nova disponível.", "textoSuave"))
        else:
            for artigo in self._descobertas[:5]:
                dados = self._dados_artigo(artigo)
                chave = f"{dados.get('fonte', '')}|{dados.get('titulo', '')}".casefold()
                self.feed_layout.addWidget(
                    self._criar_cartao_artigo(artigo, novo=chave in self._descobertas_novas)
                )
        self.feed_layout.addStretch(1)

    @Slot(object)
    def atualizar_manchetes(self, manchetes):
        if manchetes is None:
            self.rotulo_feed_status.setText("SEM CONEXÃO")
            self._manchetes_indisponiveis = True
            if self._manchetes is None:
                self._renderizar_feed()
            return
        self._manchetes = list(manchetes)
        self._manchetes_indisponiveis = False
        self.rotulo_feed_status.setText("AO VIVO")
        self.rotulo_feed_atualizacao.setText(f"ATUALIZADO  ·  {datetime.now().strftime('%H:%M')}")
        self._renderizar_feed()

    @Slot(object, object)
    def atualizar_descobertas(self, descobertas, novas=False):
        self._descobertas_indisponiveis = descobertas is None
        self._descobertas = list(descobertas) if descobertas is not None else None
        self._descobertas_novas = {
            f"{item.get('fonte', '')}|{item.get('titulo', '')}".casefold()
            for item in (novas or [])
            if isinstance(item, dict)
        }
        self._renderizar_feed()

    @Slot(object)
    def atualizar_status_atualizacao(self, resultado):
        self._status_atualizacao = dict(resultado or {})
        status = self._status_atualizacao.get("status", "")
        mensagens = {
            "pronta": "NOVA VERSÃO PRONTA",
            "atualizado": "JARVIS ATUALIZADO",
            "sem_release": "JARVIS ATUALIZADO",
            "melhorias_pausadas": "MELHORIAS PAUSADAS",
            "release_incompleta": "ATUALIZAÇÃO INCOMPLETA",
            "erro": "VERIFICAÇÃO INDISPONÍVEL",
        }
        self.rotulo_atualizacao.setText(mensagens.get(status, "J.A.R.V.I.S.  ·  SISTEMA LOCAL"))

    def marcar_microfone_indisponivel(self, detalhe=""):
        self._microfone_ativo = False
        self._detalhe_audio = str(detalhe)
        self.definir_modulo(1, "ÁUDIO INDISPONÍVEL", False)
        self.estado_pronto("MODO DE TEXTO DISPONÍVEL")
        self._atualizar_microfone_ui()

    @property
    def microfone_ativo(self):
        return self._microfone_ativo

    def definir_modulo(self, indice, texto, online):
        if not 0 <= indice < len(self._modulos_online):
            return
        self._modulos_online[indice] = bool(online)
        self._modulos_detalhes[indice] = str(texto)
        self._atualizar_chip_modulo(indice)

    def adicionar_mensagem(self, autor, mensagem):
        registro = (str(autor), str(mensagem))
        self._mensagens.append(registro)
        del self._mensagens[:-100]
        if self.rotulo_conversa_vazia is not None:
            self.rotulo_conversa_vazia.deleteLater()
            self.rotulo_conversa_vazia = None
        self._inserir_balao(*registro)
        while self.conversa_layout.count() > 61:
            item = self.conversa_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        QTimer.singleShot(0, lambda: self.conversa_scroll.verticalScrollBar().setValue(
            self.conversa_scroll.verticalScrollBar().maximum()
        ))

    def _inserir_balao(self, autor, mensagem):
        usuario = autor.casefold() in {"você", "voce", "usuário", "usuario"}
        linha = QWidget()
        linha_layout = QHBoxLayout(linha)
        linha_layout.setContentsMargins(0, 0, 0, 0)
        linha_layout.setSpacing(0)

        balao = QWidget()
        balao.setMaximumWidth(520)
        balao_layout = QVBoxLayout(balao)
        balao_layout.setContentsMargins(0, 0, 0, 8)
        balao_layout.setSpacing(6)
        cabecalho = QHBoxLayout()
        nome = QLabel("VOCÊ" if usuario else "J.A.R.V.I.S.")
        nome.setStyleSheet("color:#70d9ed; font-size:9px; font-weight:600; letter-spacing:1px; border:none; background:transparent;")
        horario = QLabel(datetime.now().strftime("%H:%M"))
        horario.setStyleSheet("color:#6d94a3; font-size:9px; border:none; background:transparent;")
        cabecalho.addWidget(nome)
        cabecalho.addStretch(1)
        cabecalho.addWidget(horario)
        corpo = QLabel(mensagem)
        corpo.setWordWrap(True)
        corpo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        corpo.setStyleSheet("color:#e3f0f4; font-size:10px; border:none; background:transparent;")
        balao_layout.addLayout(cabecalho)
        balao_layout.addWidget(corpo)

        if usuario:
            linha_layout.addStretch(1)
            linha_layout.addWidget(balao)
        else:
            linha_layout.addWidget(balao)
            linha_layout.addStretch(1)
        self.conversa_layout.insertWidget(max(0, self.conversa_layout.count() - 1), linha)

    def receber_texto(self, mensagem):
        texto = str(mensagem).strip()
        if texto:
            self.enviar_comando.emit(texto)

    def _mostrar_entrada_texto(self):
        self.campo_mensagem.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def _ocultar_entrada_texto(self):
        self.campo_mensagem.clear()
        self.nucleo.setFocus(Qt.FocusReason.OtherFocusReason)

    def _enviar_mensagem(self):
        mensagem = self.campo_mensagem.text().strip()
        self.campo_mensagem.clear()
        if mensagem:
            self.adicionar_mensagem("Você", mensagem)
            self.enviar_comando.emit(mensagem)

    def _atualizar_microfone_ui(self):
        if not hasattr(self, "botao_microfone"):
            return
        if self._microfone_ativo:
            self.botao_microfone.setText("PAUSAR MICROFONE")
            self.rotulo_microfone.setText("●  MICROFONE ATIVO")
            self.rotulo_microfone.setStyleSheet("color:#76dcb7; font-size:9px; letter-spacing:1px;")
        else:
            self.botao_microfone.setText("ATIVAR MICROFONE")
            self.rotulo_microfone.setText("●  MICROFONE EM PAUSA")
            self.rotulo_microfone.setStyleSheet("color:#d69b69; font-size:9px; letter-spacing:1px;")

    def _alternar_microfone(self):
        self._microfone_ativo = not self._microfone_ativo
        self.alternar_microfone.emit(self._microfone_ativo)
        self._atualizar_microfone_ui()
        if self._microfone_ativo:
            self.estado_ouvindo()
        else:
            self.estado_pronto("MICROFONE EM PAUSA")

    def _definir_estado(self, estado, texto):
        self._estado = estado
        self._texto_estado = str(texto)
        self.nucleo.definir_estado(estado)
        if hasattr(self, "rotulo_estado"):
            self.rotulo_estado.setText(self._texto_estado)
            cores = {
                "pronto": "#ffd477", "ouvindo": "#69e4bd", "pensando": "#86dced",
                "falando": "#ffac58", "erro": "#ff786e", "pausado": "#d69b69",
            }
            self.rotulo_estado.setStyleSheet(
                f"color:{cores.get(estado, '#ffd477')}; font-size:15px; font-weight:600; letter-spacing:3px;"
            )

    def estado_pronto(self, texto="PRONTO PARA AJUDAR"):
        estado = "pronto" if self._microfone_ativo else "pausado"
        self._definir_estado(estado, texto)

    def estado_ouvindo(self):
        if self._microfone_ativo:
            self._definir_estado("ouvindo", "ESCUTANDO")

    def estado_pensando(self):
        self._definir_estado("pensando", "ANALISANDO")

    def estado_falando(self):
        self._definir_estado("falando", "RESPONDENDO")

    def estado_erro(self, detalhe=""):
        self._detalhe_erro = str(detalhe)
        self._definir_estado("erro", "ATENÇÃO AO SISTEMA")

    def showEvent(self, evento):
        super().showEvent(evento)
        self.nucleo.setFocus(Qt.FocusReason.OtherFocusReason)
