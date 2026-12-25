"""Respostas determinísticas para consultas locais frequentes."""
from datetime import datetime
from core.montagens import normalizar


def consultar(texto, agora=None):
    s=normalizar(texto).strip(" ,")
    s=s.removeprefix("jarvis, ").removeprefix("jarvis ")
    agora=agora or datetime.now()
    if s in ("que horas sao","qual a hora","me diga as horas","hora atual","horas"):
        return f"Agora são {agora:%H} horas e {agora:%M} minutos."
    if s in ("que dia e hoje","qual a data de hoje","qual e a data de hoje","data de hoje","data atual"):
        dias=("segunda-feira","terça-feira","quarta-feira","quinta-feira","sexta-feira","sábado","domingo")
        return f"Hoje é {dias[agora.weekday()]}, {agora:%d/%m/%Y}."
    return None
