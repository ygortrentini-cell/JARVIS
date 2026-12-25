"""Catálogo Poly Haven e leitura de modelos glTF estáticos com componentes."""
import base64
import hashlib
import io
import json
import math
import re
import struct
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

import numpy as np

AGENTE = "JARVIS-Engenharia/1.0 (https://github.com/ygortrentini-cell/JARVIS)"
LIMITE = 60 * 1024 * 1024

TERMOS={"carro":"car","carros":"car","automovel":"car","moto":"motorcycle",
        "motocicleta":"motorcycle","aviao":"airplane","aviao comercial":"airliner",
        "motor":"engine","caminhao":"truck","bicicleta":"bicycle","barco":"boat",
        "cadeira":"chair","mesa":"table","helicoptero":"helicopter","telefone":"phone",
        "computador":"computer","prancha":"board","roda":"wheel"}


def termo_catalogo(texto):
    from core.montagens import normalizar
    import re
    s=normalizar(texto)
    s=re.sub(r"^(?:busque|buscar|procure|procurar|importe|importar|carregue|carregar|"
             r"crie|criar|gere|gerar|adicione|coloque|mostre|quero)\s+"
             r"(?:(?:um|uma|o|a|modelo|modelos|real|reais|3d|de|do|da)\s+)*", "", s)
    for pt in sorted(TERMOS,key=len,reverse=True):
        if s==pt or s.startswith(pt+" "): return TERMOS[pt]
    return s


def traduzir_busca(termo,modelo):
    """Consulta o modelo local para termos fora do vocabulário inicial."""
    corpo={"model":modelo,"stream":False,"think":False,"format":"json",
           "messages":[{"role":"user","content":
               'Traduza o nome deste objeto para uma busca curta em inglês em catálogo 3D. '
               'Retorne JSON com a chave "termo". Objeto: '+termo[:150]}],
           "options":{"temperature":0,"num_predict":80}}
    req=Request("http://127.0.0.1:11434/api/chat",data=json.dumps(corpo).encode(),
                headers={"Content-Type":"application/json"})
    with urlopen(req,timeout=45) as r:
        valor=json.loads(json.load(r)["message"]["content"])["termo"]
    return str(valor).strip()[:100]


def buscar_sketchfab(termo,token):
    from urllib.parse import urlencode
    url="https://api.sketchfab.com/v3/search?"+urlencode(
        {"type":"models","q":termo,"downloadable":"true","count":20})
    req=Request(url,headers={"Authorization":"Bearer "+token,"User-Agent":AGENTE})
    with urlopen(req,timeout=35) as r: dados=json.load(r)
    return [{"uid":m["uid"],"nome":m.get("name","Modelo"),
             "autor":m.get("user",{}).get("displayName",""),
             "licenca":m.get("license",{}).get("label",""),
             "url":m.get("viewerUrl","")}
            for m in dados.get("results",[]) if m.get("uid") and m.get("license")]


def obter_sketchfab(modelo,token,pasta):
    uid=modelo["uid"]
    if not re.fullmatch(r"[a-fA-F0-9]{32}",uid): raise ValueError("Identificador inválido.")
    req=Request(f"https://api.sketchfab.com/v3/models/{uid}/download",
                headers={"Authorization":"Bearer "+token,"User-Agent":AGENTE})
    with urlopen(req,timeout=35) as r: dados=json.load(r)
    url=dados.get("gltf",{}).get("url")
    if not url or urlparse(url).scheme!="https": raise ValueError("glTF indisponível.")
    with urlopen(Request(url,headers={"User-Agent":AGENTE}),timeout=90) as r:
        arquivo=r.read(LIMITE+1)
    if len(arquivo)>LIMITE: raise ValueError("Download maior que 60 MB.")
    raiz=(Path(pasta)/uid).resolve()
    with zipfile.ZipFile(io.BytesIO(arquivo)) as z:
        entradas=z.infolist()
        if sum(i.file_size for i in entradas)>LIMITE: raise ValueError("Arquivo extraído muito grande.")
        for i in entradas:
            destino=(raiz/i.filename).resolve()
            if raiz not in destino.parents and destino!=raiz: raise ValueError("Caminho inválido no arquivo.")
        raiz.mkdir(parents=True,exist_ok=True)
        z.extractall(raiz)
    candidatos=list(raiz.rglob("*.gltf"))
    if not candidatos: raise ValueError("O arquivo não contém glTF.")
    (raiz/"CREDITOS.json").write_text(json.dumps(modelo,ensure_ascii=False,indent=2),encoding="utf-8")
    return candidatos[0]


