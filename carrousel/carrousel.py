#!/usr/bin/env python3
"""Le Carrousel : fabrique les images d'un carrousel Instagram à partir de carrousels/<nom>/plan.json.

  python carrousel.py carrousels/mon-sujet          rendu + contrôle
  python carrousel.py --nouveau mon-sujet           crée carrousels/mon-sujet/plan.json (modèle à remplir)
  python carrousel.py --pdf carrousels/mon-sujet     refait seulement carrousel.pdf (le carrousel pour LinkedIn)

plan.json (UTF-8) :
  "style"   : chemin du style.json (ex. "inspirations/camille/style.json") ; absent = styles/maison.json
  "style_modifs" : réglages qui ne valent que pour CE carrousel (ex. {"accent": "#0057FF"})
  "inspiration" : dossier de l'inspiration (ex. "inspirations/camille") pour la comparaison côte à côte
  "auteur"  : {"nom": "Inès Morel", "pseudo": "@ines.graphisme", "photo": "photos/moi.jpg" (facultatif)}
  "slides"  : liste, dans l'ordre. Chaque slide :
      "type"  : "couverture" | "idee" | "liste" | "fin"
      "surtitre" (petit texte au-dessus du titre, facultatif), "titre", "texte" (facultatif),
      "points" (liste, pour "liste"), "bouton" (fin : ex. "Commente FACTURE"),
      "photo" : "photos/x.jpg" ou {"src": "...", "fx": 0.5, "fy": 0.4} (point à garder au centre)
      "photo_style" : "plein" | "haut" | "cadre" (sinon celui du style)
    Dans les textes : **mot** = gras, ==mot== = couleur d'accent (ou surligné), « | » ou \\n = retour à la ligne forcé.
  "legende" : la légende Instagram (texte)
Sortie : slide-01.png, slide-02.png… + carrousel.pdf (pour LinkedIn) + planche.jpg + legende.txt + rendu.json, puis le contrôle (verifier.py).
"""
import argparse, subprocess, sys
from pathlib import Path

from outils import (HAUTEURS, ICI, W, Bloc, Image, ImageDraw, ImageFilter, compter_mots, coins_ronds, dire,
                    ecrire_json, erreur, hexa, lire_json, nettoyer, ouvrir_photo, planche, police, recadrer, rgb)


def chemin(p, dossier):
    p = Path(str(p).strip().strip('"'))
    for c in (p, ICI / p, Path(dossier) / p):
        if c.exists():
            return c
    erreur(f"fichier introuvable : {p}")


def charger_style(plan, dossier):
    S = lire_json(ICI / "styles" / "maison.json")
    S.pop("_aide", None)
    if plan.get("style"):
        perso = lire_json(chemin(plan["style"], dossier))
        perso.pop("_aide", None)
        S.update(perso)
    S.update(plan.get("style_modifs") or {})
    if S.get("format") not in HAUTEURS:
        S["format"] = "4:5"
    return S


# ---------- éléments empilés ----------
class Pile:
    def __init__(self):
        self.el = []  # (genre, objet, espace_apres)

    def ajout(self, genre, obj, apres=0):
        self.el.append([genre, obj, apres])


