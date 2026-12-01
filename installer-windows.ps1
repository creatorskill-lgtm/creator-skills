# Creator Skills (édition ChatGPT) : installation Windows. Lancé par installer-windows.bat (double-clic). Tout est gratuit.
Set-Location -Path $PSScriptRoot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Write-Host "Installation de Creator Skills…"
function Ok($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }

if (-not (Ok "winget")) { Write-Host "Il manque winget : installe « App Installer » depuis le Microsoft Store, puis relance."; Read-Host "Entrée pour fermer"; exit 1 }
if (-not (Ok "python")) { winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements }
if (-not (Ok "node"))   { winget install -e --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements }
if (-not (Ok "ffmpeg")) { winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements }
# les nouveaux programmes ne sont visibles qu'après rechargement du PATH
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
if (-not (Ok "codex"))  { npm install -g @openai/codex }

Get-ChildItem -Path . -Filter requirements.txt -Recurse -Depth 1 | ForEach-Object {
  python -m pip install --user -q -r $_.FullName
  Write-Host ("OK : " + $_.Directory.Name)
}

"installé le $(Get-Date)" | Out-File -Encoding utf8 installe.txt
Write-Host ""
Write-Host "C'est prêt. Double-clique ouvrir-creator-skills.bat, puis « Sign in with ChatGPT »."
Write-Host "Ensuite écris : « Fais-moi l'essai de chaque agent. »"
Read-Host "Entrée pour fermer"
