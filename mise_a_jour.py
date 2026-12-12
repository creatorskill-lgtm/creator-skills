"""Met à jour Creator Skills avec la dernière version, sans toucher à tes fichiers.

    python mise_a_jour.py              met à jour (Mac : .venv/bin/python, Windows : .venv\\Scripts\\python.exe)
    python mise_a_jour.py --verifier   dit seulement s'il y a une mise à jour
    python mise_a_jour.py --json       même chose que sans option, réponse en JSON (pour le tableau de bord)

Ce qui change : le code des agents, le tableau de bord, les consignes.
Ce qui ne bouge JAMAIS : ton profil, ta clé Instagram, ta voix, ton style, tes vidéos,
tes scripts, tes carrousels, tes publications. Rien n'est jamais supprimé.
"""
import hashlib, io, json, os, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
from urllib.request import Request, urlopen

ICI = Path(__file__).resolve().parent
DEPOT = "creatorskill-lgtm/creator-skills"
ZIP = os.environ.get("CREATOR_SKILLS_ZIP") or f"https://github.com/{DEPOT}/archive/refs/heads/main.zip"
VERSION_EN_LIGNE = os.environ.get("CREATOR_SKILLS_VERSION") or f"https://raw.githubusercontent.com/{DEPOT}/main/VERSION"

# tes fichiers à toi : jamais écrasés, même si une version du kit en contenait un du même nom
PERSO_NOMS = {".env", "planning.json", "profil.json", "profil.md", "ma-da.md", "voix.md", "voix-transcriptions.md", "donnees.json", "donnees-linkedin.json",
              "rapport.md", "calendrier.md", "legende.txt", "linkedin.txt", "publications.md", "installe.txt", "instagram.json",
              "lecons.md", "lecons.json", "premier-post.json", "ma-semaine.json", "moteur.txt", "strategie.json", "cercles.json"}
PERSO_DOSSIERS = {".venv", ".git", ".github", "inspirations", "videos", "clips", "moments", "scripts", "transcriptions",
                  "carrousels", "photos", "viraux", "notes", "calls", ".cache", "__pycache__"}
# dossiers d'exemple livrés avec le kit : eux, on les met à jour
EXEMPLES = {"exemple"}


def version_locale():
    try: return (ICI / "VERSION").read_text(encoding="utf-8").strip()
    except OSError: return "0"


def version_en_ligne(timeout=8):
    with urlopen(Request(VERSION_EN_LIGNE, headers={"User-Agent": "creator-skills"}), timeout=timeout) as r:
        return r.read(200).decode("utf-8").strip()


def est_perso(rel):
    parts = rel.parts
    if rel.name in PERSO_NOMS: return True
    if parts and parts[0] in (".venv", ".git", ".github"): return True
    # « monteur/videos/… » est à toi, « monteur/exemple/… » vient du kit
    if any(p in EXEMPLES for p in parts[:-1]): return False
    return any(p in PERSO_DOSSIERS for p in parts[:-1])


def empreinte(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""): h.update(bloc)
    return h.hexdigest()


def cle(v):
    """« 2026.12.08.2 » → (2026, 12, 8, 2) pour comparer deux versions."""
    try: return tuple(int(x) for x in v.strip().split("."))
    except ValueError: return (0,)


def nouveautes(texte, depuis):
    """Les entrées de NOUVEAUTES.md plus récentes que ta version."""
    lignes, garder = [], False
    for l in texte.splitlines():
        if l.startswith("## "):
            mots = l[3:].split()
            garder = bool(mots) and cle(mots[0]) > cle(depuis)
        elif garder and l.strip().startswith("- "):
            lignes.append(l.strip()[2:])
    return lignes


def installer_paquets():
    py = Path(sys.executable)
    uv = shutil.which("uv") or str(Path.home() / ".local" / "bin" / ("uv.exe" if os.name == "nt" else "uv"))
    req = str(ICI / "requirements.txt")
    try:
        subprocess.run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", req], check=True)
    except Exception:
        subprocess.run([uv, "pip", "install", "--python", str(py), "-q", "-r", req], check=True)


def mettre_a_jour():
    avant = version_locale()
    with tempfile.TemporaryDirectory() as tmp:
        with urlopen(Request(ZIP, headers={"User-Agent": "creator-skills"}), timeout=120) as r: donnees = r.read()
        with zipfile.ZipFile(io.BytesIO(donnees)) as z: z.extractall(tmp)
        racines = [p for p in Path(tmp).iterdir() if p.is_dir()]
        if len(racines) != 1 or not (racines[0] / "VERSION").exists():
            raise RuntimeError("le téléchargement ne ressemble pas au kit Creator Skills")
        src = racines[0]
        changes, gardes = [], []
        for f in sorted(src.rglob("*")):
            if not f.is_file(): continue
            rel = f.relative_to(src)
            dest = ICI / rel
            if est_perso(rel):
                if dest.exists(): gardes.append(rel.as_posix())
                continue
            if dest.exists() and empreinte(dest) == empreinte(f): continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            # tableau.py en dernier : le tableau de bord se relance tout seul quand il change
            changes.append((rel, f, dest))
        changes.sort(key=lambda c: c[0].as_posix() == "tableau.py")
        for rel, f, dest in changes:
            tmpdest = dest.with_name(dest.name + ".nouveau")
            shutil.copy2(f, tmpdest); os.replace(tmpdest, dest)
        noms = [c[0].as_posix() for c in changes]
    if os.name != "nt":
        for c in ICI.glob("*.command"): c.chmod(0o755)
    paquets = any(n.endswith("requirements.txt") for n in noms)
    if paquets: installer_paquets()
    apres = version_locale()
    return {"ok": True, "avant": avant, "apres": apres, "fichiers": noms, "paquets": paquets,
            "nouveautes": nouveautes((ICI / "NOUVEAUTES.md").read_text(encoding="utf-8") if (ICI / "NOUVEAUTES.md").exists() else "", avant)}


def main():
    if "--verifier" in sys.argv:
        loc = version_locale()
        try: enl = version_en_ligne()
        except Exception as e: print(f"Impossible de vérifier (internet ?) : {e}"); raise SystemExit(1)
        print(f"Ta version : {loc}\nDernière version : {enl}")
        print("Une mise à jour est disponible." if cle(enl) > cle(loc) else "Tu as déjà la dernière version.")
        return
    try: r = mettre_a_jour()
    except Exception as e:
        r = {"ok": False, "erreur": str(e)}
    if "--json" in sys.argv:
        print(json.dumps(r, ensure_ascii=False)); raise SystemExit(0 if r["ok"] else 1)
    if not r["ok"]:
        print(f"ERREUR : la mise à jour n'a pas pu se faire ({r['erreur']}). Tes fichiers n'ont pas bougé."); raise SystemExit(1)
    if not r["fichiers"]:
        print(f"Tu as déjà la dernière version ({r['apres']})."); return
    print(f"MISE À JOUR TERMINÉE : version {r['avant']} → {r['apres']} ({len(r['fichiers'])} fichiers).")
    for n in r["nouveautes"]: print(f"- {n}")
    print("Tes fichiers à toi (profil, clé, voix, style, vidéos, scripts…) n'ont pas bougé.")


if __name__ == "__main__":
    main()
