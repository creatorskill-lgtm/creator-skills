#!/usr/bin/env python3
"""Zernio : le service qui relie ton Instagram au kit (Creator Skills).
Gratuit pour 2 comptes. Il lit tes chiffres (pour L'Analyste) et publie à l'heure prévue depuis ses serveurs,
même ordi éteint (pour Le Publieur). Aucune app Meta à créer.

La clé : ZERNIO_API_KEY=sk_... dans analyste/.env (le tableau de bord l'écrit pour toi).
Doc officielle utilisée (lue le 09/12/2026, API v2) : https://docs.zernio.com/llms.txt
  GET  /v2/accounts                         tes comptes reliés
  GET  /v2/metrics/posts                    chiffres par post (posts publiés hors Zernio compris)
  GET  /v2/metrics/accounts                 chiffres du compte (abonnés)
  POST /v2/media/uploads  -> PUT  -> POST /v2/media/uploads/{id}/complete   envoi de la vidéo
  POST /v2/posts                            publier maintenant ou à une heure (Instagram, LinkedIn, TikTok, YouTube)
  GET  /v2/accounts/{id}/publishing-limits  TikTok : qui peut voir, commentaires / duo / collage permis, durée max
TikTok et YouTube (doc lue le 11/12/2026) : https://docs.zernio.com/v2/posts/create-post.md (TikTokPlatformOptions, YouTubePlatformOptions)
  GET  /v2/posts/{id}                       état de la publication
Python seul, aucune bibliothèque en plus.
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, uuid
from datetime import date, datetime, timedelta, timezone

API = os.environ.get("ZERNIO_API_URL", "https://api.zernio.com/v2")   # ZERNIO_API_URL : seulement pour les tests
RACINE = os.path.dirname(os.path.abspath(__file__))
FICHIER_CLE = os.path.join(RACINE, "analyste", ".env")
# les noms possibles de chaque chiffre (le catalogue de Zernio fait foi : on prend le premier qui existe)
NOMS = {"views": ["views", "plays", "videoViews", "video_views", "impressions"], "reach": ["reach"], "likes": ["likes", "likeCount"],
        "comments": ["comments", "commentCount"], "saves": ["saves", "saved"], "shares": ["shares", "shareCount"],
        "watch": ["avgWatchTime", "averageWatchTime", "avg_watch_time", "averageWatchTimeSeconds"]}
NOMS_ABONNES = ["followers", "followersCount", "followerCount", "follower_count"]


def cle():
    if os.environ.get("ZERNIO_API_KEY"): return os.environ["ZERNIO_API_KEY"].strip()
    if os.path.exists(FICHIER_CLE):
        for l in open(FICHIER_CLE, encoding="utf-8-sig"):
            if l.strip().startswith("ZERNIO_API_KEY="): return l.split("=", 1)[1].strip().strip('"') or None
    return None


def appel(methode, chemin, params=None, corps=None, k=None):
    k = k or cle()
    if not k: raise RuntimeError("il manque ta clé Zernio : dans le tableau de bord, menu « Instagram », suis les 5 étapes")
    url = (chemin if chemin.startswith("http") else API + chemin) + ("?" + urllib.parse.urlencode(params) if params else "")
    h = {"Authorization": f"Bearer {k}", "Accept": "application/json"}
    data = None
    if corps is not None: data = json.dumps(corps).encode("utf-8"); h["Content-Type"] = "application/json"
    if methode == "POST": h["Idempotency-Key"] = str(uuid.uuid4())
    for essai in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=methode), timeout=120) as r:
                t = r.read(); return json.loads(t) if t else {}
        except urllib.error.HTTPError as e:
            texte = e.read().decode("utf-8", "replace")
            try: err = json.loads(texte).get("error") or {}
            except Exception: err = {}
            if isinstance(err, str): err = {"message": err}
            code = err.get("code", "")
            if e.code == 429 and essai < 2: time.sleep(int(e.headers.get("Retry-After") or 15)); continue
            if e.code == 401 and code == "reconnect_required":
                raise RuntimeError("un de tes comptes s'est déconnecté de Zernio : sur zernio.com, ouvre « Connections » et reconnecte-le (Instagram, LinkedIn, TikTok ou YouTube)")
            if e.code == 401: raise RuntimeError("ta clé Zernio est fausse ou supprimée : crée-en une nouvelle (tableau de bord > Connecter Instagram)")
            if e.code == 402: raise RuntimeError("Zernio demande un paiement : au-delà de 2 comptes reliés c'est payant (environ 6 $ par compte en plus et par mois). Garde 2 comptes, ou ajoute une carte sur zernio.com")
            if code == "duplicate_content": raise RuntimeError("cette même légende part déjà sur ce compte dans les 24 h : change-la un peu")
            if e.code == 422 and "linkedin" in texte.lower() and "duplicate" in texte.lower():
                raise RuntimeError("LinkedIn refuse un texte déjà publié, même il y a des semaines : réécris le post")
            raise RuntimeError(f"Zernio a refusé ({e.code}{' · ' + code if code else ''}) : {traduire((err.get('message') or texte)[:200])}")
        except urllib.error.URLError:
            if essai < 2: time.sleep(5); continue
            raise RuntimeError("pas d'internet, ou Zernio ne répond pas : vérifie ta connexion et réessaie")


def compte_linkedin(k=None):
    """Le compte LinkedIn relié à Zernio : {"id", "username", "nom"} (profil perso, ou sa page par défaut)."""
    comptes = [c for c in appel("GET", "/accounts", {"platform": "linkedin", "limit": 50}, k=k).get("data", []) if c.get("platform") == "linkedin"]
    ok = [c for c in comptes if c.get("status", "connected") == "connected"]
    if not ok:
        raise RuntimeError("aucun LinkedIn relié à Zernio : sur zernio.com, ouvre « Connections » > « New connection » > LinkedIn"
                           + (" (ton LinkedIn y est mais déconnecté : reconnecte-le)" if comptes else ""))
    c = ok[0]
    return {"id": c["id"], "username": (c.get("username") or "").lstrip("@"), "nom": c.get("displayName") or c.get("name") or c.get("username") or "LinkedIn"}


def compte_instagram(k=None):
    """Le compte Instagram relié à Zernio : {"id", "username"}."""
    comptes = [c for c in appel("GET", "/accounts", {"platform": "instagram", "limit": 50}, k=k).get("data", []) if c.get("platform") == "instagram"]
    ok = [c for c in comptes if c.get("status", "connected") == "connected"]
    if not ok:
        raise RuntimeError("aucun Instagram relié à Zernio : sur zernio.com, ouvre « Connections » > « New connection » > Instagram"
                           + (" (ton Instagram y est mais déconnecté : reconnecte-le)" if comptes else ""))
    return {"id": ok[0]["id"], "username": (ok[0].get("username") or "").lstrip("@")}


NOMS_RESEAUX = {"instagram": "Instagram", "linkedin": "LinkedIn", "tiktok": "TikTok", "youtube": "YouTube"}


def compte_reseau(plateforme, k=None):
    """Le compte TikTok ou YouTube relié à Zernio : {"id", "username", "nom"}."""
    n = NOMS_RESEAUX[plateforme]
    comptes = [c for c in appel("GET", "/accounts", {"platform": plateforme, "limit": 50}, k=k).get("data", []) if c.get("platform") == plateforme]
    ok = [c for c in comptes if c.get("status", "connected") == "connected"]
    if not ok:
        raise RuntimeError(f"aucun {n} relié à Zernio : sur zernio.com, ouvre « Connections » > « New connection » > {n}"
                           + (f" (ton {n} y est mais déconnecté : reconnecte-le)" if comptes else ""))
    c = ok[0]
    return {"id": c["id"], "username": (c.get("username") or "").lstrip("@"), "nom": c.get("displayName") or c.get("name") or c.get("username") or n}


def limites_tiktok(compte_id):
    """Ce que TikTok permet à CE compte : qui peut voir, commentaires / duo / collage, durée max. {} si TikTok ne répond pas."""
    try: return appel("GET", f"/accounts/{compte_id}/publishing-limits", {"mediaType": "video"}) or {}
    except RuntimeError: return {}


def _ts(t):
    """« 2026-11-18T17:30:00.000Z » -> « 2026-11-18T17:30:00+0000 » (le format que lit L'Analyste)."""
    if not t: return None
    try:
        d = datetime.fromisoformat(re.sub(r"\.\d+", "", str(t)).replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")
    except ValueError:
        return None


def _chiffre(m, quoi):
    for n in NOMS[quoi]:
        if m.get(n) is not None: return m[n]
    return None


def lire_posts(n=50):
    """Les n derniers posts avec leurs chiffres, au format de L'Analyste."""
    c = compte_instagram()
    params = {"accountId": c["id"], "include": "post", "sort": "published-desc", "limit": 100,
              "fromDate": (date.today() - timedelta(days=365)).isoformat(), "toDate": date.today().isoformat()}
    lignes, curseur, attente = [], None, 0
    while len(lignes) < n:
        r = appel("GET", "/metrics/posts", dict(params, **({"cursor": curseur} if curseur else {})))
        lignes += r.get("data", [])
        curseur = (r.get("pagination") or {}).get("nextCursor")
        if not curseur or not (r.get("pagination") or {}).get("hasMore"): break
    if lignes and not any((l.get("metrics") or {}) for l in lignes):
        raise RuntimeError("Zernio récupère encore tes posts Instagram (ça peut prendre jusqu'à 1 h après la connexion) : réessaie un peu plus tard")
    posts = []
    for l in lignes[:n]:
        m, p = l.get("metrics") or {}, l.get("post") or {}
        mpt, mt = (p.get("mediaProductType") or "").upper(), (p.get("mediaType") or "").upper()
        type_ = "REELS" if mpt in ("REELS", "REEL") or (mt == "VIDEO" and mpt != "FEED") else (mt or mpt or "?")
        w = _chiffre(m, "watch")
        posts.append({"id": l.get("platformPostId") or l.get("externalPostId") or l.get("postId"), "caption": p.get("content") or "",
                      "type": type_, "timestamp": _ts(l.get("publishedAt")), "permalink": l.get("platformPostUrl"),
                      "thumbnail_url": p.get("thumbnailUrl"), "media_url": None,
                      "views": _chiffre(m, "views"), "reach": _chiffre(m, "reach"), "likes": _chiffre(m, "likes"),
                      "comments": _chiffre(m, "comments"), "saves": _chiffre(m, "saves"), "shares": _chiffre(m, "shares"),
                      "watch_avg_s": round(w / 1000, 1) if w and w > 300 else (round(w, 1) if w else None)})
    posts = [p for p in posts if p["timestamp"]]
    if posts and not any(p["views"] is not None for p in posts):
        vus = sorted({k for l in lignes for k in (l.get("metrics") or {})})
        raise RuntimeError("Zernio ne donne pas encore les vues de tes posts (chiffres reçus : " + (", ".join(vus) or "aucun") + ") : réessaie dans 1 h")
    abonnes = None
    try:
        r = appel("GET", "/metrics/accounts", {"accountId": c["id"], "granularity": "day",
                                               "fromDate": (date.today() - timedelta(days=7)).isoformat(), "toDate": date.today().isoformat()})
        for row in reversed(r.get("data", [])):
            v = next(((row.get("metrics") or {}).get(x) for x in NOMS_ABONNES if (row.get("metrics") or {}).get(x) is not None), None)
            if v is not None: abonnes = v; break
    except RuntimeError:
        pass
    return {"profil": {"username": c["username"], "followers": abonnes}, "posts": posts}


def lire_posts_linkedin(n=50):
    """Les n derniers posts LinkedIn avec leurs chiffres. Profil perso : LinkedIn ne donne les chiffres
    QUE des posts publiés par Zernio (donc par le kit). Page entreprise : tous les posts."""
    c = compte_linkedin()
    params = {"accountId": c["id"], "include": "post", "sort": "published-desc", "limit": 100,
              "fromDate": (date.today() - timedelta(days=365)).isoformat(), "toDate": date.today().isoformat()}
    lignes, curseur = [], None
    while len(lignes) < n:
        r = appel("GET", "/metrics/posts", dict(params, **({"cursor": curseur} if curseur else {})))
        lignes += r.get("data", [])
        curseur = (r.get("pagination") or {}).get("nextCursor")
        if not curseur or not (r.get("pagination") or {}).get("hasMore"): break
    posts = []
    for l in lignes[:n]:
        m, p = l.get("metrics") or {}, l.get("post") or {}
        t = _ts(l.get("publishedAt"))
        if not t: continue
        posts.append({"id": l.get("platformPostId") or l.get("postId"), "texte": p.get("content") or "", "timestamp": t,
                      "lien": l.get("platformPostUrl"), "impressions": m.get("impressions") if m.get("impressions") is not None else m.get("views"),
                      "reach": m.get("reach"), "likes": m.get("likes"), "comments": m.get("comments"), "shares": m.get("shares"),
                      "clicks": m.get("clicks"), "type": (p.get("mediaType") or "texte").lower()})
    return {"compte": c["nom"], "posts": posts}


TYPES_MEDIA = {".mp4": "video/mp4", ".mov": "video/quicktime", ".m4v": "video/x-m4v", ".pdf": "application/pdf",
               ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif"}


def sorte_media(chemin):
    """video, document (PDF) ou image, d'après l'extension."""
    t = TYPES_MEDIA.get(os.path.splitext(chemin)[1].lower(), "")
    return "video" if t.startswith("video") else "document" if t == "application/pdf" else "image" if t.startswith("image") else None


def envoyer_video(chemin):
    """Envoie un fichier (vidéo, PDF ou image) chez Zernio, renvoie son lien public (gardé 7 jours s'il ne sert pas)."""
    ext = os.path.splitext(chemin)[1].lower()
    type_ = TYPES_MEDIA.get(ext, "video/mp4")
    taille = os.path.getsize(chemin)
    u = appel("POST", "/media/uploads", corps={"filename": os.path.basename(chemin), "contentType": type_, "size": taille})
    with open(chemin, "rb") as f:   # vers le stockage, pas vers l'API : sans la clé
        req = urllib.request.Request(u["uploadUrl"], data=f.read(), method="PUT", headers={"Content-Type": type_})
    try:
        with urllib.request.urlopen(req, timeout=900): pass
    except urllib.error.URLError as e:
        raise RuntimeError(f"l'envoi de la vidéo chez Zernio n'a pas marché ({e}) : vérifie ta connexion et réessaie")
    fin = appel("POST", f"/media/uploads/{u['id']}/complete")
    return fin.get("url") or u.get("url")


def programmer(video, legende, quand=None, compte=None):
    """quand = datetime avec fuseau (heure de l'ordi) ou None pour tout de suite. Renvoie le post Zernio."""
    compte = compte or compte_instagram()
    url = envoyer_video(video)
    corps = {"content": legende, "mediaItems": [{"type": "video", "url": url}],
             "platforms": [{"platform": "instagram", "accountId": compte["id"], "platformOptions": {"shareToFeed": True}}]}
    if quand is None: corps["publishNow"] = True
    else: corps["scheduledFor"] = (quand if quand.tzinfo else quand.astimezone()).isoformat(timespec="seconds")
    return appel("POST", "/posts", corps=corps)


def programmer_linkedin(texte, medias=(), quand=None, compte=None, titre_pdf=None, premier_commentaire=None):
    """Post LinkedIn : texte seul, ou texte + 1 vidéo, ou + 1 PDF (carrousel), ou + images (20 au plus). Renvoie le post Zernio."""
    compte = compte or compte_linkedin()
    items = [{"type": sorte_media(m), "url": envoyer_video(m)} for m in medias]
    options = {}
    if titre_pdf and any(i["type"] == "document" for i in items): options["documentTitle"] = titre_pdf[:200]
    if premier_commentaire: options["firstComment"] = premier_commentaire
    corps = {"content": texte, "platforms": [{"platform": "linkedin", "accountId": compte["id"], **({"platformOptions": options} if options else {})}]}
    if items: corps["mediaItems"] = items
    if quand is None: corps["publishNow"] = True
    else: corps["scheduledFor"] = (quand if quand.tzinfo else quand.astimezone()).isoformat(timespec="seconds")
    return appel("POST", "/posts", corps=corps)


TRADUCTIONS = [("too many posts", "TikTok bloque : trop de posts envoyés en 24 h. Réessaie demain, ou publie dans l'appli TikTok"),
                ("at capacity", "TikTok est saturé en ce moment : réessaie dans quelques heures, ou envoie-la en brouillon (--brouillon) et finis-la dans l'appli TikTok"),
                ("quota reached", "TikTok est saturé en ce moment : réessaie dans quelques heures, ou envoie-la en brouillon (--brouillon)"),
                ("privacy level", "TikTok refuse ce réglage « qui peut voir » pour ton compte : relance l'essai sans --prive"),
                ("spam_risk", "TikTok trouve ce post risqué (spam) : change la légende ou la vidéo"),
                ("5 pending drafts", "TikTok accepte 5 brouillons en attente au plus : finis-les ou supprime-les dans l'appli TikTok"),
                ("suspended", "ta chaîne YouTube est suspendue : vérifie-la sur YouTube"),
                ("quota", "YouTube a atteint sa limite d'envois pour aujourd'hui : réessaie demain"),
                ("permission", "il manque une autorisation : sur zernio.com, reconnecte le compte en acceptant tout")]


def traduire(msg):
    """Les refus de TikTok et YouTube, en clair."""
    bas = (msg or "").lower()
    return next((fr for en, fr in TRADUCTIONS if en in bas), msg)


def programmer_video(plateforme, video, texte, quand=None, compte=None, options=None):
    """TikTok ou YouTube : 1 vidéo + texte, maintenant (quand=None) ou à une heure. Renvoie le post Zernio.
    TikTok : options = privacyLevel, allowComment, allowDuet, allowStitch (+ draft). YouTube : title, visibility."""
    compte = compte or compte_reseau(plateforme)
    url = envoyer_video(video)
    opts = dict(options or {})
    if plateforme == "tiktok":   # TikTok l'exige : la personne a vu la vidéo et dit oui (le récapitulatif + son « oui »)
        opts.update(contentPreviewConfirmed=True, expressConsentGiven=True)
    if plateforme == "youtube":
        opts.setdefault("visibility", "public"); opts.setdefault("madeForKids", False)
    corps = {"content": texte, "mediaItems": [{"type": "video", "url": url}],
             "platforms": [{"platform": plateforme, "accountId": compte["id"], "platformOptions": opts}]}
    if quand is None: corps["publishNow"] = True
    else: corps["scheduledFor"] = (quand if quand.tzinfo else quand.astimezone()).isoformat(timespec="seconds")
    r = appel("POST", "/posts", corps=corps)
    post = r.get("post") if isinstance(r.get("post"), dict) else r
    leg = next((x for x in post.get("platforms", []) if x.get("platform") == plateforme), {})
    if post.get("status") == "failed" or leg.get("status") == "failed":   # Zernio répond 207 quand la plateforme refuse tout de suite
        e = leg.get("error") or {}
        raise RuntimeError(f"{NOMS_RESEAUX[plateforme]} a refusé : " + traduire((e.get("message") if isinstance(e, dict) else str(e)) or leg.get("errorMessage") or "raison inconnue"))
    return post


def attendre_publication(post_id, minutes=10, plateforme="instagram"):
    """Suit une publication immédiate. Renvoie (statut, lien du post, message d'erreur)."""
    for _ in range(minutes * 4):
        p = appel("GET", f"/posts/{post_id}")
        leg = next((x for x in p.get("platforms", []) if x.get("platform") == plateforme), {})
        st = leg.get("status") or p.get("status")
        if st in ("published", "failed", "cancelled") or p.get("status") in ("published", "failed", "partial", "cancelled"):
            e = leg.get("error") or {}
            msg = (e.get("message") or e.get("errorMessage") or json.dumps(e, ensure_ascii=False)[:200]) if e else leg.get("errorMessage")
            return st, leg.get("platformPostUrl"), msg
        time.sleep(15)
    return "en cours", None, None


if __name__ == "__main__":   # petit test : python zernio.py
    try: sys.stdout.reconfigure(encoding="utf-8")   # console Windows : accents sans plantage
    except Exception: pass
    try:
        c = compte_instagram(); print(f"OK : Zernio est relié à @{c['username']}.")
    except RuntimeError as e:
        print(f"Instagram : {e}")
    try:
        c = compte_linkedin(); print(f"OK : LinkedIn relié ({c['nom']}).")
    except RuntimeError as e:
        print(f"LinkedIn : {e}")
    for r in ("tiktok", "youtube"):
        try:
            c = compte_reseau(r); print(f"OK : {NOMS_RESEAUX[r]} relié ({c['nom']}).")
        except RuntimeError as e:
            print(f"{NOMS_RESEAUX[r]} : {e}")
