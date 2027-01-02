#!/usr/bin/env python3
"""Le montage de Luno, étape par étape : où va chaque pièce, dans quel ordre et par quel chemin.

    python3 montage.py         # vérifie que rien ne se traverse, puis écrit ../simulation/corps.json

La vue 3D et le livre (../guide) lisent tous deux ce fichier : une étape se change ici, une seule fois.
"""
import base64, json, math, pathlib, sys

import numpy as np

from composants import *

X, Y, Z = np.eye(3)
def pose(vers_x, vers_z, a):
    """Où vont les axes x et z d'un composant, et où va son origine."""
    return np.column_stack([vers_x, np.cross(vers_z, vers_x), vers_z, a]).astype(float)
FIXE, DROITE = np.eye(4)[:3], np.diag([-1.0, 1, 1, 1])[:3]                          # une pièce imprimée est dessinée en place ; son double est à droite
g_d = lambda m, side: np.diag([side, 1, 1]) @ m if side < 0 else m                  # même place, de l'autre côté
def autre(m):
    """Le même composant de l'autre côté : il tourne d'un demi-tour, il ne se reflète pas."""
    return np.diag([-1.0, -1, 1]) @ m
T = math.radians(19)
SOUS = pose(X, np.array([0, math.sin(T), -math.cos(T)]), np.array([0, -27, 145.5]) - .1 * np.array([0, -math.sin(T), math.cos(T)]))   # la touche, plaquée sous la calotte

# ───────────── Les formes ─────────────
FORMES, NOMS = {}, {}
def imprimee(cle, aspect, nom, forme=None):
    FORMES[cle], NOMS[cle] = [(aspect, forme or PARTS[cle][0]())], nom
def composant(cle, c): FORMES[cle], NOMS[cle] = c.formes, c.nom; COMPOSANTS[cle] = c
COMPOSANTS = {}

for cle, aspect, nom in (("corps", "corps", "Corps"), ("calotte", "corps", "Calotte"), ("socle", "corps", "Socle"), ("anneau-lumineux", "halo", "Anneau lumineux"), ("chassis", "interne", "Châssis"),
                         ("plateau-capteurs", "interne", "Plateau des capteurs"), ("support-ventre", "interne", "Support du ventre"), ("rehausse-lecteur", "interne", "Rehausse du lecteur"), ("queue", "accent", "Queue"),
                         ("nez", "nez", "Nez"), ("visage-deux-ecrans", "noir", "Visage deux écrans"), ("cadre-ecrans", "noir", "Cadre des écrans"), ("visage-un-ecran", "noir", "Visage un écran"), ("visage-simple", "noir", "Visage sans écran"),
                         ("oeil-simple", "oeil", "Œil lumineux"), ("coeur-oreille", "accent", "Cœur de l'oreille"), ("pastille-oreille", "accent", "Cache-vis"), ("oreille", "corps", "Oreille"),
                         ("axe-oreille", "interne", "Axe d'oreille"), ("clip-axe", "interne", "Clip d'axe"), ("roue-oreille", "engrenage", "Roue d'oreille"), ("roue-moteur", "engrenage", "Roue du moteur")):
    imprimee(cle, aspect, nom)
for cle, faire in CARTES.items(): composant(cle, faire())
for cle, c in (("aimant-diametral", aimant_diametral()), ("aimant", aimant()), ("ecrou", ecrou()), ("joint", joint()), ("ecran-large", ecran_large()), ("lumiere", ruban(1)),
               ("vis-8", vis(8, "fraisée")), ("vis-10f", vis(10, "fraisée")), ("vis-10", vis(10)), ("vis-16", vis(16)), ("vis-20", vis(20)), ("vis-30", vis(30))):
    composant(cle, c)


def anneau_de_lumieres(glisse=0.0):
    """Douze lumières d'un seul tenant, enroulées autour de la petite paroi du socle."""
    line = squircle(39.5 + .25, 34 + .25, count=2000)
    line = np.roll(line, -int(np.argmin(np.hypot(line[:, 0], line[:, 1] + 34))) - 1000, 0)                       # commence à l'arrière, l'avant est au milieu
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    front, L = s[1000], 50 / 3
    at = lambda d: np.array([np.interp(front + glisse + d, s, line[:, k]) for k in (0, 1)])
    out = ruban(1)
    def bande(a, b, e0, e1, h0, h1):
        d = np.linspace(a, b, max(2, int((b - a) / 1.2)))
        p = [at(v) for v in d]
        n = [(lambda t: np.array([t[1], -t[0]]) / np.hypot(*t))(at(v + .2) - at(v - .2)) for v in d]
        poly = [q + m * e0 for q, m in zip(p, n)] + [q + m * e1 for q, m in zip(reversed(p), reversed(n))]
        c = CrossSection([np.array(poly)])
        return Manifold.extrude(c if c.area() > 0 else CrossSection([np.array(poly[::-1])]), h1 - h0).translate([0, 0, h0])
    sens = 1 if np.dot(at(.2) - at(-.2), [1, 0]) > 0 else -1
    rows = [("#f4f1ea", [bande(-6 * L, 6 * L, 0, .35, 3.05, 13.05)])]
    leds = [(i - 5.5) * L for i in range(12)]
    rows.append((BLANC, [bande(d - 2.5, d + 2.5, .35, 1.95, 5.4, 10.4) for d in leds])), rows.append(("#e9d48a", [bande(d - 1.6, d + 1.6, 1.9, 2.0, 6.3, 9.5) for d in leds]))
    rows.append((OR, [bande(d + s_ * L / 2 - .9, d + s_ * L / 2 + .9, .3, .42, z - 1, z + 1) for d in leds for s_ in (-1, 1) for z in (4.6, 7.9, 11.2)]))
    out.formes, out.nom = [(c, total(m)) for c, m in rows], "Anneau de douze lumières"
    out.textes, out.broches, out.taille = [], [], "20 cm de ruban WS2812B"
    assert sens, "le ruban n'a pas de sens"
    return out
