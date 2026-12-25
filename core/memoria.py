"""Memória de conversa e fatos persistentes do JARVIS."""
import json
from pathlib import Path
try:
    from config import MAX_HISTORICO
except ImportError:
    MAX_HISTORICO=30
RAIZ=Path(__file__).resolve().parents[1]; PASTA_DADOS=RAIZ/"dados"; ARQUIVO=PASTA_DADOS/"memoria.json"
memoria_conversa=[]
def adicionar(role,mensagem):
    memoria_conversa.append({"role":str(role),"content":str(mensagem)})
    limite=max(1,int(MAX_HISTORICO))
    if len(memoria_conversa)>limite: del memoria_conversa[:-limite]
def obter(): return list(memoria_conversa)
def carregar_memoria():
    try: dados=json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except (OSError,ValueError,TypeError): dados={}
    return dados if isinstance(dados,dict) else {}
def salvar_memoria(chave,valor):
    dados=carregar_memoria(); dados[str(chave)]=valor; PASTA_DADOS.mkdir(parents=True,exist_ok=True)
    tmp=ARQUIVO.with_suffix(".json.tmp"); tmp.write_text(json.dumps(dados,ensure_ascii=False,indent=2),encoding="utf-8"); tmp.replace(ARQUIVO)
