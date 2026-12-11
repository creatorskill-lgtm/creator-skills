"""Essai automatique du circuit Zernio, sans internet ni vrai compte : un faux serveur Zernio sur l'ordi.
Lancé par .github/workflows/essai.yml (Windows et Mac), depuis la racine du kit, avec le Python du kit :
  python .github/essai_zernio.py
Vérifie : la clé collée dans le tableau de bord, la lecture des chiffres, les leçons, le compte sans post,
la publication programmée et immédiate. Nettoie derrière lui."""
import json, os, re, subprocess, sys, threading, time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
KIT = Path(__file__).resolve().parent.parent
CLE = "sk_" + "a" * 64
ETAT = {"posts": True, "linkedin": False, "tiktok": False, "youtube": False}
POSTS = []


def lignes():
    if not ETAT["posts"]: return []
    maintenant = datetime.now(timezone.utc)
    out = []
    for i in range(12):
        t = maintenant - timedelta(days=2 + i * 2, hours=i)
        out.append({"platformPostId": f"179{i}", "platformPostUrl": f"https://www.instagram.com/reel/T{i}/", "accountId": "acc_1",
                    "publishedAt": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "syncStatus": "synced",
                    "metrics": {"views": (3000 if i % 2 else 1400) + i * 37, "reach": 900 + i * 50, "likes": 40 + i, "comments": 5, "saves": 10 + i, "shares": 3},
                    "post": {"content": ("Pourquoi tu stagnes ?" if i % 2 else "J'ai arrêté 3 mois") + f" n°{i}\nsuite", "mediaType": "video", "mediaProductType": "REELS"}})
    return out


