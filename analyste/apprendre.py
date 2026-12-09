#!/usr/bin/env python3
"""Ce que l'équipe apprend de tes posts (Creator Skills).

Après chaque lecture de tes chiffres, compare tes posts entre eux : accroche en question ou pas, avec un chiffre ou pas,
heure, format… et garde seulement ce qui fait une vraie différence sur assez de posts.
Juge aussi chaque post publié avec ton équipe, 48 h après sa sortie.

  python apprendre.py      -> relit donnees.json et réécrit lecons.md + lecons.json (lancé tout seul par analyste.py)

Sortie : lecons.md (lu par le Scripteur, l'Analyste et le Publieur avant d'écrire) + lecons.json (pour le tableau de bord).
Rien n'est inventé : chaque leçon dit sur combien de posts elle repose.
"""
import json, os, re, statistics, sys, unicodedata
from datetime import datetime, timezone

ICI = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(ICI)
MIN_POSTS = 8        # en dessous, pas de leçon : trop peu de posts pour comparer
MIN_GROUPE = 4       # chaque côté de la comparaison a au moins 4 posts
EFFET = 1.3          # +30 % de vues au moins (ou -23 %) pour parler de différence
JUGE_APRES_H = 48    # un post se juge 48 h après sa sortie

def premiere_ligne(t): return next((l.strip() for l in (t or "").splitlines() if l.strip()), "")
def mots(t): return re.findall(r"[\wÀ-ÿ']+", t.lower())

def creneau(h):
    return "matin" if h < 11 else "midi" if h < 14 else "après-midi" if h < 18 else "soir"

# (clé, ce que le post a, test, règle quand ça marche, règle quand ça ne marche pas)
TRAITS = [
    ("question", "une question dans l'accroche", lambda p: "?" in premiere_ligne(p["caption"]),
     "Ouvre plus souvent sur une question.", "Évite d'ouvrir sur une question : affirme."),
    ("chiffre", "un chiffre dans l'accroche", lambda p: bool(re.search(r"\d", premiere_ligne(p["caption"]))),
     "Mets un chiffre vrai dans l'accroche.", "Les chiffres dans l'accroche ne t'aident pas : ouvre sur une situation."),
    ("tu", "une accroche qui dit « tu »", lambda p: bool({"tu", "t'", "toi", "ton", "ta", "tes"} & set(mots(premiere_ligne(p["caption"])))),
     "Parle directement à la personne (« tu ») dès la 1re phrase.", "Ouvre plutôt sur toi ou sur une situation que sur « tu »."),
    ("vecu", "une accroche qui raconte ton vécu (« je », « j'ai »)", lambda p: bool({"je", "j'ai", "j'étais", "j'avais", "mon", "ma", "mes"} & set(mots(premiere_ligne(p["caption"])))),
     "Raconte plus souvent un moment que tu as vécu.", "Ton vécu en accroche marche moins : ouvre sur le problème de ta cible."),
    ("interdit", "une erreur ou un interdit dans l'accroche", lambda p: bool({"erreur", "erreurs", "arrête", "arrêtez", "jamais", "stop", "faux", "piège", "évite"} & set(mots(premiere_ligne(p["caption"])))),
     "Ouvre sur une erreur ou un interdit (« Arrête de… »).", "Les accroches « erreur / arrête » marchent moins chez toi."),
    ("courte", "une accroche courte (8 mots ou moins)", lambda p: 0 < len(mots(premiere_ligne(p["caption"]))) <= 8,
     "Garde l'accroche courte : 8 mots au plus.", "Tes accroches courtes marchent moins : donne plus de contexte."),
    ("legende_longue", "une légende longue (plus de 300 caractères)", lambda p: len(p["caption"] or "") > 300,
     "Les légendes longues marchent chez toi : développe.", "Garde la légende courte (1 à 3 lignes)."),
    ("reel", "un reel", lambda p: p.get("type") == "REELS",
     "Fais surtout des reels.", "Tes reels font moins que tes autres formats : alterne plus."),
    ("weekend", "publié le week-end", lambda p: p.get("jour") in ("samedi", "dimanche"),
     "Publie aussi le week-end.", "Évite le week-end : publie en semaine."),
] + [(f"c_{c}", f"publié {'le ' if c != 'midi' else 'à '}{c}", (lambda c: lambda p: creneau(p["heure"]) == c)(c),
      f"Publie plutôt {'le ' if c != 'midi' else 'à '}{c}.", f"Évite de publier {'le ' if c != 'midi' else 'à '}{c}.")
     for c in ("matin", "midi", "après-midi", "soir")]


