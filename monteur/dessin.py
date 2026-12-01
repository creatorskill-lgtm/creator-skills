"""Dessin du titre et des sous-titres du Monteur, réglé par le style (style.json + montage.json).
Tout ce qui se voit à l'écran est un réglage : police, taille, couleur, casse, ombre, contour, boîte, carte, position,
apparition mot à mot ou par phrase, mot mis en valeur.
"""
import re, shutil

from outils import ICI, W, H, erreur

POLICES = ICI / "polices"
PETITS_MOTS = {"the", "a", "an", "to", "of", "in", "on", "and", "his", "her", "your", "my", "their", "le", "la", "les", "l'", "un", "une",
               "de", "des", "du", "d'", "à", "au", "aux", "et", "ton", "ta", "tes", "mon", "ma", "mes", "son", "sa", "ses", "en", "sur"}


def norm(m):
    return re.sub(r"[^\w']", "", m.lower().replace("’", "'"))


def propre(m):
    """Mot affiché en sous-titre : sans ponctuation (on garde « ? »)."""
    m = m.strip().strip("\"«»“”")
    return re.sub(r"[,.;:!…]+", "", m).strip() or m


def couleur(c, alpha=255):
    """« #RRGGBB » -> (r, g, b, a)."""
    c = (c or "#FFFFFF").lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)
    except ValueError:
        return (255, 255, 255, alpha)


def casse(t, mode):
    return t.upper() if mode == "majuscules" else t.lower() if mode == "minuscules" else t


_POL = {}
def police(nom, taille, graisse=None):
    """Police libre du dossier polices/, avec sa graisse si la police en propose plusieurs."""
    from PIL import ImageFont
    p = POLICES / nom
    if not p.exists():
        dispo = ", ".join(sorted(x.name for x in POLICES.glob("*.ttf") if "Emoji" not in x.name))
        erreur(f"la police {nom} n'est pas dans polices/ (choix possibles : {dispo}).")
    cle = (nom, int(taille), graisse)
    if cle in _POL:
        return _POL[cle]
    f = ImageFont.truetype(str(p), int(taille))
    try:
        axes = f.get_variation_axes()
        vals = []
        for a in axes:
            n = a["name"].decode() if isinstance(a["name"], bytes) else str(a["name"])
            if n.lower().startswith("weight") and graisse:
                vals.append(max(a["minimum"], min(a["maximum"], graisse)))
            elif n.lower().startswith("optical"):
                vals.append(max(a["minimum"], min(a["maximum"], taille)))
            else:
                vals.append(a["default"])
        f.set_variation_by_axes(vals)
    except Exception:
        pass   # police à une seule graisse
    _POL[cle] = f
    return f


def est_emoji(ch):
    c = ord(ch)
    return (0x1F000 <= c <= 0x1FAFF or 0x2600 <= c <= 0x27BF or 0x2B00 <= c <= 0x2BFF or 0x2300 <= c <= 0x23FF
            or 0x2190 <= c <= 0x21FF or c in (0x200D, 0xFE0F, 0x20E3, 0x3030, 0x303D, 0x3297, 0x3299) or 0xE0020 <= c <= 0xE007F)


def morceaux_titre(ligne):
    """« **gras** normal 🚽 » -> [(texte, gras?) ou (émoji, "emoji")]."""
    out = []
    for i, t in enumerate(re.split(r"\*\*", ligne)):
        buf, emo = "", ""
        for ch in t:
            if est_emoji(ch):
                if buf:
                    out.append((buf, i % 2 == 1)); buf = ""
                lie = ord(ch) in (0x200D, 0xFE0F, 0x20E3) or 0x1F3FB <= ord(ch) <= 0x1F3FF or 0xE0020 <= ord(ch) <= 0xE007F
                if not emo or lie or ord(emo[-1]) == 0x200D:
                    emo += ch
                else:
                    out.append((emo, "emoji")); emo = ch
            else:
                if emo:
                    out.append((emo, "emoji")); emo = ""
                buf += ch
        if emo:
            out.append((emo, "emoji"))
        if buf:
            out.append((buf, i % 2 == 1))
    return out


_EMO = {}
def image_emoji(e, haut):
    from PIL import Image, ImageDraw, ImageFont
    p = POLICES / "NotoColorEmoji.ttf"
    if not p.exists():
        return None
    try:
        if "f" not in _EMO:
            _EMO["f"] = ImageFont.truetype(str(p), 109)
        im = Image.new("RGBA", (300, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), e.replace("️", ""), font=_EMO["f"], embedded_color=True)
        bb = im.getbbox()
        if not bb:
            return None
        im = im.crop(bb)
        return im.resize((max(1, int(im.width * haut / im.height)), haut), Image.LANCZOS)
    except Exception:
        return None


