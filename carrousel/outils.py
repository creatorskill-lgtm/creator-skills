"""Outils communs du Carrousel : polices libres, texte riche (**gras**, ==accent==), émojis, couleurs, photos.
Tout est en Python + Pillow : marche pareil sur Mac et Windows."""
import json, re, sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
except ImportError:
    print("ERREUR : il manque Pillow. Lance « python -m pip install -r requirements.txt ».")
    sys.exit(1)

ICI = Path(__file__).resolve().parent
POLICES = ICI / "polices"
EMOJI = POLICES / "NotoColorEmoji.ttf"
W = 1080
HAUTEURS = {"4:5": 1350, "3:4": 1440}

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def erreur(msg):
    print("ERREUR : " + msg, flush=True)
    sys.exit(1)


def dire(msg):
    print(msg, flush=True)


def lire_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        erreur(f"fichier introuvable : {p}")
    except json.JSONDecodeError as e:
        erreur(f"{Path(p).name} est mal écrit (ligne {e.lineno}, colonne {e.colno}) : {e.msg}.")


def ecrire_json(p, d):
    Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------- couleurs ----------
def rgb(c):
    if isinstance(c, (list, tuple)):
        return tuple(int(v) for v in c[:3])
    c = str(c).strip().lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        erreur(f"couleur mal écrite : « {c} » (il faut #RRGGBB, ex. #1A1A1A).")


def hexa(c):
    return "#%02X%02X%02X" % tuple(c[:3])


