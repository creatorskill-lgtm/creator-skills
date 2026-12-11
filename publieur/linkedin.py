#!/usr/bin/env python3
"""Le Publieur, côté LinkedIn (Creator Skills) : un post texte, avec ou sans vidéo, PDF (carrousel) ou images.
Passe par Zernio, comme Instagram : Zernio publie à l'heure prévue depuis ses serveurs, ton ordi peut être éteint.
Marche sur Mac et Windows, rien à installer à part Python.

PAR DÉFAUT C'EST UN ESSAI : tout est vérifié (texte, fichier, heure, compte LinkedIn), mais RIEN n'est publié.
Pour publier pour de vrai : --publier --code XXXX (le code de l'essai), et seulement après le « oui » écrit de la personne.

  python linkedin.py --creneau                                       -> une bonne heure pour LinkedIn
  python linkedin.py --texte linkedin.txt                            -> essai d'un post texte, à la bonne heure
  python linkedin.py --texte linkedin.txt --video reel.mp4           -> avec la vidéo (10 min au plus)
  python linkedin.py --texte linkedin.txt --pdf carrousel.pdf --titre "5 erreurs de prix"   -> avec le carrousel en PDF
  python linkedin.py --texte linkedin.txt --images a.png b.png       -> avec des images (20 au plus)
  --a "2026-12-15 08:30" : cette heure-là · --maintenant : tout de suite · --lien https://... : en 1er commentaire
  ... --publier --code AB12                                          -> programme pour de vrai

Règles LinkedIn (doc Zernio, lue le 11/12/2026 : https://docs.zernio.com/platforms/linkedin/posts.md) :
3 000 caractères au plus · UN seul type de média par post (1 vidéo, ou 1 PDF, ou des images) ·
LinkedIn refuse un texte déjà publié, même des semaines après.
"""
import hashlib, os, re, sys
from datetime import datetime, timedelta

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI)); sys.path.insert(0, ICI)
import zernio as ZERNIO
from publier import JOURS, MOTS_GAINS, lire_heure

MAX = 3000
AVANT_VOIR_PLUS = 210          # ce que LinkedIn montre avant « … voir plus » (environ 2 lignes sur téléphone)
MOTS_INTERDITS = ["découvre", "je te montre", "dans ce post", "—", "plongeons", "révolutionn", "game changer", "🚀"]


def conseil_perso():
    """Le meilleur moment trouvé par l'Analyste sur SES posts LinkedIn (../analyste/donnees-linkedin.json), s'il y en a un."""
    try:
        import json
        c = json.load(open(os.path.join(os.path.dirname(ICI), "analyste", "donnees-linkedin.json"), encoding="utf-8")).get("conseil")
        h, m = (int(x) for x in c["heure"].split(":"))
        return (None if c.get("jour") is None else int(c["jour"])), h, m, c["pourquoi"]
    except Exception:
        return None


def creneau(maintenant=None):
    """Ses chiffres LinkedIn d'abord (l'Analyste). Sinon : mardi, mercredi ou jeudi à 8h30, avant la journée de travail."""
    maintenant = maintenant or datetime.now()
    perso = conseil_perso()
    if perso:
        jour, h, m, pourquoi = perso
        d = maintenant.replace(hour=h, minute=m, second=0, microsecond=0)
        for _ in range(9):
            if d >= maintenant + timedelta(minutes=15) and (d.weekday() == jour if jour is not None else d.weekday() in (1, 2, 3)): break
            d += timedelta(days=1)
        return d, pourquoi
    d = maintenant.replace(hour=8, minute=30, second=0, microsecond=0)
    for _ in range(9):
        if d >= maintenant + timedelta(minutes=15) and d.weekday() in (1, 2, 3): break
        d += timedelta(days=1)
    return d, ("Repère courant sur LinkedIn, pas encore tes chiffres : en semaine (mardi, mercredi, jeudi), "
               "tôt le matin, quand les gens ouvrent LinkedIn avant de travailler.")


