"""Importação local de malhas OBJ e STL, com limites de tamanho."""
import struct
from pathlib import Path


def importar(caminho):
    p = Path(caminho)
    if not p.is_file() or p.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("Arquivo ausente ou maior que 20 MB.")
    vertices, arestas = [], set()
    if p.suffix.lower() == ".obj":
        for linha in p.read_text(encoding="utf-8", errors="replace").splitlines():
            partes = linha.split()
            if not partes:
                continue
            if partes[0] == "v" and len(partes) >= 4:
                vertices.append(tuple(map(float, partes[1:4])))
            elif partes[0] == "f" and len(partes) >= 4:
                face = []
                for item in partes[1:]:
                    n = int(item.split("/")[0])
                    face.append(n - 1 if n > 0 else len(vertices) + n)
                if len(face) > 10000 or any(i < 0 or i >= len(vertices) for i in face):
                    raise ValueError("Índice OBJ inválido.")
                arestas.update(tuple(sorted((a, b))) for a, b in zip(face, face[1:] + face[:1]) if a != b)
            if len(vertices) > 30000 or len(arestas) > 60000:
                raise ValueError("Malha grande demais para a bancada.")
    elif p.suffix.lower() == ".stl":
        dados = p.read_bytes()
        binario = len(dados) >= 84 and 84 + struct.unpack_from("<I", dados, 80)[0] * 50 == len(dados)
        if binario:
            quantidade = struct.unpack_from("<I", dados, 80)[0]
            if quantidade > 20000:
                raise ValueError("STL grande demais.")
            triangulos = [struct.unpack_from("<9f", dados, 84 + i * 50 + 12) for i in range(quantidade)]
        else:
            import re
            pontos = re.findall(rb"vertex\s+([^\s]+)\s+([^\s]+)\s+([^\s]+)", dados, re.I)
            if len(pontos) % 3 or len(pontos) > 60000:
                raise ValueError("STL inválido ou grande demais.")
            triangulos = [tuple(float(v) for ponto in pontos[i:i+3] for v in ponto)
                          for i in range(0, len(pontos), 3)]
        indice = {}
        for tri in triangulos:
            face = []
            for i in (0, 3, 6):
                ponto = tuple(tri[i:i+3])
                if ponto not in indice:
                    indice[ponto] = len(vertices)
                    vertices.append(ponto)
                face.append(indice[ponto])
            arestas.update(tuple(sorted((a,b))) for a,b in zip(face, face[1:]+face[:1]) if a != b)
    else:
        raise ValueError("Formato suportado OBJ ou STL.")
    import math
    if not vertices or not arestas or any(not math.isfinite(c) for v in vertices for c in v):
        raise ValueError("Malha vazia ou inválida.")
    limites = [(min(v[i] for v in vertices), max(v[i] for v in vertices)) for i in range(3)]
    centro = [(a+b)/2 for a,b in limites]
    escala = max(b-a for a,b in limites) / 2 or 1
    normalizados = [[(v[i]-centro[i])/escala for i in range(3)] for v in vertices]
    return {"name": p.stem, "kind": "Malha", "vertices": normalizados,
            "arestas": [list(a) for a in sorted(arestas)],
            "dimensoes": [b-a for a,b in limites], "pos": [0,0,0],
            "rot": [0,0,0], "scale": [1,1,1]}