def _baixar(url, limite=8*1024*1024):
    dominio=urlparse(url).hostname
    if dominio not in ("api.polyhaven.com", "dl.polyhaven.org", "cdn.polyhaven.com"):
        raise ValueError("Origem de arquivo não permitida.")
    with urlopen(Request(url, headers={"User-Agent": AGENTE}), timeout=35) as resposta:
        dados=resposta.read(limite+1)
    if len(dados)>limite:
        raise ValueError("Arquivo excede o limite de tamanho.")
    return dados


def pesquisar(termo):
    dados=json.loads(_baixar("https://api.polyhaven.com/assets?type=models", 32*1024*1024))
    termos=termo.lower().replace("_"," ").split()
    resultados=[]
    for chave,item in dados.items():
        texto=(chave+" "+str(item.get("name",""))+" "+str(item.get("tags",[]))+" "+
               str(item.get("category",""))).lower().replace("_"," ")
        if item.get("type")==2 and all(re.search(r"\b"+re.escape(t)+r"\b",texto) for t in termos):
            resultados.append((chave,item.get("name",chave)))
    return resultados[:60]


def obter(identificador, pasta):
    if not identificador.replace("_","").isalnum():
        raise ValueError("Identificador inválido.")
    info=json.loads(_baixar("https://api.polyhaven.com/files/"+identificador))
    formato=info.get("gltf",{}).get("1k",{}).get("gltf")
    if not formato:
        raise ValueError("Modelo sem glTF 1K disponível.")
    raiz=Path(pasta)/identificador
    raiz.mkdir(parents=True,exist_ok=True)
    arquivos={identificador+".gltf":formato}
    arquivos.update(formato.get("include",{}))
    if sum(int(f.get("size",0)) for f in arquivos.values())>LIMITE:
        raise ValueError("Modelo maior que 60 MB.")
    for nome,meta in arquivos.items():
        destino=(raiz/nome).resolve()
        if raiz.resolve() not in destino.parents:
            raise ValueError("Caminho de dependência inválido.")
        if destino.is_file() and meta.get("md5") and hashlib.md5(destino.read_bytes()).hexdigest()==meta["md5"]:
            continue
        dados=_baixar(meta["url"],LIMITE)
        if meta.get("md5") and hashlib.md5(dados).hexdigest()!=meta["md5"]:
            raise ValueError("Arquivo recebido com verificação inválida.")
        destino.parent.mkdir(parents=True,exist_ok=True)
        destino.write_bytes(dados)
    return raiz/(identificador+".gltf")


