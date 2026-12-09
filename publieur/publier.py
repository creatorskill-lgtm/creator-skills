#!/usr/bin/env python3
"""Le Publieur (Creator Skills, édition ChatGPT) : publie un reel sur Instagram, gratuitement.
Avec Zernio (clé ZERNIO_API_KEY, écrite par le tableau de bord) : Zernio publie à l'heure prévue depuis ses serveurs,
ton ordi peut être éteint. Sans Zernio, l'ancienne méthode (clé Meta IG_TOKEN) reste possible.
Marche sur Mac et Windows, rien à installer à part Python (aucune bibliothèque en plus).

PAR DÉFAUT C'EST UN ESSAI : tout est vérifié (vidéo, légende, heure, clé Instagram), mais RIEN n'est publié.
Pour publier pour de vrai, il faut ajouter --publier (et Codex ne le fait qu'après ton « oui » écrit dans le chat).

  python publier.py --creneau                                         -> la meilleure heure pour publier (données de L'Analyste)
  python publier.py --video reel.mp4 --legende legende.txt            -> essai, à la meilleure heure
  python publier.py --video reel.mp4 --legende legende.txt --a "2026-12-01 18:30"   -> essai, à cette heure-là
  python publier.py --video reel.mp4 --legende legende.txt --maintenant --publier --code AB12   -> publie tout de suite
  python publier.py --video reel.mp4 --legende legende.txt --a "2026-12-01 18:30" --publier --code AB12
        -> attend 18h30 puis publie (l'ordi doit rester allumé, connecté, et cette fenêtre ouverte)
  --code : le code donné par l'essai. Il change si la vidéo, la légende ou l'heure change : pas de publication par erreur.
  --lien https://... : plan B si Instagram refuse l'envoi direct : un lien public DIRECT vers la même vidéo (.mp4).

La clé : le même fichier .env que L'Analyste (IG_TOKEN=...), dans ce dossier ou dans ../analyste/.
Droits nécessaires sur la clé : instagram_business_basic + instagram_business_content_publish.

Doc officielle Meta utilisée (vérifiée le 30/11/2026, API v27.0) :
  https://developers.facebook.com/docs/instagram-platform/content-publishing/
  https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads
Étapes : 1) POST /<IG_ID>/media (media_type=REELS, upload_type=resumable, caption) -> id + uri
         2) POST <uri> sur rupload.facebook.com, en-têtes Authorization: OAuth <clé>, offset: 0, file_size: <octets>, corps = la vidéo
         3) GET /<container>?fields=status_code,status jusqu'à FINISHED
         4) POST /<IG_ID>/media_publish (creation_id=<container>)
Attention (doc Meta) : la page « resumable uploads » dit que l'envoi direct est prévu pour les apps « Facebook Login for Business ».
Avec une clé « Instagram Login » (graph.instagram.com), ça n'a pas pu être testé ici : si Instagram refuse, le message le dit.
Limite Meta : 100 publications par l'API par 24 h glissantes (GET /<IG_ID>/content_publishing_limit).
"""
import hashlib, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI))
import zernio as ZERNIO
VERSION = "v27.0"
API = f"https://graph.instagram.com/{VERSION}"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
HEURE_DEFAUT = (18, 30)   # sans données : 18h30, l'heure où les gens sortent du travail et scrollent
MOTS_GAINS = [r"\bgagn\w*", r"\bgaranti\w*", r"\brevenus?\b", r"€ ?(par|/) ?mois", r"euros? par mois", r"deviens riche",
              r"argent facile", r"rentable en", r"sans effort", r"financièrement libre"]
MOTS_ARGENT = [r"\bmillions?\b", r"\bmilliards?\b", r"\$", r"€", r"\bdollars?\b", r"\beuros?\b", r"chiffre d'affaires", r"\d+ ?k\b"]
MOTS_INTERDITS = ["découvre", "je te montre", "dans cette vidéo", "—"]


# ---------- clé et appels à Instagram (mêmes messages que L'Analyste) ----------

