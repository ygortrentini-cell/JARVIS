"""Consulta de processos e janelas do Windows, com foco autorizado."""
import ctypes
import os

try:
    import psutil
except ImportError:
    psutil = None


def processos(limite=8):
    if psutil is None:
        return []
    itens = []
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            info = p.info
            if info["memory_info"]:
                itens.append({"pid": info["pid"], "nome": info["name"] or "?",
                              "ram_mb": round(info["memory_info"].rss / 1024**2, 1)})
        except (psutil.Error, KeyError):
            continue
    return sorted(itens, key=lambda p: p["ram_mb"], reverse=True)[:limite]


def janelas():
    if os.name != "nt":
        return []
    from ctypes import wintypes
    user = ctypes.WinDLL("user32", use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    itens = []

    @callback
    def coletar(hwnd, _):
        if user.IsWindowVisible(hwnd):
            tamanho = min(user.GetWindowTextLengthW(hwnd), 512)
            if tamanho:
                titulo = ctypes.create_unicode_buffer(tamanho + 1)
                user.GetWindowTextW(hwnd, titulo, tamanho + 1)
                if titulo.value:
                    itens.append({"id": int(hwnd), "titulo": titulo.value})
        return True

    user.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    user.EnumWindows(coletar, 0)
    return itens


def focar_janela(identificador, confirmacao):
    alvo = next((j for j in janelas() if str(j["id"]) == str(identificador)), None)
    if not alvo or confirmacao is None:
        return "Janela indisponível ou ação sem confirmação."
    if not confirmacao.pedir("Focar janela", "Trazer esta janela para frente?", alvo["titulo"]):
        return "Ação cancelada."
    from ctypes import wintypes
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.SetForegroundWindow.argtypes = [wintypes.HWND]
    return "Janela ativada." if user.SetForegroundWindow(alvo["id"]) else "O Windows não permitiu ativar a janela."
