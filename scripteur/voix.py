#!/usr/bin/env python3
"""Le Scripteur : apprend ta façon de parler à partir de 3 à 10 de tes vidéos.
Marche sur Mac et Windows. Gratuit : Whisper tourne sur ton ordi (rien n'est envoyé en ligne).

  python voix.py <dossier de tes vidéos>          -> transcrit jusqu'à 10 vidéos du dossier
  python voix.py <lien1> <lien2> <lien3> ...      -> liens Instagram, TikTok ou YouTube (tes vidéos publiques)
  python voix.py --demo                           -> essai sans rien installer, sur exemple/videos-transcrites/
  Options : --max 10 (nombre de vidéos), --minutes 3 (minutes lues par vidéo), --langue fr (sinon trouvée seule)

Sortie : voix-transcriptions.md (tes vidéos mot pour mot + tes chiffres de parole).
ChatGPT le lit ensuite pour écrire voix.md (ta façon de parler).
"""
import re, sys
from collections import Counter
from datetime import date
from pathlib import Path

from commun import ICI, VIDEOS, Probleme, console_utf8, est_lien, recuperer_et_transcrire

SORTIE = ICI / "voix-transcriptions.md"
VIDE = set("""a à ai aie as au aux avec avoir ça ce ceci cela celle celles celui ces cet cette ceux chez ci comme d dans de des
du elle elles en es est et été être eu fait faire il ils j je l la le les leur leurs lui m ma mais me même mes moi mon n ne
ni nos notre nous on ont ou où par pas pour qu que quel quelle qui s sa sans se ses si son sont sur t ta te tes toi ton tu
un une vos votre vous y c qu' est-ce là oui non plus très tout tous toute toutes bien aussi alors donc car parce puis ont
était sera suis c'est j'ai j'avais c'était n'est qu'il qu'on d'un d'une l'a j'étais m'a t'as s'il j'en y'a sommes êtes vont va vais peux peut faut avez avons as ai eux ici voilà quand comment pourquoi combien""".split())
TICS = ["en fait", "du coup", "genre", "franchement", "en vrai", "tu vois", "vous voyez", "voilà", "bref", "bon", "grave",
        "littéralement", "concrètement", "honnêtement", "carrément", "ok", "bah", "ben", "quoi", "tu sais", "écoute",
        "attends", "sérieux", "clairement", "j'avoue", "trop", "de ouf", "en gros", "à la base", "le truc", "c'est-à-dire"]


def trouver_sources(args, maxi):
    sources = []
    for a in args:
        p = Path(a).expanduser()
        if est_lien(a):
            sources.append(a)
        elif p.is_dir():
            vids = sorted((f for f in p.iterdir() if f.suffix.lower() in VIDEOS and not f.name.startswith(".")),
                          key=lambda f: f.stat().st_mtime, reverse=True)
            sources += [str(f) for f in vids]
        elif p.is_file():
            sources.append(str(p))
        else:
            raise Probleme(f"je ne trouve pas « {a} » : donne un dossier, un fichier vidéo ou un lien qui commence par https://")
    if not sources:
        raise Probleme("je n'ai trouvé aucune vidéo : donne un dossier avec tes vidéos (.mp4, .mov…) ou des liens")
    return sources[:maxi]


def mots(texte):
    return re.findall(r"[a-zàâäçéèêëîïôöùûüœ']+(?:-[a-zàâäçéèêëîïôöùûüœ]+)*", texte.lower())


def chiffres(textes):
    """Les chiffres de ta parole, calculés pour de vrai (ChatGPT ne doit pas les deviner)."""
    tout = "\n".join(textes)
    phrases = [p for t in textes for p in t.split("\n") if p.strip()]
    longueurs = [len(mots(p)) for p in phrases] or [0]
    m = mots(tout)
    nb = max(len(m), 1)
    tu = sum(m.count(k) for k in ("tu", "te", "toi", "ton", "ta", "tes")) + len(re.findall(r"\bt'", tout.lower()))
    vous = sum(m.count(k) for k in ("vous", "votre", "vos"))
    pleins = Counter(w for w in m if w not in VIDE and len(w) > 2 and not w.endswith("'"))
    bas = tout.lower()
    tics = sorted(((t, len(re.findall(r"(?<![\w'])" + re.escape(t) + r"(?![\w'])", bas))) for t in TICS), key=lambda x: -x[1])
    tics = [(t, n) for t, n in tics if n >= 2]
    # expressions de 2-3 mots qui reviennent dans au moins 2 vidéos
    vus = Counter()
    par_video = Counter()
    for t in textes:
        mm = mots(t)
        gr = set()
        for n in (2, 3):
            for i in range(len(mm) - n + 1):
                g = tuple(mm[i:i + n])
                if all(w in VIDE for w in g):
                    continue
                vus[g] += 1
                gr.add(g)
        par_video.update(gr)
    expr = [(" ".join(g), c) for g, c in vus.most_common(200) if c >= 3 and par_video[g] >= 2][:15]
    questions = sum(1 for p in phrases if p.rstrip().endswith("?"))
    return {
        "mots": len(m), "phrases": len(phrases),
        "mots_par_phrase": round(sum(longueurs) / len(longueurs), 1),
        "courtes": round(100 * sum(1 for x in longueurs if x <= 8) / len(longueurs)),
        "longues": round(100 * sum(1 for x in longueurs if x >= 20) / len(longueurs)),
        "questions": round(100 * questions / max(len(phrases), 1)),
        "tu": tu, "vous": vous, "je": round(1000 * sum(m.count(k) for k in ("je", "j'", "moi", "mon", "ma", "mes")) / nb, 1),
        "frequents": pleins.most_common(25), "tics": tics, "expressions": expr,
    }


