#!/bin/bash
# Ouvre Creator Skills dans ChatGPT (Codex), avec internet autorisé (Instagram, liens vidéo). Double-clique.
cd "$(dirname "$0")" || exit 1
codex -s workspace-write -c sandbox_workspace_write.network_access=true -c model_reasoning_effort=high