def lire_env():
    env = {}
    for p in (os.path.join(ICI, ".env"), os.path.join(ICI, "..", "analyste", ".env")):   # sa clé, sinon celle de L'Analyste
        if os.path.exists(p) and not env.get("IG_TOKEN"):
            for l in open(p, encoding="utf-8-sig"):
                if "=" in l and not l.strip().startswith("#"):
                    k, v = l.split("=", 1); env[k.strip()] = v.strip().strip('"')
    env.update({k: v for k, v in os.environ.items() if k in ("IG_TOKEN", "IG_USER_ID")})
    return env


CLAIR = {190: "ta clé Instagram a expiré ou est fausse : refais-en une (LISEZMOI.md, partie 3)",
         10: "il manque le droit de publier à ta clé (instagram_business_content_publish) : LISEZMOI.md, partie 3",
         200: "il manque le droit de publier à ta clé (instagram_business_content_publish) : LISEZMOI.md, partie 3",
         4: "trop de demandes à Instagram : réessaie dans 1 heure", 17: "trop de demandes à Instagram : réessaie dans 1 heure",
         9: "limite d'Instagram atteinte : trop de publications en 24 h, réessaie demain"}
SOUS_CODES = {2207026: "Instagram refuse le format de la vidéo : il faut un .mp4 ou .mov vertical (H.264 + son AAC), de 3 s à 15 min",
              2207042: "limite d'Instagram atteinte : trop de publications en 24 h, réessaie demain",
              2207020: "la vidéo envoyée a expiré chez Instagram : relance la commande"}


def appel(url, token=None, donnees=None, entetes=None, methode=None):
    """GET (donnees=None) ou POST. Renvoie le JSON. Toute erreur = RuntimeError avec une phrase claire."""
    h = dict(entetes or {})
    if isinstance(donnees, dict):
        donnees = urllib.parse.urlencode({**donnees, "access_token": token}).encode("utf-8")
    elif donnees is None and token:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode({"access_token": token})
    req = urllib.request.Request(url, data=donnees, headers=h, method=methode)
    try:
        with urllib.request.urlopen(req, timeout=600) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "replace")
        try: err = json.loads(msg).get("error", {})
        except Exception: err = {}
        raise RuntimeError(SOUS_CODES.get(err.get("error_subcode")) or CLAIR.get(err.get("code"))
                           or f"Instagram a refusé ({e.code}) : {(err.get('error_user_msg') or err.get('message') or msg)[:200]}")
    except urllib.error.URLError:
        if os.environ.get("CODEX_SANDBOX_NETWORK_DISABLED") == "1":   # Codex coupe internet par défaut
            raise RuntimeError("Codex a coupé internet. Ferme Codex et relance-le avec : "
                               "codex -c sandbox_workspace_write.network_access=true (LISEZMOI.md, partie 4)")
        raise RuntimeError("pas d'internet, ou Instagram ne répond pas : vérifie ta connexion et réessaie")


def verifier_cle(token, user_id):
    """Lecture seule : qui est le compte, et a-t-il le droit de publier ? Ne publie rien."""
    moi = appel(f"{API}/me?fields=user_id,username", token)
    uid = user_id or moi["user_id"]
    lim = appel(f"{API}/{uid}/content_publishing_limit?fields=quota_usage,config", token)   # erreur 10/200 = pas le droit de publier
    d = (lim.get("data") or [{}])[0]
    return uid, moi.get("username"), d.get("quota_usage"), (d.get("config") or {}).get("quota_total")


# ---------- vérifications locales ----------

def verifier_video(chemin):
    if not os.path.exists(chemin): sys.exit(f"Je ne trouve pas la vidéo : {chemin}")
    if os.path.splitext(chemin)[1].lower() not in (".mp4", ".mov"): sys.exit("La vidéo doit être un fichier .mp4 ou .mov.")
    taille = os.path.getsize(chemin)
    if taille > 300 * 1024 ** 2: sys.exit("La vidéo dépasse 300 Mo : Instagram la refusera. Exporte-la plus légère (1080x1920, 30 images/s).")
    info = {"taille_mo": round(taille / 1024 ** 2, 1)}
    try:   # ffprobe est facultatif : s'il est là, on vérifie la durée et le format vertical
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                              "-of", "json", chemin], capture_output=True, text=True, timeout=30).stdout
        j = json.loads(out); s = (j.get("streams") or [{}])[0]
        info.update(duree_s=round(float(j["format"]["duration"]), 1), largeur=s.get("width"), hauteur=s.get("height"))
    except Exception:
        pass
    return info


