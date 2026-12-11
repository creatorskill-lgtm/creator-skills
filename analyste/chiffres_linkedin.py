#!/usr/bin/env python3
"""L'Analyste, côté LinkedIn (Creator Skills) : lit les chiffres de tes posts LinkedIn par Zernio,
et trouve TON meilleur moment pour publier. Écrit donnees-linkedin.json (lu par le Publieur et le tableau de bord).

  python chiffres_linkedin.py          lit tes posts LinkedIn (il faut LinkedIn relié à Zernio)

Profil LinkedIn perso : LinkedIn ne donne les chiffres que des posts publiés par Zernio (donc par le kit).
Les chiffres arrivent donc au fil de tes publications avec le Publieur.
"""
import json, os, statistics, sys
from collections import defaultdict
from datetime import datetime, timezone

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "donnees-linkedin.json")
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOMENTS = [("tôt le matin", 6, 10), ("à midi", 10, 14), ("l'après-midi", 14, 17), ("le soir", 17, 23)]
MIN_POSTS = 6          # en dessous : pas assez pour un conseil, on garde le repère courant
MIN_PAR_CASE = 2       # un jour ou un moment doit avoir au moins 2 posts pour compter


def heure_locale(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S+0000").replace(tzinfo=timezone.utc).astimezone()


def moment(h):
    return next((nom for nom, a, b in MOMENTS if a <= h < b), None)


def analyser(posts):
    """La barre (impressions médianes), les meilleurs posts, et le meilleur jour + moment s'il y a assez de posts."""
    ok = [p for p in posts if p.get("impressions") is not None]
    a = {"nb_posts": len(ok), "posts": ok}
    if not ok: return a
    med = statistics.median(p["impressions"] for p in ok) or 1
    a["impressions_mediane"] = round(med)
    for p in ok:
        p["x"] = round(p["impressions"] / med, 2)
        p["heure_locale"] = heure_locale(p["timestamp"]).strftime("%Y-%m-%d %H:%M")
        p["accroche"] = (p.get("texte") or "").strip().splitlines()[0][:140] if p.get("texte") else ""
    a["meilleurs"] = sorted(ok, key=lambda p: -p["impressions"])[:3]
    a["conseil"] = None
    if len(ok) < MIN_POSTS: return a
    par_jour, par_moment, heures = defaultdict(list), defaultdict(list), defaultdict(list)
    for p in ok:
        d = heure_locale(p["timestamp"])
        par_jour[d.weekday()].append(p["x"])
        m = moment(d.hour)
        if m: par_moment[m].append(p["x"]); heures[m].append(d.hour * 60 + d.minute)
    jours = {j: statistics.median(v) for j, v in par_jour.items() if len(v) >= MIN_PAR_CASE}
    moms = {m: statistics.median(v) for m, v in par_moment.items() if len(v) >= MIN_PAR_CASE}
    if not jours or not moms: return a
    j = max(jours, key=jours.get); m = max(moms, key=moms.get)
    x = lambda v: f"x{v:.1f}".replace(".", ",")
    minutes = int(statistics.median(heures[m]) // 15 * 15)
    if jours[j] < 1.1:   # aucun jour ne sort du lot : on garde mardi, mercredi ou jeudi
        j, quel_jour = None, "aucun jour ne sort du lot (on garde mardi, mercredi ou jeudi)"
    else:
        quel_jour = f"le {JOURS[j]} fait {x(jours[j])}"
    a["conseil"] = {"jour": j, "heure": f"{minutes // 60:02d}:{minutes % 60:02d}",
                    "pourquoi": f"Tes chiffres LinkedIn : {m} fait {x(moms[m])} par rapport à ton post moyen ({a['impressions_mediane']} impressions), "
                                f"{quel_jour}. Sur {len(ok)} posts."
                                + (" C'est une piste, pas encore une règle (moins de 15 posts)." if len(ok) < 15 else "")}
    return a


def lire():
    """Lit LinkedIn par Zernio et écrit donnees-linkedin.json. Renvoie le résumé, ou lève RuntimeError."""
    sys.path.insert(0, os.path.dirname(ICI)); import zernio
    if not zernio.cle(): raise RuntimeError("Zernio n'est pas branché : tableau de bord, menu « Instagram »")
    d = zernio.lire_posts_linkedin()
    a = analyser(d["posts"])
    a.update({"compte": d["compte"], "lu_le": datetime.now().astimezone().isoformat(timespec="seconds")})
    with open(SORTIE, "w", encoding="utf-8") as f: json.dump(a, f, ensure_ascii=False, indent=1)
    return a


def resume(a):
    if not a["nb_posts"]:
        return ("LinkedIn : aucun post avec des chiffres pour l'instant. Normal sur un profil perso : "
                "LinkedIn ne donne les chiffres que des posts publiés par le kit.")
    t = f"LinkedIn : {a['nb_posts']} posts lus, {a['impressions_mediane']} impressions pour un post moyen."
    c = a.get("conseil")
    return t + (f" Ton meilleur moment : {('le ' + JOURS[c['jour']]) if c['jour'] is not None else 'mardi, mercredi ou jeudi'} vers {c['heure']}." if c else
                f" Pas encore assez de posts pour ton meilleur moment ({MIN_POSTS} au moins).")


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    try: a = lire()
    except RuntimeError as e: sys.exit(f"Problème : {e}")
    print("OK : " + resume(a) + " Chiffres : donnees-linkedin.json")


if __name__ == "__main__":
    main()
