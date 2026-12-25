import re
import unicodedata

CORRECOES_TRANSCRICAO = {
    "jarvis": "JARVIS",
    "javis": "JARVIS",
    "engenharia lografica": "engenharia holográfica",
    "engenharia holografica": "engenharia holográfica",
    "abre o brave": "abra o Brave",
}

def corrigir_transcricao(texto):
    texto = str(texto or "").strip()
    for errado, correto in CORRECOES_TRANSCRICAO.items():
        texto = re.sub(re.escape(errado), correto, texto, flags=re.IGNORECASE)
    return texto

def limpar_texto(texto):
    texto = str(texto or "")
    texto = re.sub(r"[`*_#]", "", texto)
    texto = re.sub(r"https?://\S+", "", texto)
    texto = re.sub(r"[\U0001F300-\U0001FAFF]", "", texto)
    return re.sub(r"\s+", " ", texto).strip()

def normalizar_comando(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()
