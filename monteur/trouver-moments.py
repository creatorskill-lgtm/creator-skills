#!/usr/bin/env python3
"""Le Monteur, mode « vidéo longue -> clips » : transcrit toute la vidéo et liste ses passages avec leur minutage.
Codex lit la liste et choisit les 3 à 7 meilleurs moments, puis lance monter.py sur chacun.

  python trouver-moments.py ma-longue-video.mp4
  python trouver-moments.py ma-longue-video.mp4 --modele medium --langue fr

Sortie : moments/<nom>.md (à lire) + moments/<nom>.json. La transcription est gardée : monter.py ne la refait pas.
"""
import argparse, json, re
from pathlib import Path

from outils import ICI, dire, erreur, sonde, transcrire, verifier_ffmpeg


def hms(t):
    t = int(t); return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def main():
    p = argparse.ArgumentParser(description="Liste les passages d'une vidéo longue pour en tirer des clips.")
    p.add_argument("video"); p.add_argument("--modele", default="small"); p.add_argument("--langue")
    a = p.parse_args()
    verifier_ffmpeg()
    video = Path(a.video).resolve()
    if not video.exists():
        erreur(f"je ne trouve pas la vidéo {a.video}.")
    duree = sonde(str(video))["duree"]
    dire(f"Vidéo de {hms(duree)}. Je transcris tout (gratuit, sur ton ordi) : compte environ 1 minute de calcul pour 5 minutes de vidéo.")
    T = transcrire(str(video), modele=a.modele, langue=a.langue, silencieux=True)
    mots = T["mots"]
    if not mots:
        erreur("je n'entends aucune voix dans cette vidéo.")
    # phrases : on coupe aux points, aux ? et ! et aux pauses de plus de 0,8 s
    phrases, cur = [], []
    for i, m in enumerate(mots):
        cur.append(m)
        suiv = mots[i + 1] if i + 1 < len(mots) else None
        if suiv is None or re.search(r"[.!?…]$", m["mot"]) or suiv["debut"] - m["fin"] > 0.8:
            phrases.append({"debut": round(cur[0]["debut"], 2), "fin": round(cur[-1]["fin"], 2), "texte": " ".join(x["mot"] for x in cur)})
            cur = []
    sortie = ICI / "moments"; sortie.mkdir(exist_ok=True)
    nom = re.sub(r"[^a-zA-Z0-9]+", "-", video.stem).strip("-").lower()[:40] or "video"
    (sortie / f"{nom}.json").write_text(json.dumps({"video": str(video), "duree": duree, "langue": T.get("langue"), "phrases": phrases},
                                                   ensure_ascii=False, indent=1), encoding="utf-8")
    lignes = [f"# Passages de {video.name} ({hms(duree)}, langue : {T.get('langue')})", "",
              "Chaque ligne : [début en secondes → fin en secondes] (minutage lisible) texte.",
              "Un bon clip = 20 à 60 s, une idée complète, une 1re phrase qui accroche, une fin nette.", ""]
    for ph in phrases:
        lignes.append(f"[{ph['debut']:.1f} → {ph['fin']:.1f}] ({hms(ph['debut'])}) {ph['texte']}")
    (sortie / f"{nom}.md").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    dire(f"{len(phrases)} passages listés dans {sortie / (nom + '.md')}")
    dire("Prochaine étape : choisir 3 à 7 moments, puis pour chacun : python monter.py <vidéo> --debut <s> --fin <s> --titre \"...\"")


if __name__ == "__main__":
    main()
