"""Registro persistente de tarefas executadas pelo JARVIS."""
import json,uuid
from pathlib import Path
from datetime import datetime
from threading import Lock
ARQUIVO=Path(__file__).resolve().parents[1]/"dados"/"tarefas.json"
class GestorTarefas:
    def __init__(self,arquivo=ARQUIVO): self.arquivo=Path(arquivo); self._lock=Lock()
    def _carregar(self):
        try:d=json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError,ValueError,TypeError):d=[]
        return d if isinstance(d,list) else []
    def _salvar(self,d):
        self.arquivo.parent.mkdir(parents=True,exist_ok=True); t=self.arquivo.with_suffix(".tmp"); t.write_text(json.dumps(d[-200:],ensure_ascii=False,indent=2),encoding="utf-8"); t.replace(self.arquivo)
    def iniciar(self,descricao,origem="texto"):
        tid=str(uuid.uuid4()); item={"id":tid,"descricao":str(descricao),"origem":origem,"status":"recebida","criada_em":datetime.now().isoformat(timespec="seconds"),"etapas":[]}
        with self._lock:d=self._carregar();d.append(item);self._salvar(d)
        return tid
    def _atualizar(self,tid,fn):
        with self._lock:
            d=self._carregar(); item=next((x for x in d if x.get("id")==tid),None)
            if item:fn(item);self._salvar(d)
    def registrar_etapa(self,tid,etapa): self._atualizar(tid,lambda x:x["etapas"].append({"data":datetime.now().isoformat(timespec="seconds"),"texto":str(etapa)}))
    def concluir(self,tid,resposta): self._atualizar(tid,lambda x:x.update(status="concluida",resposta=str(resposta),finalizada_em=datetime.now().isoformat(timespec="seconds")))
    def falhar(self,tid,erro): self._atualizar(tid,lambda x:x.update(status="falhou",erro=str(erro),finalizada_em=datetime.now().isoformat(timespec="seconds")))

    def pendentes(self):
        with self._lock:
            return [item for item in self._carregar()
                    if isinstance(item, dict) and item.get("status") in {"recebida", "pendente"}]