def construire(slide, S, auteur, larg, e, couv, fin, sur_photo, photo_inline):
    """Fabrique la pile d'éléments à l'échelle e. Renvoie (pile, ok_largeur)."""
    p, ok = Pile(), True
    T = S["texte_sur_photo"] if sur_photo else None
    A = (S.get("accent_sur_photo") or S["accent"]) if sur_photo else None
    tc = T or S.get("titre_couleur") or S["texte"]
    taille_txt = max(34, S["texte_taille"] * (0.4 + 0.6 * e))   # le texte rétrécit moins vite que le titre
    if S.get("auteur_en_tete"):
        p.ajout("auteur", None, S.get("auteur_espace", 34))
    if slide.get("surtitre"):
        b = Bloc(slide["surtitre"], S, "surtitre", taille=max(34, S["surtitre_taille"] * min(1, e * 1.1)),
                 couleur=A or S.get("surtitre_couleur") or S["accent"], accent=A, police_nom=S.get("surtitre_police") or S["texte_police"],
                 graisse=S.get("surtitre_graisse", 700), casse=S.get("surtitre_casse", "majuscules"),
                 interlettre=S.get("surtitre_interlettre", 0.06))
        ok &= b.mise_en_page(larg)
        p.ajout("bloc", b, S.get("surtitre_espace", 26))
    if S.get("filet") and not S.get("auteur_en_tete"):
        p.ajout("filet", None, 34)
    if slide.get("numero") and S.get("numero_grand"):
        b = Bloc(str(slide["numero"]), S, "numero", taille=S.get("numero_taille", 120) * e, couleur=S["accent"],
                 police_nom=S["titre_police"], graisse=S.get("titre_graisse"), interligne=1.0)
        ok &= b.mise_en_page(larg)
        p.ajout("bloc", b, 20)
    if slide.get("titre"):
        base = S.get("couverture_titre_taille", S["titre_taille"]) if couv else S["titre_taille"]
        b = Bloc(slide["titre"], S, "titre", taille=max(S.get("titre_min", 44), base * e), couleur=tc,
                 police_nom=S["titre_police"], graisse=S.get("titre_graisse"), graisse_gras=S.get("titre_graisse_gras"), accent=A,
                 interligne=S.get("titre_interligne", 1.08), casse=S.get("titre_casse", "normal"),
                 interlettre=S.get("titre_interlettre", 0))
        ok &= b.mise_en_page(larg)
        if b.orphelin and e > 0.7:   # un mot seul sur une ligne du titre : on réduit un peu plutôt
            ok = False
        p.ajout("bloc", b, max(18, S.get("titre_espace", 36) * e))
    if slide.get("texte"):
        for para in str(slide["texte"]).split("\n\n"):
            b = Bloc(para, S, "texte", taille=taille_txt, couleur=(T or S["texte_doux_corps"] if S.get("texte_doux_corps") else T or S["texte"]))
            ok &= b.mise_en_page(larg)
            p.ajout("bloc", b, max(14, taille_txt * 0.6))
    if slide.get("points"):
        puce = S.get("liste_puces", "numeros")
        col = round(taille_txt * 1.5) if puce == "numeros" else round(taille_txt * 0.95)
        items = []
        for i, pt in enumerate(slide["points"]):
            b = Bloc(pt, S, "liste", taille=taille_txt, couleur=T or S["texte"], align="gauche")
            ok &= b.mise_en_page(larg - col)
            items.append((i + 1, b))
        p.ajout("liste", (items, col, puce), max(14, taille_txt * 0.6))
    if fin and slide.get("bouton") and not S.get("bouton_fin", True):
        b = Bloc(slide["bouton"], S, "texte", taille=taille_txt, couleur=A or S["accent"], graisse=S.get("gras_graisse", 750))
        ok &= b.mise_en_page(larg)
        p.ajout("bloc", b, 0)
    if fin and slide.get("bouton") and S.get("bouton_fin", True):
        b = Bloc(slide["bouton"], S, "bouton", taille=max(34, S.get("bouton_taille", 40) * min(1, e * 1.1)),
                 couleur=S.get("bouton_texte", "#FFFFFF"), police_nom=S["texte_police"], graisse=S.get("gras_graisse", 750),
                 align="centre")
        ok &= b.mise_en_page(larg - 120)
        p.ajout("bouton", b, 0)
    if photo_inline:
        p.ajout("photo", None, 0)
    if p.el:
        p.el[-1][2] = 0
    return p, ok


def hauteur_el(g, o, S):
    if g == "bloc":
        return o.h
    if g == "auteur":
        return S.get("avatar", 108)
    if g == "filet":
        return 10
    if g == "liste":
        items, col, puce = o
        return sum(b.h for _, b in items) + (len(items) - 1) * S.get("liste_espace", 30)
    if g == "bouton":
        return o.h + 2 * S.get("bouton_marge_v", 30)
    return 0


