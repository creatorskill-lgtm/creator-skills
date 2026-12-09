# L'Analyste : ton compte Instagram analysé + ton calendrier, gratuit

Marche sur Mac et Windows. Gratuit : ChatGPT gratuit + l'API officielle d'Instagram.

## 1. Installer
Rien à faire ici : l'installation du kit installe tout (voir le `LISEZMOI.md` à la racine du kit).

## 2. Essayer tout de suite (sans compte)
Dans Codex (dossier du kit), écris :
> Fais-moi l'essai avec les données d'exemple.

## 3. Brancher Instagram (5 minutes, une seule fois)
Le plus simple : dans ton tableau de bord, menu **Instagram**. Une page te guide pas à pas (5 minutes, gratuit) :
1. Passe ton Instagram en compte pro (créateur ou entreprise).
2. Crée un compte gratuit sur https://zernio.com (gratuit jusqu'à 2 comptes reliés).
3. Sur Zernio : Connections → New connection → Instagram.
4. Sur Zernio : API keys → Create API key → copie la clé (elle commence par `sk_`).
5. Colle-la dans le tableau de bord, case « Colle ta clé ici ». Il vérifie et l'enregistre pour toi.

Ne colle jamais cette clé dans le chat.
Juste après la connexion, Zernio met jusqu'à 1 heure à récupérer tes anciens posts.
(L'ancienne clé Meta `IG_TOKEN` marche encore si tu l'avais déjà.)

## 4. Utiliser
Dans ce dossier : `codex`, puis :
> Analyse mon compte et fais mon calendrier.

Tu reçois : un bilan en quelques lignes, `rapport.md` (tous tes chiffres) et `calendrier.md` (tes 14 prochains jours).
