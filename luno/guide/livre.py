#!/usr/bin/env python3
"""Le livre de montage, en PDF : python3 livre.py sortie.pdf

Il ne répète rien : les étapes viennent de ../3d/montage.py, les chapitres de ../README.md et ../MATERIEL.md,
le câblage de ../cablage/branchements.csv, et les images de rendu.js (à lancer avant, si une pièce a changé).
Il écrit aussi MONTAGE.md, les mêmes étapes lisibles sur GitHub.
Il faut : pip install markdown pymdown-extensions pypdf, et Playwright pour Node.
"""
import collections, csv, html, json, pathlib, re, subprocess, sys, tempfile

import markdown
from pypdf import PdfReader

ICI = pathlib.Path(__file__).resolve().parent
LUNO = ICI.parent
sys.path.insert(0, str(LUNO / "3d"))
from composants import LIAISONS

DEPOT, VUE = "https://github.com/drak3r-01/nabztagtag/blob/main/luno/", "https://claude.ai/artifact/FYFEzcLZPnx7W2qgXK6wgS"
DATA = json.loads((LUNO / "simulation/corps.json").read_text())
FORMES, ETAPES = DATA["formes"], DATA["etapes"]
BROCHES = json.loads((ICI / "images/broches.json").read_text())
CABLES = list(csv.DictReader((LUNO / "cablage/branchements.csv").open()))
README, MATERIEL = (LUNO / "README.md").read_text(), (LUNO / "MATERIEL.md").read_text()
gras = lambda t: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(t, quote=False))


def md(texte):
    """Un morceau de markdown, avec des liens et des images qui marchent hors du dépôt."""
    h = markdown.markdown(texte, extensions=["tables", "pymdownx.superfences", "sane_lists"])
    h = re.sub(r'src="(?!http)', f'src="file://{LUNO}/', h).replace('href="simulation"', f'href="{VUE}"')
    return re.sub(r'href="(?!http|#)([^"]+)', lambda m: 'href="' + DEPOT + m[1], h)


def section(n, doc=README):
    """Le contenu du chapitre n du README, sans son titre."""
    return re.search(rf"^## {n}\. .*?\n(.*?)(?=^## |\Z)", doc, re.S | re.M)[1]


# ───────────── Les fiches des composants ─────────────
# clé : (ce qui est sûr, modules du tableau de câblage, conseil)
FICHES = {
    "esp32": ("Taille, pas des broches et ordre des noms : plan publié par Espressif.", [], "Deux prises USB-C : « USB » et « UART ». Ne branche jamais l'une d'elles en même temps que la prise de Luno."),
    "moteur": ("Cotes publiées. Écart de 35 mm entre les trous vérifié en vrai, sur une pièce imprimée.", [], "Prends bien la version **5 V**. L'axe n'est pas au centre : il est décalé de 8 mm vers le haut, du côté opposé au capot bleu."),
    "uln2003": ("Taille publiée. Place de la puce, de la prise et des broches relevée sur une photo du modèle X113647.", ["Moteur de l'oreille gauche", "Moteur de l'oreille droite"], "Laisse le cavalier noir en place : il relie le 5 V au moteur. Les quatre LED montrent les bobines qui travaillent."),
    "ecran": ("Taille publiée. Découpe et place des broches relevées sur deux photos de la carte.", ["Écrans"], "Il en faut deux, et ils partagent tous leurs fils sauf CS. Sur la carte, BL s'écrit BLK, SDA reçoit MOSI, SCL reçoit SCK, et RST s'écrit RES."),
    "as5600": ("Taille, trous et noms des broches publiés. L'ordre peut changer d'un vendeur à l'autre.", ["Capteur de l'oreille gauche", "Capteur de l'oreille droite"], "Il lui faut un aimant **diamétral** : ses deux pôles sont sur les côtés, pas sur les faces."),
    "petite-carte": ("Dessinée pour Luno. Son plan est dans le chapitre du câblage.", ["Adaptateur des lumières"], "Une plaque à trous coupée à 18 × 34 mm, une puce 74AHCT125 et un condensateur de 470 µF."),
    "ruban": ("Largeur et écart entre lumières publiés. L'ordre 5V, DIN, GND peut changer : lis le ruban.", ["Ruban WS2812B"], "Il se coupe au milieu des pastilles de cuivre. Les flèches montrent le sens du signal."),
    "ttp223": ("Taille et broches publiées. Place de la puce : modèle courant.", ["Touche de la tête"], "Laisse les deux petites pastilles A et B de la carte sans soudure : elles changent son comportement."),
    "max98357": ("Broches publiées. Taille et place des puces : modèle courant.", ["Ampli et haut-parleur"], "Laisse libres SD et GAIN. Aucun des deux fils du haut-parleur ne va au GND."),
    "haut-parleur": ("Cotes publiées.", [], "4 Ω et 3 W. Il souffle vers le bas, par la grille du socle."),
    "inmp441": ("Taille et noms des broches publiés. Leur ordre change d'un modèle à l'autre : lis ta carte.", ["Micro"], "3,3 V seulement. Le trou du son est sur la face sans puce : il regarde vers l'avant."),
    "pn532": ("Taille, trous et sélecteurs publiés. Place des puces : modèle courant.", ["Lecteur de badges"], "Sélecteur 1 sur ON, 2 sur OFF : c'est le mode I²C. Utilise la rangée de quatre trous."),
    "ld2410c": ("Taille et ordre des broches publiés. Place des puces : modèle courant.", ["Radar de présence"], "Ses antennes sont sur la face sans puce : elle regarde vers l'avant. Ses trous sont au pas de 2,54 mm, mais étroits : prends du fil fin."),
    "prise": ("Cotes publiées. Noms et place des trous : modèle courant.", [], "Seuls VBUS (5 V) et GND servent."),
}
A_COTE = {"inmp441", "prise", "ecran-dos", "ruban"}       # celles dont les noms ne se lisent pas sur l'image : on les écrit autour
MOT = {"5 V (alimentation)": "5 V", "3V3 (ESP32)": "3V3", "RST (ESP32)": "RST"}


