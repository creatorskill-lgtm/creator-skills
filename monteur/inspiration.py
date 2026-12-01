#!/usr/bin/env python3
"""Le Monteur, vidéo d'inspiration : récupère une vidéo dont la personne aime le style, mesure ce qui se mesure
et prépare des images pour que Codex REGARDE le style et écrive style.json.

  python inspiration.py https://www.tiktok.com/@compte/video/123     (lien TikTok, Instagram, YouTube…)
  python inspiration.py ma-video-modele.mp4 --nom gaspard           (ou un fichier)

Sortie dans inspirations/<nom>/ :
  video.mp4        la vidéo d'inspiration
  planche.jpg      12 images réparties sur toute la vidéo
  sequence.jpg     8 images à la suite (0,15 s d'écart) : montre si les sous-titres arrivent mot par mot
  zoom-haut.jpg, zoom-milieu.jpg, zoom-bas.jpg   gros plans sur le haut, le milieu et le bas de l'écran (lire les textes)
  mesures.json / mesures.md   format, bandes noires, fond flou, coupes, zooms, musique, débit de parole
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

from outils import ICI, dire, erreur, energie, lancer, sonde, transcrire, verifier_ffmpeg


def slug(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()[:40] or "inspiration"


def telecharger(lien, dossier):
    sortie = dossier / "video.mp4"
    if sortie.exists():
        return sortie
    dire("Je télécharge la vidéo d'inspiration…")
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "--no-warnings", "--no-playlist",
                        "-f", "bv*[height<=1920][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b", "--merge-output-format", "mp4",
                        "-o", str(dossier / "video.%(ext)s"), lien], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not sortie.exists():
        msg = (r.stderr or "").lower()
        if "no module named yt_dlp" in msg:
            erreur("il manque yt-dlp : lance « pip install -r requirements.txt ».")
        if "login" in msg or "cookies" in msg or "private" in msg or "instagram" in lien:
            erreur("ce site bloque le téléchargement : enregistre la vidéo sur ton ordi et donne-moi le fichier.")
        erreur("je n'arrive pas à télécharger ce lien : vérifie qu'il est public, ou donne-moi le fichier.")
    return sortie


def images(video, dur, dossier):
    t = [0.4 + (dur - 0.8) * (q + 0.5) / 12 for q in range(12)]
    entrees = sum([["-ss", f"{x:.2f}", "-i", str(video)] for x in t], [])
    pieces = "".join(f"[{q}:v]scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2,setsar=1[p{q}];" for q in range(12))
    lancer(["ffmpeg", "-nostdin", "-v", "error", "-y"] + entrees + ["-filter_complex",
            pieces + "".join(f"[p{q}]" for q in range(12)) + "xstack=inputs=12:layout=" +
            "|".join(f"{(q % 6) * 270}_{(q // 6) * 480}" for q in range(12)), "-frames:v", "1", "-q:v", "3", dossier / "planche.jpg"], "la planche")
    m = dur / 2
    entrees = sum([["-ss", f"{m + 0.15 * q:.2f}", "-i", str(video)] for q in range(8)], [])
    pieces = "".join(f"[{q}:v]scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2,setsar=1[p{q}];" for q in range(8))
    lancer(["ffmpeg", "-nostdin", "-v", "error", "-y"] + entrees + ["-filter_complex",
            pieces + "".join(f"[p{q}]" for q in range(8)) + "xstack=inputs=8:layout=" +
            "|".join(f"{(q % 4) * 270}_{(q // 4) * 480}" for q in range(8)), "-frames:v", "1", "-q:v", "3", dossier / "sequence.jpg"], "la séquence")
    for nom, (y0, y1) in {"haut": (0.0, 0.36), "milieu": (0.32, 0.68), "bas": (0.62, 1.0)}.items():
        entrees = sum([["-ss", f"{x:.2f}", "-i", str(video)] for x in (dur * 0.25, dur * 0.5, dur * 0.75)], [])
        crop = f"crop=iw:ih*{y1 - y0:.2f}:0:ih*{y0:.2f},scale=1080:-2,setsar=1"
        lancer(["ffmpeg", "-nostdin", "-v", "error", "-y"] + entrees + ["-filter_complex",
                f"[0:v]{crop}[a];[1:v]{crop}[b];[2:v]{crop}[c];[a][b][c]vstack=inputs=3", "-frames:v", "1", "-q:v", "3",
                dossier / f"zoom-{nom}.jpg"], "les gros plans")
        regle(dossier / f"zoom-{nom}.jpg", y0)


def regle(chemin_img, y0):
    """Règle graduée sur un gros plan : position y à l'écran (1080x1920) tous les 10 px, chiffre tous les 100 px."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(chemin_img).convert("RGB"); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(str(ICI / "polices" / "Inter.ttf"), 22)
    bande = round(im.height / 3)
    for k in range(3):
        for y in range(0, bande, 10):
            yy = k * bande + y; ecran = int(y0 * 1920 + y)
            if ecran % 10:
                continue
            long_ = 34 if ecran % 100 == 0 else 18 if ecran % 50 == 0 else 8
            for x0_ in (0, im.width - long_):
                d.line((x0_, yy, x0_ + long_, yy), fill=(255, 0, 80), width=2)
            if ecran % 100 == 0:
                d.text((40, yy), f"y={ecran}", font=f, fill=(255, 0, 80), anchor="lm", stroke_width=2, stroke_fill=(255, 255, 255))
        d.line((0, k * bande, im.width, k * bande), fill=(255, 0, 80), width=3)
    im.save(chemin_img, quality=90)


