# L'Analyste : ton compte Instagram analysé + ton calendrier, gratuit

Marche sur Mac et Windows. Gratuit : ChatGPT gratuit + l'API officielle d'Instagram.

## 1. Installer (10 minutes, une seule fois)
1. **Python** : python.org/downloads, bouton « Download ». Sur Windows, coche « Add Python to PATH » pendant l'installation.
2. **Node** : nodejs.org, version « LTS ».
3. **Codex** (ChatGPT qui travaille dans un dossier de ton ordi) : ouvre le Terminal (Mac) ou PowerShell (Windows) et colle :
   `npm install -g @openai/codex`
4. Lance `codex`, puis choisis « Sign in with ChatGPT ». Un compte ChatGPT gratuit marche, mais l'usage gratuit est limité (OpenAI ne dit pas combien) : à vérifier sur ton compte.
   Sur Windows : Codex marche dans PowerShell, mais c'est récent. Si ça coince, installe WSL (Ubuntu) et lance-le dedans.

## 2. Essayer tout de suite (sans compte)
Dans le Terminal, va dans ce dossier, tape `codex`, puis écris :
> Fais-moi l'essai avec les données d'exemple.

## 3. Brancher Instagram (1 heure, une seule fois)
Il faut un compte Instagram **professionnel** (créateur ou entreprise) : dans l'appli Instagram, Paramètres > Type de compte.
Puis suis le guide officiel de Meta pour obtenir ta clé (« access token ») :
https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login
(crée une app sur developers.facebook.com, ajoute le produit Instagram, génère un token pour ton compte, avec les droits `instagram_business_basic` et `instagram_business_manage_insights`).

Ensuite, dans ce dossier : renomme `env.exemple` en `.env` (avec le point devant, sans « .txt » à la fin), ouvre-le et colle ta clé après `IG_TOKEN=`.
- Sur Mac, les fichiers qui commencent par un point sont cachés : dans le Finder, Cmd + Maj + point pour les voir.
- Sur Windows, le Bloc-notes ajoute « .txt » tout seul : à l'enregistrement, choisis « Tous les fichiers ».
- Plus simple : dis à Codex « crée mon fichier .env », puis colle la clé toi-même dedans.
Ne colle jamais cette clé dans le chat.
Une clé « longue durée » marche 60 jours. Quand elle expire, L'Analyste te le dit : refais-en une avec le même guide.

## 4. Utiliser
Dans ce dossier : `codex`, puis :
> Analyse mon compte et fais mon calendrier.

Tu reçois : un bilan en quelques lignes, `rapport.md` (tous tes chiffres) et `calendrier.md` (tes 14 prochains jours).