def etiquettes(cle, l=480, h=400):
    """L'image d'un composant, avec le nom de chaque broche écrit à côté."""
    pts = [(n, x * l, y * h) for n, x, y in BROCHES[cle] if n]
    out, bord = [], 84
    for cote in (0, 1):
        groupe = sorted([p for p in pts if (p[1] > l / 2) == cote], key=lambda p: p[2] if cle != "ecran-dos" else (p[1] if cote else -p[1]))
        y = [p[2] for p in groupe]
        pas = 26
        for _ in range(60):                                                     # écarte les noms trop proches
            for i in range(len(y) - 1):
                if (d := pas - (y[i + 1] - y[i])) > 0: y[i] -= d / 2; y[i + 1] += d / 2
        for (n, px, py), ty in zip(groupe, y):
            tx = l + bord - 12 if cote else -bord + 12
            out.append(f'<path d="M{px:.0f} {py:.0f}L{l + 14 if cote else -14} {ty:.0f}" class="fil"/><circle cx="{px:.0f}" cy="{py:.0f}" r="4"/><text x="{l + 20 if cote else -20}" y="{ty + 6:.0f}" text-anchor="{"start" if cote else "end"}">{n}</text>')
    return f'<svg class="legende" viewBox="{-bord} 0 {l + 2 * bord} {h}"><image href="file://{ICI}/images/composant-{cle}.jpg" width="{l}" height="{h}"/>{"".join(out)}</svg>'


def fiche(cle):
    f, (sur, modules, conseil) = FORMES[cle], FICHES[cle]
    vues = "".join(etiquettes(k) if k in A_COTE else f'<img src="file://{ICI}/images/composant-{k}.jpg">' for k in ([cle, cle + "-dos"] if cle == "ecran" else [cle]))
    rows = [c for c in CABLES if c["module"] in modules]
    table = ""
    if rows:
        noms = list(dict.fromkeys(c["module"] for c in rows))
        va = {(c["broche du module"], c["module"]): MOT.get(c["va à"], c["va à"]) for c in rows}
        tetes = [n.split()[-1].capitalize() if len(noms) > 1 else "Va à" for n in noms]
        table = "<table><tr><th>Broche</th>" + "".join(f"<th>{t}</th>" for t in tetes) + "</tr>" + "".join(
            f"<tr><td><b>{b}</b></td>" + "".join(f"<td>{va.get((b, n), '')}</td>" for n in noms) + "</tr>" for b in dict.fromkeys(c["broche du module"] for c in rows)) + "</table>"
    return f'<article class="fiche"><div class="vues">{vues}</div><div><h3>{f["nom"]}</h3><p class="taille">{f["taille"]}</p><p>{f["role"]}</p><p>{gras(conseil)}</p>{table}<p class="sur">{sur}</p></div></article>'


