from core.memoria import adicionar
from core.lembrar import verificar
from core.tarefas import GestorTarefas
from core.projetos import GestorProjetos
from core.contexto_projeto import MemoriaProjetos
from core.fila_autorizada import FilaAutorizada
import re
from modules.arquivos import executar_arquivo
from modules.calculadora import calcular
from modules.comandos import (
    executar as executar_comando,
    separar_abertura_pesquisa,
)
from modules.respostas import resposta_rapida
from modules.sistema import executar_sistema
from modules.util import corrigir_transcricao, normalizar_comando
from modules.noticias import carregar_manchetes, formatar_manchetes
from modules.midia import abrir_pesquisa_visual, extrair_pedido_visual
from modules.briefing import obter_briefing
from modules.aprendizado import responder_aprendizado
from modules import windows


class Processador:
    """Encaminha pedidos para ações locais rápidas ou para o modelo de IA."""

    def __init__(self, inteligencia):
        self.inteligencia = inteligencia
        self.tarefas = GestorTarefas()
        self.projetos = getattr(inteligencia, "projetos", GestorProjetos())
        self.memoria_projetos = MemoriaProjetos()
        self.fila_autorizada = FilaAutorizada()
        self._acao_pendente = None
        self.ultimas_manchetes = None
        self.atualizou_manchetes = False
        self.verificar_atualizacao_callback = None

    @staticmethod
    def _acao_arquivo(comando):
        comando = comando.lower()
        verbo = comando.startswith(
            ("abra ", "abre ", "abrir ", "acesse ", "acessar ", "mostre ", "mostrar ")
        )
        pasta_conhecida = any(
            termo in comando
            for termo in ("downloads", "documentos", "área de trabalho", "desktop")
        )
        return verbo and pasta_conhecida

    @staticmethod
    def _criacao_arquivo_ou_pasta(comando):
        comando = comando.lower()
        return any(
            termo in comando
            for termo in ("crie uma pasta chamada", "crie um arquivo chamado")
        )

    @staticmethod
    def _pede_briefing(comando_normalizado):
        saudacoes = {
            "bom dia", "bom dia jarvis", "boa tarde", "boa tarde jarvis",
            "boa noite", "boa noite jarvis",
        }
        pedidos = {
            "briefing", "resumo do dia", "resumo de hoje", "resumo da manha",
            "o que importa hoje", "o que e importante hoje",
            "o que preciso saber hoje", "me atualize",
        }
        return comando_normalizado in saudacoes or comando_normalizado in pedidos

    def _comando_projeto(self, comando, comando_normalizado):
        if comando_normalizado in {"listar projetos", "meus projetos", "mostrar projetos"}:
            return self.projetos.listar()

        criar = re.match(
            r"^(?:crie|criar)\s+(?:um\s+)?projeto(?:\s+chamado)?\s+(.+)$",
            comando,
            flags=re.IGNORECASE,
        )
        if criar:
            return self.projetos.criar(criar.group(1), self.inteligencia.confirmacao)

        ativar = re.match(
            r"^(?:abrir|abra|ativar|use|usar)\s+(?:o\s+)?projeto\s+(.+)$",
            comando,
            flags=re.IGNORECASE,
        )
        if ativar:
            return self.projetos.ativar(ativar.group(1))
        return None

    def _registrar_resposta_local(self, comando, resposta):
        adicionar("user", comando)
        adicionar("assistant", resposta)
        self.memoria_projetos.registrar_conversa(
            self.projetos.contexto_ativo(), comando, resposta
        )
        return resposta

    def perguntar(self, texto, origem_voz=False):
        tarefa_id = self.tarefas.iniciar(
            texto, "voz" if origem_voz else "texto"
        )
        self.tarefas.registrar_etapa(tarefa_id, "Interpretando pedido.")
        try:
            resposta = self._perguntar(texto, origem_voz)
        except Exception as erro:
            self.tarefas.falhar(tarefa_id, str(erro))
            raise

        if resposta:
            normal = normalizar_comando(texto)
            visual = any(t in normal for t in ("tela", "imagem", "inspecione a janela", "controle da janela"))
            self.tarefas.concluir(tarefa_id, "Análise visual concluída." if visual else resposta)
        else:
            self.tarefas.falhar(tarefa_id, "Nenhuma resposta ou ação foi produzida.")
        return resposta

    def _perguntar(self, texto, origem_voz=False):
        self.ultimas_manchetes = None
        self.atualizou_manchetes = False
        comando = corrigir_transcricao(texto.strip())
        if not comando:
            return ""

        comando_normalizado = normalizar_comando(comando)
        from core.consultas_rapidas import consultar
        consulta_local=consultar(comando)
        if consulta_local:
            return consulta_local

        ponte = getattr(self, "ponte_visual", None)
        if ponte and comando_normalizado in {"listar dispositivos externos", "quais dispositivos externos estao conectados"}:
            return ponte.chamar("estado_dispositivos")
        if ponte and comando_normalizado in {"ativar gesto", "ativar gestos", "usar gesto", "usar gestos"}:
            if not self.inteligencia.confirmacao or not self.inteligencia.confirmacao.pedir(
                "Câmera", "Autorizar a câmera por até 4 segundos para detectar movimento?"
            ):
                return "Uso da câmera cancelado."
            return self._registrar_resposta_local(comando, ponte.chamar("gesto"))
        if ponte and comando_normalizado in {"abrir modo engenheiro", "abra modo engenheiro", "modo engenheiro"}:
            return self._registrar_resposta_local(comando, ponte.chamar("abrir"))
        if ponte and any(v in comando_normalizado for v in ("crie um cubo", "crie uma esfera", "crie um cone",
                                                            "crie um cilindro", "adicione um cubo", "adicione uma esfera")):
            return self._registrar_resposta_local(comando, ponte.chamar("controlar", comando))
        if ponte and any(t in comando_normalizado for t in (
            "modelo em tres dimensoes", "mostrar modelo 3d", "mostre o modelo", "gire o modelo",
            "girar modelo", "aproxime o modelo", "afaste o modelo", "mova o modelo"
        )):
            return self._registrar_resposta_local(comando, ponte.chamar("controlar", comando))
        if ponte and comando_normalizado.startswith(("analise minha tela", "analise a tela", "descreva minha tela",
                                                      "descreva a tela", "analise a engenharia holografica",
                                                      "analise a tela do jarvis", "analise o jarvis",
                                                      "veja a tela", "veja a engenharia holografica")):
            from core.visao import Visao
            from config import MODELO_IA
            visao = Visao(MODELO_IA)
            visao.captura = ponte
            return visao.analisar(comando, self.inteligencia.confirmacao)
        if ponte and comando_normalizado in {"analise uma imagem", "analise imagem", "analisar imagem"}:
            from core.visao import Visao
            from config import MODELO_IA
            caminho = ponte.chamar("escolher_imagem")
            resposta = Visao(MODELO_IA).analisar(comando, self.inteligencia.confirmacao, caminho) if caminho else "Seleção cancelada."
            return resposta
        if comando_normalizado in {"inspecione a janela", "listar controles da janela", "liste controles da janela"}:
            from modules.acessibilidade import listar
            janela = ponte.chamar("escolher_janela") if ponte else 0
            controles = listar(self.inteligencia.confirmacao, janela)
            resposta = "Controles disponíveis: " + "; ".join(
                str(c.get("nome", "")) for c in controles[:25]
            ) if controles else "Nenhum controle disponível ou leitura cancelada."
            return resposta
        if comando_normalizado.startswith("acione o controle "):
            from modules.acessibilidade import acionar
            janela = ponte.chamar("escolher_janela") if ponte else 0
            return self._registrar_resposta_local(
                comando, acionar(comando.split(" ", 3)[-1], self.inteligencia.confirmacao, janela)
            )

        if comando_normalizado in {"listar janelas", "quais janelas estao abertas", "mostrar janelas abertas"}:
            itens = windows.janelas()
            resposta = ("Janelas abertas: " + "; ".join(j["titulo"] for j in itens[:12])
                        if itens else "Não encontrei janelas visíveis.")
            return self._registrar_resposta_local(comando, resposta)
        if comando_normalizado in {"listar processos", "processos usando mais memoria", "quais processos estao ativos"}:
            itens = windows.processos()
            resposta = ("Processos com maior uso de memória: " + "; ".join(
                f"{p['nome']} ({p['ram_mb']} MB)" for p in itens
            ) if itens else "Não consegui consultar os processos.")
            return self._registrar_resposta_local(comando, resposta)

        agendamentos = {
            "agende consulta do sistema": "estado_sistema",
            "agende consulta dos projetos": "projetos",
        }
        if comando_normalizado in agendamentos:
            autorizado = self.fila_autorizada.autorizar(
                agendamentos[comando_normalizado], self.inteligencia.confirmacao
            )
            return self._registrar_resposta_local(
                comando, "Consulta agendada." if autorizado else "Agendamento cancelado."
            )

        if comando_normalizado in {"tarefas pendentes", "quais tarefas estao pendentes", "listar tarefas pendentes"}:
            pendentes = [t for t in self.tarefas.pendentes() if t.get("descricao") != texto]
            resposta = ("Há tarefas pendentes: " + "; ".join(str(t.get("descricao", ""))[:120] for t in pendentes[:5])
                        if pendentes else "Não há tarefas pendentes registradas.")
            return self._registrar_resposta_local(comando, resposta)

        resposta = self._comando_projeto(comando, comando_normalizado)
        if resposta:
            return self._registrar_resposta_local(comando, resposta)

        decisao = re.match(
            r"^(?:anote|registre|guarde)\s+(?:no\s+)?projeto(?:\s+que)?\s+(.+)$",
            comando,
            flags=re.IGNORECASE,
        )
        if decisao:
            resposta = self.memoria_projetos.adicionar_decisao(
                self.projetos.contexto_ativo(), decisao.group(1)
            )
            return self._registrar_resposta_local(comando, resposta)

        if comando_normalizado in {
            "status do projeto", "resumo do projeto", "o que fizemos no projeto",
            "contexto do projeto", "decisoes do projeto",
        }:
            resposta = self.memoria_projetos.resumo(self.projetos.contexto_ativo())
            return self._registrar_resposta_local(comando, resposta)

        pedidos_atualizacao = {
            "verifique atualizacoes", "verificar atualizacoes",
            "cheque atualizacoes", "checar atualizacoes",
            "busque atualizacoes", "buscar atualizacoes",
            "procure atualizacoes", "procurar atualizacoes",
            "atualize jarvis", "atualize o jarvis", "atualiza jarvis",
            "atualize o sistema do jarvis", "atualize se jarvis",
            "atualizar jarvis agora", "verificar atualizacao",
            "checar atualizacao", "buscar atualizacao", "procurar atualizacao",
        }
        verbo_atualizacao = any(
            verbo in comando_normalizado.split()
            for verbo in ("verificar", "verifique", "checar", "cheque", "buscar", "busque", "procurar", "procure")
        )
        menciona_atualizacao = any(
            termo in comando_normalizado.split()
            for termo in ("atualizacao", "atualizacoes")
        )
        if comando_normalizado in pedidos_atualizacao or (verbo_atualizacao and menciona_atualizacao):
            if self.verificar_atualizacao_callback:
                self.verificar_atualizacao_callback()
            return self._registrar_resposta_local(
                comando,
                "Vou verificar se há uma versão nova. Se encontrar, aviso e preparo a atualização para o próximo encerramento.",
            )

        resposta = responder_aprendizado(comando_normalizado)
        if resposta:
            return self._registrar_resposta_local(comando, resposta)

        if self._pede_briefing(comando_normalizado):
            resposta, self.ultimas_manchetes = obter_briefing()
            self.atualizou_manchetes = True
            return self._registrar_resposta_local(comando, resposta)

        pedido_visual = extrair_pedido_visual(comando)
        if pedido_visual:
            tipo, consulta, assunto_para_explicar = pedido_visual
            if not consulta:
                resposta = f"Sobre qual assunto devo pesquisar {tipo}?"
                return self._registrar_resposta_local(comando, resposta)

            abriu = abrir_pesquisa_visual(tipo, consulta)
            if tipo == "vídeos":
                resposta_visual = f"Abri vídeos sobre {consulta} no YouTube." if abriu else "Não consegui abrir a busca de vídeos."
            else:
                resposta_visual = f"Abri imagens de {consulta} no navegador." if abriu else "Não consegui abrir a busca de imagens."

            if assunto_para_explicar:
                explicacao = self.inteligencia.perguntar(
                    f"Explique {assunto_para_explicar}", origem_voz=origem_voz
                )
                resposta = f"{explicacao}\n\n{resposta_visual}" if explicacao else resposta_visual
            else:
                resposta = resposta_visual
            return self._registrar_resposta_local(comando, resposta)

        afirmacoes = {
            "claro", "sim", "pode", "pode consultar", "pode verificar",
            "com certeza", "isso", "claro que sim", "pode sim", "por favor",
        }
        negativas = {"nao", "nao precisa", "deixa", "deixe", "cancela", "cancelar", "agora nao"}
        if self._acao_pendente == "consultar_sistema":
            self._acao_pendente = None
            if comando_normalizado in afirmacoes:
                resposta = executar_sistema("consultar sistema")
                if resposta:
                    return self._registrar_resposta_local(comando, resposta)
            if comando_normalizado in negativas:
                return self._registrar_resposta_local(comando, "Tudo bem. Não vou consultar o sistema.")

        resposta = calcular(comando)
        if resposta:
            return self._registrar_resposta_local(comando, resposta)

        resposta = executar_sistema(comando)
        if resposta:
            return self._registrar_resposta_local(comando, resposta)

        resposta = verificar(comando)
        if resposta:
            return self._registrar_resposta_local(comando, resposta)

        # Manchetes precisam de informação atual; não delegue esse pedido ao
        # modelo local, que pode não ter acesso à internet nem dados recentes.
        if any(termo in comando_normalizado.split() for termo in ("noticia", "noticias", "manchete", "manchetes")):
            assunto = re.search(
                r"\b(?:noticias?|manchetes?)\s+(?:sobre|de|do|da|dos|das)\s+(.+)$",
                comando_normalizado,
            )
            if assunto and assunto.group(1).strip() not in {
                "hoje", "agora", "dia", "ultimas", "recentes", "do dia",
            }:
                resposta = executar_comando(
                    f"pesquise notícias sobre {assunto.group(1)}",
                    self.inteligencia.confirmacao,
                )
                if resposta:
                    return self._registrar_resposta_local(comando, resposta)
            self.ultimas_manchetes = carregar_manchetes(limite=3)
            self.atualizou_manchetes = True
            resposta = formatar_manchetes(self.ultimas_manchetes)
            return self._registrar_resposta_local(comando, resposta)

        if self._acao_arquivo(comando) and not self._criacao_arquivo_ou_pasta(comando):
            resposta = executar_arquivo(comando, self.inteligencia.confirmacao)
            if resposta:
                return self._registrar_resposta_local(comando, resposta)

        # Criações e outros pedidos de arquivo são tratados pela ferramenta da IA.

        plano_composto = separar_abertura_pesquisa(comando)
        if plano_composto:
            programa, pesquisa = plano_composto
            navegadores = {"brave", "chrome", "edge", "firefox", "navegador", "browser"}
            if programa in navegadores and pesquisa:
                resposta = executar_comando(
                    f"dentro do {programa} pesquise sobre {pesquisa}",
                    self.inteligencia.confirmacao,
                )
                return self._registrar_resposta_local(comando, resposta or "Não consegui abrir a pesquisa.")

            resposta_abertura = executar_comando(
                f"abra {programa}", self.inteligencia.confirmacao
            )
            if not resposta_abertura or resposta_abertura.startswith("Não encontrei"):
                return self._registrar_resposta_local(comando, resposta_abertura or "Não consegui abrir o programa.")
            if not pesquisa:
                return self._registrar_resposta_local(comando, f"{resposta_abertura} O que devo pesquisar?")
            resposta_pesquisa = executar_comando(
                f"pesquise sobre {pesquisa}", self.inteligencia.confirmacao
            )
            return self._registrar_resposta_local(comando, f"{resposta_abertura} {resposta_pesquisa or ''}".strip())

        resposta = executar_comando(comando, self.inteligencia.confirmacao)
        if resposta:
            return self._registrar_resposta_local(comando, resposta)

        try:
            resposta = self.inteligencia.perguntar(comando, origem_voz=origem_voz)
        except (RuntimeError, OSError, ConnectionError):
            resposta = None
        if not resposta:
            resposta = resposta_rapida(comando) or (
                "O modelo local está indisponível agora. Posso executar comandos locais "
                "ou continuar quando o Ollama estiver disponível."
            )
        resposta_normalizada = normalizar_comando(resposta or "")
        ofereceu_consulta = (
            "sistema" in resposta_normalizada
            or any(
                termo in resposta_normalizada
                for termo in ("cpu", "memoria", "bateria", "disco")
            )
        ) and any(
            frase in resposta_normalizada
            for frase in (
                "posso consultar", "posso verificar", "quer que eu consulte",
                "quer que eu verifique",
            )
        )
        self._acao_pendente = "consultar_sistema" if ofereceu_consulta else None
        return resposta
