#!/usr/bin/env python3
"""Le Gardien du Carrousel : contrôle un carrousel avant de le livrer.

  python verifier.py carrousels/mon-sujet

Bloque : texte qui déborde ou sort de la zone sûre, texte trop petit (moins de 34 px), trop de mots sur une slide,
texte pas assez contrasté, couverture sans accroche, fin sans appel à l'action, mauvais format, légende absente ou trop longue.
Fait aussi cote-a-cote.jpg (inspiration en haut, ton carrousel en bas) si plan.json a "inspiration".
Résultat : verif.json. Code de sortie 0 = tout est bon, 2 = à corriger.
"""
import re, sys
from pathlib import Path

from outils import ICI, Image, ImageDraw, contraste, dire, ecrire_json, erreur, lire_json, nettoyer, planche, police, rgb

ZONE = 60          # aucun texte à moins de 60 px des bords (Instagram rogne la grille du profil et pose ses icônes)
ZONE_BAS = 80      # en bas : l'icône « identifier » d'Instagram
TAILLE_MIN = 34    # texte courant
ROLES_CORPS = {"texte", "liste", "titre", "bouton", "surtitre"}


def fond_sous(px, boite, couleur, autres=()):
    """Couleur médiane du fond sous une boîte de texte (on ignore les pixels proches de la couleur du texte)."""
    x0, y0, x1, y1 = boite
    zone = px.crop((max(0, x0 - 6), max(0, y0 - 6), min(px.width, x1 + 6), min(px.height, y1 + 6)))
    zone = zone.resize((max(1, zone.width // 3), max(1, zone.height // 3)))
    tc = rgb(couleur)
    exclus = [tc] + [rgb(c) for c in autres]
    pts = [p for p in zone.getdata() if all(sum(abs(a - b) for a, b in zip(p, c)) > 120 for c in exclus)]
    if not pts:
        return None
    from collections import Counter
    bins = Counter((p[0] // 12, p[1] // 12, p[2] // 12) for p in pts)
    b, nb = bins.most_common(1)[0]
    if nb >= 0.4 * len(pts):   # fond uni : sa couleur dominante
        return tuple(min(255, v * 12 + 6) for v in b)
    pts.sort(key=lambda p: sum(p))
    lum = [sum(p) for p in pts]
    # le cas le plus défavorable : on prend le fond le plus proche du texte parmi les 20 % extrêmes
    if sum(tc) > 382:   # texte clair : le fond le plus clair compte
        p = pts[int(len(pts) * 0.85)]
    else:               # texte foncé : le fond le plus foncé compte
        p = pts[int(len(pts) * 0.15)]
    return p


def cote_a_cote(dossier, plan, images):
    insp = plan.get("inspiration")
    if not insp:
        return None
    d = Path(insp)
    if not d.is_absolute():
        d = ICI / insp
    src = sorted((d / "images").glob("*.png")) + sorted((d / "images").glob("*.jpg"))
    if not src:
        return None
    h = 540
    hauts = [Image.open(p).convert("RGB") for p in src[:8]]
    bas = images[:8]
    def rang(ims):
        return [im.resize((round(im.width * h / im.height), h), Image.LANCZOS) for im in ims]
    r1, r2 = rang(hauts), rang(bas)
    g, lab = 20, 56
    lw = max(sum(v.width for v in r) + g * (len(r) + 1) for r in (r1, r2))
    out = Image.new("RGB", (lw, 2 * (h + lab) + 3 * g), (236, 236, 236))
    dr = ImageDraw.Draw(out)
    f = police("Inter.ttf", 34, 700)
    for k, (r, titre) in enumerate(((r1, "Inspiration"), (r2, "Ton carrousel"))):
        y = g + k * (h + lab + g)
        dr.text((g, y + 40), titre, font=f, fill=(30, 30, 30), anchor="ls")
        x = g
        for v in r:
            out.paste(v, (x, y + lab))
            x += v.width + g
    # mêmes mesures que mesures.md de l'inspiration, pour comparer les chiffres
    try:
        from inspiration import lignes_md, mesurer
        md = ["# Mesures de ton carrousel (à comparer avec " + str(Path(insp) / "mesures.md") + ")", ""]
        for i, im in enumerate(images, 1):
            fond, couleurs, bp, lignes = mesurer(im)
            md.append(f"## Slide {i}")
            md.append("- Fond : %s" % couleurs[0][0])
            if lignes:
                md += lignes_md(lignes)
            md.append("")
        (dossier / "mesures.md").write_text("\n".join(md), encoding="utf-8")
    except Exception:
        pass
    sortie = dossier / "cote-a-cote.jpg"
    out.save(sortie, quality=88)
    return sortie


def verifier(dossier):
    dossier = Path(dossier)
    if not dossier.is_absolute() and not dossier.exists():
        dossier = ICI / dossier
    if not (dossier / "rendu.json").exists():
        erreur(f"pas de rendu.json dans {dossier.name} : lance d'abord « python carrousel.py {dossier.name} ».")
    R = lire_json(dossier / "rendu.json")
    plan = lire_json(dossier / "plan.json")
    slides = plan.get("slides") or []
    res = []

    def note(nom, ok, detail):
        res.append({"controle": nom, "ok": bool(ok), "detail": detail})

    n = len(R["slides"])
    note("nombre de slides", 2 <= n <= 20, f"{n} slides" + (" (Instagram : 20 au plus)" if n > 20 else "")
         + (" : long, vérifie que chaque slide apporte une idée neuve" if 10 < n <= 20 else ""))
    W, H = R["largeur"], R["hauteur"]
    images, mauvais_format = [], []
    for m in R["slides"]:
        im = Image.open(dossier / m["fichier"]).convert("RGB")
        images.append(im)
        if im.size not in ((1080, 1350), (1080, 1440)):
            mauvais_format.append(f"{m['fichier']} {im.width}x{im.height}")
    note("format", not mauvais_format, f"{W}x{H}" if not mauvais_format else ", ".join(mauvais_format))

    deb, hors, petits, mots, contr, veuves = [], [], [], [], [], []
    mmax = min(40, int(R.get("mots_max", 40)))
    for k, (m, im) in enumerate(zip(R["slides"], images), 1):
        if m.get("deborde"):
            deb.append(f"slide {k}")
        for t in m["textes"]:
            x0, y0, x1, y1 = t["boite"]
            if x0 < ZONE or y0 < ZONE or x1 > W - ZONE or y1 > H - ZONE_BAS:
                hors.append(f"slide {k} ({t['role']})")
            if t["role"] in ROLES_CORPS and t["taille"] < TAILLE_MIN:
                petits.append(f"slide {k} {t['role']} {t['taille']} px")
            fond = fond_sous(im, t["boite"], t["couleur"], [] if t["role"] == "bouton" else R.get("accents", []))
            if fond is not None:
                c = contraste(rgb(t["couleur"]), fond)
                seuil = 3.0 if t["taille"] >= 60 or t["role"] == "titre" else 4.5
                if c < seuil:
                    contr.append(f"slide {k} {t['role']} {c:.1f}:1 (il faut {seuil:g})")
        if m["mots"] > mmax:
            mots.append(f"slide {k} : {m['mots']} mots")
        veuves += [f"slide {k} « …{v[-18:]} »" for v in m.get("veuves", [])]
    note("texte qui déborde", not deb, "aucun" if not deb else ", ".join(deb) + " : raccourcis le texte de ces slides")
    note("zone sûre", not hors, "tout le texte est à l'abri" if not hors else ", ".join(sorted(set(hors))) + " : trop près du bord")
    note("taille du texte", not petits, f"rien sous {TAILLE_MIN} px" if not petits else ", ".join(petits))
    note("mots par slide", not mots, f"{mmax} au plus partout" if not mots else ", ".join(mots) + f" (max {mmax}) : coupe ou ajoute une slide")
    note("contraste", not contr, "lisible partout" if not contr else ", ".join(sorted(set(contr))))

    # couverture
    c0 = slides[0] if slides else {}
    tit = nettoyer(c0.get("titre", ""))
    nm = len(re.findall(r"[\w’']+", tit))
    ok_c = c0.get("type") == "couverture" and 2 <= nm <= 14
    note("accroche de couverture", ok_c, f"« {tit[:60]} » ({nm} mots)" if ok_c else
         "la slide 1 doit être \"type\": \"couverture\" avec un titre-accroche de 2 à 14 mots")
    cf = slides[-1] if slides else {}
    txt_fin = nettoyer(" ".join(str(cf.get(k, "")) for k in ("titre", "texte", "bouton"))).lower()
    ok_f = cf.get("type") == "fin" and re.search(r"comment|enregistr|sauvegard|partag|envoie|abonne|suis|follow|lien|dm|message|écris|ecris|garde", txt_fin)
    note("appel à l'action de fin", ok_f, "présent" if ok_f else
         "la dernière slide doit être \"type\": \"fin\" et dire quoi faire (commente, enregistre, envoie à un ami…)")

    # tirets longs : ça sent le texte écrit par une IA ; en français on met « : » ou une virgule
    tirets = [f"slide {k}" for k, sl in enumerate(slides, 1)
              if re.search(r"—| – ", " ".join(str(sl.get(c, "")) for c in ("surtitre", "titre", "texte", "bouton")) + " ".join(sl.get("points") or []))]
    note("tirets", not tirets, "aucun tiret long" if not tirets else ", ".join(tirets) + " : remplace « — » ou « – » par « : » ou une virgule")

    # légende
    leg = (dossier / "legende.txt").read_text(encoding="utf-8").strip() if (dossier / "legende.txt").exists() else ""
    tags = re.findall(r"#\w+", leg)
    ok_l = 0 < len(leg) <= 2200 and len(tags) <= 5 and not re.search(r"—| – ", leg)
    note("légende", ok_l, f"{len(leg)} caractères, {len(tags)} hashtag(s)" if ok_l else
         "légende vide, trop longue (2200 max), plus de 5 hashtags ou un tiret long : corrige \"legende\" dans plan.json")

    planche(images, dossier / "planche.jpg")
    cac = cote_a_cote(dossier, plan, images)
    conseils = []
    if veuves:
        conseils.append("petit mot seul en fin de paragraphe : " + ", ".join(veuves[:4]) + " (reformule ou mets un « | »)")
    ecrire_json(dossier / "verif.json", {"controles": res, "conseils": conseils})
    dire("")
    dire("Contrôle avant livraison :")
    for r in res:
        dire(f"  {'OK         ' if r['ok'] else 'À CORRIGER '} {r['controle']} : {r['detail']}")
    for c in conseils:
        dire(f"  CONSEIL     {c}")
    dire(f"Planche : {(dossier / 'planche.jpg').relative_to(ICI) if dossier.is_relative_to(ICI) else dossier / 'planche.jpg'}")
    if cac:
        dire(f"Côte à côte avec l'inspiration : {cac.relative_to(ICI) if cac.is_relative_to(ICI) else cac}")
        dire("Mesures de ton carrousel (à comparer avec celles de l'inspiration) : mesures.md du même dossier")
    if all(r["ok"] for r in res):
        dire("Tout est bon.")
        return 0
    dire("À corriger avant de livrer.")
    return 2


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    sys.exit(verifier(sys.argv[1]))