def lire_legende(chemin):
    if not os.path.exists(chemin): sys.exit(f"Je ne trouve pas la légende : {chemin}")
    texte = open(chemin, encoding="utf-8-sig").read().strip()   # utf-8-sig : le Bloc-notes de Windows ajoute parfois un caractère caché
    if not texte: sys.exit("La légende est vide : écris-la dans le fichier, puis relance.")
    alertes = []
    if len(texte) > 2200: sys.exit(f"La légende fait {len(texte)} caractères : Instagram en accepte 2 200 maximum.")
    n_hash = len(re.findall(r"(?<!\w)#\w", texte))
    if n_hash > 30: sys.exit(f"{n_hash} hashtags : Instagram en accepte 30 maximum.")
    if n_hash: alertes.append(f"{n_hash} hashtag(s) dans la légende : par défaut on n'en met aucun.")
    if len(re.findall(r"(?<!\w)@\w", texte)) > 20: sys.exit("Plus de 20 @mentions : Instagram refusera.")
    bas = texte.lower()
    for m in MOTS_GAINS:
        t = re.search(m, bas)
        if t: alertes.append(f"« {t.group(0)} » ressemble à une promesse de gains : à retirer.")
    l1 = texte.splitlines()[0]
    argent = [re.search(m, l1.lower()).group(0) for m in MOTS_ARGENT if re.search(m, l1.lower())]
    if argent: alertes.append(f"1re ligne avec un montant (« {argent[0]} ») : parle de ce que la personne a FAIT, pas de l'argent.")
    for m in MOTS_INTERDITS:
        if m in bas: alertes.append(f"« {m} » est interdit dans la légende (AGENTS.md, étape 2).")
    if len(texte) > 220: alertes.append(f"Légende de {len(texte)} caractères : vise 220 maximum.")
    if len(l1) > 90: alertes.append(f"1re ligne de {len(l1)} caractères : vise 90 maximum (au-delà, Instagram la coupe avec « … plus »).")
    emojis = len(re.findall("[\U0001F300-\U0001FAFF☀-➿]", texte))
    if emojis > 1: alertes.append(f"{emojis} emojis : 1 maximum.")
    return texte, alertes


def code_ok(video, legende, quand, lien=None):
    """Code de 4 lettres lié à CETTE vidéo, CETTE légende, CETTE heure. Change si un seul détail change."""
    st = os.stat(video)
    heure = "maintenant" if quand is None else quand.strftime("%Y-%m-%d %H:%M")
    cle = f"{os.path.abspath(video)}|{st.st_size}|{int(st.st_mtime)}|{legende}|{heure}|{lien or ''}"
    return hashlib.sha256(cle.encode("utf-8")).hexdigest()[:4].upper()


# ---------- l'heure ----------

def creneau(maintenant=None):
    """Meilleur créneau d'après ../analyste/donnees.json (par_jour, par_heure). Renvoie (date, explication)."""
    maintenant = maintenant or datetime.now()
    p = os.path.join(ICI, "..", "analyste", "donnees.json")
    jour, heure, minute, pourquoi = None, *HEURE_DEFAUT, None
    try:
        d = json.load(open(p, encoding="utf-8"))
        if d.get("par_heure"): heure, minute = int(d["par_heure"][0][0]), 0
        if d.get("par_jour"): jour = JOURS.index(d["par_jour"][0][0])
        if d.get("par_heure") or d.get("par_jour"):
            bout = []
            if jour is not None: bout.append(f"le {JOURS[jour]} (en général {d['par_jour'][0][2]} vues, sur {d['par_jour'][0][1]} posts)")
            if d.get("par_heure"): bout.append(f"vers {heure}h (en général {d['par_heure'][0][2]} vues, sur {d['par_heure'][0][1]} posts)")
            pourquoi = "D'après tes chiffres (L'Analyste), tes posts marchent le mieux " + " et ".join(bout) + "."
            if d.get("par_heure") and (heure >= 23 or heure < 6):
                pourquoi += " C'est la nuit : vérifie que l'heure de ton ordi est bien celle de ton pays."
            if (d.get("nb_posts") or 0) < 15: pourquoi += f" Attention : seulement {d.get('nb_posts')} posts analysés, c'est une piste, pas une règle."
    except (OSError, ValueError, KeyError, IndexError):
        pass
    if not pourquoi:
        pourquoi = ("Pas encore de chiffres de L'Analyste : je prends 18h30, l'heure où les gens sortent du travail et scrollent. "
                    "Lance L'Analyste pour avoir TON heure.")
    date = maintenant.replace(hour=heure, minute=minute, second=0, microsecond=0)
    for _ in range(8):   # le prochain jour qui colle, au moins 15 min dans le futur
        if date >= maintenant + timedelta(minutes=15) and (jour is None or date.weekday() == jour): break
        date += timedelta(days=1)
    return date, pourquoi


