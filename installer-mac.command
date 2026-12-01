#!/bin/bash
# Creator Skills (édition ChatGPT) : installation Mac. Double-clique ce fichier. Tout est gratuit.
cd "$(dirname "$0")" || exit 1
echo "Installation de Creator Skills…"
ok() { command -v "$1" >/dev/null 2>&1; }

if ! ok brew; then
  echo "J'installe Homebrew (l'outil qui installe le reste). Ton mot de passe Mac peut être demandé."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null || /usr/local/bin/brew shellenv)"
fi
# Python 3.10 minimum (celui livré avec le Mac est trop vieux pour chercher les vidéos virales)
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)' 2>/dev/null; then
  brew install python
  eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null || /usr/local/bin/brew shellenv)"
fi
# Homebrew toujours trouvé, même dans une nouvelle fenêtre
grep -q "brew shellenv" ~/.zprofile 2>/dev/null || echo 'eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null || /usr/local/bin/brew shellenv)"' >> ~/.zprofile
ok node    || brew install node
ok ffmpeg  || brew install ffmpeg
ok codex   || npm install -g @openai/codex

for r in */requirements.txt; do
  [ -f "$r" ] && python3 -m pip install --user --break-system-packages -q -r "$r" && echo "OK : $(dirname "$r")"
done

echo "installé le $(date)" > installe.txt
echo ""
echo "C'est prêt. Dernière étape : double-clique ouvrir-creator-skills.command, puis « Sign in with ChatGPT »."
echo "Ensuite écris : « Fais-moi l'essai de chaque agent. »"
exec $SHELL
