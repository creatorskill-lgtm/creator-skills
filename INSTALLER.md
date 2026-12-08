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

## Étape 4 : dire que c'est prêt
Écris exactement ceci (adapte « .command » en « .bat » sur Windows) :

> C'est installé ✅
> Pour voir ton tableau de bord : double-clique sur `tableau-de-bord.command` dans ce dossier.
> Pour essayer tes 5 agents sans compte Instagram, écris-moi : **Fais-moi l'essai de chaque agent.**
