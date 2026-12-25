__lazy_modules__ = {
    "core.memoria",
}

from core.memoria import salvar_memoria


def verificar(comando):

    comando = comando.lower().strip()

    # ===========================
    # TIME
    # ===========================

    if "meu time é" in comando:

        time = comando.split("meu time é")[-1].strip()

        salvar_memoria("time", time)

        return f"Entendido. Vou lembrar que seu time é {time}."

    # ===========================
    # CACHORRO
    # ===========================

    if "meu cachorro chama" in comando:

        nome = comando.split("meu cachorro chama")[-1].strip()

        salvar_memoria("cachorro", nome)

        return f"Perfeito. Vou lembrar que seu cachorro se chama {nome}."

    return None
