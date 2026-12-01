#!/usr/bin/env python3
"""Le Monteur (Creator Skills, édition ChatGPT) : monte une vidéo en reel 9:16 prêt à poster, gratuit, Mac et Windows.

  python monter.py ma-video.mp4 --titre "**8 millions** gagnés | avec des **toilettes** 🚽"
  python monter.py ma-video.mp4 --debut 323 --fin 352 --titre "..." --musique musique/ma-musique.mp3
  python monter.py ma-video.mp4 --preparer        -> transcrit, coupe, écrit montage.json (titre, lignes), sans rendu final
  python monter.py --clip clips/mon-clip           -> refait le clip depuis son montage.json (après une correction)
  python monter.py ma-video.mp4 --style inspirations/gaspard/style.json   -> style repris d'une vidéo d'inspiration

Le style maison (sans --style) : image carrée serrée sur la personne, fond = la même vidéo floutée et assombrie, titre blanc sur 2 lignes
(**gras** sur les mots clés, « | » = 2e ligne, émojis), sous-titres en MAJUSCULES espacées qui s'allument au fil de la voix,
musique sous la voix, blancs et reprises coupés. Vidéo verticale = plein écran avec le même titre et les mêmes sous-titres.
Sortie : clips/<nom>/final.mp4 + apercu.jpg + verif.json (le contrôle automatique).
"""
import argparse, hashlib, json, re, sys, time, unicodedata
from pathlib import Path

from outils import ICI, W, H, blancs, dire, empreinte, energie, erreur, lancer, lufs, sonde, transcrire, verifier_ffmpeg
from dessin import PETITS_MOTS, calques, norm, propre

# Le style maison (utilisé sans vidéo d'inspiration). Un style.json d'inspiration remplace ces valeurs,
# et montage.json peut encore en changer une pour un seul clip.
STYLE = json.loads((ICI / "styles" / "maison.json").read_text(encoding="utf-8"))
STYLE.pop("_aide", None)
STYLE.update({"titre_largeur_max": STYLE.get("titre_largeur_max", 1000), "musique_debut": 0, "volume_cible": -14, "blanc_max": 0.5})
REMPLISSAGE = {"euh", "heu", "euhh", "hum", "hmm", "mmh", "um", "uh", "uhm", "erm", "ehm"}


# ---------- texte ----------
def nettoyer(mots):
    """Mots à retirer : « euh » et faux départs (« il a com… il a commencé » -> on garde la 2e prise)."""
    t = [norm(m["mot"]) for m in mots]
    retires, notes = set(), []
    for i, x in enumerate(t):
        if x in REMPLISSAGE:
            retires.add(i); notes.append(f"« {mots[i]['mot']} » retiré ({mots[i]['debut']:.1f} s)")
    i, n = 0, len(t)
    while i < n:
        fait = False
        for k in (4, 3, 2):
            for j in range(i + k, min(i + 7, n - k) + 1):
                if t[i:i + k] != t[j:j + k] or not all(t[i:i + k]):
                    continue
                d = j - i
                if t[j:j + k] == t[j + d:j + d + k] or (i >= d and t[i - d:i] == t[i:j]):
                    continue   # répétition voulue (« en live, en live, en live »)
                pause = mots[j]["debut"] - mots[j - 1]["fin"]
                ponctue = re.search(r"[,.;:!?]$", mots[j - 1]["mot"])
                phrase_redite = d >= 3 and t[i:j] == t[j:j + d]   # la même phrase dite 2 fois : on garde la 2e
                if (pause >= 0.3 and not ponctue) or phrase_redite:
                    for q in range(i, j):
                        retires.add(q)
                    notes.append(f"reprise coupée : « {' '.join(m['mot'] for m in mots[i:j])} » ({mots[i]['debut']:.1f} s)")
                    i, fait = j, True
                    break
            if fait:
                break
        if not fait:
            i += 1
    return sorted(retires), notes