def brochage():
    """Le plan de l'ESP32 : chaque broche, et ce qui s'y branche."""
    sert = collections.defaultdict(list)
    court = {"Moteur de l'oreille gauche": "moteur gauche", "Moteur de l'oreille droite": "moteur droit", "Écrans": "écrans", "Micro": "micro", "Radar de présence": "radar", "Capteur de l'oreille gauche": "capteur gauche",
             "Capteur de l'oreille droite": "capteur droit", "Lecteur de badges": "badges", "Ampli et haut-parleur": "ampli", "Touche de la tête": "touche", "Adaptateur des lumières": "petite carte"}
    for c in CABLES:
        if (m := re.fullmatch(r"GPIO(\d+)", c["va à"])): sert[m[1]].append(f'{court[c["module"]]}, {c["broche du module"]}')
        if c["va à"].startswith("RST"): sert["RST"].append("écrans, RST")
    sert["5V"], l, h, marge, out = ["5 V de la petite carte"], 480, 900, 335, []
    for i, (n, x, y) in enumerate(BROCHES["esp32-plan"]):
        cote, x, y = i >= 22, x * l, y * h
        mots = sert.get(n, [])
        if n == "3V3" and i == 0: mots = ["3,3 V des modules"]
        if n == "GND": mots = {21: ["GND de la petite carte"], 22: ["GND du visage"], 42: ["GND de la calotte"]}.get(i, [])
        groupe = re.split(r"[ ,]", mots[0])[0] if mots else ""
        fond = {"moteur": "#f3c08a", "écrans": "#9cc3e6", "micro": "#c9b3e6", "ampli": "#c9b3e6", "radar": "#a9d3b8", "capteur": "#f2b3a5", "badges": "#f2b3a5", "touche": "#f5d77a", "petite": "#f5d77a", "3,3": "#e3e3e3", "5": "#e3e3e3", "GND": "#e3e3e3"}.get(groupe, "")
        texte = " + ".join(dict.fromkeys(mots))
        a, b = (l + 6, l + marge - 4) if cote else (-marge + 4, -6)
        out.append(f'<path d="M{x:.0f} {y:.0f}H{a if cote else b}" class="fil"/>')
        out.append(f'<rect x="{a if cote else b - 46}" y="{y - 13:.0f}" width="46" height="26" rx="5" fill="{fond or "none"}" stroke="#b79f95"/><text x="{a + 23 if cote else b - 23}" y="{y + 6:.0f}" text-anchor="middle" font-weight="600">{n}</text>')
        if texte: out.append(f'<text x="{a + 54 if cote else b - 54}" y="{y + 6:.0f}" text-anchor="{"start" if cote else "end"}">{texte}</text>')
    haut, bas = min(y for _, _, y in BROCHES["esp32-plan"]) * h - 70, max(y for _, _, y in BROCHES["esp32-plan"]) * h + 95
    return f'<svg class="brochage" viewBox="{-marge} {haut:.0f} {l + 2 * marge} {bas - haut:.0f}"><image href="file://{ICI}/images/composant-esp32-plan.jpg" width="{l}" height="{h}"/>{"".join(out)}</svg>'


# ───────────── La petite carte ─────────────
COULEUR = {"GND": "#3a3640", "5V": "#d2452a", "3V3": "#d98a1f", "GPIO48": "#1f7a8c", "ruban": "#8d4fc4"}
PUCE = {f"C{i}": f"{i}" for i in range(1, 8)} | {f"F{i}": f"{15 - i}" for i in range(1, 8)}
ATTENDU = {"1": "GND", "2": "GPIO48", "3": "ruban", "4": "GND", "5": "GND", "7": "GND", "9": "GND", "10": "GND", "12": "GND", "13": "GND", "14": "5V"}     # 6, 8 et 11 : des sorties, à laisser libres
FILS = [  # d'où part chaque paire de fils
    ("Prise USB-C", {"5V": "G13", "GND": "A13"}, "fil de 0,3 mm²"), ("ESP32, broches 5V et GND", {"5V": "G2", "GND": "A2"}, "fil de 0,3 mm²"),
    ("Cartes des moteurs", {"5V": "G3", "GND": "A3"}, "de la petite carte à l'une, puis de l'une à l'autre"), ("Ventre : ampli, puis radar", {"5V": "G6", "GND": "A6"}, "fil de 0,3 mm²"),
    ("Anneau de lumières", {"5V": "G8", "GND": "C8"}, "fil de 0,3 mm²"), ("Nez", {"5V": "G9"}, "son GND passe avec celui du visage"), ("ESP32, broche 3V3", {"3V3": "D9"}, "c'est lui qui fournit le 3,3 V"),
    ("Plateau : deux capteurs et lecteur", {"3V3": "E9", "GND": "D8"}, "de l'un à l'autre"), ("Visage : écrans et micro", {"3V3": "F9"}, "GND sur l'ESP32"), ("Calotte : la touche", {"3V3": "F10"}, "GND sur l'ESP32"),
    ("ESP32, broche 48", {"GPIO48": "B2"}, "le signal des lumières"), ("Nez, DIN", {"ruban": "B3"}, "à travers la résistance, sous gaine"),
]


