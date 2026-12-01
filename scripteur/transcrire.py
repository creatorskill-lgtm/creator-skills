#!/usr/bin/env python3
"""Le Scripteur : transcrit une vidéo mot pour mot (la tienne ou celle d'un autre créateur, pour la reprendre).
Marche sur Mac et Windows. Gratuit : Whisper tourne sur ton ordi.

  python transcrire.py <lien ou fichier>        -> lien Instagram, TikTok, YouTube, ou fichier vidéo de ton ordi
  python transcrire.py <lien> --langue en       -> si tu connais la langue (sinon trouvée seule)
  python transcrire.py --demo                   -> essai sans rien installer, sur exemple/video-a-reprendre.txt

Sortie : le texte entier à l'écran + un fichier dans transcriptions/AAAA-MM-JJ-nom.txt
"""
import sys
from datetime import date

from commun import ICI, Probleme, console_utf8, est_lien, recuperer_et_transcrire

DOSSIER = ICI / "transcriptions"


def main():
    console_utf8()
    argv = sys.argv[1:]
    langue = None
    if "--langue" in argv:
        i = argv.index("--langue")
        if i + 1 >= len(argv): sys.exit("Problème : après --langue, mets la langue (ex. --langue en).")
        langue = argv[i + 1]; del argv[i:i + 2]
    if "--demo" in argv:
        f = ICI / "exemple" / "video-a-reprendre.txt"
        lignes = f.read_text(encoding="utf-8").strip().split("\n")
        source = lignes[0].replace("Source :", "").strip()
        nom, texte, lg = "exemple-video-a-reprendre", "\n".join(l for l in lignes[1:] if l.strip()), "fr"
    else:
        if not argv:
            sys.exit("Donne-moi un lien de vidéo ou un fichier. Pour un essai : python transcrire.py --demo")
        source = argv[0]
        print(f"Je transcris {source if est_lien(source) else source.split('/')[-1]}…", flush=True)
        try:
            nom, texte, lg = recuperer_et_transcrire(source, langue)
        except Probleme as e:
            sys.exit(f"Problème : {e}.")
    DOSSIER.mkdir(exist_ok=True)
    chemin = DOSSIER / f"{date.today().isoformat()}-{nom}.txt"
    chemin.write_text(f"Source : {source}\nLangue : {lg}\n\n{texte}\n", encoding="utf-8")
    print()
    print(texte)
    print(f"\n[{len(texte.split())} mots · langue : {lg} · rangé dans transcriptions/{chemin.name}]")


if __name__ == "__main__":
    main()
