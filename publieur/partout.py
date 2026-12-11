#!/usr/bin/env python3
"""Le Publieur, Instagram ET LinkedIn d'un coup (Creator Skills) : UN essai, UN récapitulatif, UN « oui », UN code.
Il lance publier.py (Instagram) et linkedin.py (LinkedIn) tels quels : mêmes contrôles, mêmes règles.
Seulement avec Zernio (les deux comptes reliés au même Zernio).

PAR DÉFAUT C'EST UN ESSAI : rien n'est publié.
  python partout.py --video reel.mp4 --legende legende.txt --texte-linkedin linkedin.txt
     Instagram à son meilleur créneau, LinkedIn au sien, avec la même vidéo.
  --a "AAAA-MM-JJ HH:MM"          Instagram à cette heure-là (sinon son meilleur créneau)
  --a-linkedin "AAAA-MM-JJ HH:MM" LinkedIn à cette heure-là (sinon son meilleur créneau)
  --maintenant                    les deux tout de suite
  --linkedin-texte-seul           LinkedIn sans la vidéo (texte seul)
  --lien-linkedin https://...     un lien en 1er commentaire LinkedIn
  ... --publier --code XXXX       publie les deux pour de vrai (code de l'essai, après le « oui »)
"""
import hashlib, os, re, subprocess, sys

ICI = os.path.dirname(os.path.abspath(__file__))


def arg(nom):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv and sys.argv.index(nom) + 1 < len(sys.argv) else None


def commandes():
    video, leg, txt = arg("--video"), arg("--legende"), arg("--texte-linkedin")
    if not (video and leg and txt):
        sys.exit("Il manque un morceau. Exemple : python partout.py --video reel.mp4 --legende legende.txt --texte-linkedin linkedin.txt")
    for f in (video, leg, txt):
        if not os.path.isfile(f): sys.exit(f"Je ne trouve pas ce fichier : {f}")
    try:
        a, b = (open(f, encoding="utf-8").read().strip() for f in (leg, txt))
        if a == b: sys.exit("La légende Instagram et le post LinkedIn sont identiques : écris un vrai post LinkedIn (on y lit au lieu de regarder).")
    except UnicodeDecodeError: sys.exit("Un des textes n'est pas en UTF-8.")
    ig = [sys.executable, os.path.join(ICI, "publier.py"), "--video", video, "--legende", leg]
    li = [sys.executable, os.path.join(ICI, "linkedin.py"), "--texte", txt]
    if "--linkedin-texte-seul" not in sys.argv: li += ["--video", video]
    if arg("--lien-linkedin"): li += ["--lien", arg("--lien-linkedin")]
    if "--maintenant" in sys.argv:
        ig.append("--maintenant"); li.append("--maintenant")
    else:
        if arg("--a"): ig += ["--a", arg("--a")]
        if arg("--a-linkedin"): li += ["--a", arg("--a-linkedin")]
    return ig, li


def lancer(cmd):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run(cmd, cwd=ICI, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return r.returncode, (r.stdout + r.stderr).strip()


def code_de(sortie):
    m = re.search(r"Code de cet essai : (\w+)", sortie)
    return m.group(1) if m else None


def essais(montrer=True):
    ig, li = commandes()
    (rc1, s1), (rc2, s2) = lancer(ig), lancer(li)
    if montrer:
        print("=== INSTAGRAM ===\n" + s1 + "\n\n=== LINKEDIN ===\n" + s2 + "\n")
    if rc1 or rc2:
        sys.exit("Un des deux essais a un problème (voir au-dessus) : corrige-le, puis relance l'essai.")
    c1, c2 = code_de(s1), code_de(s2)
    if not (c1 and c2):
        manque = " et ".join(n for n, c in (("Instagram", c1), ("LinkedIn", c2)) if not c)
        relie = "reliés" if not (c1 or c2) else "relié"
        return ig, li, None, f"Pas de code commun : {manque} pas encore {relie} à Zernio (tableau de bord, menu « Instagram »)."
    if "relié par Zernio" not in s1:
        return ig, li, None, "Pas de code commun : Instagram passe par l'ancienne clé Meta. Publie Instagram et LinkedIn séparément (publier.py, puis linkedin.py)."
    commun = hashlib.sha256(f"partout|{c1}|{c2}".encode()).hexdigest()[:4].upper()
    return ig + ["--publier", "--code", c1], li + ["--publier", "--code", c2], commun, None


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    pour_de_vrai = "--publier" in sys.argv
    if pour_de_vrai and not arg("--code"):
        sys.exit("Pour publier, il faut le code de l'essai : --code XXXX (fais d'abord l'essai, montre-le, attends le « oui »).")
    ig, li, commun, pb = essais(montrer=not pour_de_vrai)
    if not pour_de_vrai:
        if pb: print(pb); print("OK : essai terminé, rien n'a été publié."); return
        print(f"OK : essai Instagram + LinkedIn terminé, rien n'a été publié. Code commun de cet essai : {commun}")
        print(f"Pour publier les deux, après ton « oui » : même commande + --publier --code {commun}")
        return
    if pb: sys.exit(pb)
    if arg("--code").upper() != commun:
        sys.exit("Le code ne correspond pas : la vidéo, un texte ou une heure a changé depuis l'essai. Refais l'essai et redemande le « oui ».")
    print("PUBLICATION POUR DE VRAI, Instagram puis LinkedIn.")
    rc, s = lancer(ig)
    print("=== INSTAGRAM ===\n" + s)
    if rc: sys.exit("Instagram n'est pas parti, alors je n'ai RIEN envoyé sur LinkedIn non plus. Corrige, refais l'essai, redemande le « oui ».")
    rc, s = lancer(li)
    print("\n=== LINKEDIN ===\n" + s)
    if rc: sys.exit("Instagram est bien programmé, mais LinkedIn a eu un problème (voir au-dessus). Corrige, puis publie LinkedIn seul avec linkedin.py (nouvel essai, nouveau « oui »).")
    print("\nOK : Instagram et LinkedIn sont partis chez Zernio. Tout est noté dans publications.md.")


if __name__ == "__main__":
    main()
