#!/usr/bin/env python3
"""Le Publieur, côté TikTok et YouTube Shorts (Creator Skills) : la vidéo montée + un texte.
Passe par Zernio, comme Instagram : Zernio publie à l'heure prévue depuis ses serveurs, ton ordi peut être éteint.
Marche sur Mac et Windows, rien à installer à part Python.

PAR DÉFAUT C'EST UN ESSAI : tout est vérifié (vidéo, texte, heure, compte), mais RIEN n'est publié.
Pour publier pour de vrai : --publier --code XXXX (le code de l'essai), et seulement après le « oui » écrit de la personne.

  python tiktok_youtube.py --sur tiktok  --video reel.mp4 --legende legende.txt
  python tiktok_youtube.py --sur youtube --video reel.mp4 --legende legende.txt --titre "Le titre du Short"
  --a "2026-12-15 18:30" : cette heure-là · --maintenant : tout de suite
  --prive : visible seulement par toi (pour tester) · --brouillon (TikTok) : arrive dans ta boîte TikTok, tu finis dans l'appli
  ... --publier --code AB12                                                    -> programme pour de vrai

Règles (doc Zernio lue le 11/12/2026 : https://docs.zernio.com/platforms/tiktok/posts.md et /platforms/youtube/posts.md) :
TikTok : vidéo de 3 s à 10 min, verticale, texte de 2 200 caractères au plus. TikTok exige que la personne ait VU la vidéo
et donné son accord : c'est le récapitulatif + son « oui ».
YouTube : un Short = vidéo verticale (ou carrée) de 3 min au plus. Titre de 100 caractères au plus ; la description = la légende.
"""
import hashlib, os, re, sys
from datetime import datetime, timedelta

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI)); sys.path.insert(0, ICI)
import zernio as ZERNIO
from publier import JOURS, MOTS_GAINS, MOTS_INTERDITS, creneau as creneau_instagram, lire_heure, verifier_video

NOMS = {"tiktok": "TikTok", "youtube": "YouTube"}
QUI_VOIT = {"PUBLIC_TO_EVERYONE": "tout le monde", "MUTUAL_FOLLOW_FRIENDS": "tes amis (abonnés mutuels)",
            "FOLLOWER_OF_CREATOR": "tes abonnés", "SELF_ONLY": "toi seul", "public": "tout le monde", "private": "toi seul", "unlisted": "ceux qui ont le lien"}


def arg(nom):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv and sys.argv.index(nom) + 1 < len(sys.argv) else None


def creneau(reseau, maintenant=None):
    """Pas encore de chiffres TikTok ni YouTube dans le kit : on prend le meilleur créneau Instagram (mêmes personnes qui scrollent le soir)."""
    q, pourquoi = creneau_instagram(maintenant)
    return q, f"Pas encore tes chiffres {NOMS[reseau]} : je prends ton meilleur créneau Instagram. " + pourquoi


def lire_texte(chemin, reseau):
    try: t = open(chemin, encoding="utf-8-sig").read().replace("\r\n", "\n").strip()
    except OSError: sys.exit(f"Je ne trouve pas le texte : {chemin}")
    if not t and reseau == "tiktok": sys.exit("Le texte est vide : écris la légende, puis relance.")
    alertes, bas = [], t.lower()
    if len(t) > (2200 if reseau == "tiktok" else 5000):
        sys.exit(f"Le texte fait {len(t)} caractères : {NOMS[reseau]} en accepte {2200 if reseau == 'tiktok' else 5000} au plus.")
    if "<" in t or ">" in t:
        if reseau == "youtube": sys.exit("YouTube refuse les signes < et > dans la description : retire-les.")
    for m in MOTS_INTERDITS:
        if m in bas: alertes.append(f"« {m} » est interdit dans la légende.")
    for r in MOTS_GAINS:
        if re.search(r, bas): alertes.append(f"Promesse de gains repérée (« {re.search(r, bas).group(0)} ») : interdit.")
    n_hash = len(re.findall(r"(?<!\w)#\w", t))
    if n_hash > 5: alertes.append(f"{n_hash} hashtags : 5 au plus ({NOMS[reseau]} en montre peu, et trop fait spam).")
    return t, alertes


def titre_youtube(texte):
    t = arg("--titre")
    alertes = []
    if not t:
        t = (texte.splitlines() or ["Ma vidéo"])[0]
        alertes.append("Pas de --titre : YouTube prendra la 1re ligne de la légende. Un vrai titre court marche mieux.")
    t = re.sub(r"\s+", " ", t).strip()
    if "<" in t or ">" in t: sys.exit("YouTube refuse les signes < et > dans le titre : retire-les.")
    if len(t) > 100: sys.exit(f"Le titre fait {len(t)} caractères : YouTube en accepte 100 au plus.")
    if len(t) > 60: alertes.append(f"Titre de {len(t)} caractères : sur un Short, 60 au plus se lisent en entier.")
    return t, alertes


