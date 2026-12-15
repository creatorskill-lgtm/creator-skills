#!/usr/bin/env python3
"""Le Scripteur : vérifie un script avant de le montrer (longueur des viraux utilisés, mots copiés, tournures IA,
minutage, promesse de gains, fin déjà utilisée).
Marche sur Mac et Windows, rien à installer.

  python verifier.py scripts/2026-11-30-sujet.md    -> vérifie ce script
  python verifier.py --fins                         -> liste les phrases de fin déjà utilisées (pour ne pas les répéter)

Le script doit être sous un titre « ## Script » dans le fichier.
"""
import re, sys, unicodedata
from pathlib import Path

ICI = Path(__file__).resolve().parent
SCRIPTS = ICI / "scripts"
sys.path.insert(0, str(ICI))
from commun import fourchette, viral_semaine  # noqa: E402
VIRAL = r"((?:bibliotheque-viraux|viraux|transcriptions)/[^\s·,;»)]+\.(?:md|txt))"

IA = ["plongeon", "en somme", "crucial", "cruciale", "révolutionn", "dans un monde où", "il est essentiel",
      "il est important de", "incontournable", "véritable", "au cœur de", "décortiqu", "sans plus attendre", "booster",
      "game changer", "game-changer", "dans cette vidéo", "pov", "arrête de scroller", "personne ne te dit",
      "le secret que", "en conclusion", "n'hésite pas", "n'hésitez pas", "levier", "optimiser", "explorer", "découvre",
      "voici pourquoi", "laisse-moi te", "imagine un monde", "en un mot", "boostez", "propulser", "transformer ta vie",
      "à l'ère de", "dans le paysage", "tirer parti", "un véritable", "fascinant", "captivant", "redéfinir",
      "tenter", "tenté", "réclam", "rédige", "allégé", "patienter", "s'avère", "s'avérer", "craign", "craindre",
      "paraître", "insistant", "démarrer", "montant", "confier", "confié"]
PLAN = [r"\b\d+\s?-\s?\d+\s?s\b", r"\(\s*\d+\s?s", r"\b\d+s\b", r"\b\d{1,2}:\d{2}\b", r"\[\s*\d", r"\(plan",
        r"\bplan (large|serré|rapproché)\b", r"\bslide\b", r"\blégende\b", r"texte à l'écran", r"\bb-?roll\b",
        r"\[(musique|intro|transition)", r"\bhook\s*:", r"\bcta\s*:"]
GAINS = [r"(gagn\w*|génér\w*|rapport\w*|encaiss\w*|touch\w*)\b.{0,40}\d[\d\s.,]*\s?(k\b|k€|€|euros?|dollars?|\$)",
         r"\bgaranti", r"devenir riche", r"revenus? passifs?", r"libert[ée] financi[èe]re", r"argent facile",
         r"\d[\d\s.,]*\s?(k€|€|euros?)\s+par\s+(mois|jour|semaine)"]
CONTRE = ["mais", "pourtant", "faux", "arrête", "jamais", "personne", "contrairement", "au lieu", "erreur", "mensonge",
          "on t'a dit", "on vous a dit", "pas ce que", "en réalité", "en vrai", "rien à voir", "stop", "oublie", "pire"]
NOMBRES = ["deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze", "quinze", "vingt",
           "trente", "quarante", "cinquante", "soixante", "cent", "mille", "million", "moitié"]


def section_script(texte):
    m = re.search(r"^##\s*Script\s*$(.*?)(?=^##\s|\Z)", texte, re.M | re.S | re.I)
    return m.group(1).strip() if m else None


def norm(t):
    t = unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def derniere_phrase(script):
    lignes = [l.strip() for l in script.split("\n") if l.strip()]
    if not lignes: return ""
    phrases = re.split(r"(?<=[.!?…])\s+", lignes[-1])
    return phrases[-1].strip()


def fins_existantes(sauf=None):
    fins = []
    for f in sorted(SCRIPTS.glob("*.md")) if SCRIPTS.exists() else []:
        if sauf and f.resolve() == Path(sauf).resolve(): continue
        s = section_script(f.read_text(encoding="utf-8"))
        if s: fins.append((f.name, derniere_phrase(s)))
    return fins


def suites(texte, n):
    m = norm(texte.replace("'", " ").replace("’", " ")).split()
    return {" ".join(m[i:i + n]) for i in range(len(m) - n + 1)}


