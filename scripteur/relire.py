#!/usr/bin/env python3
"""Le Scripteur : fait relire un script par un juge NEUF (un autre ChatGPT, qui ne l'a pas écrit).
Marche sur Mac et Windows. Gratuit : utilise ton compte ChatGPT via Codex.

  python relire.py scripts/2026-11-30-sujet.md

Sortie : 2 lignes.
  NOTE : 8/10
  CORRECTION : la seule chose à changer pour monter la note
Si le juge ne peut pas tourner ici, le script le dit (« RELECTURE IMPOSSIBLE ») : fais alors la relecture
décrite dans AGENTS.md.
"""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
GRILLE = """Tu es un juge dur, spécialiste des vidéos courtes qui font des millions de vues. Tu n'as PAS écrit ce script.
Tu ne modifies aucun fichier : tu lis et tu notes.
La barre du 9/10, ce sont les VRAIS viraux ci-dessous (vidéos qui ont explosé, avec leurs vues) : le script reprend leur
STRUCTURE avec la vie de la créatrice. Un script aussi fort qu'eux = 9 ou 10. Moins fort = moins.
Le script doit être dit face caméra par la créatrice. Ses histoires VRAIES sont dans « Sa voix » et « Son profil » ci-dessous.

D'abord, écris la structure de chaque viral temps par temps (1 ligne par temps), puis celle du script en face.
Ensuite réponds OUI ou NON à chaque point, en une ligne avec la preuve :
1. L'accroche est aussi forte que celles des viraux (même pouvoir d'arrêt du pouce), se comprend seule, et elle est VRAIE.
2. Le script suit la structure d'un des viraux (mêmes temps, même façon de créer la tension et de payer), adaptée, pas recopiée.
3. Aucune phrase molle : chaque phrase ouvre une question ou y répond. On ne décroche nulle part. Zéro remplissage.
4. Le retournement (là où ça paie) est net, court, retourne une idée reçue, et fait encore réagir dit tout seul.
5. Les faits sont exacts (dates, chiffres, émotions au bon moment), rien d'ajouté, accords justes. Mets côte à côte chaque fait
   du script et la phrase de ses vidéos ou de son profil d'où il vient. Un fait sans origine, déformé ou mélangé = NON.
6. Ça se dit à voix haute sans buter, avec SA voix (son tu/vous, ses mots, son oral). Zéro mot écrit, zéro tournure IA.
7. Aucun mot, chiffre ou exemple copié des viraux, et ce n'est pas une de ses anciennes vidéos redite.
8. La fin est du même niveau que celles des viraux et colle à ce que veut son profil.
10. Le spectateur repart avec une chose à lui (règle claire, permission, ou geste avec un chiffre), qui sort de l'histoire.
   Une histoire jolie qui ne donne rien au spectateur = NON.
11. Les règles des experts (« Les règles des experts » ci-dessous, section « Le juge vérifie ») : OUI seulement si les 5 questions sont OUI. Dis laquelle est NON.
12. Longueur : entre 150 et 200 mots, et aucune phrase de remplissage pour y arriver (chaque temps ajouté est un fait vrai de son histoire).
9. Posé entre ces viraux dans un fil, il tiendrait : tu parierais qu'il fait autant de vues qu'eux (en proportion de son compte).

Règles de note (sévère, pas de note gonflée) :
- Pars de 7. Un seul NON = 8 au plus (le point 10 compte comme les autres). Deux NON ou plus = 7 au plus. Un fait faux ou déformé = 6 au plus.
- Une seule phrase plus écrite, plus abstraite ou plus molle que les phrases des viraux = 8 au plus. Cite-la.
- 9 ou 10 seulement si le point 9 est OUI sans hésiter.

Si le script ne suit vraiment aucun des viraux (point 2 = NON), écris, juste avant les 2 dernières lignes :
STRUCTURE À REFAIRE : <le viral à suivre et ses temps, en 1 ligne>
Si le retournement est plus faible que la façon dont les viraux paient (plus long, plus abstrait, plus plat, ou il ne
retourne aucune idée reçue), la note est 8 au plus et tu écris, juste avant les 2 dernières lignes :
DÉCLIC À REFAIRE : 1. <nouveau retournement, 8 mots au plus> · 2. <un autre, 8 mots au plus>
Les 2 retournements viennent de SON histoire (rien d'inventé).

Puis termine EXACTEMENT par ces 2 lignes, rien après :
NOTE : <nombre>/10
CORRECTION : <la seule correction qui ferait le plus monter la note, concrète, avec la phrase à changer et la nouvelle phrase>
"""

VIRAL = r"((?:bibliotheque-viraux|viraux|transcriptions)/[^\s·,;»)]+\.(?:md|txt))"


