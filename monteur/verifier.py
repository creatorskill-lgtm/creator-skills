#!/usr/bin/env python3
"""Le Gardien du Monteur : contrôle un clip avant de le livrer.

  python verifier.py clips/mon-clip

Contrôles : aucun blanc de plus de 0,5 s, 1er sous-titre dès 0 s, sous-titres alignés sur la voix
(la vidéo finie est réécoutée par Whisper), titre et sous-titres hors des zones cachées d'Instagram
(haut 270 px, bas 1480 px), volume entre -15 et -13 LUFS, format 1080x1920 à 30 images/s.
Résultat : verif.json dans le dossier du clip. Code de sortie 0 = tout est bon, 2 = à corriger.
"""
import difflib, json, sys
from pathlib import Path

from outils import ICI, blancs, calme, dire, energie, erreur, lufs, sonde, transcrire

ZONE_HAUT, ZONE_BAS = 270, 1480


def _norm(m):
    import re
    return re.sub(r"[^\w']", "", m.lower().replace("’", "'"))


def verifier(dossier):
    dossier = Path(dossier)
    final = dossier / "final.mp4"
    if not final.exists():
        erreur(f"pas de final.mp4 dans {dossier.name} : lance d'abord monter.py.")
    su = dossier / "style.utilise.json"   # réglages réellement appliqués (style + montage.json)
    C = json.loads((su if su.exists() else dossier / "montage.json").read_text(encoding="utf-8"))
    avec_st = C.get("sous_titres", True)
    sans_titre = C.get("titre_style") == "aucun"
    S = json.loads((dossier / "sous-titres.json").read_text(encoding="utf-8"))
    km = json.loads((dossier / "coupe.mots.json").read_text(encoding="utf-8"))
    res = []
    def note(nom, ok, detail):
        res.append({"controle": nom, "ok": bool(ok), "detail": detail})

    info = sonde(str(final))
    dur = info["duree"]
    note("format", info["w"] == 1080 and info["h"] == 1920 and abs(info["fps"] - 30) < 0.1,
         f"{info['w']}x{info['h']}, {info['fps']:.0f} images/s, {dur:.1f} s")

    # 1. blancs : silences mesurés au son de la voix (18 dB sous la voix normale), plus les gros trous entre les mots
    db = energie(dossier / "coupe.mp4")
    calmes = [(round(a, 1), round(b - a, 2)) for a, b in blancs(db, mini=0.5)]
    cm = calme(db) if len(db) else []
    def surtout_calme(a, b):
        # un trou entre deux mots n'est un blanc que s'il est vraiment calme : des rires ou un mot que
        # Whisper n'a pas entendu, ce n'est pas un blanc (et Whisper ne place pas les mots pareil sur chaque ordinateur)
        z = cm[int(a / 0.02): int(b / 0.02)]
        return len(z) == 0 or sum(bool(x) for x in z) / len(z) >= 0.4
    trous = [(round(km[i]["fin"], 1), round(km[i + 1]["debut"] - km[i]["fin"], 2)) for i in range(len(km) - 1)
             if km[i + 1]["debut"] - km[i]["fin"] > 1.0 and surtout_calme(km[i]["fin"], km[i + 1]["debut"])]
    if km and km[0]["debut"] > 0.5:
        trous.insert(0, (0.0, round(km[0]["debut"], 2)))
    note("blancs", not calmes and not trous,
         "aucun blanc de plus de 0,5 s" if not calmes and not trous else f"blancs trouvés (à quelle seconde, combien de temps) : {calmes + trous}")

    # 2. sous-titres : continus, dès 0 s
    E = S["etats"]
    continu = abs(E[0]["debut"]) < 1e-3 and all(abs(E[i]["fin"] - E[i + 1]["debut"]) < 1e-3 for i in range(len(E) - 1)) and abs(E[-1]["fin"] - dur) < 0.12
    note("sous-titres continus", continu, f"{len(E)} états, de 0 à {E[-1]['fin']:.2f} s (clip : {dur:.2f} s)")
    if avec_st:
        note("1er sous-titre dès 0 s", E[0]["ligne"] is not None and E[0]["debut"] == 0, f"1re ligne : « {S['lignes'][0]['texte']} »")
    else:
        note("1er sous-titre dès 0 s", True, "pas de sous-titres (choix du style)")

    # 3. alignement : on réécoute la vidéo finie et on compare au moment où chaque mot s'allume
    T = transcrire(str(final), modele="small", langue=C.get("langue"), silencieux=True)
    entendus = T["mots"]
    a = [_norm(m["mot"]) for m in km]; b = [_norm(m["mot"]) for m in entendus]
    paires = []
    for bloc in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for q in range(bloc.size):
            paires.append((bloc.a + q, bloc.b + q))
    deltas = [entendus[j]["debut"] - km[i]["debut"] for i, j in paires]
    proches = sum(1 for d in deltas if abs(d) <= 0.35)
    # chaque ligne est à l'écran pendant que ses mots sont dits
    hors = []
    pos = {i: j for i, j in paires}
    for L in S["lignes"]:
        for q in range(L["premier_mot"], L["premier_mot"] + L["nb_mots"]):
            if q in pos:
                t = entendus[pos[q]]["debut"] + 0.05
                if not (L["debut"] - 0.3 <= t <= L["fin"] + 0.3):
                    hors.append(f"{L['texte']} ({t:.1f} s)")
    part = len(paires) / max(1, len(a))
    med = sorted(abs(d) for d in deltas)[len(deltas) // 2] if deltas else 9
    ok = part >= 0.6 and proches >= 0.9 * len(deltas) and med <= 0.2 and len(hors) <= max(1, len(S["lignes"]) // 20)
    note("sous-titres alignés sur la voix", ok,
         f"{len(paires)}/{len(a)} mots réentendus, {proches} à moins de 0,35 s, écart médian {med:.2f} s"
         + (f", lignes hors de leur moment : {hors[:5]}" if hors else ""))

    # 4. zones cachées d'Instagram
    from PIL import Image
    def boite(png, sous=0):
        a = Image.open(dossier / "calques" / png).split()[3].point(lambda v: 255 if v > 40 else 0)
        b = a.crop((0, sous, a.width, a.height)).getbbox()
        return (b[0], b[1] + sous, b[2], b[3] + sous) if b else None
    bt = boite("titre.png")
    hauts = [boite(e["png"], (bt[3] + 4) if bt else 0) for e in E if e["ligne"] is not None]
    hauts = [h for h in hauts if h]
    titre_ok = bt is None or (bt[1] >= ZONE_HAUT and bt[3] <= ZONE_BAS and bt[0] >= 30 and bt[2] <= 1050)
    st_ok = all(h[1] >= ZONE_HAUT and h[3] <= ZONE_BAS and h[0] >= 30 and h[2] <= 1050 for h in hauts)
    note("titre hors des zones cachées", (titre_ok and bool(C.get("titre"))) or sans_titre,
         ("pas de titre (choix du style)" if sans_titre else "pas de titre" if not C.get("titre") else f"titre de y={bt[1]} à y={bt[3]} (autorisé : {ZONE_HAUT} à {ZONE_BAS})"))
    note("sous-titres hors des zones cachées", st_ok,
         f"sous-titres de y={min(h[1] for h in hauts)} à y={max(h[3] for h in hauts)}" if hauts else "aucun")

    # 5. volume
    v = lufs(["-i", final])
    note("volume", -15 <= v <= -13, f"{v:.1f} LUFS (attendu : -15 à -13)")
    etat = json.loads((dossier / ".etat.json").read_text(encoding="utf-8")) if (dossier / ".etat.json").exists() else {}
    m = etat.get("musique", {})
    note("musique sous la voix", True, f"{m.get('fichier')} à -{m.get('sous_voix_lu')} LU sous la voix" if m.get("fichier") else "pas de musique")

    tout = all(r["ok"] for r in res)
    (dossier / "verif.json").write_text(json.dumps({"tout_est_bon": tout, "controles": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    dire("Contrôle avant livraison :")
    for r in res:
        dire(f"  {'OK ' if r['ok'] else 'À CORRIGER'} {r['controle']} : {r['detail']}")
    dire("Tout est bon." if tout else "Au moins un contrôle a échoué : corrige avant de livrer.")
    return tout


if __name__ == "__main__":
    if len(sys.argv) < 2:
        erreur("donne-moi le dossier du clip : python verifier.py clips/mon-clip")
    p = Path(sys.argv[1])
    sys.exit(0 if verifier(p if p.is_absolute() else Path.cwd() / p) else 2)