def copies(script, source, n):
    """Les suites de n mots du script qu'on retrouve telles quelles dans la source."""
    return sorted(suites(script, n) & suites(source, n))


def chiffres_repris(script, source):
    """Les « chiffre + mot » de la source qu'on retrouve dans le script (ex. « onze clients »)."""
    nb = "|".join(NOMBRES + ["onze", "cent", "cents"])
    motif = rf"\b(\d[\d\s.,]*|(?:{nb})s?)\s+([a-zàâäçéèêëîïôöùûüœ]+)"
    src = {f"{a.strip()} {b}" for a, b in re.findall(motif, source.lower())}
    scr = {f"{a.strip()} {b}" for a, b in re.findall(motif, script.lower())}
    return sorted(src & scr)


# 30/11 soir : seulement les tics de remplissage. « Alors », « Et », « Écoute »… gardés : les viraux s'en servent.
LIANTS = ["franchement", "en fait", "en vrai", "du coup", "bon", "tu vois", "vous voyez", "bref",
          "voilà", "genre", "en gros", "bah", "ben", "honnêtement", "concrètement", "clairement"]
IMPERATIFS = set("""fais faites prends prenez écris écrivez choisis choisissez ouvre ouvrez note notez envoie envoyez regarde
regardez ajoute ajoutez mets mettez dis dites garde gardez compte comptez relance relancez montre montrez enregistre
enregistrez abonne abonnez va allez commence commencez arrête arrêtez essaie essayez teste testez pose posez demande
demandez lis lisez trouve trouvez repère repérez fixe fixez calcule calculez multiplie multipliez supprime supprimez
change changez remplace remplacez réécris réécrivez appelle appelez bloque bloquez prépare préparez vérifie vérifiez
copie copiez colle collez partage partagez commente commentez publie publiez passe passez reprends reprenez annonce
annoncez propose proposez coche cochez réponds répondez aide aidez refuse refusez souviens rappelle rappelez imagine imaginez sors sortez relis relisez""".split())


VIDES_LONGS = {"cette", "c'est", "parce", "quand", "comme", "depuis", "aussi", "juste", "avant", "apres", "toujours",
               "encore", "jamais", "rien", "meme", "alors", "votre", "notre", "leurs", "avait", "avais", "etait", "faire",
               "client", "clients"}


def phrases_de(s):
    return [x.strip() for x in re.split(r"(?<=[.!?…])\s+|\n", s) if x.strip()]


def est_imperatif(ph):
    sans = re.sub(r"«[^»]*»|\"[^\"]*\"", " ", ph.lower())
    for bout in sans.split(","):
        m = re.match(r"\s*([a-zàâäçéèêëîïôöùûüœ]+)(?:-(?:moi|toi|le|la|les|lui|leur|en|y|nous|vous))*\b", bout)
        if m and m.group(1) in IMPERATIFS:
            return True
    return False


def videos_anciennes(vtt):
    parts = re.split(r"^### Vidéo \d+.*$", vtt.split("## Tes vidéos mot pour mot")[-1], flags=re.M)
    return [x for x in parts[1:] if x.strip()]


def mots_pleins(texte):
    return {w for w in norm(texte.replace("'", " ").replace("’", " ")).split() if len(w) >= 4}


def viraux_utilises(entier):
    """Les fichiers de viraux cités dans la ligne « Viraux : » du script."""
    m = re.search(r"^Viraux\s*:\s*(.+)$", entier, re.M)
    if not m: return []
    vus = []
    for x in re.findall(VIRAL + r"|semaine\.json#(S\d+)", m.group(1)):
        f = viral_semaine(x[1], ICI) if x[1] else ICI / x[0].strip("`")
        if f not in vus: vus.append(f)
    return vus


def corps_viral(f):
    """Le texte d'un viral : la transcription (viraux/, transcriptions/) ou l'accroche d'une fiche de la bibliothèque."""
    t = f.read_text(encoding="utf-8")
    if f.suffix == ".md":
        return " ".join(re.findall(r"«([^»]*)»", "\n".join(l for l in t.splitlines() if "ccroche" in l)))
    parts = t.split("\n\n", 1)
    return parts[1] if len(parts) > 1 and ":" in parts[0] else t


def mots_viral(f):
    t = f.read_text(encoding="utf-8")
    m = re.search(r"^[-*\s]*Mots\s*:\s*(\d+)", t, re.M)
    if m: return int(m.group(1))
    return len(corps_viral(f).split()) if f.suffix == ".txt" else 0


