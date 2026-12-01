@echo off
REM Double-clique : ouvre Creator Skills dans ChatGPT (Codex), internet autorisé
cd /d "%~dp0"
codex -s workspace-write -c sandbox_workspace_write.network_access=true -c model_reasoning_effort=high