def viraux(texte):
    """Le contenu des viraux cités dans la ligne « Viraux : » du script (la barre du 9)."""
    m = re.search(r"^Viraux\s*:\s*(.+)$", texte, re.M)
    if not m: return "(aucun viral cité : le script n'a pas suivi l'étape 2 A, c'est un NON au point 2)"
    blocs = []
    for i, x in enumerate(dict.fromkeys(re.findall(VIRAL, m.group(1))), 1):
        blocs.append(f"--- Viral {i} : {x} ---\n{lire(ICI / x)}")
    return "\n\n".join(blocs) or "(chemins illisibles)"


def lire(p):
    return p.read_text(encoding="utf-8") if p.exists() else "(absent)"


def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    if len(sys.argv) < 2:
        sys.exit("Donne-moi le fichier du script (ex. python relire.py scripts/2026-11-30-sujet.md).")
    script = Path(sys.argv[1])
    if not script.is_absolute(): script = Path.cwd() / script
    if not script.exists():
        sys.exit(f"Problème : je ne trouve pas {sys.argv[1]}.")
    texte = script.read_text(encoding="utf-8")
    m = re.search(r"^Transcription\s*:\s*(\S+)", texte, re.M)
    reprise = f"\n\n# La vidéo d'un AUTRE créateur qu'on reprend (rien ne doit en être copié)\n{lire(ICI / m.group(1))}" if m else ""
    prompt = (GRILLE + "\n\n# Les viraux utilisés (la barre du 9)\n" + viraux(texte)
              + "\n\n# Sa voix et ses histoires vraies (voix.md)\n" + lire(ICI / "voix.md")
              + "\n\n# Son profil, avec ses histoires jamais racontées (profil.md)\n" + lire(ICI / "profil.md")
              + "\n\n# Les règles des experts (experts.md)\n" + lire(ICI / "experts.md")
              + reprise + "\n\n# Le script à noter\n" + texte)
    codex = shutil.which("codex") or next((str(p) for p in [Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"), Path.home() / "Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"] if p.is_file()), None)
    if not codex:
        print("RELECTURE IMPOSSIBLE : Codex introuvable ici. Fais la relecture toi-même (AGENTS.md, « Relecture de secours »).")
        sys.exit(2)
    sortie = Path(tempfile.gettempdir()) / f"relire-{os.getpid()}.txt"
    cmd = [codex, "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only",
           "-c", "model_reasoning_effort=high", "-o", str(sortie), "-"]  # consigne par stdin : sur Windows, codex.cmd coupe les arguments à la 1re ligne
    if os.environ.get("CODEX_MODELE"):
        cmd[2:2] = ["-m", os.environ["CODEX_MODELE"]]
    env = dict(os.environ)
    maison = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        essai = maison / f".relire-essai-{os.getpid()}"
        essai.write_text("ok"); essai.unlink(); modifiable = True
    except Exception:
        modifiable = False
    if not modifiable:
        # 30/11 : dans le bac à sable de Codex, ~/.codex n'est pas modifiable. On ne contourne JAMAIS ce blocage
        # (pas de copie ni de lien vers la connexion ChatGPT ailleurs) : relecture de secours par Codex lui-même.
        brief = script.parent / (script.stem + ".juge.txt")
        brief.write_text(prompt, encoding="utf-8")
        print(f"RELECTURE IMPOSSIBLE ici (bac à sable). Consigne du juge écrite dans {brief.parent.name}/{brief.name} : "
              "fais la relecture de secours avec elle (AGENTS.md, « Relecture de secours »).")
        sys.exit(2)
    try:
        r = subprocess.run(cmd, env=env, input=prompt, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600, cwd=str(ICI))
    except subprocess.TimeoutExpired:
        print("RELECTURE IMPOSSIBLE : le juge a mis plus de 10 minutes. Fais la relecture toi-même (AGENTS.md, « Relecture de secours »).")
        sys.exit(2)
    rep = sortie.read_text(encoding="utf-8") if sortie.exists() else ""
    try: sortie.unlink()
    except Exception: pass
    note = re.search(r"NOTE\s*:\s*(\d+(?:[.,]\d+)?)\s*/\s*10", rep)
    corr = re.search(r"CORRECTION\s*:\s*(.+)", rep)
    if not note:
        dernier = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or ["?"]
        print(f"RELECTURE IMPOSSIBLE : le juge n'a pas répondu ({dernier[0][:150]}). Fais la relecture toi-même (AGENTS.md, « Relecture de secours »).")
        sys.exit(2)
    print(f"NOTE : {note.group(1)}/10")
    for marque in ("STRUCTURE À REFAIRE", "DÉCLIC À REFAIRE"):
        dec = re.search(marque + r"\s*:\s*(.+)", rep)
        if dec: print(f"{marque} : {dec.group(1).strip()}")
    print(f"CORRECTION : {corr.group(1).strip() if corr else 'aucune'}")
    (script.parent / (script.stem + ".relecture.txt")).write_text(rep, encoding="utf-8")
    sys.exit(0 if float(note.group(1).replace(",", ".")) >= 9 else 1)


if __name__ == "__main__":
    main()