composant("ruban-anneau", anneau_de_lumieres(-5))          # un peu tourné : aucune lumière ne tombe sur un plot du socle

# ───────────── Les ensembles : chacun se monte à part, puis rejoint son parent ─────────────
# nom : (parent, étape où il rejoint, chemin de sortie). Un chemin se lit depuis la place finale : premier arrêt, deuxième arrêt…
# Le montage pas à pas s'arrête après `COURT` arrêts ; les suivants ne servent qu'à ranger les pièces de la vue démontée.
COURT = {"coque": 1, "ventre": 2}
PRES = {10: .3, 13: .4, 23: .6}          # et à ces étapes, tout part de plus près : une fraction du chemin
ENSEMBLES = {
    "socle": (None, 0, []),
    "mecanique": ("socle", 13, [(0, 0, 150)]),
    "axe gauche": ("mecanique", 3, [(62, 0, 0)]), "axe droit": ("mecanique", 3, [(-62, 0, 0)]),
    "plateau": ("mecanique", 9, [(0, 0, 44)]),
    "ventre": ("socle", 15, [(0, 0, 3), (0, -70, 3), (0, -95, 60)]),
    "coque": ("socle", 21, [(0, 0, 150), (255, 0, 150), (255, 0, 70)]),
    "visage": ("coque", 23, [(0, -150, 0)]),
    "calotte": ("coque", 24, [(0, 0, 70)]),
    "oreille gauche": ("coque", 22, [(48, 0, 0)]), "oreille droite": ("coque", 22, [(-48, 0, 0)]),
}
PIECES = []
def serre(cle, ensemble, etape, tenu, axe, a, points, tete, module=""):
    """Un collier, tendu autour de la dernière pièce posée qui s'appelle `tenu`."""
    p = [p for p in PIECES if p["cle"] == tenu][-1]
    nom = f"collier-{cle}"
    composant(nom, collier([m.transform(p["m"]) for _, m in FORMES[tenu]], axe, a, points, tete))
    piece(nom, ensemble, etape, module=module, fixe=True)
def piece(cle, ensemble, etape, *chemin, m=FIXE, rang=0, module="", pivot="", fixe=False):
    """`rang` : dans une même étape, le 1 attend que le 0 soit en place. `fixe` : un collier de serrage ne se retire qu'en le coupant, il apparaît à sa place."""
    PIECES.append(dict(cle=cle, ensemble=ensemble, etape=etape, chemin=[list(map(float, c)) for c in chemin], m=m, rang=rang, module=module, pivot=pivot, fixe=fixe))

