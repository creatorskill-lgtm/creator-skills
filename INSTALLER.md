# Installer Creator Skills (consignes pour Codex)

La personne t'a demandé d'installer Creator Skills. Tu fais TOUT toi-même, dans le dossier ouvert (le « dossier du kit »).
Parle ultra simple : 1 ligne courte par étape (« J'installe le moteur vidéo… »). Pas de jargon, pas de commandes montrées.

## Règles
- Jamais `sudo`, jamais de mot de passe à demander : tout s'installe dans le dossier du kit (sauf uv, dans le dossier de la personne).
- Si Codex te demande une autorisation (internet, écriture), dis en 1 ligne : « Clique sur Autoriser, c'est pour télécharger le kit. »
- Une étape échoue : relis le message, corrige, réessaie une fois. Toujours bloqué : explique en 2 lignes simples ce qui manque.

## Étape 1 : le kit
- Si ce dossier contient déjà `installer.py` : passe à l'étape 2.
- Sinon, télécharge le kit et mets son CONTENU directement dans ce dossier (pas de sous-dossier) :
  - Mac : `curl -fL -o kit.zip https://github.com/creatorskill-lgtm/creator-skills/archive/refs/heads/main.zip && ditto -x -k kit.zip .kit && cp -R .kit/*/. . && rm -rf .kit kit.zip`
  - Windows (PowerShell) : `Invoke-WebRequest https://github.com/creatorskill-lgtm/creator-skills/archive/refs/heads/main.zip -OutFile kit.zip; Expand-Archive kit.zip .kit; Copy-Item .kit\*\* . -Recurse -Force; Remove-Item .kit, kit.zip -Recurse -Force`

## Étape 2 : uv (installe Python sans mot de passe)
- Teste `uv --version`, puis `~/.local/bin/uv --version` (Windows : `$HOME\.local\bin\uv.exe --version`).
- Aucun ne marche : installe-le.
  - Mac : `curl -LsSf https://astral.sh/uv/install.sh | sh`
  - Windows : `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
- Ensuite utilise le chemin complet : `~/.local/bin/uv` (Windows : `$HOME\.local\bin\uv.exe`).

## Étape 3 : tout le reste
- Lance : `<uv> run --no-project --python 3.12 installer.py` (5 à 10 minutes : il télécharge Python, les outils vidéo et ffmpeg).
- Il doit finir par « INSTALLATION TERMINÉE ». Sinon : lis l'erreur, corrige, relance (il reprend où il en était).
- Mac seulement : `chmod +x *.command`

## Étape 4 : ouvrir le tableau de bord
- Mac : `open tableau-de-bord.command` · Windows : `start "" tableau-de-bord.bat`
- IMPORTANT : lance cette commande HORS du bac à sable (demande l'autorisation d'exécuter sans bac à sable, « require escalated »), et dis : « Clique sur Autoriser, c'est pour ouvrir ton tableau de bord. » Dans le bac à sable, `open` échoue, et un tableau de bord lancé dedans ne peut pas parler à Codex.
- Ne lance JAMAIS `tableau-de-bord.command` ni `tableau.py` directement toi-même : seulement via `open`, qui l'ouvre dans une fenêtre du Terminal, à part.
- Ça ouvre une petite fenêtre (Terminal) qui fait tourner le tableau de bord, puis le navigateur s'ouvre dessus.

## Étape 5 : dire que c'est prêt
Écris exactement ceci (s'il ne s'est pas ouvert, remplace la 2e ligne par « Double-clique sur `tableau-de-bord.command` dans ce dossier. », en `.bat` sur Windows) :

> C'est installé ✅
> Ton tableau de bord vient de s'ouvrir dans ton navigateur.
> Réponds aux questions de bienvenue (2 minutes) : ensuite, ton équipe te guide pour brancher ton Instagram, apprendre ta voix et créer ton style.
> Laisse la petite fenêtre du Terminal ouverte : c'est elle qui fait tourner ton tableau de bord.
> Pour le rouvrir plus tard, écris-moi simplement : « ouvre le tableau de bord ».