def dessiner_pile(img, pile, S, x, y, larg, auteur, photo_img, photo_h, slide_idx, meta, sur_photo):
    d = ImageDraw.Draw(img)
    for g, o, apres in pile.el:
        h = hauteur_el(g, o, S) if g != "photo" else photo_h
        if g == "bloc":
            for bx in o.dessiner(img, x, y, larg, ombre=sur_photo and S.get("ombre_sur_photo", True)):
                meta["textes"].append({"role": o.role, "taille": round(o.taille), "boite": bx, "couleur": hexa(o.couleur)})
            if o.veuve():
                meta["veuves"].append(nettoyer(o.texte)[:40])
        elif g == "filet":
            ax = x if S.get("alignement") != "centre" else x + larg / 2 - 40
            d.rounded_rectangle([ax, y, ax + 80, y + 10], radius=5, fill=rgb(S["accent"]))
        elif g == "auteur":
            dessiner_auteur(img, S, auteur, x, y, larg, meta)
        elif g == "liste":
            items, col, puce = o
            yy, lx = y, x
            if S.get("alignement") == "centre":   # liste centrée : le bloc entier est centré, les lignes restent alignées
                lx = x + (larg - col - max(b.largeur_max for _, b in items)) / 2
            for n, b in items:
                t = b.taille
                if puce == "numeros":
                    r = t * 0.62
                    cx, cy = lx + r, yy + t * 0.52
                    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgb(S["accent"]))
                    d.text((cx, cy + 1), str(n), font=police(S["texte_police"], t * 0.72, 800), fill=rgb(S.get("puce_texte", "#FFFFFF")), anchor="mm")
                else:
                    sym = {"tirets": "–", "fleches": "→", "points": "•", "coches": "✓"}.get(puce, "•")
                    d.text((lx, yy + t * 0.86), sym, font=police(S["texte_police"], t, 700), fill=rgb(S["accent"]), anchor="ls")
                for bx in b.dessiner(img, lx + col, yy, larg - col, ombre=sur_photo):
                    meta["textes"].append({"role": "liste", "taille": round(t), "boite": bx, "couleur": hexa(b.couleur)})
                if b.veuve():
                    meta["veuves"].append(nettoyer(b.texte)[:40])
                yy += b.h + S.get("liste_espace", 30)
        elif g == "bouton":
            mv = S.get("bouton_marge_v", 30)
            bw = min(larg, o.largeur_max + 120)
            bx0 = x + (larg - bw) / 2 if S.get("alignement") == "centre" else x
            d.rounded_rectangle([bx0, y, bx0 + bw, y + h], radius=int(h / 2), fill=rgb(S.get("bouton_fond") or S["accent"]))
            for bx in o.dessiner(img, bx0 + 60, y + mv, bw - 120):
                meta["textes"].append({"role": "bouton", "taille": round(o.taille), "boite": bx, "couleur": hexa(o.couleur)})
        elif g == "photo" and photo_img is not None:
            ph = recadrer(photo_img[0], int(larg), int(photo_h), *photo_img[1:])
            img.paste(ph, (int(x), int(y)), coins_ronds(ph, S.get("photo_arrondi", 28)))
            meta["photo"] = [int(x), int(y), int(x + larg), int(y + photo_h)]
        y += h + apres
    return y


def avatar_img(auteur, S, taille):
    if auteur.get("photo_img") is not None:
        a = recadrer(auteur["photo_img"], taille, taille, 0.5, 0.35)
    else:
        a = Image.new("RGB", (taille, taille), rgb(S.get("avatar_fond") or S["accent"]))
        ini = "".join(m[0] for m in nettoyer(auteur.get("nom", "?")).split()[:2]).upper() or "?"
        ImageDraw.Draw(a).text((taille / 2, taille / 2), ini, font=police(S["texte_police"], taille * 0.4, 700),
                               fill=(255, 255, 255), anchor="mm")
    m = Image.new("L", (taille, taille), 0)
    ImageDraw.Draw(m).ellipse([0, 0, taille - 1, taille - 1], fill=255)
    return a, m