def luminance(c):
    def lin(v):
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = c[:3]
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contraste(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ---------- polices ----------
_polices = {}
_manquantes = set()


def police(nom, taille, graisse=None, largeur=None):
    taille = max(8, int(round(taille)))
    cle = (nom, taille, graisse, largeur)
    if cle in _polices:
        return _polices[cle]
    chemin = POLICES / nom
    if not chemin.exists():
        if nom not in _manquantes:
            _manquantes.add(nom)
            dire(f"Attention : la police {nom} n'est pas dans polices/, je prends Inter.ttf.")
        chemin = POLICES / "Inter.ttf"
    f = ImageFont.truetype(str(chemin), taille)
    try:
        vals = []
        for a in f.get_variation_axes():
            n = a["name"] if isinstance(a["name"], str) else a["name"].decode("latin-1")
            v = a.get("default", a["minimum"])
            if "eight" in n and graisse:
                v = graisse
            elif "idth" in n and largeur:
                v = largeur
            elif "ptical" in n:
                v = 32 if taille >= 40 else max(14, taille * 0.8)
            vals.append(min(max(v, a["minimum"]), a["maximum"]))
        f.set_variation_by_axes(vals)
    except (OSError, AttributeError, KeyError):
        pass  # police fixe (une seule graisse)
    _polices[cle] = f
    return f


def police_variable(nom):
    try:
        ImageFont.truetype(str(POLICES / nom), 20).get_variation_axes()
        return True
    except Exception:
        return False


# ---------- émojis ----------
_EMO = [(0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B50, 0x2B55), (0x2300, 0x23FF), (0x1F1E6, 0x1F1FF)]


def est_emoji(ch):
    o = ord(ch)
    return any(a <= o <= b for a, b in _EMO)


_emoji_cache = {}


def image_emoji(ch, taille):
    cle = (ch, int(taille))
    if cle in _emoji_cache:
        return _emoji_cache[cle]
    im = None
    try:
        f = ImageFont.truetype(str(EMOJI), 109)
        tmp = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(tmp).text((10, 10), ch, font=f, embedded_color=True)
        bb = tmp.getbbox()
        if bb:
            tmp = tmp.crop(bb)
            h = max(8, int(taille * 0.92))
            im = tmp.resize((max(1, round(tmp.width * h / tmp.height)), h), Image.LANCZOS)
    except Exception:
        im = None  # émoji impossible à dessiner : on le saute
    _emoji_cache[cle] = im
    return im


# ---------- texte riche ----------
def typo_fr(t):
    """Espaces insécables du français : « mot ? » ne se coupe jamais avant le « ? »."""
    t = t.replace("\u202f", "\u00a0")
    t = re.sub(r"(\w)'(\w)", "\\1’\\2", t)
    t = re.sub(r" ([?!:;»%€])", "\u00a0\\1", t)
    t = re.sub(r"« ", "«\u00a0", t)
    t = re.sub(r"(\d) (\d{3})\b", "\\1\u00a0\\2", t)
    return t.replace("\ufe0f", "").replace("\u200d", "")


def nettoyer(t):
    """Texte sans les marques ** et ==."""
    return re.sub(r"\*\*|==", "", str(t or ""))


def compter_mots(t):
    return len(re.findall(r"[\w’']+", nettoyer(t)))


def analyser(texte, casse="normal"):
    """Renvoie une liste de lignes forcées ; chaque ligne = liste de mots ; chaque mot = liste de (texte, gras, accent)."""
    texte = typo_fr(str(texte or ""))
    if casse == "majuscules":
        texte = texte.upper()
    elif casse == "minuscules":
        texte = texte.lower()
    lignes = []
    for brute in re.split(r"\n| \| ", texte):
        gras = accent = False
        mots, mot = [], []
        for morceau in re.split(r"(\*\*|==)", brute):
            if morceau == "**":
                gras = not gras
                continue
            if morceau == "==":
                accent = not accent
                continue
            for i, bout in enumerate(re.split(r"( )", morceau)):
                if bout == " ":
                    if mot:
                        mots.append(mot)
                    mot = []
                elif bout:
                    mot.append((bout, gras, accent))
        if mot:
            mots.append(mot)
        lignes.append(mots)
    return lignes


PETITS = set("à a au aux de du des d’ le la les l’ un une en et ou ne n’ se sa son ses ta ton tes ma mon mes ce cet par pour sur dans avec que qui y on je tu il elle".split())


def _petit(mot):
    t = nettoyer("".join(x for x, _, _ in mot)).lower()
    return t in PETITS or (t.isdigit() and len(t) <= 3)


class Bloc:
    """Un bloc de texte qui passe à la ligne tout seul et sait se dessiner."""

    def __init__(self, texte, S, role="texte", taille=44, couleur=None, police_nom=None, graisse=None,
                 graisse_gras=None, interligne=None, casse=None, align=None, interlettre=0.0, accent=None):
        self.texte, self.S, self.role = texte, S, role
        self.taille = taille
        self.couleur = rgb(couleur or S["texte"])
        self.accent = rgb(accent or S["accent"])
        self.police_nom = police_nom or S["texte_police"]
        self.graisse = graisse or S.get("texte_graisse", 400)
        self.graisse_gras = graisse_gras or S.get("gras_graisse", 750)
        self.interligne = interligne or S.get("texte_interligne", 1.3)
        self.casse = casse or "normal"
        self.align = align or S.get("alignement", "gauche")
        self.interlettre = interlettre
        self.mots = analyser(texte, self.casse)
        self.lignes, self.h, self.largeur_max = [], 0, 0

    def _f(self, gras):
        if gras:
            if police_variable(self.police_nom):
                return police(self.police_nom, self.taille, self.graisse_gras, self.S.get("largeur_police")), 0
            return police(self.police_nom, self.taille, self.graisse), max(1, round(self.taille / 32))
        return police(self.police_nom, self.taille, self.graisse, self.S.get("largeur_police")), 0

    def _larg_run(self, txt, gras):
        f, ep = self._f(gras)
        x = 0.0
        for seg, emo in self._segments(txt):
            if emo:
                x += self.taille * 1.05
            else:
                x += f.getlength(seg) + self.interlettre * self.taille * len(seg) + ep
        return x

    @staticmethod
    def _segments(txt):
        out, cur, cur_e = [], "", None
        for ch in txt:
            e = est_emoji(ch)
            if cur and e != cur_e:
                out.append((cur, cur_e))
                cur = ""
            if e:
                out.append((ch, True))
                cur, cur_e = "", None
                continue
            cur += ch
            cur_e = e
        if cur:
            out.append((cur, cur_e))
        return out

    def _larg_mot(self, mot):
        return sum(self._larg_run(t, g) for t, g, _ in mot)

    def _couper(self, mots, largeur, esp):
        """Coupe gourmande, sans laisser un petit mot (« de », « à », « 3 ») au bout d'une ligne."""
        lignes, ligne, lw = [], [], 0.0
        for m in mots:
            mw = self._larg_mot(m)
            if ligne and lw + esp + mw > largeur:
                report = []
                while len(ligne) > 1 and _petit(ligne[-1][0]):
                    report.insert(0, ligne.pop())
                lignes.append(ligne)
                ligne = report
                lw = sum(w for _, w in ligne) + esp * max(0, len(ligne) - 1)
            lw = lw + (esp if ligne else 0) + mw
            ligne.append((m, mw))
        lignes.append(ligne)
        return [(l, sum(w for _, w in l) + esp * max(0, len(l) - 1)) for l in lignes]

    def mise_en_page(self, largeur):
        """Coupe en lignes. Renvoie False si un mot seul est plus large que la place."""
        esp = self._f(False)[0].getlength(" ")
        self.lignes, ok = [], True
        equilibre = self.role in ("titre", "surtitre")
        self.orphelin = False
        for mots in self.mots:
            if any(self._larg_mot(m) > largeur for m in mots):
                ok = False
            ls = self._couper(mots, largeur, esp)
            if equilibre and len(ls) > 1:   # titre : lignes de longueur proche (jamais un mot seul en bas)
                bas, haut = largeur * 0.4, largeur
                for _ in range(14):
                    mil = (bas + haut) / 2
                    if len(self._couper(mots, mil, esp)) <= len(ls):
                        haut = mil
                    else:
                        bas = mil
                ls = self._couper(mots, haut + 1, esp)
            if len(mots) >= 2 and len(ls) > 1 and any(len(l) == 1 for l, _ in ls):
                self.orphelin = True
            self.lignes += ls
        n = len(self.lignes)
        self.lh = self.taille * self.interligne
        self.h = (n - 1) * self.lh + self.taille * 1.08 if n else 0
        self.largeur_max = max((lw for _, lw in self.lignes), default=0)
        self.esp = esp
        return ok and self.largeur_max <= largeur + 0.5

    def dessiner(self, img, x, y, largeur, ombre=False):
        d = ImageDraw.Draw(img)
        boites = []
        style_acc = self.S.get("accent_style", "couleur")
        surl = rgb(self.S.get("surligne_couleur", "#FFE066"))
        for i, (ligne, lw) in enumerate(self.lignes):
            base = y + self.taille * 0.86 + i * self.lh
            if self.align == "centre":
                cx = x + (largeur - lw) / 2
            elif self.align == "droite":
                cx = x + largeur - lw
            else:
                cx = x
            x0 = cx
            # surlignage des mots accent (derrière le texte)
            if style_acc in ("surligne", "souligne"):
                xx = cx
                for j, (m, mw) in enumerate(ligne):
                    if any(a for _, _, a in m):
                        suivant_acc = j + 1 < len(ligne) and any(a for _, _, a in ligne[j + 1][0])
                        fin = xx + mw + (self.esp if suivant_acc else 0)
                        if style_acc == "surligne":
                            d.rounded_rectangle([xx - 8, base - self.taille * 0.80, fin + 8, base + self.taille * 0.20],
                                                radius=int(self.taille * 0.12), fill=surl)
                        else:
                            ep = max(4, int(self.taille * 0.09))
                            d.rectangle([xx, base + self.taille * 0.10, fin, base + self.taille * 0.10 + ep], fill=self.accent)
                    xx += mw + self.esp
            for m, mw in ligne:
                for txt, gras, acc in m:
                    f, ep = self._f(gras)
                    col = self.accent if (acc and style_acc == "couleur") else self.couleur
                    if acc and style_acc == "surligne":
                        st = self.S.get("surligne_texte")
                        col = rgb(st) if st else max(((17, 17, 17), (255, 255, 255)), key=lambda c: contraste(c, surl))
                    for seg, emo in self._segments(txt):
                        if emo:
                            e = image_emoji(seg, self.taille)
                            if e is not None:
                                img.paste(e, (int(cx + self.taille * 0.06), int(base - self.taille * 0.80)), e)
                            cx += self.taille * 1.05
                            continue
                        if self.interlettre:
                            for k, ch in enumerate(seg):
                                px = cx + f.getlength(seg[:k]) + self.interlettre * self.taille * k
                                if ombre:
                                    d.text((px + 2, base + 3), ch, font=f, fill=(0, 0, 0), anchor="ls")
                                d.text((px, base), ch, font=f, fill=col, anchor="ls", stroke_width=ep, stroke_fill=col)
                            cx += f.getlength(seg) + self.interlettre * self.taille * len(seg) + ep
                        else:
                            if ombre:
                                d.text((cx + 2, base + 3), seg, font=f, fill=(0, 0, 0), anchor="ls")
                            d.text((cx, base), seg, font=f, fill=col, anchor="ls", stroke_width=ep, stroke_fill=col)
                            cx += f.getlength(seg) + ep
                cx += self.esp
            boites.append([int(x0), int(base - self.taille * 0.80), int(x0 + lw), int(base + self.taille * 0.24)])
        return boites

    def veuve(self):
        """Vrai si la dernière ligne d'un paragraphe n'a qu'un petit mot."""
        if len(self.lignes) < 2:
            return False
        dern = self.lignes[-1][0]
        return len(dern) == 1 and len(nettoyer("".join(t for t, _, _ in dern[0][0]))) <= 4


# ---------- photos ----------
def ouvrir_photo(chemin):
    p = Path(chemin)
    if not p.exists():
        erreur(f"photo introuvable : {chemin}")
    if p.suffix.lower() in (".heic", ".heif"):
        try:
            import pillow_heif
            pillow_heif.register_heif_opener()
        except ImportError:
            erreur(f"{p.name} est une photo iPhone (HEIC) : exporte-la en JPG (Photos > Exporter) et redonne-la-moi.")
    try:
        return ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    except Exception:
        erreur(f"je n'arrive pas à ouvrir la photo {p.name} (prends un JPG ou un PNG).")


def recadrer(im, w, h, fx=0.5, fy=0.45):
    """Remplit w x h sans déformer, centré sur le point (fx, fy) de la photo."""
    iw, ih = im.size
    k = max(w / iw, h / ih)
    nw, nh = max(w, round(iw * k)), max(h, round(ih * k))
    im = im.resize((nw, nh), Image.LANCZOS)
    x = min(max(int(fx * nw - w / 2), 0), nw - w)
    y = min(max(int(fy * nh - h / 2), 0), nh - h)
    return im.crop((x, y, x + w, y + h))


def coins_ronds(im, r):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=r, fill=255)
    return m


def planche(images, sortie, hauteur=480, par_ligne=5, fond=(232, 232, 232), titre_lignes=None):
    """Planche de toutes les slides côte à côte (pour juger d'un coup d'œil)."""
    vignettes = [im.convert("RGB").resize((round(im.width * hauteur / im.height), hauteur), Image.LANCZOS) for im in images]
    if not vignettes:
        return
    g = 24
    lignes = [vignettes[i:i + par_ligne] for i in range(0, len(vignettes), par_ligne)]
    lw = max(sum(v.width for v in l) + g * (len(l) + 1) for l in lignes)
    out = Image.new("RGB", (lw, len(lignes) * (hauteur + g) + g), fond)
    y = g
    for l in lignes:
        x = g
        for v in l:
            out.paste(v, (x, y))
            x += v.width + g
        y += hauteur + g
    out.save(sortie, quality=90)
