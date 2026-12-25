"""Coordena intenção, contexto e execução pelo processador existente."""

import re
from dataclasses import dataclass
from typing import Protocol

from core.memoria import carregar_memoria, obter
from modules.util import normalizar_comando
from core.experiencias import Experiencias


@dataclass(frozen=True)
class Plano:
    intencao: str
    pedido: str
    usa_ferramentas: bool


class Motor(Protocol):
    def perguntar(self, texto: str, origem_voz: bool = False) -> str: ...


class Cerebro:
    """Uma entrada única para texto e voz. O processador conserva as ferramentas."""

    def __init__(self, motor: Motor):
        self.motor = motor
        self.ultimo_plano = None
        self.ultimo_pedido = ""
        self.experiencias = Experiencias()

    def planejar(self, texto):
        pedido = str(texto or "").strip()
        normal = normalizar_comando(pedido)
        if re.search(r"\d", normal) and re.search(
            r"\b(?:vezes|mais|menos|multiplicado por|dividido por)\b|[+*/]", pedido.lower()
        ):
            tipo = "calculo"
        elif re.match(r"^(?:por favor )?(?:abra|abre|abrir|feche|pesquise|procure|crie|edite|execute|verifique|consulte)\b", normal):
            tipo = "acao"
        elif not normal or normal in {"faca aquilo", "faz aquilo", "resolva isso", "faca isso"}:
            tipo = "ambiguo"
        elif normal.startswith(("o que", "qual", "como", "por que", "quando", "quanto")):
            tipo = "pergunta"
        else:
            tipo = "conversa"
        return Plano(tipo, pedido, tipo in {"acao", "pergunta"})

    def perguntar(self, texto, origem_voz=False):
        plano = self.planejar(texto)
        self.ultimo_plano = plano
        projeto = ""
        gestor = getattr(self.motor, "projetos", None)
        if gestor:
            atual = gestor.contexto_ativo()
            if atual:
                projeto = str(atual.get("id", ""))
        consulta = self.experiencias.consultar(plano.pedido, projeto)
        if consulta:
            return consulta
        exclusao = self.experiencias.esquecer(plano.pedido, getattr(self.motor, "confirmacao", None))
        if exclusao:
            return exclusao
        fato = self.experiencias.guardar_fato(plano.pedido, projeto)
        if fato:
            return fato
        feedback = self.experiencias.registrar_feedback(plano.pedido, projeto, self.ultimo_pedido)
        if feedback:
            return feedback
        self.ultimo_pedido = plano.pedido
        if plano.intencao == "ambiguo":
            return "Qual ação você gostaria que eu realizasse?"
        if normalizar_comando(plano.pedido) == "o que voce sabe sobre mim":
            try:
                fatos = carregar_memoria()
            except (OSError, ValueError):
                fatos = {}
            from config import NOME_USUARIO
            recentes = self.experiencias.fatos(projeto)
            if recentes:
                fatos = dict(fatos)
                fatos["informações registradas"] = [r["conteudo"] for r in recentes]
            if not fatos:
                return f"Sei que seu nome é {NOME_USUARIO}. Ainda não tenho outras informações pessoais salvas."
            detalhes = fatos.get("fatos", [])
            if isinstance(detalhes, str):
                detalhes = [detalhes]
            detalhes = [str(item) for item in detalhes]
            detalhes.extend(f"{chave}: {valor}" for chave, valor in fatos.items() if chave != "fatos")
            return f"Sei que seu nome é {NOME_USUARIO}. " + "; ".join(detalhes)
        try:
            resposta = self.motor.perguntar(plano.pedido, origem_voz)
        except Exception as erro:
            self.experiencias.registrar(plano.pedido, type(erro).__name__, projeto, False)
            raise
        pedido_normal = normalizar_comando(plano.pedido)
        visual_privado = any(t in pedido_normal for t in (
            "tela", "imagem", "controle da janela", "inspecione a janela", "ativar gesto", "usar gesto"
        ))
        if resposta and not visual_privado:
            self.experiencias.registrar(plano.pedido, resposta, projeto)
        return str(resposta).strip() if resposta else "Qual resultado você espera desse pedido?"
