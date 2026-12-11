# Creator Skills : 5 agents IA qui font ton contenu Instagram, dans ChatGPT ou Claude

1. **L'Analyste** : lit tes vrais chiffres Instagram, te dit ce qui marche, fait ton calendrier des 14 prochains jours.
2. **Le Scripteur** : écrit tes scripts de reels, avec TA façon de parler.
3. **Le Monteur** : monte tes vidéos en reels prêts à poster (titre, sous-titres, musique), et découpe tes vidéos longues en clips.
4. **Le Carrousel** : fait tes carrousels Instagram dans le style d'un carrousel que tu aimes, avec tes vraies photos.
5. **Le Publieur** : écrit la description, choisit la bonne heure, publie sur Instagram après ton « oui ».

Marche sur **Mac et Windows**. Il te faut **au choix** l'application ChatGPT avec Codex (compte gratuit ou payant), ou l'application Claude avec l'onglet Code (abonnement Claude Pro ou Max). Tous les outils derrière sont **gratuits**.

## Installer en un clic (2 minutes, sans mot de passe)
### Sur Mac
1. Télécharge **Installer-Creator-Skills-Mac.zip** et double-clique dessus : le fichier « Installer Creator Skills » apparaît.
2. Double-clique sur **Installer Creator Skills**.
   La 1re fois, le Mac peut dire qu'il ne connaît pas ce fichier : fais **clic droit > Ouvrir > Ouvrir**. S'il refuse encore : **Réglages Système > Confidentialité et sécurité**, tout en bas, **Ouvrir quand même**.
3. Une fenêtre s'ouvre et installe tout. À la fin, ton tableau de bord s'ouvre dans ton navigateur.

En secours, ouvre l'app **Terminal**, colle cette ligne, puis Entrée :
> curl -fsSL https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/installer/mac.sh | bash

### Sur Windows
1. Télécharge **Installer Creator Skills.bat** et double-clique dessus.
   La 1re fois, Windows peut afficher « Windows a protégé votre ordinateur » : clique **Informations complémentaires**, puis **Exécuter quand même**.
2. Une fenêtre s'ouvre et installe tout. À la fin, ton tableau de bord s'ouvre dans ton navigateur.

### Puis : ton assistant
Ton équipe travaille avec l'IA que tu as déjà : **Claude** (abonnement Pro ou Max) ou **ChatGPT** (avec Codex). Au 1er message, le tableau de bord te demande laquelle, et t'aide à la connecter.
Tout s'installe dans **Documents > Creator Skills**. Relancer l'installeur ne casse rien : il met le kit à jour.

## Installer avec ton assistant (l'ancienne méthode, en secours)
### Avec ChatGPT (Codex)
1. Installe l'application **ChatGPT** (chatgpt.com/download), connecte-toi, puis ouvre **Codex**.
2. Crée un dossier vide « Creator Skills » (dans Documents, par exemple) et ouvre-le dans Codex.
3. Colle ce message dans Codex, puis Entrée :
> Installe Creator Skills dans ce dossier : suis https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/INSTALLER.md
4. Quand Codex demande d'utiliser internet, clique sur **Autoriser**.

### Avec Claude
1. Installe l'application **Claude** (claude.com/download), connecte-toi, puis ouvre l'onglet **Code**.
2. Crée un dossier vide « Creator Skills » (dans Documents, par exemple) et choisis-le comme dossier dans l'onglet Code.
3. Colle le même message, puis Entrée :
> Installe Creator Skills dans ce dossier : suis https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/INSTALLER.md
4. Quand Claude demande une autorisation, clique sur **Autoriser**.
5. La 1re fois que tu écris dans le chat du tableau de bord, clique sur **Connecter Claude** et accepte : c'est une seule fois.

Ton assistant télécharge le kit, Python, les outils vidéo et ffmpeg, le tout rangé dans ce dossier. À la fin, ton tableau de bord s'ouvre tout seul.

## La première fois
1. Le tableau de bord te pose 11 questions rapides (2 minutes) : tes agents savent qui tu es.
2. Puis il affiche ta **mise en route** : ton Instagram, ta voix, ton style. Clique sur « Me guider » : ton équipe t'explique tout dans le chat, une étape à la fois.

Les fois suivantes : écris à Codex (ou Claude) « ouvre le tableau de bord ». Il ne tourne que quand tu t'en sers : il s'allume quand tu l'ouvres et s'éteint tout seul 15 minutes après.

## Essayer (sans compte Instagram)
Dans Codex ou Claude, écris :
> Fais-moi l'essai de chaque agent.

## Brancher Instagram (une seule fois)
Dans le tableau de bord : menu **Instagram**. Une page te guide pas à pas (5 minutes, gratuit, via Zernio). La même clé sert à L'Analyste et au Publieur, et le Publieur publie à l'heure prévue même ordinateur éteint.

## Utiliser
Parle à Codex (ou Claude) normalement :
> Analyse mon compte et fais mon calendrier.
> Écris les scripts de la semaine.
> Monte cette vidéo : C:\Users\moi\Videos\rush.mp4
> Fais un carrousel sur mes 3 erreurs de débutant.
> Prépare la publication de ce reel.

Règle de base : ton équipe prépare, toi tu décides. Rien n'est publié sans ton « oui ».

## Les mises à jour
Quand une nouveauté sort, ton tableau de bord affiche « Une mise à jour du kit est disponible » : clique « Mettre à jour ». Ou écris « mets à jour le kit ». Tes fichiers à toi (profil, clé Instagram, voix, style, vidéos, scripts, carrousels) ne bougent jamais. Ce qui change : `NOUVEAUTES.md`.

## Le tableau de bord
Tes résultats en images : ton bilan Instagram, ton calendrier, tes scripts (avec un mode prompteur pour te filmer), tes vidéos montées, tes carrousels et ta publication.
- Écris « ouvre le tableau de bord ». Sur Mac, tu peux aussi aller directement sur http://localhost:8765 (mets-le en favori).
- En secours : double-clique `tableau-de-bord.command` (Mac) / `tableau-de-bord.bat` (Windows).
- Pour le débrancher : `tableau.py --desactiver`.
- Il se met à jour dès qu'un agent termine.
- Chaque bouton envoie la demande à ton équipe dans le chat en bas de la page : tu n'as rien à copier. Tu peux aussi y écrire ce que tu veux.
- Pour monter une vidéo : dépose-la dans l'onglet Montages.
- Tout reste sur ton ordinateur (adresse : http://localhost:8765).

## Licence
Creator Skills est visible ici pour simplifier l'installation, mais son usage est réservé aux acheteurs : voir `LICENCE.md`. Les éléments d'autres auteurs (polices, outils) sont listés dans `TIERS.md`.
