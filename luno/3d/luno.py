#!/usr/bin/env python3
"""Le corps de Luno, pièce par pièce.

    pip install manifold3d numpy
    python3 luno.py            # écrit stl/*.stl et vérifie que tout s'assemble

Cotes en millimètres. x : vers son oreille gauche ; y : vers l'arrière ; z : vers le haut.
Changez les cotes de vos composants dans « À MESURER », relancez, imprimez.
"""
import math, pathlib, struct, sys

import numpy as np
from manifold3d import CrossSection, Manifold

# ───────────── À MESURER sur vos composants, au pied à coulisse ─────────────
MOTOR_AXIS = 5.0        # axe du 28BYJ-48
MOTOR_FLAT = 3.0        # épaisseur de l'axe entre ses deux méplats
MOTOR_OFFSET = 8.0      # de l'axe au centre du moteur
MOTOR_EARS = 35.0       # entre ses deux trous de fixation
MOTOR_DEPTH = 20.0      # sans l'axe
SENSOR = 23.0           # côté de la carte AS5600
MAGNET = (6.0, 2.5)     # diamètre et épaisseur de l'aimant
SPEAKER = (40.0, 20.0)  # diamètre et hauteur
ROUND = (32.4, 38.0)    # écran rond : partie visible, plus grand diamètre du verre ou du circuit
WIDE = (42.7, 22.7, 51.2, 27.3)  # écran large : partie visible, puis circuit
MIC = 14.0              # carte ronde du micro
USB = (9.2, 3.4)        # prise USB-C
# ───────────── Jeux d'impression ─────────────
FIT, SLIDE = 0.15, 0.3  # emmanché ; qui coulisse
SCREW = 2.6             # avant-trou d'une vis M3 qui taille le plastique
# ───────────── La forme ─────────────
A, B, N = 60.0, 54.0, 3.3               # demi-largeur, demi-profondeur, rondeur
FLOOR, WAIST, TOP, M = 14.0, 62.0, 150.0, 3.4
WALL = 2.4
EAR_Z = 112.0
FACE_Z, FACE_A, FACE_B, FACE_Y = 94.0, 44.0, 32.0, -46.0
EYE_X = 20.0
NOSE, EAR_HOLE = -20.0, 13.0
PLATE = 26.0            # face extérieure des flancs du châssis
TEETH = (20, 30)        # oreille, moteur
GEAR_GAP = sum(TEETH) / 2 + 0.15
MOTOR_Z = EAR_Z - GEAR_GAP
BOSS = (36.5, 32.5)     # les quatre vis qui tiennent la coque
SHAFT_IN, SHAFT_OUT = 5.6, 52.0
EAR_IN, EAR_THICK = 61.5, 9.0
SOCKET_X = 18.0         # prise d'alimentation, à l'arrière

cyl = lambda r, h, r2=None, n=72: Manifold.cylinder(h, r, r if r2 is None else r2, n)
def box(x0, x1, y0, y1, z0, z1): return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def along_x(m): return m.rotate([0, 90, 0])       # un cylindre debout devient couché vers +x
def rod_x(r, x0, x1, y=0, z=0, n=72): return along_x(cyl(r, x1 - x0, n=n)).translate([x0, y, z])
def rod_y(r, y0, y1, x=0, z=0, r2=None, n=72): return cyl(r, y1 - y0, r2, n).rotate([-90, 0, 0]).translate([x, y0, z])
def total(parts): return sum(parts[1:], parts[0])


