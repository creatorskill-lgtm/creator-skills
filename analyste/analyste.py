#!/usr/bin/env python3
"""L'Analyste (Creator Skills, édition ChatGPT) : lit les vrais chiffres de ton compte Instagram et sort un rapport simple.
Marche sur Mac et Windows, gratuit, rien à installer à part Python (aucune bibliothèque en plus).

  python analyste.py              -> lit ton compte Instagram via Zernio (clé ZERNIO_API_KEY dans le fichier .env, écrite par le tableau de bord)
                                     ou, à défaut, via l'ancienne clé Meta (IG_TOKEN)
  python analyste.py --demo       -> essai sans compte, sur exemple/demo.json
  python analyste.py --posts 60   -> nombre de posts à lire (défaut 50)

  python analyste.py --chiffres -> les chiffres seulement (bouton « Actualiser » du tableau de bord)

Sortie : rapport.md (à lire par toi et par ChatGPT) + donnees.json (les chiffres bruts) + lecons.md (ce que l'équipe apprend, voir apprendre.py).
Compte sans aucun post : « AUCUN POST », pas d'erreur.
Le fichier .env (à côté de ce script) contient 2 lignes :
  IG_TOKEN=ta_cle_instagram
  IG_USER_ID=ton_identifiant   (facultatif : retrouvé tout seul s'il manque)
"""
import json, os, statistics, sys, urllib.error, urllib.parse, urllib.request
from collections import defaultdict
from datetime import datetime, timezone

ICI = os.path.dirname(os.path.abspath(__file__))
API = "https://graph.instagram.com/v22.0"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def lire_env():
    env = {}
    p = os.path.join(ICI, ".env")
    if os.path.exists(p):
        for l in open(p, encoding="utf-8"):
            if "=" in l and not l.strip().startswith("#"):
                k, v = l.split("=", 1); env[k.strip()] = v.strip().strip('"')
    env.update({k: v for k, v in os.environ.items() if k in ("IG_TOKEN", "IG_USER_ID")})
    return env


def get(chemin, token, **params):
    params["access_token"] = token
    url = f"{API}/{chemin}?{urllib.parse.urlencode(params)}" if not chemin.startswith("http") else chemin
    try:
        with urllib.request.urlopen(url, timeout=30) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "replace")
        try: code = json.loads(msg).get("error", {}).get("code")
        except Exception: code = None
        clair = {190: "ta clé Instagram a expiré ou est fausse : refais-en une (LISEZMOI.md, partie 3)",
                 10: "il manque un droit à ta clé (instagram_business_manage_insights)",
                 200: "il manque un droit à ta clé (instagram_business_manage_insights)",
                 4: "trop de demandes à Instagram : réessaie dans 1 heure", 17: "trop de demandes à Instagram : réessaie dans 1 heure"}
        raise RuntimeError(clair.get(code) or f"Instagram a refusé ({e.code}) : {msg[:200]}")
    except urllib.error.URLError:
        raise RuntimeError("pas d'internet, ou Instagram ne répond pas : vérifie ta connexion et réessaie")


def lire_compte(token, user_id, n):
    if not user_id: user_id = get("me", token, fields="user_id")["user_id"]
    profil = get(user_id, token, fields="username,followers_count,media_count")
    posts, page = [], get(f"{user_id}/media", token, fields="id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count,thumbnail_url,media_url", limit=50)
    while page and len(posts) < n:
        posts += page.get("data", [])
        nxt = page.get("paging", {}).get("next")
        page = get(nxt, token) if nxt and len(posts) < n else None
    sortie = []
    for p in posts[:n]:
        reel = p.get("media_product_type") == "REELS"
        voulu = ["views", "reach", "saved", "shares"] + (["ig_reels_avg_watch_time"] if reel else [])
        m = {}
        try:
            for x in get(f"{p['id']}/insights", token, metric=",".join(voulu)).get("data", []):
                m[x["name"]] = x["values"][0]["value"] if x.get("values") else x.get("total_value", {}).get("value")
        except RuntimeError:   # une métrique refusée = on les demande une par une
            for k in voulu:
                try:
                    x = get(f"{p['id']}/insights", token, metric=k)["data"][0]; m[k] = x["values"][0]["value"]
                except Exception: print(f"  (chiffre « {k} » indisponible pour le post {p['id']})")
        sortie.append({"id": p["id"], "caption": p.get("caption", ""), "type": "REELS" if reel else p.get("media_type", "?"),
                       "timestamp": p["timestamp"], "permalink": p.get("permalink"), "thumbnail_url": p.get("thumbnail_url"), "media_url": p.get("media_url"), "views": m.get("views"), "reach": m.get("reach"),
                       "likes": p.get("like_count"), "comments": p.get("comments_count"), "saves": m.get("saved"), "shares": m.get("shares"),
                       "watch_avg_s": round(m["ig_reels_avg_watch_time"] / 1000, 1) if m.get("ig_reels_avg_watch_time") else None})
    return {"profil": {"username": profil.get("username"), "followers": profil.get("followers_count")}, "posts": sortie}


