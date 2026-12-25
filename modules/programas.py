from .procurar_programa import procurar
import os, subprocess, webbrowser, shutil, sys

PASTA_LOCAL = os.environ.get("LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local"))
PASTA_ROAMING = os.environ.get("APPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Roaming"))

PROGRAMAS = {
    "brave": r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "firefox": r"C:\Program Files\Mozilla Firefox\firefox.exe",
    "whatsapp": "explorer.exe shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
    "discord": os.path.join(PASTA_LOCAL, "Discord", "Update.exe"),
    "telegram": os.path.join(PASTA_ROAMING, "Telegram Desktop", "Telegram.exe"),
    "vs code": os.path.join(PASTA_LOCAL, "Programs", "Microsoft VS Code", "Code.exe"),
    "python": "python", "cmd": "cmd.exe", "terminal": "wt.exe",
    "powershell": "powershell.exe", "steam": r"C:\Program Files (x86)\Steam\Steam.exe",
    "minecraft": r"C:\XboxGames\Minecraft Launcher\Content\Minecraft.exe",
    "epic games": r"C:\Program Files (x86)\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe",
    "calculadora": "calc.exe", "bloco de notas": "notepad.exe", "paint": "mspaint.exe",
    "explorador": "explorer.exe", "gerenciador de tarefas": "taskmgr.exe",
    "painel de controle": "control.exe", "configuracoes": "ms-settings:",
    "word": "winword.exe", "excel": "excel.exe", "powerpoint": "powerpnt.exe",
    "spotify": "spotify", "vlc": "vlc", "obs": "obs64.exe", "ollama": "ollama",
}
SITES = {
    "google":"https://google.com", "youtube":"https://youtube.com",
    "chatgpt":"https://chatgpt.com", "github":"https://github.com",
    "gmail":"https://mail.google.com", "instagram":"https://instagram.com",
    "netflix":"https://netflix.com", "twitch":"https://twitch.tv",
    "wikipedia":"https://wikipedia.org", "google maps":"https://maps.google.com",
    "google drive":"https://drive.google.com", "canva":"https://canva.com",
}
PROCESSOS = {
    "brave":("brave",), "chrome":("chrome",), "edge":("msedge",),
    "firefox":("firefox",), "calculadora":("Calculator","CalculatorApp"),
    "bloco de notas":("notepad",), "paint":("mspaint",), "spotify":("Spotify",),
    "discord":("Discord",), "telegram":("Telegram",), "steam":("steam",),
    "vlc":("vlc",), "obs":("obs64","obs32"), "gerenciador de tarefas":("Taskmgr",),
}

def _localizar_navegador(nome):
    exe = {"brave":"brave.exe","chrome":"chrome.exe","edge":"msedge.exe","firefox":"firefox.exe"}[nome]
    caminhos = [PROGRAMAS[nome], shutil.which(exe)]
    for raiz in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), PASTA_LOCAL):
        if raiz:
            caminhos.append(os.path.join(raiz, {"brave":r"BraveSoftware\Brave-Browser\Application\brave.exe",
                "chrome":r"Google\Chrome\Application\chrome.exe","edge":r"Microsoft\Edge\Application\msedge.exe",
                "firefox":r"Mozilla Firefox\firefox.exe"}[nome]))
    return next((p for p in caminhos if p and os.path.isfile(p)), None)

def abrir_programa(nome, endereco=None):
    nome = str(nome or "").lower().strip()
    if nome in ("navegador","browser"):
        return bool(webbrowser.open(endereco or "https://www.google.com"))
    if nome in SITES:
        return bool(webbrowser.open(SITES[nome]))
    if nome in ("brave","chrome","edge","firefox"):
        caminho = _localizar_navegador(nome)
        if not caminho: return False
        try:
            subprocess.Popen([caminho] + ([endereco] if endereco else []))
            return True
        except OSError: return False
    if nome not in PROGRAMAS:
        return bool(procurar(nome))
    caminho = PROGRAMAS[nome]
    try:
        if caminho.startswith("explorer.exe shell:"):
            subprocess.Popen(["explorer.exe", caminho.split(" ",1)[1],])
        elif caminho.endswith(":") and sys.platform == "win32":
            os.startfile(caminho)
        elif nome == "discord":
            subprocess.Popen([caminho, "--processStart", "Discord.exe"])
        elif os.path.isfile(caminho):
            subprocess.Popen([caminho])
        else:
            exe = shutil.which(caminho)
            if not exe: return bool(procurar(nome))
            subprocess.Popen([exe])
        return True
    except (OSError, ValueError):
        return False

def fechar_programa(nome, confirmacao=None):
    nome = str(nome or "").lower().strip()
    processos = PROCESSOS.get(nome)
    if not processos: return f"Ainda não reconheço o programa {nome} para fechá-lo."
    if sys.platform != "win32": return "O fechamento está disponível somente no Windows."
    if confirmacao is None or not confirmacao.pedir("Fechar programa", f"O JARVIS quer pedir o fechamento de {nome}.",
            "Salve alterações antes de fechar."):
        return f"Fechamento de {nome} cancelado."
    import subprocess
    nomes = ",".join("'" + p.replace("'","''") + "'" for p in processos)
    script = f"$n=@({nomes}); $p=@(Get-Process -Name $n -ErrorAction SilentlyContinue); if(!$p){{'nao_encontrado';exit}}; $p | Where-Object {{$_.MainWindowHandle -ne 0}} | ForEach-Object {{$_.CloseMainWindow()|Out-Null}}; Start-Sleep -Milliseconds 800; if(@(Get-Process -Name $n -ErrorAction SilentlyContinue | Where-Object {{$_.MainWindowHandle -ne 0}}).Count -eq 0){{'fechado'}}else{{'solicitado'}}"
    try:
        r=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],capture_output=True,text=True,timeout=8)
        estado=r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    except (OSError, subprocess.TimeoutExpired): return f"Não consegui solicitar o fechamento de {nome}."
    return {"nao_encontrado":f"O {nome} não está aberto.","fechado":f"Fechei o {nome}.",
            "solicitado":f"Pedi ao {nome} para fechar."}.get(estado, f"Não consegui confirmar se {nome} fechou.")