def lire_heure(texte):
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M"):
        try: return datetime.strptime(texte.strip(), f)
        except ValueError: pass
    sys.exit(f"Heure illisible : « {texte} ». Écris-la comme ça : --a \"2026-12-01 18:30\" (heure de ton ordi).")


def rester_eveille():
    """Empêche l'ordi de s'endormir pendant l'attente (l'écran peut s'éteindre, pas l'ordi)."""
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        elif os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    except Exception:
        pass


def attendre(quand):
    rester_eveille()
    print(f"J'attends le {JOURS[quand.weekday()]} {quand:%d/%m à %H:%M} pour publier.")
    print("Laisse l'ordi allumé, branché, connecté à internet, et cette fenêtre ouverte. Ctrl + C pour annuler.")
    while True:
        reste = (quand - datetime.now()).total_seconds()
        if reste <= 0: return
        if reste > 600 and int(reste) % 3600 < 60: print(f"  encore {int(reste // 3600)} h {int(reste % 3600 // 60)} min…")
        time.sleep(min(60, reste))


# ---------- publication (seulement avec --publier) ----------

def publier(token, uid, video, legende, lien=None):
    print("1/4 Je prépare la place chez Instagram…")
    if lien:   # plan B prévu par la doc pour Instagram Login : la vidéo est déjà en ligne, sur un lien public direct
        cid = appel(f"{API}/{uid}/media", token, {"media_type": "REELS", "video_url": lien, "caption": legende, "share_to_feed": "true"})["id"]
        print("2/4 Instagram va chercher la vidéo sur ton lien…")
    else:      # plan A : envoi direct du fichier de ton ordi (resumable upload)
        try:
            c = appel(f"{API}/{uid}/media", token, {"media_type": "REELS", "upload_type": "resumable", "caption": legende, "share_to_feed": "true"})
        except RuntimeError as e:
            raise RuntimeError(f"{e}. Si ça parle de « upload_type » : Instagram refuse l'envoi direct avec ce type de clé, voir LISEZMOI.md, partie 5")
        cid = c["id"]
        uri = c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{VERSION}/{cid}"   # forme du « uri » renvoyé, d'après la doc
        taille = os.path.getsize(video)
        print(f"2/4 J'envoie la vidéo ({round(taille / 1024 ** 2, 1)} Mo)…")
        with open(video, "rb") as f:
            r = appel(uri, entetes={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(taille),
                                    "Content-Length": str(taille), "Content-Type": "application/octet-stream"}, donnees=f, methode="POST")
        if not r.get("success"):
            raise RuntimeError(f"l'envoi de la vidéo n'a pas marché ({str(r)[:150]}) : voir LISEZMOI.md, partie 5")
    print("3/4 Instagram prépare la vidéo (1 à 5 minutes)…")
    for _ in range(40):   # toutes les 15 s, 10 minutes maximum
        s = appel(f"{API}/{cid}?fields=status_code,status", token)
        if s.get("status_code") == "FINISHED": break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram n'a pas accepté la vidéo : {s.get('status') or s.get('status_code')}")
        time.sleep(15)
    else:
        raise RuntimeError("Instagram met plus de 10 minutes à préparer la vidéo : rien n'a été publié, relance plus tard")
    print("4/4 Je publie…")
    mid = appel(f"{API}/{uid}/media_publish", token, {"creation_id": cid})["id"]
    try: lien = appel(f"{API}/{mid}?fields=permalink", token).get("permalink")
    except RuntimeError: lien = None
    return mid, lien


