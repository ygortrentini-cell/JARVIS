import re
import webbrowser
import ctypes
from urllib.parse import quote_plus


def extrair_pedido_visual(comando):
    c = str(comando or "").strip()

    m = re.search(
        r"(?:pesquise|procure|mostre|encontre)\s+"
        r"(?:imagens?\s+(?:de|sobre)\s+|videos?\s+(?:de|sobre)\s+)(.+)",
        c,
        re.I
    )

    if not m:
        return None

    pedido = m.group(1).strip()
    tipo = "video" if re.search(r"video", c, re.I) else "imagem"

    return {"tipo": tipo, "pedido": pedido}


def abrir_pesquisa_visual(pedido, tipo="imagem"):
    pedido = str(pedido or "").strip()

    if not pedido:
        return False

    url = (
        "https://www.youtube.com/results?search_query="
        if tipo == "video"
        else "https://www.google.com/search?tbm=isch&q="
    ) + quote_plus(pedido)

    return bool(webbrowser.open(url))


def tocar_back_in_black():
    """Controla a reprodução de mídia pelo Windows sem abrir janelas."""

    try:
        VK_MEDIA_PLAY_PAUSE = 0xB3
        KEYEVENTF_KEYUP = 0x0002

        ctypes.windll.user32.keybd_event(
            VK_MEDIA_PLAY_PAUSE, 0, 0, 0
        )

        ctypes.windll.user32.keybd_event(
            VK_MEDIA_PLAY_PAUSE, 0, KEYEVENTF_KEYUP, 0
        )

        return True

    except Exception:
        return False