def lignes_li():
    """8 posts LinkedIn : ceux de 7h30 (heure UTC) font 3 fois plus d'impressions."""
    maintenant = datetime.now(timezone.utc).replace(hour=7, minute=30, second=0, microsecond=0)
    return [{"platformPostId": f"urn:li:share:{i}", "platformPostUrl": f"https://www.linkedin.com/feed/update/urn:li:share:{i}/", "accountId": "acc_li",
             "publishedAt": (maintenant - timedelta(days=3 + i * 3, hours=0 if i % 2 else -9)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
             "metrics": {"impressions": 3000 + i if i % 2 else 1000 + i, "reach": 800, "likes": 20, "comments": 4, "shares": 1},
             "post": {"content": f"Accroche LinkedIn n°{i}\n\nsuite", "mediaType": "text"}} for i in range(8)]


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def rep(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def ok(self):
        if self.headers.get("Authorization") == "Bearer " + CLE: return True
        self.rep(401, {"error": {"code": "invalid_credentials", "message": "bad key"}}); return False
    def do_GET(self):
        if not self.ok(): return
        p = self.path
        if p.startswith("/v2/accounts") and "publishing-limits" not in p:
            comptes = [{"id": "acc_1", "platform": "instagram", "username": "essai.kit", "status": "connected"}]
            if ETAT["linkedin"]: comptes.append({"id": "acc_li", "platform": "linkedin", "username": "essai-li", "displayName": "Essai LinkedIn", "status": "connected"})
            if ETAT["tiktok"]: comptes.append({"id": "acc_tt", "platform": "tiktok", "username": "essai.tt", "displayName": "Essai TikTok", "status": "connected"})
            if ETAT["youtube"]: comptes.append({"id": "acc_yt", "platform": "youtube", "username": "essaiyt", "displayName": "Essai YouTube", "status": "connected"})
            return self.rep(200, {"data": comptes})
        if p.startswith("/v2/metrics/posts"):
            if "accountId=acc_li" in p: return self.rep(200, {"data": lignes_li(), "pagination": {"nextCursor": None, "hasMore": False}})
            return self.rep(200, {"data": lignes(), "pagination": {"nextCursor": None, "hasMore": False}})
        if p.startswith("/v2/metrics/accounts"): return self.rep(200, {"data": [{"metrics": {"followers": 321}}]})
        if re.match(r"/v2/accounts/acc_tt/publishing-limits", p):
            return self.rep(200, {"platform": "tiktok", "canPostMore": True, "creator": {"nickname": "essai.tt", "isVerified": False},
                                  "privacyLevels": [{"value": "PUBLIC_TO_EVERYONE", "label": "Public"}, {"value": "SELF_ONLY", "label": "Self"}],
                                  "postingLimits": {"maxVideoDurationSec": 600, "interactionSettings": {"allow_comment": {"enabled": True}, "allow_duet": {"enabled": True}, "allow_stitch": {"enabled": False}}}})
        m = re.match(r"/v2/posts/(\w+)", p)
        if m:
            if m.group(1) in ("post_tt", "post_yt"):
                r = {"post_tt": "tiktok", "post_yt": "youtube"}[m.group(1)]
                return self.rep(200, {"id": m.group(1), "platforms": [{"platform": r, "status": "published", "platformPostUrl": f"https://{r}.example/NEUF"}]})
            if m.group(1) == "post_li": return self.rep(200, {"id": "post_li", "platforms": [{"platform": "linkedin", "status": "published", "platformPostUrl": "https://www.linkedin.com/feed/update/urn:li:share:NEUF"}]})
            return self.rep(200, {"id": m.group(1), "platforms": [{"platform": "instagram", "status": "published", "platformPostUrl": "https://www.instagram.com/reel/NEUF/"}]})
        self.rep(404, {"error": {"code": "not_found"}})
    def do_PUT(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        assert self.headers.get("Authorization") is None, "la clé ne doit pas partir vers le stockage"
        self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()
    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if not self.ok(): return
        if self.path == "/v2/media/uploads": return self.rep(201, {"id": "up_1", "uploadUrl": f"http://127.0.0.1:{PORT}/stockage/up_1", "url": "https://cdn.example/up_1.mp4"})
        if self.path == "/v2/media/uploads/up_1/complete": return self.rep(200, {"id": "up_1", "url": "https://cdn.example/up_1.mp4", "status": "ready"})
        if self.path == "/v2/posts":
            POSTS.append(corps)
            assert "platformSpecificData" not in corps, corps
            pf = corps["platforms"][0]
            if pf["platform"] == "tiktok":
                o = pf["platformOptions"]
                assert pf["accountId"] == "acc_tt" and corps["mediaItems"][0]["type"] == "video", corps
                assert o["contentPreviewConfirmed"] is True and o["expressConsentGiven"] is True and o["privacyLevel"] and o["allowStitch"] is False, o
                if "REFUS" in corps["content"]:   # TikTok refuse tout de suite : Zernio répond 207
                    return self.rep(207, {"message": "Post created but publishing failed", "post": {"_id": "post_tt", "status": "failed",
                                          "platforms": [{"platform": "tiktok", "status": "failed", "errorMessage": "You have created too many posts in the last 24 hours via the API."}]}})
                return self.rep(201, {"post": {"id": "post_tt", "status": "scheduled", "platforms": [{"platform": "tiktok", "status": "pending"}]}})
            if pf["platform"] == "youtube":
                o = pf["platformOptions"]
                assert pf["accountId"] == "acc_yt" and 0 < len(o["title"]) <= 100 and o["visibility"] in ("public", "private") and o["madeForKids"] is False, o
                return self.rep(201, {"id": "post_yt"})
            if corps["platforms"][0]["platform"] == "linkedin":
                assert corps["platforms"][0]["accountId"] == "acc_li" and len(corps["content"]) <= 3000, corps
                assert corps.get("publishNow") or re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$", corps.get("scheduledFor", "")), corps
                return self.rep(201, {"id": "post_li"})
            assert corps["platforms"][0]["accountId"] == "acc_1" and corps["mediaItems"][0]["type"] == "video"
            assert corps.get("publishNow") or re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$", corps.get("scheduledFor", "")), corps
            return self.rep(201, {"id": "post_1"})
        self.rep(404, {"error": {"code": "not_found"}})


srv = ThreadingHTTPServer(("127.0.0.1", 0), Faux); PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["ZERNIO_API_URL"] = f"http://127.0.0.1:{PORT}/v2"
os.environ["PYTHONIOENCODING"] = "utf-8"


def lancer(args, dossier):
    r = subprocess.run([sys.executable] + args, cwd=KIT / dossier, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    print(f"$ {dossier}> python {' '.join(args)}\n{r.stdout}{r.stderr}")
    assert r.returncode == 0, f"échec : {args}"
    return r.stdout


PERSO = [KIT / "analyste" / f for f in (".env", "instagram.json", "donnees.json", "donnees-linkedin.json", "lecons.md", "lecons.json", "rapport.md")] + [KIT / "publieur" / "publications.md"]
sauve = {p: p.read_bytes() for p in PERSO if p.exists()}
try:
    sys.path.insert(0, str(KIT)); import tableau
    try: tableau.brancher_zernio("sk_court"); raise SystemExit("une fausse clé aurait dû être refusée")
    except ValueError as e: print("Clé fausse refusée :", e)
    assert tableau.brancher_zernio(CLE) == "essai.kit"
    assert tableau.cle_instagram() and tableau.instagram() == {"via": "zernio", "compte": "essai.kit", "linkedin": None, "tiktok": None, "youtube": None}, tableau.instagram()
    print("OK : clé collée dans le tableau de bord, compte @essai.kit")

    assert "essai.kit" in lancer(["zernio.py"], ".")
    rap = KIT / "analyste" / "rapport.md"; avant = rap.read_bytes() if rap.exists() else None
    lancer(["analyste.py", "--chiffres"], "analyste")
    d = json.loads((KIT / "analyste" / "donnees.json").read_text(encoding="utf-8"))
    assert len(d["posts"]) == 12 and d["profil"]["followers"] == 321 and d.get("lu_le"), d.get("profil")
    assert (KIT / "analyste" / "lecons.json").exists()
    assert (rap.read_bytes() if rap.exists() else None) == avant, "--chiffres ne doit pas toucher au rapport"
    lancer(["analyste.py"], "analyste"); assert (KIT / "analyste" / "rapport.md").exists()
    L = json.loads((KIT / "analyste" / "lecons.json").read_text(encoding="utf-8"))
    assert L["nb_posts"] == 12 and any(l["cle"] == "question" and l["marche"] for l in L["lecons"]), L["lecons"]
    a = tableau.etat()["analyste"]; assert a["mois"]["views"] > 0 and a["lecons"]
    print("OK : chiffres, rapport, leçons, tableau de bord")

    tableau.CHIFFRES.lancer()
    while tableau.CHIFFRES.en_cours: time.sleep(0.3)
    assert tableau.CHIFFRES.erreur is None, tableau.CHIFFRES.erreur
    print("OK : bouton Actualiser")

    video = "../monteur/clips/essai/final.mp4"
    (KIT / "publieur" / "legende-essai.txt").write_text("Pourquoi tu stagnes ?\nEssai.", encoding="utf-8")
    demain = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d 18:30")
    base = ["publier.py", "--video", video, "--legende", "legende-essai.txt"]
    sortie = lancer(base + ["--a", demain], "publieur")
    code = re.search(r"Code de cet essai : (\w+)", sortie).group(1)
    assert "PROGRAMMÉ" in lancer(base + ["--a", demain, "--publier", "--code", code], "publieur")
    code = re.search(r"Code de cet essai : (\w+)", lancer(base + ["--maintenant"], "publieur")).group(1)
    assert "PUBLIÉ" in lancer(base + ["--maintenant", "--publier", "--code", code], "publieur")
    assert "reel/NEUF" in (KIT / "publieur" / "publications.md").read_text(encoding="utf-8")
    print("OK : publication programmée et immédiate")

    # LinkedIn : pas relié → message clair ; relié → branchement, essai, mauvais code refusé, PDF programmé, texte publié
    li = KIT / "publieur" / "linkedin-essai.txt"
    li.write_text("J'ai perdu 3 clients en un mois. Pas à cause du prix.\n\nÀ cause de mes devis envoyés trop tard.\n\nEt toi, tu envoies tes devis quand ?", encoding="utf-8")
    try: tableau.verifier_linkedin(); raise SystemExit("LinkedIn pas relié aurait dû être refusé")
    except ValueError as e: print("LinkedIn pas relié :", e)
    ETAT["linkedin"] = True
    assert tableau.verifier_linkedin() == "Essai LinkedIn" and tableau.instagram()["linkedin"] == "Essai LinkedIn"
    assert tableau.etat()["publieur"]["linkedin"] == "Essai LinkedIn"
    pdf = KIT / "publieur" / "carrousel-essai.pdf"
    from PIL import Image
    Image.new("RGB", (1080, 1350), "white").save(pdf, "PDF", save_all=True, append_images=[Image.new("RGB", (1080, 1350), "black")])
    base = ["linkedin.py", "--texte", li.name, "--pdf", pdf.name, "--titre", "Mes devis", "--a", demain, "--lien", "https://exemple.com"]
    code = re.search(r"Code de cet essai : (\w+)", lancer(base, "publieur")).group(1)
    r = subprocess.run([sys.executable] + base + ["--publier", "--code", "ZZZZ"], cwd=KIT / "publieur", capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode != 0 and "ne correspond pas" in r.stdout + r.stderr, r.stdout + r.stderr
    n = len(POSTS)
    assert "PROGRAMMÉ" in lancer(base + ["--publier", "--code", code], "publieur")
    p = POSTS[n]; o = p["platforms"][0]["platformOptions"]
    assert p["mediaItems"][0]["type"] == "document" and o["documentTitle"] == "Mes devis" and o["firstComment"] == "https://exemple.com", p
    base = ["linkedin.py", "--texte", li.name, "--maintenant"]
    code = re.search(r"Code de cet essai : (\w+)", lancer(base, "publieur")).group(1)
    assert "PUBLIÉ" in lancer(base + ["--publier", "--code", code], "publieur")
    assert "urn:li:share:NEUF" in (KIT / "publieur" / "publications.md").read_text(encoding="utf-8")
    print("OK : LinkedIn (branchement, essai, code, PDF programmé, texte publié)")

    # Chiffres LinkedIn : l'Analyste les lit, trouve le meilleur moment, et le Publieur le prend
    sortie = lancer(["chiffres_linkedin.py"], "analyste")
    assert "8 posts lus" in sortie and "meilleur moment" in sortie, sortie
    dl = json.loads((KIT / "analyste" / "donnees-linkedin.json").read_text(encoding="utf-8"))
    assert dl["conseil"] and dl["impressions_mediane"] and len(dl["meilleurs"]) == 3, dl.get("conseil")
    assert "Tes chiffres LinkedIn" in lancer(["linkedin.py", "--creneau"], "publieur")
    assert tableau.etat()["publieur"]["linkedin_chiffres"]["moment"]
    assert "LinkedIn : 8 posts lus" in lancer(["analyste.py", "--chiffres"], "analyste")
    print("OK : chiffres LinkedIn et meilleur moment")

    # Instagram + LinkedIn d'un coup : un essai, un code commun, un « oui »
    base = ["partout.py", "--video", video, "--legende", "legende-essai.txt", "--texte-linkedin", li.name, "--a", demain]
    sortie = lancer(base, "publieur")
    code = re.search(r"Code commun de cet essai : (\w+)", sortie).group(1)
    r = subprocess.run([sys.executable] + base + ["--publier", "--code", "ZZZZ"], cwd=KIT / "publieur", capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode != 0 and "ne correspond pas" in r.stdout + r.stderr, r.stdout + r.stderr
    n = len(POSTS)
    sortie = lancer(base + ["--publier", "--code", code], "publieur")
    assert "Instagram et LinkedIn sont partis" in sortie, sortie
    faits = [p["platforms"][0]["platform"] for p in POSTS[n:]]
    assert faits == ["instagram", "linkedin"] and POSTS[-1]["mediaItems"][0]["type"] == "video", faits
    print("OK : Instagram + LinkedIn avec un seul code")

    # TikTok et YouTube Shorts : pas reliés → message clair ; reliés → essai, réglages TikTok, publication ; refus TikTok en clair
    try: tableau.verifier_reseau("tiktok"); raise SystemExit("TikTok pas relié aurait dû être refusé")
    except ValueError as e: print("TikTok pas relié :", e)
    ETAT["tiktok"] = ETAT["youtube"] = True
    assert tableau.verifier_reseau("tiktok") == "Essai TikTok" and tableau.verifier_reseau("youtube") == "Essai YouTube"
    pub = tableau.etat()["publieur"]; assert pub["tiktok"] == "Essai TikTok" and pub["youtube"] == "Essai YouTube", pub
    base = ["tiktok_youtube.py", "--sur", "tiktok", "--video", video, "--legende", "legende-essai.txt", "--a", demain]
    sortie = lancer(base, "publieur")
    assert "Qui peut voir : tout le monde" in sortie and "Collage : non" in sortie, sortie
    code = re.search(r"Code de cet essai : (\w+)", sortie).group(1)
    r = subprocess.run([sys.executable] + base + ["--publier", "--code", "ZZZZ"], cwd=KIT / "publieur", capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode != 0 and "ne correspond pas" in r.stdout + r.stderr, r.stdout + r.stderr
    assert "PROGRAMMÉ" in lancer(base + ["--publier", "--code", code], "publieur")
    base = ["tiktok_youtube.py", "--sur", "youtube", "--video", video, "--legende", "legende-essai.txt", "--titre", "Pourquoi tu stagnes", "--maintenant"]
    code = re.search(r"Code de cet essai : (\w+)", lancer(base, "publieur")).group(1)
    assert "PUBLIÉ" in lancer(base + ["--publier", "--code", code], "publieur")
    assert "youtube.example/NEUF" in (KIT / "publieur" / "publications.md").read_text(encoding="utf-8")
    assert "Bon moment pour TikTok" in lancer(["tiktok_youtube.py", "--sur", "tiktok", "--creneau"], "publieur")
    print("OK : TikTok programmé, YouTube Short publié")

    # Partout : Instagram + LinkedIn + TikTok + YouTube, un seul code ; un refus TikTok n'empêche pas les autres
    base = ["partout.py", "--video", video, "--legende", "legende-essai.txt", "--texte-linkedin", li.name, "--tiktok", "--youtube", "--titre-youtube", "Pourquoi tu stagnes", "--a", demain]
    code = re.search(r"Code commun de cet essai : (\w+)", lancer(base, "publieur")).group(1)
    n = len(POSTS)
    sortie = lancer(base + ["--publier", "--code", code], "publieur")
    assert "Instagram, LinkedIn, TikTok et YouTube sont partis" in sortie, sortie
    assert [p["platforms"][0]["platform"] for p in POSTS[n:]] == ["instagram", "linkedin", "tiktok", "youtube"]
    (KIT / "publieur" / "legende-tiktok-essai.txt").write_text("REFUS test", encoding="utf-8")
    base = ["partout.py", "--video", video, "--legende", "legende-essai.txt", "--tiktok", "--legende-tiktok", "legende-tiktok-essai.txt", "--youtube", "--a", demain]
    code = re.search(r"Code commun de cet essai : (\w+)", lancer(base, "publieur")).group(1)
    r = subprocess.run([sys.executable] + base + ["--publier", "--code", code], cwd=KIT / "publieur", capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = r.stdout + r.stderr
    assert r.returncode != 0 and "trop de posts" in out and "Instagram et YouTube sont bien partis, mais TikTok" in out, out
    print("OK : partout (4 réseaux, un seul code, refus TikTok en clair)")

    ETAT["posts"] = False
    assert "AUCUN POST" in lancer(["analyste.py", "--chiffres"], "analyste")
    assert json.loads((KIT / "analyste" / "donnees.json").read_text(encoding="utf-8")).get("aucun_post")
    print("OK : compte sans aucun post")
    print("\nZernio : tout est OK.")
finally:
    for p in PERSO:
        if p in sauve: p.write_bytes(sauve[p])
        elif p.exists(): p.unlink()
    for f in ("legende-essai.txt", "linkedin-essai.txt", "carrousel-essai.pdf", "legende-tiktok-essai.txt"): (KIT / "publieur" / f).unlink(missing_ok=True)