def noter(video, legende, lien):
    p = os.path.join(ICI, "publications.md")
    neuf = not os.path.exists(p)
    with open(p, "a", encoding="utf-8") as f:
        if neuf: f.write("# Mes publications\n\n| Date | Vidéo | 1re ligne de la légende | Lien |\n|---|---|---|---|\n")
        f.write(f"| {datetime.now():%Y-%m-%d %H:%M} | {os.path.basename(video)} | {legende.splitlines()[0][:80].replace('|', '/')} | {lien or '-'} |\n")


# ---------- programme ----------

def arg(nom):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv and sys.argv.index(nom) + 1 < len(sys.argv) else None


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")   # console Windows : accents et « … » sans plantage
    except Exception: pass
    if "--creneau" in sys.argv:
        q, pourquoi = creneau()
        print(f"Meilleur moment : {JOURS[q.weekday()]} {q:%d/%m/%Y à %H:%M} (heure de ton ordi).\n{pourquoi}")
        return
    video, fleg = arg("--video"), arg("--legende")
    if not video or not fleg:
        sys.exit("Il manque la vidéo ou la légende. Exemple : python publier.py --video mon-reel.mp4 --legende legende.txt")
    pour_de_vrai = "--publier" in sys.argv and "--essai" not in sys.argv
    if pour_de_vrai and not arg("--code"):
        sys.exit("Pour publier, il faut le code de l'essai : --code XXXX (fais d'abord l'essai, montre-le, attends le « oui »).")

    info = verifier_video(video)
    legende, alertes = lire_legende(fleg)
    if "--maintenant" in sys.argv:
        quand, pourquoi = None, "Tout de suite."
    elif arg("--a"):
        quand, pourquoi = lire_heure(arg("--a")), "L'heure que tu as choisie."
        if quand < datetime.now(): sys.exit(f"Le {quand:%d/%m à %H:%M} est déjà passé : choisis une heure future, ou --maintenant.")
        if quand - datetime.now() > timedelta(days=7) and not ZERNIO.cle():
            alertes.append("Publication dans plus de 7 jours : l'ordi devra rester allumé tout ce temps. Mieux vaut relancer la veille.")
    else:
        quand, pourquoi = creneau()

    print("ESSAI : rien ne sera publié." if not pour_de_vrai else "PUBLICATION POUR DE VRAI.")
    print(f"- Vidéo : {os.path.basename(video)} · {info['taille_mo']} Mo" + (f" · {info['duree_s']} s" if info.get("duree_s") else ""))
    if info.get("largeur") and info.get("hauteur") and info["largeur"] >= info["hauteur"]:
        alertes.append(f"La vidéo n'est pas verticale ({info['largeur']}x{info['hauteur']}) : un reel doit être en 1080x1920.")
    if info.get("duree_s") is not None and not 3 <= info["duree_s"] <= 900:
        sys.exit(f"La vidéo dure {info['duree_s']} s : Instagram accepte de 3 s à 15 min.")
    print(f"- Heure : {'maintenant' if quand is None else f'{JOURS[quand.weekday()]} {quand:%d/%m/%Y à %H:%M} (heure de ton ordi)'}")
    print(f"  Pourquoi : {pourquoi}")
    print("- Légende :\n" + "\n".join("    " + l for l in legende.splitlines()))
    for a in alertes: print(f"! {a}")

    if ZERNIO.cle():   # la voie simple : Zernio publie depuis ses serveurs
        try: compte = ZERNIO.compte_instagram()
        except RuntimeError as e: sys.exit(f"Problème : {e}")
        print(f"- Instagram : compte @{compte['username']}, relié par Zernio, droit de publier OK.")
        code = code_ok(video, legende, quand)
        if not pour_de_vrai:
            print(f"OK : essai terminé, rien n'a été publié. Code de cet essai : {code}")
            print(f"Pour publier, après ton « oui » : même commande + --publier --code {code}")
            if quand is not None: print("À savoir : Zernio publiera tout seul à l'heure prévue, ton ordi peut être éteint.")
            return
        if arg("--code").upper() != code:
            sys.exit("Le code ne correspond pas : la vidéo, la légende ou l'heure a changé depuis l'essai. Refais l'essai et redemande le « oui ».")
        if quand is not None and quand < datetime.now() + timedelta(minutes=2): quand = None   # l'heure vient de passer : tout de suite
        print(f"J'envoie la vidéo chez Zernio ({info['taille_mo']} Mo)…")
        try:
            post = ZERNIO.programmer(video, legende, quand, compte)
            if quand is None:
                print("Zernio publie sur Instagram (1 à 5 minutes)…")
                statut, lien, erreur = ZERNIO.attendre_publication(post.get("id"))
                if statut == "failed": sys.exit(f"Problème : Instagram a refusé la publication. {erreur or ''}".strip())
                noter(video, legende, lien or "en cours (voir zernio.com)")
                print(f"PUBLIÉ : {lien or 'en cours chez Zernio, le lien arrive dans quelques minutes'}. Noté dans publications.md.")
            else:
                noter(video, legende, f"programmé le {quand:%d/%m à %H:%M} (Zernio)")
                print(f"PROGRAMMÉ : Zernio publiera le {JOURS[quand.weekday()]} {quand:%d/%m à %H:%M}. Ton ordi peut être éteint. Noté dans publications.md.")
        except RuntimeError as e:
            sys.exit(f"Problème : {e}")
        return

    env = lire_env()
    if not env.get("IG_TOKEN"):
        if not pour_de_vrai:
            print("- Instagram : clé absente, je n'ai pas pu vérifier ton compte. Pour publier : tableau de bord > « Connecter Instagram ».")
            print("OK : essai terminé, rien n'a été publié.")
            return
        sys.exit("Il manque ta clé Instagram : dans le tableau de bord, clique sur « Connecter Instagram » et suis les étapes.")
    try:
        uid, nom, utilise, total = verifier_cle(env["IG_TOKEN"], env.get("IG_USER_ID"))
    except RuntimeError as e:
        sys.exit(f"Problème : {e}")
    print(f"- Instagram : compte @{nom}, droit de publier OK" + (f" ({utilise}/{total} publications par l'API ces dernières 24 h)" if total else "") + ".")

    code = code_ok(video, legende, quand, arg("--lien"))
    if not pour_de_vrai:
        print(f"OK : essai terminé, rien n'a été publié. Code de cet essai : {code}")
        print(f"Pour publier, après ton « oui » : même commande + --publier --code {code}")
        return
    if arg("--code").upper() != code:
        sys.exit("Le code ne correspond pas : la vidéo, la légende, l'heure ou le lien a changé depuis l'essai. Refais l'essai et redemande le « oui ».")
    if quand is not None and (quand - datetime.now()) > timedelta(minutes=10) and "--attendre" not in sys.argv:
        # Codex (Mac ou Windows) coupe les commandes trop longues : l'attente se fait TOUJOURS dans une fenêtre à part.
        args = ["--video", os.path.abspath(video), "--legende", os.path.abspath(fleg), "--a", quand.strftime("%Y-%m-%d %H:%M"),
                "--publier", "--code", code, "--attendre"] + (["--lien", arg("--lien")] if arg("--lien") else [])
        py = "py" if os.name == "nt" else "python3"
        print("L'heure est loin : Codex ne peut pas attendre jusque-là. Ouvre une NOUVELLE fenêtre de Terminal (Mac) ou PowerShell (Windows), colle cette ligne, puis Entrée :")
        print(" ".join(f'"{a}"' for a in [py, os.path.abspath(__file__)] + args).replace('"py"', "py").replace('"python3"', "python3"))
        print("Laisse cette fenêtre ouverte et l'ordi allumé jusqu'à l'heure.")
        return
    if quand is not None: attendre(quand)
    try:
        mid, lien = publier(env["IG_TOKEN"], uid, video, legende, arg("--lien"))
    except RuntimeError as e:
        sys.exit(f"Problème : {e}")
    noter(video, legende, lien)
    print(f"PUBLIÉ : {lien or 'id ' + mid}. Noté dans publications.md.")


if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: sys.exit("\nAnnulé : rien n'a été publié.")
