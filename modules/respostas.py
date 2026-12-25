import random
from .util import normalizar_comando
RESPOSTAS={
 "oi":["Olá. Como posso ajudar?","À disposição. O que precisa?"],
 "ola":["Olá. Como posso ajudar?","À disposição."],
 "bom dia":["Bom dia. Sistemas prontos."],
 "boa tarde":["Boa tarde. Como posso ajudar?"],
 "boa noite":["Boa noite. Estou à disposição."],
 "obrigado":["Disponha.","Sempre que precisar."],
 "obrigada":["Disponha.","Sempre que precisar."],
 "quem e voce":["Sou o JARVIS, seu assistente virtual."],
 "o que voce pode fazer":["Posso auxiliar com informações, programas, arquivos, cálculos e ferramentas do computador."]
}
def resposta_rapida(comando):
    c=normalizar_comando(comando)
    if c in ("que dia e hoje","qual a data de hoje","data de hoje"):
        from datetime import datetime
        return "Hoje é "+datetime.now().strftime("%d/%m/%Y")+"."
    for chave,opcoes in RESPOSTAS.items():
        if c==chave or c.startswith(chave+" "): return random.choice(opcoes)
    return None
