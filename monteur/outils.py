"""Outils communs du Monteur (Creator Skills, édition ChatGPT) : ffmpeg, transcription Whisper locale, son.
Marche sur Mac et Windows. Rien de payant : faster-whisper tourne sur ton ordi.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
CACHE = ICI / ".cache"
W, H = 1080, 1920

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def erreur(msg):
    print(f"Erreur : {msg}")
    sys.exit(1)


def dire(msg):
    print(msg, flush=True)


def verifier_ffmpeg():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        erreur("ffmpeg n'est pas installé : ouvre LISEZMOI.md, partie 1.")


def lancer(cmd, quoi="ffmpeg", cwd=None):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
    if r.returncode != 0:
        fin = [l for l in (r.stderr or "").strip().splitlines() if l.strip()][-1:] or ["(aucun message)"]
        erreur(f"{quoi} a échoué : {fin[0][:300]}")
    return r


def sonde(chemin):
    """Largeur, hauteur (à l'écran, rotation comprise), images/s, durée."""
    r = lancer(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", chemin], "ffprobe")
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s.get("codec_type") == "video"), None)
    if not v:
        erreur(f"{Path(chemin).name} n'a pas d'image : donne-moi une vidéo.")
    a = any(s.get("codec_type") == "audio" for s in d["streams"])
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    try:
        rot = int(v.get("tags", {}).get("rotate", 0))
    except ValueError:
        pass
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    if abs(rot) % 180 == 90:
        w, h = h, w
    n, _, dd = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").partition("/")
    fps = float(n) / float(dd or 1) if float(dd or 1) else 30.0
    return {"w": w, "h": h, "fps": fps or 30.0, "duree": float(d["format"].get("duration") or 0), "son": a}


def empreinte(chemin):
    p = Path(chemin); st = p.stat()
    return hashlib.sha1(f"{p.name}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8")).hexdigest()[:12]


def _modele(nom):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        erreur("il manque faster-whisper : lance « pip install -r requirements.txt ».")
    return WhisperModel(nom, device="cpu", compute_type="int8")


def transcrire(video, debut=None, fin=None, modele="small", langue=None, silencieux=False):
    """Mots horodatés [{mot, debut, fin}] en secondes de la vidéo d'origine. Résultat gardé dans .cache/."""
    CACHE.mkdir(exist_ok=True)
    cle = f"{empreinte(video)}_{modele}"
    entier = CACHE / f"{cle}_entier.json"
    if entier.exists():   # vidéo déjà transcrite en entier (trouver-moments.py) : on découpe dedans
        d = json.loads(entier.read_text(encoding="utf-8"))
        a, b = debut or 0, fin if fin is not None else 1e9
        d["mots"] = [m for m in d["mots"] if m["debut"] >= a - 0.05 and m["fin"] <= b + 0.05]
        return d
    nom = CACHE / (f"{cle}_entier.json" if debut is None and fin is None else f"{cle}_{debut or 0:.2f}_{fin or 0:.2f}.json")
    if nom.exists():
        return json.loads(nom.read_text(encoding="utf-8"))
    if not silencieux:
        dire("Je transcris la voix sur ton ordi (gratuit). La 1re fois, je télécharge le modèle Whisper : quelques minutes.")
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "voix.wav"
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
        if debut:
            cmd += ["-ss", f"{debut:.3f}"]
        if fin is not None:
            cmd += ["-t", f"{fin - (debut or 0):.3f}"]
        lancer(cmd + ["-i", video, "-vn", "-ac", "1", "-ar", "16000", wav], "l'extraction du son")
        segs, info = _modele(modele).transcribe(str(wav), word_timestamps=True, language=langue, beam_size=5,
                                                condition_on_previous_text=False)
        mots, phrases, dec = [], [], debut or 0
        for s in segs:
            phrases.append({"debut": round(s.start + dec, 3), "fin": round(s.end + dec, 3), "texte": s.text.strip()})
            for w in s.words or []:
                t = w.word.strip()
                if t:
                    mots.append({"mot": t, "debut": round(w.start + dec, 3), "fin": round(w.end + dec, 3)})
    d = {"langue": info.language, "mots": mots, "phrases": phrases}
    nom.write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding="utf-8")
    return d


def lufs(entrees, filtre=None):
    """Volume perçu (LUFS) : entrees = arguments ffmpeg d'entrée ; filtre = graphe qui sort [a]."""
    sortie = ["-filter_complex", filtre + ";[a]ebur128=framelog=quiet[b]", "-map", "[b]"] if filtre else ["-map", "0:a:0", "-af", "ebur128=framelog=quiet"]
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats"] + [str(e) for e in entrees] + sortie + ["-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
    if not m or m[-1] == "-inf":
        return -70.0
    return float(m[-1])


def energie(video, debut=0.0, duree=None, pas=0.02):
    """Volume de la voix toutes les 20 ms (en dB), pour trouver les vrais blancs."""
    import numpy as np
    cmd = ["ffmpeg", "-nostdin", "-v", "error"]
    if debut:
        cmd += ["-ss", f"{debut:.3f}"]
    if duree:
        cmd += ["-t", f"{duree:.3f}"]
    cmd += ["-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    x = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    n = int(16000 * pas)
    if len(x) < n:
        return np.zeros(0)
    x = x[: len(x) // n * n].reshape(-1, n)
    return 20 * np.log10(np.sqrt((x ** 2).mean(axis=1)) + 1e-7)


def calme(db, ecart=18.0):
    """Vrai/faux toutes les 20 ms : le son est-il calme (18 dB sous la voix normale) ?"""
    import numpy as np
    parle = db[db > np.percentile(db, 30)]
    return db < (np.median(parle) if len(parle) else db.max()) - ecart


def blancs(db, pas=0.02, mini=0.45, ecart=18.0):
    """Passages calmes plus longs que `mini` secondes : [(debut, fin)] relatifs au début du son."""
    if len(db) == 0:
        return []
    calme_ = calme(db, ecart)
    out, i = [], 0
    while i < len(calme_):
        if calme_[i]:
            j = i
            while j < len(calme_) and calme_[j]:
                j += 1
            if (j - i) * pas >= mini:
                out.append((i * pas, j * pas))
            i = j
        else:
            i += 1
    return out
