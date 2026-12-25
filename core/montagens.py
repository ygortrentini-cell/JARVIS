"""Montagens 3D aproximadas e verificações locais de consistência."""
import json
import math
import re
import unicodedata
from urllib.request import Request, urlopen

FORMAS = ("Cubo", "Esfera", "Cilindro", "Cone")
MAX_PARTES = 80


def _carro():
    """Maquete ilustrativa com peças independentes em coordenadas da bancada."""
    partes = []
    def p(nome, forma, pos, scale, rot=None):
        partes.append({"nome":nome,"forma":forma,"pos":pos,"scale":scale,
                       "rot":rot or [0,0,0]})
    p("Chassi","Cubo",[0,-.35,0],[2,.12,.85])
    p("Carroceria dianteira","Cubo",[-1.35,.05,0],[.75,.3,.85])
    p("Carroceria traseira","Cubo",[1.45,.05,0],[.55,.32,.85])
    p("Teto","Cubo",[.2,.95,0],[.85,.09,.78])
    for z in (-.78,.78):
        p("Porta","Cubo",[.15,.3,z],[.95,.42,.06])
        for x in (-1.35,1.35):
            p("Roda","Cilindro",[x,-.48,z*1.3],[.42,.16,.42],[90,0,0])
            p("Cubo da roda","Cilindro",[x,-.48,z*1.52],[.19,.07,.19],[90,0,0])
    p("Motor bloco","Cubo",[-1.35,.25,0],[.5,.3,.5])
    p("Cabeçote","Cubo",[-1.35,.6,0],[.48,.1,.47])
    for z in (-.3,0,.3):
        p("Cilindro do motor","Cilindro",[-1.35,.37,z],[.13,.24,.13])
    p("Transmissão","Cubo",[-.7,-.05,0],[.3,.25,.3])
    p("Eixo de transmissão","Cilindro",[0,-.28,0],[.09,.7,.09],[0,0,90])
    p("Bateria","Cubo",[-1,.25,.59],[.22,.2,.16])
    p("Radiador","Cubo",[-1.95,.18,0],[.08,.32,.65])
    p("Banco","Cubo",[.15,.25,0],[.5,.2,.6])
    p("Volante","Cilindro",[-.55,.55,0],[.21,.05,.21],[0,0,70])
    return validar_montagem({"partes":partes},"Carro conceitual")


def normalizar(texto):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(texto).lower())
                            if not unicodedata.combining(c)).split()).strip(" .!?")


def _vetor(valor, minimo, maximo):
    if not isinstance(valor, list) or len(valor) != 3:
        raise ValueError("Vetor 3D inválido.")
    valores = [float(v) for v in valor]
    if any(not math.isfinite(v) or not minimo <= v <= maximo for v in valores):
        raise ValueError("Medida fora dos limites da bancada.")
    return valores


def validar_montagem(dados, grupo):
    if not isinstance(dados, dict) or not isinstance(dados.get("partes"), list):
        raise ValueError("O modelo não retornou uma lista de componentes.")
    partes = dados["partes"]
    if not 1 <= len(partes) <= MAX_PARTES:
        raise ValueError("A montagem deve conter de 1 a 80 componentes.")
    resultado = []
    for parte in partes:
        if not isinstance(parte, dict) or parte.get("forma") not in FORMAS:
            raise ValueError("Forma de componente inválida.")
        nome = str(parte.get("nome", "")).strip()[:80]
        if not nome:
            raise ValueError("Componente sem nome.")
        resultado.append({"name": nome, "kind": parte["forma"],
                          "pos": _vetor(parte.get("pos"), -30, 30),
                          "rot": _vetor(parte.get("rot", [0, 0, 0]), -3600, 3600),
                          "scale": _vetor(parte.get("scale"), .05, 15),
                          "grupo": grupo})
    return resultado


def gerar_montagem(pedido, modelo, existentes=None):
    if not existentes and re.search(r"\b(carro|automovel|veiculo)\b", normalizar(pedido)):
        return "Carro conceitual", _carro()
    contexto = [{"nome": o["name"], "forma": o["kind"], "pos": o["pos"],
                 "scale": o["scale"], "rot": o["rot"]} for o in (existentes or [])[:MAX_PARTES]]
    instrucao = (
        "Crie uma representação 3D conceitual e editável do pedido. "
        "Responda somente JSON com nome e partes. Cada parte deve ter nome, forma "
        "(Cubo, Esfera, Cilindro ou Cone), pos [x,y,z], rot [graus X,Y,Z] e "
        "scale [x,y,z] como meias dimensões. Use Y para cima. "
        "Monte componentes reconhecíveis, incluindo estrutura e partes internas "
        "relevantes, organizadas espacialmente. Limite a 80 partes. "
        "Use coordenadas próximas da origem. Isto é uma maquete, não um projeto de fabricação."
    )
    if contexto:
        instrucao += " Referência da cena atual " + json.dumps(contexto, ensure_ascii=False)
    corpo = {"model": modelo, "stream": False, "think": False, "format": "json",
             "messages": [{"role": "system", "content": instrucao},
                          {"role": "user", "content": pedido}],
             "options": {"temperature": .2, "num_predict": 6500}}
    req = Request("http://127.0.0.1:11434/api/chat",
                  data=json.dumps(corpo).encode("utf-8"),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=180) as resposta:
        retorno = json.load(resposta)
    dados = json.loads(retorno["message"]["content"])
    nome = str(dados.get("nome") or pedido)[:80]
    return nome, validar_montagem(dados, nome)


def verificar_cena(objetos):
    avisos = []
    for obj in objetos:
        nome = obj.get("name", "Objeto")
        try:
            _vetor(obj["pos"], -30, 30)
            _vetor(obj["rot"], -3600, 3600)
            _vetor(obj["scale"], .05, 15)
        except (KeyError, TypeError, ValueError, OverflowError):
            avisos.append(f"{nome} tem posição, rotação ou escala fora dos limites.")
    return avisos


def verificar_sobreposicoes(objetos):
    """Indica interseções aproximadas de caixas, comuns em montagens."""
    pares = []
    for i, a in enumerate(objetos[:MAX_PARTES]):
        for b in objetos[i+1:MAX_PARTES]:
            try:
                if all(abs(a["pos"][k] - b["pos"][k]) <
                       a["scale"][k] + b["scale"][k] for k in range(3)):
                    pares.append(f"{a['name']} / {b['name']}")
            except (KeyError, TypeError, IndexError):
                continue
    return pares


def localizar(objetos, nome):
    alvo = normalizar(nome)
    alvo = re.sub(r"^(?:o |a |um |uma |do |da )", "", alvo)
    iguais = [i for i, o in enumerate(objetos) if normalizar(o.get("name", "")) == alvo]
    if iguais:
        return iguais
    grupos={normalizar(o.get("grupo","")) for o in objetos
            if alvo and (normalizar(o.get("grupo",""))==alvo
                         or normalizar(o.get("grupo","")).startswith(alvo+" "))}
    if grupos:
        return [i for i,o in enumerate(objetos) if normalizar(o.get("grupo","")) in grupos]
    return [i for i, o in enumerate(objetos) if alvo and alvo in normalizar(o.get("name", ""))]