def trous(trait):
    a, b = trait.split("-")
    return [f"{chr(c)}{r}" for c in range(min(ord(a[0]), ord(b[0])), max(ord(a[0]), ord(b[0])) + 1) for r in range(min(int(a[1:]), int(b[1:])), max(int(a[1:]), int(b[1:])) + 1)]


def petite_carte():
    a_qui = {}
    for reseau, traits in LIAISONS.items():
        for t in traits:
            for trou in trous(t): assert a_qui.setdefault(trou, reseau) == reseau, f"{trou} est sur {reseau} et {a_qui[trou]}"
    for trou, patte in PUCE.items(): assert a_qui.get(trou) == ATTENDU.get(patte), f"patte {patte} en {trou} : {a_qui.get(trou)}"
    assert a_qui["B9"] == "GND" and a_qui["B11"] == "5V"
    pris = [t for _, d, _ in FILS for t in d.values()]
    assert len(set(pris)) == len(pris) and not set(pris) & ({"B9", "B11"} | set(PUCE)), "un trou sert deux fois"
    for nom, d, _ in FILS:
        for reseau, trou in d.items(): assert a_qui.get(trou) == reseau, f"{nom} : {trou} n'est pas sur {reseau}"

    P = 30
    def vue(dessous):
        X = lambda t: (6 - (ord(t[0]) - 65) if dessous else ord(t[0]) - 65) * P + 50
        Y = lambda t: (int(t[1:]) - 1) * P + 46
        o = [f'<rect x="30" y="26" width="{6 * P + 40}" height="{12 * P + 40}" rx="4" fill="#e6c48a"/>']
        o += [f'<text x="{X(c + "1")}" y="17" text-anchor="middle">{c}</text>' for c in "ABCDEFG"] + [f'<text x="14" y="{Y(f"A{r}") + 5}" text-anchor="middle">{r}</text>' for r in range(1, 14)]
        o += [f'<circle cx="{X(c + str(r))}" cy="{Y(c + str(r))}" r="6" fill="#fff" stroke="#b98d46" stroke-width="2"/>' for c in "ABCDEFG" for r in range(1, 14)]
        if dessous:
            for reseau, traits in LIAISONS.items():
                for t in traits: a, b = t.split("-"); o.append(f'<path d="M{X(a)} {Y(a)}L{X(b)} {Y(b)}" stroke="{COULEUR[reseau]}" stroke-width="7" stroke-linecap="round" opacity=".85"/>')
        else:
            o.append(f'<rect x="{X("C1") + 10}" y="{Y("C1") - 14}" width="{3 * P - 20}" height="{6 * P + 28}" rx="4" fill="#26272d"/><circle cx="{X("D1") + 15}" cy="{Y("D1") - 10}" r="6" fill="#55565e"/><text x="{X("D1") + 15}" y="{Y("D4")}" fill="#fff" text-anchor="middle" font-size="12" transform="rotate(90 {X("D1") + 15} {Y("D4")})">74AHCT125</text>')
            for t, n in PUCE.items(): o.append(f'<circle cx="{X(t)}" cy="{Y(t)}" r="10" fill="#c3c7cc"/><text x="{X(t)}" y="{Y(t) + 4}" text-anchor="middle" font-size="11">{n}</text>')
            o.append(f'<circle cx="{X("B10")}" cy="{Y("B10")}" r="58" fill="#2b3a6b" opacity=".82"/><text x="{X("B10")}" y="{Y("B10") + 5}" fill="#fff" text-anchor="middle">470 µF</text><text x="{X("B9")}" y="{Y("B9") - 6}" fill="#fff" text-anchor="middle" font-weight="600">−</text><text x="{X("B11")}" y="{Y("B11") + 14}" fill="#fff" text-anchor="middle" font-weight="600">+</text>')
            for _, d, _ in FILS:
                for reseau, t in d.items(): o.append(f'<circle cx="{X(t)}" cy="{Y(t)}" r="8" fill="{COULEUR[reseau]}"/>')
        return f'<figure><svg viewBox="0 0 {6 * P + 90} {12 * P + 80}">{"".join(o)}</svg><figcaption>{"Dessous, côté soudures. C’est la même carte, retournée : A est à droite." if dessous else "Dessus, côté composants. Les pastilles de couleur reçoivent un fil."}</figcaption></figure>'
    puces = "".join(f'<span><i style="background:{c}"></i>{n}</span>' for n, c in COULEUR.items())
    lignes = "".join(f"<tr><td>{n}</td><td>{', '.join(f'<b>{t}</b> ({r})' for r, t in d.items())}</td><td>{note}</td></tr>" for n, d, note in FILS)
    return f'<div class="carte">{vue(False)}{vue(True)}</div><p class="puces">{puces}</p>', f"<table class='serre'><tr><th>Vers</th><th>Trou</th><th></th></tr>{lignes}</table>"