def dessiner_auteur(img, S, auteur, x, y, larg, meta):
    t = S.get("avatar", 108)
    a, m = avatar_img(auteur, S, t)
    img.paste(a, (int(x), int(y)), m)
    d = ImageDraw.Draw(img)
    fn = police(S["texte_police"], S.get("auteur_nom_taille", 40), S.get("gras_graisse", 750))
    fp = police(S["texte_police"], S.get("auteur_pseudo_taille", 34), S.get("texte_graisse", 400))
    nx = x + t + 26
    nom = nettoyer(auteur.get("nom", ""))
    d.text((nx, y + t * 0.46), nom, font=fn, fill=rgb(S.get("auteur_nom_couleur") or S["texte"]), anchor="ls")
    if S.get("badge_verifie"):
        bx = nx + fn.getlength(nom) + 12
        r = S.get("auteur_nom_taille", 40) * 0.42
        cy = y + t * 0.46 - r * 1.05
        d.ellipse([bx, cy - r, bx + 2 * r, cy + r], fill=rgb(S.get("badge_couleur", "#1D9BF0")))
        d.line([(bx + r * 0.55, cy), (bx + r * 0.9, cy + r * 0.38), (bx + r * 1.5, cy - r * 0.4)], fill=(255, 255, 255), width=max(3, int(r / 4)))
    d.text((nx, y + t * 0.46 + S.get("auteur_pseudo_taille", 34) * 1.25), nettoyer(auteur.get("pseudo", "")), font=fp,
           fill=rgb(S["texte_doux"]), anchor="ls")
    meta["textes"].append({"role": "auteur", "taille": S.get("auteur_nom_taille", 40),
                           "boite": [int(nx), int(y + 10), int(nx + fn.getlength(nom)), int(y + t - 10)], "couleur": hexa(rgb(S["texte"]))})


def fleche(img, S, H, M, sur_photo):
    d = ImageDraw.Draw(img)
    st = S.get("fleche_style", "simple")
    c = rgb(S["texte_sur_photo"] if sur_photo else S["texte_doux"])
    cx, cy = W - M + 6, H - M * 0.62
    if st == "rond":
        r = 34
        d.ellipse([cx - 2 * r, cy - r, cx, cy + r], fill=rgb(S["accent"]))
        c, cx = rgb(S.get("puce_texte", "#FFFFFF")), cx - r * 0.55
        L = 30
    else:
        L = 56
    w = 5
    d.line([(cx - L, cy), (cx, cy)], fill=c, width=w)
    d.line([(cx - 16, cy - 15), (cx, cy), (cx - 16, cy + 15)], fill=c, width=w, joint="curve")
    if st == "texte":
        d.text((cx - L - 16, cy + 1), S.get("fleche_texte", "Glisse"), font=police(S["texte_police"], 30, 600), fill=c, anchor="rm")


