"""Diálogo de confirmação: ações são negadas por padrão."""
from threading import Event
from PySide6.QtCore import QObject,Signal,Slot
from PySide6.QtWidgets import QApplication,QMessageBox
class Confirmacao(QObject):
    solicitada=Signal(object)
    def __init__(self,parent=None):
        super().__init__(parent); self.solicitada.connect(self._mostrar)
    def pedir(self,titulo,resumo,detalhes="",tempo_limite=180):
        if QApplication.instance() is None:return False
        pedido={"titulo":str(titulo),"resumo":str(resumo),"detalhes":str(detalhes),"evento":Event(),"autorizada":False}
        self.solicitada.emit(pedido)
        pedido["evento"].wait(max(1,min(int(tempo_limite),300)))
        return bool(pedido["autorizada"])
    @Slot(object)
    def _mostrar(self,p):
        try:
            caixa=QMessageBox();caixa.setIcon(QMessageBox.Warning);caixa.setWindowTitle(p["titulo"]);caixa.setText(p["resumo"]);caixa.setInformativeText("Autorizar esta operação?");caixa.setDetailedText(p["detalhes"]);caixa.setStandardButtons(QMessageBox.Yes|QMessageBox.No);caixa.setDefaultButton(QMessageBox.No)
            p["autorizada"]=caixa.exec()==QMessageBox.Yes
        finally:p["evento"].set()