# ───────────── Les fils, ensemble par ensemble ─────────────
CONNECTEURS = [("Le visage", ["Écrans", "Micro"], ["5 V, pour le nez", "DIN du nez (de la petite carte, B3)", "DOUT du nez (vers le ventre)"]), ("La calotte", ["Touche de la tête"], []),
               ("Le plateau", ["Capteur de l'oreille gauche", "Capteur de l'oreille droite", "Lecteur de badges"], []), ("Le ventre", ["Ampli et haut-parleur", "Radar de présence"], ["DIN du ventre (du nez)", "DOUT du ventre (vers l'anneau)"])]
def connecteurs():
    rows = ""
    for nom, modules, plus in CONNECTEURS:
        fils = []
        for c in CABLES:
            if c["module"] in modules:
                v = MOT.get(c["va à"], c["va à"])
                mot = v if v in ("5 V", "3V3", "GND") else f'{v} ({c["broche du module"].split(" (")[0]})'
                if mot not in fils and not (v.startswith("GPIO") and any(f.startswith(v + " ") for f in fils)): fils.append(mot)
        fils += plus
        rows += f"<tr><td><b>{nom}</b></td><td>{len(fils)}</td><td>{', '.join(fils)}</td></tr>"
    return f"<table><tr><th>Ensemble</th><th>Fils</th><th>Lesquels</th></tr>{rows}</table>"


# ───────────── Les pièces imprimées ─────────────
PLATEAUX = {"2": "chassis plateau-capteurs support-ventre rehausse-lecteur axe-oreille clip-axe roue-oreille roue-moteur", "3": "corps", "4": "socle calotte", "5": "oreille coeur-oreille queue pastille-oreille", "6": "anneau-lumineux nez oeil-simple",
            "7a": "visage-deux-ecrans cadre-ecrans", "7b": "visage-un-ecran", "7c": "visage-simple"}
def combien(cle): return max(sum(p["cle"] == cle and p["module"] in ("", m, *(x for x in ("son", "badges", "presence", "capteurs", "micro"))) for p in DATA["pieces"]) for m in ("ecrans2", "ecran1", "ecran0"))
def tenue():
    """Ce qui tient chaque pièce et chaque composant, d'un coup d'œil."""
    vus, rows = set(), ""
    for cle in [c for cs in PLATEAUX.values() for c in cs.split()] + list(FICHES):
        f = FORMES[cle]
        if "tient" not in f or f["nom"] in vus: continue
        vus.add(f["nom"]); rows += f"<tr><td><b>{f['nom']}</b></td><td>{f['tient'][0].upper() + f['tient'][1:]}</td></tr>"
    return f'<table class="serre"><tr><th>Pièce</th><th>Ce qui la tient</th></tr>{rows}</table>'
def planche():
    out = ""
    for plateau, cles in PLATEAUX.items():
        for cle in cles.split(): out += f'<figure><img src="file://{ICI}/images/piece-{cle}.jpg"><figcaption><b>{FORMES[cle]["nom"]}</b><br>{combien(cle)} × · plateau {plateau}</figcaption></figure>'
    return f'<div class="planche">{out}</div>'


