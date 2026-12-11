#!/bin/bash
# Double-clique ce fichier pour installer Creator Skills (Mac). Il télécharge et lance l'installeur officiel du kit.
curl -fsSL https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/installer/mac.sh -o /tmp/creator-skills-installer.sh \
  && bash /tmp/creator-skills-installer.sh
[ $? -ne 0 ] && { printf "\nPas d'internet ? Vérifie ta connexion, puis double-clique à nouveau.\nAppuie sur Entrée pour fermer."; read -r _; }
