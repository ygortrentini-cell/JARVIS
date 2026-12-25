import threading
import time

import feedparser

from urllib.request import Request, urlopen


# ==========================================
# FONTES DE NOTÍCIAS
# ==========================================

_FEEDS = [
    (
        "Agência Brasil",
        "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml"
    ),
    (
        "NASA",
        "https://www.nasa.gov/news-release/feed/"
    ),
]


# ==========================================
# CACHE
# ==========================================

_lock = threading.Lock()

_cache = []
_cache_time = 0

TEMPO_CACHE = 900


# ==========================================
# CARREGAR MANCHETES
# ==========================================

def carregar_manchetes(limite=None):
    """
    Carrega notícias das fontes configuradas.

    limite:
        Quantidade máxima de notícias retornadas.
        None retorna todas as notícias disponíveis.
    """

    global _cache, _cache_time

    with _lock:

        # Verifica se o cache ainda é válido.
        if _cache and time.time() - _cache_time < TEMPO_CACHE:

            noticias = list(_cache)

            return noticias[:limite] if limite is not None else noticias

        itens = []

        for fonte, url in _FEEDS:

            try:
                requisicao = Request(
                    url,
                    headers={
                        "User-Agent": "JARVIS/1.0"
                    }
                )

                with urlopen(requisicao, timeout=6) as resposta:
                    dados = resposta.read()

                feed = feedparser.parse(dados)

                for noticia in feed.entries[:5]:

                    item = {
                        "titulo": noticia.get(
                            "title",
                            "Sem título"
                        ),

                        "fonte": fonte,

                        "resumo": noticia.get(
                            "summary",
                            ""
                        ),

                        "link": noticia.get(
                            "link",
                            ""
                        ),

                        "data": noticia.get(
                            "published",
                            ""
                        )
                    }

                    itens.append(item)

            except Exception as erro:

                print(
                    f"[JARVIS Notícias] "
                    f"Falha ao consultar {fonte}: {erro}"
                )

                continue

        # Atualiza o cache.
        _cache = itens
        _cache_time = time.time()

        noticias = list(_cache)

        return noticias[:limite] if limite is not None else noticias


# ==========================================
# DESCOBERTAS
# ==========================================

def carregar_descobertas(limite=None):
    return carregar_manchetes(limite=limite)


# ==========================================
# FORMATAR MANCHETES
# ==========================================

def formatar_manchetes(itens, limite=5):

    if not itens:
        return "Nenhuma notícia disponível no momento."

    noticias = itens[:limite]

    return " | ".join(
        f"{item.get('fonte', 'Notícias')}: "
        f"{item.get('titulo', 'Sem título')}"
        for item in noticias
    )


# ==========================================
# OBTER NOTÍCIAS
# ==========================================

def obter_noticias(limite=None):
    return carregar_manchetes(limite=limite)