def ecrire(videos, demo=False):
    textes = [v["texte"] for v in videos]
    c = chiffres(textes)
    if c["tu"] > 2 * max(c["vous"], 1): adresse = "tutoiement (« tu »)"
    elif c["vous"] > 2 * max(c["tu"], 1): adresse = "vouvoiement (« vous »)"
    else: adresse = "mélange de « tu » et « vous » : à vérifier avec la personne"
    L = [f"# Transcriptions pour apprendre ta voix{' (EXEMPLE)' if demo else ''}", "",
         f"Fait le {date.today().isoformat()} · {len(videos)} vidéos · {c['mots']} mots en tout.",
         "ChatGPT : sers-toi de ce fichier pour écrire voix.md. Les chiffres ci-dessous sont calculés, ne les change pas.", "",
         "## Tes chiffres de parole", "",
         f"- Longueur moyenne d'une phrase : {c['mots_par_phrase']} mots",
         f"- Phrases courtes (8 mots ou moins) : {c['courtes']} % · phrases longues (20 mots ou plus) : {c['longues']} %",
         f"- Phrases qui sont des questions : {c['questions']} %",
         f"- « tu » et ses formes : {c['tu']} fois · « vous » et ses formes : {c['vous']} fois → {adresse}",
         f"- « je / moi / mon » : {c['je']} pour 1 000 mots", "",
         "## Tes petits mots qui reviennent (tics)", ""]
    L += [f"- « {t} » : {n} fois" for t, n in c["tics"]] or ["- aucun tic net (moins de 2 fois chacun)"]
    L += ["", "## Tes expressions (reviennent dans au moins 2 vidéos)", ""]
    L += [f"- « {e} » : {n} fois" for e, n in c["expressions"]] or ["- pas assez de vidéos pour en voir"]
    L += ["", "## Tes mots les plus fréquents (sans les petits mots)", "",
          ", ".join(f"{w} ({n})" for w, n in c["frequents"]), "",
          "## Comment tu commences et comment tu finis", ""]
    for i, v in enumerate(videos, 1):
        ph = [p for p in v["texte"].split("\n") if p.strip()]
        L.append(f"- Vidéo {i} · début : « {ph[0]} » · fin : « {ph[-1]} »")
    L += ["", "## Tes vidéos mot pour mot", ""]
    for i, v in enumerate(videos, 1):
        L += [f"### Vidéo {i} : {v['nom']} ({len(mots(v['texte']))} mots, langue : {v['langue']})", "", v["texte"], ""]
    SORTIE.write_text("\n".join(L) + "\n", encoding="utf-8")
    return c


def main():
    console_utf8()
    argv = sys.argv[1:]
    def option(nom, defaut, typ):
        if nom in argv:
            i = argv.index(nom)
            try: val = typ(argv[i + 1])
            except (IndexError, ValueError): sys.exit(f"Problème : après {nom}, mets une valeur (ex. {nom} {defaut}).")
            del argv[i:i + 2]
            return val
        return defaut
    maxi = option("--max", 10, int)
    minutes = option("--minutes", 3.0, float)
    langue = option("--langue", None, str)
    demo = "--demo" in argv
    argv = [a for a in argv if a != "--demo"]

    if demo:
        dossier = ICI / "exemple" / "videos-transcrites"
        videos = [{"nom": f.stem, "texte": f.read_text(encoding="utf-8").strip(), "langue": "fr"} for f in sorted(dossier.glob("*.txt"), key=lambda f: (int(re.match(r"\d+", f.stem).group()) if re.match(r"\d+", f.stem) else 999, f.stem))]
    else:
        if not argv:
            sys.exit("Donne-moi un dossier avec tes vidéos, ou 3 à 10 liens de tes vidéos. Pour un essai : python voix.py --demo")
        try: sources = trouver_sources(argv, maxi)
        except Probleme as e: sys.exit(f"Problème : {e}.")
        videos, ratees = [], []
        for i, s in enumerate(sources, 1):
            court = s if est_lien(s) else Path(s).name
            print(f"[{i}/{len(sources)}] Je transcris {court}…", flush=True)
            try:
                nom, texte, lg = recuperer_et_transcrire(s, langue, minutes)
                videos.append({"nom": nom, "texte": texte, "langue": lg})
            except Probleme as e:
                print(f"   Problème : {e}.", flush=True)
                ratees.append(court)
                if "pas d'internet" in str(e) or "il manque" in str(e) or "ffmpeg" in str(e):
                    break
        if not videos:
            sys.exit("Aucune vidéo n'a pu être transcrite : lis le message juste au-dessus.")
        if ratees:
            print(f"Vidéos sautées : {', '.join(ratees)}")
    c = ecrire(videos, demo)
    print(f"OK : {len(videos)} vidéo{'s' if len(videos) > 1 else ''}, {c['mots']} mots. Fichier : voix-transcriptions.md")
    if len(videos) < 3:
        print("Attention : moins de 3 vidéos. Ta voix sera moins juste : ajoute-en si tu peux.")


if __name__ == "__main__":
    main()
