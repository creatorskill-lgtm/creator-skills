#!/usr/bin/env python3
"""Outils partagés du Scripteur (Creator Skills, édition ChatGPT).
Récupère une vidéo (fichier de ton ordi ou lien Instagram / TikTok / YouTube) et la transcrit
avec Whisper sur ton ordi (faster-whisper, gratuit, rien n'est envoyé en ligne).
Marche sur Mac et Windows. Tu n'as pas besoin de lancer ce fichier : voix.py et transcrire.py s'en servent.
"""
import re, shutil, sys, tempfile, unicodedata, warnings
warnings.filterwarnings("ignore")   # cache les avertissements techniques (ex. urllib3 sur Mac)
from pathlib import Path

ICI = Path(__file__).resolve().parent
VIDEOS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mp3", ".m4a", ".wav", ".aac", ".ogg", ".flac", ".opus"}
MODELE = "small"


class Probleme(Exception):
    """Une erreur expliquée en une phrase simple."""


def console_utf8():
    for flux in (sys.stdout, sys.stderr):
        try: flux.reconfigure(encoding="utf-8")   # console Windows : accents sans plantage
        except Exception: pass


def est_lien(texte):
    return bool(re.match(r"https?://", str(texte).strip(), re.I))


def nom_propre(texte, maxi=40):
    t = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode()
    t = re.sub(r"[^\w-]+", "-", t).strip("-").lower()
    return (t[:maxi].strip("-")) or "video"


def telecharger(lien, dossier):
    """Télécharge le son d'une vidéo en ligne avec yt-dlp. Renvoie le chemin du fichier."""
    try:
        import yt_dlp
    except ImportError:
        raise Probleme("il manque yt-dlp : lance « python -m pip install -r requirements.txt » (voir LISEZMOI.md)")
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": "bestaudio/best",
            "outtmpl": str(Path(dossier) / "video.%(ext)s"), "socket_timeout": 30, "logger": _Muet()}
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            infos = y.extract_info(lien, download=True)
    except Exception as e:
        m = str(e).lower()
        if any(k in m for k in ("getaddrinfo", "name resolution", "network is unreachable", "timed out", "connection", "nodename", "proxy", "urlopen error")):
            raise Probleme("pas d'internet : vérifie ta connexion et réessaie")
        if any(k in m for k in ("private", "login", "log in", "sign in", "cookies", "unavailable", "not available", "403", "401", "rate")):
            raise Probleme("cette vidéo est privée ou bloquée : télécharge-la sur ton ordi et donne-moi le fichier")
        if any(k in m for k in ("needs to be reloaded", "sign in to confirm", "nsig", "n challenge", "requested format is not available", "http error 403")):
            raise Probleme("YouTube a changé et yt-dlp est trop vieux : lance « python -m pip install -U yt-dlp » puis réessaie")
        if "unsupported url" in m:
            raise Probleme("ce lien n'est pas une vidéo que je sais lire : colle le lien direct de la vidéo")
        raise Probleme("impossible de récupérer cette vidéo : vérifie le lien, ou télécharge-la et donne-moi le fichier")
    fichiers = [f for f in Path(dossier).iterdir() if f.is_file()]
    if not fichiers:
        raise Probleme("la vidéo n'a pas pu être téléchargée : télécharge-la sur ton ordi et donne-moi le fichier")
    return fichiers[0], (infos or {}).get("title") or ""


class _Muet:
    """Cache les messages techniques de yt-dlp : on affiche nous-mêmes une phrase simple."""
    def debug(self, m): pass
    def info(self, m): pass
    def warning(self, m): pass
    def error(self, m): pass


_modele = None