def reglages_tiktok(compte):
    """Qui peut voir + commentaires / duo / collage, d'après ce que TikTok permet à CE compte."""
    lim = ZERNIO.limites_tiktok(compte["id"])
    permis = [p.get("value") for p in lim.get("privacyLevels") or [] if p.get("value")]
    voulu = "SELF_ONLY" if "--prive" in sys.argv else "PUBLIC_TO_EVERYONE"
    if permis and voulu not in permis: sys.exit(f"TikTok ne permet pas « {QUI_VOIT.get(voulu, voulu)} » sur ce compte. Possible : " + ", ".join(QUI_VOIT.get(p, p) for p in permis))
    inter = ((lim.get("postingLimits") or {}).get("interactionSettings")) or {}
    ok = lambda k: (inter.get(k) or {}).get("enabled", True) is not False   # coupé dans l'appli TikTok = on ne peut pas l'ouvrir
    opts = {"privacyLevel": voulu, "allowComment": ok("allow_comment"), "allowDuet": ok("allow_duet"), "allowStitch": ok("allow_stitch")}
    if "--brouillon" in sys.argv: opts["draft"] = True
    duree_max = (lim.get("postingLimits") or {}).get("maxVideoDurationSec")
    return opts, duree_max, lim.get("canPostMore", True)


def code_ok(reseau, video, texte, quand, extra):
    st = os.stat(video)
    heure = "maintenant" if quand is None else quand.strftime("%Y-%m-%d %H:%M")
    cle = f"{reseau}|{os.path.abspath(video)}|{st.st_size}|{int(st.st_mtime)}|{texte}|{heure}|{extra}"
    return hashlib.sha256(cle.encode("utf-8")).hexdigest()[:4].upper()