def lignes_auto(mots):
    """Découpe en lignes courtes (20 lettres, 4 mots max), coupées aux virgules, points et pauses.
    Jamais un nom propre coupé en deux (« TikTok | Shop »), jamais un mot tout seul s'il peut rejoindre sa voisine."""
    lignes, cur = [], []
    for q, m in enumerate(mots):
        cur.append(m)
        txt = " ".join(propre(x["mot"]) for x in cur)
        suiv = mots[q + 1] if q + 1 < len(mots) else None
        coupe = suiv is None or re.search(r"[,.;:!?…]$", m["mot"]) or (suiv["debut"] - m["fin"] > 0.35)
        if suiv and not coupe:
            plus = txt + " " + propre(suiv["mot"])
            nom_propre = m["mot"][:1].isupper() and suiv["mot"][:1].isupper() and len(cur) > 1
            petit = norm(m["mot"]) in PETITS_MOTS   # on ne finit pas une ligne sur « the », « de », « ton »…
            coupe = (len(plus) > 20 or len(cur) >= 4) and not ((nom_propre or petit) and len(plus) <= 26)
            if suiv["mot"][:1].isupper() and not m["mot"][:1].isupper():
                coupe = True   # une majuscule = une nouvelle phrase
        if coupe:
            lignes.append([txt, len(cur)]); cur = []
    # un mot seul rejoint la ligne d'avant (ou d'après) si ça tient
    i = 0
    while i < len(lignes):
        t, n = lignes[i]
        if n == 1 and len(lignes) > 1:
            if i > 0 and len(lignes[i - 1][0]) + len(t) + 1 <= 24:
                lignes[i - 1] = [lignes[i - 1][0] + " " + t, lignes[i - 1][1] + 1]; del lignes[i]; continue
            if i + 1 < len(lignes) and len(lignes[i + 1][0]) + len(t) + 1 <= 24:
                lignes[i + 1] = [t + " " + lignes[i + 1][0], lignes[i + 1][1] + 1]; del lignes[i]; continue
        i += 1
    return lignes


# ---------- coupes ----------
def segments(mots, retires, debut, fin, db, fps, blanc_max):
    """Morceaux gardés de la vidéo d'origine : chaque mot entier, aucun blanc de plus de blanc_max."""
    r = set(retires)
    gardes = [(i, m) for i, m in enumerate(mots) if i not in r]
    if not gardes:
        erreur("il ne reste aucun mot à garder : vérifie « mots_retires » dans montage.json.")
    segs = []
    prec = None
    for i, m in gardes:
        a, b = m["debut"] - 0.08, m["fin"] + 0.15
        if prec is not None:
            entre = [mots[q] for q in range(prec + 1, i) if q in r]
            if entre:
                a = max(a, entre[-1]["fin"] + 0.02)
                segs[-1][1] = min(segs[-1][1], entre[0]["debut"] - 0.02)
            if not entre and m["debut"] - mots[prec]["fin"] <= blanc_max - 0.1:
                segs[-1][1] = max(segs[-1][1], b); prec = i; continue
            a = max(a, segs[-1][1])
        segs.append([a, b]); prec = i
    segs[0][0] = max(segs[0][0], mots[gardes[0][0]]["debut"] - 0.05)
    segs[-1][1] = segs[-1][1] + 0.1
    segs = [[max(a, debut), min(b, fin)] for a, b in segs]
    # vrais blancs (mesurés au son) à l'intérieur d'un morceau : on les retire aussi
    calmes = [(debut + x + 0.12, debut + y - 0.12) for x, y in blancs(db, mini=blanc_max - 0.05)]
    out = []
    for a, b in segs:
        morceaux = [[a, b]]
        for x, y in calmes:
            nv = []
            for c, d in morceaux:
                if x > c + 0.05 and y < d - 0.05:
                    nv += [[c, x], [y, d]]
                else:
                    nv.append([c, d])
            morceaux = nv
        out += morceaux
    # bords de chaque morceau : on retire le calme au début et à la fin (on garde 0,1 s avant et 0,2 s après la voix)
    from outils import calme as est_calme
    cm = est_calme(db) if len(db) else []
    def fort(t):
        k = int((t - debut) / 0.02)
        return 0 <= k < len(cm) and not cm[k]
    for s_ in out:
        a, b = s_
        x = a
        while x < b and not fort(x):
            x += 0.02
        y = b
        while y > x and not fort(y - 0.02):
            y -= 0.02
        if y - x > 0.05:
            s_[0], s_[1] = max(a, x - 0.1), min(b, y + 0.2)
    out = [[round(round(a * fps) / fps, 4), round(round(b * fps) / fps, 4)] for a, b in out]
    return [s for s in out if s[1] - s[0] >= 0.06]