def lire_texte(chemin):
    try: t = open(chemin, encoding="utf-8").read().replace("\r\n", "\n").strip()
    except OSError: sys.exit(f"Je ne trouve pas le texte : {chemin}")
    if not t: sys.exit("Le texte du post est vide.")
    alertes, bas = [], t.lower()
    if len(t) > MAX: sys.exit(f"Le post fait {len(t)} caractères : LinkedIn en accepte {MAX} au plus. Raccourcis-le.")
    debut = t[:AVANT_VOIR_PLUS]
    if "\n\n" not in debut and len(t) > AVANT_VOIR_PLUS:
        alertes.append(f"Les {AVANT_VOIR_PLUS} premiers caractères sont un seul bloc : coupe après l'accroche (ligne vide), c'est ce qu'on voit avant « voir plus ».")
    l1 = t.splitlines()[0]
    if len(l1) > 140: alertes.append(f"1re ligne de {len(l1)} caractères : vise 140 au plus, c'est l'accroche.")
    for m in MOTS_INTERDITS:
        if m in bas: alertes.append(f"« {m} » est interdit dans le post.")
    for r in MOTS_GAINS:
        if re.search(r, bas): alertes.append(f"Promesse de gains repérée (« {re.search(r, bas).group(0)} ») : interdit.")
    if len(re.findall(r"(?<!\w)#\w+", t)) > 3: alertes.append("Plus de 3 hashtags : 3 au plus sur LinkedIn.")
    if re.search(r"https?://", t): alertes.append("Un lien dans le texte : mets-le plutôt en 1er commentaire (--lien).")
    emojis = len(re.findall("[\U0001F300-\U0001FAFF☀-➿]", t))
    if emojis > 3: alertes.append(f"{emojis} emojis : 3 au plus.")
    return t, alertes


def medias():
    """Les fichiers joints : 1 vidéo, ou 1 PDF, ou des images. Jamais mélangés (règle LinkedIn)."""
    out = []
    if "--video" in sys.argv: out.append(arg("--video"))
    if "--pdf" in sys.argv: out.append(arg("--pdf"))
    if "--images" in sys.argv:
        i = sys.argv.index("--images") + 1
        while i < len(sys.argv) and not sys.argv[i].startswith("--"): out.append(sys.argv[i]); i += 1
    for m in out:
        if not m or not os.path.isfile(m): sys.exit(f"Je ne trouve pas ce fichier : {m}")
        if not ZERNIO.sorte_media(m): sys.exit(f"Format pas accepté par LinkedIn ici : {os.path.basename(m)} (mp4, mov, pdf, png, jpg).")
    sortes = {ZERNIO.sorte_media(m) for m in out}
    if len(sortes) > 1: sys.exit("LinkedIn accepte UN seul type de média par post : une vidéo, OU un PDF, OU des images.")
    if "video" in sortes and len(out) > 1: sys.exit("Une seule vidéo par post LinkedIn.")
    if "document" in sortes and len(out) > 1: sys.exit("Un seul PDF par post LinkedIn.")
    if len(out) > 20: sys.exit("20 images au plus par post LinkedIn.")
    for m in out:
        mo = os.path.getsize(m) / 1e6
        s = ZERNIO.sorte_media(m)
        if s == "image" and mo > 8: sys.exit(f"{os.path.basename(m)} fait {mo:.0f} Mo : 8 Mo au plus par image sur LinkedIn.")
        if s == "document" and mo > 100: sys.exit(f"{os.path.basename(m)} fait {mo:.0f} Mo : 100 Mo au plus pour un PDF sur LinkedIn.")
    return out


def code_ok(texte, fichiers, quand, lien):
    """Code de 4 lettres lié à CE texte, CES fichiers, CETTE heure. Change si un seul détail change."""
    heure = "maintenant" if quand is None else quand.strftime("%Y-%m-%d %H:%M")
    f = "|".join(f"{os.path.abspath(m)}:{os.path.getsize(m)}:{int(os.path.getmtime(m))}" for m in fichiers)
    return hashlib.sha256(f"linkedin|{texte}|{f}|{heure}|{lien or ''}".encode("utf-8")).hexdigest()[:4].upper()


def noter(texte, fichiers, lien):
    p = os.path.join(ICI, "publications.md")
    neuf = not os.path.exists(p)
    with open(p, "a", encoding="utf-8") as f:
        if neuf: f.write("# Mes publications\n\n| Date | Vidéo | 1re ligne de la légende | Lien |\n|---|---|---|---|\n")
        quoi = "LinkedIn" + (f" · {os.path.basename(fichiers[0])}" if fichiers else " · texte")
        f.write(f"| {datetime.now():%Y-%m-%d %H:%M} | {quoi} | {texte.splitlines()[0][:80].replace('|', '/')} | {lien or '-'} |\n")


