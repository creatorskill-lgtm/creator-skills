#!/bin/bash
# Creator Skills : l'installation en un clic, pour Mac. Rien d'autre à faire, aucun mot de passe.
# Lancé par « Installer Creator Skills.command » (double-clic), ou en une ligne dans le Terminal :
#   curl -fsSL https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/installer/mac.sh | bash
# Il met le kit dans Documents/Creator Skills, installe Python et les outils DANS ce dossier (uv dans ~/.local/bin),
# branche le tableau de bord, puis l'ouvre. Le relancer ne casse rien : il met à jour et complète ce qui manque.
set -uo pipefail
DEPOT="creatorskill-lgtm/creator-skills"
DOSSIER="${CREATOR_SKILLS_DOSSIER:-$HOME/Documents/Creator Skills}"
ZIP="${CREATOR_SKILLS_INSTALL_ZIP:-https://github.com/$DEPOT/archive/refs/heads/main.zip}"   # CREATOR_SKILLS_* : pour les essais
PORT="${CREATOR_SKILLS_PORT:-8765}"

etape() { printf "\n\033[1m%s\033[0m\n" "$1"; }
pause() { [ -z "${CREATOR_SKILLS_SANS_PAUSE:-}" ] && [ -r /dev/tty ] && { printf "\nAppuie sur Entrée pour fermer."; read -r _ < /dev/tty; }; }
rate() {
  printf "\n\033[31mOups, l'installation s'est arrêtée : %s\033[0m\n" "$1"
  printf "Relance-la (elle reprend où elle en était). Si ça bloque encore, envoie une capture de cette fenêtre au support.\n"
  pause; exit 1
}

clear 2>/dev/null
printf "\033[1mCreator Skills : installation\033[0m\nEnviron 2 minutes. Laisse cette fenêtre ouverte, je te dis quand c'est prêt.\n"
[ "$(uname)" = "Darwin" ] || rate "ce fichier est pour Mac. Sur Windows, prends « Installer Creator Skills.bat »."
mkdir -p "$DOSSIER" || rate "je ne peux pas créer le dossier $DOSSIER"
cd "$DOSSIER" || rate "je ne peux pas ouvrir le dossier $DOSSIER"

if [ -f installer.py ]; then
  etape "1/4  Creator Skills est déjà là : je le mets à jour."
  if [ -x .venv/bin/python ]; then .venv/bin/python mise_a_jour.py || printf "(mise à jour impossible pour l'instant, je continue)\n"; fi
else
  etape "1/4  Je télécharge Creator Skills…"
  T="$(mktemp -d)" || rate "pas de dossier temporaire"
  if [ -f "$ZIP" ]; then cp "$ZIP" "$T/kit.zip"; else curl -fL --retry 3 --progress-bar -o "$T/kit.zip" "$ZIP" || rate "pas d'internet, ou GitHub ne répond pas"; fi
  ditto -x -k "$T/kit.zip" "$T/x" || rate "le fichier téléchargé est abîmé"
  cp -R "$T"/x/*/. . || rate "je ne peux pas copier le kit dans $DOSSIER"
  rm -rf "$T"
fi

etape "2/4  Je prépare Python (sans toucher au reste de ton Mac)…"
UV="$(command -v uv || true)"
[ -z "$UV" ] && [ -x "$HOME/.local/bin/uv" ] && UV="$HOME/.local/bin/uv"
if [ -z "$UV" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh >/dev/null 2>&1 || rate "je n'arrive pas à télécharger uv (l'outil qui installe Python)"
  UV="$HOME/.local/bin/uv"
fi
[ -x "$UV" ] || rate "uv est introuvable après son installation"

etape "3/4  J'installe les outils de tes 5 agents (vidéo, transcription, images)…"
"$UV" run --no-project --python 3.12 installer.py 2>&1 | grep -v '^  > ' || rate "un outil n'a pas pu s'installer (voir au-dessus)"
[ -x .venv/bin/python ] && [ -f installe.txt ] || rate "l'installation n'est pas allée au bout"
chmod +x ./*.command 2>/dev/null

etape "4/4  Je branche ton tableau de bord…"
if [ -n "${CREATOR_SKILLS_SANS_ACTIVER:-}" ]; then printf "(essai : pas de branchement)\n"
elif ! .venv/bin/python tableau.py --activer; then
  printf "Je l'ouvre autrement : une 2e fenêtre du Terminal va s'ouvrir, laisse-la ouverte.\n"
  open "$DOSSIER/tableau-de-bord.command"
fi
[ -z "${CREATOR_SKILLS_SANS_NAVIGATEUR:-}" ] && { sleep 2; open "http://localhost:$PORT"; }

printf "\n\033[32m\033[1mC'est installé ✅\033[0m\n"
printf "Ton tableau de bord s'ouvre dans ton navigateur : http://localhost:%s (mets-le en favori).\n" "$PORT"
printf "Ton dossier Creator Skills est dans Documents. Tu peux fermer cette fenêtre.\n"
pause
exit 0
