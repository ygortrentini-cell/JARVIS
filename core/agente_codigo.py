"""Ferramentas de leitura/edição limitadas à pasta do projeto JARVIS."""
from pathlib import Path
import os
RAIZ_PROJETO=Path(__file__).resolve().parents[1]
IGNORAR={".git","venv",".venv","env","__pycache__","node_modules","logs","dados",".idea","backups",".codex",".agents",".aws"}
EXTENSOES={".py",".md",".txt",".json",".toml",".yaml",".yml",".ini",".cfg",".html",".css",".js",".ts",".bat",".ps1",".xml",".csv",".sql",".sh"}
def _caminho_projeto(caminho):
    p=(RAIZ_PROJETO/str(caminho)).resolve()
    try:p.relative_to(RAIZ_PROJETO.resolve())
    except ValueError:raise ValueError("Caminho fora da pasta do projeto.")
    if any(x in IGNORAR for x in p.relative_to(RAIZ_PROJETO).parts):raise ValueError("Acesso a pasta protegida recusado.")
    if p.is_symlink():raise ValueError("Links simbólicos não são permitidos.")
    if p.name.lower().startswith(".env") or any(k in p.name.lower() for k in ("secret","credential","password","token")):raise ValueError("Arquivo protegido.")
    return p
def listar_arquivos(caminho="."):
    try:p=_caminho_projeto(caminho); itens=[str(x.relative_to(RAIZ_PROJETO)) for x in p.rglob("*") if x.is_file() and not x.is_symlink() and x.suffix.lower() in EXTENSOES and not any(y in IGNORAR for y in x.relative_to(RAIZ_PROJETO).parts)]
    except Exception as e:return f"Não foi possível listar: {e}"
    return "\n".join(itens[:500]) or "Nenhum arquivo de texto encontrado."
def buscar_texto(termo,caminho="."):
    try:p=_caminho_projeto(caminho)
    except Exception as e:return str(e)
    achados=[]
    arquivos=[p] if p.is_file() else p.rglob("*")
    for f in arquivos:
        if not f.is_file() or f.is_symlink() or f.suffix.lower() not in EXTENSOES or any(y in IGNORAR for y in f.relative_to(RAIZ_PROJETO).parts):continue
        try:
            for n,l in enumerate(f.read_text(encoding="utf-8").splitlines(),1):
                if str(termo).casefold() in l.casefold():achados.append(f"{f.relative_to(RAIZ_PROJETO)}:{n}: {l[:300]}")
        except (OSError,UnicodeError):pass
        if len(achados)>=100:break
    return "\n".join(achados) or "Nenhuma ocorrência encontrada."
def ler_arquivo(caminho):
    try:
        p = _caminho_projeto(caminho)
        if not p.is_file() or p.suffix.lower() not in EXTENSOES:
            return "Arquivo inválido ou não permitido."
        texto = p.read_text(encoding="utf-8")
        return texto if len(texto) <= 30000 else "Arquivo grande demais para edição integral por esta ferramenta."
    except Exception as e:return f"Não foi possível ler: {e}"