def arg(nom):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv and sys.argv.index(nom) + 1 < len(sys.argv) else None


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    if "--creneau" in sys.argv:
        q, pourquoi = creneau()
        print(f"Bon moment pour LinkedIn : {JOURS[q.weekday()]} {q:%d/%m/%Y à %H:%M} (heure de ton ordi).\n{pourquoi}")
        return
    if not arg("--texte"): sys.exit("Il manque le texte du post. Exemple : python linkedin.py --texte linkedin.txt")
    pour_de_vrai = "--publier" in sys.argv and "--essai" not in sys.argv
    if pour_de_vrai and not arg("--code"):
        sys.exit("Pour publier, il faut le code de l'essai : --code XXXX (fais d'abord l'essai, montre-le, attends le « oui »).")
    texte, alertes = lire_texte(arg("--texte"))
    fichiers, lien, titre = medias(), arg("--lien"), arg("--titre")
    if any(ZERNIO.sorte_media(m) == "document" for m in fichiers) and not titre:
        titre = os.path.splitext(os.path.basename(fichiers[0]))[0].replace("-", " ")
        alertes.append(f"Pas de --titre pour le PDF : LinkedIn affichera « {titre} ». Donne un vrai titre court.")
    if "--maintenant" in sys.argv: quand, pourquoi = None, "Tout de suite."
    elif arg("--a"):
        quand, pourquoi = lire_heure(arg("--a")), "L'heure que tu as choisie."
        if quand < datetime.now(): sys.exit(f"Le {quand:%d/%m à %H:%M} est déjà passé : choisis une heure future, ou --maintenant.")
    else: quand, pourquoi = creneau()

    print("ESSAI : rien ne sera publié." if not pour_de_vrai else "PUBLICATION POUR DE VRAI.")
    print(f"- Post LinkedIn : {len(texte)} caractères" + (f" · {len(fichiers)} fichier(s) : " + ", ".join(os.path.basename(m) for m in fichiers) if fichiers else " · texte seul"))
    if titre and fichiers: print(f"- Titre du PDF : {titre}")
    if lien: print(f"- 1er commentaire : {lien}")
    print(f"- Heure : {'maintenant' if quand is None else f'{JOURS[quand.weekday()]} {quand:%d/%m/%Y à %H:%M} (heure de ton ordi)'}")
    print(f"  Pourquoi : {pourquoi}")
    print("- Texte :\n" + "\n".join("    " + l for l in texte.splitlines()))
    for a in alertes: print(f"! {a}")

    if not ZERNIO.cle():
        if pour_de_vrai: sys.exit("Il manque ta clé Zernio : dans le tableau de bord, menu « Instagram », suis les étapes.")
        print("- LinkedIn : pas encore relié. Tableau de bord > menu « Instagram » > LinkedIn (Zernio).")
        print("OK : essai terminé, rien n'a été publié."); return
    try: compte = ZERNIO.compte_linkedin()
    except RuntimeError as e: sys.exit(f"Problème : {e}")
    print(f"- LinkedIn : {compte['nom']}, relié par Zernio, droit de publier OK.")
    code = code_ok(texte, fichiers, quand, lien)
    if not pour_de_vrai:
        print(f"OK : essai terminé, rien n'a été publié. Code de cet essai : {code}")
        print(f"Pour publier, après ton « oui » : même commande + --publier --code {code}")
        if quand is not None: print("À savoir : Zernio publiera tout seul à l'heure prévue, ton ordi peut être éteint.")
        return
    if arg("--code").upper() != code:
        sys.exit("Le code ne correspond pas : le texte, un fichier ou l'heure a changé depuis l'essai. Refais l'essai et redemande le « oui ».")
    if quand is not None and quand < datetime.now() + timedelta(minutes=2): quand = None
    if fichiers: print("J'envoie le fichier chez Zernio…")
    try:
        post = ZERNIO.programmer_linkedin(texte, fichiers, quand, compte, titre, lien)
        if quand is None:
            print("Zernio publie sur LinkedIn (1 à 5 minutes)…")
            statut, url, erreur = ZERNIO.attendre_publication(post.get("id"), plateforme="linkedin")
            if statut == "failed": sys.exit(f"Problème : LinkedIn a refusé la publication. {erreur or ''}".strip())
            noter(texte, fichiers, url or "en cours (voir zernio.com)")
            print(f"PUBLIÉ : {url or 'en cours chez Zernio, le lien arrive dans quelques minutes'}. Noté dans publications.md.")
        else:
            noter(texte, fichiers, f"programmé le {quand:%d/%m à %H:%M} (Zernio)")
            print(f"PROGRAMMÉ : Zernio publiera sur LinkedIn le {JOURS[quand.weekday()]} {quand:%d/%m à %H:%M}. Ton ordi peut être éteint. Noté dans publications.md.")
    except RuntimeError as e:
        sys.exit(f"Problème : {e}")


if __name__ == "__main__":
    main()