def coupes(video):
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video), "-vf", "scale=320:-2,select='gt(scene,0.3)',showinfo",
                        "-an", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def bandes(video, info):
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-ss", str(min(1, info["duree"] / 3)), "-t", "6", "-i", str(video),
                        "-vf", "cropdetect=24:2:0", "-an", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    c = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
    if not c:
        return None
    w, h, x, y = map(int, c[-1])
    return {"haut_utile": h, "haut_total": info["h"], "y": y} if h < info["h"] * 0.9 else None


def tailles_visages(video, temps, w):
    """Taille du visage juste avant et juste après chaque coupe (lancé à part, comme dans monter.py)."""
    import cv2, numpy as np
    det = cv2.FaceDetectorYN.create(str(ICI / "modeles" / "visage-yunet.onnx"), "", (320, 320), 0.7, 0.3, 50)
    out = []
    for t in temps:
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0, t):.2f}", "-i", str(video), "-frames:v", "1",
                              "-vf", "scale=480:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR) if raw else None
        if img is None:
            out.append(None); continue
        det.setInputSize((img.shape[1], img.shape[0]))
        _, f = det.detect(img)
        out.append(float(max(f[:, 3])) if f is not None and len(f) else None)
    return out


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--_tailles":   # appel interne
        print(json.dumps(tailles_visages(sys.argv[2], json.loads(sys.argv[3]), 0))); return
    p = argparse.ArgumentParser(description="Prépare une vidéo d'inspiration pour reprendre son style.")
    p.add_argument("source", help="lien (TikTok, Instagram, YouTube…) ou fichier vidéo")
    p.add_argument("--nom")
    a = p.parse_args()
    verifier_ffmpeg()
    est_lien = re.match(r"https?://", a.source)
    if not est_lien and not Path(a.source).exists():
        erreur(f"je ne trouve pas {a.source} : donne un lien public ou un fichier vidéo.")
    nom = slug(a.nom or (re.sub(r"[?#].*", "", a.source).rstrip("/").split("/")[-1] if est_lien else Path(a.source).stem))
    dossier = ICI / "inspirations" / nom
    dossier.mkdir(parents=True, exist_ok=True)
    if est_lien:
        video = telecharger(a.source, dossier)
    else:
        video = Path(a.source).resolve()
    info = sonde(str(video))
    dur = info["duree"]
    if dur < 2:
        erreur("la vidéo d'inspiration est trop courte (moins de 2 secondes).")
    dire("Je prépare les images et je mesure le style…")
    images(video, dur, dossier)
    cps = coupes(video)
    plans = [b - a_ for a_, b in zip([0.0] + cps, cps + [dur])]
    bn = bandes(video, info)
    # zooms : le visage grossit-il juste après une coupe ? (comparaison des 8 premières coupes)
    zooms = 0
    if cps:
        try:
            tt = sum([[c - 0.12, c + 0.12] for c in cps[:8]], [])
            r = subprocess.run([sys.executable, str(ICI / "inspiration.py"), "--_tailles", str(video), json.dumps(tt)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=dict(__import__("os").environ, OPENCV_LOG_LEVEL="ERROR"))
            ts = json.loads(r.stdout.strip().splitlines()[-1])
            for i in range(0, len(ts), 2):
                if ts[i] and ts[i + 1] and max(ts[i], ts[i + 1]) / min(ts[i], ts[i + 1]) > 1.08:
                    zooms += 1
        except Exception:
            zooms = None
    # musique : le fond sonore entre les phrases est-il silencieux ou pas ?
    musique, debit = None, None
    if info["son"]:
        T = transcrire(str(video), modele="small", silencieux=True)
        mots = T["mots"]
        db = energie(video)
        if len(db) and mots:
            import numpy as np
            parole = [db[int(m["debut"] / 0.02):int(m["fin"] / 0.02)] for m in mots]
            parole = np.concatenate([x for x in parole if len(x)]) if parole else db
            trous = [db[int((mots[i]["fin"] + 0.05) / 0.02):int((mots[i + 1]["debut"] - 0.05) / 0.02)]
                     for i in range(len(mots) - 1) if mots[i + 1]["debut"] - mots[i]["fin"] > 0.3]
            trous = np.concatenate([x for x in trous if len(x)]) if any(len(x) for x in trous) else np.array([])
            if len(trous):
                ecart = float(np.median(parole) - np.median(trous))
                musique = {"ecart_voix_silences_db": round(ecart, 1), "probable": ecart < 12, "pas_sur": 12 <= ecart < 22}
            debit = round(len(mots) / max(1, mots[-1]["fin"] - mots[0]["debut"]), 2)
        elif not mots:
            musique = {"probable": True, "note": "pas de voix entendue"}
    M = {"source": a.source, "video": str(video), "largeur": info["w"], "hauteur": info["h"], "duree_s": round(dur, 1),
         "orientation": "verticale" if info["h"] > info["w"] else "horizontale",
         "bandes_noires": bn, "nb_coupes": len(cps), "duree_moyenne_plan_s": round(sum(plans) / len(plans), 2),
         "coupes_s": cps[:40], "zooms_aux_coupes": zooms, "musique": musique, "mots_par_seconde": debit}
    (dossier / "mesures.json").write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Inspiration : {nom}", "",
          f"- Format : {info['w']}x{info['h']} ({M['orientation']}), {M['duree_s']} s",
          f"- Bandes noires : {'oui' if bn else 'non'}",
          f"- Coupes : {len(cps)} (un plan dure {M['duree_moyenne_plan_s']} s en moyenne)",
          f"- Zooms juste après une coupe : {zooms if zooms is not None else 'inconnu'} sur {min(8, len(cps))} coupes regardées",
          f"- Musique : {'probable' if musique and musique.get('probable') else 'pas sûr (bruit de fond ou musique très basse : écoute la vidéo)' if musique is None or musique.get('pas_sur') else 'non'}"
          + (f" (écart voix / silences : {musique['ecart_voix_silences_db']} dB)" if musique and 'ecart_voix_silences_db' in musique else ""),
          f"- Débit : {debit} mots par seconde" if debit else "- Débit : inconnu",
          "", "À regarder : planche.jpg, sequence.jpg, zoom-haut.jpg, zoom-milieu.jpg, zoom-bas.jpg",
          "Échelle : les gros plans zoom-*.jpg sont déjà à la taille de ton clip (1080 de large, 1920 de haut).",
          "Leur règle rose donne la position y à l'écran (trait tous les 10 px, chiffre tous les 100 px) :",
          "mesure dessus la hauteur des lettres, des boîtes et des cartes, et écris ces pixels tels quels dans style.json.",
          "Sur planche.jpg et sequence.jpg, une image fait 270x480 : multiplie par 4."]
    (dossier / "mesures.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    dire("\n".join(md))
    dire(f"Dossier : {dossier}")


if __name__ == "__main__":
    main()
