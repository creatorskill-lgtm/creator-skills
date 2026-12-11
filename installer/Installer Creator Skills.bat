@echo off
rem Double-clique ce fichier pour installer Creator Skills (Windows). Il telecharge et lance l installeur officiel du kit.
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/installer/windows.ps1 | iex; exit $LASTEXITCODE"
if errorlevel 1 echo. & echo Si rien ne s est passe : verifie ta connexion internet, puis double-clique a nouveau.
echo.
pause
