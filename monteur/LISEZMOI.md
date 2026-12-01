# Le Monteur : ta vidéo devient un reel prêt à poster, gratuit

Marche sur Mac et Windows. Tout tourne sur ton ordi : pas d'abonnement de montage.
Seul ChatGPT (via Codex) est lié à ton compte ChatGPT.

Ce que tu reçois : un reel 9:16 (1080x1920), titre en haut, sous-titres qui s'allument au fil de ta voix,
blancs et ratés coupés, musique douce sous ta voix. Une vidéo longue donne 3 à 7 clips.

## 1. Installer (15 minutes, une seule fois)
1. **Python** : python.org/downloads, bouton « Download ». Sur Windows, coche « Add Python to PATH » pendant l'installation.
2. **ffmpeg** (l'outil qui fabrique la vidéo, gratuit) :
   - Mac : installe Homebrew (brew.sh, colle la ligne de la page dans le Terminal), puis `brew install ffmpeg`
   - Windows : dans PowerShell, `winget install ffmpeg`, puis ferme et rouvre PowerShell.
3. **Les briques du Monteur** : dans le Terminal (Mac) ou PowerShell (Windows), va dans ce dossier et colle :
   `pip install -r requirements.txt`
   (Mac : si `pip` n'existe pas, `pip3 install -r requirements.txt`. Windows : `py -m pip install -r requirements.txt`.)
4. **Codex** (ChatGPT qui travaille dans un dossier de ton ordi) : installe Node (nodejs.org, version « LTS »), puis colle :
   `npm install -g @openai/codex`
   Lance `codex` et choisis « Sign in with ChatGPT ».

La 1re fois, le Monteur télécharge tout seul le modèle qui écoute ta voix (Whisper, gratuit, environ 500 Mo).

## 2. Essayer tout de suite
Dans ce dossier : tape `codex`, puis écris :
> Monte la vidéo d'exemple dans le style maison.

Tu reçois `clips/.../final.mp4` (le reel) et `apercu.jpg` (3 images pour juger d'un coup d'œil).

## 3. Utiliser
- Mets ta vidéo dans le dossier `videos/` (ou donne son chemin).
- Mets 1 ou plusieurs musiques libres de droits dans `musique/` (gratuites : Bibliothèque audio de YouTube Studio, ou pixabay.com/music).
- Dans ce dossier : `codex`, puis par exemple :
  > Monte videos/ma-video.mp4
  > Découpe mon live videos/live.mp4 en clips
- Tu aimes le style d'un créateur ? Donne le lien d'une de ses vidéos : le Monteur reprend sa mise en page, son titre et ses sous-titres (avec des polices gratuites proches).
- Tu aimes le style d'un créateur ? Donne le lien d'une de ses vidéos (ou le fichier) : le Monteur reprend sa mise en page, son titre et ses sous-titres, avec des polices gratuites proches. Sans inspiration : le style maison.
- Pour corriger, dis-le simplement : « titre plus bas », « musique moins forte », « garde la phrase sur mon prix ». Seul ce qui change est refait.

## Bon à savoir
- Un clip de 30 s se monte en 1 à 2 minutes sur un ordi récent (plus long la 1re fois).
- Avant de te le donner, le Monteur vérifie tout seul : pas de blanc, sous-titres calés sur ta voix, titre visible sur Instagram, bon volume.
- Il ne publie jamais rien. Ta vidéo d'origine n'est jamais modifiée.
- Polices et émojis : libres et gratuits (voir `polices/LICENCES.txt`).