def verifier(chemin):
    p = Path(chemin)
    if not p.exists(): sys.exit(f"Problème : je ne trouve pas {chemin}.")
    s = section_script(p.read_text(encoding="utf-8"))
    if s is None: sys.exit("Problème : il manque le titre « ## Script » dans le fichier.")
    bloque, conseil = [], []
    nb = len(re.findall(r"\S+", re.sub(r"\s[–\-—:]\s", " ", s)))
    entier = p.read_text(encoding="utf-8")
    sources = viraux_utilises(entier)
    if not sources:
        bloque.append("ligne « Viraux : » absente (ex. « Viraux : bibliotheque-viraux/13-x.md » ou « Viraux : semaine.json#S08 ») : "
                      "le script reprend la structure d'un vrai viral (AGENTS.md, étape 2)")
    manquants = [str(f.relative_to(ICI)) for f in sources if not f.exists()]
    for m_ in manquants:
        bloque.append(f"je ne trouve pas le viral « {m_} » (ligne « Viraux : »)")
    mots_v = [mots_viral(f) for f in sources if f.exists()]
    mots_v = [x for x in mots_v if x]
    if mots_v:
        bas_, haut_, med_ = fourchette(mots_v)
        if not bas_ <= nb <= haut_:
            bloque.append(f"longueur : {nb} mots. Il faut entre {bas_} et {haut_} mots (le viral modèle en fait {med_})"
                          + (" : coupe ce qui ne fait pas avancer" if nb > haut_ else " : ajoute un détail vrai de LA MÊME histoire, jamais une 2e histoire ni une phrase pour faire des mots"))
        lv = re.search(r"^Longueur visée\s*:\s*(\d+)\s*à\s*(\d+)", entier, re.M)
        if not lv or (int(lv.group(1)), int(lv.group(2))) != (bas_, haut_):
            bloque.append(f"écris la ligne « Longueur visée : {bas_} à {haut_} mots » sous « D'où vient le sujet »")
    # 30/11 soir : jamais les mots d'un viral (5 mots de suite), ni ses chiffres, ni son accroche.
    for f in sources:
        if not f.exists() or "transcriptions/" in f.as_posix(): continue
        src = corps_viral(f)
        c = copies(s, src, 5)
        if c:
            bloque.append(f"mots copiés du viral {f.name} (« {c[0]} ») : reprends sa STRUCTURE, jamais ses mots")
        if f.suffix == ".txt":
            ch = chiffres_repris(s, src)
            if ch:
                bloque.append(f"chiffres du viral {f.name} repris : {', '.join('« ' + x + ' »' for x in ch[:3])} → seulement ses chiffres à elle ou lui")
    bas = s.lower()
    for k in IA:
        if re.search(r"(?<![\w])" + re.escape(k), bas):
            bloque.append(f"tournure qui sonne IA ou interdite : « {k} »")
    for r in PLAN:
        m = re.search(r, bas)
        if m: bloque.append(f"minutage ou consigne de tournage/montage dans le texte à dire : « {m.group(0)} »")
    for r in GAINS:
        m = re.search(r, bas)
        if m: bloque.append(f"ressemble à une promesse de gains : « {m.group(0).strip()} »")
    if "—" in s: bloque.append("tiret long « — » : remplace-le par un point ou une virgule")
    if "**" in s or re.search(r"^\s*[-*•]\s", s, re.M) or re.search(r"^\s*#", s, re.M):
        bloque.append("mise en forme dans le script (gras, puces ou titres) : du texte simple seulement")
    fin = derniere_phrase(s)
    for nom, autre in fins_existantes(sauf=p):
        if norm(fin) and norm(fin) == norm(autre):
            bloque.append(f"même phrase de fin que {nom} : « {fin} » (une fin différente par vidéo)")
    m = re.search(r"^Transcription\s*:\s*(\S+)", entier, re.M)
    if m:
        src = ICI / m.group(1)
        if not src.exists():
            bloque.append(f"je ne trouve pas la transcription {m.group(1)} (ligne « Transcription : »)")
        else:
            st = src.read_text(encoding="utf-8")
            c = copies(s, st, 5)
            if len(c) >= 2:
                bloque.append(f"{len(c)} bouts de phrase copiés de la vidéo reprise (ex. « {c[0]} ») : réécris avec ses mots à lui")
            lignes_src = [l for l in st.split("\n") if l.strip()]
            if lignes_src and " ".join(norm(fin).split()[:3]) == " ".join(norm(lignes_src[-1]).split()[:3]):
                bloque.append(f"la fin reprend la tournure de la vidéo d'origine (« {lignes_src[-1]} ») : change-la")
            ch = chiffres_repris(s, st)
            if ch:
                bloque.append(f"chiffres de l'autre créateur repris comme les siens : {', '.join('« ' + x + ' »' for x in ch)}")
    vt = ICI / "voix-transcriptions.md"
    if vt.exists():
        vtt = vt.read_text(encoding="utf-8")
        debut = " ".join(norm(fin).split()[:3])
        for ancienne in re.findall(r"· fin : « (.*?) »$", vtt, re.M):
            if norm(fin) and norm(fin) == norm(ancienne):
                bloque.append(f"même phrase de fin qu'une de ses anciennes vidéos : « {fin} » (une fin différente par vidéo)")
            elif len(debut.split()) == 3 and " ".join(norm(ancienne).split()[:3]) == debut:
                bloque.append(f"la fin commence comme une ancienne fin (« {ancienne} ») : change la tournure")
        tics = re.findall(r"^- « (.+?) » : \d+ fois", vtt.split("## Tes expressions")[0], re.M)
        dits = [x for x in tics if re.search(rf"(?<![\w']){re.escape(x)}(?![\w'])", bas)]
        if tics and not dits:
            conseil.append(f"aucun de ses petits mots ({', '.join(tics[:5])}) : mets-en 1 ou 2, en fin de phrase, pour que ça sonne comme elle ou lui")
        hors = re.sub(r"«[^»]*»", " ", bas)
        if "→ tutoiement" in vtt and re.search(r"\b(vous|votre|vos)\b", hors):
            bloque.append("il dit « tu » dans ses vidéos, mais le script dit « vous » : garde « tu » partout")
        if "→ vouvoiement" in vtt and re.search(r"\b(tu|ton|ta|tes|toi)\b", hors):
            bloque.append("il dit « vous » dans ses vidéos, mais le script dit « tu » : garde « vous » partout")
        corps = vtt.split("## Tes vidéos mot pour mot")[-1]
        phrases_siennes = {norm(x) for x in re.split(r"(?<=[.!?…])\s+|\n", corps) if len(x.split()) >= 5 and not x.startswith("#")}
        for ph in re.split(r"(?<=[.!?…])\s+|\n", s):
            if len(ph.split()) >= 5 and norm(ph) in phrases_siennes:
                bloque.append(f"phrase recopiée telle quelle de ses vidéos : « {ph.strip()} » (dis-la avec des mots neufs, et seulement dans sa propre histoire)")
        mots_v = max(len(corps.split()), 1)
        ne_v = len(re.findall(r"\b(ne|n')\s*\w+\s+(pas|plus|jamais|rien)\b", corps.lower()))
        ne_s = len(re.findall(r"\b(ne|n')\s*\w+\s+(pas|plus|jamais|rien)\b", bas))
        ne_hors = re.findall(r"\b(?:ne|n')\s*\w+\s+(?:pas|plus|jamais|rien)\b", re.sub(r"«[^»]*»", " ", bas))
        if ne_v * 200 / mots_v < 1 and ne_hors:
            bloque.append(f"négation écrite « {ne_hors[0]} » : à l'oral elle dit « c'est pas », « j'avais pas » → enlève le « ne »")
        c = copies(s, vtt, 6)
        if len(c) >= 8:
            bloque.append(f"{len(c)} bouts de phrase repris de ses anciennes vidéos (ex. « {c[0]} ») : c'est refaire une vidéo déjà faite. Une ancienne histoire = 2 phrases max, racontée autrement")
    # 1. aucune phrase ne commence par un liant ou un tic
    for ph in phrases_de(s):
        debut_ph = ph.lower().lstrip("«\"' ")
        for l in LIANTS:
            if re.match(rf"{re.escape(l)}(?![\w'])", debut_ph):
                bloque.append(f"phrase qui commence par « {l} » : « {ph[:50]} » → enlève-le ou mets-le en fin de phrase")
                break
    # 2. un même tic 2 fois
    tics_connus = set(LIANTS)
    if vt.exists():
        tics_connus |= set(re.findall(r"^- « (.+?) » : \d+ fois", vt.read_text(encoding="utf-8").split("## Tes expressions")[0], re.M))
    for x in sorted(tics_connus):
        n = len(re.findall(rf"(?<![\w']){re.escape(x)}(?![\w'])", bas))
        if n >= 2 and x not in ("puis", "donc", "alors", "ensuite"):
            bloque.append(f"« {x} » revient {n} fois → garde-le 1 seule fois")
    # 30/11 soir : la structure vient des viraux, plus d'un squelette imposé (action, geste, explications…).
    toutes = phrases_de(s)
    appel = len(toutes) > 2 and len(toutes[-1].split()) <= 6 and est_imperatif(toutes[-1])
    fin_i = len(toutes) - 2 if appel else len(toutes) - 1
    # 4b3. 30/11 : deux scripts du lot ne finissent pas avec la même tournure.
    def tournure(f):
        w = norm(f.replace("'", " ").replace("’", " ")).split()
        return " ".join(w[:2]), {x for x in w if x in ("raconte", "dis", "commente", "enregistre", "envoie", "abonne")}
    if toutes:
        t1, v1 = tournure(toutes[fin_i])
        for nom, autre in fins_existantes(sauf=p):
            t2, v2 = tournure(autre)
            if t1 == t2 or (v1 and v1 & v2 and t1.split()[:1] == t2.split()[:1]):
                bloque.append(f"même tournure de fin que {nom} (« {autre[:50]} ») : une fin différente par script")
                break
    # 4d. un même mot plein répété
    compte = {}
    for w in norm(bas.replace("'", " ")).split():
        if len(w) >= 5 and w not in VIDES_LONGS: compte[w] = compte.get(w, 0) + 1
    for w, n in compte.items():
        if n >= 3 and w[:5] not in {x[:5] for x in norm(toutes[0]).split()}:
            conseil.append(f"« {w} » revient {n} fois → varie ou supprime")
    # 5. pas une vieille vidéo redite
    if vt.exists():
        mine = mots_pleins(s) - {"c'est", "cest", "client", "clients"}
        bouts_script = suites(" ".join(toutes[:1] + toutes[-3:]), 4)
        for i, v in enumerate(videos_anciennes(vt.read_text(encoding="utf-8")), 1):
            lv = [l for l in v.split("\n") if l.strip()]
            commun = bouts_script & suites(" ".join(lv[:1] + lv[-3:]), 4)
            if commun:
                bloque.append(f"l'accroche ou la fin reprend sa vidéo {i} (« {sorted(commun)[0]} ») → l'accroche et le geste doivent être neufs")
            if mine:
                part = len(mine & mots_pleins(v)) / len(mine)
                if part > 0.40:
                    bloque.append(f"{round(100 * part)} % des mots viennent de sa vidéo {i} → c'est la même vidéo redite : garde 2 phrases d'histoire et change l'angle")
        # 6. accords au féminin
        vm = ICI / "voix.md"
        fem = vm.exists() and len(re.findall(r"\belle\b", vm.read_text(encoding="utf-8").lower())) > len(re.findall(r"\bil\b", vm.read_text(encoding="utf-8").lower()))
        if fem:
            for m3 in re.finditer(r"\b(je suis|je me suis|j'étais|me suis)\s+(\w+é)(?![\wée])", bas):
                bloque.append(f"« {m3.group(0)} » : elle est une femme → « {m3.group(0)}e »")
            for m3 in re.finditer(r"\bm'(a|ont|avait|avaient)\s+(trouvé|appelé|payé|choisi|contacté|aidé|recommandé|engagé|rappelé|remercié|convaincu)(?![\wée])", bas):
                bloque.append(f"« {m3.group(0)} » : elle est une femme → accorde au féminin")
    if re.search(r"(vidéo que je reprends|je reprends (la|cette|une) vidéo|un autre créateur|une autre créatrice)", bas):
        bloque.append("le script parle de la vidéo reprise : le spectateur ne doit pas le savoir")
    if re.search(r"\b(notre|nos) (échange|conversation|devis|projet|message)", bas):
        bloque.append("« notre échange / notre devis » : la personne parle au spectateur de SON échange, dis « ton » ou « votre »")
    if "[à compléter]" in bas:
        conseil.append("il reste des [à compléter] : la personne doit les remplir avant de tourner")
    lignes = [l.strip() for l in s.split("\n") if l.strip()]
    hook = re.split(r"(?<=[.!?…])\s+", lignes[0])[0] if lignes else ""
    hb = hook.lower()
    a_nombre = bool(re.search(r"\d", hook)) or any(re.search(rf"\b{n}s?\b", hb) for n in NOMBRES)
    a_contre = any(re.search(rf"(?<![\w']){re.escape(c)}(?![\w'])", hb) for c in CONTRE)
    a_nom = bool(re.search(r"(?<!^)(?<![.!?]\s)\b[A-ZÀÂÉÈÊÎÔÛÇ][\wàâäçéèêëîïôöùûüœ'-]+", hook[1:]))
    m2 = re.search(r"^##\s*Autres accroches\s*$(.*?)(?=^##\s|\Z)", entier, re.M | re.S | re.I)
    if m2:
        autres = [re.sub(r"^\s*\d+[.)]\s*", "", l).strip() for l in m2.group(1).split("\n") if l.strip()]
        for a2 in autres:
            if norm(a2) == norm(hook):
                bloque.append(f"une des « autres accroches » est la même que l'accroche du script : « {a2} »")
            elif re.match(r"(mais|et|donc|alors|du coup)\b", a2.lower()):
                conseil.append(f"autre accroche qui ne tient pas seule : « {a2} »")
    if re.match(r"(donc|du coup)\b", hb):
        bloque.append(f"l'accroche commence par « {hook.split()[0]} » : elle doit tenir toute seule, comme une 1re phrase")
    if len(hook.split()) > 20:
        conseil.append(f"accroche longue ({len(hook.split())} mots) : regarde la longueur des accroches des viraux utilisés")
    # Au-delà de 22 mots, on bute à l'oral.
    for ph in toutes:
        if len(ph.split()) > 22:
            bloque.append(f"phrase trop longue pour l'oral ({len(ph.split())} mots, 22 max) : « {ph[:60]}… » → coupe en deux")
    # 30/11 : une phrase qui redit une autre (même suite de 4 mots) = remplissage. L'accroche annonce, elle peut être reprise.
    for i in range(1, len(toutes)):
        for j in range(i + 1, len(toutes)):
            commun = suites(toutes[i], 4) & suites(toutes[j], 4)
            if commun:
                conseil.append(f"deux phrases se répètent (« {sorted(commun)[0]} ») : « {toutes[j][:50]} » → supprime ou dis un fait neuf")
                break
    # 30/11 : mots d'écrit ou abstraits, jamais dans les modèles. Elle parle, elle n'écrit pas.
    hors_cit = re.sub(r"«[^»]*»", " ", bas)
    for k in ["se projeter", "permet", "afin de", "lorsque", "ainsi", "cependant", "également", "notamment", "en effet",
              "il s'agit", "processus", "contexte", "impact"]:
        if re.search(r"(?<![\w])" + re.escape(k), hors_cit):
            bloque.append(f"mot d'écrit ou abstrait « {k} » : dis-le comme à une amie au téléphone, avec une chose qu'on voit")
    # 01/12 : le geste final est franc (« Mets… »), jamais « tu peux… » (essai du 01/12 : geste mou = note 7).
    for ph in phrases_de(s)[-3:]:
        m_ = re.search(r"\b(tu peux|vous pouvez|il faudrait|tu pourrais)\b", re.sub(r"«[^»]*»", " ", ph.lower()))
        if m_:
            bloque.append(f"geste mou « {m_.group(0)} » (« {ph[:50]}… ») → dis-le franc : « Mets… », « Ce soir, ouvre… »")
            break
    mou = len(re.findall(r"\b(tu peux|vous pouvez|il faut|n'oublie pas)\b", bas))
    if mou >= 3:
        conseil.append(f"{mou} fois « tu peux / il faut » : conseil mou. Dis plutôt ce qu'on fait, avec un chiffre ou une étape")
    if ":" in s:
        conseil.append("un « : » dans le texte à dire : à l'oral, préfère un point")
    print(f"Script : {p.name} · {nb} mots")
    if bloque:
        print("À CORRIGER avant de montrer :")
        for b in bloque: print(f"  - {b}")
    if conseil:
        print("À regarder :")
        for c in conseil: print(f"  - {c}")
    if not bloque:
        print("OK : rien de bloquant." + ("" if conseil else " Rien à redire."))
    return 1 if bloque else 0


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    args = sys.argv[1:]
    if not args: sys.exit("Donne-moi le fichier du script (ex. python verifier.py scripts/2026-11-30-sujet.md), ou --fins.")
    if args[0] == "--fins":
        fins = fins_existantes()
        if not fins: print("Aucun script pour l'instant.")
        for nom, fin in fins: print(f"- {nom} : « {fin} »")
        return
    sys.exit(max(verifier(a) for a in args))


if __name__ == "__main__":
    main()
