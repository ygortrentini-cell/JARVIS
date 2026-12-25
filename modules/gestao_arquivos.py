"""Operações confirmadas em pastas pessoais, sem sobrescrever arquivos."""
import shutil
from pathlib import Path


def _permitido(caminho):
    original = Path(caminho).expanduser()
    if not original.is_absolute() or original.is_symlink():
        raise ValueError("Informe um caminho absoluto sem links simbólicos.")
    alvo = original.resolve()
    raizes = [Path.home() / nome for nome in ("Desktop", "Documents", "Downloads")]
    if not any(alvo.is_relative_to(p.resolve()) and alvo != p.resolve() for p in raizes):
        raise ValueError("Use um arquivo em Área de Trabalho, Documentos ou Downloads.")
    return alvo


def transferir_arquivo(origem, destino, acao, confirmacao):
    if acao not in {"copiar", "mover"}:
        return "Operação não reconhecida."
    try:
        origem, destino = _permitido(origem), _permitido(destino)
        if not origem.is_file() or destino.exists() or not destino.parent.is_dir():
            return "Origem inválida, destino existente ou pasta de destino ausente."
        if not confirmacao or not confirmacao.pedir(
            "Gerenciar arquivo", f"Autorizar {acao} este arquivo?", f"{origem}\nDestino: {destino}"
        ):
            return "Operação cancelada."
        # O modo exclusivo evita sobrescrever um arquivo criado durante a confirmação.
        with origem.open("rb") as entrada, destino.open("xb") as saida:
            shutil.copyfileobj(entrada, saida)
        if acao == "mover":
            origem.unlink()
        return "Arquivo copiado." if acao == "copiar" else "Arquivo movido."
    except (OSError, ValueError) as erro:
        return f"Não consegui concluir a operação: {erro}. Confira origem e destino."