RETENUE = B * radius(36.0) - WALL if "radius" in globals() else 51.0                                               # l'intérieur de la paroi, derrière la queue
for s, cote, axe_ in ((1, "gauche", "axe gauche"), (-1, "droite", "axe droit")):
    miroir, tour, o = FIXE if s > 0 else DROITE, (lambda m: m) if s > 0 else autre, "oreille " + cote
    # 1. Les axes
    piece("axe-oreille", axe_, 1, m=miroir, pivot=o)
    piece("aimant-diametral", axe_, 1, (-14 * s, 0, 0), m=tour(pose(Y, X, [SHAFT_IN, 0, EAR_Z])), module="capteurs", pivot=o)
    piece("joint", axe_, 1, (-6 * s, 0, 0), m=tour(pose(Y, X, [GEAR_X + 10.6, 0, EAR_Z])), pivot=o)
    piece("roue-oreille", axe_, 1, (-21 * s, 0, 0), m=miroir, pivot=o, rang=1)
    # 2. Les moteurs
    z = MOTOR_Z - MOTOR_OFFSET
    piece("moteur", "mecanique", 2, (0, -75, 0), m=tour(pose(Y, X, [PLATE - 3, 0, z])))
    for y in (-1, 1):
        piece("vis-10", "mecanique", 2, (16 * s, 0, 0), rang=2, m=tour(pose(Y, X, [PLATE, y * MOTOR_EARS / 2, z])))
        piece("ecrou", "mecanique", 2, (-5 * s, 0, 0), (-5 * s, 0, -32), rang=1, m=tour(pose(Y, X, [PLATE - 4 - 2.4, y * MOTOR_EARS / 2, z])))
    # 3. Les axes dans le châssis ; 4. les roues des moteurs ; 5. les cartes des moteurs
    piece("clip-axe", "mecanique", 3, (0, 0, 22), rang=1, m=miroir)
    piece("roue-moteur", "mecanique", 4, (30 * s, 0, 0), m=miroir, pivot="moteur " + cote)
    piece("uln2003", "mecanique", 5, (48 * s, 0, 0), m=tour(pose(-Z, X, [PLATE + 1.25, 0, 43.7])))
    for k, y in enumerate((-15.95, 14.05)): serre(f"{cote}-{k}", "mecanique", 5, "uln2003", 1, y, [(h, s * x) for h in (24.4, 63) for x in (PLATE - 3, PLATE)], (-1, s * .8))
    # 8. Les capteurs
    piece("as5600", "plateau", 8, (20 * s, 0, 0), m=tour(pose(Y, X, [1.25, 0, EAR_Z])), module="capteurs")
    # 22 et 25. Les oreilles
    piece("oreille", o, 22, m=miroir, pivot=o)
    piece("coeur-oreille", o, 22, m=miroir, pivot=o)
    piece("vis-30", o, 22, (34 * s, 0, 0), rang=1, m=tour(pose(Y, X, [EAR_IN + EAR_THICK - 5.4, 0, EAR_Z])), pivot=o)
    piece("pastille-oreille", o, 25, (48 * s, 0, 0), m=miroir, pivot=o)

piece("chassis", "mecanique", 2)
piece("esp32", "mecanique", 6, (0, 62, 0), m=pose(-X, Y, [-9.8, 33.55, 46.6]))
for z in (31.2, 57.2): serre(f"esp-{z:.0f}", "mecanique", 6, "esp32", 2, z, [(x, 22) for x in (-24, 4.15)], (-1, .5))
piece("petite-carte", "mecanique", 7, (0, 62, 0), m=pose(-X, Y, [15.8, 27.0, 45]))
serre("alim", "mecanique", 7, "petite-carte", 0, 13.2, [(22, 25.95), (22, 64.05), (25, 25.95), (25, 64.05)], (1, 1))
piece("plateau-capteurs", "plateau", 8)
for x in (-1, 1):
    for y in (-16, 18): piece("vis-10", "mecanique", 9, (0, 0, 64), rang=1, m=pose(X, Z, [x * (PLATE - 6), y, 131 + TAB]))
piece("rehausse-lecteur", "mecanique", 9, (0, 0, 54), module="badges")
piece("pn532", "mecanique", 10, (0, 0, 110), m=pose(-X, Z, [0, 2.5, 139.1]), module="badges")
serre("badges", "mecanique", 10, "pn532", 1, 1, [(134.4, x) for x in (-21.05, 21.05)], (.3, 1), module="badges")
piece("socle", "socle", 11)
piece("haut-parleur", "socle", 11, (0, 0, 32), m=pose(X, Z, [0, 0, 3.05]), module="son")
piece("prise", "socle", 11, (0, -2.6, 0), (0, -2.6, 24), m=pose(-X, Z, [SOCKET_X, 36.4, 5.2]))
piece("ruban-anneau", "socle", 12, (0, 0, 62))
piece("anneau-lumineux", "socle", 12, (0, 0, 84), rang=1)
for x in (-1, 1):
    for y in (-14, 16): piece("vis-10f", "socle", 13, (0, 0, -26), rang=1, m=pose(X, -Z, [x * 31, y, 0]))
    piece("vis-16", "socle", 15, (0, 0, -32), rang=1, m=pose(X, -Z, [x * 22, -26, 3]))
    for y in (-1, 1): piece("vis-20", "socle", 21, (0, 0, -36), rang=1, m=pose(X, -Z, [x * BOSS[0], y * BOSS[1], 3]))