def noter(reseau, video, texte, lien):
    p = os.path.join(ICI, "publications.md")
    neuf = not os.path.exists(p)
    with open(p, "a", encoding="utf-8") as f:
        if neuf: f.write("# Mes publications\n\n| Date | Vidéo | 1re ligne de la légende | Lien |\n|---|---|---|---|\n")
        l1 = (texte.splitlines() or [""])[0][:80].replace("|", "/")
        f.write(f"| {datetime.now():%Y-%m-%d %H:%M} | {NOMS[reseau]} · {os.path.basename(video)} | {l1} | {lien or '-'} |\n")


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    reseau = (arg("--sur") or "").lower()
    if reseau not in NOMS: sys.exit("Dis sur quel réseau : --sur tiktok ou --sur youtube")
    if "--creneau" in sys.argv:
        q, pourquoi = creneau(reseau)
        print(f"Bon moment pour {NOMS[reseau]} : {JOURS[q.weekday()]} {q:%d/%m/%Y à %H:%M} (heure de ton ordi).\n{pourquoi}")
        return
    video, leg = arg("--video"), arg("--legende")
    if not (video and leg): sys.exit(f"Il manque un morceau. Exemple : python tiktok_youtube.py --sur {reseau} --video reel.mp4 --legende legende.txt")
    pour_de_vrai = "--publier" in sys.argv and "--essai" not in sys.argv
    if pour_de_vrai and not arg("--code"):
        sys.exit("Pour publier, il faut le code de l'essai : --code XXXX (fais d'abord l'essai, montre-le, attends le « oui »).")
    info = verifier_video(video)
    texte, alertes = lire_texte(leg, reseau)
    duree, l, h = info.get("duree_s"), info.get("largeur"), info.get("hauteur")
    if duree is not None and duree < 3 and reseau == "tiktok": sys.exit("La vidéo fait moins de 3 secondes : TikTok la refuse.")
    if l and h and l > h: alertes.append("Vidéo horizontale : sur TikTok et en Short, une vidéo verticale (9:16) marche bien mieux.")
    titre = None
    if reseau == "youtube":
        titre, a = titre_youtube(texte); alertes += a
        if (duree and duree > 180) or (l and h and l > h):
            alertes.append("Plus de 3 minutes ou horizontale : YouTube la publiera comme vidéo normale, pas comme Short.")
    if "--maintenant" in sys.argv: quand, pourquoi = None, "Tout de suite."
    elif arg("--a"):
        quand, pourquoi = lire_heure(arg("--a")), "L'heure que tu as choisie."
        if quand < datetime.now(): sys.exit(f"Le {quand:%d/%m à %H:%M} est déjà passé : choisis une heure future, ou --maintenant.")
    else: quand, pourquoi = creneau(reseau)

    print("ESSAI : rien ne sera publié." if not pour_de_vrai else "PUBLICATION POUR DE VRAI.")
    print(f"- {NOMS[reseau]} : {os.path.basename(video)}" + (f" · {duree} s" if duree else "") + f" · {info['taille_mo']} Mo")
    if titre: print(f"- Titre : {titre}")
    print(f"- Heure : {'maintenant' if quand is None else f'{JOURS[quand.weekday()]} {quand:%d/%m/%Y à %H:%M} (heure de ton ordi)'}")
    print(f"  Pourquoi : {pourquoi}")
    print("- Texte :\n" + "\n".join("    " + x for x in texte.splitlines()))

    if not ZERNIO.cle():
        for a in alertes: print(f"! {a}")
        if pour_de_vrai: sys.exit("Il manque ta clé Zernio : dans le tableau de bord, menu « Instagram », suis les étapes.")
        print(f"- {NOMS[reseau]} : pas encore relié. Tableau de bord > menu « Instagram » > {NOMS[reseau]} (Zernio).")
        print("OK : essai terminé, rien n'a été publié."); return
    try: compte = ZERNIO.compte_reseau(reseau)
    except RuntimeError as e: sys.exit(f"Problème : {e}")
    if reseau == "tiktok":
        opts, duree_max, peut = reglages_tiktok(compte)
        if duree and duree_max and duree > duree_max: sys.exit(f"La vidéo fait {duree:.0f} s : TikTok en accepte {duree_max:.0f} au plus sur ton compte.")
        if not peut: alertes.append("TikTok dit que ton compte ne peut plus publier aujourd'hui : Zernio le publiera dès que possible.")
        oui = lambda b: "oui" if b else "non (coupé dans ton appli TikTok)"
        print(f"- Qui peut voir : {QUI_VOIT[opts['privacyLevel']]} · Commentaires : {oui(opts['allowComment'])} · Duo : {oui(opts['allowDuet'])} · Collage : {oui(opts['allowStitch'])}")
        if opts.get("draft"): print("- Brouillon : la vidéo arrive dans ta boîte TikTok, tu la publies toi-même dans l'appli.")
    else:
        opts = {"title": titre, "visibility": "private" if "--prive" in sys.argv else "public"}
        print(f"- Qui peut voir : {QUI_VOIT[opts['visibility']]}")
    for a in alertes: print(f"! {a}")
    print(f"- {NOMS[reseau]} : {compte['nom']}, relié par Zernio, droit de publier OK.")
    code = code_ok(reseau, video, texte, quand, "|".join(f"{k}={v}" for k, v in sorted(opts.items())))
    if not pour_de_vrai:
        print(f"OK : essai terminé, rien n'a été publié. Code de cet essai : {code}")
        print(f"Pour publier, après ton « oui » : même commande + --publier --code {code}")
        if quand is not None: print("À savoir : Zernio publiera tout seul à l'heure prévue, ton ordi peut être éteint.")
        return
    if arg("--code").upper() != code:
        sys.exit("Le code ne correspond pas : la vidéo, le texte, un réglage ou l'heure a changé depuis l'essai. Refais l'essai et redemande le « oui ».")
    if quand is not None and quand < datetime.now() + timedelta(minutes=2): quand = None
    print("J'envoie la vidéo chez Zernio…")
    try:
        post = ZERNIO.programmer_video(reseau, video, texte, quand, compte, opts)
        if quand is None:
            print(f"Zernio publie sur {NOMS[reseau]} (1 à 5 minutes)…")
            statut, url, erreur = ZERNIO.attendre_publication(post.get("id") or post.get("_id"), plateforme=reseau)
            if statut == "failed": sys.exit(f"Problème : {NOMS[reseau]} a refusé la publication. {ZERNIO.traduire(erreur) or ''}".strip())
            noter(reseau, video, texte, url or "en cours (voir zernio.com)")
            print(f"PUBLIÉ : {url or 'en cours chez Zernio, le lien arrive dans quelques minutes'}. Noté dans publications.md.")
        else:
            noter(reseau, video, texte, f"programmé le {quand:%d/%m à %H:%M} (Zernio)")
            print(f"PROGRAMMÉ : Zernio publiera sur {NOMS[reseau]} le {JOURS[quand.weekday()]} {quand:%d/%m à %H:%M}. Ton ordi peut être éteint. Noté dans publications.md.")
    except RuntimeError as e:
        sys.exit(f"Problème : {e}")


if __name__ == "__main__":
    main()
