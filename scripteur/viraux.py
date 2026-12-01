#!/usr/bin/env python3
"""Le Scripteur : trouve des vidéos courtes qui ont EXPLOSÉ dans ta niche, et les transcrit (gratuit).
Marche sur Mac et Windows. YouTube Shorts via yt-dlp, Whisper sur ton ordi.

  python viraux.py "premier client freelance" "prix graphiste"   -> cherche les Shorts qui cartonnent sur ces mots
  python viraux.py --lien <lien TikTok / Instagram / YouTube> ...  -> prend TES liens de vidéos virales
  python viraux.py --bibliotheque                                 -> la bibliothèque du kit (sans internet)
  python viraux.py --demo                                         -> essai : bibliothèque du kit, sans internet
  Options : --max 5 (vidéos gardées), --vues 20000 (vues minimum), --langue fr

Un viral = beaucoup de vues ET bien plus que d'habitude sur sa chaîne (le « multiplicateur » :
vues de la vidéo / vues médianes des Shorts de la chaîne). x5 = 5 fois mieux que d'habitude.

Sortie : viraux/AAAA-MM-JJ-nom.txt (texte + vues + multiplicateur + nombre de mots), viraux/index.md,
et rappelle la longueur à viser (150 à 200 mots).
Pas d'internet ou YouTube qui bloque : il le dit en une phrase et montre la bibliothèque du kit.
"""
import re, statistics, sys, urllib.parse
from datetime import date
from pathlib import Path

from commun import ICI, Probleme, _Muet, console_utf8, est_lien, fourchette, nom_propre, recuperer_et_transcrire

DOSSIER = ICI / "viraux"
BIBLIO = ICI / "bibliotheque-viraux"
SHORT_MAX = 90          # secondes : au-delà, ce n'est plus un format court
PAR_MOT = 30            # résultats de recherche lus par mot-clé
CHAINES = 8             # chaînes fouillées par mot-clé


def _ydl(extra=None):
    import yt_dlp
    o = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "socket_timeout": 20, "logger": _Muet(),
         "extractor_args": {"youtube": {"lang": ["fr"]}}}
    o.update(extra or {})
    return yt_dlp.YoutubeDL(o)


def _reseau(e):
    m = str(e).lower()
    return any(k in m for k in ("getaddrinfo", "name resolution", "network is unreachable", "timed out", "connection",
                                "nodename", "proxy", "urlopen error", "temporary failure"))


def chercher(mot):
    """Les chaînes qui parlent de ce mot-clé (recherche YouTube), puis leurs Shorts avec les vues."""
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(mot)
    with _ydl({"playlistend": PAR_MOT}) as y:
        d = y.extract_info(url, download=False) or {}
    chaines = []
    for e in d.get("entries") or []:
        cid = e.get("channel_id") or e.get("uploader_id") or e.get("uploader_url")
        if cid and cid not in chaines: chaines.append(cid)
    out = []
    for cid in chaines[:CHAINES]:
        out += shorts_chaine(cid)
    return out


def url_chaine(cid):
    if cid.startswith("http"): return cid.rstrip("/")
    if cid.startswith("@"): return f"https://www.youtube.com/{cid}"
    return f"https://www.youtube.com/channel/{cid}"


def shorts_chaine(cid):
    """Les 60 derniers Shorts d'une chaîne, avec leurs vues et la médiane de la chaîne."""
    try:
        with _ydl({"playlistend": 60}) as y:
            d = y.extract_info(url_chaine(cid) + "/shorts", download=False) or {}
    except Exception as e:
        if _reseau(e): raise
        return []
    es = [e for e in d.get("entries") or [] if e.get("id") and e.get("view_count")]
    if len(es) < 5: return []
    med = int(statistics.median(e["view_count"] for e in es))
    nom = d.get("channel") or d.get("uploader") or (d.get("title") or "?").replace(" - Shorts", "")
    return [{"id": e["id"], "url": f"https://www.youtube.com/shorts/{e['id']}", "titre": e.get("title") or "",
             "chaine": nom, "chaine_id": cid, "vues": int(e["view_count"]), "duree": int(e.get("duration") or 0),
             "mediane": med, "mult": e["view_count"] / max(med, 1)} for e in es]


_medianes = {}


def mediane_chaine(cid):
    """Vues médianes des 30 derniers Shorts de la chaîne (None si inconnu)."""
    if not cid: return None
    if cid not in _medianes:
        try:
            with _ydl({"playlistend": 30}) as y:
                d = y.extract_info(url_chaine(cid) + "/shorts", download=False) or {}
            v = [e.get("view_count") for e in d.get("entries") or [] if e.get("view_count")]
            _medianes[cid] = int(statistics.median(v)) if len(v) >= 5 else None
        except Exception:
            _medianes[cid] = None
    return _medianes[cid]