def _matriz(no):
    if "matrix" in no:
        return np.array(no["matrix"],dtype=float).reshape(4,4).T
    x,y,z,w=no.get("rotation",[0,0,0,1])
    m=np.eye(4)
    m[:3,:3]=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
              [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
              [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
    m[:3,:3]=m[:3,:3] @ np.diag(no.get("scale",[1,1,1]))
    m[:3,3]=no.get("translation",[0,0,0])
    return m


def _separar(v,faces):
    """Separa ilhas geométricas conectadas, inclusive em costuras de UV."""
    pais=list(range(len(v)))
    def raiz(i):
        while pais[i]!=i:
            pais[i]=pais[pais[i]]
            i=pais[i]
        return i
    def unir(a,b):
        a,b=raiz(a),raiz(b)
        if a!=b: pais[b]=a
    posicoes={}
    for i,p in enumerate(v):
        chave=tuple(np.round(p,6))
        if chave in posicoes: unir(i,posicoes[chave])
        else: posicoes[chave]=i
    for a,b,c in faces:
        unir(int(a),int(b)); unir(int(a),int(c))
    grupos={}
    for i,f in enumerate(faces):
        grupos.setdefault(raiz(int(f[0])),[]).append(i)
    # Muitos fragmentos costumam representar detalhes de uma mesma superfície.
    if len(grupos)>500: return [(v,faces,np.arange(len(faces)))]
    saida=[]
    for indices in grupos.values():
        selecionadas=faces[indices]
        usados,inversos=np.unique(selecionadas,return_inverse=True)
        saida.append((v[usados],inversos.reshape(-1,3),np.asarray(indices)))
    return saida


def importar_gltf(caminho):
    p=Path(caminho)
    if p.suffix.lower() not in (".gltf",".glb") or p.stat().st_size>LIMITE:
        raise ValueError("Selecione um arquivo glTF válido.")
    binario=None
    if p.suffix.lower()==".glb":
        bruto=p.read_bytes()
        if len(bruto)<20: raise ValueError("GLB incompleto.")
        magic,versao,total=struct.unpack_from("<4sII",bruto)
        if magic!=b"glTF" or versao!=2 or total!=len(bruto):
            raise ValueError("Cabeçalho GLB inválido.")
        offset=12; doc=None
        while offset+8<=total:
            tamanho,tipo=struct.unpack_from("<II",bruto,offset); offset+=8
            if offset+tamanho>total: raise ValueError("Bloco GLB inválido.")
            bloco=bruto[offset:offset+tamanho]; offset+=tamanho
            if tipo==0x4E4F534A: doc=json.loads(bloco.decode("utf-8").rstrip(" \0"))
            elif tipo==0x004E4942: binario=bloco
        if doc is None: raise ValueError("GLB sem JSON.")
    else:
        doc=json.loads(p.read_text(encoding="utf-8"))
    buffers=[]
    for b in doc.get("buffers",[]):
        uri=b.get("uri","")
        if not uri and binario is not None:
            dados=binario
        elif uri.startswith("data:"):
            dados=base64.b64decode(uri.split(",",1)[1])
        else:
            f=(p.parent/unquote(uri)).resolve()
            if p.parent.resolve() not in f.parents or f.stat().st_size>LIMITE:
                raise ValueError("Buffer inválido.")
            dados=f.read_bytes()
        if len(dados)>LIMITE: raise ValueError("Buffer muito grande.")
        buffers.append(dados)
    tipos={5120:"i1",5121:"u1",5122:"<i2",5123:"<u2",5125:"<u4",5126:"<f4"}
    tamanhos={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}
    def accessor(i):
        a=doc["accessors"][i]
        if "sparse" in a or "bufferView" not in a: raise ValueError("Accessor não suportado.")
        v=doc["bufferViews"][a["bufferView"]]
        dtype=np.dtype(tipos[a["componentType"]]); n=tamanhos[a["type"]]; count=a["count"]
        if count>2000000: raise ValueError("Modelo muito grande.")
        stride=v.get("byteStride",dtype.itemsize*n)
        offset=v.get("byteOffset",0)+a.get("byteOffset",0)
        return np.ndarray((count,n),dtype=dtype,buffer=buffers[v["buffer"]],
                          offset=offset,strides=(stride,dtype.itemsize))
    partes=[]
    def visitar(i,pai,visitados):
        if i in visitados: raise ValueError("Hierarquia circular.")
        no=doc["nodes"][i]; matriz=pai @ _matriz(no)
        if "mesh" in no:
            mesh=doc["meshes"][no["mesh"]]
            for j,pr in enumerate(mesh["primitives"]):
                if pr.get("mode",4)!=4 or "POSITION" not in pr["attributes"]: continue
                v=accessor(pr["attributes"]["POSITION"]).astype(float)
                v=v @ matriz[:3,:3].T + matriz[:3,3]
                ix=accessor(pr["indices"]).reshape(-1) if "indices" in pr else np.arange(len(v))
                if len(ix)%3 or len(ix)//3>200000 or len(ix)==0 or int(ix.max())>=len(v):
                    raise ValueError("Triângulos inválidos ou modelo grande demais.")
                faces=ix.reshape(-1,3)
                mat=doc.get("materials",[])[pr["material"]] if "material" in pr else {}
                pbr=mat.get("pbrMetallicRoughness",{})
                cor=pbr.get("baseColorFactor",[.65,.72,.8,1])
                cores=None
                textura=pbr.get("baseColorTexture")
                if textura and "TEXCOORD_0" in pr["attributes"]:
                    try:
                        from PySide6.QtGui import QImage
                        imagem=doc["images"][doc["textures"][textura["index"]]["source"]]
                        if "bufferView" in imagem:
                            vista=doc["bufferViews"][imagem["bufferView"]]
                            inicio=vista.get("byteOffset",0)
                            img=QImage.fromData(buffers[vista["buffer"]][inicio:inicio+vista["byteLength"]])
                        else:
                            arquivo=(p.parent/unquote(imagem["uri"])).resolve()
                            if p.parent.resolve() not in arquivo.parents or arquivo.stat().st_size>20*1024*1024:
                                raise ValueError("Textura inválida.")
                            img=QImage(str(arquivo))
                        if not img.isNull():
                            img=img.scaled(512,512)
                            uv=accessor(pr["attributes"]["TEXCOORD_0"])
                            centros=uv[faces].mean(axis=1)
                            cores=[]
                            for u,w in centros:
                                pixel=img.pixelColor(int((float(u)%1)*img.width())%img.width(),
                                                     int((float(w)%1)*img.height())%img.height())
                                cores.append([pixel.red(),pixel.green(),pixel.blue()])
                    except (OSError,ValueError,KeyError,IndexError,TypeError):
                        pass
                partes.append((no.get("name",mesh.get("name",f"Peça {i}"))+f" {j+1}",v,faces,cor,cores))
        for filho in no.get("children",[]): visitar(filho,matriz,visitados|{i})
    cenas=doc.get("scenes",[])
    if cenas: raizes=cenas[doc.get("scene",0)].get("nodes",[])
    else:
        filhos={f for n in doc["nodes"] for f in n.get("children",[])}
        raizes=[i for i in range(len(doc["nodes"])) if i not in filhos]
    for i in raizes: visitar(i,np.eye(4),set())
    if not partes or sum(len(t[2]) for t in partes)>200000:
        raise ValueError("Modelo vazio ou acima de 200 mil triângulos.")
    todos=np.concatenate([t[1] for t in partes])
    if not np.isfinite(todos).all(): raise ValueError("Coordenadas inválidas.")
    minimo,maximo=todos.min(axis=0),todos.max(axis=0)
    centro=(minimo+maximo)/2; escala=max(float((maximo-minimo).max())/2,1e-9)
    grupo=p.stem
    objetos=[]
    for nome,v,f,cor,cores in partes:
        ilhas=_separar(v,f)
        for j,(vi,fi,indices) in enumerate(ilhas):
            normalizados=(vi-centro)/escala
            piv=(normalizados.min(axis=0)+normalizados.max(axis=0))/2
            objetos.append({"name":nome+(f" · {j+1}" if len(ilhas)>1 else ""),
                 "kind":"Malha","grupo":grupo,
                 "vertices":(normalizados-piv).tolist(),"faces":fi.tolist(),
                 "cor":[max(0,min(255,int(c*255))) for c in cor[:3]],
                 "cores_faces":[cores[int(k)] for k in indices] if cores else None,
                 "arestas":[],"dimensoes":(maximo-minimo).tolist(),
                 "pos":piv.tolist(),"rot":[0,0,0],"scale":[1,1,1]})
    return objetos


def avaliar_alteracao(objetos,indice,novas_pos=None,novas_escalas=None,remover=False):
    """Triagem geométrica aproximada de uma alteração proposta."""
    if not 0<=indice<len(objetos): return "Selecione um componente."
    obj=objetos[indice]
    nome=obj.get("name","Componente")
    if remover:
        return (f"Remover {nome} pode interromper a montagem. A função e as conexões "
                "não estão definidas neste modelo. Funcionamento indeterminado.")
    pos=novas_pos or obj["pos"]; escala=novas_escalas or obj["scale"]
    if any(not math.isfinite(float(x)) or abs(float(x))>30 for x in pos) or any(
        not math.isfinite(float(x)) or not .05<=float(x)<=15 for x in escala):
        return f"A alteração de {nome} excede os limites da bancada."
    proximos=[]
    for i,outro in enumerate(objetos):
        if i==indice: continue
        if all(abs(pos[k]-outro["pos"][k])<escala[k]+outro["scale"][k] for k in range(3)):
            proximos.append(outro.get("name","Peça"))
    detalhe=("Possível interferência com "+", ".join(proximos[:4])+". " if proximos
             else "Nenhuma interseção de caixas detectada. ")
    return (f"Prévia de {nome}. "+detalhe+
            "Funcionamento indeterminado sem juntas, materiais, cargas e simulação física.")