def placer(t, segs):
    """Temps de la vidéo d'origine -> temps dans le clip coupé."""
    off = 0.0
    for a, b in segs:
        if t <= b:
            return round(off + max(0.0, t - a), 3)
        off += b - a
    return round(off, 3)


def couper(video, segs, sortie, a_son):
    if not a_son:
        erreur("cette vidéo n'a pas de son : le Monteur coupe au ras de la voix, il lui faut une voix.")
    s0 = max(0.0, segs[0][0] - 1.0)
    n = len(segs)
    fc = [f"[0:v]split={n}" + "".join(f"[v{i}]" for i in range(n)), f"[0:a]asplit={n}" + "".join(f"[a{i}]" for i in range(n))]
    for i, (a, b) in enumerate(segs):
        fc.append(f"[v{i}]trim=start={a - s0:.4f}:end={b - s0:.4f},setpts=PTS-STARTPTS[vt{i}]")
        fc.append(f"[a{i}]atrim=start={a - s0:.4f}:end={b - s0:.4f},asetpts=PTS-STARTPTS[at{i}]")
    fc.append("".join(f"[vt{i}][at{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]")
    graphe = Path(sortie).with_suffix(".graphe.txt")
    graphe.write_text(";\n".join(fc), encoding="utf-8")
    lancer(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{s0:.3f}", "-i", video, "-filter_complex", graphe.read_text(encoding="utf-8").replace(";\n", ";"),
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", sortie], "la coupe")


# ---------- recadrage ----------
def visages(video, debut, fin, w):
    """Visages repérés sur 8 images (OpenCV + modèle YuNet, gratuit). Lancé à part pour ne pas mélanger OpenCV et Whisper."""
    import subprocess, cv2, numpy as np
    det = cv2.FaceDetectorYN.create(str(ICI / "modeles" / "visage-yunet.onnx"), "", (640, 360), 0.7, 0.3, 50)
    vus = []
    for q in range(8):
        t = debut + (fin - debut) * (q + 0.5) / 8
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=640:-2",
                              "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) if raw else None
        if img is None:
            continue
        det.setInputSize((img.shape[1], img.shape[0]))
        _, f = det.detect(img)
        if f is not None and len(f):
            x, y, fw, fh = max(f[:, :4].tolist(), key=lambda r: r[2] * r[3]); k = w / 640
            vus.append(((x + fw / 2) * k, (y + fh / 2) * k, fh * k))
    return vus


def recadrage_auto(video, info, debut, fin):
    """Carré serré sur la personne. Sans visage trouvé : carré au centre."""
    import subprocess
    w, h = info["w"], info["h"]
    defaut = {"taille": int(h * 0.72), "x": int((w - h * 0.72) / 2), "y": int(h * 0.1)}
    import os
    r = subprocess.run([sys.executable, str(ICI / "monter.py"), "--_visages", str(video), str(debut), str(fin), str(w)],
                       env=dict(os.environ, OPENCV_LOG_LEVEL="ERROR"), capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        vus = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        dire("Je n'ai pas pu chercher le visage (OpenCV) : carré au centre. Tu peux régler « recadrage » dans montage.json.")
        return defaut
    if vus:   # on écarte les visages loin de la personne principale (public, passant)
        mx = sorted(v[0] for v in vus)[len(vus) // 2]
        vus = [v for v in vus if abs(v[0] - mx) <= 0.4 * h]
    if not vus:
        return defaut
    cx = sorted(v[0] for v in vus)[len(vus) // 2]; cy = sorted(v[1] for v in vus)[len(vus) // 2]
    fh = sorted(v[2] for v in vus)[len(vus) // 2]
    taille = max(h * 0.55, min(h, fh * 4.8))
    ecart = max(v[0] for v in vus) - min(v[0] for v in vus)
    if ecart > taille * 0.35:   # la personne bouge : on élargit pour la garder
        taille = min(h, ecart + taille * 0.6)
        cx = (max(v[0] for v in vus) + min(v[0] for v in vus)) / 2
    taille = int(min(taille, w, h))
    x = int(min(max(0, cx - taille / 2), w - taille)); y = int(min(max(0, cy - taille * 0.34), h - taille))
    haut_tete = min(v[1] - v[2] * 0.85 for v in vus)   # haut de la tête le plus haut (cheveux compris), dans la vidéo d'origine
    return {"taille": taille, "x": x, "y": y, "tete_y": int(max(0, haut_tete))}


# ---------- rendu ----------
def descente(C, dossier, R, h):
    """Plein écran : de combien de pixels descendre l'image pour que le titre ne cache pas la tête.
    "image_descente" : "auto" (défaut), ou un nombre de pixels (0 = jamais)."""
    v = C.get("image_descente", "auto")
    if v != "auto":
        return max(0, min(int(v or 0), 600))
    if R.get("tete_y") is None or C.get("titre_style") == "aucun" or not (dossier / "calques" / "titre.png").exists():
        return 0
    from PIL import Image
    bb = Image.open(dossier / "calques" / "titre.png").getchannel("A").getbbox()
    if not bb:
        return 0
    tete = R["tete_y"] * H / h
    return int(min(max(0, bb[3] + 24 - tete), 480)) // 2 * 2


def trouver_musique(C):
    m = C.get("musique")
    if not m:
        return None
    p = Path(m) if Path(m).is_absolute() else ICI / m
    if not p.exists():
        erreur(f"je ne trouve pas la musique {m} : mets le fichier dans le dossier musique/.")
    return p


def verrou():
    """Un seul montage à la fois sur l'ordi : deux rendus en même temps s'abîment (et saturent un petit ordi)."""
    import atexit, os
    v = ICI / ".montage-en-cours"
    if v.exists() and time.time() - v.stat().st_mtime > 1800:
        v.unlink()   # reste d'un montage interrompu il y a plus de 30 min
    try:
        fd = os.open(str(v), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        erreur("un autre montage tourne déjà : attends qu'il finisse, puis relance (un seul à la fois).")
    os.write(fd, str(os.getpid()).encode()); os.close(fd)
    atexit.register(lambda: v.exists() and v.unlink())


def rendre(dossier, forcer=False, sans_rendu=False):
    verrou()
    t0 = time.time()
    C = charger(dossier)
    video = Path(C["video"]) if Path(C["video"]).is_absolute() else ICI / C["video"]
    if not video.exists():
        erreur(f"je ne trouve plus la vidéo {C['video']}.")
    info = sonde(str(video))
    fmt = C.get("format") or C.get("mise_en_page", "auto")
    if fmt not in ("carre", "plein", "bandes"):
        fmt = "carre" if info["w"] > info["h"] else "plein"
    C["format"] = fmt
    large = info["w"] * 16 > info["h"] * 9 * 1.02
    if (fmt == "carre" or (fmt == "plein" and large)) and not C.get("recadrage"):   # plein écran + vidéo large : on suit la personne
        C["recadrage"] = recadrage_auto(str(video), info, C.get("debut") or 0.0, C.get("fin") or info["duree"])
        brut = json.loads((dossier / "montage.json").read_text(encoding="utf-8")); brut["recadrage"] = C["recadrage"]
        (dossier / "montage.json").write_text(json.dumps(brut, ensure_ascii=False, indent=1), encoding="utf-8")
    T = json.loads((dossier / "mots.json").read_text(encoding="utf-8"))
    mots = T["mots"]
    debut, fin = C.get("debut") or 0.0, C.get("fin") or info["duree"]
    # 1. coupe (refaite seulement si les coupes changent)
    etat = json.loads((dossier / ".etat.json").read_text(encoding="utf-8")) if (dossier / ".etat.json").exists() else {}
    cle_coupe = hashlib.sha1(json.dumps(["coupe-v2", empreinte(video), debut, fin, C.get("mots_retires", []), C["blanc_max"]]).encode()).hexdigest()
    coupe = dossier / "coupe.mp4"
    if etat.get("coupe") != cle_coupe or not coupe.exists() or forcer:
        dire("Je coupe les blancs et les reprises…")
        db = energie(video, debut, fin - debut)
        segs = segments(mots, C.get("mots_retires", []), debut, fin, db, info["fps"], C["blanc_max"])
        couper(str(video), segs, str(coupe), info["son"])
        (dossier / "coupes.json").write_text(json.dumps(segs), encoding="utf-8")
        etat["coupe"] = cle_coupe
    segs = json.loads((dossier / "coupes.json").read_text(encoding="utf-8"))
    dur = sonde(str(coupe))["duree"]
    # les sous-titres suivent la voix réentendue sur le clip coupé (plus juste que les temps de la vidéo longue)
    if etat.get("coupe_mots") != cle_coupe or not (dossier / "coupe.mots.json").exists():
        dire("Je réécoute le clip coupé pour caler les sous-titres…")
        km = [{"mot": m["mot"], "debut": m["debut"], "fin": m["fin"]}
              for m in transcrire(str(coupe), modele=C.get("modele", "small"), langue=C.get("langue"), silencieux=True)["mots"]]
        if not km:
            erreur("je n'entends plus de voix après la coupe : vérifie « mots_retires » dans montage.json.")
        (dossier / "coupe.mots.json").write_text(json.dumps(km, ensure_ascii=False, indent=0), encoding="utf-8")
        if C.get("lignes") and sum(n for _, n in C["lignes"]) != len(km):
            dire("Les coupes ont changé : j'ai refait les lignes de sous-titres.")
            C["lignes"] = []
        etat["coupe_mots"] = cle_coupe
        (dossier / ".etat.json").write_text(json.dumps(etat), encoding="utf-8")
    km = json.loads((dossier / "coupe.mots.json").read_text(encoding="utf-8"))
    if not C.get("lignes"):
        C["lignes"] = lignes_auto(km)
        brut = json.loads((dossier / "montage.json").read_text(encoding="utf-8")); brut["lignes"] = C["lignes"]
        (dossier / "montage.json").write_text(json.dumps(brut, ensure_ascii=False, indent=1), encoding="utf-8")
    if sans_rendu:
        dire(f"Coupe prête ({dur:.1f} s). Lignes de sous-titres dans montage.json : {[l[0] for l in C['lignes']]}")
        return C, 0
    # 2. titre + sous-titres
    sous = calques(C, dossier, km, dur)
    (dossier / "sous-titres.json").write_text(json.dumps(sous, ensure_ascii=False, indent=1), encoding="utf-8")
    (dossier / "style.utilise.json").write_text(json.dumps(C, ensure_ascii=False, indent=1), encoding="utf-8")
    # 3. image + son en une passe
    if fmt == "carre":
        R = C["recadrage"]; Y = C["carre_y"]
        img = (f"[0:v]split[a][b];[a]scale=540:960:force_original_aspect_ratio=increase,crop=540:960,boxblur=14:3,"
               f"eq=brightness={C['fond_sombre']},scale={W}:{H}[fond];"
               f"[b]crop={R['taille']}:{R['taille']}:{R['x']}:{R['y']},scale=1080:1080:flags=lanczos,unsharp=5:5:0.4[sq];"
               f"[fond][sq]overlay=0:{Y},fps=30[v0]")
    elif fmt == "bandes":   # image entière, bandes noires en haut et en bas
        img = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps=30[v0]"
    elif large and C.get("recadrage"):   # vidéo large en plein écran : on suit la personne
        R = C["recadrage"]; cw = int(info["h"] * 9 / 16) // 2 * 2
        cx = int(min(max(0, R["x"] + R["taille"] / 2 - cw / 2), info["w"] - cw))
        de = descente(C, dossier, R, info["h"])
        if de:   # l'image descend sous le titre (ex. carte « question ») ; le haut est rempli par le haut de l'image, étiré et flouté (raccord invisible)
            img = (f"[0:v]crop={cw}:{info['h']}:{cx}:0,scale={W}:{H}:flags=lanczos,setsar=1,split[pa][pb];"
                   f"[pb]crop={W}:16:0:0,scale={W}:{de + 16},boxblur=16:2[pf];[pf][pa]vstack,crop={W}:{H}:0:0,fps=30[v0]")
        else:
            img = f"[0:v]crop={cw}:{info['h']}:{cx}:0,scale={W}:{H}:flags=lanczos,setsar=1,fps=30[v0]"
    else:
        img = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps=30[v0]"
    z = float(C.get("zoom_coupes") or 0)
    rp = float(C.get("rythme_plan_s") or 0)
    bornes = [0.0]
    for a_, b_ in segs:
        bornes.append(bornes[-1] + b_ - a_)
    if rp > 0:   # plans plus courts : un changement de cadre au moins toutes les rp secondes
        plus = []
        for u, v in zip(bornes, bornes[1:]):
            n = int((v - u) // rp)
            plus += [u + (v - u) * q / (n + 1) for q in range(1, n + 1)] if n else []
        bornes = sorted(bornes + plus)
    if z > 1.0 and len(bornes) > 2:   # un plan sur deux zoomé : effet coupe dynamique
        zones = [f"between(t,{bornes[i]:.3f},{bornes[i + 1] - 0.001:.3f})" for i in range(1, len(bornes) - 1, 2)]
        img += (f";[v0]split[za][zb];[zb]scale={int(W * z) // 2 * 2}:{int(H * z) // 2 * 2},crop={W}:{H}[zz];"
                f"[za][zz]overlay=0:0:enable='{'+'.join(zones)}'[v0z]")
        img = img.replace("[v0z]", "[v0b]")
        v0 = "v0b"
    else:
        v0 = "v0"
    fx = []   # effets de l'image (repris d'une inspiration)
    if any(C.get(k) not in (None, 0, 1) for k in ("eq_contraste", "eq_saturation")) or C.get("eq_luminosite"):
        fx.append(f"eq=contrast={C.get('eq_contraste') or 1}:saturation={C.get('eq_saturation') or 1}:brightness={C.get('eq_luminosite') or 0}")
    if C.get("aberration_px"):
        fx.append(f"rgbashift=rh=-{int(C['aberration_px'])}:bh={int(C['aberration_px'])}")
    if C.get("vignette"):
        fx.append(f"vignette=angle={float(C['vignette']):.3f}")
    if fx:
        img += f";[{v0}]{','.join(fx)}[vfx]"; v0 = "vfx"
    if C.get("lueur"):   # voile lumineux doux (halo) sur l'image
        img += (f";[{v0}]format=gbrp,split[la][lb];[lb]gblur=sigma=40,eq=brightness=0.06[lg];"   # en RGB : sinon la lueur vire au magenta
                f"[la][lg]blend=all_mode=screen:all_opacity={float(C['lueur']):.2f}[vlu]"); v0 = "vlu"
    img += f";[1:v]fps=30,format=rgba[o];[{v0}][o]overlay=0:0:eof_action=repeat:format=auto,format=yuv420p[vf]"
    voix = lufs(["-i", coupe])
    gv = round(C["volume_cible"] - voix, 2)
    entrees = ["-i", coupe, "-f", "concat", "-safe", "0", "-i", dossier / "calques" / "etats.txt"]
    son = f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={gv}dB[v]"
    musique = trouver_musique(C) if C.get("avec_musique", True) else None
    if musique:
        md = float(C["musique_debut"])
        traite = (f"aformat=sample_rates=48000:channel_layouts=stereo,bass=g=-6:f=150,"
                  f"volume='if(lt(t,2.5),2,if(lt(t,4.5),2-(t-2.5)/2,1))':eval=frame")
        im_ = lufs(["-stream_loop", "-1", "-ss", f"{md}", "-t", f"{dur:.3f}", "-i", musique], f"[0:a]{traite}[a]")
        gm = round(voix - C["musique_sous_voix"] - im_ + gv, 2)
        entrees += ["-stream_loop", "-1", "-ss", f"{md}", "-i", musique]
        son += (f";[2:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,{traite},volume={gm}dB,"
                f"afade=t=out:st={max(0, dur - 1):.2f}:d=1[m];[v][m]amix=inputs=2:normalize=0:duration=first[x]")
    else:
        son += ";[v]anull[x]"
    son += ";[x]alimiter=limit=0.89:attack=5:release=60:level=false[af]"
    graphe = dossier / "calques" / "graphe.txt"
    graphe.write_text(img + ";" + son, encoding="utf-8")
    final = dossier / "final.mp4"
    dire("Je fais le rendu (1 à 3 minutes)…")
    tr = time.time()
    lancer(["ffmpeg", "-nostdin", "-v", "error", "-y"] + entrees + ["-filter_complex", graphe.read_text(encoding="utf-8").replace(";\n", ";"), "-map", "[vf]", "-map", "[af]",
            "-t", f"{dur:.3f}", "-r", "30", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final], "le rendu")
    rendu_s = time.time() - tr
    vol = lufs(["-i", final])
    if abs(vol - C["volume_cible"]) > 0.5:   # petit réglage du son seul, l'image n'est pas refaite
        tmp = dossier / "final.son.mp4"
        lancer(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", final, "-map", "0:v", "-map", "0:a", "-c:v", "copy",
                "-af", f"volume={C['volume_cible'] - vol:.2f}dB,alimiter=limit=0.89:level=false", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", tmp], "le réglage du son")
        tmp.replace(final)
    etat["musique"] = {"fichier": str(musique.name) if musique else None, "sous_voix_lu": C["musique_sous_voix"] if musique else None}
    (dossier / ".etat.json").write_text(json.dumps(etat), encoding="utf-8")
    # 4. aperçu : 3 images côte à côte
    ts = [min(1.0, dur / 4), dur / 2, max(0, dur - 1.5)]
    ap = []
    for t in ts:
        ap += ["-ss", f"{t:.2f}", "-i", final]
    lancer(["ffmpeg", "-nostdin", "-v", "error", "-y"] + ap + ["-filter_complex",
            "[0:v]scale=360:640[a];[1:v]scale=360:640[b];[2:v]scale=360:640[c];[a][b][c]hstack=inputs=3",
            "-frames:v", "1", "-q:v", "3", dossier / "apercu.jpg"], "l'aperçu")
    # 5. côte à côte avec la vidéo d'inspiration (si le style vient d'une inspiration)
    mes = chemin(C["style"]).parent / "mesures.json" if C.get("style") else None
    if mes and mes.exists():
        iv = Path(json.loads(mes.read_text(encoding="utf-8")).get("video", ""))
        if iv.exists():
            di = sonde(str(iv))["duree"]
            lancer(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{di * 0.4:.2f}", "-i", iv, "-ss", f"{dur * 0.4:.2f}", "-i", final,
                    "-filter_complex", "[0:v]scale=540:960:force_original_aspect_ratio=decrease,pad=540:960:(ow-iw)/2:(oh-ih)/2,setsar=1[a];"
                    "[1:v]scale=540:960,setsar=1[b];[a][b]hstack=inputs=2", "-frames:v", "1", "-q:v", "3", dossier / "cote-a-cote.jpg"],
                   "l'image côte à côte")
            dire(f"Côte à côte (inspiration à gauche, ton clip à droite) : {dossier / 'cote-a-cote.jpg'}")
    dire(f"Clip prêt : {final}  ({dur:.1f} s, rendu en {rendu_s:.0f} s, total {time.time() - t0:.0f} s)")
    return C, rendu_s


def chemin(p):
    p = Path(p)
    return p if p.is_absolute() else ICI / p


def charger(dossier):
    """Réglages d'un clip : style maison, puis le style.json d'inspiration, puis montage.json (le plus fort)."""
    M = json.loads((dossier / "montage.json").read_text(encoding="utf-8"))
    C = dict(STYLE)
    if M.get("style"):
        sp = chemin(M["style"])
        if not sp.exists():
            erreur(f"je ne trouve pas le style {M['style']}.")
        try:
            S = json.loads(sp.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            erreur(f"le fichier {M['style']} est mal écrit (ligne {e.lineno}) : corrige-le.")
        C.update({k: v for k, v in S.items() if not k.startswith("_")})
    C.update(M)
    return C


def sauver_montage(dossier, C):
    (dossier / "montage.json").write_text(json.dumps(C, ensure_ascii=False, indent=1), encoding="utf-8")


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()[:40] or "clip"


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--_visages":   # appel interne (recadrage)
        v, d, f, w = sys.argv[2:6]
        print(json.dumps(visages(v, float(d), float(f), int(w)))); return
    p = argparse.ArgumentParser(description="Le Monteur : une vidéo -> un reel 9:16 prêt à poster.")
    p.add_argument("video", nargs="?")
    p.add_argument("--debut", type=float); p.add_argument("--fin", type=float)
    p.add_argument("--titre"); p.add_argument("--musique"); p.add_argument("--nom")
    p.add_argument("--clip", help="dossier d'un clip déjà préparé (refait le rendu depuis son montage.json)")
    p.add_argument("--preparer", action="store_true", help="transcrit, coupe et écrit montage.json, sans rendu final")
    p.add_argument("--format", choices=["carre", "plein", "bandes"], help="force la mise en page (sinon : celle du style)")
    p.add_argument("--style", help="style.json d'une vidéo d'inspiration (sinon : le style maison)")
    p.add_argument("--modele", default="small", help="modèle Whisper : small (défaut), medium, large-v3")
    p.add_argument("--langue", help="langue parlée (fr, en…) ; vide = devinée")
    p.add_argument("--sans-verif", action="store_true")
    a = p.parse_args()
    verifier_ffmpeg()
    if a.clip:
        dossier = Path(a.clip) if Path(a.clip).is_absolute() else Path.cwd() / a.clip
        if not (dossier / "montage.json").exists():
            erreur(f"pas de montage.json dans {a.clip}.")
        if a.style or a.format:   # changer le style ou la mise en page d'un clip déjà préparé
            M = json.loads((dossier / "montage.json").read_text(encoding="utf-8"))
            if a.style:
                st = Path(a.style).resolve() if Path(a.style).exists() else chemin(a.style)
                if not st.exists():
                    erreur(f"je ne trouve pas le style {a.style}.")
                try:
                    M["style"] = str(st.relative_to(ICI)).replace("\\", "/")
                except ValueError:
                    M["style"] = str(st)
            if a.format:
                M["format"] = a.format
            (dossier / "montage.json").write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        if not a.video:
            erreur("donne-moi une vidéo : python monter.py ma-video.mp4")
        video = Path(a.video).resolve()
        if not video.exists():
            erreur(f"je ne trouve pas la vidéo {a.video}.")
        info = sonde(str(video))
        debut = max(0.0, a.debut or 0.0); fin = min(info["duree"], a.fin) if a.fin else info["duree"]
        if fin - debut < 3:
            erreur("le passage fait moins de 3 secondes : vérifie --debut et --fin.")
        if fin - debut > 180:
            dire("Attention : plus de 3 minutes. Pour une vidéo longue, utilise d'abord trouver-moments.py.")
        dossier = ICI / "clips" / slug(a.nom or f"{video.stem}-{int(debut)}")
        dossier.mkdir(parents=True, exist_ok=True)
        T = transcrire(str(video), debut if a.debut else None, fin if a.fin else None, a.modele, a.langue)
        if not T["mots"]:
            erreur("je n'entends aucune voix dans ce passage.")
        (dossier / "mots.json").write_text(json.dumps(T, ensure_ascii=False, indent=0), encoding="utf-8")
        retires, notes = nettoyer(T["mots"])
        try:
            vid = str(video.relative_to(ICI)).replace("\\", "/")
        except ValueError:
            vid = str(video)
        C = {"video": vid, "debut": debut, "fin": fin, "langue": T.get("langue"), "modele": a.modele, "titre": a.titre or ""}
        if a.style:
            st = chemin(a.style) if not Path(a.style).exists() else Path(a.style).resolve()
            if not st.exists():
                erreur(f"je ne trouve pas le style {a.style}.")
            try:
                C["style"] = str(st.relative_to(ICI)).replace("\\", "/")
            except ValueError:
                C["style"] = str(st)
        if a.format:
            C["format"] = a.format
        if info["w"] > info["h"]:
            C["recadrage"] = recadrage_auto(str(video), info, debut, fin)
        musique = a.musique
        if not musique:
            dispo = sorted(x for x in (ICI / "musique").glob("*") if x.suffix.lower() in (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"))
            musique = str(dispo[0]) if dispo else None
        if musique:
            mp = Path(musique).resolve()
            try:
                musique = str(mp.relative_to(ICI)).replace("\\", "/")
            except ValueError:
                musique = str(mp)
        C["musique"] = musique
        C["mots_retires"] = retires; C["reprises"] = notes
        C["lignes"] = []
        sauver_montage(dossier, C)
        texte = " ".join(m["mot"] for i, m in enumerate(T["mots"]) if i not in set(retires))
        (dossier / "texte.txt").write_text(texte, encoding="utf-8")
        dire(f"Préparé : {dossier / 'montage.json'}")
        dire(f"Ce qui est dit : {texte[:400]}{'…' if len(texte) > 400 else ''}")
        for n in notes:
            dire(f"- {n}")
        if not a.titre:
            dire("Pas de titre : ajoute-le dans montage.json (« titre »), ou relance avec --titre.")
        if not musique:
            dire("Pas de musique : mets un fichier dans musique/ ou relance avec --musique.")
    C, _ = rendre(dossier, sans_rendu=a.preparer)
    if a.preparer:
        return
    if not a.sans_verif:
        import verifier
        ok = verifier.verifier(dossier)
        sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
