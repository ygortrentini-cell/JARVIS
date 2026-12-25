"""Espaço de trabalho local e seleção de projetos do JARVIS."""
from __future__ import annotations
import json, re, unicodedata
from datetime import datetime
from pathlib import Path
from threading import Lock

RAIZ = Path(__file__).resolve().parents[1]
PASTA_WORKSPACE = RAIZ / "workspace"
ARQUIVO_PROJETOS = RAIZ / "dados" / "projetos.json"

class GestorProjetos:
    def __init__(self, arquivo=ARQUIVO_PROJETOS, workspace=PASTA_WORKSPACE):
        self.arquivo, self.workspace = Path(arquivo), Path(workspace)
        self._trava = Lock(); self._estado = self._carregar()
    @staticmethod
    def _agora(): return datetime.now().isoformat(timespec="seconds")
    @staticmethod
    def _identificador(nome):
        s=unicodedata.normalize("NFKD",str(nome).casefold())
        s="".join(c for c in s if not unicodedata.combining(c))
        return re.sub(r"[^a-z0-9]+","-",s).strip("-")[:60]
    def _carregar(self):
        try: estado=json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError,ValueError,TypeError): estado={}
        if not isinstance(estado,dict): estado={}
        estado["projetos"]=[p for p in estado.get("projetos",[]) if isinstance(p,dict)] if isinstance(estado.get("projetos",[]),list) else []
        estado["ativo"]=str(estado.get("ativo") or "")
        return estado
    def _salvar(self):
        self.arquivo.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.arquivo.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self._estado,ensure_ascii=False,indent=2),encoding="utf-8"); tmp.replace(self.arquivo)
    def listar(self):
        with self._trava: projetos=[dict(p) for p in self._estado["projetos"]]; ativo=self._estado["ativo"]
        if not projetos: return "Ainda não há projetos. Diga: crie um projeto chamado robô caseiro."
        return "Projetos disponíveis: "+"; ".join(str(p.get("nome",p.get("id","Projeto")))+(" (ativo)" if p.get("id")==ativo else "") for p in projetos)+"."
    def criar(self,nome,confirmacao=None):
        nome=re.sub(r"\s+"," ",str(nome or "")).strip(" .,!? "); ident=self._identificador(nome)
        if len(nome)<2 or len(ident)<2: return "Escolha um nome de projeto com pelo menos dois caracteres."
        with self._trava: existe=next((p for p in self._estado["projetos"] if p.get("id")==ident),None)
        if existe: return self.ativar(ident)
        destino=(self.workspace/ident).resolve()
        try: destino.relative_to(self.workspace.resolve())
        except ValueError: return "O nome do projeto não gerou um caminho seguro."
        if confirmacao is None or not confirmacao.pedir("Criar projeto",f"O JARVIS quer criar o projeto ‘{nome}’.",f"Pasta: workspace\\{ident}"): return "Criação de projeto cancelada."
        try:
            destino.mkdir(parents=True,exist_ok=False)
            (destino/"README.md").write_text(f"# {nome}\n\nProjeto criado pelo JARVIS em {self._agora()}.\n",encoding="utf-8")
        except OSError as e: return f"Não consegui criar o projeto: {e}"
        p={"id":ident,"nome":nome,"criado_em":self._agora(),"atualizado_em":self._agora()}
        try:
            with self._trava: self._estado["projetos"].append(p); self._estado["ativo"]=ident; self._salvar()
        except OSError as e: return f"A pasta foi criada, mas não consegui registrar o projeto: {e}"
        return f"Projeto {nome} criado e definido como ativo."
    def ativar(self,nome):
        ident=self._identificador(nome)
        with self._trava:
            p=next((p for p in self._estado["projetos"] if p.get("id")==ident),None)
            if p is None: return f"Não encontrei o projeto {nome}."
            self._estado["ativo"]=ident; p["atualizado_em"]=self._agora(); self._salvar()
            return f"Projeto ativo: {p.get('nome',ident)}."
    def contexto_ativo(self):
        with self._trava:
            p=next((p for p in self._estado["projetos"] if p.get("id")==self._estado["ativo"]),None)
            return dict(p) if p else None
