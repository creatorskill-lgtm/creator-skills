# Creator Skills : l'installation en un clic, pour Windows. Rien d'autre à faire, aucun mot de passe.
# Lancé par « Installer Creator Skills.bat » (double-clic), ou en une ligne dans PowerShell :
#   powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/installer/windows.ps1 | iex"
# Il met le kit dans Documents\Creator Skills, installe Python et les outils DANS ce dossier (uv dans $HOME\.local\bin),
# branche le tableau de bord, puis l'ouvre. Le relancer ne casse rien : il met à jour et complète ce qui manque.
& {
  $ErrorActionPreference = "Stop"
  $ProgressPreference = "SilentlyContinue"   # sinon le téléchargement est très lent
  try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}
  $depot = "creatorskill-lgtm/creator-skills"
  $dossier = if ($env:CREATOR_SKILLS_DOSSIER) { $env:CREATOR_SKILLS_DOSSIER } else { Join-Path ([Environment]::GetFolderPath("MyDocuments")) "Creator Skills" }
  $zip = if ($env:CREATOR_SKILLS_INSTALL_ZIP) { $env:CREATOR_SKILLS_INSTALL_ZIP } else { "https://github.com/$depot/archive/refs/heads/main.zip" }   # CREATOR_SKILLS_* : pour les essais
  $port = if ($env:CREATOR_SKILLS_PORT) { $env:CREATOR_SKILLS_PORT } else { "8765" }

  function Etape($t) { Write-Host ""; Write-Host $t -ForegroundColor White }
  function Rate($t) {
    Write-Host ""; Write-Host "Oups, l'installation s'est arrêtée : $t" -ForegroundColor Red
    Write-Host "Relance-la (elle reprend où elle en était). Si ça bloque encore, envoie une capture de cette fenêtre au support."
    throw "CREATOR_SKILLS_ECHEC"
  }

  try {
    Write-Host "Creator Skills : installation" -ForegroundColor White
    Write-Host "Environ 2 minutes. Laisse cette fenêtre ouverte, je te dis quand c'est prêt."
    try { New-Item -ItemType Directory -Force -Path $dossier | Out-Null } catch { Rate "je ne peux pas créer le dossier $dossier" }
    Set-Location -LiteralPath $dossier
    $py = Join-Path $dossier ".venv\Scripts\python.exe"

    if (Test-Path "installer.py") {
      Etape "1/4  Creator Skills est déjà là : je le mets à jour."
      if (Test-Path $py) { & $py mise_a_jour.py; if ($LASTEXITCODE) { Write-Host "(mise à jour impossible pour l'instant, je continue)" } }
    } else {
      Etape "1/4  Je télécharge Creator Skills…"
      $t = Join-Path ([IO.Path]::GetTempPath()) ("creator-skills-" + [Guid]::NewGuid().ToString("N"))
      New-Item -ItemType Directory -Force -Path $t | Out-Null
      try {
        if (Test-Path -LiteralPath $zip) { Copy-Item -LiteralPath $zip "$t\kit.zip" }
        else { Invoke-WebRequest -UseBasicParsing -Uri $zip -OutFile "$t\kit.zip" }
      } catch { Rate "pas d'internet, ou GitHub ne répond pas" }
      try { Expand-Archive -Path "$t\kit.zip" -DestinationPath "$t\x" -Force } catch { Rate "le fichier téléchargé est abîmé" }
      $racine = Get-ChildItem -Directory "$t\x" | Select-Object -First 1
      try { Copy-Item -Path (Join-Path $racine.FullName "*") -Destination $dossier -Recurse -Force } catch { Rate "je ne peux pas copier le kit dans $dossier" }
      Remove-Item -Recurse -Force $t -ErrorAction SilentlyContinue
    }

    Etape "2/4  Je prépare Python (sans toucher au reste de ton PC)…"
    $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
    if (-not $uv -and (Test-Path "$HOME\.local\bin\uv.exe")) { $uv = "$HOME\.local\bin\uv.exe" }
    if (-not $uv) {
      $env:UV_NO_MODIFY_PATH = "1"
      powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" | Out-Null
      $uv = "$HOME\.local\bin\uv.exe"
    }
    if (-not (Test-Path $uv)) { Rate "je n'arrive pas à installer uv (l'outil qui installe Python)" }

    Etape "3/4  J'installe les outils de tes 5 agents (vidéo, transcription, images)…"
    & $uv run --no-project --python 3.12 installer.py
    if ($LASTEXITCODE -or -not (Test-Path $py) -or -not (Test-Path "installe.txt")) { Rate "un outil n'a pas pu s'installer (voir au-dessus)" }

    Etape "4/4  Je branche ton tableau de bord…"
    if ($env:CREATOR_SKILLS_SANS_ACTIVER) { Write-Host "(essai : pas de branchement)" }
    else {
      & $py tableau.py --activer
      if ($LASTEXITCODE) {
        Write-Host "Je l'ouvre autrement : une 2e fenêtre va s'ouvrir, laisse-la ouverte."
        Start-Process -FilePath (Join-Path $dossier "tableau-de-bord.bat") -WorkingDirectory $dossier
      } else { schtasks /run /tn CreatorSkills-Tableau | Out-Null }
    }
    if (-not $env:CREATOR_SKILLS_SANS_NAVIGATEUR) { Start-Sleep -Seconds 3; Start-Process "http://localhost:$port" }

    Write-Host ""; Write-Host "C'est installé ✅" -ForegroundColor Green
    Write-Host "Ton tableau de bord s'ouvre dans ton navigateur : http://localhost:$port (mets-le en favori)."
    Write-Host "Ton dossier Creator Skills est dans Documents. Tu peux fermer cette fenêtre."
    $global:LASTEXITCODE = 0
  } catch {
    if ("$_" -ne "CREATOR_SKILLS_ECHEC") { Write-Host ""; Write-Host "Oups, l'installation s'est arrêtée : $_" -ForegroundColor Red; Write-Host "Relance-la. Si ça bloque encore, envoie une capture de cette fenêtre au support." }
    $global:LASTEXITCODE = 1
  }
}
