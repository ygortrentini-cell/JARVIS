from datetime import datetime
def obter_briefing():
    hora=datetime.now().hour
    saudacao="Bom dia" if hora<12 else ("Boa tarde" if hora<18 else "Boa noite")
    partes=[f"{saudacao}. JARVIS operacional."]
    try:
        from .sistema import obter_resumo_sistema
        partes.append(obter_resumo_sistema())
    except Exception: pass
    try:
        from .noticias import carregar_manchetes, formatar_manchetes
        noticias=carregar_manchetes()
        formatadas=formatar_manchetes(noticias, limite=3)
        if formatadas: partes.append("Principais notícias: "+formatadas)
    except Exception: pass
    return " ".join(partes)
