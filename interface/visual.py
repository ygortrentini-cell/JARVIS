"""Elementos visuais do J.A.R.V.I.S."""

import math
import random

from PySide6.QtCore import QPointF, Qt, QElapsedTimer, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget


class FundoHUD(QWidget):
    """Fundo escuro com grade técnica discreta e brilho central."""

    def paintEvent(self, _evento):
        largura = self.width()
        altura = self.height()
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)

        gradiente = QLinearGradient(0, 0, largura, altura)
        gradiente.setColorAt(0, QColor("#030812"))
        gradiente.setColorAt(0.48, QColor("#071725"))
        gradiente.setColorAt(1, QColor("#030914"))
        pintor.fillRect(self.rect(), gradiente)

        halo = QRadialGradient(largura * 0.52, altura * 0.46, largura * 0.58)
        halo.setColorAt(0, QColor(21, 119, 190, 44))
        halo.setColorAt(0.52, QColor(8, 56, 102, 23))
        halo.setColorAt(1, QColor(3, 9, 20, 0))
        pintor.fillRect(self.rect(), halo)

        pintor.setPen(QPen(QColor(58, 161, 218, 18), 1))
        for x in range(0, largura, 40):
            pintor.drawLine(x, 0, x, altura)
        for y in range(0, altura, 40):
            pintor.drawLine(0, y, largura, y)

        horizonte = int(altura * 0.72)
        centro_x = largura // 2
        pintor.setPen(QPen(QColor(57, 166, 229, 28), 1))
        for x in range(-largura, largura * 2, 130):
            pintor.drawLine(centro_x, horizonte, x, altura)
        for indice in range(1, 8):
            fracao = (indice / 7) ** 2
            y = horizonte + int((altura - horizonte) * fracao)
            pintor.drawLine(0, y, largura, y)


