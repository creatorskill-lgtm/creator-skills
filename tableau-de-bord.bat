@echo off
REM Double-clique : ouvre le tableau de bord de Creator Skills dans ton navigateur.
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe
if not exist "%PY%" set PY=python
"%PY%" tableau.py --ouvrir