def gravar_arquivo(caminho, conteudo, confirmacao, motivo=""):
    import ast
    import json
    import uuid
    from datetime import datetime
    try:
        p = _caminho_projeto(caminho)
        if p.suffix.lower() not in EXTENSOES or p.is_dir():
            return "Tipo de arquivo não permitido."
        conteudo = str(conteudo)
        if p.suffix.lower() == ".py":
            ast.parse(conteudo, filename=str(p))
    except (ValueError, SyntaxError, OSError) as erro:
        return f"Alteração recusada na validação: {erro}"
    if not confirmacao or not confirmacao.pedir(
        "Gravar arquivo", motivo or f"Gravar {p.name}",
        str(p) + ("\nA alteração Python será testada e revertida se os testes falharem." if p.suffix.lower() == ".py" else "")
    ):
        return "Gravação cancelada."
    try:
        historico = RAIZ_PROJETO / "backups" / "alteracoes" / uuid.uuid4().hex
        historico.mkdir(parents=True)
        relativo = p.relative_to(RAIZ_PROJETO)
        existia = p.exists()
        if existia:
            (historico / "anterior").write_bytes(p.read_bytes())
        (historico / "registro.json").write_text(json.dumps({
            "arquivo": str(relativo), "existia": existia, "motivo": str(motivo),
            "data": datetime.now().isoformat(timespec="seconds"),
            "validacao": "sintaxe Python" if p.suffix.lower() == ".py" else "tipo de arquivo"
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(conteudo, encoding="utf-8")
        tmp.replace(p)
        if p.suffix.lower() == ".py":
            import subprocess
            import sys
            try:
                teste = subprocess.run(
                    [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
                    cwd=RAIZ_PROJETO, capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=120,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                )
                codigo, saida = teste.returncode, teste.stdout + teste.stderr
            except (OSError, subprocess.TimeoutExpired) as erro:
                codigo, saida = -1, str(erro)
            registro = historico / "teste.json"
            registro.write_text(json.dumps({"codigo": codigo, "saida": saida[-5000:]},
                                           ensure_ascii=False, indent=2), encoding="utf-8")
            if codigo != 0:
                if existia:
                    p.write_bytes((historico / "anterior").read_bytes())
                else:
                    p.unlink()
                return f"Testes falharam. Alteração revertida. Registro: {historico.name}"
        return f"Alteração gravada em {relativo}. Cópia de reversão: {historico.name}"
    except OSError as erro:
        return f"Falha ao gravar: {erro}"


def reverter_alteracao(identificador, confirmacao):
    import json
    import re
    if not re.fullmatch(r"[0-9a-f]{32}", str(identificador)):
        return "Identificador de reversão inválido."
    pasta = RAIZ_PROJETO / "backups" / "alteracoes" / identificador
    try:
        registro = json.loads((pasta / "registro.json").read_text(encoding="utf-8"))
        alvo = _caminho_projeto(registro["arquivo"])
        if not confirmacao or not confirmacao.pedir("Reverter alteração", "Restaurar a versão anterior?", str(alvo)):
            return "Reversão cancelada."
        if registro["existia"]:
            alvo.write_bytes((pasta / "anterior").read_bytes())
        elif alvo.is_file():
            alvo.unlink()
        return "Alteração revertida."
    except (OSError, ValueError, KeyError) as erro:
        return f"Não foi possível reverter: {erro}"


def testar_alteracoes(confirmacao):
    import json
    import subprocess
    import sys
    from datetime import datetime
    if not confirmacao or not confirmacao.pedir(
        "Testar projeto", "Executar os testes locais do JARVIS?",
        "Os testes executam código da pasta tests e podem levar algum tempo."
    ):
        return "Testes cancelados."
    try:
        resultado = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
            cwd=RAIZ_PROJETO, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=120, creationflags=getattr(__import__("subprocess"), "CREATE_NO_WINDOW", 0)
        )
        pasta = RAIZ_PROJETO / "backups" / "alteracoes"
        pasta.mkdir(parents=True, exist_ok=True)
        saida = (resultado.stdout + "\n" + resultado.stderr)[-5000:]
        (pasta / "ultimo_teste.json").write_text(json.dumps({
            "data": datetime.now().isoformat(timespec="seconds"),
            "codigo": resultado.returncode, "saida": saida
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return ("Testes passaram. " if resultado.returncode == 0 else "Testes falharam. ") + saida
    except (OSError, subprocess.TimeoutExpired) as erro:
        return f"Não foi possível concluir os testes: {erro}"
def substituir_trecho(caminho,trecho_antigo,trecho_novo,confirmacao,motivo=""):
    atual=ler_arquivo(caminho)
    if atual.startswith(("Não foi possível", "Arquivo inválido", "Arquivo grande demais")):return atual
    if not trecho_antigo or atual.count(trecho_antigo)!=1:return "O trecho antigo precisa existir exatamente uma vez; nenhuma alteração foi feita."
    return gravar_arquivo(caminho,atual.replace(trecho_antigo,trecho_novo,1),confirmacao,motivo)
def executar_comando(comando,confirmacao,motivo=""):
    return "Execução de comandos do projeto não foi habilitada nesta reconstrução; use uma etapa explícita e revisada."
