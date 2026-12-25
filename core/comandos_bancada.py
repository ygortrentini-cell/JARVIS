"""Interpretação local de comandos para a bancada holográfica."""
import re
from core.montagens import normalizar, localizar


def interpretar(texto):
    s=normalizar(texto)
    s=re.sub(r"^(?:jarvis|j a r v i s)[, ]+", "", s)
    s=re.sub(r"^(?:por favor )", "", s)
    if s in ("abra o modelo","abra a montagem","explodir modelo","vista explodida",
             "separe as pecas","separe as partes","desmonte o modelo"):
        return "explodir",""
    if s in ("volte ao original","restaure a montagem","montagem original","recomponha o modelo"):
        return "montar",""
    if s in ("coloque em funcionamento","inicie a simulacao","iniciar simulacao","ligue a simulacao"):
        return "iniciar",""
    if s in ("pare a simulacao","parar simulacao","desligue a simulacao"):
        return "parar",""
    if s in ("isso vai funcionar","vai funcionar","verifique a alteracao","analise a alteracao",
             "verifique a cena","analise a cena","verificar cena"):
        return "avaliar",""
    if s in ("desfazer","desfaca","voltar uma alteracao"):
        return "desfazer",""
    m=re.match(r"^(?:selecione|selecionar|isole|isolar|remova|remover|retire|oculte|ocultar)\s+(.+)$",s)
    if m:
        verbo=s.split()[0]
        return ("selecionar" if verbo.startswith("selecion") else
                "isolar" if verbo.startswith("isol") else
                "ocultar" if verbo.startswith("ocult") else "remover"),m.group(1)
    if s in ("mostrar tudo","mostre tudo","reexiba tudo"):
        return "mostrar_tudo",""
    m=re.match(r"^(?:aumente|diminua|escale)\s+(.+?)(?:\s+(\d+(?:\.\d+)?)\s*(?:x|vezes)?)?$",s)
    if m:
        fator=float(m.group(2)) if m.group(2) else (0.9 if s.startswith("diminua") else 1.1)
        return "escalar",(m.group(1),fator)
    return None


def resolver(objetos,nome,selecionado=-1):
    nome=re.sub(r"^(?:essa|esta|essa peca|esta peca|a peca|o componente|a|o)\s+","",normalizar(nome))
    if nome in ("peca","componente","selecionado","selecionada","isso","esta","essa"):
        return [selecionado] if 0<=selecionado<len(objetos) else []
    return localizar(objetos,nome)
