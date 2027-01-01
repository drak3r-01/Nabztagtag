#!/usr/bin/env python3
"""Range les pièces et les composants, en place, pour la simulation : ../simulation/corps.json"""
import base64, json, pathlib

import numpy as np
from manifold3d import Manifold

import luno
from luno import *

GREEN, BLUE, PURPLE, BLACK, STEEL, BLUISH, WHITE, YELLOW, RED = "#1f7a4d", "#1d5fa8", "#6b3fa0", "#17181c", "#b9bec6", "#8fc7e8", "#f2f0ea", "#d9a441", "#b3372f"
both = lambda m: m + flip(m)

# nom, matière ou couleur, groupe, déplacement quand on démonte, module, forme
P = {n: v[0] for n, v in PARTS.items()}
UP, FRONT_Y = 175, -95
rows = [
    ("Corps", "corps", "corps", (0, 0, UP), "", P["corps"]()),
    ("Calotte", "corps", "corps", (0, 0, UP + 62), "", P["calotte"]()),
    ("Socle", "corps", "corps", (0, 0, -55), "", P["socle"]()),
    ("Anneau lumineux", "halo", "corps", (0, 0, -30), "", P["anneau-lumineux"]()),
    ("Châssis", "interne", "corps", (0, 0, 0), "", P["chassis"]()),
    ("Plateau des capteurs", "interne", "corps", (0, 0, 45), "", P["plateau-capteurs"]()),
    ("Support du ventre", "interne", "corps", (0, -60, 0), "", P["support-ventre"]()),
    ("Rehausse du lecteur", "interne", "corps", (0, 0, 62), "badges", P["rehausse-lecteur"]()),
    ("Queue", "accent", "corps", (0, 45, UP), "", P["queue"]()),
    ("Nez", "nez", "corps", (0, FRONT_Y - 14, UP), "ecran0", P["nez"]()),
    ("Nez", "nez", "corps", (0, FRONT_Y - 14, UP), "ecran1", P["nez"]()),
    ("Nez", "nez", "corps", (0, FRONT_Y - 14, UP), "ecrans2", nez_avance()),
    ("Visage deux écrans", "noir", "corps", (0, FRONT_Y, UP), "ecrans2", P["visage-deux-ecrans"]()),
    ("Cadre des écrans", "interne", "corps", (0, FRONT_Y + 52, UP), "ecrans2", P["cadre-ecrans"]()),
    ("Visage un écran", "noir", "corps", (0, FRONT_Y, UP), "ecran1", P["visage-un-ecran"]()),
    ("Visage sans écran", "noir", "corps", (0, FRONT_Y, UP), "ecran0", P["visage-simple"]()),
    ("Œil lumineux", "oeil", "corps", (0, FRONT_Y - 14, UP), "ecran0", both(P["oeil-simple"]().translate([EYE_X, 0, 0]))),
]
for side, name in ((1, "gauche"), (-1, "droite")):
    turn = (lambda m: m) if side > 0 else flip
    for label, look, out, module, shape in (
        ("Oreille", "corps", 62, "", P["oreille"]()), ("Cœur de l'oreille", "accent", 74, "", P["coeur-oreille"]()), ("Cache-vis", "accent", 74, "", P["pastille-oreille"]()),
        ("Axe d'oreille", "interne", 30, "", P["axe-oreille"]()), ("Clip d'axe", "interne", 24, "", P["clip-axe"]()), ("Roue d'oreille", "engrenage", 46, "", P["roue-oreille"]()),
        ("Aimant du capteur", STEEL, 16, "capteurs", components()["aimant gauche"])):
        rows.append((label, look, "oreille " + name, (side * out, 0, 0), module, turn(shape)))
    z = MOTOR_Z - MOTOR_OFFSET
    motor = [(STEEL, rod_x(14, PLATE - 3 - MOTOR_DEPTH, PLATE - 3, 0, z) + rod_x(4.5, PLATE - 3.1, PLATE - 1.5, 0, MOTOR_Z) + box(PLATE - 4, PLATE - 3, -21, 21, z - 3.5, z + 3.5)),
             (YELLOW, rod_x(2.5, PLATE - 3, PLATE + 5.5, 0, MOTOR_Z) ^ box(0, 99, -1.5, 1.5, 0, 99)), (BLUISH, box(PLATE - 20, PLATE - 4, -7.3, 7.3, z - 17, z - 13))]
    for colour, m in motor: rows.append(("Moteur 28BYJ-48", colour, "corps", (0, -62, 0), "", turn(m)))
    rows.append(("Roue du moteur", "engrenage", "moteur " + name, (side * 34, 0, 0), "", turn(P["roue-moteur"]())))
    board = [(GREEN, box(PLATE + .5, PLATE + 2, -16, 16, 20, 55)), (BLACK, box(PLATE + 2, PLATE + 6, -4, 4, 26, 45)), (WHITE, box(PLATE + 2, PLATE + 8, -7, 7, 47.5, 53)),
             (RED, total([box(PLATE + 2, PLATE + 4, 8, 10, y, y + 3) for y in (25, 30, 35, 40)]))]
    for colour, m in board: rows.append(("Carte moteur ULN2003", colour, "corps", (side * 48, 0, 0), "", turn(m)))
    for colour, m in ((PURPLE, box(1.2, 2.8, -11.5, 11.5, EAR_Z - 11.5, EAR_Z + 11.5)), (BLACK, box(2.8, 4.3, -2.5, 2.5, EAR_Z - 2, EAR_Z + 2))):
        rows.append(("Capteur d'angle AS5600", colour, "corps", (side * 9, 0, 45), "capteurs", turn(m)))
    place = (lambda m: m) if side > 0 else flip
    glass = rod_y(17.8, GLASS_Y + .2, CARD_Y + .2, EYE_X, FACE_Z) + box(EYE_X - 10.5, EYE_X + 10.5, GLASS_Y + .2, CARD_Y + .2, FACE_Z, FACE_Z + 20.3)
    pins8 = [EYE_X + 2.54 * (i - 3.5) for i in range(8)]
    for colour, m in ((BLACK, glass), (BLUE, circuit(CARD_Y + .2, LENS)), (BLACK, box(EYE_X - 10.2, EYE_X + 10.2, LENS, LENS + 2.5, FACE_Z - 22.4, FACE_Z - 19.9)),
                      (YELLOW, total([box(x - .3, x + .3, LENS + 2.5, LENS + 8.5, FACE_Z - 21.5, FACE_Z - 20.9) for x in pins8]))):
        rows.append(("Écran rond GC9A01", colour, "corps", (0, FRONT_Y + 30, UP), "ecrans2", place(m)))

