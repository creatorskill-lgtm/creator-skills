#!/usr/bin/env python3
"""Le Publieur, partout d'un coup (Creator Skills) : Instagram + LinkedIn, TikTok, YouTube Shorts.
UN essai, UN récapitulatif, UN « oui », UN code. Il lance publier.py, linkedin.py et tiktok_youtube.py tels quels :
mêmes contrôles, mêmes règles. Seulement avec Zernio (tous les comptes reliés au même Zernio).

PAR DÉFAUT C'EST UN ESSAI : rien n'est publié.
  python partout.py --video reel.mp4 --legende legende.txt --texte-linkedin linkedin.txt --tiktok --youtube --titre-youtube "Titre"
     Instagram à son meilleur créneau, chaque réseau au sien, avec la même vidéo.
  --texte-linkedin linkedin.txt   ajoute LinkedIn (son propre texte, jamais la légende Instagram)
  --tiktok                        ajoute TikTok (avec la légende, ou --legende-tiktok son texte à lui)
  --youtube                       ajoute YouTube Shorts (--titre-youtube le titre ; la description = la légende)
  --a "AAAA-MM-JJ HH:MM"          Instagram à cette heure-là (sinon son meilleur créneau)
  --a-linkedin / --a-tiktok / --a-youtube "AAAA-MM-JJ HH:MM"   ce réseau à cette heure-là
  --maintenant                    tous tout de suite
  --linkedin-texte-seul           LinkedIn sans la vidéo (texte seul)
  --lien-linkedin https://...     un lien en 1er commentaire LinkedIn
  ... --publier --code XXXX       publie pour de vrai (code de l'essai, après le « oui »)
"""
import hashlib, os, re, subprocess, sys

ICI = os.path.dirname(os.path.abspath(__file__))


def arg(nom):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv and sys.argv.index(nom) + 1 < len(sys.argv) else None


def commandes():
    """[(nom, commande d'essai)], Instagram toujours en 1er."""
    video, leg, txt = arg("--video"), arg("--legende"), arg("--texte-linkedin")
    autres = txt or "--tiktok" in sys.argv or "--youtube" in sys.argv
    if not (video and leg and autres):
        sys.exit("Il manque un morceau. Exemple : python partout.py --video reel.mp4 --legende legende.txt --texte-linkedin linkedin.txt --tiktok --youtube")
    for f in (video, leg, txt, arg("--legende-tiktok")):
        if f and not os.path.isfile(f): sys.exit(f"Je ne trouve pas ce fichier : {f}")
    if txt:
        try:
            a, b = (open(f, encoding="utf-8").read().strip() for f in (leg, txt))
            if a == b: sys.exit("La légende Instagram et le post LinkedIn sont identiques : écris un vrai post LinkedIn (on y lit au lieu de regarder).")
        except UnicodeDecodeError: sys.exit("Un des textes n'est pas en UTF-8.")
    py = sys.executable
    out = [("Instagram", [py, os.path.join(ICI, "publier.py"), "--video", video, "--legende", leg], "--a")]
    if txt:
        li = [py, os.path.join(ICI, "linkedin.py"), "--texte", txt]
        if "--linkedin-texte-seul" not in sys.argv: li += ["--video", video]
        if arg("--lien-linkedin"): li += ["--lien", arg("--lien-linkedin")]
        out.append(("LinkedIn", li, "--a-linkedin"))
    if "--tiktok" in sys.argv:
        out.append(("TikTok", [py, os.path.join(ICI, "tiktok_youtube.py"), "--sur", "tiktok", "--video", video, "--legende", arg("--legende-tiktok") or leg], "--a-tiktok"))
    if "--youtube" in sys.argv:
        yt = [py, os.path.join(ICI, "tiktok_youtube.py"), "--sur", "youtube", "--video", video, "--legende", leg]
        if arg("--titre-youtube"): yt += ["--titre", arg("--titre-youtube")]
        out.append(("YouTube", yt, "--a-youtube"))
    for _, cmd, opt in out:
        if "--maintenant" in sys.argv: cmd.append("--maintenant")
        elif arg(opt): cmd += ["--a", arg(opt)]
    return [(n, c) for n, c, _ in out]