piece("support-ventre", "ventre", 14)
for x in (22, 0, -22): piece("lumiere", "ventre", 14, (0, -24, 0), m=pose(-X, -Y, [x, -40, 48]))
piece("max98357", "ventre", 14, (0, 32, 0), m=pose(-X, Y, [-13, -37.5, 28.9]), module="son")
for z in (20.95, 36.95): serre(f"ampli-{z:.0f}", "ventre", 14, "max98357", 2, z, [(x, y) for x in (-24.85, -1.15) for y in (-40, -37.6)], (-.3, 1), module="son")
piece("ld2410c", "ventre", 14, (0, 32, 0), m=pose(-X, Y, [17, -37.5, 30]), module="presence")
# 16. Le corps
piece("corps", "coque", 16)
for x, z in CORNERS: piece("vis-8", "coque", 16, (0, -20, 0), m=pose(X, -Y, [x, FACE_Y + 3.5, z]))
for x, y in CROWN: piece("vis-8", "coque", 16, (0, 0, 20), m=pose(X, Z, [x, y, SEAM]))
piece("queue", "coque", 16, (0, 40, 0))
piece("vis-10", "coque", 16, (0, -18, 0), rang=1, m=pose(X, -Y, [0, RETENUE, 36]))
# 17 à 19. Les trois visages
DOS = FACE_Y + 3.5
for cle, yeux in (("visage-deux-ecrans", "ecrans2"), ("visage-un-ecran", "ecran1"), ("visage-simple", "ecran0")):
    piece(cle, "visage", 17, module=yeux)
    piece("nez", "visage", 17, (0, 22, 0), m=FIXE if yeux != "ecrans2" else pose(X, Z, [0, CARD_Y - FACE_Y - 3.4, 0]), module=yeux)
    piece("lumiere", "visage", 19, (0, 92 if yeux == "ecrans2" else 66, 0), m=pose(-Z, -Y, [0, DOS + .45 if yeux == "ecrans2" else DOS + 2.45, FACE_Z + NOSE - .5]), module=yeux)
for s in (1, -1):
    piece("ecran", "visage", 18, (0, 46, 0), m=pose(X, -Y, [s * EYE_X, LENS - .1, FACE_Z]), module="ecrans2")
    piece("oeil-simple", "visage", 18, (0, 30, 0), m=pose(X, Z, [s * EYE_X, 0, 0]), module="ecran0")
    piece("lumiere", "visage", 19, (0, 66, 0), m=pose(-Z, -Y, [s * EYE_X, DOS + 2.45, FACE_Z]), module="ecran0")
piece("cadre-ecrans", "visage", 18, (0, 72, 0), rang=1, module="ecrans2")
piece("ecran-large", "visage", 18, (0, 36, 0), m=pose(X, -Y, [0, DOS + 1.5, FACE_Z]), module="ecran1")
for x, z in MAGNETS: piece("aimant", "visage", 19, (0, 84, 0), m=pose(X, Y, [x, DOS - 2, z]))
piece("inmp441", "visage", 19, (0, 92, 0), m=pose(-X, Y, [0, DOS - .95, FACE_Z + 21.5]), module="micro")
# 20. La calotte
piece("calotte", "calotte", 20)
piece("ttp223", "calotte", 20, (0, 0, -30), m=SOUS)
for x, y in CROWN: piece("aimant", "calotte", 20, (0, 0, -18), m=pose(X, Z, [x, y, SEAM + .2]))
PIECES.sort(key=lambda p: p["etape"])

