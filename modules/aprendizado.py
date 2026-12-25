import json
from pathlib import Path
from datetime import datetime
from .util import normalizar_comando
BASE=Path(__file__).resolve().parents[1]/"dados"
def _ler(nome, padrao):
    try: return json.loads((BASE/nome).read_text(encoding="utf-8"))
    except (OSError,ValueError,TypeError): return padrao
def registrar_descobertas(descobertas):
    BASE.mkdir(parents=True,exist_ok=True)
    atual=_ler("conhecimento_recente.json",[])
    if not isinstance(atual,list): atual=[]
    vistos={str(x.get("link") or x.get("titulo") or "").lower() for x in atual if isinstance(x,dict)}
    for item in descobertas or []:
        if not isinstance(item,dict): continue
        chave=str(item.get("link") or item.get("titulo") or "").lower()
        if not chave or chave in vistos: continue
        atual.append({"titulo":str(item.get("titulo",""))[:300],"fonte":str(item.get("fonte",""))[:120],
            "resumo":str(item.get("resumo",""))[:1200],"link":str(item.get("link",""))[:1000],
            "data":str(item.get("data") or datetime.now().isoformat(timespec="seconds"))})
        vistos.add(chave)
    atual=atual[-60:]
    (BASE/"conhecimento_recente.json").write_text(json.dumps(atual,ensure_ascii=False,indent=2),encoding="utf-8")
    return len(atual)
def responder_aprendizado(comando):
    c=normalizar_comando(comando)
    if not any(x in c for x in ("o que voce aprendeu","o que aprendeu","suas atualizacoes","o que mudou")): return None
    upd=_ler("ultima_atualizacao.json",{})
    itens=_ler("conhecimento_recente.json",[])
    versao=upd.get("versao","não informada") if isinstance(upd,dict) else "não informada"
    linhas=[f"Minha versão registrada é {versao}."]
    if isinstance(upd,dict) and upd.get("resumo"): linhas.append(str(upd["resumo"]))
    if itens:
        linhas.append("Aprendizados recentes: "+"; ".join(str(x.get("titulo","")) for x in itens[-5:] if isinstance(x,dict)))
    else: linhas.append("Ainda não há descobertas recentes registradas.")
    return " ".join(linhas)