def infos_lien(lien):
    """Vues et chaîne d'un lien donné par la personne (TikTok, Instagram, YouTube), sans rien télécharger."""
    try:
        with _ydl({"extract_flat": False, "noplaylist": True}) as y:
            d = y.extract_info(lien, download=False) or {}
    except Exception as e:
        if _reseau(e): raise Probleme("pas d'internet")
        d = {}
    return {"id": d.get("id") or nom_propre(lien), "url": lien, "titre": d.get("title") or "",
            "chaine": d.get("channel") or d.get("uploader") or "?", "chaine_id": d.get("channel_id"),
            "vues": int(d.get("view_count") or 0), "duree": int(d.get("duration") or 0)}


VIDES = {"comment", "pourquoi", "avoir", "faire", "quand", "votre", "notre", "cette", "entre", "toutes", "après", "avant",
         "trouver", "premier", "premiers", "première", "gagner", "conseil", "conseils", "astuce", "astuces", "meilleur"}


def racines(mots):
    """Les débuts de mots (5 lettres) des mots-clés : sert à garder les vidéos qui parlent VRAIMENT de la niche."""
    r = set()
    for m in mots:
        for w in re.findall(r"[a-zàâäçéèêëîïôöùûüœ]+", m.lower()):
            if len(w) >= 5 and w not in VIDES: r.add(nom_propre(w)[:5])
    return r


def parle_de(texte, rac, mini=1):
    """Vrai si le texte cite les mots de la niche au moins « mini » fois."""
    mots = [nom_propre(w)[:5] for w in re.findall(r"[a-zàâäçéèêëîïôöùûüœ]+", texte.lower()) if len(w) >= 5]
    return sum(1 for m in mots if m in rac) >= mini


def enregistrer(v, texte, langue):
    DOSSIER.mkdir(exist_ok=True)
    nb = len(texte.split())
    mult = f"x{v['mult']:.1f}" if v.get("mult") else "inconnu"
    med = f"{v['mediane']:,}".replace(",", " ") if v.get("mediane") else "inconnue"
    duree = f"{v['duree']} s" if v.get("duree") else "?"
    chemin = DOSSIER / f"{date.today().isoformat()}-{nom_propre(v['titre'] or v['id'], 35)}.txt"
    chemin.write_text(
        f"Source : {v['url']}\nTitre : {v['titre']}\nChaîne : {v['chaine']}\n"
        f"Vues : {v['vues']:,}\n".replace(",", " ")
        + f"Médiane de la chaîne : {med}\nMultiplicateur : {mult}\nDurée : {duree}\n"
        f"Mots : {nb}\nLangue : {langue}\n\n{texte}\n", encoding="utf-8")
    return chemin, nb


def lire_entete(f):
    """Les infos du haut d'un fichier viral (viraux/*.txt ou bibliotheque-viraux/*.md)."""
    t = f.read_text(encoding="utf-8")
    def champ(nom):
        m = re.search(rf"^[-*\s]*{nom}\s*:\s*(.+)$", t, re.M | re.I)
        return m.group(1).strip() if m else ""
    mots = re.sub(r"\D", "", champ("Mots").split("(")[0]) or "0"
    acc = champ(r"Accroche[^:]*")
    return {"fichier": f, "source": champ("Source"), "vues": champ("Vues"), "mult": champ("Multiplicateur"),
            "mots": int(mots), "titre": champ("Titre") or (t.splitlines()[0].lstrip("# ").strip() if t else f.stem),
            "type": champ("Type"), "accroche": acc, "bon": champ("Bon pour")}


def montrer(fichiers, titre):
    infos = [lire_entete(f) for f in fichiers]
    print(titre)
    for i in infos:
        rel = i["fichier"].relative_to(ICI).as_posix()
        extra = f" · {i['type']}" if i["type"] else ""
        vues = i["vues"].split("(")[0].strip()
        print(f"- {rel} · {vues} vues · {i['mult'] or '?'} · {i['mots']} mots{extra}")
        if i["accroche"]: print(f"    accroche : {i['accroche']}")
        if i["bon"]: print(f"    bon pour : {i['bon']}")
    mots = [i["mots"] for i in infos if i["mots"]]
    if mots:
        bas, haut, med = fourchette(mots)
        print(f"\nLongueur à viser : {bas} à {haut} mots (environ 1 minute). Les viraux en font {med} (médiane) : "
              "tu reprends leur structure, et tu remplis avec des temps vrais de son histoire.")
    return infos


def bibliotheque(raison=None):
    fichiers = sorted(f for f in BIBLIO.glob("*.md") if f.name.lower() not in ("index.md", "lisezmoi.md"))
    if raison: print(f"{raison} : je prends la bibliothèque du kit à la place.\n")
    if not fichiers:
        sys.exit("Problème : la bibliothèque du kit est vide (dossier bibliotheque-viraux/).")
    montrer(fichiers, f"BIBLIOTHÈQUE ({len(fichiers)} viraux, structure analysée, sans les textes) :")
    print("Lis les 2 ou 3 fiches les plus proches de ton histoire avant d'écrire.")


def ecrire_index():
    fichiers = sorted(DOSSIER.glob("*.txt"))
    lignes = ["# Viraux trouvés (textes gardés sur ton ordi, jamais publiés)", ""]
    for f in fichiers:
        i = lire_entete(f)
        lignes.append(f"- {f.name} · {i['vues']} vues · {i['mult']} · {i['mots']} mots · {i['source']}")
    (DOSSIER / "index.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")