def _decoder_ffmpeg(chemin):
    """Lit le son avec ffmpeg (16 kHz, mono). None si impossible."""
    ff = shutil.which("ffmpeg")
    if not ff: return None
    import subprocess
    try:
        import numpy as np
        r = subprocess.run([ff, "-nostdin", "-v", "error", "-i", str(chemin), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                           capture_output=True, timeout=600)
        if r.returncode != 0 or not r.stdout: return None
        return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0
    except Exception:
        return None


def transcrire_fichier(chemin, langue=None, minutes=None):
    """Transcrit un fichier audio ou vidéo. Renvoie (texte en phrases, langue trouvée)."""
    global _modele
    chemin = Path(chemin)
    if not chemin.exists():
        raise Probleme(f"je ne trouve pas ce fichier : {chemin}")
    try:
        from faster_whisper import WhisperModel, decode_audio
    except ImportError:
        raise Probleme("il manque faster-whisper : lance « python -m pip install -r requirements.txt » (voir LISEZMOI.md)")
    try:
        son = decode_audio(str(chemin), sampling_rate=16000)
    except Exception:
        son = _decoder_ffmpeg(chemin)   # 30/11 : certaines versions de PyAV cassent decode_audio, ffmpeg prend le relais
    if son is None:
        if not shutil.which("ffmpeg"):
            raise Probleme("je n'arrive pas à lire ce fichier et ffmpeg manque : relance l'installation du kit (INSTALLER.md, étape 3)")
        raise Probleme(f"je n'arrive pas à lire ce fichier (vidéo abîmée ou sans son) : {chemin.name}")
    if minutes:
        son = son[: int(minutes * 60 * 16000)]
    if len(son) < 16000:
        raise Probleme(f"ce fichier n'a presque pas de son : {chemin.name}")
    if _modele is None:
        print("Je prépare Whisper (la 1re fois, il télécharge 500 Mo : quelques minutes)…", flush=True)
        try:
            _modele = WhisperModel(MODELE, device="cpu", compute_type="int8")
        except Exception as e:
            m = str(e).lower()
            if any(k in m for k in ("connection", "resolve", "network", "offline", "timed out")):
                raise Probleme("pas d'internet pour télécharger Whisper la 1re fois : vérifie ta connexion et réessaie")
            raise Probleme(f"Whisper ne démarre pas : {str(e)[:150]}")
    morceaux, infos = _modele.transcribe(son, language=langue, vad_filter=True, beam_size=5)
    texte = " ".join(s.text.strip() for s in morceaux).strip()
    if not texte:
        raise Probleme(f"aucune parole trouvée dans {chemin.name}")
    return en_phrases(texte), infos.language


def en_phrases(texte):
    """Une phrase par ligne, pour que ce soit facile à lire."""
    texte = re.sub(r"\s+", " ", texte).strip()
    phrases = re.split(r"(?<=[.!?…])\s+", texte)
    return "\n".join(p.strip() for p in phrases if p.strip())


def recuperer_et_transcrire(source, langue=None, minutes=None):
    """source = fichier ou lien. Renvoie (nom court, texte, langue)."""
    if est_lien(source):
        with tempfile.TemporaryDirectory(prefix="scripteur-") as tmp:
            fichier, titre = telecharger(source, tmp)
            texte, lg = transcrire_fichier(fichier, langue, minutes)
        bout = source.split("?")[0].rstrip("/").split("/")[-1]
        return nom_propre(titre or bout), texte, lg
    chemin = Path(source).expanduser()
    texte, lg = transcrire_fichier(chemin, langue, minutes)
    return nom_propre(chemin.stem), texte, lg


MOTS_MIN, MOTS_MAX = 70, 220   # 15/12 : la longueur suit le viral modèle (plus de 150-200 pour tous)


def fourchette(mots):
    """Longueur à viser : celle du viral modèle (le 1er de la ligne « Viraux : »), de 0,8 à 1,3 fois,
    bornée entre 70 et 220 mots. Renvoie (bas, haut, longueur du viral modèle)."""
    m = mots[0] if mots else 150
    bas = min(170, max(MOTS_MIN, int(round(0.8 * m / 10) * 10)))
    haut = min(MOTS_MAX, max(bas + 40, int(round(1.3 * m / 10) * 10)))
    return bas, haut, m


def viral_semaine(code, ici):
    """« semaine.json#S08 » dans la ligne « Viraux : » : écrit (une fois) viraux/semaine-S08.txt depuis
    bibliotheque-viraux/semaine.json, pour que le contrôle et le juge le lisent comme un viral."""
    import json
    f = ici / "viraux" / f"semaine-{code}.txt"
    if f.exists(): return f
    try:
        d = json.loads((ici / "bibliotheque-viraux" / "semaine.json").read_text(encoding="utf-8"))
    except Exception:
        return f
    v = next((x for x in d.get("viraux", []) if x.get("n") == code), None)
    if not v: return f
    f.parent.mkdir(exist_ok=True)
    lignes = [f"Viral {code} de la semaine · {v.get('compte', '?')} · {v.get('lien', '')}",
              f"Mots : {v.get('mots', '')} · Vues : {v.get('vues', '')} · x{v.get('x', '')} · Format : {v.get('format', '')} · Type : {v.get('type', '')}",
              "", f"Accroche : « {v.get('accroche', '')} »", "Structure :"]
    lignes += [f"- {t}" for t in v.get("structure", [])]
    for k in ("bon_pour", "reprendre"):
        if v.get(k): lignes.append(f"{k.replace('_', ' ').capitalize()} : {v[k] if isinstance(v[k], str) else ' · '.join(v[k])}")
    f.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return f
