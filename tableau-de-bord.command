#!/bin/bash
# Double-clique : ouvre le tableau de bord de Creator Skills dans ton navigateur.
cd "$(dirname "$0")" || exit 1
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
"$PY" tableau.py --ouvrir