pins = lambda x0, x1, y0, y1, z0, z1: total([box(x, x + .7, y0, y1, z, z + .7) for x in (x0, x1) for z in np.arange(z0, z1, 2.54)])
add = lambda name, move, module, *shapes: rows.extend((name, c, "corps", move, module, m) for c, m in shapes)
add("Écran large ST7789", (0, FRONT_Y + 38, UP), "ecran1", (BLACK, box(-22, 22, FACE_Y + 1.9, FACE_Y + 3.5, FACE_Z - 11.8, FACE_Z + 11.8)), (BLUE, box(-25.6, 25.6, FACE_Y + 3.4, FACE_Y + 5, FACE_Z - 13.6, FACE_Z + 13.6)))
add("ESP32-S3", (0, 62, 0), "", (BLACK, box(-23.8, 4.2, 33.5, 35.1, 15, 78)), (STEEL, box(-18.8, -.8, 35.1, 38.3, 52, 71)), (STEEL, both(box(4, 13, 35.1, 38.3, 13.8, 21)).translate([-9.8, 0, 0])),
    (BLACK, both(box(11.5, 14, 26.5, 33.5, 18, 74)).translate([-9.8, 0, 0])), (YELLOW, pins(-22.8, 2.4, 35.1, 36, 19, 73)))
add("Haut-parleur", (0, 0, -22), "son", (STEEL, cyl(20, 4).translate([0, 0, 3]) + cyl(12, 12, 17).translate([0, 0, 7])), (BLACK, cyl(11, 4).translate([0, 0, 19])))
add("Ampli MAX98357A", (0, -40, 0), "son", (PURPLE, box(-22, -4, -36, -34.4, 19, 38)), (BLACK, box(-15.5, -10.5, -34.4, -33.4, 27, 32)), (BLUE, box(-19, -7, -34.4, -31, 32.5, 37.5)))
add("Lumières du ventre", (0, -78, 0), "", (WHITE, box(-30, 30, -40.4, -40, 43, 53)), (YELLOW, total([box(x - 2.5, x + 2.5, -42, -40.4, 45.5, 50.5) for x in (-22, 0, 22)])))
add("Micro INMP441", (0, FRONT_Y + 45, UP), "micro", (PURPLE, rod_y(7, FACE_Y + 2.6, FACE_Y + 4.2, 0, FACE_Z + 21.5)), (STEEL, box(-2, 2, FACE_Y + 4.2, FACE_Y + 5.4, FACE_Z + 19, FACE_Z + 24)))
add("Lecteur de badges PN532", (0, 0, 80), "badges", (RED, box(-21.5, 21.5, -18, 23, 139.1, 140.7)), (BLACK, box(-4, 4, 0, 8, 140.7, 141.9)))
add("Radar de présence LD2410C", (0, -40, 0), "presence", (GREEN, box(9, 25, -37.4, -36, 19, 41)), (BLACK, box(14, 20, -36, -34.8, 27, 33)))
add("Touche TTP223", (0, 0, UP + 40), "", (RED, touch_place(box(-7.5, 7.5, -5.5, 5.5, -1.8, -.2))))
add("Carte d'alimentation", (34, 40, 0), "", (GREEN, box(7, 22.5, 25.4, 27, 28, 62)), (BLUE, rod_y(5, 27, 39, 14.5, 38)), (BLACK, box(10, 19, 27, 30, 48, 55)))
add("Prise USB-C", (0, 45, -20), "", (BLACK, box(SOCKET_X - 7.15, SOCKET_X + 7.15, 32, 41, 4.7, 6.2)), (STEEL, box(SOCKET_X - 4.5, SOCKET_X + 4.5, 36, 43, 6.3, 9.6)))

b64 = lambda a: base64.b64encode(a.tobytes()).decode()
out = []
for name, look, group, move, module, m in rows:
    mesh = m.simplify(.012).to_mesh()
    vert, tri = mesh.vert_properties[:, :3], mesh.tri_verts
    out.append(json.dumps({"nom": name, "aspect": look, "groupe": group, "module": module, "demonte": move,
                           "points": b64(np.round(vert * 100).astype("<i2")), "faces": b64(tri.astype("<u2"))}, ensure_ascii=False))
    assert len(vert) < 65536
target = pathlib.Path(__file__).parent.parent / "simulation" / "corps.json"
target.parent.mkdir(exist_ok=True)
target.write_text("[\n" + ",\n".join(out) + "\n]\n")
print(len(rows), "formes,", target.stat().st_size // 1000, "Ko")