# ───────────── Les étapes ─────────────
# titre, ce qu'on montre, angle de vue (lacet, tangage), gestes, à savoir
VIS_ACIER = "Il faut des vis en **acier** : l'inox n'est presque pas attiré par un aimant."
ETAPES = [
    ("Les axes des oreilles", "axe gauche", (-.55, .25), ["Colle l'aimant diamétral au bout de l'axe, au ras du plastique.", "Passe le joint torique dans la gorge de la roue de 20 dents.", "Enfile la roue sur l'axe, son moyeu fendu vers la collerette de l'axe.", "Recommence pour la deuxième oreille."],
     "La roue doit tourner sur l'axe **en forçant un peu** : c'est l'embrayage. Trop libre ? Un joint plus serré, ou deux tours de ruban adhésif sous le joint. Avant de coller l'aimant, vérifie sur la page de Luno que le capteur le voit."),
    ("Les moteurs", "mecanique", (.6, .2), ["Glisse chaque moteur par l'avant du châssis, son axe dans l'encoche et tourné vers l'extérieur.", "Le capot bleu et les fils vont vers le bas.", "Fixe-le avec deux vis M3 × 10 et deux écrous, écrous à l'intérieur."],
     "Serre les quatre vis à moitié, vérifie que l'axe est centré dans l'encoche, puis finis de serrer."),
    ("Les axes dans le châssis", "mecanique", (.6, .3), ["Enfile chaque axe par l'extérieur, l'aimant en premier.", "Pousse le clip dans la rainure de l'axe, par le dessus, à l'intérieur du châssis."],
     "L'axe doit tourner librement entre les doigts et ne plus pouvoir sortir."),
    ("Les roues des moteurs", "mecanique", (.9, .15), ["Pousse la roue de 30 dents sur l'axe de chaque moteur, ses méplats en face des méplats de l'axe.", "Fais un tour complet à la main, doucement, en tenant la roue d'oreille."],
     "Les dents s'engrènent sans point dur. Sinon, desserre le moteur, recentre-le et resserre."),
    ("Les cartes des moteurs", "mecanique", (.85, .15), ["Pose chaque carte ULN2003 sur le flanc du châssis, sur un carré de mousse adhésive, ses LED vers le haut et ses broches IN1 à IN4 vers le bas.", "Passe deux colliers de serrage dans les fentes, autour de la carte.", "Branche le connecteur blanc du moteur : il n'entre que dans un sens."],
     "Ne serre pas les colliers à fond : ils tiennent la carte, ils ne doivent pas la plier."),
    ("L'ESP32", "mecanique", (2.7, .15), ["Soude tes fils au bout des broches de l'ESP32 et isole-les à la gaine thermorétractable. Il n'y a pas la place pour des fiches derrière lui.", "Présente la carte à l'arrière du châssis, l'antenne en haut et les deux prises USB en bas.", "Attache-la avec deux colliers, par les quatre fentes."],
     "L'antenne doit rester devant la fenêtre du châssis, sans fil ni métal autour d'elle."),
    ("La petite carte d'alimentation", "mecanique", (2.6, .15), ["Soude la petite carte d'après le plan de ce livre et contrôle-la au multimètre.", "Pose-la à côté de l'ESP32, sur deux carrés de mousse adhésive.", "Un collier passe par la fente du bas et par la fenêtre du châssis."],
     "La mousse éloigne les soudures du châssis. La puce va en haut, le condensateur en bas."),
    ("Les capteurs d'angle", "plateau", (.6, -.12), ["Soude cinq fils sur chaque AS5600 : VCC, GND, DIR, SCL et SDA. DIR se relie au GND.", "Glisse chaque capteur dans son cadre, la puce vers l'extérieur.", "Un point de colle dans deux coins."],
     "Les deux capteurs sont dos à dos. Chacun regarde l'aimant de son côté."),
    ("Le plateau et la rehausse", "mecanique", (.6, .3), ["Descends le plateau entre les deux axes, capteurs vers le bas.", "Pose la rehausse dessus, ses quatre pattes sur les quatre trous. Sans lecteur de badges, passe-t'en.", "Serre le tout avec quatre vis M3 × 10 : elles traversent la rehausse et le plateau, et se vissent dans le châssis."],
     "Il reste un peu plus d'un millimètre entre chaque aimant et sa puce. S'ils se touchent, l'aimant dépasse de l'axe."),
    ("Le lecteur de badges", "mecanique", (.6, .35), ["Mets l'interrupteur 1 du PN532 sur ON et le 2 sur OFF : c'est le mode I²C.", "Soude quatre fils : GND, VCC, SDA et SCL.", "Pose le lecteur sur les deux piliers de la rehausse, puces vers le haut, avec un peu de mousse adhésive.", "Passe un collier de 15 cm dans les deux piliers et par-dessus la carte, entre la puce et les interrupteurs. Serre sans plier la carte."],
     "Le lecteur est facultatif. Tu peux l'ajouter plus tard : il faut alors ressortir les quatre vis pour glisser la rehausse dessous."),
    ("Le haut-parleur et la prise", "socle", (.5, .55), ["Soude un fil rouge sur VBUS et un fil noir sur GND de la prise USB-C.", "Descends la prise dans son logement, pousse-la vers l'extérieur, cale-la avec un câble branché, puis colle-la.", "Colle le haut-parleur dans sa cuvette, la membrane vers le bas."],
     "Pour la prise, prends une **colle époxy** à deux composants, et mets-en aussi derrière la carte : c'est elle seule qui la retient quand tu branches un câble. Pour le haut-parleur, colle le bord, jamais la membrane."),
    ("L'anneau de lumières", "socle", (.5, .4), ["Coupe douze lumières d'un seul tenant, au milieu des pastilles de cuivre.", "Soude trois fils du côté DIN, puis colle le ruban autour de la petite paroi, lumières vers l'extérieur.", "Pars de la prise, passe devant, et arrête-toi à l'ouverture de l'ESP32.", "Pose l'anneau translucide par-dessus. Il reste libre : c'est le corps qui le bloquera, à l'étape 21."],
     "Les flèches imprimées sur le ruban montrent le sens du signal. Il entre par DIN, à côté de la prise."),
    ("Le châssis sur le socle", "socle", (.6, .2), ["Pose le châssis sur le socle. Les prises de l'ESP32 tombent dans l'ouverture arrière.", "Retourne le tout et visse quatre vis M3 × 10 à tête fraisée, par dessous."],
     "Les têtes doivent être au ras : Luno est posé dessus."),
    ("Le support du ventre", "ventre", (1.15, .3), ["Colle trois lumières devant, d'une seule chaîne. La première est du côté gauche de Luno.", "Attache l'ampli derrière avec deux colliers, son bornier en haut.", "Colle le radar devant sa fenêtre, ses antennes vers l'avant et sa puce vers l'arrière."],
     "Rien de métallique ne doit passer devant le radar."),
    ("Le support sur le socle", "socle", (.6, .15), ["Pose le support devant le châssis, sur ses deux plots.", "Visse deux vis M3 × 16 par dessous."],
     "**Arrête-toi ici et essaie tout.** Le mécanisme est entier et accessible : branche, teste les moteurs, les lumières, le son et les capteurs avant de fermer."),
    ("Préparer le corps", "coque", (.6, .2), ["Visse quatre vis M3 × 8 à tête fraisée dans la niche du visage, et quatre sur le bord du haut. Au ras du plastique.", "Présente la queue à l'arrière et visse-la par l'intérieur avec une vis M3 × 10."],
     VIS_ACIER),
    ("Le nez", "visage", (2.6, .2), ["Pousse le nez dans son trou, par l'arrière du visage.", "Une goutte de colle sur sa collerette."],
     "Essuie tout de suite la colle qui déborde : elle blanchit le plastique."),
    ("Les écrans et leur cadre", "visage", (2.5, .2), ["Retire le film des écrans et essaie-les une dernière fois.", "Pose chaque écran dans son creux, la vitre vers l'avant et **les huit broches en bas**.", "Pousse les quatre picots du cadre dans les trous du visage : il serre les deux écrans.", "Une goutte de colle sur chaque picot, jamais sur un écran."],
     "Le programme retourne l'image, parce que les broches sont en bas. Sur la table, des yeux à l'envers sont donc normaux."),
    ("Les aimants, le micro et la lumière du nez", "visage", (2.5, .2), ["Colle un aimant de 6 × 2 mm dans chacun des quatre creux, au ras du plastique.", "Colle le micro dans son rond, la puce vers l'arrière. Son petit trou tombe en face de celui du visage.", "Colle une lumière derrière le nez, et branche les fiches Dupont sur les broches des écrans."],
     "Les aimants n'ont pas de sens à respecter : ils attirent des vis, pas d'autres aimants."),
    ("Préparer la calotte", "calotte", (.6, -.75), ["Soude trois fils sur la touche TTP223 : GND, VCC et SIG.", "Colle-la bien à plat dans son creux, sous le sommet.", "Colle un aimant de 6 × 2 mm dans chacun des quatre creux du bord."],
     "Aucun vide entre la touche et le plastique, sinon elle sent mal la main."),
    ("Descendre le corps", "socle", (.6, .12), ["Fais passer les fils du visage et de la calotte par les ouvertures.", "Descends le corps bien droit sur le mécanisme.", "Visse quatre vis M3 × 20 par dessous."],
     "Ne force pas. Si le corps s'arrête, un fil ou un collier dépasse."),
    ("Les oreilles", "socle", (.6, .12), ["Emboîte chaque oreille dans le six-pans de son axe, son cœur de couleur vers l'extérieur.", "Serre la vis M3 × 30, sans forcer."],
     "L'oreille doit tourner avec l'axe, sans frotter le corps."),
    ("Le visage", "socle", (.5, .1), ["Branche les fils du visage par la niche et range-les derrière.", "Approche le visage : les aimants le mettent en place tout seuls."],
     "Pour le retirer, tire sur l'encoche du bas avec un ongle."),
    ("La calotte", "socle", (.5, .25), ["Branche les trois fils de la touche.", "Pose la calotte : elle se centre sur le bord et tient par ses aimants."],
     "Ne mets pas la main dessus quand tu branches Luno : la touche se règle à cet instant."),
    ("Étalonner, puis les cache-vis", "socle", (.8, .12), ["Étalonne les oreilles, comme l'explique la page « Étalonner les oreilles ».", "Pousse un cache-vis au centre de chaque oreille, sans colle."],
     "Sans colle, tu pourras le ressortir pour atteindre la vis."),
]
VARIANTES = {  # les mêmes étapes, avec un autre visage
    "1": {18: ("L'écran large", ["Pose l'écran dans son creux, la vitre vers l'avant et les broches en haut.", "Une goutte de colle dans deux coins du circuit, jamais sur la vitre."], "Essaie l'écran une dernière fois avant de coller.")},
    "0": {18: ("Les yeux lumineux", ["Pousse les deux yeux translucides dans leurs fentes, par l'arrière.", "Une goutte de colle sur chaque collerette."], "Ils s'éclairent par derrière, comme le nez."),
          19: ("Les aimants, le micro et les lumières", ["Colle un aimant de 6 × 2 mm dans chacun des quatre creux, au ras du plastique.", "Colle le micro dans son rond, la puce vers l'arrière.", "Colle une lumière derrière le nez et une derrière chaque œil."], "Les deux lumières des yeux sont les dernières de la chaîne, après l'anneau.")},
}