class NucleoEnergetico(QWidget):
    """Núcleo luminoso procedural, animado sobre fundo preto."""

    alternar_microfone = Signal()
    solicitar_texto = Signal()

    CORES = {
        "pronto": QColor("#ffad35"),
        "ouvindo": QColor("#ffc34b"),
        "pensando": QColor("#ffe17a"),
        "falando": QColor("#ff861d"),
        "erro": QColor("#ff7055"),
        "pausado": QColor("#a07a42"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.estado = "pronto"

        self._relogio = QElapsedTimer()
        self._relogio.start()
        self._gerador = random.Random(241024)
        self._particulas = self._criar_particulas(2500)
        self._particulas_ondas = self._criar_particulas_ondas(720)
        self._raios = self._criar_raios(26)
        self._nos_malha, self._ligacoes_malha = self._criar_malha_irregular(205)

        self._animacao = QTimer(self)
        self._animacao.setTimerType(Qt.TimerType.PreciseTimer)
        self._animacao.timeout.connect(self.update)
        self._animacao.start(16)

    def _criar_particulas(self, quantidade):
        pontos = []
        for _ in range(quantidade):
            z = self._gerador.uniform(-1.0, 1.0)
            theta = self._gerador.uniform(0.0, math.tau)
            if self._gerador.random() < 0.8:
                distancia = self._gerador.uniform(0.84, 1.2)
            else:
                distancia = self._gerador.uniform(0.18, 0.86)
            pontos.append(
                (
                    theta,
                    z,
                    distancia,
                    self._gerador.uniform(0.0, math.tau),
                    self._gerador.uniform(0.14, 0.55),
                    self._gerador.uniform(0.55, 2.0),
                )
            )
        return pontos

    def _criar_particulas_ondas(self, quantidade):
        particulas = []
        for indice in range(quantidade):
            particulas.append(
                (
                    indice % 3,
                    self._gerador.uniform(0.0, math.tau),
                    self._gerador.uniform(-0.055, 0.055),
                    self._gerador.uniform(0.0, math.tau),
                    self._gerador.uniform(0.85, 2.2),
                    self._gerador.uniform(0.015, 0.075),
                )
            )
        return tuple(particulas)

    def _criar_raios(self, quantidade):
        return [
            (
                self._gerador.uniform(0.0, math.tau),
                self._gerador.uniform(1.13, 1.48),
                self._gerador.uniform(0.65, 1.35),
                self._gerador.uniform(0.0, math.tau),
            )
            for indice in range(quantidade)
        ]

    def _criar_malha_irregular(self, quantidade):
        nos = []
        for _ in range(quantidade):
            z = self._gerador.uniform(-0.96, 0.96)
            theta = self._gerador.uniform(0.0, math.tau)
            raio_xy = math.sqrt(1 - z * z)
            nos.append((raio_xy * math.cos(theta), z, raio_xy * math.sin(theta)))

        ligacoes = set()
        for indice, no in enumerate(nos):
            proximos = sorted(
                (
                    no[0] * outro[0] + no[1] * outro[1] + no[2] * outro[2],
                    outro_indice,
                )
                for outro_indice, outro in enumerate(nos)
                if outro_indice != indice
            )
            for _, outro_indice in proximos[-4:]:
                ligacoes.add(tuple(sorted((indice, outro_indice))))
        return nos, tuple(ligacoes)

    def definir_estado(self, estado):
        if estado in self.CORES:
            self.estado = estado
            self.update()

    @staticmethod
    def _projetar(x, y, z, raio, cx, cy, tempo, fase=0.0):
        giro_x = tempo * 0.24 + 0.72 + fase
        giro_y = tempo * 0.39 + 1.08 + fase * 0.67
        giro_z = tempo * 0.17 + fase * 0.39

        cos_x, sin_x = math.cos(giro_x), math.sin(giro_x)
        y1 = y * cos_x - z * sin_x
        z1 = y * sin_x + z * cos_x

        cos_y, sin_y = math.cos(giro_y), math.sin(giro_y)
        x2 = x * cos_y + z1 * sin_y
        z2 = -x * sin_y + z1 * cos_y

        cos_z, sin_z = math.cos(giro_z), math.sin(giro_z)
        x3 = x2 * cos_z - y1 * sin_z
        y3 = x2 * sin_z + y1 * cos_z
        perspectiva = 1.0 / (1.0 + z2 * 0.16)
        return QPointF(cx + x3 * raio * perspectiva, cy + y3 * raio * perspectiva), z2

    def _desenhar_halo(self, pintor, cx, cy, raio, tempo):
        pulso = 1.0 + 0.025 * math.sin(tempo * 1.7)
        brilho = QRadialGradient(cx, cy, raio * 1.55 * pulso)
        brilho.setColorAt(0.0, QColor(255, 225, 120, 155))
        brilho.setColorAt(0.12, QColor(255, 184, 49, 138))
        brilho.setColorAt(0.34, QColor(255, 103, 15, 72))
        brilho.setColorAt(0.72, QColor(255, 91, 9, 22))
        brilho.setColorAt(1.0, QColor(255, 69, 0, 0))

        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(brilho)
        pintor.drawEllipse(QPointF(cx, cy), raio * 1.55 * pulso, raio * 1.55 * pulso)
        pintor.restore()

    def _desenhar_malha(self, pintor, cx, cy, raio, tempo, fase, alpha_base):
        linhas_latitude = 9
        linhas_longitude = 20
        latitudes = [
            -math.pi / 2 + (indice + 1) * math.pi / (linhas_latitude + 1)
            for indice in range(linhas_latitude)
        ]
        grade = []

        for latitude in latitudes:
            cos_lat, sin_lat = math.cos(latitude), math.sin(latitude)
            linha = []
            for indice in range(linhas_longitude):
                longitude = math.tau * indice / linhas_longitude
                deformacao = 1.0 + 0.032 * math.sin(
                    longitude * 3 + latitude * 5 + tempo * 0.38 + fase
                )
                deformacao += 0.015 * math.cos(longitude * 7 - latitude * 2 - tempo * 0.54)
                x = cos_lat * math.cos(longitude) * deformacao
                z = cos_lat * math.sin(longitude) * deformacao
                ponto, profundidade = self._projetar(
                    x, sin_lat * deformacao, z, raio, cx, cy, tempo, fase
                )
                linha.append((ponto, profundidade))
            grade.append(linha)

        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for linha_indice, linha in enumerate(grade):
            for coluna, atual in enumerate(linha):
                seguinte = linha[(coluna + 1) % linhas_longitude]
                profundidade = (atual[1] + seguinte[1]) * 0.5
                alpha = max(12, min(100, int(alpha_base + 24 * profundidade)))
                pintor.setPen(QPen(QColor(255, 178, 57, alpha), 0.7))
                pintor.drawLine(atual[0], seguinte[0])

                if linha_indice + 1 < len(grade):
                    abaixo = grade[linha_indice + 1][coluna]
                    diagonal = grade[linha_indice + 1][(coluna + 1) % linhas_longitude]
                    media = (atual[1] + abaixo[1]) * 0.5
                    alpha_vertical = max(12, min(88, int(alpha_base * 0.76 + 21 * media)))
                    pintor.setPen(QPen(QColor(255, 185, 67, alpha_vertical), 0.66))
                    pintor.drawLine(atual[0], abaixo[0])

                    alpha_diagonal = max(9, int(alpha_base * 0.5 + 17 * profundidade))
                    pintor.setPen(QPen(QColor(255, 201, 91, alpha_diagonal), 0.6))
                    if (linha_indice + coluna) % 2:
                        pintor.drawLine(atual[0], diagonal[0])
                    else:
                        pintor.drawLine(seguinte[0], abaixo[0])
        pintor.restore()

    def _desenhar_trama_irregular(self, pintor, cx, cy, raio, tempo, fase=1.47):
        projetados = [
            self._projetar(*no, raio * 0.91, cx, cy, tempo, fase=fase)
            for no in self._nos_malha
        ]
        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for inicio, fim in self._ligacoes_malha:
            ponto_a, profundidade_a = projetados[inicio]
            ponto_b, profundidade_b = projetados[fim]
            profundidade = (profundidade_a + profundidade_b) * 0.5
            alpha = max(34, min(165, int(105 + 52 * profundidade)))
            pintor.setPen(QPen(QColor(255, 156, 38, alpha), 0.82))
            pintor.drawLine(ponto_a, ponto_b)
        pintor.restore()

    def _desenhar_particulas(self, pintor, cx, cy, raio, tempo):
        renderizadas = []
        for indice, (theta, z_base, distancia, fase, velocidade, tamanho) in enumerate(
            self._particulas
        ):
            angulo = theta + tempo * velocidade
            z = z_base * distancia
            raio_xy = math.sqrt(max(0.0, 1.0 - z_base * z_base)) * distancia
            oscilacao = 1.0 + 0.018 * math.sin(tempo * 2.1 + fase)
            x = raio_xy * math.cos(angulo) * oscilacao
            y = z
            z3 = raio_xy * math.sin(angulo)
            ponto, profundidade = self._projetar(
                x, y, z3, raio * 1.08, cx, cy, tempo, fase=0.84
            )
            cintilacao = 0.58 + 0.42 * (0.5 + 0.5 * math.sin(tempo * 3.0 + fase * 2))
            alpha = int((72 + 166 * (profundidade + 1) / 2) * cintilacao)
            renderizadas.append((profundidade, indice, ponto, tamanho, alpha, angulo))

        renderizadas.sort(key=lambda item: item[0])
        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for profundidade, indice, ponto, tamanho, alpha, angulo in renderizadas:
            if indice % 14 == 0:
                cauda = QPointF(
                    ponto.x() - math.cos(angulo) * raio * 0.035,
                    ponto.y() - math.sin(angulo) * raio * 0.035,
                )
                pintor.setPen(
                    QPen(QColor(255, 160, 34, max(12, alpha // 2)), tamanho * 0.76)
                )
                pintor.drawLine(cauda, ponto)

            tom = int(156 + 72 * max(0.0, (profundidade + 1) / 2))
            cor = QColor(255, tom, 30 + int(32 * max(0.0, profundidade)), alpha)
            pintor.setPen(QPen(cor, tamanho, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            pintor.drawPoint(ponto)
        pintor.restore()

    def _desenhar_orbita(
        self,
        pintor,
        cx,
        cy,
        raio,
        tempo,
        fase,
        inclinacao_x,
        inclinacao_z,
        largura,
        alpha,
        abertura,
        velocidade,
    ):
        pontos = []
        passos = 150
        deslocamento = tempo * velocidade + fase
        achatamento = 1.0 - 0.21 * abs(math.sin(inclinacao_x))
        rotacao_tela = inclinacao_z + tempo * velocidade * 0.42
        cos_tela, sin_tela = math.cos(rotacao_tela), math.sin(rotacao_tela)
        for indice in range(passos + 1):
            angulo = abertura * indice / passos + deslocamento
            ondulacao = 1.0 + 0.018 * math.sin(3 * angulo + tempo + fase)
            ondulacao += 0.008 * math.sin(7 * angulo - tempo * 0.7)
            x = math.cos(angulo) * ondulacao
            y = math.sin(angulo) * achatamento * ondulacao
            x_rot = x * cos_tela - y * sin_tela
            y_rot = x * sin_tela + y * cos_tela
            profundidade = math.sin(angulo + fase + tempo * 0.4)
            perspectiva = 1.0 + profundidade * 0.035
            ponto = QPointF(cx + x_rot * raio * perspectiva, cy + y_rot * raio * perspectiva)
            pontos.append((ponto, profundidade))

        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for indice in range(passos):
            ponto_a, profundidade_a = pontos[indice]
            ponto_b, profundidade_b = pontos[indice + 1]
            profundidade = (profundidade_a + profundidade_b) * 0.5
            luz = max(0.36, (profundidade + 1.0) * 0.5)
            brilho = 0.76 + 0.24 * math.sin(tempo * 2.2 + indice * 0.17 + fase)
            alfa_linha = int(alpha * luz * brilho)
            pintor.setPen(QPen(QColor(255, 119, 20, max(12, alfa_linha // 3)), largura * 3.3))
            pintor.drawLine(ponto_a, ponto_b)
            pintor.setPen(QPen(QColor(255, 190, 67, alfa_linha), largura))
            pintor.drawLine(ponto_a, ponto_b)
        pintor.restore()

    def _desenhar_ondas_externas(self, pintor, cx, cy, raio, tempo):
        """Ondas de energia que se expandem e somem em volta da esfera."""
        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        passos = 180
        ondas = []
        for indice in range(3):
            progresso = (tempo * 0.34 + indice / 3) % 1.0
            raio_onda = raio * (1.12 + progresso * 0.58)
            opacidade = int(128 * (1.0 - progresso) ** 1.55)
            inclinacao = 0.42 + indice * 0.31 + 0.08 * math.sin(tempo * 0.55 + indice)
            ondas.append((progresso, raio_onda, opacidade, inclinacao, indice))
            pontos = []

            for passo in range(passos + 1):
                angulo = math.tau * passo / passos
                ondulacao = 1.0 + 0.012 * math.sin(5 * angulo - tempo * 1.4 + indice)
                ondulacao += 0.006 * math.sin(9 * angulo + tempo * 0.8)
                x = math.cos(angulo) * ondulacao
                plano = math.sin(angulo) * ondulacao
                y = plano * math.cos(inclinacao)
                z = plano * math.sin(inclinacao)
                ponto, profundidade = self._projetar(
                    x, y, z, raio_onda, cx, cy, tempo, fase=indice * 0.73
                )
                pontos.append((ponto, profundidade))

            trilha = QPainterPath()
            frente = QPainterPath()
            dentro_da_frente = False
            for ponto, profundidade in pontos:
                trilha.lineTo(ponto) if not trilha.isEmpty() else trilha.moveTo(ponto)
                if profundidade > 0:
                    frente.lineTo(ponto) if dentro_da_frente else frente.moveTo(ponto)
                    dentro_da_frente = True
                else:
                    dentro_da_frente = False

            if opacidade > 2:
                pintor.setPen(
                    QPen(
                        QColor(255, 86, 12, max(5, int(opacidade * 0.22))),
                        max(8.0, raio * 0.09),
                    )
                )
                pintor.drawPath(trilha)
                pintor.setPen(
                    QPen(
                        QColor(255, 124, 28, int(opacidade * 0.68)),
                        max(6.0, raio * 0.065),
                    )
                )
                pintor.drawPath(trilha)
                pintor.setPen(
                    QPen(
                        QColor(255, 189, 79, int(opacidade * 1.12)),
                        max(2.0, raio * 0.014),
                    )
                )
                pintor.drawPath(trilha)
                pintor.setPen(
                    QPen(
                        QColor(255, 230, 151, min(230, int(opacidade * 1.38))),
                        max(3.0, raio * 0.026),
                    )
                )
                pintor.drawPath(frente)

        renderizadas = []
        for camada, theta, variacao_raio, fase, tamanho, velocidade in self._particulas_ondas:
            progresso, raio_base, opacidade, inclinacao, indice = ondas[camada]
            angulo = theta + tempo * velocidade * (1 if camada % 2 else -1)
            oscilacao = 1.0 + 0.012 * math.sin(angulo * 5 - tempo * 1.4 + indice)
            oscilacao += 0.006 * math.sin(angulo * 9 + tempo * 0.8)
            oscilacao += 0.008 * math.sin(tempo * 2.0 + fase)
            plano = math.sin(angulo) * oscilacao
            x = math.cos(angulo) * oscilacao
            y = plano * math.cos(inclinacao)
            z = plano * math.sin(inclinacao)
            ponto, profundidade = self._projetar(
                x,
                y,
                z,
                raio_base * (1.0 + variacao_raio),
                cx,
                cy,
                tempo,
                fase=indice * 0.73,
            )
            cintilacao = 0.58 + 0.42 * (0.5 + 0.5 * math.sin(tempo * 4.0 + fase))
            visibilidade = 0.38 + 0.62 * (profundidade + 1.0) * 0.5
            alpha = int(opacidade * cintilacao * visibilidade)
            if alpha > 6:
                renderizadas.append((profundidade, ponto, tamanho, alpha, fase))

        renderizadas.sort(key=lambda item: item[0])
        for indice, (_profundidade, ponto, tamanho, alpha, fase) in enumerate(renderizadas):
            if indice % 4 == 0:
                pintor.setPen(
                    QPen(
                        QColor(255, 106, 17, alpha // 3),
                        tamanho * 3.8,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap,
                    )
                )
                pintor.drawPoint(ponto)
            brilho = 150 + int(80 * (0.5 + 0.5 * math.sin(tempo * 3.1 + fase)))
            pintor.setPen(
                QPen(
                    QColor(255, brilho, 45, alpha),
                    tamanho,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            pintor.drawPoint(ponto)
        pintor.restore()

    def _desenhar_faixas(self, pintor, cx, cy, raio, tempo):
        """Faixas largas e luminosas percorrem órbitas inclinadas."""
        configuracoes = (
            (0.93, 0.92, 0.27, 1.9, 0.46, 1.0),
            (1.08, 0.72, 2.61, 1.55, -0.37, -0.72),
            (0.76, 0.98, 4.02, 1.72, 0.59, 0.84),
            (1.16, 0.68, 1.35, 1.38, -0.71, -0.57),
            (0.67, 0.88, 5.1, 1.48, 0.18, 1.2),
        )
        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)

        for indice, (escala, achatamento, fase, abertura, inclinacao, velocidade) in enumerate(
            configuracoes
        ):
            inicio = (fase + tempo * velocidade) % math.tau
            pontos = []
            quantidade = 76
            for passo in range(quantidade + 1):
                fracao = passo / quantidade
                angulo = inicio + abertura * fracao
                ondulacao = 1.0 + 0.025 * math.sin(4 * angulo + tempo * 1.8 + indice)
                plano = math.sin(angulo) * achatamento * ondulacao
                x = math.cos(angulo) * ondulacao
                y = plano * math.cos(inclinacao)
                z = plano * math.sin(inclinacao)
                ponto, profundidade = self._projetar(
                    x, y, z, raio * escala, cx, cy, tempo, fase=indice * 0.91
                )
                pontos.append((ponto, profundidade))

            borda_interna = []
            borda_externa = []
            for passo, (ponto, profundidade) in enumerate(pontos):
                anterior = pontos[max(0, passo - 1)][0]
                seguinte = pontos[min(quantidade, passo + 1)][0]
                dx = seguinte.x() - anterior.x()
                dy = seguinte.y() - anterior.y()
                comprimento = max(0.001, math.hypot(dx, dy))
                normal_x, normal_y = -dy / comprimento, dx / comprimento
                ponta = math.sin(math.pi * passo / quantidade) ** 0.55
                largura_faixa = raio * (0.047 + 0.008 * indice) * ponta
                borda_interna.append(
                    QPointF(ponto.x() - normal_x * largura_faixa, ponto.y() - normal_y * largura_faixa)
                )
                borda_externa.append(
                    QPointF(ponto.x() + normal_x * largura_faixa, ponto.y() + normal_y * largura_faixa)
                )

            fita = QPainterPath()
            fita.moveTo(borda_interna[0])
            for ponto in borda_interna[1:]:
                fita.lineTo(ponto)
            for ponto in reversed(borda_externa):
                fita.lineTo(ponto)
            fita.closeSubpath()

            # Uma fita translúcida dá volume; o traço fino cria o reflexo quente.
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(QColor(255, 104, 15, 58 + indice * 4))
            pintor.drawPath(fita)

            trilha = QPainterPath()
            trilha.moveTo(pontos[0][0])
            for ponto, _profundidade in pontos[1:]:
                trilha.lineTo(ponto)
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.setPen(QPen(QColor(255, 114, 20, 145), raio * 0.06))
            pintor.drawPath(trilha)
            pintor.setPen(
                QPen(
                    QColor(255, 198, 79, 195),
                    max(1.0, raio * 0.008),
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            pintor.drawPath(trilha)

            ponta, profundidade = pontos[-1]
            claridade = int(180 + 65 * max(0.0, (profundidade + 1.0) * 0.5))
            pintor.setPen(QPen(QColor(255, 225, 139, claridade), raio * 0.022, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            pintor.drawPoint(ponta)

        pintor.restore()

    def _desenhar_raios(self, pintor, cx, cy, raio, tempo):
        cor_base = self.CORES.get(self.estado, self.CORES["pronto"])
        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for indice, (angulo_base, comprimento, peso, fase) in enumerate(self._raios):
            angulo = angulo_base + tempo * (0.15 + indice % 4 * 0.018)
            angulo += 0.025 * math.sin(tempo * 1.7 + fase)
            interior = raio * (0.58 + 0.13 * math.sin(tempo * 1.1 + fase))
            exterior = raio * comprimento * (0.98 + 0.035 * math.sin(tempo * 2.0 + fase))
            a = QPointF(cx + math.cos(angulo) * interior, cy + math.sin(angulo) * interior)
            b = QPointF(cx + math.cos(angulo) * exterior, cy + math.sin(angulo) * exterior)
            cintilacao = 0.5 + 0.5 * (0.5 + 0.5 * math.sin(tempo * 2.6 + fase))
            alpha = int((42 + 100 * cintilacao) * (0.75 if indice % 3 else 1.0))
            pintor.setPen(QPen(QColor(cor_base.red(), 116, 24, alpha // 3), peso * 3.0))
            pintor.drawLine(a, b)
            pintor.setPen(QPen(QColor(255, 189, 78, alpha), peso * 0.8))
            pintor.drawLine(a, b)
        pintor.restore()

    def _desenhar_centro(self, pintor, cx, cy, raio, tempo):
        pulso = 1.0 + 0.045 * math.sin(tempo * 2.3) + 0.018 * math.sin(tempo * 4.7)
        tamanho = raio * 0.15 * pulso
        brilho = QRadialGradient(cx - tamanho * 0.08, cy - tamanho * 0.08, tamanho * 1.95)
        brilho.setColorAt(0.0, QColor(255, 255, 225, 255))
        brilho.setColorAt(0.18, QColor(255, 247, 164, 245))
        brilho.setColorAt(0.43, QColor(255, 211, 72, 190))
        brilho.setColorAt(0.74, QColor(255, 133, 25, 88))
        brilho.setColorAt(1.0, QColor(255, 102, 15, 0))

        pintor.save()
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(brilho)
        pintor.drawEllipse(QPointF(cx, cy), tamanho * 1.65, tamanho * 1.65)
        pintor.setBrush(QColor(255, 249, 195, 250))
        pintor.drawEllipse(QPointF(cx, cy), tamanho * 0.43, tamanho * 0.43)
        pintor.setBrush(QColor(255, 255, 235, 255))
        pintor.drawEllipse(QPointF(cx, cy), tamanho * 0.24, tamanho * 0.24)
        pintor.restore()

    def paintEvent(self, _evento):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        tempo = self._relogio.elapsed() / 1000.0
        largura = min(self.width(), self.height())
        cx, cy = self.width() / 2.0, self.height() / 2.0
        pulso = 1.0 + 0.012 * math.sin(tempo * 1.4)
        raio = largura * 0.31 * pulso

        self._desenhar_halo(pintor, cx, cy, raio, tempo)
        self._desenhar_ondas_externas(pintor, cx, cy, raio, tempo)
        self._desenhar_malha(pintor, cx, cy, raio * 0.88, tempo, fase=0.0, alpha_base=25)
        self._desenhar_malha(pintor, cx, cy, raio * 0.62, tempo, fase=1.28, alpha_base=17)
        self._desenhar_trama_irregular(pintor, cx, cy, raio, tempo, fase=1.47)
        self._desenhar_trama_irregular(pintor, cx, cy, raio * 0.7, tempo, fase=0.24)

        self._desenhar_orbita(
            pintor, cx, cy, raio * 1.03, tempo, 0.18, 0.72, 0.96, 3.05, 178, 5.35, 0.4
        )
        self._desenhar_orbita(
            pintor, cx, cy, raio * 0.88, tempo, 1.7, -1.02, -0.12, 1.55, 132, 5.85, -0.39
        )
        self._desenhar_orbita(
            pintor, cx, cy, raio * 1.16, tempo, 2.6, 0.76, -1.08, 1.25, 112, 4.25, 0.23
        )
        self._desenhar_orbita(
            pintor, cx, cy, raio * 0.6, tempo, 4.1, 0.93, 0.64, 1.05, 103, 4.75, -0.45
        )

        self._desenhar_faixas(pintor, cx, cy, raio, tempo)
        self._desenhar_particulas(pintor, cx, cy, raio, tempo)
        self._desenhar_raios(pintor, cx, cy, raio, tempo)
        self._desenhar_centro(pintor, cx, cy, raio, tempo)

    def mousePressEvent(self, evento):
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        if evento.button() == Qt.MouseButton.LeftButton:
            dx = evento.position().x() - self.width() / 2
            dy = evento.position().y() - self.height() / 2
            limite = min(self.width(), self.height()) * 0.27
            if dx * dx + dy * dy <= limite * limite:
                self.alternar_microfone.emit()
                evento.accept()
                return
        evento.ignore()

    def keyPressEvent(self, evento):
        if evento.key() == Qt.Key.Key_Space:
            self.alternar_microfone.emit()
            evento.accept()
            return
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.solicitar_texto.emit()
            evento.accept()
            return
        super().keyPressEvent(evento)
