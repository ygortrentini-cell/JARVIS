"""Trava por usuário para impedir dois microfones simultâneos."""
import os
from pathlib import Path

from PySide6.QtCore import QLockFile


class InstanciaUnica:
    def __init__(self):
        pasta = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "JARVIS"
        pasta.mkdir(parents=True, exist_ok=True)
        self.trava = QLockFile(str(pasta / "instancia.lock"))
        self.trava.setStaleLockTime(0)

    def adquirir(self):
        return self.trava.tryLock(0)

    def liberar(self):
        self.trava.unlock()