def squircle(a, b, n=N, count=144):
    t = np.linspace(0, 2 * np.pi, count, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    return np.stack([a * np.sign(c) * abs(c) ** (2 / n), b * np.sign(s) * abs(s) ** (2 / n)], 1)


def ring(a, b, z0, z1, n=N): return Manifold.extrude(CrossSection([squircle(a, b, n)]), z1 - z0).translate([0, 0, z0])


def radius(z, less=0.0):
    """Largeur relative à la hauteur z : 1 à la taille."""
    s = (z - WAIST) / (TOP - less - WAIST) if z > WAIST else (WAIST - z) / 75.0
    return max(0.0, 1 - s ** M) ** (1 / M)


def shell(less=0.0, floor=FLOOR):
    """Le galet, rentré de `less` ; il est convexe, l'enveloppe de ses tranches suffit."""
    points = []
    for z in np.linspace(floor, WAIST, 16):
        r = radius(z)
        points += [(x, y, z) for x, y in squircle(A * r - less, B * r - less)]
    for u in np.linspace(0, np.pi / 2, 40)[1:]:
        s, r = np.sin(u) ** (2 / M), np.cos(u) ** (2 / M)
        points += [(x, y, WAIST + s * (TOP - less - WAIST)) for x, y in squircle((A - less) * r + .01, (B - less) * r + .01)]
    return Manifold.hull_points(np.array(points))


def face(grow, y0, y1, grow1=None):
    """Un bouchon au contour du visage, qui peut s'évaser."""
    out = [(x, y, z + FACE_Z) for g, y in ((grow, y0), (grow if grow1 is None else grow1, y1)) for x, z in squircle(FACE_A + g, FACE_B + g)]
    return Manifold.hull_points(np.array(out))


CORNERS = [(x, FACE_Z + z) for x in (-35.5, 35.5) for z in (-23.5, 23.5)]  # les vis du visage


def coque():
    back = FACE_Y + 3.5                                   # où s'appuie le visage
    body = shell() - (shell(WALL, FLOOR - 1) - face(3.4, -80, back + WALL) - face(3.4, FACE_Y + WALL, -80, 31.5))   # le même évasement, une épaisseur de paroi plus loin
    body -= face(SLIDE, FACE_Y - .01, back) + face(SLIDE, FACE_Y, -80, SLIDE + 26)   # la niche et son bord évasé
    opening = face(-3, back - 1, back + WALL + 1)
    for x, z in CORNERS:
        opening -= rod_y(5.2, back - 2, back + WALL + 2, x, z)
    body -= opening
    for x, z in CORNERS:
        body -= rod_y(1.4, back - 2, back + WALL + 2, x, z)                          # M2,5
    for side in (-1, 1):
        body -= rod_x(EAR_HOLE / 2, 40, 70, 0, EAR_Z).rotate([0, 0, 0 if side > 0 else 180])
    body -= rod_y(1.7, 40, 70, 0, 36)                                                # la queue
    # Sur le ventre, la paroi s'amincit pour laisser passer la lumière.
    body -= shell(1.1) ^ box(-33, 33, -70, -30, 38, 53.5)
    posts = []
    for x in (-1, 1):
        for y in (-1, 1):
            p = cyl(4.6, 20).translate([x * BOSS[0], y * BOSS[1], FLOOR])
            web = box(0, 16, -2, 2, FLOOR, FLOOR + 20).rotate([0, 0, math.degrees(math.atan2(y * BOSS[1], x * BOSS[0]))])
            web = web.translate([x * BOSS[0], y * BOSS[1], 0]) ^ shell(.5)
            posts.append(p + web - cyl(SCREW / 2, 16).translate([x * BOSS[0], y * BOSS[1], FLOOR - 1]))
    return body + total(posts)


def nose_hole(grow=0.0):
    pts = []
    for x, z in ((-4, 2.2), (4, 2.2), (0, -3)):
        t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        pts += [((x + (1.6 + grow) * math.cos(a)), (z + (1.6 + grow) * math.sin(a))) for a in t]
    return CrossSection.hull_points(np.array(pts))


def plug(section, z, y0, y1):
    """Une section dessinée de face, épaisse de y0 à y1."""
    return Manifold.extrude(section, y1 - y0).rotate([90, 0, 0]).translate([0, y1, z])


def visage(kind):
    y0, y1 = FACE_Y, FACE_Y + 3.5
    p = face(-1.2, y0, y0 + 1.2, 0) + face(0, y0 + 1.2, y1)
    p -= plug(nose_hole(FIT), FACE_Z + NOSE, y0 - 1, y1 + 1) + plug(nose_hole(1.4), FACE_Z + NOSE, y1 - 1.2, y1 + 1)
    p -= rod_y(1, y0 - 1, y1 + 1, 0, FACE_Z + 21.5, n=24) + rod_y(MIC / 2 + SLIDE, y1 - 1, y1 + 1, 0, FACE_Z + 21.5)
    for x, z in CORNERS:
        p -= rod_y(1.05, y0 + .9, y1 + 1, x, z, n=24)
    for side in (-1, 1):
        if kind == "deux-ecrans":
            r = ROUND[0] / 2 + .4
            p -= rod_y(r, y0 - 1, y1 + 1, side * EYE_X, FACE_Z) + rod_y(r + 1.4, y0 - .01, y0 + 1.4, side * EYE_X, FACE_Z, r)
            p -= rod_y(ROUND[1] / 2 + .2, y1 - 1.7, y1 + 1, side * EYE_X, FACE_Z)
        if kind == "simple":
            p -= plug(pill(FIT), FACE_Z, y0 - 1, y1 + 1).translate([side * EYE_X, 0, 0])
            p -= plug(pill(1.4), FACE_Z, y1 - 1.2, y1 + 1).translate([side * EYE_X, 0, 0])
    if kind == "un-ecran":
        w, h, pw, ph = WIDE
        p -= box(-w / 2 - .4, w / 2 + .4, y0 - 1, y1 + 1, FACE_Z - h / 2 - .4, FACE_Z + h / 2 + .4)
        p -= box(-pw / 2 - .3, pw / 2 + .3, y1 - 1.7, y1 + 1, FACE_Z - ph / 2 - .3, FACE_Z + ph / 2 + .3) + box(-6, 6, y1 - 1, y1 + 1, FACE_Z + ph / 2, FACE_Z + 18)
    return p


def pill(grow=0.0):
    pts = [(math.cos(a) * (4.5 + grow), s * 6 + math.sin(a) * (4.5 + grow)) for s in (-1, 1) for a in np.linspace(0, 2 * np.pi, 48, endpoint=False)]
    return CrossSection.hull_points(np.array(pts))


def nez(): return plug(nose_hole(), FACE_Z + NOSE, FACE_Y - .8, FACE_Y + 3.4) + plug(nose_hole(1.2), FACE_Z + NOSE, FACE_Y + 2.4, FACE_Y + 3.4)
def oeil(): return plug(pill(), FACE_Z, FACE_Y, FACE_Y + 3.4) + plug(pill(1.2), FACE_Z, FACE_Y + 2.4, FACE_Y + 3.4)


def petal(rings, x):
    """Le contour d'une oreille : l'enveloppe de quelques ronds, à l'abscisse x."""
    return [(x, r * math.sin(a), z + r * math.cos(a)) for z, r in rings for a in np.linspace(0, 2 * np.pi, 64, endpoint=False)]


def leaf(end, low, wide, high, start=0):
    """Une feuille : ronde en bas (low), plus large au milieu, plus fine au bout (high)."""
    out = []
    for u in np.linspace(0, 1, 17):
        bulge = wide - (low + high) / 2
        out.append((start + (end - start) * u, low + (high - low) * u + bulge * 4 * u * (1 - u)))
    return out


def hexagon(flats, h): return cyl(flats / math.sqrt(3), h, n=6)


def oreille():
    x0, x1 = EAR_IN, EAR_IN + EAR_THICK
    outline = leaf(76, 12.5, 17.5, 11)
    less = [(z, r - 2.6) for z, r in outline]
    p = Manifold.hull_points(np.array(petal(less, x0) + petal(outline, x0 + 2.6) + petal(outline, x1 - 2.6) + petal(less, x1)))
    p -= Manifold.hull_points(np.array(petal(HEART, x1 - 1.6) + petal(HEART, x1 + 1)))
    p += rod_x(7.5, 58.9, x0 + 2, 0, EAR_Z).translate([0, 0, -EAR_Z]) + rod_x(5.7, SHAFT_OUT + .3, 60)
    p += along_x(hexagon(7 - FIT, 7.5)).translate([SHAFT_OUT - 6.6, 0, 0])
    p -= rod_x(1.7, 40, 80) + rod_x(3.2, x1 - 5.4, x1 + 1) + rod_x(6 + FIT, x1 - 1.6, x1 + 1)
    return p.translate([0, 0, EAR_Z])


HEART = leaf(72, 4, 8.6, 4.8, 21)
def coeur():
    less = [(z, r - .2) for z, r in HEART]
    return Manifold.hull_points(np.array(petal(less, EAR_IN + EAR_THICK - 1.6) + petal(less, EAR_IN + EAR_THICK + .3))).translate([0, 0, EAR_Z])
def pastille(): return rod_x(6, EAR_IN + EAR_THICK - 1.6, EAR_IN + EAR_THICK + .3, 0, EAR_Z)


def axe():
    p = rod_x(4, SHAFT_IN, SHAFT_OUT - 5)
    p += along_x(cyl(4, 2.5, 6.5)).translate([SHAFT_OUT - 10.5, 0, 0]) + rod_x(6.5, SHAFT_OUT - 8, SHAFT_OUT)
    p -= rod_x(MAGNET[0] / 2 + .08, SHAFT_IN - 1, SHAFT_IN + MAGNET[1])
    p -= along_x(hexagon(7 + FIT, 10)).translate([SHAFT_OUT - 7, 0, 0])
    p -= rod_x(SCREW / 2, 33, SHAFT_OUT, n=24)
    p -= rod_x(5, 11.2, 12.9) - rod_x(3, 11, 13)
    return p.translate([0, 0, EAR_Z])


def clip():
    p = rod_x(6.2, 11.35, 12.75) - rod_x(3.05, 11, 13)
    return (p - box(10, 14, -2.6, 2.6, -8, 0)).translate([0, 0, EAR_Z])


def gear(teeth, width, turn=0.0):
    """Denture à développante, module 1, angle de pression 20°."""
    pitch = teeth / 2
    base, tip, root = pitch * math.cos(math.radians(20)), pitch + 1, pitch - 1.25
    inv = lambda a: math.tan(a) - a
    half = math.pi / (2 * teeth) - .07 / pitch + inv(math.radians(20))   # un peu de jeu
    side = []
    for r in np.linspace(max(base, root), tip, 9):
        side.append((r, half - inv(math.acos(min(1, base / r)))))
    pts = []
    for k in range(teeth):
        c = 2 * math.pi * k / teeth + turn
        step = math.pi / teeth
        prof = [(root, -step), (root, -side[0][1])] + [(r, -a) for r, a in side] + [(r, a) for r, a in reversed(side)] + [(root, side[0][1])]
        pts += [(r * math.cos(c + a), r * math.sin(c + a)) for r, a in prof]
    return Manifold.extrude(CrossSection([np.array(pts)]), width)


GEAR_X = PLATE + .8
def roue_oreille():
    g = gear(TEETH[0], 5.5) + cyl(5.6, 13.2) + cyl(8, 2.2, 5.6).translate([0, 0, 5.4])
    g -= cyl(4 + FIT, 7).translate([0, 0, -1]) + cyl(4, 10).translate([0, 0, 5.9])
    for a in (0, 90):                                              # le moyeu fendu serre l'axe
        g -= box(-8, 8, -.6, .6, 7.6, 20).rotate([0, 0, a + 45])
    g -= (cyl(7, 2.4) - cyl(4.8, 2.4)).translate([0, 0, 9.4])      # gorge du joint torique 9 x 2
    return along_x(g).translate([GEAR_X, 0, EAR_Z])


def roue_moteur():
    g = gear(TEETH[1], 5.5, math.pi / TEETH[1])
    axis = cyl(MOTOR_AXIS / 2 + .1, 9) ^ box(-9, 9, -MOTOR_FLAT / 2 - .1, MOTOR_FLAT / 2 + .1, 0, 9)
    g -= axis.translate([0, 0, -1])
    for k in range(5):
        g -= cyl(3, 9, n=36).translate([8.7, 0, -1]).rotate([0, 0, 72 * k])
    return along_x(g).translate([GEAR_X, 0, MOTOR_Z])


def chassis():
    top, back = 128.0, 22.0
    p = box(-PLATE, PLATE, back, back + 3, 3, top) + box(-35, 35, back, back + 3, 3, 12)
    p -= box(-19, 19, back - 1, back + 4, 64, 96) + box(-12, 12, back - 1, back + 4, 104, 121)
    for side in (-1, 1):
        q = box(PLATE - 3, PLATE, -20, back + 1, 3, top) + box(PLATE - 1, 35, -20, back + 1, 3, 11)
        q += rod_x(7.5, 14, PLATE, 0, EAR_Z) + box(14, PLATE - 2, 0, back + 1, EAR_Z - 7.5, EAR_Z + 7.5)
        q -= rod_x(4 + SLIDE / 2, 10, 40, 0, EAR_Z)
        q -= rod_x(4.8, 20, 30, 0, MOTOR_Z) + box(20, 30, -30, 0, MOTOR_Z - 4.8, MOTOR_Z + 4.8)   # le moteur entre par l'avant
        for y in (-1, 1):
            q -= rod_x(1.7, 20, 30, y * MOTOR_EARS / 2, MOTOR_Z - MOTOR_OFFSET, n=24)
        q -= box(20, 30, -10, 12, 30, 58)                                                        # passage des fils
        for z in (22, 63):
            q -= box(20, 30, -16, -12, z, z + 2.4) + box(20, 30, 14, 18, z, z + 2.4)             # colliers
        q += box(PLATE - 10, PLATE - 2, -20, -12, top - 10, top) + box(PLATE - 10, PLATE - 2, back - 8, back + 1, top - 10, top)
        q -= cyl(SCREW / 2, 12, n=24).translate([PLATE - 6, -16, top - 9]) + cyl(SCREW / 2, 12, n=24).translate([PLATE - 6, back - 4, top - 9])
        for y in (-14, 16):
            q -= cyl(SCREW / 2, 9, n=24).translate([31, y, 2])
        p += q if side > 0 else q.mirror([1, 0, 0])
    for z in (30, 56):                                                                           # l'ESP32, par deux colliers
        for x in (-25, 2.5):
            p -= box(x, x + 2.6, back - 1, back + 4, z, z + 5)
    return p - box(13, 17, back - 1, back + 4, 23.5, 26)                                         # la petite carte d'alimentation


def plateau():
    """Le couvercle du châssis. Il porte les deux capteurs d'angle, dos à dos, entre les axes."""
    z = 128.0
    p = box(-PLATE, PLATE, -20, 25, z, z + 3)
    for x in (-1, 1):
        for y in (-16, 18):
            p -= cyl(1.7, 5, n=24).translate([x * (PLATE - 6), y, z - 1])
        for y in (-12, 14):
            p -= box(x * 16 - 1.3, x * 16 + 1.3, y - 2, y + 2, z - 1, z + 4)
    h, half = SENSOR / 2 + SLIDE / 2, SENSOR / 2 + 1.8
    p += box(-1.2, 1.2, -half, half, EAR_Z - half, z + 1)
    for side in (-1, 1):
        rim = box(1, 2.4, -half, half, EAR_Z - half, EAR_Z + h) - box(0, 4, -h, h, EAR_Z - h, EAR_Z + 20)
        p += rim if side > 0 else rim.mirror([1, 0, 0])
        web = Manifold.hull_points(np.array([(x * side, y, zz) for y in (-half, -half + 2.4) for x, zz in ((0, z + 1), (7, z + 1), (0, z - 3.5))]))
        p += web + web.mirror([0, 1, 0])
    return p


def support_ventre():
    p = box(-31, 31, -40, -37.6, 13.2, 60) + box(-31, 31, -38, -22, 13.2, 17)
    for x in (-29.8, 29.8):
        p += Manifold.hull_points(np.array([(x + d, y, z) for d in (-1.2, 1.2) for y, z in ((-38, 16), (-38, 40), (-22.5, 16))]))
    for x in (-22, 22):
        p -= cyl(SCREW / 2, 9, n=24).translate([x, -26, 12])
    for x in (-22, 0, 22):
        p -= box(x - 7, x - 5, -42, -36, 44, 52) + box(x + 5, x + 7, -42, -36, 44, 52)          # les fils des lumières
    for x in (-14, 14):
        for z in (21, 37):
            p -= box(x - 2, x + 2, -42, -36, z, z + 2.4)
    return p


def socle():
    p = ring(52.0, 46.5, 0, 3)
    wall = ring(39.5, 34, 2, 13) - ring(37.7, 32.2, 1, 14)                                       # le ruban de lumières s'enroule dehors
    p += wall - box(-45, 45, 17.5, 25.5, 3, 14) - box(-45, 45, -21.5, -17.5, 3, 14)                                           # les coins du châssis passent
    p += (ring(50.2, 44.7, 2, 5) - ring(48.6, 43.1, 1, 6))                                       # centre l'anneau
    board = box(-25, 5, 25.6, 41, -1, 14)                                                          # les prises de l'ESP32, par dessous
    p -= board
    for x in (-1, 1):
        for y in (-1, 1):
            at = [x * BOSS[0], y * BOSS[1], 0]
            p += cyl(4.6, FLOOR - 2).translate([at[0], at[1], 2])
            p -= cyl(1.7, 20, n=24).translate([at[0], at[1], -1]) + cyl(3.2, 4).translate([at[0], at[1], -1])
        for y in (-14, 16):                                                                      # châssis
            p -= cyl(1.7, 5, n=24).translate([x * 31, y, -1]) + cyl(3.2, 1.7, 1.7, 24).translate([x * 31, y, -.01])
        p += cyl(4, 11).translate([x * 22, -26, 2])                                              # support du ventre
        p -= cyl(1.7, 15, n=24).translate([x * 22, -26, -1]) + cyl(3.2, 4).translate([x * 22, -26, -1])
    p += cyl(SPEAKER[0] / 2 + 2, 6) - cyl(SPEAKER[0] / 2 + SLIDE, 8).translate([0, 0, 1])
    for i in range(-3, 4):                                                                       # la grille du haut-parleur
        half = math.sqrt(17 ** 2 - (i * 4.6) ** 2)
        p -= box(i * 4.6 - 1.2, i * 4.6 + 1.2, -half, half, -1, 5)
    # Le logement de la prise d'alimentation.
    p += box(SOCKET_X - 9, SOCKET_X + 9, 31, 45.5, 2, 13.4) ^ ring(50.2, 44.9, 0, 20)
    p -= box(SOCKET_X - USB[0] / 2 - .2, SOCKET_X + USB[0] / 2 + .2, 30, 60, 6.3, 6.3 + USB[1] + .4)
    p -= box(SOCKET_X - 7, SOCKET_X + 7, 29, 41, 4.6, 20) + box(SOCKET_X - 6.7, SOCKET_X + 6.7, 43, 60, 4, 12.6)
    return p


def anneau():
    p = ring(52.5, 47, 3, FLOOR - .4) - ring(50.5, 45, 2, 20)
    return p - box(SOCKET_X - 9.3, SOCKET_X + 9.3, 30, 60, 0, 20)


def queue():
    p = (Manifold.sphere(14, 96).translate([0, 60.5, 36]) ^ box(-20, 20, 0, 73, 0, 60)) - shell(-.1)
    return p - rod_y(SCREW / 2, 40, 66, 0, 36, n=24)


def cale():  # à imprimer d'abord : les ajustements qui comptent, en vingt minutes
    p = box(0, 46, 0, 16, 0, 5) - cyl(4 + SLIDE / 2, 9).translate([8, 8, -1])
    p -= (cyl(MOTOR_AXIS / 2 + .1, 9) ^ box(-9, 9, -MOTOR_FLAT / 2 - .1, MOTOR_FLAT / 2 + .1, 0, 9)).translate([20, 8, -1])
    return p - cyl(MAGNET[0] / 2 + .08, 9).translate([31, 8, 5 - MAGNET[1]]) - cyl(SCREW / 2, 9, n=24).translate([41, 8, -1])


flip = lambda m: m.mirror([1, 0, 0])
BED = {"debout": [0, 0, 0], "couché": [90, 0, 0], "face": [-90, 0, 0], "dehors": [0, 90, 0], "dedans": [0, -90, 0], "tête en bas": [180, 0, 0]}
# nom : (pièce, nombre, couleur, pose sur le plateau, supports, quand)
PARTS = {
    "coque": (coque, 1, "corps", "debout", "oui, à l'intérieur et sous la niche du visage", "toujours"),
    "socle": (socle, 1, "corps", "debout", "non", "toujours"),
    "anneau-lumineux": (anneau, 1, "translucide", "debout", "non", "toujours"),
    "chassis": (chassis, 1, "au choix", "couché", "non", "toujours"),
    "plateau-capteurs": (plateau, 1, "au choix", "tête en bas", "non", "toujours"),
    "support-ventre": (support_ventre, 1, "au choix", "face", "non", "toujours"),
    "oreille": (oreille, 2, "corps", "dehors", "non", "toujours"),
    "coeur-oreille": (coeur, 2, "accent", "dedans", "non", "toujours"),
    "pastille-oreille": (pastille, 2, "accent", "dedans", "non", "toujours"),
    "axe-oreille": (axe, 2, "au choix", "dedans", "non", "toujours"),
    "clip-axe": (clip, 2, "au choix", "dedans", "non", "toujours"),
    "roue-oreille": (roue_oreille, 2, "au choix", "dedans", "non", "toujours"),
    "roue-moteur": (roue_moteur, 2, "au choix", "dedans", "non", "toujours"),
    "queue": (queue, 1, "accent", "face", "oui, un peu", "toujours"),
    "nez": (nez, 1, "translucide", "couché", "non", "toujours"),
    "visage-simple": (lambda: visage("simple"), 1, "noir", "face", "non", "sans écran"),
    "oeil-simple": (oeil, 2, "translucide", "couché", "non", "sans écran"),
    "visage-un-ecran": (lambda: visage("un-ecran"), 1, "noir", "face", "non", "un écran large"),
    "visage-deux-ecrans": (lambda: visage("deux-ecrans"), 1, "noir", "face", "non", "deux écrans ronds"),
    "cale-essai": (cale, 1, "au choix", "debout", "non", "à imprimer en premier"),
}


def save(m, path):
    mesh = m.to_mesh()
    tri = mesh.vert_properties[:, :3][mesh.tri_verts].astype("<f4")
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    length = np.linalg.norm(normal, axis=1, keepdims=True)
    data = np.zeros(len(tri), dtype=[("n", "<f4", 3), ("t", "<f4", (3, 3)), ("a", "<u2")])
    data["n"], data["t"] = normal / np.where(length == 0, 1, length), tri
    path.write_bytes(b"Luno".ljust(80) + struct.pack("<I", len(tri)) + data.tobytes())


def bed(m, how):
    m = m.rotate(BED[how])
    x0, y0, z0, x1, y1, _ = m.bounding_box()
    return m.translate([-(x0 + x1) / 2, -(y0 + y1) / 2, -z0])


def components():
    """Les composants, en gros, pour vérifier que rien ne se touche."""
    out = {}
    for side, name in ((1, "gauche"), (-1, "droite")):
        z = MOTOR_Z - MOTOR_OFFSET
        m = rod_x(14, PLATE - 3 - MOTOR_DEPTH, PLATE - 3, 0, z) + rod_x(4.5, PLATE - 3.1, PLATE - 1.5, 0, MOTOR_Z)
        m += box(PLATE - 4, PLATE - 3, -21, 21, z - 3.5, z + 3.5) + (rod_x(2.5, PLATE - 3, PLATE + 5.5, 0, MOTOR_Z) ^ box(0, 99, -1.5, 1.5, 0, 99))
        m += box(PLATE - 20, PLATE - 4, -7.3, 7.3, z - 17, z)
        u = box(PLATE + .5, PLATE + 24, -16, 16, 20, 55)
        s = box(1.2, 2.8, -11.5, 11.5, EAR_Z - 11.5, EAR_Z + 11.5) + box(2.8, 4.3, -2.5, 2.5, EAR_Z - 2, EAR_Z + 2)
        a = rod_x(3, SHAFT_IN, SHAFT_IN + 2.5, 0, EAR_Z)
        for n, c in (("moteur", m), ("carte moteur", u), ("capteur", s), ("aimant", a)):
            out[f"{n} {name}"] = c if side > 0 else flip(c)
    out["ESP32"] = box(-24, 4.4, 25.2, 47, 15, 85)
    out["haut-parleur"] = cyl(SPEAKER[0] / 2, SPEAKER[1]).translate([0, 0, 3])
    out["lecteur NFC"] = box(-21.5, 21.5, -18, 23, 131.5, 137)
    out["écran gauche"] = rod_y(18.7, FACE_Y + 1.9, FACE_Y + 5, EYE_X, FACE_Z) + box(EYE_X - 9, EYE_X + 9, FACE_Y + 3.6, FACE_Y + 12, FACE_Z - 25.5, FACE_Z)
    out["écran droit"] = flip(out["écran gauche"])
    out["écran large"] = box(-25.6, 25.6, FACE_Y + 3.4, FACE_Y + 5, FACE_Z - 13.6, FACE_Z + 13.6) + box(-22, 22, FACE_Y + 1.9, FACE_Y + 3.5, FACE_Z - 11.8, FACE_Z + 11.8)
    out["micro"] = rod_y(7, FACE_Y + 2.6, FACE_Y + 6, 0, FACE_Z + 21.5)
    out["ampli"] = box(-9, 9, -37.4, -31, 19, 38)
    out["lumières du ventre"] = box(-30, 30, -42.4, -40, 43, 53)
    out["radar de présence"] = box(-17.5, 17.5, -37.4, -34.5, 51, 58)
    out["touche"] = box(-7.5, 7.5, -5.5, 5.5, 145, 147.2)
    out["carte d'alimentation"] = box(7, 22.5, 25.3, 27, 28, 62) + rod_y(5, 27, 40, 14.5, 38)
    out["prise"] = box(SOCKET_X - 6.8, SOCKET_X + 6.8, 32, 41, 4.7, 6.2)
    return out


FRONT = ("écran gauche", "écran droit", "écran large", "micro", "touche")  # posés sur la coque, pas sur le mécanisme


def main():
    here = pathlib.Path(__file__).parent
    (here / "stl").mkdir(exist_ok=True)
    made, bad = {}, []
    print(f"{'pièce':20}{'x':>7}{'y':>7}{'z':>7}   {'cm³':>6}")
    for name, (make, count, *_, how, _s, _w) in PARTS.items():
        m = make()
        made[name] = m
        shape = bed(m, how)
        x0, y0, z0, x1, y1, z1 = shape.bounding_box()
        print(f"{name:20}{x1 - x0:7.1f}{y1 - y0:7.1f}{z1 - z0:7.1f}   {m.volume() / 1000:6.1f}  ×{count}")
        if len(m.decompose()) != 1: bad.append(f"{name} : en {len(m.decompose())} morceaux")
        if max(x1 - x0, y1 - y0) > 200 or z1 - z0 > 200: bad.append(f"{name} : plus grande que le plateau")
        flat = shape.slice(0.05).area() if hasattr(shape, "slice") else 99
        if flat < 20: bad.append(f"{name} : ne pose que sur {flat:.0f} mm²")
        save(shape, here / "stl" / f"{name}.stl")
    # Tout en place : aucune pièce ne doit en couper une autre.
    solid = {}
    for name, m in made.items():
        if name == "cale-essai" or name.startswith(("visage-", "oeil")): continue
        solid[name] = m
        if PARTS[name][1] == 2: solid[name + " (droite)"] = flip(m)
    for kind in ("deux-ecrans", "un-ecran", "simple"):
        test = {**solid, "visage": made["visage-" + kind]}
        if kind == "simple": test |= {"oeil": made["oeil-simple"].translate([EYE_X, 0, 0]), "oeil droit": made["oeil-simple"].translate([-EYE_X, 0, 0])}
        absent = {"deux-ecrans": ["écran large"], "un-ecran": ["écran gauche", "écran droit"], "simple": ["écran large", "écran gauche", "écran droit"]}[kind]
        comps = {k: v for k, v in components().items() if k not in absent}
        everything = test | comps
        names = list(everything)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                v = (everything[a] ^ everything[b]).volume()
                if v > 1.0: bad.append(f"{kind} : {a} et {b} se touchent ({v:.0f} mm³)")
        if kind == "deux-ecrans": placed = test
    # La coque descend sur le mécanisme déjà monté.
    inside = total([v for k, v in placed.items() if k.split(" (")[0] not in ("coque", "oreille", "coeur-oreille", "pastille-oreille", "queue", "nez", "visage")] + [v for k, v in components().items() if k not in FRONT])
    front = total([placed["coque"], placed["visage"]] + [v for k, v in components().items() if k in FRONT and k != "écran large"])
    for up in (130, 100, 80, 60, 45, 35, 25, 15, 8, 4, 1):
        v = (front.translate([0, 0, up]) ^ inside).volume()
        if v > 1: bad.append(f"la coque accroche à {up} mm du bas ({v:.0f} mm³)")
    # Les oreilles font le tour sans rien toucher.
    around = placed["coque"] + placed["visage"] + placed["queue"]
    for deg in range(0, 360, 15):
        ear = placed["oreille"].translate([0, 0, -EAR_Z]).rotate([deg, 0, 0]).translate([0, 0, EAR_Z])
        if (ear ^ around).volume() > .5: bad.append(f"l'oreille frotte à {deg}°")
    return made, placed, bad


if __name__ == "__main__":
    *_, bad = main()
    print("\n".join(["", "À CORRIGER"] + bad) if bad else "\nTout s'assemble : aucune pièce n'en touche une autre.")
    sys.exit(bool(bad))