def rendre_slide(slide, i, n, S, auteur, dossier):
    H = 1350 if S["format"] == "4:5" else 1440
    M = S.get("marge", 90)
    couv, fin = slide.get("type") == "couverture", slide.get("type") == "fin"
    fond = S.get("fond_couverture") if couv and S.get("fond_couverture") else S.get("fond_fin") if fin and S.get("fond_fin") else S["fond"]
    img = Image.new("RGB", (W, H), rgb(fond))
    meta = {"fichier": f"slide-{i:02d}.png", "type": slide.get("type", "idee"), "textes": [], "veuves": [], "photo": None}

    ph = slide.get("photo")
    photo = None
    mode = None
    if ph:
        if isinstance(ph, str):
            ph = {"src": ph}
        photo = (ouvrir_photo(chemin(ph["src"], dossier)), ph.get("fx", 0.5), ph.get("fy", 0.45))
        mode = slide.get("photo_style") or (S.get("photo_style_couverture") if couv else None) or S.get("photo_style", "cadre")
    sur_photo = mode == "plein"

    # zone de texte
    haut, bas = M, H - M
    entete = S.get("entete", "aucun")
    if entete != "aucun":
        haut += 70
    if S.get("fleche") and not (i == n):
        bas -= 56
    if mode == "plein":
        meta["photo"] = [0, 0, W, H]
    elif mode == "haut":
        hh = int(H * S.get("photo_haut_part", 0.5))
        img.paste(recadrer(photo[0], W, hh, *photo[1:]), (0, 0))
        meta["photo"] = [0, 0, W, hh]
        haut = hh + 60
        if entete != "aucun":
            entete = "aucun_haut"
    larg = W - 2 * M
    dispo = bas - haut
    inline = mode == "cadre"
    pmin, pmax = S.get("photo_min", 340), S.get("photo_hauteur_max", 640)

    choix, deborde = None, True
    e = 1.0
    while e >= 0.5:
        pile, ok = construire(slide, S, auteur, larg, e, couv, fin, sur_photo, inline)
        tot = sum(hauteur_el(g, o, S) + a for g, o, a in pile.el)
        besoin = tot + ((pmin + S.get("photo_espace", 40)) if inline else 0)
        choix = (pile, tot)
        if ok and besoin <= dispo:
            deborde = False
            break
        e -= 0.03
    pile, tot = choix
    photo_h = 0
    if inline:
        if pile.el and pile.el[-1][0] == "photo" and len(pile.el) > 1:
            pile.el[-2][2] = S.get("photo_espace", 40)
        photo_h = max(pmin, min(pmax, dispo - tot - S.get("photo_espace", 40)))
        tot += S.get("photo_espace", 40) + photo_h
    pos = slide.get("position") or (S.get("position_bloc_photo", "bas") if mode == "plein" else
                                    S.get("position_bloc_couverture") if couv and S.get("position_bloc_couverture") else
                                    S.get("position_bloc", "centre"))
    y = haut if pos == "haut" else bas - tot if pos == "bas" else haut + (dispo - tot) / 2
    y = max(haut, y) if not deborde else haut
    if mode == "plein":
        img.paste(recadrer(photo[0], W, H, *photo[1:]), (0, 0))
        voile = S.get("voile_photo", 0.85)
        bas_txt = y + tot
        g = Image.new("L", (1, H))
        for yy in range(H):
            if pos == "haut":
                t = 1 if yy <= bas_txt + 60 else 1 - (yy - bas_txt - 60) / 340
            else:
                t = 1 if yy >= y - 90 else 1 - (y - 90 - yy) / 300
            g.putpixel((0, yy), int(255 * voile * max(0, min(1, t)) ** 1.1))
        img.paste(Image.new("RGB", (W, H), rgb(S.get("voile_couleur", "#000000"))), (0, 0), g.resize((W, H)))
    yfin = dessiner_pile(img, pile, S, M, y, larg, auteur, photo, photo_h, i, meta, sur_photo)
    if yfin > bas + 2:
        deborde = True

    d = ImageDraw.Draw(img)
    if entete in ("pseudo_compteur", "pseudo", "compteur"):
        f = police(S["texte_police"], S.get("entete_taille", 30), 500)
        c = rgb(S["texte_sur_photo"] if sur_photo else S["texte_doux"])
        if entete != "compteur" and auteur.get("pseudo"):
            d.text((M, M + 30), nettoyer(auteur["pseudo"]), font=f, fill=c, anchor="ls")
        if entete != "pseudo":
            d.text((W - M, M + 30), f"{i}/{n}", font=f, fill=c, anchor="rs")
    if S.get("fleche") and i < n:
        fleche(img, S, H, M, sur_photo)
    meta["deborde"] = deborde
    meta["echelle"] = round(e, 2)
    meta["mots"] = sum(compter_mots(slide.get(k, "")) for k in ("surtitre", "titre", "texte", "bouton")) + \
        sum(compter_mots(p) for p in slide.get("points") or [])
    return img, meta


