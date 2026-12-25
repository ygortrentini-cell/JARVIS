from datetime import datetime
from pathlib import Path

PASTA_PROJETO = Path(__file__).resolve().parents[1]
PASTA_LOGS = PASTA_PROJETO / "logs"
ARQUIVO_LOG = PASTA_LOGS / "jarvis.log"

def log(texto):
    PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    agora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    with ARQUIVO_LOG.open("a", encoding="utf-8") as arquivo:
        arquivo.write(f"[{agora}] {texto}\n")

def separador():
    PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    with ARQUIVO_LOG.open("a", encoding="utf-8") as arquivo:
        arquivo.write("\n" + "=" * 70 + "\n\n")
