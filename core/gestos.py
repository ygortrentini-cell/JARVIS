"""Gestos direcionais por movimento entre quadros, sem câmera em segundo plano."""
import time


class DetectorGestos:
    def __init__(self):
        self.anterior = None
        self.inicio = None
        self.ultimo = 0

    def analisar_quadro(self, quadro, agora=None):
        import numpy as np
        agora = time.monotonic() if agora is None else agora
        cinza = np.asarray(quadro).astype("float32").mean(axis=2)
        if self.anterior is None or self.anterior.shape != cinza.shape:
            self.anterior = cinza
            return None
        diferenca = abs(cinza - self.anterior)
        self.anterior = cinza
        ys, xs = np.where(diferenca > 24)
        if len(xs) < 60:
            self.inicio = None if self.inicio and agora - self.inicio[2] > .8 else self.inicio
            return None
        x, y = float(xs.mean()), float(ys.mean())
        if self.inicio is None or agora - self.inicio[2] > .8:
            self.inicio = (x, y, agora)
            return None
        dx, dy = x - self.inicio[0], y - self.inicio[1]
        if agora - self.ultimo < 1 or max(abs(dx), abs(dy)) < min(cinza.shape) * .22:
            return None
        self.ultimo, self.inicio = agora, None
        return ("direita" if dx > 0 else "esquerda") if abs(dx) > abs(dy) else ("baixo" if dy > 0 else "cima")

    def capturar(self, segundos=4):
        from PySide6.QtCore import QEventLoop, QTimer
        from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices, QVideoSink
        import numpy as np
        if not QMediaDevices.videoInputs():
            return None
        camera, sessao, sensor = QCamera(), QMediaCaptureSession(), QVideoSink()
        sessao.setCamera(camera)
        sessao.setVideoSink(sensor)
        loop, limite = QEventLoop(), QTimer()
        limite.setSingleShot(True)
        limite.timeout.connect(loop.quit)
        resultado = []
        def quadro(frame):
            imagem = frame.toImage().convertToFormat(__import__("PySide6.QtGui", fromlist=["QImage"]).QImage.Format.Format_RGB888)
            if imagem.isNull():
                return
            imagem = imagem.scaled(160, 120)
            dados = np.frombuffer(imagem.constBits(), dtype=np.uint8, count=imagem.sizeInBytes())
            matriz = dados.reshape(imagem.height(), imagem.bytesPerLine())[:, :imagem.width()*3].reshape(imagem.height(), imagem.width(), 3)
            gesto = self.analisar_quadro(matriz)
            if gesto:
                resultado.append(gesto)
                loop.quit()
        sensor.videoFrameChanged.connect(quadro)
        try:
            camera.start()
            limite.start(int(min(6, max(1, segundos)) * 1000))
            loop.exec()
        finally:
            camera.stop()
            sessao.setCamera(None)
            limite.stop()
        return resultado[0] if resultado else None
