import socket, os, shutil
from pathlib import Path
from modules.util import normalizar_comando
try:
    import psutil
except ImportError:
    psutil = None

def _numero_pt(valor, casas=1):
    return f"{valor:.{casas}f}".replace(".", ",")

def obter_resumo_sistema():
    if psutil is None: return "A telemetria do computador não está disponível."
    try:
        cpu=psutil.cpu_percent(interval=0.2); mem=psutil.virtual_memory()
        disco_raiz=Path.home().anchor or os.path.abspath(os.sep)
        disco=psutil.disk_usage(disco_raiz)
        texto=(f"CPU em {_numero_pt(cpu,0)}%; RAM em {_numero_pt(mem.used/1024**3)} de "
               f"{_numero_pt(mem.total/1024**3)} GB; armazenamento com "
               f"{_numero_pt(disco.free/1024**3)} GB livres de {_numero_pt(disco.total/1024**3)} GB.")
        bateria=psutil.sensors_battery()
        if bateria: texto += f" Bateria em {bateria.percent}%"+(" e carregando." if bateria.power_plugged else ".")
        return texto
    except Exception: return "Não consegui consultar a telemetria do computador agora."

def executar_sistema(comando):
    comando=normalizar_comando(comando); palavras=set(comando.split())
    consulta=bool(palavras & {"sistema","sistemas"}) and bool(palavras & {"verificar","verifique","consultar","consulte","status","estado","checar","cheque","mostrar","mostra","mostre","exibir","ver","veja","diga"})
    if consulta: return "Estado do computador: "+obter_resumo_sistema()
    if psutil is None and palavras & {"cpu","processador","ram","memoria","bateria","disco","sistema"}:
        return "O monitoramento não está disponível. Instale psutil no ambiente do projeto."
    if palavras & {"cpu","processador"}: return f"O processador está utilizando {psutil.cpu_percent(interval=0.2)} por cento."
    if palavras & {"ram","memoria"}:
        m=psutil.virtual_memory(); return f"Você está utilizando {m.used/1024**3:.1f} GB de {m.total/1024**3:.1f} GB de RAM."
    if "bateria" in palavras:
        b=psutil.sensors_battery()
        return "Este computador não possui bateria." if b is None else f"A bateria está em {b.percent}%"+(" e carregando." if b.power_plugged else ".")
    if "disco" in palavras:
        d=shutil.disk_usage(Path.home().anchor or os.path.abspath(os.sep))
        return f"Você possui {d.free/1024**3:.1f} GB livres de {d.total/1024**3:.1f} GB."
    if "ip" in palavras:
        try: return f"Seu IP local é {socket.gethostbyname(socket.gethostname())}."
        except OSError: return "Não consegui consultar o IP local."
    if "nome do computador" in comando: return f"O nome deste computador é {socket.gethostname()}."
    if "meu usuario" in comando: return f"O usuário atual é {os.environ.get('USERNAME') or os.environ.get('USER','desconhecido')}."
    return None