def heure_locale(ts):
    return datetime.strptime(ts.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z").astimezone()


def analyser(d):
    P = [p for p in d["posts"] if p.get("views") is not None]
    if not P: sys.exit("Aucun post avec des vues : vérifie que le compte est un compte pro (créateur ou entreprise).")
    med = statistics.median(p["views"] for p in P) or 1
    for p in P:
        p["x"] = round(p["views"] / med, 2)
        p["hook"] = " / ".join(l.strip() for l in (p.get("caption") or "").strip().split("\n")[:2] if l.strip())[:110]
        dt = heure_locale(p["timestamp"]); p["jour"], p["heure"] = JOURS[dt.weekday()], dt.hour
        r = max(p.get("reach") or p["views"], 1)
        p["enreg_100"] = round(100 * (p.get("saves") or 0) / r, 1); p["partages_100"] = round(100 * (p.get("shares") or 0) / r, 1)
        p["vues_par_personne"] = round(p["views"] / r, 2) if p.get("reach") else None
        p["engagement"] = round(100 * sum((p.get(k) or 0) for k in ("likes", "comments", "saves", "shares")) / max(p.get("reach") or p["views"], 1), 1)
    def groupe(cle):
        g = defaultdict(list)
        for p in P: g[p[cle]].append(p["views"])
        return sorted(((k, len(v), int(statistics.median(v))) for k, v in g.items()), key=lambda x: -x[2])
    # 30/11 (juge) : le modèle recopie ces « faits » au lieu de calculer : 0 erreur de comparaison
    def medi(k): v=[p[k] for p in P if p.get(k) is not None]; return statistics.median(v) if v else None
    M = {k: medi(k) for k in ("enreg_100", "partages_100", "watch_avg_s", "comments")}
    noms = {"enreg_100": "enregistrements pour 100", "partages_100": "partages pour 100", "watch_avg_s": "secondes regardées", "comments": "commentaires"}
    for p in P:
        f = []
        for k, nom in noms.items():
            v, m = p.get(k), M[k]
            if v is None or not m: continue
            if v >= 1.3 * m: f.append(f"{nom} : {v} (fort, médiane {m})")
            elif v <= 0.7 * m: f.append(f"{nom} : {v} (faible, médiane {m})")
        p["faits"] = " ; ".join(f) or "rien ne sort du lot"
    dates = sorted(heure_locale(p["timestamp"]) for p in P)
    semaines = max((dates[-1] - dates[0]).days / 7, 1)
    return {"mediane_vues": int(med), "nb_posts": len(P), "posts_par_semaine": round(len(P) / semaines, 1),
            "top": sorted(P, key=lambda p: -p["views"])[:min(5, len(P) // 2 or 1)],
            "flop": [p for p in sorted(P, key=lambda p: p["views"]) if p["x"] < 0.7][:3],
            "vue_moy_mediane": statistics.median([p["watch_avg_s"] for p in P if p.get("watch_avg_s")] or [0]),
            "par_format": groupe("type"), "par_jour": groupe("jour"), "par_heure": groupe("heure"), "posts": P}


def rapport(d, a):
    L = [f"# Rapport de l'Analyste : @{d['profil'].get('username') or '?'}", "",
         f"- Abonnés : {d['profil'].get('followers') or 'inconnu'}",
         f"- Posts analysés : {a['nb_posts']} · rythme : {a['posts_par_semaine']} par semaine",
         f"- Vues médianes d'un post : {a['mediane_vues']} (la barre : au-dessus = ça marche, en dessous = ça ne marche pas)", "",
         f"## Ce qui marche (top {len(a['top'])})", "", "Pourquoi : « enreg. » et « partages » pour 100 personnes touchées (le signe qu'un post plaît vraiment), « vue moy. » = secondes regardées en moyenne (médiane du compte : " + str(a["vue_moy_mediane"]) + " s).", "",
         "| Vues | x médiane | Enreg./100 | Partages/100 | Comm. | Vue moy. (s) | Format | Jour et heure | Accroche | Faits |", "|---|---|---|---|---|---|---|---|---|---|"]
    for p in a["top"]:
        L.append(f"| {p['views']} | x{p['x']} | {p['enreg_100']} | {p['partages_100']} | {p.get('comments') or 0} | {p.get('watch_avg_s') or '-'} | {p['type']} | {p['jour']} {p['heure']}h | {p['hook']} | {p['faits']} |")
    L += ["", "## Ce qui ne marche pas (sous x0,7 de la médiane)", ""]
    if not a["flop"]: L.append("Pas de vrai flop : aucun post n'est sous x0,7 de la médiane.")
    else:
        L += ["| Vues | x médiane | Enreg./100 | Partages/100 | Comm. | Vue moy. (s) | Accroche | Faits |", "|---|---|---|---|---|---|---|---|"]
        for p in a["flop"]:
            L.append(f"| {p['views']} | x{p['x']} | {p['enreg_100']} | {p['partages_100']} | {p.get('comments') or 0} | {p.get('watch_avg_s') or '-'} | {p['hook']} | {p['faits']} |")
    autres = [p for p in a["posts"] if p not in a["top"] and p not in a["flop"] and p["faits"] != "rien ne sort du lot"]
    if autres:
        L += ["", "## À noter aussi", ""] + [f"- {p['views']} vues, « {p['hook']} » : {p['faits']}" for p in autres]
    L += ["", "## Par format (vues médianes)", ""] + [f"- {k} : {m} vues ({n} posts)" for k, n, m in a["par_format"]]
    L += ["", "## Meilleurs moments pour publier (vues médianes, heure de ton ordi)", ""]
    L += [f"- {k} : {m} vues ({n} posts)" for k, n, m in a["par_jour"][:3]]
    L += [f"- vers {k}h : {m} vues ({n} posts)" for k, n, m in a["par_heure"][:3]]
    # 30/11 (juge) : créneaux conseillés = au-dessus de la médiane, 1 seul créneau de nuit max, complétés par 12h et 18h (heures sûres)
    bons = [h for h, n, m in a["par_heure"] if m >= a["mediane_vues"]]
    cr, nuit_pris = [], False
    for h in bons + [18, 12, 20]:
        nuit_h = h >= 22 or h < 6
        if h in cr or (nuit_h and nuit_pris): continue
        cr.append(h); nuit_pris = nuit_pris or nuit_h
        if len(cr) == 3: break
    L += ["", "## Créneaux à utiliser dans le calendrier", "", "Créneaux conseillés : " + ", ".join(f"{h}h" for h in cr) + " (au-dessus de la médiane ou heures sûres ; 1 seul créneau de nuit maximum)."]
    nuit = [h for h, n, m in a["par_heure"][:3] if h >= 22 or h < 6]
    if nuit: L += ["", f"> Créneaux de nuit ({', '.join(str(h)+'h' for h in nuit)}) : c'est l'heure de TON ordi. Vérifie que c'est bien ton fuseau avant de publier à ces heures."]
    if a["nb_posts"] < 15:
        L += ["", f"> Attention : seulement {a['nb_posts']} posts. Les jours et heures ne sont pas fiables sous 15 posts : les prendre comme une piste, pas une règle."]
    L += ["", "## Tous les posts", "", "| Date | Vues | Portée | J'aime | Comm. | Enreg. | Partages | Vue moy. (s) | Accroche |", "|---|---|---|---|---|---|---|---|---|"]
    for p in sorted(a["posts"], key=lambda p: p["timestamp"], reverse=True):
        L.append(f"| {p['timestamp'][:10]} | {p['views']} | {p.get('reach') or '-'} | {p.get('likes') or 0} | {p.get('comments') or 0} | {p.get('saves') or 0} | {p.get('shares') or 0} | {p.get('watch_avg_s') or '-'} | {p['hook']} |")
    return "\n".join(L) + "\n"


def lire_linkedin(seul=False):
    """Si LinkedIn est relié à Zernio : ses chiffres aussi (donnees-linkedin.json). Jamais bloquant pour Instagram."""
    if "--demo" in sys.argv: return False
    try:
        import chiffres_linkedin
        print("OK : " + chiffres_linkedin.resume(chiffres_linkedin.lire()))
        return True
    except Exception as e:
        if seul or not any(x in str(e) for x in ("aucun LinkedIn", "pas branché")): print(f"(LinkedIn pas lu : {e})")
        return False


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")   # console Windows : accents et « … » sans plantage
    except Exception: pass
    n = int(sys.argv[sys.argv.index("--posts") + 1]) if "--posts" in sys.argv else 50
    if "--demo" in sys.argv:
        d = json.load(open(os.path.join(ICI, "exemple", "demo.json"), encoding="utf-8"))
    else:
        env = lire_env()
        sys.path.insert(0, os.path.dirname(ICI)); import zernio
        if zernio.cle():
            print("Je lis ton compte Instagram (via Zernio)…")
            try: d = zernio.lire_posts(n)
            except RuntimeError as e:
                if "aucun Instagram" in str(e) and lire_linkedin(seul=True):   # entrepreneur qui n'a relié que LinkedIn
                    return print("Pas d'Instagram relié : j'ai lu seulement LinkedIn.")
                sys.exit(f"Problème : {e}")
        elif env.get("IG_TOKEN"):
            print("Je lis ton compte Instagram…")
            try: d = lire_compte(env["IG_TOKEN"], env.get("IG_USER_ID"), n)
            except RuntimeError as e: sys.exit(f"Problème : {e}")
        else:
            sys.exit("Il manque ta clé Instagram : dans le tableau de bord, clique sur « Connecter Instagram » et suis les étapes. Pour un essai : python analyste.py --demo")
    lu_le = datetime.now().astimezone().isoformat(timespec="seconds")
    if not [p for p in d["posts"] if p.get("views") is not None]:
        # compte qui débute (ou Zernio pas encore synchronisé) : pas une erreur, le tableau de bord et l'Analyste le savent
        json.dump({"profil": d["profil"], "posts": [], "aucun_post": True, "lu_le": lu_le},
                  open(os.path.join(ICI, "donnees.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("AUCUN POST : ton compte n'a pas encore de post avec des vues. Normal si tu débutes "
              "(si tu viens de connecter Instagram, Zernio peut mettre 1 h à récupérer tes posts).")
        lire_linkedin()
        return
    a = analyser(d)
    a["lu_le"] = lu_le
    json.dump({"profil": d["profil"], **{k: v for k, v in a.items() if k != "posts"}, "posts": a["posts"]},
              open(os.path.join(ICI, "donnees.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:   # ce que l'équipe apprend de tes posts (lecons.md), à chaque lecture
        import apprendre
        apprendre.ecrire(apprendre.apprendre(a["posts"]))
    except Exception as e:
        print(f"(Leçons pas mises à jour : {e})")
    lire_linkedin()
    if "--chiffres" in sys.argv:   # le bouton « Actualiser » du tableau de bord : les chiffres seulement, le rapport et le bilan écrit ne bougent pas
        return print(f"OK : {a['nb_posts']} posts lus. Chiffres : donnees.json")
    open(os.path.join(ICI, "rapport.md"), "w", encoding="utf-8").write(rapport(d, a))
    print(f"OK : {a['nb_posts']} posts lus. Rapport : rapport.md")


if __name__ == "__main__":
    main()