# ───────────── Les étapes ─────────────
ARRIVE = {"axe gauche": "L'axe gauche, prêt", "axe droit": "L'axe droit, prêt", "plateau": "Le plateau et ses capteurs", "mecanique": "Le châssis équipé", "ventre": "Le support du ventre équipé", "coque": "Le corps, prêt", "visage": "Le visage, prêt", "calotte": "La calotte, prête", "oreille gauche": "", "oreille droite": ""}
OUTILS = {1: "Colle", 2: "Tournevis", 3: "", 4: "", 5: "Mousse adhésive, pince coupante", 6: "Fer à souder, gaine thermorétractable, pince coupante", 7: "Fer à souder, multimètre, mousse adhésive", 8: "Fer à souder, colle", 9: "Tournevis", 10: "Fer à souder, mousse adhésive, pince coupante", 11: "Fer à souder, colle époxy, colle",
          12: "Ciseaux, fer à souder", 13: "Tournevis", 14: "Fer à souder, mousse adhésive, pince coupante", 15: "Tournevis", 16: "Tournevis", 17: "Colle", 18: "Colle", 19: "Colle, fer à souder", 20: "Fer à souder, colle", 21: "Tournevis", 22: "Tournevis", 23: "", 24: "", 25: ""}
PARTIES = {1: "La mécanique", 11: "Le socle", 16: "La coque", 21: "L'assemblage final"}


def pieces_de(n, yeux="ecrans2"):
    la = [p for p in DATA["pieces"] if p["etape"] == n and (not p["module"].startswith("ecran") or p["module"] == yeux)]
    compte = collections.Counter("collier" if p["cle"].startswith("collier") else p["cle"] for p in la)
    return compte


def vignettes(n, yeux="ecrans2"):
    out = ""
    for cle, k in pieces_de(n, yeux).items():
        if cle == "collier": cle = "collier-esp-31"
        f = FORMES[cle]
        out += f'<figure><img src="file://{ICI}/images/{"composant" if "taille" in f else "piece"}-{cle}.jpg"><figcaption><b>{k} ×</b> {f["nom"]}</figcaption></figure>'
    for nom, e in DATA["ensembles"].items():
        if e["etape"] == n and ARRIVE[nom]: out += f'<figure><img src="file://{ICI}/images/etape-{max(p["etape"] for p in DATA["pieces"] if p["ensemble"] == nom and p["etape"] <= n) if nom != "mecanique" else 10}-fini.jpg"><figcaption>{ARRIVE[nom]}</figcaption></figure>'
    return f'<div class="vignettes">{out}</div>'


def etape(n):
    e = ETAPES[n - 1]
    partie = f'<p class="partie">{PARTIES[max(k for k in PARTIES if k <= n)]}</p>'
    gestes = "".join(f"<li>{gras(g)}</li>" for g in e["gestes"])
    outil = f'<p class="outils"><b>Outils</b> {OUTILS[n]}</p>' if OUTILS[n] else ""
    return f'''<section class="etape" id="etape-{n}"><header><span class="num">{n}</span><div>{partie}<h2>{e["titre"]}</h2></div></header>
<img class="scene" src="file://{ICI}/images/etape-{n}.jpg">
<div class="rang"><div><p class="sort">À sortir</p>{vignettes(n)}</div><figure><p class="sort">Résultat</p><img src="file://{ICI}/images/etape-{n}-fini.jpg"></figure></div><div class="deux"><ol>{gestes}</ol><div><p class="note">{gras(e["note"])}</p>{outil}</div></div></section>'''


def variantes():
    out = ""
    for y, nom in (("1", "Un seul écran large"), ("0", "Sans écran")):
        v = DATA["variantes"][y]
        e = v["18"]
        suite = f'<p>{gras(" ".join(v["19"]["gestes"]))} {gras(v["19"]["note"])}</p>' if "19" in v else ""
        out += f'<div class="variante"><img src="file://{ICI}/images/etape-18-yeux-{y}.jpg"><div><h3>{nom}</h3><ol>{"".join(f"<li>{gras(g)}</li>" for g in e["gestes"])}</ol><p class="note">{gras(e["note"])}</p>{suite}</div></div>'
    return out


def en_markdown():
    """Les mêmes étapes, pour GitHub."""
    out = ["# Monter Luno, étape par étape", "", f"Écrit par `livre.py` à partir de `../3d/montage.py` : ne le change pas à la main. Les mêmes étapes, animées : [la vue 3D]({VUE}), « Montage ».", ""]
    for n, e in enumerate(ETAPES, 1):
        il_faut = ", ".join(f'{k} × {"collier de serrage" if c == "collier" else FORMES[c]["nom"]}' for c, k in pieces_de(n).items())
        out += [f"## {n}. {e['titre']}", "", f"![Étape {n}](images/etape-{n}.jpg)", "", *([f"*Il faut : {il_faut}.*", ""] if il_faut else []), *[f"{i}. {g}" for i, g in enumerate(e["gestes"], 1)], "", f"> {e['note']}", ""]
    (ICI / "MONTAGE.md").write_text("\n".join(out))