# ───────────── Ce qui tient chaque pièce ─────────────
TIENT = {
    "corps": "quatre vis M3 × 20, par dessous le socle", "calotte": "un rebord qui la centre, et quatre aimants qui attirent quatre vis en acier", "socle": "il porte tout le reste", "anneau-lumineux": "rien avant la fin : le corps le bloque contre le socle",
    "chassis": "quatre vis M3 × 10 fraisées, par dessous le socle", "plateau-capteurs": "quatre vis M3 × 10, dans le haut du châssis", "support-ventre": "deux vis M3 × 16, par dessous le socle", "rehausse-lecteur": "les quatre vis du plateau, qui traversent ses pattes",
    "queue": "une vis M3 × 10, par l'intérieur du corps", "nez": "sa collerette, derrière le visage, et une goutte de colle", "oeil-simple": "sa collerette, derrière le visage, et une goutte de colle",
    "visage-deux-ecrans": "quatre aimants, dans la niche du corps", "visage-un-ecran": "quatre aimants, dans la niche du corps", "visage-simple": "quatre aimants, dans la niche du corps", "cadre-ecrans": "ses quatre picots, enfoncés et collés dans le visage",
    "oreille": "le six-pans de l'axe, et une vis M3 × 30", "coeur-oreille": "imprimé dans l'oreille, ou collé", "pastille-oreille": "il entre en forçant, sans colle", "axe-oreille": "le clip, à l'intérieur du châssis", "clip-axe": "la rainure de l'axe, où il s'enclenche",
    "roue-oreille": "le joint torique et son moyeu fendu, qui serrent l'axe", "roue-moteur": "elle entre en forçant sur les méplats de l'axe du moteur",
    "esp32": "deux colliers de serrage, à l'arrière du châssis", "moteur": "deux vis M3 × 10 et deux écrous chacun", "uln2003": "deux colliers de serrage chacune, sur les flancs du châssis", "petite-carte": "un collier et de la mousse adhésive",
    "as5600": "le cadre du plateau, et un point de colle dans deux coins", "pn532": "un collier autour des deux piliers de la rehausse, et de la mousse adhésive", "haut-parleur": "sa cuvette dans le socle, et de la colle au bord", "prise": "son logement dans le socle, et de la colle époxy",
    "ruban-anneau": "son adhésif, autour de la petite paroi du socle", "lumiere": "son adhésif", "max98357": "deux colliers de serrage, derrière le support du ventre", "ld2410c": "de la mousse adhésive, sur le bord de sa fenêtre",
    "ecran": "serré entre le visage et son cadre", "ecran-large": "son creux, et de la colle dans deux coins", "inmp441": "son creux, et de la colle au bord", "ttp223": "son creux sous la calotte, et de la colle",
    "aimant": "son creux, et de la colle", "aimant-diametral": "le bout creux de l'axe, et de la colle", "joint": "la gorge de la roue d'oreille",
}
assert not (sans := {p["cle"] for p in PIECES} - set(TIENT) - {k for k in FORMES if k.startswith(("vis-", "collier", "ecrou"))}), f"rien ne dit ce qui tient : {sans}"