def norme(t):
    t = unicodedata.normalize("NFKD", premiere_ligne(t)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()[:60]


def publications():
    """Les posts publiés avec l'équipe (publieur/publications.md) : 1re ligne de la légende et lien."""
    p = os.path.join(KIT, "publieur", "publications.md")
    if not os.path.exists(p): return []
    out = []
    for l in open(p, encoding="utf-8"):
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if len(c) >= 4 and c[0][:2] == "20": out.append({"date": c[0], "ligne": c[2], "lien": c[3]})
    return out


def apprendre(posts, maintenant=None):
    maintenant = maintenant or datetime.now(timezone.utc)
    P = [p for p in posts if p.get("x") is not None and p.get("heure") is not None]
    pubs = publications()
    cles = {norme(x["ligne"]) for x in pubs if norme(x["ligne"])}
    liens = {x["lien"].rstrip("/") for x in pubs if x["lien"].startswith("http")}
    for p in P:
        p["equipe"] = (p.get("permalink") or "").rstrip("/") in liens or (norme(p.get("caption")) in cles if norme(p.get("caption")) else False)

    lecons = []
    if len(P) >= MIN_POSTS:
        for cle, nom, test, faire, eviter in TRAITS:
            oui = [p["x"] for p in P if test(p)]; non = [p["x"] for p in P if not test(p)]
            if len(oui) < MIN_GROUPE or len(non) < MIN_GROUPE: continue
            mo, mn = statistics.median(oui), statistics.median(non)
            if not mn or not mo: continue
            r = mo / mn
            if r >= EFFET or r <= 1 / EFFET:
                plus = r >= 1
                lecons.append({"cle": cle, "trait": nom, "effet": round(r, 2), "n": len(oui), "n_autres": len(non), "marche": plus,
                               "texte": (f"{nom[0].upper() + nom[1:]} : x{str(round(r, 1)).replace('.', ',')} de vues" if plus
                                         else f"{nom[0].upper() + nom[1:]} : {round((1 - r) * 100)} % de vues en moins"),
                               "regle": faire if plus else eviter})
        # un seul créneau horaire (le plus fort), pas 4 leçons d'heure qui se répètent
        heures = sorted([l for l in lecons if l["cle"].startswith("c_")], key=lambda l: -abs(l["effet"] - 1))
        lecons = [l for l in lecons if not l["cle"].startswith("c_")] + heures[:1]
        lecons.sort(key=lambda l: -max(l["effet"], 1 / l["effet"]))
        lecons = lecons[:6]

    def age_h(p):
        try: return (maintenant - datetime.strptime(p["timestamp"], "%Y-%m-%dT%H:%M:%S%z")).total_seconds() / 3600
        except (ValueError, KeyError, TypeError): return None
    equipe = []
    for p in sorted([p for p in P if p["equipe"]], key=lambda p: p["timestamp"], reverse=True):
        a = age_h(p)
        if a is not None and a < JUGE_APRES_H: verdict = "trop tôt"
        else: verdict = "au-dessus" if p["x"] >= 1.3 else "en dessous" if p["x"] < 0.7 else "dans ta moyenne"
        equipe.append({"date": p["timestamp"], "accroche": premiere_ligne(p["caption"])[:110], "x": p["x"], "vues": p.get("views"),
                       "lien": p.get("permalink"), "verdict": verdict, "age_h": round(a) if a is not None else None,
                       "traits": [nom for cle, nom, test, *_ in TRAITS if not cle.startswith("c_") and cle != "reel" and test(p)][:3]})
    juges = [e["x"] for e in equipe if e["verdict"] != "trop tôt"]
    avant = [p["x"] for p in P if not p["equipe"]]
    comparaison = ({"equipe": round(statistics.median(juges), 2), "avant": round(statistics.median(avant), 2), "n_equipe": len(juges), "n_avant": len(avant)}
                   if len(juges) >= 3 and len(avant) >= 3 else None)
    return {"maj": maintenant.astimezone().isoformat(timespec="seconds"), "nb_posts": len(P), "min_posts": MIN_POSTS,
            "lecons": lecons, "posts_equipe": equipe[:10], "comparaison": comparaison}


def ecrire(r):
    json.dump(r, open(os.path.join(ICI, "lecons.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    L = ["# Ce que l'équipe a appris de tes posts", "",
         f"Mis à jour le {r['maj'][:16].replace('T', ' à ')} · {r['nb_posts']} posts comparés. Écrit par apprendre.py : ne pas modifier à la main.", ""]
    if r["nb_posts"] < r["min_posts"]:
        L += [f"Pas encore de leçon : il faut au moins {r['min_posts']} posts pour comparer (il y en a {r['nb_posts']}).",
              "En attendant, suis le profil (`../profil.md`) et la structure des viraux.", ""]
    elif not r["lecons"]:
        L += ["Aucune différence nette pour l'instant : tes posts se ressemblent. Teste des choses nouvelles (1 post sur 5).", ""]
    else:
        ok = [l for l in r["lecons"] if l["marche"]]; ko = [l for l in r["lecons"] if not l["marche"]]
        if ok: L += ["## À appliquer (ça marche chez toi)", ""] + [f"- {l['regle']} ({l['texte']}, sur {l['n']} posts contre {l['n_autres']})" for l in ok] + [""]
        if ko: L += ["## À éviter (ça marche moins chez toi)", ""] + [f"- {l['regle']} ({l['texte']}, sur {l['n']} posts contre {l['n_autres']})" for l in ko] + [""]
    if r["posts_equipe"]:
        L += ["## Les posts faits avec l'équipe", ""]
        for e in r["posts_equipe"]:
            L.append(f"- {e['date'][:10]} · « {e['accroche']} » · " + ("trop tôt pour juger (moins de 48 h)" if e["verdict"] == "trop tôt"
                     else f"x{str(e['x']).replace('.', ',')} de ta barre : {e['verdict']}"))
        L.append("")
    c = r["comparaison"]
    if c: L += [f"Posts faits avec l'équipe : x{str(c['equipe']).replace('.', ',')} de ta barre en moyenne ({c['n_equipe']} posts), contre x{str(c['avant']).replace('.', ',')} pour les autres ({c['n_avant']} posts).", ""]
    open(os.path.join(ICI, "lecons.md"), "w", encoding="utf-8").write("\n".join(L))


if __name__ == "__main__":
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    try: d = json.load(open(os.path.join(ICI, "donnees.json"), encoding="utf-8"))
    except (OSError, ValueError): sys.exit("Pas encore de chiffres : lance d'abord python analyste.py")
    r = apprendre(d.get("posts", [])); ecrire(r)
    print(f"OK : {len(r['lecons'])} leçon(s) sur {r['nb_posts']} posts. Voir lecons.md")
