"""Memória resumida e decisões vinculadas a cada projeto."""
import json,re
from pathlib import Path
from datetime import datetime
from threading import Lock
RAIZ=Path(__file__).resolve().parents[1]; PASTA=RAIZ/"dados"/"contextos_projetos"
class MemoriaProjetos:
    def __init__(self,pasta=PASTA): self.pasta=Path(pasta); self._lock=Lock()
    def _arquivo(self,projeto):
        if not projeto: return None
        ident=re.sub(r"[^a-zA-Z0-9_-]","",str(projeto.get("id","")))[:80]
        return self.pasta/f"{ident}.json" if ident else None
    def _ler(self,projeto):
        f=self._arquivo(projeto)
        if not f: return {"conversas":[],"decisoes":[]}
        try: d=json.loads(f.read_text(encoding="utf-8"))
        except (OSError,ValueError,TypeError): d={}
        if not isinstance(d,dict): d={}
        d["conversas"]=d.get("conversas",[]) if isinstance(d.get("conversas",[]),list) else []
        d["decisoes"]=d.get("decisoes",[]) if isinstance(d.get("decisoes",[]),list) else []
        return d
    def _salvar(self,projeto,d):
        f=self._arquivo(projeto)
        if not f: return
        self.pasta.mkdir(parents=True,exist_ok=True); tmp=f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8"); tmp.replace(f)
    def registrar_conversa(self,projeto,pergunta,resposta):
        if not projeto:return
        with self._lock:
            d=self._ler(projeto); d["conversas"].append({"data":datetime.now().isoformat(timespec="seconds"),"usuario":str(pergunta),"jarvis":str(resposta)})
            d["conversas"]=d["conversas"][-80:]; self._salvar(projeto,d)
    def adicionar_decisao(self,projeto,decisao):
        if not projeto:return "Nenhum projeto está ativo."
        with self._lock:
            d=self._ler(projeto); d["decisoes"].append({"data":datetime.now().isoformat(timespec="seconds"),"texto":str(decisao)})
            d["decisoes"]=d["decisoes"][-60:]; self._salvar(projeto,d)
        return "Decisão registrada no projeto."
    def resumo(self,projeto):
        if not projeto:return "Não há projeto ativo no momento."
        with self._lock:d=self._ler(projeto)
        nome=projeto.get("nome",projeto.get("id","Projeto")); dec=d["decisoes"]
        return f"Projeto ativo: {nome}. Decisões registradas: "+("; ".join(x.get("texto","") for x in dec[-8:]) if dec else "nenhuma até agora")+f". Conversas registradas: {len(d['conversas'])}."
