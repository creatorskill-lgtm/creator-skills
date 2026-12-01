@echo off
REM Double-clique : installe Creator Skills (contourne le blocage des scripts PowerShell)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer-windows.ps1"
