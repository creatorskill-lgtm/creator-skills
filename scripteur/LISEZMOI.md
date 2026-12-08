# Le Scripteur : des scripts de reels qui sonnent comme toi, gratuit

Marche sur Mac et Windows. Gratuit : ChatGPT + Whisper qui tourne sur ton ordi (rien n'est envoyé en ligne).
Il fait 3 choses : il apprend ta façon de parler, il écrit tes scripts, il reprend la vidéo d'un autre créateur à ta façon.
Ses scripts reprennent la STRUCTURE de vraies vidéos virales de ta niche (jamais leurs mots) : il les trouve tout seul sur YouTube Shorts (gratuit), ou prend ses 18 viraux analysés (dossier `bibliotheque-viraux/`) si internet manque.

## 1. Installer
Rien à faire ici : l'installation du kit installe tout (voir le `LISEZMOI.md` à la racine du kit).

## 2. Essayer tout de suite (Python + Codex suffisent, pas besoin de Whisper)
Dans Codex (dossier du kit), écris :
> Fais-moi l'essai avec les vidéos d'exemple, puis écris un script sur la relance des clients.

## 3. Utiliser
Dans ce dossier : `codex -c model_reasoning_effort=high`, puis :
> Apprends ma voix avec les vidéos du dossier [glisse ton dossier ici].

ou avec des liens :
> Apprends ma voix avec ces vidéos : [colle 3 à 10 liens de tes vidéos].

Ensuite :
> Écris-moi 3 scripts.

> Reprends cette vidéo : [lien].

> Transcris cette vidéo mot pour mot : [lien].

Tu reçois : `voix.md` (ta façon de parler), les viraux trouvés dans `viraux/` (restent sur ton ordi) et chaque script dans le dossier `scripts/`, aussi montré en entier dans le chat.
Tu as repéré une vidéo virale sur TikTok ou Instagram ? Dis « Prends ce viral : [lien] ».
Si tu as déjà fait L'Analyste (dossier `analyste` à côté), Le Scripteur lit ton rapport et ton calendrier pour choisir les sujets et les accroches qui marchent chez toi.

## Si ça coince
- « pas d'internet » : vérifie ta connexion. Internet sert seulement aux liens et au 1er téléchargement de Whisper.
- « vidéo privée ou bloquée » : télécharge la vidéo sur ton ordi et donne le fichier à la place du lien.
- « ffmpeg manque » : refais l'étape 1.6.

## Astuce qualité
Pour écrire tes scripts, choisis le modèle le plus fort de ta liste : dans Codex, tape `/model` et prends le modèle « équilibré » (par exemple GPT-5.6-Terra) plutôt que le modèle « rapide ». Testé : les scripts sont nettement plus naturels.
