# Le Publieur : ta légende, ta meilleure heure, ton reel publié sur Instagram, gratuit

Marche sur Mac et Windows. Gratuit : ChatGPT (via Codex) + l'API officielle d'Instagram. Pas de Metricool, pas de Buffer, rien à payer.
Rien ne part sans ton « oui » écrit dans le chat.

## 1. Installer (déjà fait si tu as L'Analyste)
Même installation que L'Analyste : Python, Node, puis Codex (`npm install -g @openai/codex`, lance `codex`, « Sign in with ChatGPT »).
Garde ce dossier `publieur` à côté du dossier `analyste` : Le Publieur lit ses chiffres pour choisir ton heure.

## 2. Essayer tout de suite (rien n'est publié)
Dans le Terminal (Mac) ou PowerShell (Windows), va dans ce dossier, tape `codex`, puis écris :
> Fais un essai avec ma vidéo <glisse ta vidéo ici> et la légende d'exemple.

Le Publieur vérifie tout (vidéo, légende, heure) et ne publie rien.

## 3. Brancher Instagram (15 minutes si tu as déjà la clé de L'Analyste)
Le Publieur reprend la clé de L'Analyste (le fichier `.env` du dossier `analyste`). Il lui faut juste UN droit en plus : publier.
1. Retourne sur ton app : https://developers.facebook.com/apps (la même que pour L'Analyste).
2. Ajoute le droit `instagram_business_content_publish` (en plus de `instagram_business_basic`), comme dans le guide officiel ci-dessous.
3. Génère une nouvelle clé (« access token ») pour ton compte, avec ce droit. Guide officiel :
   https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login
4. Ouvre le fichier `.env` du dossier `analyste` et remplace l'ancienne clé après `IG_TOKEN=`. Les deux agents s'en servent.
   (Tu peux aussi mettre un `.env` dans ce dossier : renomme `env.exemple` en `.env`. Il passe avant celui de L'Analyste.)
Ne colle jamais cette clé dans le chat.
Pour vérifier : demande un essai. La ligne « Instagram : compte @toi, droit de publier OK » = c'est branché.
- « clé expirée ou fausse » : refais une clé (étape 3).
- « il manque le droit de publier » : l'étape 2 n'est pas faite.
Une clé « longue durée » marche 60 jours, puis on la refait.

## 4. Utiliser
Pour publier, Codex doit avoir le droit d'aller sur internet (il le coupe par défaut). Dans ce dossier, lance-le comme ça :
`codex -c sandbox_workspace_write.network_access=true`
Puis écris :
> Publie mon dernier reel.

Codex écrit la légende, choisit l'heure, fait un essai, puis te montre : la vidéo, la légende, l'heure. Tu réponds **oui**, ou tu dis quoi changer.
Le « oui » est lié à un code : si la légende, l'heure ou la vidéo change ensuite, rien ne part sans un nouvel essai et un nouveau « oui ».

**À une heure précise** : l'API d'Instagram ne sait pas programmer. Le Publieur attend donc l'heure, puis publie.
Codex te donne une ligne à coller dans une NOUVELLE fenêtre de Terminal (PowerShell sur Windows). Colle-la, Entrée.
Laisse cette fenêtre ouverte, l'ordi allumé, branché et connecté jusqu'à l'heure. L'écran peut s'éteindre, l'ordi ne s'endort pas tout seul. Ordi fermé = rien ne part.
Si tu préfères : choisis « maintenant ».

Tes publications sont notées dans `publications.md`.

## 5. Si Instagram refuse l'envoi
La doc de Meta dit que l'envoi direct d'une vidéo depuis ton ordi est prévu pour un autre type d'app (« Facebook Login for Business »). Avec la clé Instagram, ça n'a pas encore été testé en vrai.
Si Le Publieur dit « Instagram refuse l'envoi direct avec ce type de clé », deux solutions :
- Le plus simple : publie ce reel à la main dans l'appli Instagram. La légende est dans `legende.txt`, prête à copier.
- Si ta vidéo est déjà en ligne sur un lien public qui finit par `.mp4` : dis à Codex « publie avec ce lien ». Il ajoute `--lien` (c'est la façon prévue par Meta pour ce type de clé).

## TikTok et YouTube
Pour l'instant, publie-les à la main (même vidéo, même légende) : leurs API gratuites demandent une validation de ton app par TikTok et Google avant de pouvoir publier.