# ───────────── Vérifier : on démonte tout, à l'envers, et rien ne doit en traverser une autre ─────────────
def trajet(chemin, p):
    """Où en est une pièce sur son chemin : p = 0 en place, p = 1 au bout."""
    if not chemin or p <= 0: return np.zeros(3)
    pts = np.array([[0, 0, 0], *chemin], float)
    d = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    return np.array([np.interp(p * d.sum(), np.concatenate([[0], np.cumsum(d)]), pts[:, k]) for k in range(3)])


RANGS = {e: 1 + max([0] + [p["rang"] for p in PIECES if p["etape"] == e]) for e in range(1, len(ETAPES) + 1)}
def part(etape, rang, tau):
    """Ce qu'il reste à parcourir à une pièce : 1 tant que son tour n'est pas venu, 0 une fois posée."""
    return min(1, max(0, rang + 1 - (tau - etape + 1) * RANGS[etape])) if etape else 0


def decalage(p, tau):
    """Le décalage d'une pièce quand le montage en est à l'étape tau (25 : fini, 0 : tout démonté)."""
    out, e = trajet(p["chemin"], part(p["etape"], p["rang"], tau)), p["ensemble"]
    while e:
        parent, etape, chemin = ENSEMBLES[e]
        out, e = out + trajet(chemin, part(etape, 0, tau)), parent
    return out


PLASTIQUE = {k for k in FORMES if k in PARTS}
def permis(a, b):
    """Ce qui a le droit de se toucher : une vis taille son filet, le joint s'étire, un cœur s'imprime dans l'oreille."""
    duo = {a, b}
    vis_ = {k for k in duo if k.startswith("vis-")}
    if vis_ and (duo - vis_) <= PLASTIQUE | {"ecrou", "moteur"}: return True
    return duo in ({"joint", "roue-oreille"}, {"joint", "axe-oreille"}, {"coeur-oreille", "oreille"}, {"clip-axe", "axe-oreille"}, {"roue-oreille", "axe-oreille"})


