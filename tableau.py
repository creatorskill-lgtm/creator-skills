"""Le tableau de bord de Creator Skills : ce que font tes 5 agents, en images, dans ton navigateur.

Double-clique `tableau-de-bord.command` (Mac) ou `tableau-de-bord.bat` (Windows).
Ou : python tableau.py --ouvrir      (python3 sur Mac)
Rien ne sort de ton ordinateur : la page tourne en local, sur http://localhost:8765.
À la demande (ne tourne que quand tu t'en sers) : python tableau.py --activer   (retirer : --desactiver)
Essai automatique : python tableau.py --essai
"""
import json, mimetypes, os, re, shutil, socket, statistics, subprocess, sys, threading, time, webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ICI = Path(__file__).resolve().parent
PAGE = ICI / "tableau" / "index.html"
PORT = int(os.environ.get("CREATOR_SKILLS_PORT", "8765"))
MEDIAS = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".m4v", ".ttf"}
VIDEOS = {".mp4", ".mov", ".m4v"}
SONS_CALL = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".opus", ".flac", ".webm", ".mp4", ".mov", ".m4v"}   # un call enregistré (Zoom, Meet, téléphone)


def lire(p, defaut=""):
    try: return Path(p).read_text(encoding="utf-8")
    except Exception: return defaut


def lire_json(p, defaut=None):
    try: return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception: return defaut


def rel(p): return Path(p).resolve().relative_to(ICI).as_posix()


def tableau_md(texte):
    """Premier tableau Markdown d'un texte -> liste de dicts."""
    lignes = [l.strip() for l in texte.splitlines() if l.strip().startswith("|")]
    if len(lignes) < 2: return []
    cases = lambda l: [c.strip() for c in l.strip("|").split("|")]
    tete = cases(lignes[0])
    return [dict(zip(tete, cases(l))) for l in lignes[2:]]


def section_md(texte, titre):
    m = re.search(rf"^##+ {re.escape(titre)}.*?$\n(.*?)(?=^##? |\Z)", texte, re.M | re.S)
    return m.group(1).strip() if m else ""


def puces(texte): return [l.strip()[2:].strip() for l in texte.splitlines() if l.strip().startswith("- ")]


# ------------------------------------------------------------------ ce que chaque agent a produit
def analyste():
    d = ICI / "analyste"
    donnees = lire_json(d / "donnees.json", {}) or {}
    posts = [p for p in donnees.get("posts", []) if isinstance(p, dict)]
    vues = [p["views"] for p in posts if isinstance(p.get("views"), (int, float))]
    mediane = statistics.median(vues) if vues else None
    for p in posts:
        p["x"] = round(p["views"] / mediane, 2) if mediane and isinstance(p.get("views"), (int, float)) else None
        p["image"] = p.get("thumbnail_url") or (p.get("media_url") if p.get("type") == "IMAGE" else None)
    posts.sort(key=lambda p: p.get("timestamp") or "", reverse=True)
    rapport = lire(d / "rapport.md")
    bilan = puces(re.split(r"\n\s*\n", section_md(rapport, "Bilan"))[0])  # le premier bloc de puces = le bilan écrit
    moments = section_md(rapport, "Meilleurs moments")
    cal = lire(d / "calendrier.md")
    mesure = [l for l in cal.splitlines() if l.strip() and not l.strip().startswith("|")]
    # les 30 derniers jours, pour les cartes de chiffres
    limite = time.time() - 30 * 86400
    def quand(p):
        try: return datetime.strptime((p.get("timestamp") or "")[:19], "%Y-%m-%dT%H:%M:%S").timestamp()
        except ValueError: return 0
    recents = [p for p in posts if quand(p) >= limite]
    somme = lambda k: sum(p.get(k) or 0 for p in recents)
    mois = {"posts": len(recents), **{k: somme(k) for k in ("views", "likes", "comments", "saves", "shares")}}
    portee = sum(p.get("reach") or 0 for p in recents)
    mois["enreg_100"] = round(100 * mois["saves"] / portee, 1) if portee else None
    return {"profil": donnees.get("profil") or {}, "posts": posts, "mediane": mediane, "bilan": bilan, "mois": mois,
            "par_jour": donnees.get("par_jour") or [], "par_heure": donnees.get("par_heure") or [], "par_format": donnees.get("par_format") or [],
            "rythme": donnees.get("posts_par_semaine"), "lu_le": donnees.get("lu_le"), "aucun_post": bool(donnees.get("aucun_post")),
            "lecons": lire_json(d / "lecons.json", None), "actualisation": CHIFFRES.etat(),
            "moments": puces(moments), "calendrier": tableau_md(cal), "mesure": mesure[-1] if mesure else "",
            "a_rapport": bool(rapport), "a_profil": (d / "profil.md").exists()}


def cercles(c):
    """Les 3 cercles d'une création (voir AGENTS.md) : {"niche", "compte", "style"}, ou None."""
    if not isinstance(c, dict): return None
    out = {k: str(c.get(k) or "").strip()[:220] for k in ("niche", "compte", "style")}
    return out if any(out.values()) else None


def cercles_md(t):
    """La partie « ## Les 3 cercles » d'un script : « - Niche : … », « - Ton compte : … », « - Ton style : … »."""
    c = {}
    for l in section_md(t, "Les 3 cercles").splitlines():
        m = re.match(r"\s*[-*]\s*(Niche|Ton compte|Compte|Ton style|Style)\s*:\s*(.+)", l, re.I)
        if m: c[{"niche": "niche", "ton compte": "compte", "compte": "compte", "ton style": "style", "style": "style"}[m.group(1).lower()]] = m.group(2)
    return cercles(c)


def scripteur():
    d = ICI / "scripteur"
    scripts = []
    for f in sorted((d / "scripts").glob("*.md"), reverse=True):
        t = lire(f)
        titre = next((l[2:].strip() for l in t.splitlines() if l.startswith("# ")), f.stem)
        corps = section_md(t, "Script")
        juge = lire(f.with_suffix(".juge.txt"))
        note = re.search(r"(\d+(?:[.,]\d)?)\s*/\s*10", juge)
        scripts.append({"fichier": rel(f), "titre": titre, "date": f.stem[:10] if re.match(r"\d{4}-\d\d-\d\d", f.stem) else "",
                        "script": corps, "accroches": [re.sub(r"^\d+\.\s*", "", l) for l in section_md(t, "Autres accroches").splitlines() if l.strip()],
                        "source": section_md(t, "D'où vient le sujet"), "note": note.group(1) if note else None,
                        "mots": len(corps.split()), "cercles": cercles_md(t)})
    return {"scripts": scripts, "voix": lire(d / "voix.md"), "fiche_voix": fiche_voix(d), "a_profil": (d / "profil.md").exists()}


def fiche_voix(d):
    """Ta voix, en clair : les chiffres calculés par voix.py (voix-transcriptions.md) + ce que le Scripteur a retenu (voix.md)."""
    t, v = lire(d / "voix-transcriptions.md"), lire(d / "voix.md")
    if not v.strip() or v.lstrip().startswith("(EXEMPLE)"): return None
    nb = lambda motif: (lambda m: m.group(1).replace(",", ".") if m else None)(re.search(motif, t))
    section = lambda txt, debut: next((section_md(txt, x) for x in [l[3:].strip() for l in txt.splitlines() if l.startswith("## ")] if x.lower().startswith(debut)), "")
    guillemets = lambda txt: [x.strip() for x in re.findall(r"«\s*([^»]{2,140}?)\s*»", txt)]
    tics = [(m.group(1), int(m.group(2))) for m in re.finditer(r"«\s*([^»]+?)\s*»\s*:\s*(\d+)\s*fois", section(v, "ses tics") or section(t, "tes petits mots"))]
    expr = [(m.group(1), int(m.group(2))) for m in re.finditer(r"«\s*([^»]+?)\s*»\s*:\s*(\d+)\s*fois", section(t, "tes expressions"))]
    vid = re.search(r"(\d+) vidéos? · (\d+) mots", t)
    return {"videos": int(vid.group(1)) if vid else None, "mots": int(vid.group(2)) if vid else None,
            "mots_phrase": nb(r"Longueur moyenne d'une phrase : ([\d.,]+)"), "courtes": nb(r"Phrases courtes \(8 mots ou moins\) : (\d+)"),
            "tu": nb(r"« tu » et ses formes : (\d+)"), "vous": nb(r"« vous » et ses formes : (\d+)"),
            "tics": tics[:6], "expressions": expr[:8], "mots_a_soi": guillemets(section(v, "ses mots"))[:10],
            "phrases": guillemets(section(v, "10 phrases"))[:6], "jamais": section(v, "ce qu").strip()[:300]}


def strategie():
    """Ta stratégie (strategie.json, écrit par ton équipe) : client idéal, thématiques, problèmes, angles, accroches."""
    d = lire_json(ICI / "strategie.json", None)
    return d if isinstance(d, dict) and d.get("accroches") is not None else None


def notes():
    """Note ton post : les notes sur 100 (scripteur/notes/*.json), la plus récente d'abord."""
    out = []
    for f in sorted((ICI / "scripteur" / "notes").glob("*.json"), reverse=True)[:20]:
        n = lire_json(f, None)
        if not isinstance(n, dict) or n.get("note") is None: continue
        n["texte"] = lire(ICI / str(n.get("fichier", ""))) if n.get("fichier") and ".." not in str(n.get("fichier")) else ""
        out.append(n)
    attente = [f.name for f in (ICI / "scripteur" / "notes").glob("a-noter-*.txt") if not f.with_name(f.name[8:-4] + ".json").exists()]
    return {"liste": out, "en_attente": len(attente)}


