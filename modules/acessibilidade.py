"""Inspeção de controles acessíveis do Windows por UI Automation."""
import base64
import json
import os
import subprocess

_BASE = """
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::RootElement
"""


def _executar(script):
    if os.name != "nt":
        raise RuntimeError("UI Automation exige Windows.")
    comando = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + _BASE + script
    codificado = base64.b64encode(comando.encode("utf-16le")).decode("ascii")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", codificado],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise RuntimeError(r.stderr[:300] or "UI Automation falhou.")
    return r.stdout.strip()


def listar(confirmacao, janela_id=None):
    if not janela_id or not str(janela_id).isdigit():
        return []
    if not confirmacao or not confirmacao.pedir(
        "Ler interface", "Autorizar leitura dos controles da janela ativa?",
        "Os nomes dos controles podem conter informações pessoais."
    ):
        return []
    script = """
$janela = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]HANDLE)
if ($null -eq $janela) { '[]'; exit }
$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
for ($i=0; $i -lt 12; $i++) {
  $pai = $walker.GetParent($janela)
  if ($null -eq $pai -or $pai -eq $root) { break }
  $janela = $pai
}
$items = $janela.FindAll([System.Windows.Automation.TreeScope]::Descendants,
  [System.Windows.Automation.Condition]::TrueCondition)
$out = @()
for ($i=0; $i -lt [Math]::Min(150,$items.Count); $i++) {
  $e=$items.Item($i)
  try { if (-not $e.Current.IsPassword -and $e.Current.Name) {
    $out += @{ nome=$e.Current.Name; tipo=$e.Current.ControlType.ProgrammaticName;
               id=$e.Current.AutomationId }
  } } catch {}
}
ConvertTo-Json -InputObject @($out) -Compress
""".replace("HANDLE", str(int(janela_id)))
    try:
        return json.loads(_executar(script) or "[]")
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        return []


def acionar(nome, confirmacao, janela_id=None):
    controles = listar(confirmacao, janela_id)
    encontrados = [c for c in controles if c.get("nome") == nome and c.get("id")]
    if len(encontrados) != 1:
        return "Controle ausente ou ambíguo. Informe um nome único com identificador."
    if not confirmacao.pedir("Acionar controle", f"Acionar o controle «{nome}»?"):
        return "Ação cancelada."
    # Base64 evita interpretar o nome ou identificador como código PowerShell.
    ident = base64.b64encode(encontrados[0]["id"].encode("utf-8")).decode("ascii")
    nome64 = base64.b64encode(nome.encode("utf-8")).decode("ascii")
    script = """
$id=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('ID64'))
$nome=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('NOME64'))
$e=[System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]HANDLE)
$w=[System.Windows.Automation.TreeWalker]::ControlViewWalker
for ($i=0; $i -lt 12; $i++) {
  $p=$w.GetParent($e)
  if ($null -eq $p -or $p -eq $root) { break }
  $e=$p
}
$c=$e.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
$matches=@()
foreach ($x in $c) {
  if ($x.Current.AutomationId -eq $id -and $x.Current.Name -eq $nome -and -not $x.Current.IsPassword) { $matches += $x }
}
if ($matches.Count -ne 1) { throw 'Controle mudou.' }
$padrao=$matches[0].GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
$padrao.Invoke()
'OK'
""".replace("ID64", ident).replace("NOME64", nome64).replace("HANDLE", str(int(janela_id)))
    try:
        if not _executar(script).endswith("OK"):
            return "Não consegui confirmar a ação."
        return "Controle acionado. Confira a janela ou peça para inspecioná-la novamente."
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return "O controle não pôde ser acionado. Verifique a janela ativa."
