#!/usr/bin/env python3
"""Le Carrousel, carrousel d'inspiration : récupère les slides d'un carrousel que la personne aime, mesure ce qui
se mesure, et prépare des images pour que Codex REGARDE le style et écrive style.json.

  python inspiration.py https://www.instagram.com/p/XXXX/ --nom camille     (lien public : essai gratuit avec gallery-dl)
  python inspiration.py captures/ --nom camille                            (un dossier de captures d'écran)
  python inspiration.py capture1.png capture2.png --nom camille            (ou des fichiers)
  python inspiration.py captures/ --nom camille --recadrer 0,310,1170,1772 (captures de téléphone : garde seulement la slide)

Sortie dans inspirations/<nom>/ :
  images/slide-01.png…   les slides, mises à 1080 de large
  planche.jpg            toutes les slides d'un coup d'œil
  zoom-01.jpg…           chaque slide à la taille réelle avec une règle rose (trait tous les 10 px, chiffre tous les 100 px)
  mesures.md             format, fond, couleurs, lignes de texte (position, hauteur, taille de police probable), photos
"""
import argparse, re, shutil, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path

from outils import ICI, W, Image, ImageDraw, dire, erreur, hexa, ouvrir_photo, planche, police

EXT = {".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif"}


def slug(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()[:40] or "inspiration"


def telecharger(lien, tmp):
    """Essaie gallery-dl puis yt-dlp (gratuits). Renvoie la liste des images, ou [] si le site bloque."""
    essais = [[sys.executable, "-m", "gallery_dl", "-q", "-D", str(tmp), lien],
              [sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "--skip-download", "--write-all-thumbnails",
               "-o", str(Path(tmp) / "%(autonumber)s.%(ext)s"), lien]]
    for cmd in essais:
        try:
            subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        except Exception:
            continue
        imgs = sorted(p for p in Path(tmp).rglob("*") if p.suffix.lower() in EXT)
        if imgs:
            return imgs
    return []


def mesurer(im):
    """Fond, couleurs et lignes de texte d'une slide (1080 de large)."""
    petit = im.resize((W // 4, round(im.height / 4)))
    q = petit.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    compte = sorted(q.getcolors(), reverse=True)
    tot = petit.width * petit.height
    couleurs = [(hexa(pal[i * 3:i * 3 + 3]), round(100 * c / tot)) for c, i in compte]
    fond = tuple(int(couleurs[0][0][k:k + 2], 16) for k in (1, 3, 5))

    # zones « photo » : blocs de 40x40 très variés en couleurs
    px = im.load()
    photo = []
    B = 40
    for by in range(0, im.height - B, B):
        for bx in range(0, im.width - B, B):
            vals = Counter()
            for yy in range(by, by + B, 4):
                for xx in range(bx, bx + B, 4):
                    r, g, b = px[xx, yy][:3]
                    vals[(r // 24, g // 24, b // 24)] += 1
            if len(vals) >= 18:
                photo.append((bx, by))
    boite_photo = None
    if len(photo) >= 20:
        xs, ys = [p[0] for p in photo], [p[1] for p in photo]
        boite_photo = (min(xs), min(ys), max(xs) + B, max(ys) + B)

    # lignes de texte : rangées où des pixels s'écartent nettement du fond (hors photo)
    def encre(x, y):
        r, g, b = px[x, y][:3]
        return abs(r - fond[0]) + abs(g - fond[1]) + abs(b - fond[2]) > 160

    def dans_photo(x, y):
        return boite_photo and boite_photo[0] <= x <= boite_photo[2] and boite_photo[1] <= y <= boite_photo[3]

    rangs = []
    for y in range(im.height):
        xs = [x for x in range(0, im.width, 2) if not dans_photo(x, y) and encre(x, y)]
        rangs.append((min(xs), max(xs), len(xs)) if len(xs) >= 2 else None)
    lignes, debut = [], None
    for y, r in enumerate(rangs + [None]):
        if r and debut is None:
            debut = y
        elif not r and debut is not None:
            seg = [rangs[k] for k in range(debut, y) if rangs[k]]
            h = y - debut
            if h >= 12:
                x0, x1 = min(s[0] for s in seg), max(s[1] for s in seg)
                # couleur du texte : la plus foncée/claire présente dans la ligne
                cols = Counter()
                for yy in range(debut, y, 2):
                    for xx in range(x0, x1 + 1, 3):
                        if encre(xx, yy):
                            c = px[xx, yy][:3]
                            cols[(c[0] // 16 * 16, c[1] // 16 * 16, c[2] // 16 * 16)] += 1
                coul = hexa(cols.most_common(1)[0][0]) if cols else "?"
                lignes.append({"y": debut, "h": h, "x0": x0, "x1": x1, "couleur": coul})
            debut = None
    return fond, couleurs, boite_photo, lignes


def lignes_md(lignes):
    out = []
    med = sorted(l["h"] for l in lignes)[len(lignes) // 2]
    for k, l in enumerate(lignes):
        quoi = "bloc" if l["h"] > 1.8 * med and l["h"] > 70 else f"police ≈ {round(l['h'] * 1.05)}-{round(l['h'] * 1.35)} px"
        ecart = f", écart avec la ligne d'avant {l['y'] - lignes[k - 1]['y'] - lignes[k - 1]['h']} px" if k else ""
        out.append(f"  - y {l['y']}-{l['y'] + l['h']} (hauteur {l['h']} px), x {l['x0']}-{l['x1']}, couleur {l['couleur']}, {quoi}{ecart}")
    return out


def regle(im):
    """Copie de la slide avec une règle rose en haut et à gauche."""
    im = im.copy()
    d = ImageDraw.Draw(im)
    f = police("Inter.ttf", 18, 700)
    rose = (255, 0, 140)
    for v in range(0, max(im.width, im.height), 10):
        L = 26 if v % 100 == 0 else 14 if v % 50 == 0 else 8
        if v < im.width:
            d.line([(v, 0), (v, L)], fill=rose, width=2)
            if v % 100 == 0 and v:
                d.text((v + 3, L), str(v), font=f, fill=rose)
        if v < im.height:
            d.line([(0, v), (L, v)], fill=rose, width=2)
            if v % 100 == 0 and v:
                d.text((L + 2, v - 9), str(v), font=f, fill=rose)
    return im


def main():
    ap = argparse.ArgumentParser(description="Prépare un carrousel d'inspiration (lien public, dossier ou captures).")
    ap.add_argument("sources", nargs="+")
    ap.add_argument("--nom")
    ap.add_argument("--recadrer", help="x0,y0,x1,y1 : garde seulement cette zone de chaque capture (en pixels de la capture)")
    a = ap.parse_args()
    nom = slug(a.nom or Path(a.sources[0]).stem)
    sortie = ICI / "inspirations" / nom
    imgs = []
    tmp = None
    for s in a.sources:
        if re.match(r"https?://", s):
            tmp = Path(tempfile.mkdtemp(prefix="carrousel-"))
            dire("Je télécharge le carrousel d'inspiration…")
            got = telecharger(s, tmp)
            if not got:
                erreur("Instagram bloque le téléchargement de ce carrousel. Fais une capture d'écran de chaque slide, "
                       "mets-les dans un dossier, et donne-moi ce dossier.")
            imgs += got
        else:
            p = Path(s)
            if not p.exists() and (ICI / s).exists():
                p = ICI / s
            if p.is_dir():
                imgs += sorted((x for x in p.iterdir() if x.suffix.lower() in EXT), key=lambda x: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", x.name)])
            elif p.exists():
                imgs.append(p)
            else:
                erreur(f"introuvable : {s}")
    if not imgs:
        erreur("aucune image trouvée (formats : png, jpg, webp, heic).")
    if len(imgs) > 20:
        imgs = imgs[:20]
    if (sortie / "images").exists():
        shutil.rmtree(sortie / "images")
    (sortie / "images").mkdir(parents=True, exist_ok=True)
    for z in sortie.glob("zoom-*.jpg"):
        z.unlink()
    boite = [int(v) for v in a.recadrer.split(",")] if a.recadrer else None
    slides = []
    for i, p in enumerate(imgs, 1):
        im = ouvrir_photo(p)
        if boite:
            im = im.crop(boite)
        im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
        im.save(sortie / "images" / f"slide-{i:02d}.png")
        regle(im).save(sortie / f"zoom-{i:02d}.jpg", quality=90)
        slides.append(im)
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    planche(slides, sortie / "planche.jpg", hauteur=480, par_ligne=5)

    h = slides[0].height
    ratio = h / W
    fmt = "4:5 (1080x1350)" if abs(ratio - 1.25) < 0.04 else "3:4 (1080x1440)" if abs(ratio - 1.333) < 0.04 else \
        f"autre ({W}x{h}) : capture avec l'interface d'Instagram ? relance avec --recadrer"
    md = [f"# Inspiration « {nom} » : {len(slides)} slides", "",
          f"- Format : {fmt}",
          "- Mesures en pixels d'une slide de 1080 de large (comme style.json).",
          "- « police ≈ » : taille probable de la police. Bas de la fourchette si la ligne a des accents ET des jambages "
          "(é, p, g), haut si elle n'a que des lettres simples ou des MAJUSCULES. Vérifie sur zoom-XX.jpg avec la règle.",
          "- « bloc » = trop haut pour une ligne de texte : photo, photo ronde + nom, dessin, ou grand titre serré. Regarde l'image.", ""]
    for i, im in enumerate(slides, 1):
        fond, couleurs, bp, lignes = mesurer(im)
        md.append(f"## Slide {i}")
        md.append(f"- Fond : {hexa(fond)} ; couleurs (part de l'image) : " + ", ".join(f"{c} {p} %" for c, p in couleurs[:5]))
        md.append(f"- Photo : {'oui, de x=%d y=%d à x=%d y=%d' % bp if bp else 'non'}")
        if lignes:
            gauche = Counter(l["x0"] // 10 * 10 for l in lignes).most_common(1)[0][0]
            centres = [abs((l["x0"] + l["x1"]) / 2 - W / 2) for l in lignes]
            align = "centré" if sum(c < 30 for c in centres) > len(lignes) / 2 and len(set(l["x0"] // 20 for l in lignes)) > 1 else "à gauche"
            md.append(f"- Texte {align}, marge gauche la plus fréquente ≈ {gauche} px, {len(lignes)} lignes :")
            md += lignes_md(lignes)
        md.append("")
    (sortie / "mesures.md").write_text("\n".join(md), encoding="utf-8")
    rel = sortie.relative_to(ICI)
    dire(f"Inspiration prête : {rel}/ ({len(slides)} slides).")
    dire(f"Regarde {rel}/planche.jpg puis chaque {rel}/zoom-XX.jpg, lis {rel}/mesures.md, puis écris {rel}/style.json.")


if __name__ == "__main__":
    main()
