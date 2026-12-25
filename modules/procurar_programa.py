import os
import sys

def procurar(nome):
    if sys.platform != "win32":
        return False
    nome = str(nome or "").strip().lower()
    if not nome:
        return False
    pastas = [
        os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"),
                     r"Microsoft\Windows\Start Menu\Programs"),
        os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
        os.path.join(os.environ.get("USERPROFILE", ""), "Desktop"),
        os.path.join(os.environ.get("PUBLIC", r"C:\Users\Public"), "Desktop"),
    ]
    for pasta in filter(os.path.isdir, pastas):
        for raiz, _, arquivos in os.walk(pasta):
            for arquivo in arquivos:
                if arquivo.lower().endswith((".lnk", ".exe", ".appref-ms")) and nome in arquivo.lower():
                    try:
                        os.startfile(os.path.join(raiz, arquivo))
                        return True
                    except OSError:
                        continue
    return False
