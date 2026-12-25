import ast
import operator
import re

from modules.util import normalizar_comando


def calcular(comando):
    original = str(comando).strip().lower().rstrip("?!= ")
    expressao = re.sub(r"^(?:quanto (?:e|é)|calcule|calcular|qual (?:e|é))\s+", "", original)
    for palavra, sinal in (("multiplicado por", "*"), ("dividido por", "/"),
                            ("vezes", "*"), ("mais", "+"), ("menos", "-")):
        expressao = re.sub(r"\b" + palavra + r"\b", sinal, expressao)
    expressao = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", expressao)
    if len(expressao) > 100 or not re.fullmatch(r"[0-9+\-*/(). ]+", expressao):
        return None
    if "**" in expressao or "//" in expressao or not re.search(r"[+\-*/]", expressao):
        return None
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
    def avaliar(no):
        if isinstance(no, ast.Constant) and type(no.value) in (int, float):
            return no.value
        if isinstance(no, ast.UnaryOp) and isinstance(no.op, (ast.UAdd, ast.USub)):
            return avaliar(no.operand) * (-1 if isinstance(no.op, ast.USub) else 1)
        if isinstance(no, ast.BinOp) and type(no.op) in ops:
            valor = ops[type(no.op)](avaliar(no.left), avaliar(no.right))
            if abs(valor) > 10**15:
                raise ValueError()
            return valor
        raise ValueError()
    try:
        resultado = avaliar(ast.parse(expressao, mode="eval").body)
        return f"O resultado é {resultado}."
    except (SyntaxError, ValueError, ArithmeticError, RecursionError):
        return None