def a_noter(texte):
    """Le texte collé dans « Note ton post » : écrit dans un fichier, l'équipe reçoit juste son chemin."""
    texte = str(texte or "").replace("\r\n", "\n").strip()
    if len(texte) < 20: raise ValueError("Colle un texte un peu plus long (ton script, ta légende ou ton carrousel).")
    d = ICI / "scripteur" / "notes"; d.mkdir(parents=True, exist_ok=True)
    f = d / f"a-noter-{time.strftime('%Y-%m-%d-%H%M%S')}.txt"
    f.write_text(texte[:8000], encoding="utf-8")
    return rel(f)


CALLS = ICI / "scripteur" / "calls"


def calls():
    """Tes calls en posts : ce que l'équipe a tiré de chaque call (scripteur/calls/*.json), le plus récent d'abord."""
    out = []
    for f in sorted(CALLS.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:30] if CALLS.exists() else []:
        c = lire_json(f, None)
        if isinstance(c, dict) and isinstance(c.get("posts"), list): c["id"] = f.stem; out.append(c)
    faits = {f.stem for f in CALLS.glob("*.json")} if CALLS.exists() else set()
    attente = [f.name for f in CALLS.glob("*") if f.suffix.lower() in SONS_CALL | {".txt"} and f.stem not in faits
               and not (f.suffix == ".txt" and any(f.with_suffix(e).exists() for e in SONS_CALL))] if CALLS.exists() else []
    return {"liste": out, "en_attente": len(attente)}


def call_colle(texte):
    """La transcription collée dans « Mes calls » : écrite dans un fichier, l'équipe reçoit juste son chemin."""
    texte = str(texte or "").replace("\r\n", "\n").strip()
    if len(texte.split()) < 80: raise ValueError("Colle la transcription entière de ton call (au moins quelques minutes de conversation).")
    CALLS.mkdir(parents=True, exist_ok=True)
    f = CALLS / f"call-{time.strftime('%Y-%m-%d-%H%M%S')}.txt"
    f.write_text(texte[:400000], encoding="utf-8")
    return rel(f)


