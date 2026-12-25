"""Atualizador compatível com o core do J.A.R.V.I.S.

Nesta versão, consulta as releases, mas não baixa nem instala
atualizações automaticamente.
"""

import json
from urllib.request import Request, urlopen


API = "https://api.github.com/repos/ygortrentini-cell/JARVIS/releases/latest"


class Atualizador:

    def __init__(self):
        self.pacote_preparado = None

    def verificar_e_preparar(self):
        try:
            req = Request(
                API,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "JARVIS-Updater",
                },
            )

            with urlopen(req, timeout=8) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))

            return {
                "status": "consulta_concluida",
                "disponivel": True,
                "versao": dados.get("tag_name", "desconhecida"),
                "resumo": dados.get("body", ""),
                "url": dados.get("html_url", ""),
            }

        except Exception as erro:
            return {
                "status": "erro",
                "disponivel": False,
                "erro": str(erro),
            }

    def agendar_aplicacao(self, pid=None):
        return False