"""Installe Creator Skills dans ce dossier, sans mot de passe et sans rien toucher ailleurs sur l'ordinateur.

Codex le lance tout seul (voir INSTALLER.md). Tu peux aussi le lancer : python3 installer.py (Windows : py installer.py)
- crée un Python privé au kit dans `.venv` (avec uv s'il est là, sinon avec le Python qui lance ce fichier) ;
- installe les outils des 5 agents dedans (requirements.txt) ;
- ajoute ffmpeg et ffprobe (le moteur vidéo) dans `.venv` s'ils ne sont pas déjà sur l'ordinateur ;
- vérifie que tout marche.
Relancer ce fichier ne casse rien : il complète ce qui manque.
"""
import os, platform, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

ICI = Path(__file__).resolve().parent
VENV = ICI / ".venv"
WIN = os.name == "nt"
BIN = VENV / ("Scripts" if WIN else "bin")
PY = BIN / ("python.exe" if WIN else "python")
EXE = ".exe" if WIN else ""


def dire(t): print(t, flush=True)


def lancer(cmd, **kw):
    dire("  > " + " ".join(str(c) for c in cmd))
    r = subprocess.run([str(c) for c in cmd], cwd=ICI, **kw)
    if r.returncode: raise SystemExit(f"ÉCHEC de l'étape ci-dessus (code {r.returncode}). Corrige puis relance : python installer.py")
    return r


def python_ok(py):
    try: return subprocess.run([str(py), "-c", "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)"]).returncode == 0
    except OSError: return False


def creer_venv():
    if PY.exists() and python_ok(PY):
        dire("1. Python du kit : déjà là."); return
    uv = shutil.which("uv") or next((str(p) for p in [Path.home() / ".local" / "bin" / ("uv" + EXE), Path.home() / ".cargo" / "bin" / ("uv" + EXE)] if p.exists()), None)
    if VENV.exists(): shutil.rmtree(VENV)
    if uv:
        dire("1. Python du kit : création avec uv (Python 3.12).")
        lancer([uv, "venv", "--python", "3.12", "--seed", VENV])
    elif python_ok(sys.executable):
        dire(f"1. Python du kit : création avec {sys.executable}.")
        lancer([sys.executable, "-m", "venv", VENV])
    else:
        raise SystemExit("Il faut uv (ou Python 3.10 à 3.13) pour continuer. Installe uv (voir INSTALLER.md, étape 2), puis relance.")


def installer_paquets():
    dire("2. Outils des agents (transcription, vidéo, images, téléchargement)…")
    uv = shutil.which("uv") or next((str(p) for p in [Path.home() / ".local" / "bin" / ("uv" + EXE)] if p.exists()), None)
    if uv: lancer([uv, "pip", "install", "--python", PY, "-q", "-r", ICI / "requirements.txt"])
    else: lancer([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", ICI / "requirements.txt"])


def installer_ffmpeg():
    deja = all(shutil.which(x) for x in ("ffmpeg", "ffprobe")) and not os.environ.get("CREATOR_SKILLS_FFMPEG_EMBARQUE")
    if deja or all((BIN / (x + EXE)).exists() for x in ("ffmpeg", "ffprobe")):
        dire("3. ffmpeg : déjà là."); return
    dire("3. ffmpeg (le moteur vidéo) : téléchargement dans le kit…")
    lancer([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "static-ffmpeg"]) if (BIN / ("pip" + EXE)).exists() else \
        lancer([shutil.which("uv") or "uv", "pip", "install", "--python", PY, "-q", "static-ffmpeg"])
    r = subprocess.run([str(PY), "-c", "import json; from static_ffmpeg import run; p = run.get_or_fetch_platform_executables_else_raise(); print('CHEMINS=' + json.dumps(list(p)))"],
                       capture_output=True, text=True)
    lignes = [l for l in r.stdout.splitlines() if l.startswith("CHEMINS=")]
    if r.returncode or not lignes: raise SystemExit("Impossible de télécharger ffmpeg :\n" + (r.stderr or r.stdout)[-800:])
    import json
    for src in json.loads(lignes[-1][8:]):
        src = Path(src)
        cible = BIN / src.name
        shutil.copy2(src, cible)
        if not WIN: cible.chmod(0o755)


def chemin_auto():
    """Chaque script lancé avec le Python du kit trouve ffmpeg/ffprobe du kit, sans rien régler."""
    sp = subprocess.run([str(PY), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"], capture_output=True, text=True).stdout.strip()
    # un fichier .pth est lu au démarrage de tout Python (même ceux qui ont déjà leur sitecustomize)
    (Path(sp) / "creator_skills_chemin.pth").write_text(
        "import os, sys; _d = os.path.dirname(sys.executable); "
        "os.environ['PATH'] = _d + os.pathsep + os.environ.get('PATH', '') if _d not in os.environ.get('PATH', '').split(os.pathsep) else os.environ['PATH']\n",
        encoding="utf-8")


def verifier():
    dire("4. Vérification…")
    for mod in ["PIL", "numpy", "cv2", "av", "faster_whisper", "yt_dlp", "gallery_dl"]:  # un par un : cv2 et av ensemble font un faux avertissement sur Mac
        lancer([PY, "-c", f"import {mod}"])
    lancer([PY, "-c", "import shutil; assert shutil.which('ffmpeg') and shutil.which('ffprobe'), 'ffmpeg introuvable'"])
    lancer([PY, "-c", "import shutil, subprocess; subprocess.run([shutil.which('ffmpeg'), '-version'], check=True, capture_output=True)"])
    lancer([PY, ICI / "tableau.py", "--essai"], stdout=subprocess.DEVNULL)


def main():
    dire(f"Installation de Creator Skills dans {ICI}  ({platform.system()} {platform.machine()})")
    creer_venv(); installer_paquets(); installer_ffmpeg(); chemin_auto(); verifier()
    (ICI / "installe.txt").write_text(f"installé le {datetime.now():%d/%m/%Y %H:%M}\n", encoding="utf-8")
    dire("\nINSTALLATION TERMINÉE.")
    dire(f"Python du kit : {PY}")


if __name__ == "__main__":
    main()
