import sys
from PySide6.QtWidgets import QApplication, QWidget, QLabel
from PySide6.QtCore import QTimer

class CarroHUD(QWidget):
    def __init__(self):
        super().__init__()
        self.timer = QTimer()
        self.timer.timeout.connect(self.atualizar_carro)
        self.timer.start(100)
        
        self.label = QLabel("Carro Holográfico")
        self.label.setStyleSheet("background-color: rgba(0, 255, 255, 0.3); color: cyan; font-size: 48px;")
        self.label.setAlignment(Qt.AlignCenter)
        
        self.setup_ui()
    
    def setup_ui(self):
        self.setWindowTitle("HUD - Carro Holográfico")
        self.setGeometry(100, 100, 800, 600)
        self.setStyleSheet("""
            QWidget { background: rgba(0, 0, 50, 0.7); }
            QLabel { border: 2px solid cyan; border-radius: 10px; }
        """)
    
    def atualizar_carro(self):
        # Animação simples do carro
        self.label.setText("Carro Holográfico em movimento...")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CarroHUD()
    window.show()
    app.run()