def nouveau(nom):
    d = ICI / "carrousels" / nom
    d.mkdir(parents=True, exist_ok=True)
    p = d / "plan.json"
    if p.exists():
        erreur(f"{p.relative_to(ICI)} existe déjà.")
    ecrire_json(p, {
        "style": None, "inspiration": None,
        "auteur": {"nom": "Prénom Nom", "pseudo": "@pseudo", "photo": None},
        "slides": [
            {"type": "couverture", "titre": "L'accroche qui ==arrête le pouce==", "texte": ""},
            {"type": "idee", "titre": "Une idée par slide", "texte": "Une phrase courte qui l'explique."},
            {"type": "liste", "titre": "3 points", "points": ["Premier", "Deuxième", "Troisième"]},
            {"type": "fin", "titre": "Ce que tu veux qu'on fasse", "texte": "", "bouton": "Commente MOT"}],
        "legende": ""})
    dire(f"Modèle créé : {p.relative_to(ICI)}")


def faire_pdf(dossier, images=None):
    """carrousel.pdf : les slides dans l'ordre, une par page. C'est le format « document » que LinkedIn montre en carrousel."""
    if images is None:
        fichiers = sorted(Path(dossier).glob("slide-*.png"))
        if not fichiers: erreur(f"Aucune slide dans {Path(dossier).name}/ : fais d'abord le carrousel.")
        images = [Image.open(f) for f in fichiers]
    pages = [im.convert("RGB") for im in images]
    sortie = Path(dossier) / "carrousel.pdf"
    pages[0].save(sortie, "PDF", save_all=True, append_images=pages[1:], resolution=150)
    return sortie


def main():
    ap = argparse.ArgumentParser(description="Fabrique les images d'un carrousel depuis plan.json.")
    ap.add_argument("dossier", nargs="?", help="dossier du carrousel (ex. carrousels/mon-sujet)")
    ap.add_argument("--nouveau", metavar="NOM", help="crée carrousels/NOM/plan.json à remplir")
    ap.add_argument("--sans-controle", action="store_true", help="ne lance pas verifier.py à la fin")
    ap.add_argument("--pdf", action="store_true", help="refait seulement carrousel.pdf (pour LinkedIn) à partir des slides")
    a = ap.parse_args()
    if a.nouveau:
        return nouveau(a.nouveau)
    if not a.dossier:
        ap.print_help()
        return
    dossier = Path(a.dossier)
    if not dossier.is_absolute() and not dossier.exists():
        dossier = ICI / a.dossier
    if a.pdf:
        f = faire_pdf(dossier); dire(f"{f.name} prêt dans {dossier.name}/ : c'est le carrousel à publier sur LinkedIn."); return
    plan = lire_json(dossier / "plan.json")
    S = charger_style(plan, dossier)
    slides = plan.get("slides") or []
    if not slides:
        erreur("plan.json n'a aucune slide.")
    auteur = dict(plan.get("auteur") or {})
    if auteur.get("photo"):
        auteur["photo_img"] = ouvrir_photo(chemin(auteur["photo"], dossier))
    for vieux in dossier.glob("slide-*.png"):
        vieux.unlink()
    metas, images = [], []
    n = len(slides)
    for i, s in enumerate(slides, 1):
        if s.get("type") == "idee" and S.get("numero_grand") and "numero" not in s:
            s = dict(s, numero=f"{sum(1 for x in slides[:i] if x.get('type') in ('idee', 'liste')):02d}")
        im, m = rendre_slide(s, i, n, S, auteur, dossier)
        im.save(dossier / m["fichier"], optimize=True)
        images.append(im)
        metas.append(m)
    planche(images, dossier / "planche.jpg")
    faire_pdf(dossier, images)
    (dossier / "legende.txt").write_text(str(plan.get("legende") or "").strip() + "\n", encoding="utf-8")
    ecrire_json(dossier / "rendu.json", {"format": S["format"], "largeur": W, "hauteur": images[0].height,
                                          "mots_max": S.get("mots_max", 40),
                                          "accents": [c for c in (S.get("accent"), S.get("accent_sur_photo")) if c and S.get("accent_style", "couleur") == "couleur"],
                                          "slides": metas})
    dire(f"{n} slides faites dans {dossier.name}/ (planche.jpg = toutes d'un coup d'œil).")
    if not a.sans_controle:
        r = subprocess.run([sys.executable, str(ICI / "verifier.py"), str(dossier)])
        sys.exit(r.returncode)


if __name__ == "__main__":
    main()