def avec_ombre(im, flou, force):
    from PIL import Image, ImageFilter
    a = im.split()[3].filter(ImageFilter.GaussianBlur(flou)).point(lambda v: min(255, int(v * force)))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.putalpha(a)
    return Image.alpha_composite(sh, im)


# ---------- titre ----------
def dessiner_titre(C, sortie):
    """Titre selon "titre_style" : texte (ombre fine), boite (fond derrière), carte (sticker question d'Instagram), aucun."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    st = C.get("titre_style", "texte")
    texte = casse(C.get("titre") or "", C.get("titre_casse", "normal"))
    if st == "carte" and "|" not in texte and texte.strip():   # carte : le texte passe à la ligne tout seul, comme sur Instagram
        fm = police(C.get("titre_police", "Inter.ttf"), C["titre_taille"], C.get("titre_graisse", 400))
        dispo = (C.get("carte_largeur") or W * 0.74) - C["titre_taille"] * 2.0
        rangs, cur = [], ""
        for mot in texte.split():
            essai = (cur + " " + mot).strip()
            if cur and fm.getlength(essai.replace("**", "")) > dispo:
                rangs.append(cur); cur = mot
            else:
                cur = essai
        texte = " | ".join(rangs + [cur])
    lignes = [morceaux_titre(l.strip()) for l in texte.split("|") if l.strip()]
    if st == "aucun" or not lignes:
        im.save(sortie, compress_level=1); return im
    carte = st == "carte"
    TS = C["titre_taille"]; pol = C.get("titre_police", "Inter.ttf")
    d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    largeur_max = min(C["titre_largeur_max"], W - 160) if carte else C["titre_largeur_max"]
    def mesure(ts):
        fr, fb = police(pol, ts, C.get("titre_graisse", 400)), police(pol, ts, C.get("titre_graisse_gras", 700))
        ws = [[(image_emoji(t, int(ts * 1.05)) or Image.new("RGBA", (0, 1))).width + int(ts * 0.32) if b == "emoji"
               else d0.textlength(t, font=fb if b else fr) for t, b in L] for L in lignes]
        return fr, fb, ws
    fr, fb, ws = mesure(TS)
    while TS > 24 and max(sum(x) for x in ws) > largeur_max:
        TS -= 2; fr, fb, ws = mesure(TS)
    LH = int(TS * C.get("titre_interligne", 1.3)); y0 = C["titre_y"] - LH * (len(lignes) - 1)
    if carte and C.get("carte_haut") is not None:   # carte placée par son bord du haut (bandeau compris)
        es_ = int(C.get("carte_entete_taille", TS * 0.72))
        hh_ = C.get("carte_entete_haut", es_ * 2.6) if C.get("carte_entete") else 0
        y0 = C["carte_haut"] + hh_ + TS * 0.78 + C.get("carte_marge", TS * 1.0)
    mw = max(sum(x) for x in ws)
    d = ImageDraw.Draw(im)
    fond = couleur(C.get("titre_fond", "#000000"), C.get("titre_fond_opacite", 180))
    if st == "boite":
        d.rounded_rectangle((W / 2 - mw / 2 - TS * 0.45, y0 - TS * 1.0, W / 2 + mw / 2 + TS * 0.45, y0 + LH * (len(lignes) - 1) + TS * 0.42),
                            int(TS * 0.3), fill=fond)
    if carte:   # le sticker « question » d'Instagram : bandeau sombre en haut, carte blanche, texte noir (tailles en pixels)
        cw = C.get("carte_largeur") or max(mw + TS * 2.0, W * 0.74); x0, x1 = W / 2 - cw / 2, W / 2 + cw / 2
        mv = C.get("carte_marge", TS * 1.0); ar = C.get("carte_arrondi", TS * 0.65)
        top, bas = y0 - TS * 0.78 - mv, y0 + LH * (len(lignes) - 1) + TS * 0.28 + mv
        ent = C.get("carte_entete", "")
        if ent:
            es = int(C.get("carte_entete_taille", TS * 0.72)); hh = C.get("carte_entete_haut", es * 2.6)
            fe = police(pol, es, C.get("carte_entete_graisse", 600))
            d.rounded_rectangle((x0, top - hh, x1, top + ar), int(ar), fill=couleur(C.get("carte_entete_fond", "#262626"), 250))
            mo = morceaux_titre(ent)
            lw = [(image_emoji(t, int(es * 1.1)) or Image.new("RGBA", (0, 1))).width + int(es * 0.3) if b_ == "emoji" else d.textlength(t, font=fe)
                  for t, b_ in mo]
            x = W / 2 - sum(lw) / 2; yb = top - hh / 2 + es * 0.36
            for (t, b_), w_ in zip(mo, lw):
                if b_ == "emoji":
                    e = image_emoji(t, int(es * 1.1))
                    if e:
                        im.alpha_composite(e, (int(x + es * 0.15), int(yb - es * 0.95)))
                else:
                    d.text((x, yb), t, font=fe, fill=couleur(C.get("carte_entete_couleur", "#FFFFFF")), anchor="ls")
                x += w_
        d.rounded_rectangle((x0, top, x1, bas), int(ar), fill=couleur(C.get("carte_couleur", "#FFFFFF"), 252))
        if ent:
            d.rectangle((x0, top, x1, top + ar), fill=couleur(C.get("carte_couleur", "#FFFFFF"), 252))
    coul = couleur(C.get("titre_couleur", "#111111" if carte else "#FFFFFF"))
    coul_g = couleur(C.get("titre_couleur_gras") or C.get("titre_couleur", "#111111" if carte else "#FFFFFF"))
    calque = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dc = ImageDraw.Draw(calque)
    for n, (L, larg) in enumerate(zip(lignes, ws)):
        x = W / 2 - sum(larg) / 2; y = y0 + n * LH
        for (t, b), w in zip(L, larg):
            if b == "emoji":
                e = image_emoji(t, int(TS * 1.05))
                if e:
                    calque.alpha_composite(e, (int(x + TS * 0.16), int(y - TS * 0.85)))
            else:
                dc.text((x, y), t, font=fb if b else fr, fill=coul_g if b else coul, anchor="ls",
                        stroke_width=int(C.get("titre_contour_px", 0)), stroke_fill=couleur(C.get("titre_contour_couleur", "#000000")))
            x += w
    if C.get("titre_ombre", True) and not carte and st != "boite":
        calque = avec_ombre(calque, 4, 2.2)
    im = Image.alpha_composite(im, calque)
    im.save(sortie, compress_level=1)
    return im


# ---------- sous-titres ----------
def couper_lignes(L, maxi):
    """Une ligne trop longue passe en 2 lignes l'une après l'autre, jamais coupée après un petit mot."""
    out = []
    for txt, n in L:
        ws = txt.split()
        if len(txt) > maxi and len(ws) > 1 and n > 1:
            ok = [q for q in range(1, len(ws)) if re.sub(r"^[dl]'", "", norm(ws[q - 1])) not in PETITS_MOTS | {"une", "un", "pour", "par", "avec", ""}] or list(range(1, len(ws)))
            m = min(ok, key=lambda q: abs(len(" ".join(ws[:q])) - len(" ".join(ws[q:]))))
            n1 = m if len(ws) == n else max(1, min(n - 1, round(n * len(" ".join(ws[:m])) / len(txt))))
            out += couper_lignes([[" ".join(ws[:m]), n1]], maxi) + couper_lignes([[" ".join(ws[m:]), n - n1]], maxi)
        else:
            out.append([txt, n])
    return out


def calques(C, dossier, km, dur):
    """Un PNG par état à l'écran (titre + sous-titre) + la liste CONTINUE de ces états (un trou = titre seul)."""
    from PIL import Image, ImageDraw
    cal = dossier / "calques"
    if cal.exists():
        shutil.rmtree(cal)
    cal.mkdir()
    titre = dessiner_titre(C, cal / "titre.png")
    L = C["lignes"]
    if sum(n for _, n in L) != len(km):
        erreur(f"les lignes de montage.json comptent {sum(n for _, n in L)} mots, la voix en a {len(km)} : mets \"lignes\": [] pour que je les refasse.")
    L = couper_lignes(L, C.get("st_lettres_max", 22))
    subs, k = [], 0
    for txt, n in L:
        if n < 1:
            erreur(f"la ligne « {txt} » doit couvrir au moins 1 mot.")
        subs.append([txt, km[k]["debut"], km[k + n - 1]["fin"], k, n]); k += n
    for i in range(len(subs) - 1):
        subs[i][2] = max(subs[i][2], min(subs[i + 1][1], subs[i][1] + 0.33))
        if subs[i + 1][1] - subs[i][2] < 0.25:
            subs[i][2] = subs[i + 1][1]
    subs[0][1] = 0.0; subs[-1][2] = dur
    GS = C["sous_titre_taille"]; TR = GS * C.get("interlettre", 0)
    fg = police(C.get("st_police", "LeagueSpartan.ttf"), GS, C.get("graisse", 650))
    mode = C.get("st_apparition", "mot"); effet = C.get("st_effet", "ombre"); accent = C.get("st_mot_en_valeur")
    base = couleur(C.get("st_couleur", "#FFFFFF"))
    def larg(w):
        return sum(fg.getlength(c) for c in w) + TR * (len(w) - 1)
    def temps(j):
        txt, a, b, k, n = subs[j]
        ws = [casse(propre(w), C.get("st_casse", "majuscules")) for w in txt.split() if propre(w)]
        if mode == "phrase":   # toute la phrase d'un coup
            return [(w, subs[j][1]) for w in ws]
        if len(ws) == n:   # même nombre de mots que la voix : chaque mot s'allume pile quand il est dit
            return [(w, 0.0 if (j == 0 and q == 0) else km[k + q]["debut"]) for q, w in enumerate(ws)]
        a0 = 0.0 if j == 0 else km[k]["debut"]; b0 = max(km[k + n - 1]["fin"], a0 + 0.3)
        tot = sum(len(w) + 1 for w in ws); t = a0; out = []
        for w in ws:
            out.append((w, t)); t += (b0 - a0) * (len(w) + 1) / tot
        return out
    def dessine(lm, maintenant):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); esp = fg.getlength(" ") + TR
        boites = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        rangs = [lm]
        if sum(larg(w) for w, _ in lm) + esp * (len(lm) - 1) > W - 140 and len(lm) > 1:
            m = (len(lm) + 1) // 2; rangs = [lm[:m], lm[m:]]
        allumes = [q for q, (_, t) in enumerate(lm) if t <= maintenant + 1e-3]
        actuel = allumes[-1] if allumes else -1
        q = 0
        for n, r in enumerate(rangs):
            tot = sum(larg(w) for w, _ in r) + esp * (len(r) - 1); x = W / 2 - tot / 2
            y = C["sous_titre_y"] + n * int(GS * 1.22) - (len(rangs) - 1) * int(GS * 1.22)
            if effet == "boite":
                db_ = ImageDraw.Draw(boites)
                px, py = C.get("st_boite_marge", GS * 0.3), C.get("st_boite_marge_v", GS * 0.15)
                bb = d.textbbox((0, y), "ÀgjpqÉ", font=fg, anchor="ls")
                db_.rounded_rectangle((x - px, bb[1] - py, x + tot + px, bb[3] + py), int(C.get("st_boite_arrondi", GS * 0.12)),
                                    fill=couleur(C.get("st_boite_couleur", "#000000"), C.get("st_boite_opacite", 230)))
            for w, t in r:
                if t > maintenant + 1e-3:
                    col = base[:3] + (C.get("opacite_a_venir", 105),)
                elif accent and q == actuel and mode != "phrase":
                    col = couleur(accent)
                else:
                    col = base
                for c in w:
                    d.text((x, y), c, font=fg, fill=col, anchor="ls", stroke_width=int(C.get("st_contour_px", 6)) if effet == "contour" else 0,
                           stroke_fill=couleur(C.get("st_contour_couleur", "#000000")))
                    x += fg.getlength(c) + TR
                x += esp - TR; q += 1
        if effet == "ombre":
            im = avec_ombre(im, 10, 1.15)
        if effet == "boite":   # boîte dessinée à part : bord légèrement flou si demandé
            from PIL import ImageFilter
            if C.get("st_boite_flou"):
                boites = boites.filter(ImageFilter.GaussianBlur(float(C["st_boite_flou"])))
            im = Image.alpha_composite(boites, im)
        return Image.alpha_composite(titre, im)
    etats = []
    if C.get("sous_titres", True):
        for j in range(len(subs)):
            lm = temps(j); debut, fin = subs[j][1], subs[j][2]
            tops = sorted({t for _, t in lm if debut <= t < fin} | {debut})
            for q, t in enumerate(tops):
                t2 = tops[q + 1] if q + 1 < len(tops) else fin
                nom = f"e{len(etats):04d}.png"
                dessine(lm, t).save(cal / nom, compress_level=1)
                etats.append({"png": nom, "debut": t, "fin": t2, "ligne": j, "allumes": sum(1 for _, x in lm if x <= t + 1e-3)})
    # liste continue : un trou ou un chevauchement décalerait tout le reste
    suite, t_ = [], 0.0
    for e in sorted(etats, key=lambda e: e["debut"]):
        if e["debut"] > t_ + 0.001:
            suite.append({"png": "titre.png", "debut": t_, "fin": e["debut"], "ligne": None, "allumes": 0})
        e["debut"] = max(e["debut"], t_); suite.append(e); t_ = e["fin"]
    if t_ < dur:
        suite.append({"png": "titre.png", "debut": t_, "fin": dur, "ligne": None, "allumes": 0})
    suite = [e for e in suite if e["fin"] - e["debut"] > 0.0005]
    with open(cal / "etats.txt", "w", encoding="utf-8") as f:
        for e in suite:
            f.write(f"file '{e['png']}'\nduration {e['fin'] - e['debut']:.4f}\n")
        f.write(f"file '{suite[-1]['png']}'\n")
    return {"etats": suite, "sous_titres": bool(C.get("sous_titres", True)),
            "lignes": [{"texte": s[0], "debut": s[1], "fin": s[2], "premier_mot": s[3], "nb_mots": s[4],
                        "mots": [[w, round(t, 3)] for w, t in temps(j)]} for j, s in enumerate(subs)]}