def verifie(pas=12):
    plein = {k: total([m for _, m in f]) for k, f in FORMES.items()}
    bad = set()
    for v in [p for p in PIECES if p["cle"].startswith("vis-")]:                 # une vis taille son filet, mais sa tête ne doit rien traverser
        fond = 1.65 if "fraisée" in NOMS[v["cle"]] else 0
        tete = (plein[v["cle"]] ^ box(-9, 9, -9, 9, -fond, 9)).transform(v["m"]) - cyl(1.72, 99).translate([0, 0, -50]).transform(v["m"])
        for q in PIECES:
            if q["cle"] in PLASTIQUE and (k := (tete ^ plein[q["cle"]].transform(q["m"])).volume()) > 1: bad.add((v["cle"], q["cle"])), print(f"étape {v['etape']:5.1f} : la tête de {NOMS[v['cle']]} et {NOMS[q['cle']]} se traversent ({k:.0f} mm³)")
    for yeux in ("ecrans2", "ecran1", "ecran0"):
        la = [p for p in PIECES if not (p["module"].startswith("ecran") and p["module"] != yeux)]
        corps_ = [plein[p["cle"]].transform(p["m"]) for p in la]
        boites = np.array([c.bounding_box() for c in corps_])
        for k in range(len(ETAPES) * pas + 1):
            tau = len(ETAPES) - k / pas
            d = np.array([decalage(p, tau) for p in la])
            if yeux != "ecrans2" and tau < 16.5: break
            lo, hi = boites[:, :3] + d, boites[:, 3:] + d
            for i in range(len(la)):
                for j in np.where((lo[i] < hi[i + 1:]).all(1) & (lo[i + 1:] < hi[i]).all(1))[0] + i + 1:
                    a, b = la[i], la[j]
                    if any(p["fixe"] and tau < p["etape"] for p in (a, b)) or permis(a["cle"], b["cle"]): continue
                    if k and np.allclose(d[i] - d[j], dernier[i] - dernier[j]): continue
                    v = (corps_[i].translate(d[i] - d[j]) ^ corps_[j]).volume()
                    if v > 1.2: bad.add((a["cle"], b["cle"], yeux)), print(f"étape {tau:5.1f} : {NOMS[a['cle']]} et {NOMS[b['cle']]} se traversent ({v:.0f} mm³)")
            dernier = d
    return bad


def ecrit():
    b64 = lambda a: base64.b64encode(a.tobytes()).decode()
    formes = {}
    for cle in sorted({p["cle"] for p in PIECES} | set(CARTES)):
        out = []
        for aspect, m in FORMES[cle]:
            mesh = m.simplify(.012).to_mesh()
            vert, tri = mesh.vert_properties[:, :3], mesh.tri_verts
            assert len(vert) < 65536 and abs(vert).max() < 327, cle
            out.append({"aspect": aspect, "points": b64(np.round(vert * 100).astype("<i2")), "faces": b64(tri.astype("<u2"))})
        formes[cle] = {"nom": NOMS[cle], "mailles": out} | ({"tient": TIENT[cle]} if cle in TIENT else {})
        if cle in COMPOSANTS:
            c = COMPOSANTS[cle]
            formes[cle] |= {"taille": c.taille, "role": c.role, "broches": [[n, *(round(float(v), 2) for v in at)] for n, *at in c.broches]}
            if c.plan: formes[cle] |= {"textes": [[n, *(round(float(v), 2) for v in at)] for n, *at in c.textes], "plan": c.plan}
    pieces = [{**p, "m": [round(float(v), 5) for v in np.asarray(p["m"]).ravel()]} for p in PIECES]
    data = {"formes": formes, "pieces": pieces, "ensembles": {k: dict(parent=a, etape=b, chemin=c, court=COURT.get(k, len(c))) for k, (a, b, c) in ENSEMBLES.items()},
            "etapes": [dict(titre=t, ensemble=e, vue=v, gestes=g, note=n, pres=PRES.get(k, 1)) for k, (t, e, v, g, n) in enumerate(ETAPES, 1)],
            "variantes": {y: {str(k): dict(titre=t, gestes=g, note=n) for k, (t, g, n) in v.items()} for y, v in VARIANTES.items()}}
    target = pathlib.Path(__file__).parent.parent / "simulation" / "corps.json"
    target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('{"cle"', '\n{"cle"').replace('"nom"', '\n"nom"') + "\n")
    print(len(pieces), "pièces,", len(formes), "formes,", target.stat().st_size // 1000, "Ko")


if __name__ == "__main__":
    bad = verifie()
    ecrit()
    print("Rien ne se traverse, du lapin fini au lapin démonté." if not bad else f"À CORRIGER : {len(bad)} paires")
    sys.exit(bool(bad))