def liste(noms):
    return noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1]


def lancer(cmd):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run(cmd, cwd=ICI, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return r.returncode, (r.stdout + r.stderr).strip()


def code_de(sortie):
    m = re.search(r"Code de cet essai : (\w+)", sortie)
    return m.group(1) if m else None


def essais(montrer=True):
    cmds = commandes()
    res = [(n, c, *lancer(c)) for n, c in cmds]
    if montrer:
        print("\n\n".join(f"=== {n.upper()} ===\n{sortie}" for n, _, _, sortie in res) + "\n")
    if any(rc for _, _, rc, _ in res):
        sys.exit("Un des essais a un problème (voir au-dessus) : corrige-le, puis relance l'essai.")
    codes = [(n, code_de(sortie)) for n, _, _, sortie in res]
    manque = [n for n, c in codes if not c]
    if manque:
        return None, None, f"Pas de code commun : {liste(manque)} pas encore relié{'s' if len(manque) > 1 else ''} à Zernio (tableau de bord, menu « Instagram »)."
    if "relié par Zernio" not in res[0][3]:
        return None, None, "Pas de code commun : Instagram passe par l'ancienne clé Meta. Publie chaque réseau séparément (publier.py, puis les autres)."
    commun = hashlib.sha256(("partout|" + "|".join(c for _, c in codes)).encode()).hexdigest()[:4].upper()
    return [(n, c + ["--publier", "--code", code]) for (n, c, _, _), (_, code) in zip(res, codes)], commun, None


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    pour_de_vrai = "--publier" in sys.argv
    if pour_de_vrai and not arg("--code"):
        sys.exit("Pour publier, il faut le code de l'essai : --code XXXX (fais d'abord l'essai, montre-le, attends le « oui »).")
    a_publier, commun, pb = essais(montrer=not pour_de_vrai)
    if not pour_de_vrai:
        if pb: print(pb); print("OK : essai terminé, rien n'a été publié."); return
        print(f"OK : essai {' + '.join(n for n, _ in a_publier)} terminé, rien n'a été publié. Code commun de cet essai : {commun}")
        print(f"Pour publier partout, après ton « oui » : même commande + --publier --code {commun}")
        return
    if pb: sys.exit(pb)
    if arg("--code").upper() != commun:
        sys.exit("Le code ne correspond pas : la vidéo, un texte ou une heure a changé depuis l'essai. Refais l'essai et redemande le « oui ».")
    noms = [n for n, _ in a_publier]
    print(f"PUBLICATION POUR DE VRAI, dans cet ordre : {', '.join(noms)}.")
    (n0, c0), rate, partis = a_publier[0], [], []
    rc, s = lancer(c0)
    print(f"=== {n0.upper()} ===\n" + s)
    if rc: sys.exit(f"Instagram n'est pas parti, alors je n'ai RIEN envoyé sur {liste(noms[1:])} non plus. Corrige, refais l'essai, redemande le « oui ».")
    partis.append(n0)
    for n, c in a_publier[1:]:
        rc, s = lancer(c)
        print(f"\n=== {n.upper()} ===\n" + s)
        (rate if rc else partis).append(n)
    if rate:
        sys.exit(f"{liste(partis)} {'sont bien partis' if len(partis) > 1 else 'est bien programmé'}, mais {liste(rate)} a eu un problème (voir au-dessus). "
                 "Corrige, puis refais seulement ce réseau (nouvel essai, nouveau « oui »).")
    print(f"\nOK : {liste(partis)} sont partis chez Zernio. Tout est noté dans publications.md.")


if __name__ == "__main__":
    main()
