"""Verificações periódicas de pendências locais, com aviso único por item."""
from core.memoria_inteligente import MemoriaInteligente


class Iniciativa:
    def __init__(self, memoria=None):
        self.memoria = memoria or MemoriaInteligente()
        self.avisados = set()

    def avaliar(self, pendentes):
        avisos = []
        atuais = {str(p.get("id")) for p in pendentes if p.get("id")}
        self.avisados.intersection_update(atuais)
        for tarefa in pendentes:
            ident = str(tarefa.get("id", ""))
            if ident and ident not in self.avisados:
                self.avisados.add(ident)
                avisos.append("Há uma tarefa pendente registrada: " + str(tarefa.get("descricao", ""))[:120])
        return avisos[:2]