def main():
    console_utf8()
    argv = sys.argv[1:]
    def option(nom, defaut, conv=str):
        if nom in argv:
            i = argv.index(nom)
            if i + 1 >= len(argv): sys.exit(f"Problème : après {nom}, mets une valeur.")
            val = conv(argv[i + 1]); del argv[i:i + 2]; return val
        return defaut
    maxi = option("--max", 5, int)
    vues_min = option("--vues", 20000, int)
    langue = option("--langue", "fr")
    if "--demo" in argv or "--bibliotheque" in argv:
        bibliotheque("Essai sans internet" if "--demo" in argv else None)
        return
    liens = []
    if "--lien" in argv:
        i = argv.index("--lien"); liens = argv[i + 1:]; argv = argv[:i]
    mots = [a for a in argv if a.strip()]
    if not mots and not liens:
        sys.exit("Donne-moi 1 à 3 mots-clés de ta niche (ex. python viraux.py \"premier client freelance\"), "
                 "ou --lien <liens>, ou --bibliotheque.")
    try:
        import yt_dlp  # noqa
    except ImportError:
        bibliotheque("Il manque yt-dlp (python -m pip install -r requirements.txt)")
        return
    candidats = []
    try:
        for m in mots:
            print(f"Je cherche les Shorts qui cartonnent sur « {m} »…", flush=True)
            candidats += chercher(m)
        for l in liens:
            if not est_lien(l): sys.exit(f"Problème : « {l} » n'est pas un lien (il doit commencer par https://).")
            candidats.append(dict(infos_lien(l), donne=True))
    except Probleme:
        bibliotheque("Pas d'internet"); return
    except Exception as e:
        bibliotheque("Pas d'internet" if _reseau(e) else "YouTube ne répond pas à la recherche"); return
    vus, uniques = set(), []
    for c in candidats:
        if c["id"] not in vus: vus.add(c["id"]); uniques.append(c)
    gardes = [c for c in uniques if c.get("donne") or c["vues"] >= vues_min]
    if not gardes:
        bibliotheque(f"Aucun Short à plus de {vues_min:,} vues sur ces mots-clés".replace(",", " ")
                     + " (essaie des mots plus larges, ex. « freelance » au lieu de « freelance graphiste Lyon »)")
        return
    print(f"{len(gardes)} vidéos à plus de {vues_min:,} vues. Je compare chacune à sa chaîne…".replace(",", " "), flush=True)
    for c in gardes:
        if "mult" not in c:
            c["mediane"] = mediane_chaine(c.get("chaine_id"))
            c["mult"] = c["vues"] / c["mediane"] if c.get("mediane") else None
    # Les liens donnés d'abord, puis les titres qui parlent de la niche, puis les plus gros multiplicateurs.
    rac = racines(mots)
    gardes.sort(key=lambda c: (not c.get("donne"), not parle_de(c["titre"], rac), -(c["mult"] or 0), -c["vues"]))
    chaines, faits, rates = set(), [], 0
    for c in gardes:
        if len(faits) >= maxi: break
        if not c.get("donne") and c.get("chaine_id") in chaines: continue
        if not c.get("donne") and c["mult"] is not None and c["mult"] < 1.5: continue   # pas mieux que d'habitude
        # 30/11 : petite chaîne + vues énormes = presque toujours une pub payée (vues achetées), pas un vrai viral.
        if not c.get("donne") and c.get("mediane") and c["mediane"] < 3000 and (c["mult"] or 0) > 150: continue
        print(f"Je transcris « {c['titre'][:60]} » ({c['vues']:,} vues)…".replace(",", " "), flush=True)
        try:
            _, texte, lg = recuperer_et_transcrire(c["url"], None, minutes=2)
        except Probleme as e:
            print(f"  passée : {e}"); rates += 1
            if any(k in str(e) for k in ("ffmpeg", "faster-whisper", "Whisper", "trop vieux")):
                bibliotheque(f"Je ne peux pas transcrire ({e})"); return
            continue
        if langue and lg != langue:
            print(f"  passée : elle n'est pas en « {langue} » ({lg})"); continue
        if not c.get("donne") and re.search(r"avec le code|code promo|mois offert|en partenariat|sponsoris|#ad\b|#pub\b", texte.lower()):
            print("  passée : c'est une pub payée (vues achetées)"); continue
        if not c.get("donne") and rac and not (parle_de(c["titre"], rac) or parle_de(texte, rac, 2)):
            print("  passée : elle ne parle pas de ta niche"); continue
        chemin, nb = enregistrer(c, texte, lg)
        chaines.add(c.get("chaine_id")); faits.append(chemin)
    if not faits:
        bibliotheque("Aucun viral transcrit (vidéos bloquées ou pas dans ta langue)"); return
    ecrire_index()
    print()
    montrer(faits, f"VIRAUX TROUVÉS ({len(faits)}), textes dans viraux/ :")
    print("Lis-les en entier, puis découpe la structure de chacun (AGENTS.md, étape 2).")


if __name__ == "__main__":
    main()
