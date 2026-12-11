#!/usr/bin/env python3
"""Le Scripteur : transcrit l'enregistrement d'un call (client, prospect, coaching) pour en tirer des posts.
Marche sur Mac et Windows. Gratuit : Whisper tourne sur ton ordi, le son ne part nulle part.

  python call.py calls/<fichier audio ou vidéo>     -> écrit calls/<même nom>.txt (le texte du call)

Compte environ 1 minute de calcul pour 4 minutes de call.
"""
import sys

from commun import Probleme, console_utf8, transcrire_fichier
from pathlib import Path


def main():
    console_utf8()
    if len(sys.argv) < 2: sys.exit("Donne-moi le fichier du call : python call.py calls/<fichier>")
    son = Path(sys.argv[1]).expanduser()
    sortie = son.with_suffix(".txt")
    if sortie.exists():
        print(f"Déjà transcrit : {sortie.name} ({len(sortie.read_text(encoding='utf-8').split())} mots)"); return
    print(f"Je transcris le call {son.name} sur ton ordi (environ 1 minute pour 4 minutes de call)…", flush=True)
    try:
        texte, lg = transcrire_fichier(son)
    except Probleme as e:
        sys.exit(f"Problème : {e}.")
    sortie.write_text(texte + "\n", encoding="utf-8")
    print(f"[{len(texte.split())} mots · langue : {lg} · rangé dans calls/{sortie.name}]")


if __name__ == "__main__":
    main()