def monteur():
    d = ICI / "monteur" / "clips"
    clips = []
    for c in sorted([x for x in d.glob("*") if x.is_dir()], key=lambda x: x.stat().st_mtime, reverse=True) if d.exists() else []:
        final = c / "final.mp4"
        m = lire_json(c / "montage.json", {}) or {}
        titre = re.sub(r"\*\*|\|", " ", m.get("titre") or c.name).replace("  ", " ").strip()
        lignes = [l[0] if isinstance(l, list) else str(l) for l in m.get("lignes", [])]
        clips.append({"nom": c.name, "video": rel(final) if final.exists() else None,
                      "apercu": rel(c / "apercu.jpg") if (c / "apercu.jpg").exists() else None, "titre": titre,
                      "sous_titres": " ".join(lignes), "reprises": m.get("reprises", []),
                      "duree": round(m["fin"] - m["debut"], 1) if isinstance(m.get("fin"), (int, float)) and isinstance(m.get("debut"), (int, float)) else None,
                      "date": datetime.fromtimestamp(c.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                      "pret": final.exists(), "cercles": cercles(lire_json(c / "cercles.json", None))})
    return {"clips": clips}


def carrousel():
    d = ICI / "carrousel" / "carrousels"
    out = []
    for c in sorted([x for x in d.glob("*") if x.is_dir()], key=lambda x: x.stat().st_mtime, reverse=True) if d.exists() else []:
        slides = [rel(s) for s in sorted(c.glob("slide-*.png"))]
        if not slides: continue
        plan = lire_json(c / "plan.json", {}) or {}
        premiere = (plan.get("slides") or [{}])[0]
        out.append({"nom": c.name, "slides": slides, "legende": lire(c / "legende.txt").strip(),
                    "titre": re.sub(r"\s+", " ", re.sub(r"\*\*|==|\|", " ", premiere.get("titre") or c.name)).strip(), "auteur": (plan.get("auteur") or {}).get("nom", ""), "cercles": cercles(plan.get("cercles")),
                    "date": datetime.fromtimestamp(c.stat().st_mtime).strftime("%Y-%m-%d %H:%M")})
    return {"carrousels": out}


def publieur():
    d = ICI / "publieur"
    pubs = tableau_md(lire(d / "publications.md"))
    return {"legende": lire(d / "legende.txt"), "linkedin_texte": lire(d / "linkedin.txt"), "publications": pubs[::-1], "cle": cle_instagram(),
            **{r: (lire_json(ICI / "analyste" / "instagram.json", {}) or {}).get(r) for r in ("linkedin", "tiktok", "youtube")}, "linkedin_chiffres": chiffres_linkedin(),
            "cercles": {k: cercles(v) for k, v in (lire_json(d / "cercles.json", {}) or {}).items() if k in ("instagram", "linkedin", "tiktok", "youtube")}}


def chiffres_linkedin():
    """Le résumé de analyste/donnees-linkedin.json (écrit par l'Analyste), pour la page Publier."""
    d = lire_json(ICI / "analyste" / "donnees-linkedin.json", None)
    if not d: return None
    jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    c = d.get("conseil")
    return {"nb_posts": d.get("nb_posts", 0), "mediane": d.get("impressions_mediane"), "lu_le": (d.get("lu_le") or "")[:16].replace("T", " "),
            "moment": (f"{jours[c['jour']] if c.get('jour') is not None else 'mardi, mercredi ou jeudi'} vers {c['heure'].replace(':', 'h')}" if c else None),
            "pourquoi": c.get("pourquoi") if c else None,
            "meilleurs": [{"accroche": p.get("accroche", ""), "impressions": p.get("impressions"), "x": p.get("x"), "lien": p.get("lien")} for p in d.get("meilleurs", [])]}


def verifier_linkedin():
    return verifier_reseau("linkedin")


def verifier_reseau(reseau):
    """LinkedIn, TikTok ou YouTube relié à Zernio (même clé qu'Instagram) : son nom est gardé dans analyste/instagram.json, jamais la clé."""
    if reseau not in ("linkedin", "tiktok", "youtube"): raise ValueError("Réseau inconnu.")
    sys.path.insert(0, str(ICI))
    import zernio
    nom = zernio.NOMS_RESEAUX[reseau]
    if not zernio.cle(): raise ValueError(f"Branche d'abord Zernio (menu « Instagram ») : la même clé sert pour {nom}.")
    try: c = zernio.compte_linkedin() if reseau == "linkedin" else zernio.compte_reseau(reseau)
    except RuntimeError as e: raise ValueError(str(e)[0].upper() + str(e)[1:] + ".")
    f = ICI / "analyste" / "instagram.json"; info = lire_json(f, {}) or {}
    info[reseau] = c["nom"]; f.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    return c["nom"]


# ------------------------------------------------------------------ toi : le questionnaire de bienvenue et la mise en route
CHAMPS = [("prenom", "Prénom"), ("genre", "On parle de toi au"), ("insta", "Compte Instagram"), ("niche", "Niche"),
          ("cible", "À qui tu parles"), ("histoire", "Son histoire (pourquoi elle/lui, sur ce sujet)"),
          ("problemes", "Les problèmes que ses clients racontent (leurs mots)"), ("croyances", "Idée reçue de sa niche à casser"),
          ("preuve", "Vrai résultat à montrer"), ("objectif", "Objectif n°1 sur Instagram"), ("offre", "Ce que tu vends"),
          ("rythme", "Posts par semaine (tenable)"), ("format", "Comment tu te filmes"), ("fin", "Fin de vidéo voulue"),
          ("modeles", "Comptes qu'elle/il aime regarder"), ("antistyle", "Ce qu'elle/il ne veut jamais avoir l'air d'être"),
          ("exemples", "Textes ou liens de vidéos à elle/lui (pour sa voix)"), ("interdits", "Sujets interdits")]


def profil():
    return lire_json(ICI / "profil.json", None)


# Les niches de la veille du lundi (semaine.json), et les mots qui y mènent depuis la réponse « Niche » du questionnaire.
NICHES_VEILLE = {
    "business & marketing": "business, entrepreneur, entreprise, marketing, vente, vendre, infopreneur, formation en ligne, reseaux sociaux, community manager, personal branding, closing, coach business, contenu, ugc, createur de contenu, createrice de contenu, creatrice de contenu",
    "sport & fitness": "sport, sportif, sportive, fitness, musculation, pilates, running, crossfit, preparateur physique, remise en forme, salle de sport, coach sportif, coach sportive, coaching sportif, entrainement, entraineur, entraineuse",
    "bien-être & thérapie": "therapeute, therapie, psy, psychologue, sophrologue, sophrologie, naturopathe, hypnose, hypnotherapeute, coach de vie, developpement personnel, bien-etre, bien etre, meditation, yoga, energetique, couple, mindset, estime de soi",
    "beauté & esthétique": "beaute, estheticienne, esthetique, coiffure, coiffeur, coiffeuse, ongles, onglerie, prothesiste ongulaire, maquillage, maquilleuse, cils, sourcils, skincare, soin du visage, barbier, institut",
    "nutrition & santé": "nutrition, nutritionniste, dieteticien, dieteticienne, dietetique, alimentation, perte de poids, micronutrition, reequilibrage alimentaire",
    "immobilier": "immobilier, agent immobilier, mandataire, investissement locatif, courtier, location courte duree, airbnb, conciergerie",
    "argent & finances": "finance, finances, argent, investissement, bourse, patrimoine, budget, crypto, conseiller financier, epargne",
    "freelances créatifs": "photographe, photographie, graphiste, graphisme, videaste, designer, illustrateur, illustratrice, monteur video, webdesigner, creatif, creative",
    "conseil & consultants": "consultant, consultante, conseil, freelance, rh, recrutement, management, strategie",
    "cuisine & métiers de bouche": "cuisine, chef, patisserie, patissier, patissiere, boulanger, boulangerie, traiteur, restaurant, restauration, food",
    "artisans & bâtiment": "artisan, plombier, electricien, menuisier, renovation, batiment, btp, macon, peintre en batiment, decoratrice, decorateur, architecte",
    "juridique & comptabilité": "avocat, avocate, juriste, notaire, comptable, expert-comptable, fiscalite, droit",
    "santé & soins": "kine, kinesitherapeute, dentiste, medecin, osteopathe, osteo, infirmier, infirmiere, chiropracteur, orthophoniste, sage-femme, pharmacien",
    "éducation & formation": "prof, professeur, professeure, enseignant, enseignante, formateur, formatrice, soutien scolaire, langues, anglais, education",
    "mariage & événementiel": "mariage, wedding, evenementiel, evenement, wedding planner, dj",
    "animaux": "chien, chiens, chat, chats, animal, animaux, veterinaire, educateur canin, educatrice canine, toiletteur, toiletteuse, equitation",
    "mode & stylisme": "mode, styliste, stylisme, relooking, vetements, fashion, conseillere en image, couture",
    "e-commerce & marques": "e-commerce, ecommerce, boutique en ligne, marque, shop, dropshipping, bougies, bijoux",
    "IA & tech": "ia, intelligence artificielle, tech, developpeur, no-code, automatisation, saas, informatique",
}


def sans_accents(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")


def ma_niche():
    """Les niches de la veille qui correspondent à la personne (d'après sa réponse « Niche », sinon son offre)."""
    p = profil() or {}
    for champ in ("niche", "offre", "cible"):
        t = " " + re.sub(r"[^a-z0-9-]+", " ", sans_accents(p.get(champ))) + " "
        trouve = []
        for nom, mots in NICHES_VEILLE.items():
            score = sum(len(m.split()) for m in (x.strip() for x in mots.split(",")) if f" {m} " in t)
            if score: trouve.append((score, nom))
        if trouve: return [n for _, n in sorted(trouve, reverse=True)][:2]
    return []


def ecrire_profil(corps):
    p = {k: re.sub(r"\s+", " ", str(corps.get(k, ""))).strip()[:2000 if k == "exemples" else 800] for k, _ in CHAMPS}
    if not p["prenom"] or not p["niche"]: raise ValueError("Il manque ton prénom ou ta niche.")
    if p["insta"] and not p["insta"].startswith("@"): p["insta"] = "@" + p["insta"].lstrip("@")
    (ICI / "profil.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    lignes = ["# Profil", "", "Rempli par la personne dans le questionnaire de bienvenue du tableau de bord.",
              "Chaque agent le lit d'abord et ne repose pas ces questions.", ""]
    lignes += [f"- **{nom}** : {p[k] or 'pas précisé'}" for k, nom in CHAMPS]
    (ICI / "profil.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return p


def cle_instagram():
    """Vrai si une clé est collée dans analyste/.env. La clé elle-même ne sort jamais d'ici."""
    for l in lire(ICI / "analyste" / ".env").splitlines():
        if l.strip().startswith(("IG_TOKEN=", "ZERNIO_API_KEY=")) and len(l.split("=", 1)[1].strip()) > 20: return True
    return False


def brancher_zernio(cle):
    """Vérifie la clé Zernio collée dans la page, puis l'écrit dans analyste/.env (jamais ailleurs, jamais renvoyée)."""
    cle = re.sub(r"\s+", "", str(cle or "")).strip('"\'')
    if not re.fullmatch(r"sk_[0-9a-fA-F]{64}", cle):
        raise ValueError("Ce n'est pas une clé Zernio : elle commence par sk_ et fait 67 caractères. Recopie-la en entier depuis zernio.com > API keys.")
    sys.path.insert(0, str(ICI))
    import zernio
    try: compte = zernio.compte_instagram(cle)
    except RuntimeError as e:
        try: compte = {"username": None, "linkedin": zernio.compte_linkedin(cle)["nom"]}   # un entrepreneur peut n'avoir que LinkedIn
        except RuntimeError: raise ValueError(str(e)[0].upper() + str(e)[1:] + ".")
    if "linkedin" not in compte:
        try: compte["linkedin"] = zernio.compte_linkedin(cle)["nom"]
        except RuntimeError: compte["linkedin"] = None
    f = ICI / "analyste" / ".env"
    lignes = [l for l in lire(f).splitlines() if not l.strip().startswith("ZERNIO_API_KEY=")]
    f.write_text("\n".join(lignes + [f"ZERNIO_API_KEY={cle}"]) + "\n", encoding="utf-8")
    try: os.chmod(f, 0o600)
    except OSError: pass
    for r in ("tiktok", "youtube"):
        try: compte[r] = zernio.compte_reseau(r, cle)["nom"]
        except RuntimeError: compte[r] = None
    (ICI / "analyste" / "instagram.json").write_text(json.dumps({"compte": compte["username"], "via": "zernio", "linkedin": compte["linkedin"],
                                                                 "tiktok": compte["tiktok"], "youtube": compte["youtube"]}, ensure_ascii=False), encoding="utf-8")
    return compte["username"] or compte["linkedin"]


def instagram():
    """Le compte relié (sans la clé) : {"via": "zernio" | "meta" | None, "compte": "@..."}."""
    info = lire_json(ICI / "analyste" / "instagram.json", {}) or {}
    env = lire(ICI / "analyste" / ".env")
    via = "zernio" if "ZERNIO_API_KEY=sk_" in env else "meta" if cle_instagram() else None
    z = via == "zernio"
    return {"via": via, "compte": info.get("compte") if z else None, **{r: info.get(r) if z else None for r in ("linkedin", "tiktok", "youtube")}}


FORMATS_VIRAUX = [("Contre-pied", r"contradiction|coup de gueule|mensonge|idée reçue|aveu|mythe"),
                  ("Question", r"question|interview"),
                  ("Chiffres & paradoxes", r"paradoxe|absurde|chiffre|escalade"),
                  ("Liste & tuto", r"liste|tuto"),
                  ("Histoire", r"histoire|récit|ascension|chute")]


def bibliotheque():
    """Les viraux décortiqués du kit (scripteur/bibliotheque-viraux), pour la page Bibliothèque."""
    out = []
    for f in sorted((ICI / "scripteur" / "bibliotheque-viraux").glob("[0-9]*.md")):
        t = lire(f)
        champ = lambda k: (re.search(rf"^- {k}\s*:\s*(.+)$", t, re.M | re.I) or [None, ""])[1].strip()
        titre = next((l[2:].strip() for l in t.splitlines() if l.startswith("# ")), f.stem)
        type_ = champ("Type") or re.sub(r"\s*\([^)]*\)\s*$", "", titre)
        nombre = lambda s: int(re.sub(r"\D", "", s) or 0)
        out.append({"n": f.stem[:2], "fichier": rel(f), "type": type_, "createur": champ("Créateur"), "lien": champ("Source"),
                    "vues": nombre(champ("Vues").split("(")[0]), "x": champ("Multiplicateur").lstrip("x"), "mots": nombre(champ("Mots")),
                    "niche": [n.strip() for n in champ("Niche").split(",") if n.strip()], "bon_pour": champ("Bon pour"),
                    "accroche": re.sub(r"^[«\"\s]+|[»\"\s]+$", "", champ(r"Accroche[^:]*")), "ajoute": champ("Ajouté le"),
                    "format": next((n for n, r in FORMATS_VIRAUX if re.search(r, type_, re.I)), "Autres"),
                    "structure": [re.sub(r"^\d+\.\s*", "", l.strip()) for l in section_md(t, "Structure").splitlines() if re.match(r"\s*\d+\.", l)],
                    "reprendre": (puces(section_md(t, "À reprendre")) or [""])[0], "miniature": miniature(f"c{f.stem[:2]}")})
    return out


MINIATURES = ICI / "scripteur" / "bibliotheque-viraux" / "miniatures"
MINIATURES_EN_LIGNE = "https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/scripteur/bibliotheque-viraux/miniatures/"


def miniature(nom):
    """L'image d'un viral (miniatures/<nom>.jpg), ou None : la carte garde alors sa case « Voir la vidéo »."""
    return f"/f/{rel(MINIATURES / (nom + '.jpg'))}" if (MINIATURES / f"{nom}.jpg").is_file() else None


SEMAINE = ICI / "scripteur" / "bibliotheque-viraux" / "semaine.json"
SEMAINE_EN_LIGNE = "https://raw.githubusercontent.com/creatorskill-lgtm/creator-skills/main/scripteur/bibliotheque-viraux/semaine.json"
SEMAINE_LU = [0.0]


def rafraichir_semaine():
    """Les viraux de la semaine changent chaque lundi sur GitHub : on les récupère (au plus toutes les 6 h), sans mise à jour du kit."""
    if time.time() - SEMAINE_LU[0] < 6 * 3600: return
    SEMAINE_LU[0] = time.time()
    def tache():
        try:
            from urllib.request import urlopen
            neuf = json.loads(urlopen(SEMAINE_EN_LIGNE, timeout=15).read().decode("utf-8"))
            if not isinstance(neuf.get("viraux"), list) or not neuf["viraux"]: return
            if neuf.get("semaine", "") >= (lire_json(SEMAINE, {}) or {}).get("semaine", ""):
                SEMAINE.write_text(json.dumps(neuf, ensure_ascii=False, indent=1), encoding="utf-8")
                MINIATURES.mkdir(exist_ok=True)
                for v in neuf["viraux"]:                       # les images des nouveaux viraux, une seule fois chacune
                    code = re.sub(r"[^\w-]", "", str(v.get("code", "")))
                    if code and not (MINIATURES / f"{code}.jpg").exists():
                        try: (MINIATURES / f"{code}.jpg").write_bytes(urlopen(MINIATURES_EN_LIGNE + code + ".jpg", timeout=15).read())
                        except Exception: pass
        except Exception: pass  # pas d'internet : on garde la sélection qu'on a
    threading.Thread(target=tache, daemon=True).start()


def semaine():
    rafraichir_semaine()
    d = lire_json(SEMAINE, None)
    if not (isinstance(d, dict) and isinstance(d.get("viraux"), list)): return {"semaine": "", "viraux": []}
    for v in d["viraux"]: v["miniature"] = miniature(re.sub(r"[^\w-]", "", str(v.get("code", ""))))
    return d


def ma_semaine():
    """Les 3 posts de la semaine préparés sur les viraux du lundi (ma-semaine.json, écrit par l'équipe)."""
    m = lire_json(ICI / "ma-semaine.json", None)
    if not isinstance(m, dict) or not isinstance(m.get("posts"), list): return None
    viraux = {v.get("n"): v for v in semaine().get("viraux", [])}
    for p in m["posts"]:
        if not isinstance(p, dict): continue
        f = ICI / str(p.get("script") or "")
        if p.get("script") and f.is_file() and f.resolve().is_relative_to(ICI.resolve()):
            t = lire(f); p["texte"] = section_md(t, "Script")
            p["titre"] = next((l[2:].strip() for l in t.splitlines() if l.startswith("# ")), f.stem)
        v = viraux.get(p.get("viral"))
        if v: p["modele"] = {"compte": v.get("compte"), "x": v.get("x"), "type": v.get("type"), "format": v.get("format")}
    m["posts"] = [p for p in m["posts"] if isinstance(p, dict)]
    return m


# ---------------------------------------------------------------- Mon planning : une seule liste de posts, un seul état par post
PLANNING = ICI / "planning.json"   # ce que le tableau de bord retient lui-même (la vidéo déposée pour un post)
ETATS = ["ecrire", "tourner", "monter", "pret", "programme", "publie"]


def mots_cles(t):
    return {m for m in re.findall(r"[a-z0-9]+", sans_accents(t)) if len(m) >= 4}


def proche(a, b):
    """0 à 1 : à quel point deux textes parlent de la même chose (mots communs)."""
    x, y = mots_cles(a), mots_cles(b)
    return len(x & y) / min(len(x), len(y)) if x and y else 0


def reseau_de(texte):
    t = sans_accents(texte)
    for r in ("linkedin", "tiktok", "youtube"):
        if r in t: return r
    return "instagram"


def quand_publication(r):
    """(date et heure de sortie, programmée ?) d'une ligne de publications.md. La colonne Date = le jour où le Publieur l'a envoyée."""
    vals = list(r.values())
    lien = vals[3] if len(vals) > 3 else ""
    m = re.search(r"programm\w* (?:le )?(\d{1,2})/(\d{1,2})(?:/(\d{4}))? à (\d{1,2})[:h](\d\d)", lien or "")
    try: envoi = datetime.strptime((vals[0] or "")[:16], "%Y-%m-%d %H:%M")
    except (ValueError, IndexError): envoi = None
    if m and envoi:
        an = int(m.group(3) or envoi.year)
        q = datetime(an, int(m.group(2)), int(m.group(1)), int(m.group(4)), int(m.group(5)))
        if q < envoi - timedelta(days=2): q = q.replace(year=an + 1)
        return q, True
    return envoi, False


def planning():
    cal, scripts, clips = analyste()["calendrier"], scripteur()["scripts"], monteur()["clips"]
    carrousels, pub = carrousel()["carrousels"], publieur()
    retenu = lire_json(PLANNING, {}) or {}
    videos = retenu.get("videos") or {}
    maintenant = datetime.now()
    posts, vus = [], set()

    def ajouter(date, heure, reseau, fmt, sujet, accroche, pourquoi="", script=None):
        if not re.match(r"\d{4}-\d\d-\d\d$", date or ""): return
        heure = (re.search(r"\d{1,2}[:h]\d\d", heure or "") or [""])[0].replace("h", ":").zfill(5)
        cle = f"{date}|{heure}|{reseau}"
        if cle in vus:   # la même ligne deux fois (ou Ma semaine + calendrier) : on complète
            p = next(x for x in posts if x["cle"] == cle)
            if script and not p["script_force"]: p["script_force"] = script
            return
        vus.add(cle)
        posts.append({"cle": cle, "date": date, "heure": heure, "reseau": reseau, "format": fmt, "sujet": sujet, "accroche": accroche,
                      "pourquoi": pourquoi, "script_force": script})

    for r in cal:
        fmt = (r.get("Format") or "reel").strip()
        reseau = reseau_de(r.get("Réseau") or r.get("Reseau") or fmt)
        if reseau == "linkedin" and "linkedin" in sans_accents(fmt): fmt = "post texte"
        ajouter(r.get("Date", "").strip(), r.get("Heure", ""), reseau, fmt.lower(), r.get("Sujet", ""), (r.get("Accroche") or "").strip("« »\" "),
                r.get("Pourquoi") or r.get("Pourquoi ce choix") or "")
    for src in [ma_semaine() or {}, {"posts": [premier_post()] if premier_post() else []}]:
        for x in src.get("posts") or []:
            h = str(x.get("heure") or "")
            ajouter(h[:10], h[11:16], "instagram", "reel", x.get("titre") or "", (x.get("texte") or "").split("\n")[0], x.get("pourquoi") or "", x.get("script"))

    utilises = set()
    for p in posts:
        texte_post = f"{p['sujet']} {p['accroche']}"
        p["statut"], p["script"], p["clip"], p["carrousel"], p["publication"], p["video"] = "ecrire", None, None, None, None, videos.get(p["cle"])
        # 1. le script (Instagram reel : écrit par le Scripteur)
        if p["reseau"] != "linkedin" and "carrousel" not in p["format"]:
            sf = p.pop("script_force", None)
            k = next((i for i, x in enumerate(scripts) if sf and x["fichier"] == sf), None)
            if k is None:
                cands = [(proche(texte_post, x["titre"] + " " + x["script"][:300]) + (0.6 if x["date"] == p["date"] else 0), i) for i, x in enumerate(scripts) if i not in utilises]
                best = max(cands, default=(0, None))
                if best[0] >= 0.5: k = best[1]
            if k is not None:
                utilises.add(k); x = scripts[k]
                p["script"] = {"i": k, "fichier": x["fichier"], "titre": x["titre"], "texte": x["script"], "mots": x["mots"], "cercles": x["cercles"]}
                p["statut"] = "tourner"
                c = max(((proche(x["script"], c["sous_titres"] or c["titre"]), c) for c in clips), key=lambda t: t[0], default=(0, None))
                if c[0] >= 0.35: p["clip"] = c[1]
            if p["video"] and not (p["clip"] and p["clip"]["pret"]): p["statut"] = "monter"
            if p["clip"]: p["statut"] = "pret" if p["clip"]["pret"] else "monter"
        else: p.pop("script_force", None)
        # 2. le carrousel
        if "carrousel" in p["format"]:
            c = max(((proche(texte_post, x["titre"] + " " + x["legende"][:200]), x) for x in carrousels), key=lambda t: t[0], default=(0, None))
            if c[0] >= 0.5: p["carrousel"], p["statut"] = {"nom": c[1]["nom"], "slides": c[1]["slides"], "legende": c[1]["legende"]}, "pret"
        # 3. LinkedIn : le texte prêt dans publieur/linkedin.txt
        if p["reseau"] == "linkedin" and pub["linkedin_texte"].strip() and proche(texte_post, pub["linkedin_texte"][:400]) >= 0.4:
            p["statut"], p["texte_linkedin"] = "pret", pub["linkedin_texte"]
    # 4. ce qui est déjà parti (publications.md) : programmé ou publié
    for r in pub["publications"]:
        vals = list(r.values())
        if len(vals) < 3: continue
        q, prog = quand_publication(r)
        if not q: continue
        reseau, ligne = reseau_de(vals[1]), vals[2]
        lien = vals[3] if len(vals) > 3 and vals[3].startswith("http") else None
        etat = "programme" if prog and q > maintenant else "publie"
        cible = max(((proche(f"{p['sujet']} {p['accroche']}", ligne) + (0.6 if p["date"] == f"{q:%Y-%m-%d}" else 0), p) for p in posts
                     if p["reseau"] == reseau and not p["publication"] and abs((datetime.strptime(p["date"], "%Y-%m-%d") - q).days) <= 2), key=lambda t: t[0], default=(0, None))
        info = {"quand": f"{q:%Y-%m-%d %H:%M}", "lien": lien, "ligne": ligne}
        if cible[0] >= 0.5:
            cible[1]["publication"], cible[1]["statut"] = info, etat
        else:
            posts.append({"cle": f"{q:%Y-%m-%d|%H:%M}|{reseau}", "date": f"{q:%Y-%m-%d}", "heure": f"{q:%H:%M}", "reseau": reseau, "format": "reel" if reseau == "instagram" else "post",
                          "sujet": "", "accroche": ligne, "pourquoi": "", "statut": etat, "script": None, "clip": None, "carrousel": None, "video": None, "publication": info})
    posts.sort(key=lambda p: (p["date"], p["heure"]))
    return posts


def retenir_video(cle, chemin):
    r = lire_json(PLANNING, {}) or {}
    r.setdefault("videos", {})[str(cle)[:40]] = chemin
    PLANNING.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


def premier_post():
    """Le premier post préparé juste après le questionnaire (premier-post.json, écrit par l'équipe)."""
    p = lire_json(ICI / "premier-post.json", None)
    if not isinstance(p, dict): return None
    f = ICI / str(p.get("script") or "")
    if p.get("script") and f.is_file() and f.resolve().is_relative_to(ICI.resolve()):
        p["texte"] = section_md(lire(f), "Script")
        p["titre"] = next((l[2:].strip() for l in lire(f).splitlines() if l.startswith("# ")), f.stem)
    p["legende"] = lire(ICI / "publieur" / "legende.txt")
    return p


class Chiffres:
    """Le bouton « Actualiser mes chiffres » : relit Instagram sans passer par le chat (analyste.py --chiffres)."""
    def __init__(self): self.en_cours, self.erreur, self.fin = False, None, None

    def etat(self): return {"en_cours": self.en_cours, "erreur": self.erreur, "fin": self.fin}

    def lancer(self):
        if self.en_cours: return False
        self.en_cours, self.erreur = True, None
        threading.Thread(target=self._tourner, daemon=True).start()
        return True

    def _tourner(self):
        try:
            r = subprocess.run([sys.executable, "analyste.py", "--chiffres"], cwd=ICI / "analyste", capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=300, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            if r.returncode: self.erreur = ((r.stderr or r.stdout).strip().splitlines() or ["Erreur inconnue."])[-1].replace("Problème : ", "")[:300]
        except subprocess.TimeoutExpired: self.erreur = "Zernio met trop de temps à répondre. Réessaie dans quelques minutes."
        except Exception as e: self.erreur = str(e)[:300]
        finally:
            if self.erreur: self.erreur = self.erreur[0].upper() + self.erreur[1:]
            self.en_cours, self.fin = False, time.time()


CHIFFRES = Chiffres()


def mise_en_route():
    voix = lire(ICI / "scripteur" / "voix.md")
    return {"profil": (ICI / "profil.json").exists(), "instagram": cle_instagram(),
            "voix": bool(voix.strip()) and not voix.lstrip().startswith("(EXEMPLE)"),
            "da": (ICI / "carrousel" / "inspirations" / "perso" / "style.json").exists() or (ICI / "ma-da.md").exists()}


def etat():
    return {"bloque": DANS_CODEX, "moteur": moteur(), "maj": MAJ.etat(), "profil": profil(), "mise_en_route": mise_en_route(), "analyste": analyste(), "scripteur": scripteur(), "monteur": monteur(), "carrousel": carrousel(),
            "publieur": publieur(), "instagram": instagram(), "premier": premier_post(), "bibliotheque": bibliotheque(), "semaine": semaine(), "ma_niche": ma_niche(), "ma_semaine": ma_semaine(), "strategie": strategie(), "notes": notes(), "calls": calls(), "planning": planning(), "installe": (ICI / "installe.txt").exists(), "assistant_choisi": lire(MOTEUR).strip().lower() in NOMS_MOTEUR, "version": version()}


def version():
    """Change dès qu'un agent écrit un résultat : la page se met à jour toute seule."""
    v = 0.0
    for sous in ["profil.json", "strategie.json", "scripteur/notes", "scripteur/calls", "ma-da.md", "carrousel/inspirations", "monteur/inspirations", "analyste", "scripteur/scripts", "scripteur/voix.md", "monteur/clips", "carrousel/carrousels", "publieur"]:
        p = ICI / sous
        if not p.exists(): continue
        fichiers = [p] if p.is_file() else [p] + [x for x in p.rglob("*") if "calques" not in x.parts and "__pycache__" not in x.parts]
        for f in fichiers:
            try: v = max(v, f.stat().st_mtime)
            except OSError: pass
    return str(int(v * 1000))


# ------------------------------------------------------------------ la conversation avec ton équipe (Codex)
# Le chat en bas de la page lance Codex tout seul (`codex exec`), dans ce dossier, avec les mêmes
# réglages d'internet et d'écriture que le kit demande : il peut écrire dans le dossier et aller sur internet.
# La demande passe par l'entrée standard, jamais par une ligne de commande.
# Lancé par Codex lui-même (dans sa bulle de sécurité), le tableau de bord ne pourrait pas relancer Codex pour le chat.
DANS_CODEX = bool(os.environ.get("CODEX_SANDBOX"))
ENV_PROPRE = {k: v for k, v in os.environ.items() if not k.startswith(("CODEX_", "CLAUDE_CODE_")) and k not in ("CLAUDECODE",)}
REGLAGES_CODEX = ["-s", "workspace-write", "-c", "sandbox_workspace_write.network_access=true",
                  "-c", "model_reasoning_effort=high", "--skip-git-repo-check", "--json"]
# Avec Claude Code : il peut écrire dans le dossier et aller sur internet ; le mode « auto » le laisse avancer seul
# et bloque ce qui serait risqué (supprimer hors du dossier, envoyer tes fichiers ailleurs…).
REGLAGES_CLAUDE = ["-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "auto", "--effort", "high"]
ETAPES = [("analyste", "L'Analyste lit tes chiffres"), ("transcrire", "Le Scripteur écoute tes vidéos"), ("voix.py", "Le Scripteur apprend ta voix"),
          ("viraux", "Le Scripteur cherche des vidéos qui marchent"), ("relire", "Le Scripteur relit le script"), ("verifier", "Contrôle du résultat"),
          ("scripteur", "Le Scripteur écrit"), ("inspiration", "Lecture de la vidéo d'inspiration"), ("trouver-moments", "Le Monteur cherche les meilleurs moments"),
          ("monter", "Le Monteur monte ta vidéo"), ("ffmpeg", "Le Monteur monte ta vidéo"), ("carrousel", "Le Carrousel dessine tes slides"),
          ("publier", "Le Publieur prépare la publication"), ("curl", "Recherche sur internet"), ("yt-dlp", "Téléchargement de la vidéo")]


def codex_cmd():
    perso = os.environ.get("CREATOR_SKILLS_CODEX")  # pour les essais
    if perso: return [sys.executable, perso] if perso.endswith(".py") else [perso]
    c = shutil.which("codex")
    if c: return [c]
    # sinon, le Codex livré avec l'application ChatGPT (Mac)
    for app in [Path("/Applications/ChatGPT.app"), Path.home() / "Applications" / "ChatGPT.app"]:
        c = app / "Contents" / "Resources" / "codex-cli" / "bin" / "codex"
        if c.is_file() and os.access(c, os.X_OK): return [str(c)]
    return None


def claude_cmd():
    perso = os.environ.get("CREATOR_SKILLS_CLAUDE")  # pour les essais
    if perso: return [sys.executable, perso] if perso.endswith(".py") else [perso]
    c = shutil.which("claude")
    if c: return [c]
    exe = "claude.exe" if os.name == "nt" else "claude"
    for c in [Path.home() / ".local" / "bin" / exe, Path.home() / ".claude" / "local" / exe]:
        if c.is_file() and os.access(c, os.X_OK): return [str(c)]
    # sinon, le Claude Code livré avec l'application Claude (le plus récent)
    if sys.platform == "darwin":
        motif = (Path.home() / "Library" / "Application Support" / "Claude" / "claude-code", "*/*/claude.app/Contents/MacOS/claude")
    else:
        motif = (Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "Claude" / "claude-code", "*/**/claude.exe")
    def num(c):
        try: return tuple(int(x) for x in c.relative_to(motif[0]).parts[0].split("."))
        except ValueError: return (0,)
    trouves = sorted((c for c in motif[0].glob(motif[1]) if c.is_file() and os.access(c, os.X_OK)), key=num) if motif[0].is_dir() else []
    return [str(trouves[-1])] if trouves else None


MOTEUR = ICI / "moteur.txt"   # « claude » ou « codex » : écrit à l'installation, selon qui a installé le kit
NOMS_MOTEUR = {"claude": "Claude", "codex": "Codex"}


def moteur():
    choix = lire(MOTEUR).strip().lower()
    if choix in NOMS_MOTEUR: return choix
    if codex_cmd(): return "codex"
    if claude_cmd(): return "claude"
    return "codex"


def etape_claude(outil, entree):
    """Une action de Claude, dite en mots simples."""
    if outil == "Bash": return etape_lisible({"type": "command_execution", "command": entree.get("command")})
    if outil in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        n = Path(str(entree.get("file_path") or "")).name
        return f"Enregistré : {n}" if n else "Fichier enregistré"
    if outil in ("WebSearch", "WebFetch"): return "Recherche sur internet…"
    if outil in ("Read", "Glob", "Grep"): return "Ton équipe lit tes fichiers…"
    return None


def etape_lisible(item):
    t = item.get("type") or ""
    if t in ("command_execution", "exec_command", "local_shell_call"):
        cmd = str(item.get("command") or "").lower()
        for cle, texte in ETAPES:
            if cle in cmd: return texte + "…"
        return "Ton équipe travaille…"
    if t in ("file_change", "patch_apply"):
        noms = [Path(str(c.get("path", ""))).name for c in item.get("changes") or [] if isinstance(c, dict)]
        return ("Enregistré : " + ", ".join(n for n in noms if n)) if any(noms) else "Fichier enregistré"
    if t == "web_search": return "Recherche sur internet…"
    return None


class Conversation:
    def __init__(self):
        self.verrou = threading.Lock(); self.proc = None; self.reset()

    def reset(self):
        self.messages, self.fil, self.en_cours, self.n = [], None, False, 0

    def ajouter(self, qui, texte):
        with self.verrou:
            # une étape remplace l'étape précédente si rien ne s'est passé entre les deux
            if qui == "etape" and self.messages and self.messages[-1]["qui"] == "etape":
                if self.messages[-1]["texte"] == texte: return
            self.n += 1; self.messages.append({"id": self.n, "qui": qui, "texte": texte})

    def etat(self):
        with self.verrou: return {"messages": list(self.messages), "en_cours": self.en_cours, "fil": bool(self.fil)}

    def lancer(self, texte):
        m = moteur()
        cmd = claude_cmd() if m == "claude" else codex_cmd()
        with self.verrou:
            if self.en_cours: return "occupe"
            self.en_cours = True
        self.ajouter("moi", texte)
        if DANS_CODEX:
            self.ajouter("erreur", "Ce tableau de bord a été lancé depuis Codex : il ne peut pas parler à ton équipe. Ferme cet onglet, puis double-clique sur tableau-de-bord.command dans ton dossier Creator Skills.")
            self.en_cours = False; return "ok"
        if not cmd:
            self.ajouter("erreur", "Claude est introuvable sur cet ordinateur. Installe l'application Claude (claude.com/download), ouvre une fois l'onglet Code, puis réessaie."
                         if m == "claude" else "Codex est introuvable sur cet ordinateur. Installe l'application ChatGPT (chatgpt.com/download), connecte-toi dans Codex, puis réessaie.")
            self.en_cours = False; return "ok"
        threading.Thread(target=self._tourner_claude if m == "claude" else self._tourner, args=(cmd, texte), daemon=True).start()
        return "ok"

    def _tourner(self, cmd, texte, reprise=True):
        fil = self.fil if reprise else None
        args = cmd + ["exec"] + REGLAGES_CODEX + (["resume", fil] if fil else []) + ["-"]
        if not fil and reprise is False and self.messages:
            # la reprise a échoué : on redonne le fil de la conversation
            avant = [m for m in self.messages if m["qui"] in ("moi", "equipe")][:-1][-6:]
            texte = "Suite de notre conversation :\n" + "\n".join(("Moi : " if m["qui"] == "moi" else "Toi : ") + m["texte"][:1500] for m in avant) + "\n\nMa nouvelle demande : " + texte
        self.ajouter("etape", "Ton équipe lit ta demande…")
        repondu, erreurs = False, []
        try:
            self.proc = subprocess.Popen(args, cwd=ICI, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV_PROPRE,
                                         text=True, encoding="utf-8", errors="replace", creationflags=0x08000000 if os.name == "nt" else 0)
            threading.Thread(target=lambda: erreurs.extend(self.proc.stderr.read().splitlines()[-8:]), daemon=True).start()
            self.proc.stdin.write(texte); self.proc.stdin.close()
            for ligne in self.proc.stdout:
                ligne = ligne.strip()
                if not ligne: continue
                try: ev = json.loads(ligne)
                except ValueError: continue
                if "msg" in ev and isinstance(ev["msg"], dict):  # ancien format de Codex
                    m = ev["msg"]; ev = {"type": "item.completed", "item": {"type": m.get("type"), "text": m.get("message"), "command": " ".join(m.get("command") or []) if isinstance(m.get("command"), list) else m.get("command")}}
                    if m.get("session_id"): self.fil = m["session_id"]
                t = ev.get("type", "")
                if t == "thread.started" and re.fullmatch(r"[\w-]{6,80}", str(ev.get("thread_id", ""))): self.fil = ev["thread_id"]
                elif t in ("item.started", "item.completed", "item.updated"):
                    item = ev.get("item") or {}
                    if item.get("type") in ("agent_message", "assistant_message") and t == "item.completed" and item.get("text"):
                        self.ajouter("equipe", item["text"].strip()); repondu = True
                    elif t == "item.started" or item.get("type") in ("file_change", "patch_apply"):
                        e = etape_lisible(item)
                        if e: self.ajouter("etape", e)
                elif t in ("turn.failed", "error"):
                    msg = (ev.get("error") or {}).get("message") if isinstance(ev.get("error"), dict) else ev.get("message")
                    if msg: erreurs.append(str(msg))
            code = self.proc.wait()
            if code and fil and not repondu and reprise:  # la reprise n'est pas acceptée : on repart avec le contexte
                self.fil = None; return self._tourner(cmd, texte, reprise=False)
            if not repondu:
                detail = " ".join(erreurs)[-400:]
                if "login" in detail.lower() or "auth" in detail.lower():
                    self.ajouter("erreur", "Codex n'est pas connecté à ton compte ChatGPT. Ouvre l'application ChatGPT, va dans Codex et connecte-toi, puis réessaie.")
                elif self.arrete:
                    self.ajouter("erreur", "Arrêté.")
                else:
                    self.ajouter("erreur", "Ton équipe n'a pas pu répondre." + (f" Détail : {detail}" if detail else ""))
        except Exception as e:
            self.ajouter("erreur", f"Impossible de lancer Codex : {e}")
        finally:
            self.arrete = False
            with self.verrou: self.en_cours = False; self.proc = None

    def _tourner_claude(self, cmd, texte, reprise=True):
        """Même chose avec Claude Code (`claude -p`), pour celles et ceux qui ont installé le kit avec Claude."""
        fil = self.fil if reprise else None
        args = cmd + REGLAGES_CLAUDE + (["--resume", fil] if fil else [])
        if not fil and reprise is False and self.messages:
            avant = [m for m in self.messages if m["qui"] in ("moi", "equipe")][:-1][-6:]
            texte = "Suite de notre conversation :\n" + "\n".join(("Moi : " if m["qui"] == "moi" else "Toi : ") + m["texte"][:1500] for m in avant) + "\n\nMa nouvelle demande : " + texte
        self.ajouter("etape", "Ton équipe lit ta demande…")
        repondu, erreurs, final, echec = False, [], "", False
        try:
            self.proc = subprocess.Popen(args, cwd=ICI, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV_PROPRE,
                                         text=True, encoding="utf-8", errors="replace", creationflags=0x08000000 if os.name == "nt" else 0)
            threading.Thread(target=lambda: erreurs.extend(self.proc.stderr.read().splitlines()[-8:]), daemon=True).start()
            self.proc.stdin.write(texte); self.proc.stdin.close()
            for ligne in self.proc.stdout:
                try: ev = json.loads(ligne)
                except ValueError: continue
                if not isinstance(ev, dict): continue
                sid = str(ev.get("session_id") or "")
                if re.fullmatch(r"[\w-]{6,80}", sid): self.fil = sid
                t = ev.get("type")
                if t == "assistant" and not ev.get("parent_tool_use_id"):
                    for b in (ev.get("message") or {}).get("content") or []:
                        if not isinstance(b, dict): continue
                        if b.get("type") == "text" and str(b.get("text") or "").strip() and not re.search(r"not logged in|run /login|invalid api key", b["text"], re.I):
                            self.ajouter("equipe", b["text"].strip()); repondu = True
                        elif b.get("type") == "tool_use":
                            e = etape_claude(b.get("name"), b.get("input") or {})
                            if e: self.ajouter("etape", e)
                elif t == "result":
                    final = str(ev.get("result") or "").strip()
                    if ev.get("is_error"): echec = True; erreurs.append(final or str(ev.get("subtype") or ""))
                    elif final and not repondu: self.ajouter("equipe", final); repondu = True
            code = self.proc.wait()
            detail = " ".join(erreurs)[-400:]
            if code and fil and not repondu and reprise and "login" not in detail.lower():
                self.fil = None; return self._tourner_claude(cmd, texte, reprise=False)
            if not repondu or echec:
                bas = detail.lower()
                if "login" in bas or "logged in" in bas or "authenticat" in bas or "oauth" in bas:
                    self.ajouter("erreur", "Claude n'est pas encore connecté à ton compte. Clique sur « Connecter Claude » juste en dessous et accepte dans la page qui s'ouvre : ta demande repartira toute seule.")
                elif self.arrete:
                    self.ajouter("erreur", "Arrêté.")
                else:
                    self.ajouter("erreur", "Ton équipe n'a pas pu répondre." + (f" Détail : {detail}" if detail else ""))
        except Exception as e:
            self.ajouter("erreur", f"Impossible de lancer Claude : {e}")
        finally:
            self.arrete = False
            with self.verrou: self.en_cours = False; self.proc = None

    arrete = False

    def arreter(self):
        p = self.proc
        if p and p.poll() is None:
            self.arrete = True; p.terminate()


EQUIPE = Conversation()


def claude_connecte():
    """True / False si Claude Code est connecté à un compte, None si on ne sait pas (pas de Claude)."""
    cmd = claude_cmd()
    if not cmd: return None
    try:
        r = subprocess.run(cmd + ["auth", "status", "--json"], cwd=ICI, env=ENV_PROPRE, capture_output=True, text=True, timeout=20,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        return bool(json.loads(r.stdout or "{}").get("loggedIn"))
    except Exception:
        return None


def connecter_claude():
    """Ouvre la page de connexion de Claude dans le navigateur (la personne accepte, rien d'autre)."""
    cmd = claude_cmd()
    if not cmd: return False
    subprocess.Popen(cmd + ["auth", "login", "--claudeai"], cwd=ICI, env=ENV_PROPRE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
    return True


def codex_connecte():
    """True / False si Codex est connecté à un compte ChatGPT, None si on ne sait pas (pas de Codex)."""
    cmd = codex_cmd()
    if not cmd: return None
    try:
        r = subprocess.run(cmd + ["login", "status"], cwd=ICI, env=ENV_PROPRE, capture_output=True, text=True, timeout=20,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        return r.returncode == 0 and "logged in" in (r.stdout + r.stderr).lower() and "not logged in" not in (r.stdout + r.stderr).lower()
    except Exception:
        return None


def assistant():
    """Pour l'écran « Choisis ton assistant » : lequel est choisi, et où en sont Claude et Codex sur cet ordinateur."""
    choisi = lire(MOTEUR).strip().lower()
    return {"choisi": choisi if choisi in NOMS_MOTEUR else None,
            "claude": {"trouve": bool(claude_cmd()), "connecte": bool(claude_connecte())},
            "codex": {"trouve": bool(codex_cmd()), "connecte": bool(codex_connecte())}}


def choisir_assistant(m):
    if m not in NOMS_MOTEUR: raise ValueError("Choisis Claude ou ChatGPT.")
    MOTEUR.write_text(m + "\n", encoding="utf-8")
    return m


def connecter_assistant(m):
    """Ouvre la page de connexion (Claude ou ChatGPT) dans le navigateur. False si l'appli n'est pas installée."""
    if m == "claude": return connecter_claude()
    cmd = codex_cmd()
    if not cmd: return False
    subprocess.Popen(cmd + ["login"], cwd=ICI, env=ENV_PROPRE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
    return True


# ------------------------------------------------------------------ les mises à jour du kit
class MiseAJour:
    """Regarde (toutes les 6 h) s'il existe une version plus récente du kit sur GitHub."""
    def __init__(self):
        self.en_ligne, self.en_cours = None, False
        self.depart = self.stamp()

    @staticmethod
    def stamp():
        try: return (ICI / "tableau.py").stat().st_mtime
        except OSError: return 0

    def module(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("mise_a_jour", ICI / "mise_a_jour.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

    def etat(self):
        try:
            m = self.module(); loc = m.version_locale()
            dispo = bool(self.en_ligne) and m.cle(self.en_ligne) > m.cle(loc)
        except Exception: loc, dispo = None, False
        return {"locale": loc, "en_ligne": self.en_ligne, "dispo": dispo, "en_cours": self.en_cours}

    def surveiller(self):
        dernier = 0
        while True:
            if time.time() - dernier > 6 * 3600:
                try: self.en_ligne = self.module().version_en_ligne(); dernier = time.time()
                except Exception: dernier = time.time() - 5 * 3600  # pas d'internet : on réessaie dans 1 h
            # tableau.py a changé (mise à jour) : on se relance tout seul, quand personne ne travaille
            if self.stamp() != self.depart and not self.en_cours and not EQUIPE.en_cours:
                time.sleep(1.5)
                if SYSTEME and sys.platform == "darwin": os._exit(0)  # macOS le rallume à la prochaine visite
                args = [a for a in sys.argv if a != "--ouvrir"]
                os.execv(sys.executable, [sys.executable] + args)
            time.sleep(2)

    def lancer(self):
        if self.en_cours or EQUIPE.en_cours: return {"ok": False, "erreur": "Attends que ton équipe ait fini, puis réessaie."}
        self.en_cours = True
        try:
            r = subprocess.run([sys.executable, str(ICI / "mise_a_jour.py"), "--json"], cwd=ICI, env=ENV_PROPRE,
                               capture_output=True, text=True, encoding="utf-8", timeout=900)
            try: res = json.loads(r.stdout.strip().splitlines()[-1])
            except Exception: res = {"ok": False, "erreur": (r.stderr or r.stdout or "réponse vide").strip()[-400:]}
            res["relance"] = self.stamp() != self.depart
            return res
        except Exception as e: return {"ok": False, "erreur": str(e)}
        finally: self.en_cours = False


MAJ = MiseAJour()


# ------------------------------------------------------------------ le serveur (local seulement)
class Page(BaseHTTPRequestHandler):
    def log_message(self, *a): ACTIVITE[0] = time.time()  # appelé à chaque requête : la page est utilisée

    def hote_ok(self):  # bloque les sites qui essaient de parler à ta page locale
        h = (self.headers.get("Host") or "").split(":")[0]
        return h in ("localhost", "127.0.0.1")

    def envoyer(self, code, corps, type_="application/json; charset=utf-8"):
        if isinstance(corps, (dict, list)): corps = json.dumps(corps, ensure_ascii=False).encode()
        elif isinstance(corps, str): corps = corps.encode()
        self.send_response(code); self.send_header("Content-Type", type_); self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(corps)

    def do_GET(self):
        if not self.hote_ok(): return self.envoyer(403, {"erreur": "interdit"})
        chemin = unquote(urlparse(self.path).path)
        if chemin in ("/", "/index.html"): return self.envoyer(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if chemin == "/api/etat": return self.envoyer(200, etat())
        if chemin == "/api/version": return self.envoyer(200, {"version": version(), "equipe": EQUIPE.n, "en_cours": EQUIPE.en_cours, "chiffres": CHIFFRES.en_cours, "bloque": DANS_CODEX, "maj": MAJ.en_ligne})
        if chemin == "/api/conversation": return self.envoyer(200, EQUIPE.etat())
        if chemin == "/api/assistant": return self.envoyer(200, assistant())
        if chemin == "/api/claude": return self.envoyer(200, {"moteur": moteur(), "trouve": bool(claude_cmd()), "connecte": claude_connecte()})
        if chemin.startswith("/f/"): return self.fichier(chemin[3:])
        self.envoyer(404, {"erreur": "introuvable"})

    def do_POST(self):
        origine = self.headers.get("Origin", "")
        route = urlparse(self.path).path
        if not self.hote_ok() or urlparse(origine).hostname not in ("localhost", "127.0.0.1"):
            return self.envoyer(403, {"erreur": "interdit"})
        if route == "/api/video": return self.recevoir_video()
        if route == "/api/call/fichier": return self.recevoir_video(CALLS, SONS_CALL, "Formats acceptés : mp3, m4a, wav, mp4, mov (l'enregistrement de ton call).")
        if "json" not in (self.headers.get("Content-Type") or ""): return self.envoyer(403, {"erreur": "interdit"})
        try: corps = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 2_000_000 if route == "/api/call" else 20000)) or b"{}")
        except Exception as e: return self.envoyer(400, {"erreur": str(e)})
        if route == "/api/legende":
            (ICI / "publieur" / "legende.txt").write_text(str(corps.get("texte", "")).replace("\r\n", "\n"), encoding="utf-8")
            return self.envoyer(200, {"ok": True})
        if route == "/api/linkedin/texte":
            (ICI / "publieur" / "linkedin.txt").write_text(str(corps.get("texte", "")).replace("\r\n", "\n"), encoding="utf-8")
            return self.envoyer(200, {"ok": True})
        if route == "/api/reseau/verifier":
            try: return self.envoyer(200, {"ok": True, "compte": verifier_reseau(str(corps.get("reseau", "")))})
            except ValueError as e: return self.envoyer(400, {"erreur": str(e)})
        if route == "/api/linkedin/verifier":
            try: return self.envoyer(200, {"ok": True, "compte": verifier_linkedin()})
            except ValueError as e: return self.envoyer(400, {"erreur": str(e)})
        if route == "/api/profil":
            try: return self.envoyer(200, {"ok": True, "profil": ecrire_profil(corps)})
            except ValueError as e: return self.envoyer(400, {"erreur": str(e)})
        if route == "/api/instagram/cle":
            try: return self.envoyer(200, {"ok": True, "compte": brancher_zernio(corps.get("cle"))})
            except ValueError as e: return self.envoyer(400, {"erreur": str(e)})
        if route == "/api/chiffres":
            if not cle_instagram(): return self.envoyer(400, {"erreur": "Connecte d'abord ton Instagram (menu « Instagram »)."})
            CHIFFRES.lancer(); return self.envoyer(200, {"ok": True})
        if route == "/api/call":
            try: return self.envoyer(200, {"ok": True, "fichier": call_colle(corps.get("texte"))})
            except ValueError as e: return self.envoyer(400, {"erreur": str(e)})
        if route == "/api/noter":
            try: return self.envoyer(200, {"ok": True, "fichier": a_noter(corps.get("texte"))})
            except ValueError as e: return self.envoyer(400, {"erreur": str(e)})
        if route == "/api/demander":
            texte = str(corps.get("texte", "")).strip()[:8000]
            if not texte: return self.envoyer(400, {"erreur": "demande vide"})
            r = EQUIPE.lancer(texte)
            return self.envoyer(409 if r == "occupe" else 200, {"ok": r == "ok", "erreur": "Ton équipe est déjà en train de travailler." if r == "occupe" else None})
        if route == "/api/maj":
            r = MAJ.lancer(); return self.envoyer(200 if r.get("ok") else 500, r)
        if route == "/api/arreter": EQUIPE.arreter(); return self.envoyer(200, {"ok": True})
        if route == "/api/assistant/choisir":
            try: return self.envoyer(200, {"ok": True, "choisi": choisir_assistant(str(corps.get("moteur", "")))})
            except ValueError as e: return self.envoyer(400, {"erreur": str(e)})
        if route == "/api/assistant/connecter": return self.envoyer(200, {"ok": connecter_assistant(str(corps.get("moteur", "")))})
        if route == "/api/claude/connecter": return self.envoyer(200, {"ok": connecter_claude()})
        if route == "/api/nouvelle":
            if EQUIPE.en_cours: return self.envoyer(409, {"erreur": "Attends la fin, ou arrête d'abord."})
            EQUIPE.reset(); return self.envoyer(200, {"ok": True})
        self.envoyer(404, {"erreur": "introuvable"})

    def recevoir_video(self, dossier=ICI / "monteur" / "videos", formats=VIDEOS, refus="Formats acceptés : mp4, mov, m4v."):
        """La vidéo déposée dans la page part dans monteur/videos/ (Codex ne voit pas ton navigateur). Sert aussi aux calls."""
        if self.headers.get("X-Creator-Skills") != "1": return self.envoyer(403, {"erreur": "interdit"})
        nom = Path(unquote(self.headers.get("X-Nom", "video.mp4"))).name
        base, ext = os.path.splitext(nom)
        if ext.lower() not in formats: return self.envoyer(400, {"erreur": refus})
        base = re.sub(r"[^\w-]+", "-", base).strip("-")[:60] or "video"
        dossier.mkdir(parents=True, exist_ok=True)
        cible, k = dossier / f"{base}{ext.lower()}", 2
        while cible.exists(): cible = dossier / f"{base}-{k}{ext.lower()}"; k += 1
        reste = int(self.headers.get("Content-Length", 0))
        if reste <= 0 or reste > 8 << 30: return self.envoyer(400, {"erreur": "Vidéo vide ou trop lourde (8 Go maximum)."})
        try:
            with open(cible, "wb") as h:
                while reste > 0:
                    bloc = self.rfile.read(min(1 << 20, reste))
                    if not bloc: break
                    h.write(bloc); reste -= len(bloc)
            if reste: raise IOError("envoi interrompu")
        except Exception as e:
            cible.unlink(missing_ok=True); return self.envoyer(400, {"erreur": str(e)})
        if self.headers.get("X-Post"): retenir_video(unquote(self.headers["X-Post"]), rel(cible))
        self.envoyer(200, {"ok": True, "chemin": rel(cible)})

    def fichier(self, chemin):
        f = (ICI / chemin).resolve()
        if ICI not in f.parents or f.suffix.lower() not in MEDIAS or any(p.startswith(".") for p in f.relative_to(ICI).parts) or not f.is_file():
            return self.envoyer(404, {"erreur": "introuvable"})
        taille = f.stat().st_size
        type_ = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        debut, fin = 0, taille - 1
        plage = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if plage and (plage.group(1) or plage.group(2)):  # Safari lit les vidéos par morceaux
            if plage.group(1): debut = int(plage.group(1)); fin = int(plage.group(2)) if plage.group(2) else fin
            else: debut = max(0, taille - int(plage.group(2)))
            fin = min(fin, taille - 1)
            self.send_response(206); self.send_header("Content-Range", f"bytes {debut}-{fin}/{taille}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", type_); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fin - debut + 1)); self.send_header("Cache-Control", "no-cache"); self.end_headers()
        try:
            with open(f, "rb") as h:
                h.seek(debut); reste = fin - debut + 1
                while reste > 0:
                    bloc = h.read(min(1 << 20, reste))
                    if not bloc: break
                    self.wfile.write(bloc); reste -= len(bloc)
        except (BrokenPipeError, ConnectionResetError):
            pass


# ------------------------------------------------------------------ s'ouvre à la demande, s'éteint quand il ne sert plus
# Rien ne tourne en fond. Mac : macOS garde juste l'adresse localhost:8765 et allume le tableau de bord à la
# première visite. Windows : une tâche planifiée sans horaire, que Codex lance quand tu le demandes.
# Les deux : il s'éteint tout seul après 15 minutes sans page ouverte.
SYSTEME = "--systeme" in sys.argv
ACTIVITE = [time.time()]
VEILLE = int(os.environ.get("CREATOR_SKILLS_VEILLE", 15 * 60))
ETIQUETTE = "com.creatorskills.tableau"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{ETIQUETTE}.plist"
TACHE = "CreatorSkills-Tableau"


def veiller():
    while True:
        time.sleep(min(30, VEILLE / 3))
        if time.time() - ACTIVITE[0] > VEILLE and not EQUIPE.en_cours and not MAJ.en_cours: os._exit(0)


def socket_macos():
    """Récupère l'adresse que macOS a gardée pour nous (launchd)."""
    import ctypes
    lib = ctypes.CDLL(None)
    fds, n = ctypes.POINTER(ctypes.c_int)(), ctypes.c_size_t()
    err = lib.launch_activate_socket(b"Tableau", ctypes.byref(fds), ctypes.byref(n))
    if err or not n.value: raise SystemExit(f"ERREUR : macOS n'a pas donné l'adresse du tableau de bord (code {err}).")
    fd = fds[0]; lib.free(fds)
    return socket.socket(fileno=fd)


def arreter_ancien():
    """Ferme un tableau de bord ouvert à l'ancienne (fenêtre du Terminal) pour libérer l'adresse."""
    try:
        r = subprocess.run(["lsof", "-ti", f"tcp:{PORT}", "-sTCP:LISTEN"], capture_output=True, text=True, timeout=10)
        for pid in r.stdout.split():
            if int(pid) != os.getpid(): os.kill(int(pid), 15)
        time.sleep(1)
    except Exception: pass


def activer():
    # Le kit retient avec quoi il a été installé (Claude ou Codex) : le chat du tableau de bord parlera à celui-là.
    if os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_ENTRYPOINT"): MOTEUR.write_text("claude\n", encoding="utf-8")
    elif os.environ.get("CODEX_SANDBOX") or any(k.startswith("CODEX_") for k in os.environ): MOTEUR.write_text("codex\n", encoding="utf-8")
    py = Path(sys.executable)
    if sys.platform == "darwin":
        import plistlib
        bins = [str(py.parent), str(Path.home() / ".local" / "bin"), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
        PLIST.parent.mkdir(parents=True, exist_ok=True)
        PLIST.write_bytes(plistlib.dumps({
            "Label": ETIQUETTE, "ProgramArguments": [str(py), str(ICI / "tableau.py"), "--systeme"], "WorkingDirectory": str(ICI),
            "Sockets": {"Tableau": {"SockNodeName": "127.0.0.1", "SockServiceName": str(PORT), "SockType": "stream"}},
            "ProcessType": "Interactive", "EnvironmentVariables": {"PATH": ":".join(bins), "PYTHONUNBUFFERED": "1"},
            "StandardOutPath": str(ICI / ".tableau.log"), "StandardErrorPath": str(ICI / ".tableau.log")}))
        dom = f"gui/{os.getuid()}"
        subprocess.run(["launchctl", "bootout", dom, str(PLIST)], capture_output=True)
        arreter_ancien()
        r = subprocess.run(["launchctl", "bootstrap", dom, str(PLIST)], capture_output=True, text=True)
        if r.returncode != 0: raise SystemExit(f"ERREUR : macOS a refusé ({r.stderr.strip()}).")
    elif os.name == "nt":
        pyw = py.with_name("pythonw.exe")
        if not pyw.exists(): pyw = py
        q = lambda t: "'" + str(t).replace("'", "''") + "'"
        argument = '"' + str(ICI / "tableau.py") + '" --systeme'
        ps = (f"$a = New-ScheduledTaskAction -Execute {q(pyw)} -Argument {q(argument)} -WorkingDirectory {q(ICI)}; "
              f"$r = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0; "
              f"Register-ScheduledTask -TaskName {q(TACHE)} -Action $a -Settings $r -Force | Out-Null")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], capture_output=True, text=True)
        if r.returncode != 0: raise SystemExit(f"ERREUR : Windows a refusé ({(r.stderr or r.stdout).strip()[-300:]}).")
    else:
        raise SystemExit("ERREUR : prévu pour Mac et Windows seulement.")
    print(f"TABLEAU DE BORD PRÊT : il s'ouvre quand tu en as besoin et s'éteint tout seul après.\nAdresse : http://localhost:{PORT}")


def desactiver():
    if sys.platform == "darwin" and PLIST.exists():
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(PLIST)], capture_output=True); PLIST.unlink()
    if os.name == "nt":
        subprocess.run(["schtasks", "/delete", "/tn", TACHE, "/f"], capture_output=True)
    print("C'est retiré. Pour ouvrir le tableau de bord : double-clique tableau-de-bord.command (Mac) ou tableau-de-bord.bat (Windows).")


def deja_lance():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5): return True
    except OSError: return False


def main():
    url = f"http://localhost:{PORT}"
    if "--essai" in sys.argv:
        e = etat()
        print("Tableau de bord : essai")
        print(f"- Analyste : {len(e['analyste']['posts'])} posts, {len(e['analyste']['calendrier'])} posts au calendrier")
        print(f"- Scripteur : {len(e['scripteur']['scripts'])} scripts")
        print(f"- Monteur : {len(e['monteur']['clips'])} vidéos")
        print(f"- Carrousel : {len(e['carrousel']['carrousels'])} carrousels")
        print(f"- Publieur : {len(e['publieur']['publications'])} publications")
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        from urllib.request import urlopen, Request
        base = f"http://localhost:{srv.server_address[1]}"
        assert b"Creator Skills" in urlopen(base + "/").read()
        assert json.loads(urlopen(base + "/api/etat").read())["version"]
        try: urlopen(Request(base + "/f/publieur/.env")); raise SystemExit("ERREUR : fichier secret servi")
        except Exception as err:
            if isinstance(err, SystemExit): raise
        srv.shutdown(); print("OK : le tableau de bord répond.")
        return
    if "--activer" in sys.argv: return activer()
    if "--desactiver" in sys.argv: return desactiver()
    if SYSTEME and sys.platform == "darwin":
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Page, bind_and_activate=False)
        srv.socket.close(); srv.socket = socket_macos()
        threading.Thread(target=MAJ.surveiller, daemon=True).start()
        threading.Thread(target=veiller, daemon=True).start()
        try: srv.serve_forever()
        except KeyboardInterrupt: pass
        return
    if DANS_CODEX and sys.platform == "darwin":
        # on se relance dans le Terminal, hors de la bulle de Codex
        try:
            if subprocess.run(["open", str(ICI / "tableau-de-bord.command")], timeout=20).returncode == 0:
                print("Tableau de bord ouvert dans le Terminal (hors de Codex). Laisse cette fenêtre du Terminal ouverte.")
                return
        except Exception: pass
        print("ERREUR : lancé dans le bac à sable de Codex, le chat du tableau de bord ne peut pas marcher.\n"
              "Codex : relance `open tableau-de-bord.command` HORS du bac à sable (demande l'autorisation à la personne).\n"
              "Toi : double-clique sur tableau-de-bord.command dans ton dossier Creator Skills.")
        raise SystemExit(3)
    if deja_lance():
        print(f"Le tableau de bord tourne déjà : {url}")
        if "--ouvrir" in sys.argv: webbrowser.open(url)
        return
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Page)
    threading.Thread(target=MAJ.surveiller, daemon=True).start()
    if SYSTEME: threading.Thread(target=veiller, daemon=True).start()
    print(f"Tableau de bord ouvert : {url}\nLaisse cette fenêtre ouverte. Pour l'arrêter : ferme-la.")
    if "--ouvrir" in sys.argv: threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass


if __name__ == "__main__":
    main()