# ───────────── Le livre ─────────────
def typo(h):
    """Apostrophes et espaces à la française, sauf dans le code et le style."""
    parts = re.split(r"(<style>.*?</style>|<pre>.*?</pre>|<code>.*?</code>|<[^>]+>)", h, flags=re.S)
    return "".join(p if p.startswith("<") else re.sub(r" ([:;!?»%])", "\u00a0\\1", re.sub(r"(\d) (€|mm|V|A|µF|Ω|cm|g|h)\b", "\\1\u00a0\\2", p.replace("'", "’").replace(" €", "\u00a0€").replace("« ", "«\u00a0"))) for p in parts)


def livre(pages):
    carte, fils = petite_carte()
    chapitres, corps = [], []
    def chapitre(ident, titre, contenu, intro="", suite=""):
        chapitres.append((ident, titre)), corps.append(f'<section class="chapitre {suite}" id="{ident}"><h1>{titre}</h1>{f"<p class=intro>{intro}</p>" if intro else ""}{contenu}</section>')
    verifie = md(re.search(r"(^> \*\*Ce qui est vérifié.*?)(?=^## )", README, re.S | re.M)[1])
    s2, s5 = section(2), section(5)
    regles, ordre = re.search(r"(\*\*Trois règles.*?)(?=Dans cet ordre)(.*?)(?=### )", s5, re.S).groups()
    chapitre("avant", "Avant de commencer", f"""
<div class="cols"><div><h3>Comment lire ce livre</h3><p>Chaque étape tient sur une page. La grande image montre les pièces juste avant de les poser. Les <b class="rouge">pointillés rouges</b> montrent leur chemin. La petite image montre le résultat.</p><p>Sous l'image, tu trouves les pièces à sortir pour cette étape, puis les gestes dans l'ordre, puis ce qu'il faut savoir avant de continuer.</p>
<p>Les mêmes étapes existent <a href="{VUE}">en 3D</a> : choisis « Montage », et fais tourner la scène avec le doigt.</p></div>
<div><h3>Les outils</h3><ul><li>un fer à souder et de l'étain</li><li>un multimètre</li><li>un pied à coulisse</li><li>un tournevis ou une clé pour chaque vis M3</li><li>une pince coupante, des ciseaux</li><li>de la gaine thermorétractable</li><li>une colle pour plastique, de la mousse adhésive double face</li><li>une imprimante 3D, avec un plateau de 180 mm au moins</li></ul></div></div>
<div class="alerte"><h3>Ta sécurité</h3><ul><li>Un fer à souder dépasse 300 °C. Aère la pièce et pose-le toujours sur son support.</li><li>Les aimants et les petites pièces sont dangereux s'ils sont avalés. Garde-les loin des enfants et des animaux.</li><li>Débranche Luno avant de toucher à un fil.</li><li>Ne le laisse pas branché sans surveillance les premiers jours.</li></ul></div>{verifie}""")
    chapitre("modules", "Choisir ses modules", f'<img class="grande" src="file://{LUNO}/images/eclate.jpg"><p class="legende-image">Toutes les pièces de Luno. Aucune ne traverse une autre en se démontant : c’est vérifié par calcul.</p>' + md(section(1)))
    chapitre("composants", "Les composants", "".join(fiche(k) for k in FICHES), "Chaque composant, modélisé à sa taille, avec ses broches et l’endroit où elles vont. La dernière ligne de chaque fiche dit ce qui vient d’une page publiée. Quand l’ordre des broches diffère sur ta carte, **les noms imprimés sur la carte ont raison**.".replace("**les", "<b>les").replace("raison**", "raison</b>"))
    chapitre("pieces", "Les pièces à imprimer", planche() + '<div class="saut"></div>' + md(s2), "Les pièces imprimées, leur nombre et leur plateau dans le fichier pour la Bambu Lab H2D.")
    chapitre("programme", "Le programme", md(section(3)) + "<h2>Premiers réglages</h2>" + md(section(4)))
    chapitre("cablage", "Le câblage", md(regles) + f'<h2>Le plan de l’ESP32</h2><p>Vu de face, antenne en haut. Une broche sans texte reste libre.</p>{brochage()}'
             + f'<h2 class="saut">La petite carte d’alimentation</h2><p>C’est la seule carte que tu fabriques. Coupe une plaque à trous de 7 × 13 trous. Soude d’abord la puce, puis les ponts en fil nu du dessous, puis le condensateur, puis les fils.</p><p class="note">Avant de la brancher, mesure au multimètre : aucun contact entre 5V et GND, ni entre 3V3 et GND, ni entre 5V et 3V3.</p>{carte}{fils}'
             + f'<h2 class="saut">Les fils, ensemble par ensemble</h2><p>Mets un connecteur sur chacun de ces quatre groupes : tu pourras retirer le visage, la calotte, le plateau ou le ventre sans rien dessouder. Compte 25 cm de fil vers le visage et la calotte, pour pouvoir les poser à côté de Luno, et 15 cm ailleurs.</p>{connecteurs()}<p>Le signal des lumières suit un seul chemin : petite carte, nez, ventre, anneau. Sans écran, les deux yeux viennent après l’anneau.</p>'
             + "<h2>Essayer sur la table</h2>" + md(ordre) + md("### Ce que tout cela consomme" + s5.split("### Ce que tout cela consomme")[1]) + f'<div class="schema"><img src="file://{LUNO}/cablage/schema.png"></div>')
    chapitre("montage", "Le montage", f"""<p class="intro">Vingt-cinq étapes, en quatre parties. Chaque ensemble se prépare à part sur la table, puis rejoint les autres.</p><ol class="liste">{"".join(f'<li><a href="#etape-{n}">{e["titre"]}</a></li>' for n, e in enumerate(ETAPES, 1))}</ol><p class="note">Ordre important : essaie tout à l’étape 15, avant de fermer le corps. Après, il faut retirer les oreilles et quatre vis pour revenir à l’ESP32.</p><h2 class="saut">Ce qui tient chaque pièce</h2><p>Certaines pièces ont l’air seulement posées pendant le montage. Voici ce qui les tient à la fin.</p>{tenue()}""")
    for n in range(1, 26): corps.append(etape(n))
    corps.append(f'<section class="chapitre"><h2>Les deux autres visages</h2><p>Aux étapes 17 à 19, seul le visage change. Le nez, les aimants et le micro se posent de la même façon.</p>{variantes()}<h2>Rouvrir Luno</h2>{md(re.sub("^.", lambda m: m[0].upper(), re.search(r"[*][*]Pour rouvrir[*][*] : (.*)", section(6))[1]))}</section>')
    chapitre("etalonner", "Étalonner les oreilles", md(section(7)))
    chapitre("vivre", "Vivre avec Luno", md(section(8)), suite="suite")
    chapitre("depanner", "Si quelque chose ne va pas", md(section(9)))
    chapitre("ajouter", "Lui ajouter des choses", md(section(10)))
    chapitre("acheter", "La liste du matériel", md(MATERIEL.split("\n", 1)[1]))
    chapitre("bidouiller", "Pour bidouiller", md(section(11)))
    sommaire = "".join(f'<li><a href="#{i}"><span>{t}</span><i></i><b>{pages.get(i, "")}</b></a></li>' for i, t in chapitres)
    css = (ICI / "livre.css").read_text().replace("url(polices/", f"url(file://{ICI}/polices/")
    return typo(f'''<!doctype html><html lang="fr"><meta charset="utf-8"><title>Luno, le livre de montage</title><style>{css}</style>
<section class="couverture"><img src="file://{ICI}/images/couverture.jpg"><div><h1>Luno</h1><p>Le livre de montage</p></div><p class="bas">Un lapin connecté à imprimer, à souder et à programmer</p></section>
<section class="chapitre sommaire"><h1>Sommaire</h1><ol>{sommaire}</ol></section>{"".join(corps)}</html>''')


def imprime(h, pdf):
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f: f.write(h)
    js = f"const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch(),p=await b.newPage();await p.goto('file://{f.name}');await p.evaluate(()=>document.fonts.ready);await p.pdf({{path:{json.dumps(str(pdf))},preferCSSPageSize:true,printBackground:true,outline:true,tagged:true}});await b.close()}})()"
    subprocess.run(["node", "-e", js], check=True)


if __name__ == "__main__":
    pdf = pathlib.Path(sys.argv[1]).resolve()
    en_markdown()
    imprime(livre({}), pdf)                                                      # une première fois, pour connaître les pages du sommaire
    lu = PdfReader(pdf)
    pages = {k.lstrip("/"): lu.get_destination_page_number(d) + 1 for k, d in lu.named_destinations.items()}
    imprime(livre(pages), pdf)
    print(len(PdfReader(pdf).pages), "pages,", pdf.stat().st_size // 1000, "Ko")
