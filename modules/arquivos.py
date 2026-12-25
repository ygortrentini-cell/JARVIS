import os, re, sys
from pathlib import Path
def _pastas():
    home=Path.home()
    return {"desktop":home/"Desktop","area de trabalho":home/"Desktop",
            "documentos":home/"Documents","downloads":home/"Downloads"}
def executar_arquivo(comando, confirmacao=None):
    c=str(comando or "").strip()
    n=c.lower()
    pastas=_pastas()
    for nome,pasta in pastas.items():
        if ("abrir" in n or "mostrar" in n) and nome in n:
            if not pasta.exists(): return f"A pasta {nome} não foi encontrada."
            if sys.platform=="win32": os.startfile(str(pasta))
            else:
                import subprocess; subprocess.Popen(["xdg-open",str(pasta)])
            return f"Abrindo {nome}."
    m=re.search(r"(?:crie|criar|faça|fazer)\s+(?:uma\s+)?(pasta|arquivo)\s+(?:chamada|com nome|de nome)\s+(.+)",c,re.I)
    if m:
        tipo,nome=m.group(1),m.group(2).strip().strip('"\'')
        if not nome or len(nome)>100 or nome in (".","..") or any(x in nome for x in ("/","\\",":")):
            return "O nome informado não é válido."
        destino=Path.home()/"Documents"/("JARVIS" if tipo=="arquivo" else "JARVIS")
        destino.mkdir(parents=True,exist_ok=True)
        alvo=destino/(nome if tipo=="pasta" else (nome if Path(nome).suffix else nome+".txt"))
        if confirmacao is None or not confirmacao.pedir("Criar item",f"Criar {tipo} {alvo.name} em Documentos/JARVIS?","Confirme apenas se reconhece essa ação."):
            return "Criação cancelada."
        try:
            if tipo=="pasta": alvo.mkdir(exist_ok=False)
            else: alvo.open("x",encoding="utf-8").close()
            return f"{tipo.capitalize()} criado em Documentos/JARVIS."
        except FileExistsError: return "Já existe um item com esse nome."
        except OSError: return "Não consegui criar o item."
    return None
