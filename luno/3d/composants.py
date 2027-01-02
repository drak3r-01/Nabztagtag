#!/usr/bin/env python3
"""Les composants de Luno, modélisés un par un : carte, puces, connecteurs, broches.

Chaque carte est dessinée à plat : x vers la droite, y vers le haut, z vers celui qui la regarde ;
son centre est à l'origine et le dos du circuit à z = 0. `montage.py` les met à leur place dans Luno.

Les dimensions viennent des pages citées dans ../MATERIEL.md. Quand une page ne donne que la taille de la carte,
la place des puces et des broches est celle du modèle le plus courant : `../guide/livre.py` dit lesquelles.
"""
import math

import numpy as np
from manifold3d import JoinType

from luno import *

NOIR, ACIER, OR, BLANC, CREME = "#17181c", "#b9bec6", "#d9a441", "#f2f0ea", "#ded9cd"
VERT, BLEU, ROUGE, VIOLET, CUIVRE = "#1c6b4a", "#1d4f96", "#a92d28", "#5a3a92", "#c77b3c"
PCB = 1.6


class Composant:
    def __init__(self, nom, taille, role):
        self.nom, self.taille, self.role = nom, taille, role          # taille : ce qu'on lit au pied à coulisse
        self.formes, self.broches, self.textes, self.plan = [], [], [], None

    def __call__(self, couleur, *formes):
        self.formes.append((couleur, total(list(formes))))
        return self

    def texte(self, mot, x, y, haut=1.5, angle=0): self.textes.append((mot, x, y, haut, angle))

    def carte(self, couleur, w, h, coins=1.0, trous=(), t=PCB):
        p = Manifold.extrude(CrossSection.hull_points(np.array([(sx * (w / 2 - coins) + coins * math.cos(a), sy * (h / 2 - coins) + coins * math.sin(a))
                                                                for sx in (-1, 1) for sy in (-1, 1) for a in np.linspace(0, 2 * np.pi, 24, endpoint=False)])), t)
        for x, y, d in trous: p -= cyl(d / 2, t + 2, n=32).translate([x, y, -1])
        self.plan = (w, h, t)
        return self(couleur, p)

    def pastilles(self, noms, x, y, dx=2.54, dy=0.0, mots=(0, 0), haut=1.4, angle=0):
        """Des trous cerclés d'or, où l'on soude un fil."""
        at = [(x + i * dx, y + i * dy) for i in range(len(noms))]
        t = self.plan[2]
        self(OR, *[cyl(.95, t + .1, n=24).translate([a, b, -.05]) for a, b in at])
        self(NOIR, *[cyl(.48, t + .16, n=16).translate([a, b, -.08]) for a, b in at])
        for n, (a, b) in zip(noms, at):
            self.broches.append((n, a, b, t))
            if haut: self.texte(n, a + mots[0], b + mots[1], haut, angle)
        return self

    def barrette(self, noms, x, y, dx=2.54, dy=0.0, dessous=False, mots=(0, 0), haut=1.4, angle=0, queue=1.2):
        """Des broches au pas de 2,54 mm : 2,5 mm de plastique noir, puis 6 mm de métal."""
        at, t = [(x + i * dx, y + i * dy) for i in range(len(noms))], self.plan[2]
        flip_z = (lambda m: m.mirror([0, 0, 1]).translate([0, 0, t])) if dessous else (lambda m: m)
        self(NOIR, *[flip_z(box(a - 1.27, a + 1.27, b - 1.27, b + 1.27, t, t + 2.5)) for a, b in at])
        self(OR, *[flip_z(box(a - .32, a + .32, b - .32, b + .32, -queue, t + 8.5)) for a, b in at])
        for n, (a, b) in zip(noms, at):
            self.broches.append((n, a, b, -6.9 if dessous else t + 8.5))
            if haut: self.texte(n, a + mots[0], b + mots[1], haut, angle)
        return self

    def puce(self, x, y, w, h, haut=1.0, pattes=0, cote="x", couleur=NOIR, empan=1.2):
        """Un boîtier noir, avec ses pattes sur deux côtés."""
        t = self.plan[2]
        self(couleur, box(x - w / 2, x + w / 2, y - h / 2, y + h / 2, t + .1, t + .1 + haut))
        if pattes:
            pas, out = (h if cote == "x" else w) / pattes, []
            for i in range(pattes):
                d = (i - (pattes - 1) / 2) * pas
                for s in (-1, 1):
                    if cote == "x": out.append(box(*sorted((x + s * (w / 2 - .1), x + s * (w / 2 + empan))), y + d - pas * .2, y + d + pas * .2, t, t + .25))
                    else: out.append(box(x + d - pas * .2, x + d + pas * .2, *sorted((y + s * (h / 2 - .1), y + s * (h / 2 + empan))), t, t + .25))
            self(ACIER, *out)
        return self

    def petits(self, liste, couleur="#8a6f52"):
        """Résistances et condensateurs plats : un corps, deux bouts d'étain."""
        t = self.plan[2]
        for x, y, w, h in liste:
            long_x = w > h
            self(couleur, box(x - w / 2 * (.6 if long_x else 1), x + w / 2 * (.6 if long_x else 1), y - h / 2 * (1 if long_x else .6), y + h / 2 * (1 if long_x else .6), t, t + .6))
            self(ACIER, *[box(x + s * w * .4 - w * .1, x + s * w * .4 + w * .1, y - h / 2, y + h / 2, t, t + .62) if long_x else box(x - w / 2, x + w / 2, y + s * h * .4 - h * .1, y + s * h * .4 + h * .1, t, t + .62) for s in (-1, 1)])
        return self

    def usb_c(self, x, y, z, vers=-1):
        """La prise : 8,94 × 3,2 mm, 7,3 mm de long, ouverte vers `vers` y."""
        obround = lambda w, h: CrossSection.hull_points(np.array([(s * (w - h) / 2 + h / 2 * math.cos(a), h / 2 * math.sin(a)) for s in (-1, 1) for a in np.linspace(0, 2 * np.pi, 32, endpoint=False)]))
        solide = lambda w, h, a, b: Manifold.extrude(obround(w, h), b - a).rotate([90, 0, 0]).translate([0, b, 0])
        shell_ = solide(8.94, 3.2, 0, 7.3) - solide(8.3, 2.56, -1, 6.3)
        tongue = box(-3.3, 3.3, 1, 6.5, -.35, .35)
        put = lambda m: (m if vers < 0 else m.rotate([0, 0, 180])).translate([x, y, z + 1.6])
        return self(ACIER, put(shell_))(NOIR, put(tongue))


def esp32():
    """ESP32-S3-DevKitC-1 : deux rangées de 22 broches, 25,4 mm entre elles."""
    c = Composant("ESP32-S3-DevKitC-1 N16R8", "63 × 28 mm, broches de 2,54 mm", "Le cerveau : il rejoint le Wi-Fi, parle au serveur et commande tout le reste.")
    c.carte("#1b1c22", 28, 62.7, 1.2)
    G = "3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V GND".split()
    D = "GND TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 GND GND".split()
    top = 62.7 / 2 - 4.7
    c.barrette(G, -12.7, top, 0, -2.54, True, (2.5, 0), 1.35), c.barrette(D, 12.7, top, 0, -2.54, True, (-2.5, 0), 1.35)
    t, y = PCB, 62.7 / 2 + 1.5                                                        # le module et son antenne dépassent un peu
    c("#111216", box(-9, 9, y - 25.5, y, t, t + .8))(ACIER, box(-8.1, 8.1, y - 24.6, y - 6.8, t + .8, t + 3.1))
    c(OR, *[box(-7.4 + 2.9 * i, -6.8 + 2.9 * i, y - 5.4, y - 1, t + .8, t + .87) for i in range(6)], *[box(-7.4 + 2.9 * i, -3.9 + 2.9 * i, y - (1.6 if i % 2 else 5.4), y - (1 if i % 2 else 4.8), t + .8, t + .87) for i in range(5)])
    c.puce(0, -5, 5, 5, .85), c.puce(6.6, -12.5, 4.2, 3.6, 1.5, 3, "y")
    for x, n in ((-6.6, "BOOT"), (6.6, "RST")): c(ACIER, box(x - 2, x + 2, -20, -17, t, t + 1.6))(CREME, cyl(.9, .5, n=24).translate([x, -18.5, t + 1.6])), c.texte(n, x, -15.8, 1.2)
    c(BLANC, box(-1.75, 1.75, -14.2, -10.7, t, t + 1.5))
    c.petits([(-4.5, -9, 1.6, .8), (-4.5, -11, 1.6, .8), (-4.5, -13, 1.6, .8), (3.3, -8.6, .8, 1.6)])
    for x, n in ((-6.6, "UART"), (6.6, "USB")): c.usb_c(x, -62.7 / 2 - 1.1, t), c.texte(n, x, -22.6, 1.2)
    return c


def moteur():
    """28BYJ-48 : ici z sort par la face avant, l'axe est décalé vers +y, le capot bleu vers -y."""
    c = Composant("Moteur 28BYJ-48, 5 V", "Ø 28 × 20 mm, oreilles de 42 mm", "Il tourne une oreille, pas à pas. Un moteur par oreille.")
    d, o = MOTOR_DEPTH, MOTOR_OFFSET
    c("#c3c7cc", cyl(14, d).translate([0, 0, -d]) - cyl(12.6, 1).translate([0, 0, -.4]) + cyl(12.5, .6).translate([0, 0, -.6]))
    ears = Manifold.extrude(CrossSection.hull_points(np.array([(s * MOTOR_EARS / 2 + 3.5 * math.cos(a), 3.5 * math.sin(a)) for s in (-1, 1) for a in np.linspace(0, 2 * np.pi, 48, endpoint=False)])), 1)
    c("#c3c7cc", (ears - cyl(2.1, 3, n=32).translate([MOTOR_EARS / 2, 0, -1]) - cyl(2.1, 3, n=32).translate([-MOTOR_EARS / 2, 0, -1])).translate([0, 0, -1]))
    c(ACIER, cyl(4.5, 1.5, n=48).translate([0, o, 0]))
    c(OR, (cyl(2.5, 8.5, n=48) ^ (box(-MOTOR_FLAT / 2, MOTOR_FLAT / 2, -9, 9, 0, 20) + cyl(9, 2.5))).translate([0, o, 0]))
    c("#2f7fd0", box(-7.3, 7.3, -17, -11.5, -18, -1.2) + box(-8.8, 8.8, -14.5, -11, -18, -1.2))
    for i, col in enumerate(("#2f6fd0", "#e58fb0", "#e9c62f", "#e07a2c", "#cf2f2a")): c(col, rod_y(.65, -25, -16.5, -2.8 + 1.4 * i, -14, n=12))
    return c


def uln2003():
    """Le modèle X113647. Taille publiée, place des composants relevée sur une photo de face."""
    c = Composant("Carte moteur ULN2003", "35 × 32 mm, trous de 3,2 mm", "Elle donne aux bobines du moteur le courant que l'ESP32 ne peut pas fournir. Une par moteur.")
    c.carte("#3d7d68", 35, 32, .6, [(sx * 15.2, sy * 13.4, 3.2) for sx in (-1, 1) for sy in (-1, 1)])
    t, cx, cy = PCB, 3.2, -4.6
    c("#26272d", box(cx - 5, cx + 5, cy - 10.3, cy + 10.3, t, t + 4.2))(NOIR, box(cx - 3.2, cx + 3.2, cy - 9.8, cy + 9.8, t + 4.2, t + 7.6) - cyl(.8, 2, n=24).translate([cx, cy - 9.8, t + 7]))
    c(ACIER, *[box(*sorted((cx + s * 3.1, cx + s * 4)), cy - 8.89 + 2.54 * i - .3, cy - 8.89 + 2.54 * i + .3, t + 4, t + 6.2) for i in range(8) for s in (-1, 1)])
    x, y = -5.6, -6.6                                                                                           # la prise blanche du moteur, au pas de 2,5 mm
    c(BLANC, box(x - 2.9, x + 2.9, y - 7.45, y + 7.45, t, t + 7) - box(x - 2.1, x + 2.2, y - 6.7, y + 6.7, t + 1.2, t + 8) - box(x - 4, x - 1.5, y - 5, y - 3.2, t + 2, t + 8) - box(x - 4, x - 1.5, y + 3.2, y + 5, t + 2, t + 8))
    c(ACIER, *[box(x - .32, x + .32, y - 5 + 2.5 * i - .32, y - 5 + 2.5 * i + .32, t, t + 5.6) for i in range(5)])
    c.broches.append(("prise du moteur", x, y, t + 7))
    for i, n in enumerate("ABCD"):
        c("#e9eef0", cyl(1.5, 3.2, n=24).translate([-12.6, -9.6 + 4.8 * i, t]) + Manifold.sphere(1.5, 24).translate([-12.6, -9.6 + 4.8 * i, t + 3.2])), c.texte(n, -9.6, -9.6 + 4.8 * i, 1.3, 180)
    c("#d9b98a", *[rod_y(1.1, 7.6, 12.4, x, t + 1.3, n=20) for x in (-10.4, -7.8, -5.1, -2.8)])(ACIER, *[rod_y(.28, 6.2, 13.8, x, t + 1.3, n=10) for x in (-10.4, -7.8, -5.1, -2.8)])
    c("#8a4b2a", *[rod_y(1.13, y, y + .5, x, t + 1.3, n=20) for x in (-10.4, -7.8, -5.1, -2.8) for y in (8.6, 9.9, 11.2)])
    c.barrette(["IN1", "IN2", "IN3", "IN4"], 10.6, -9.3, 0, 2.54, mots=(3.7, 0), haut=1.5, angle=180), c.pastilles(["", "", ""], 10.6, .86, 0, 2.54, haut=0)
    c.broches = [b for b in c.broches if b[0]]
    c.barrette(["−", "+"], 7.3, 10.7, -2.54, mots=(0, 2.9), haut=2, angle=180), c.barrette(["", ""], 2.22, 10.7, -2.54, haut=0)
    c.broches = [b for b in c.broches if b[0]]
    c(NOIR, box(-1.6, 3.5, 9.4, 12, t + 2.6, t + 8.6))("#e0a92e", Manifold.sphere(1.7, 24).scale([1.2, .7, 1]).translate([4.4, 7.7, t + 2]))
    c.texte("5-12V", 2, 14.6, 1.3, 180)
    return c


def as5600():
    c = Composant("Capteur d'angle AS5600", "23 × 23 mm", "Il lit l'angle de l'aimant collé au bout de l'axe : Luno sait où est son oreille.")
    c.carte("#e9e6de", 23, 23, 1.2, [(sx * 9, sy * 9, 2.6) for sx in (-1, 1) for sy in (-1, 1)])
    c.puce(0, 0, 3.9, 4.9, 1.45, 4), c.petits([(5.2, 2, .8, 1.6), (5.2, -2, .8, 1.6), (-5.4, 0, .8, 1.6)])
    c.pastilles(["VCC", "OUT", "GND"], -2.54, 10, mots=(0, -1.8), haut=.85), c.pastilles(["DIR", "SCL", "SDA", "GPO"], -3.81, -10, mots=(0, 1.8), haut=.85)
    return c


def aimant_diametral():
    return Composant("Aimant diamétral 6 × 2,5 mm", "Ø 6 × 2,5 mm", "Ses pôles sont de part et d'autre du diamètre, pas sur les faces. Livré avec l'AS5600.")(ACIER, cyl(3, 2.5) ^ box(-9, .01, -9, 9, 0, 9))("#a92d28", cyl(3, 2.5) ^ box(.01, 9, -9, 9, 0, 9))


def aimant():
    return Composant("Aimant 6 × 2 mm", "Ø 6 × 2 mm", "Il ferme le visage et la calotte. Il en faut huit.")(ACIER, cyl(3, .15, 2.85) .translate([0, 0, 1.85]) + cyl(3, 1.7).translate([0, 0, .15]) + cyl(2.85, .15, 3))


def ttp223():
    c = Composant("Touche TTP223B", "15 × 11 mm", "Elle sent la main à travers le plastique de la calotte.")
    c.carte(ROUGE, 15, 11, .6, t=1.2)
    c.puce(1, 0, 1.6, 2.9, 1.1, 3), c.petits([(4.5, 2.6, 1.6, .8), (4.5, -2.6, 1.6, .8), (-1.6, -4.3, 1.6, .8)])
    return c.pastilles(["GND", "VCC", "SIG"], -6, 2.54, 0, -2.54, (2.4, 0), 1.2)


def pn532():
    c = Composant("Lecteur de badges PN532 V3", "43 × 40 mm, deux trous de 3 mm", "Il lit un badge posé sur la tête, à travers la calotte.")
    c.carte(ROUGE, 42.7, 40.4, 1.5, [(-17, -3, 3), (17, -3, 3)])
    t = PCB
    for k in range(4): c(CUIVRE, box(-20.4 + k * .9, 20.4 - k * .9, -3.5 + k * .9 + 4, 19.2 - k * .9, t, t + .05) - box(-20 + k * .9, 20 - k * .9, -3.1 + k * .9 + 4, 18.8 - k * .9, t - 1, t + 1))
    c.puce(0, 8.5, 6, 6, .85), c("#c9ccd0", box(7, 10.2, 7.3, 9.8, t, t + .9)), c.petits([(-6, 11, 1.6, .8), (-6, 9, 1.6, .8), (-6, 7, 1.6, .8), (4.8, 12.6, .8, 1.6), (12.4, 11, 1.6, .8)])
    c("#c23a33", box(-4, 4, -12, -6, t, t + 2.6))(BLANC, *[box(x - .8, x + .8, y - .7, y + .7, t + 2.6, t + 3.2) for x, y in ((-2, -7.9), (2, -10.1))]), c.texte("1   2", 0, -4.6, 1.5), c.texte("ON", -6, -8, 1.4)
    c.pastilles(["GND", "VCC", "SDA", "SCL"], -19.5, -7.4, 0, -2.54, (2.8, 0), 1.3)
    return c.pastilles(["SCK", "MISO", "MOSI", "SS", "VCC", "GND", "IRQ", "RSTO"], -8.9, -18.4, mots=(0, 2.5), haut=1.15, angle=90)


def ld2410c():
    c = Composant("Radar de présence HLK-LD2410C", "22 × 16 mm", "Il sent quelqu'un, même immobile, à travers la paroi du ventre.")
    c.carte("#23513f", 16, 22, .5, t=1.2)
    c.puce(0, 2.2, 4.6, 4.6, .9), c.puce(-4.6, -4.4, 3, 3, .9, 3), c("#c9ccd0", box(3, 5.6, -5.6, -3.6, 1.2, 2.2)), c.petits([(5.4, 2, .8, 1.6), (5.4, 5, .8, 1.6), (-5.4, 3, .8, 1.6), (0, -4.6, 1.6, .8)])
    c(OR, *[box(x - 1.9, x + 1.9, 5.2, 8.8, -.05, .02) for x in (-5, 0, 5)])                                # les antennes, sur l'autre face
    return c.pastilles(["TX", "RX", "OUT", "GND", "VCC"], -5.08, -9.4, mots=(0, 1.75), haut=.72)


def inmp441():
    c = Composant("Micro INMP441", "carte ronde de 14 mm", "Il t'écoute quand tu gardes la main sur sa tête.")
    c("#3b2a6b", cyl(7, 1.2) - cyl(.5, 9, n=20).translate([0, 0, -1])), setattr(c, "plan", (14, 14, 1.2))
    c(ACIER, box(-2.36, 2.36, -1.88, 1.88, 1.2, 2.2)), c.petits([(0, 3.4, 1.6, .8)])
    c.pastilles(["L/R", "WS", "SCK"], -5.1, 2.54, 0, -2.54, haut=0)
    return c.pastilles(["SD", "VDD", "GND"], 5.1, 2.54, 0, -2.54, haut=0)


def max98357():
    c = Composant("Ampli MAX98357A", "19 × 18 mm", "Il reçoit le son en numérique et pousse le haut-parleur.")
    c.carte(VIOLET, 17.8, 19.4, 1.5, [(-6.4, 7.2, 2.5), (6.4, 7.2, 2.5)])
    t = PCB
    c.puce(0, -1.2, 3, 3, .75), c.petits([(4, .5, .8, 1.6), (-4, .5, .8, 1.6), (4, -3, 1.6, .8), (-4, -3, 1.6, .8)])
    c("#2f7fd0", box(-3.6, 3.6, 3.2, 9.4, t, t + 8.4) - box(-2.8, -.4, 7, 12, t + 1, t + 4) - box(.4, 2.8, 7, 12, t + 1, t + 4) - cyl(1.3, 3, n=24).translate([-1.75, 5.8, t + 7]) - cyl(1.3, 3, n=24).translate([1.75, 5.8, t + 7]))
    c(ACIER, *[cyl(1.2, .8, n=24).translate([x, 5.8, t + 6.9]) - box(x - 2, x + 2, 5.6, 6, t + 7.3, t + 9) for x in (-1.75, 1.75)])
    c.broches += [("haut-parleur +", -1.75, 9.4, t + 2.5), ("haut-parleur −", 1.75, 9.4, t + 2.5)]
    return c.pastilles(["LRC", "BCLK", "DIN", "GAIN", "SD", "GND", "VIN"], -7.62, -8.3, mots=(0, 2.8), haut=1.05, angle=90)


def haut_parleur():
    """La membrane regarde vers -z : il est posé face en bas."""
    c = Composant("Haut-parleur 4 Ω, 3 W", "Ø 40 × 19 mm", "Il souffle par la grille, sous le socle.")
    c("#3a3c43", cyl(20, 2.4) - cyl(17.6, 9).translate([0, 0, -1]) + cyl(20, 6, 12).translate([0, 0, 2.4]) - cyl(18, 6.01, 10.5).translate([0, 0, 2]))
    c("#202127", cyl(17.8, 1.2, 15).translate([0, 0, .5]))(ACIER, cyl(11, 1.5).translate([0, 0, 8.4]))("#8c9097", cyl(10.5, 9).translate([0, 0, 9.9]) + cyl(9.5, .1).translate([0, 0, 18.9]))
    c("#c9a24a", box(-4, 4, 12.5, 16.5, 5.2, 6.4))
    c.broches += [("+", -2.4, 15.5, 6.4), ("−", 2.4, 15.5, 6.4)]
    return c


def ruban(n=1, courbe=None):
    """n lumières WS2812B, 60 par mètre : 16,67 mm de pas, 10 mm de large."""
    c, L = Composant("Ruban WS2812B, 60 lumières par mètre", "10 mm de large, une lumière tous les 16,7 mm", "Le nez, le ventre, l'anneau du socle, et les yeux si tu n'as pas d'écran."), 50 / 3
    c("#f4f1ea", box(-n * L / 2, n * L / 2, -5, 5, 0, .35))
    for i in range(n):
        x = (i - (n - 1) / 2) * L
        c(BLANC, (box(x - 2.5, x + 2.5, -2.5, 2.5, .35, 1.95) - cyl(2, 1, n=32).translate([x, 0, 1.5])))("#e9d48a", cyl(1.95, .25, n=32).translate([x, 0, 1.5]))
        c("#4b4034", box(x + 4, x + 4.9, -.9, .9, .35, .9))
    c.plan = (n * L, 10, .35)
    c(OR, *[box(s * (n * L / 2 - .9) - .9, s * (n * L / 2 - .9) + .9, y - 1, y + 1, .33, .42) for s in (-1, 1) for y in (-3.3, 0, 3.3)])
    c.broches += [(m, s * (n * L / 2 - .9), y, .42) for s, mots in ((-1, ("5V", "DIN", "GND")), (1, ("5V", "DOUT", "GND"))) for m, y in zip(mots, (3.3, 0, -3.3))]
    c.texte("➜", -4.7, 3.3, 2)
    return c


def prise():
    c = Composant("Prise USB-C femelle sur carte", "14,3 × 9 × 3,1 mm", "L'alimentation de Luno : 5 V, 3 A. Seuls VBUS (5 V) et GND servent.")
    c.carte("#1b1c22", 14.3, 9, .5, t=1.0).usb_c(0, -5.8, .1)
    return c.pastilles(["GND", "CC2", "D+", "D−", "CC1", "VBUS"], -6.1, 3.4, 2.44, mots=(0, 0), haut=0)


TROUS = lambda col, rang: ((ord(col) - 68) * 2.54, (7 - rang) * 2.54)      # la petite carte : colonnes A à G, rangs 1 à 13
# Ses liaisons, vues du côté des composants. Chaque trou n'appartient qu'à un seul réseau : `guide/livre.py` les dessine et le vérifie.
LIAISONS = {
    "GND": ["A1-A13", "A1-C1", "A4-C4", "A5-C5", "A7-C7", "A8-E8", "E2-E8", "E2-F2", "E3-F3", "E5-F5", "E6-F6", "A9-B9"],
    "5V": ["G1-G13", "F1-G1", "B11-B12", "B12-G12"],
    "3V3": ["D9-F9", "D10-F10", "D11-F11", "D9-D11"],
    "GPIO48": ["B2-C2"],
    "ruban": ["B3-C3"],
}
def petite_carte():
    """La carte d'alimentation, à souder soi-même sur une plaque à trous."""
    c = Composant("Petite carte d'alimentation", "18 × 34 mm, 7 × 13 trous", "Elle partage le 5 V et le 3,3 V entre les modules, et prépare le signal des lumières. Tu la soudes toi-même.")
    c.carte("#c79a4b", 18, 34, .4)
    at = [TROUS(a, r) for a in "ABCDEFG" for r in range(1, 14)]
    c(OR, *[cyl(.85, .05, n=12).translate([x, y, PCB]) for x, y in at])(NOIR, *[cyl(.45, .05, n=8).translate([x, y, PCB + .03]) for x, y in at])
    t, (x0, y1), (x1, y7) = PCB, TROUS("C", 1), TROUS("F", 7)
    c(NOIR, box(x0 + .65, x1 - .65, y7 - 2, y1 + 2, t + .6, t + 4.2) - cyl(.9, 2, n=24).translate([(x0 + x1) / 2, y1 + 2, t + 3.4]))
    c(ACIER, *[box(*sorted((x, x + s * .9)), y1 - 2.54 * i - .3, y1 - 2.54 * i + .3, t, t + 2.4) for x, s in ((x0, 1), (x1, -1)) for i in range(7)])
    x, y = TROUS("B", 10)                                                                                       # le condensateur, pattes en B9 (moins) et B11 (plus)
    c("#2b3a6b", cyl(5, 13, n=48).translate([x, y, t + .2]))(ACIER, cyl(4.4, .1, n=48).translate([x, y, t + 13.2]))("#d8d5cc", (cyl(5.04, 11, n=48) ^ box(-1.6, 1.6, 1.5, 9, 0, 99)).translate([x, y, t + 1]))
    return c


def ecran():
    """Broches en bas, comme dans le visage."""
    c = Composant("Écran rond GC9A01, 1,28 pouce", "36 × 44 mm, écran visible de 32,4 mm", "Un œil par écran, 240 points de large.")
    ep = PCB - .05
    w, bas, haut, k = CARD[0] / 2, CARD[1], CARD[2], CARD[3]
    plan = CrossSection([[(k - w, -bas), (w - k, -bas), (w, k - bas), (w, haut - k), (w - k, haut), (k - w, haut), (-w, haut - k), (-w, k - bas)]])
    board = Manifold.extrude(plan, ep) - total([cyl(1, 9, n=24).translate([x, y, -1]) for x in (-15.1, 15.1) for y in (-14.9, 15.1)]) - box(-8, 8, haut - 3.6, haut + 1, -1, 9)
    c(BLEU, board)(OR, *[(cyl(1.7, ep + .08, n=24) - cyl(1, 9, n=24).translate([0, 0, -1])).translate([x, y, -.04]) for x in (-15.1, 15.1) for y in (-14.9, 15.1)])
    c("#0b0b0e", cyl(17.8, 1.56, n=128).translate([0, 0, ep]) + box(-7.6, 7.6, 10, 20.3, ep, ep + 1.56))
    noms = ["GND", "VCC", "SCL", "SDA", "RES", "DC", "CS", "BLK"]                                             # vu de face, de gauche à droite, une fois les broches en bas
    at = [(-8.89 + 2.54 * i, -21.2) for i in range(8)]
    c(NOIR, *[box(x - 1.27, x + 1.27, y - 1.27, y + 1.27, -2.5, 0) for x, y in at])(OR, *[box(x - .32, x + .32, y - .32, y + .32, -8.5, ep + 1) for x, y in at])
    c("#d2691e", box(-6.5, 6.5, 12, 21.4, -.35, -.15) + box(-6.5, 6.5, 21.2, 21.4, -.35, 1.2))(ACIER, box(-4.6, 4.6, -10.6, -7, -1.5, 0))(NOIR, box(-5.6, 5.6, -11.8, -10.4, -1.7, 0))
    c(NOIR, box(-10.5, -7.5, 3.6, 5.2, -1, 0))("#8a6f52", box(-10.6, -9.6, 7, 9, -.6, 0) + box(-8.6, -7.6, 7, 9, -.6, 0) + box(-4.9, -3.9, 2, 4, -.6, 0) + box(-3, -2, 2, 4, -.6, 0))
    c.broches += [(n, x, y, -8.5) for n, (x, y) in zip(noms, at)]
    return c


def ecran_large():
    c = Composant("Écran large ST7789, 1,9 pouce", "51,2 × 27,3 mm", "Les deux yeux sur un seul écran, à la place des deux ronds.")
    return c(BLEU, box(-25.6, 25.6, -13.65, 13.65, 0, PCB))("#0b0b0e", box(-22, 22, -11.8, 11.8, PCB, PCB + 1.5))(BLANC, box(-9, 9, -12, -8, -4, 0))


def vis(longueur, tete="cylindrique"):
    """Vis M3 : z = 0 sous la tête cylindrique, ou au ras de la tête fraisée. La tige descend."""
    c = Composant(f"Vis M3 × {longueur}, tête {tete}", f"Ø 3 × {longueur} mm", "")
    tige = cyl(1.3 if tete == "fraisée" else 1.45, longueur - .4, n=24).translate([0, 0, -longueur + .4]) + cyl(1, .4, 1.4, n=24).translate([0, 0, -longueur])
    filets = [cyl(1.5, .25, n=24).translate([0, 0, -longueur + .6 + .5 * i]) for i in range(int((longueur - (2 if tete == "fraisée" else .8)) / .5))]
    if tete == "fraisée": return c(ACIER, cyl(1.5, 1.65, 3, n=40).translate([0, 0, -1.65]) + tige - hexagon(2, 2).translate([0, 0, -1.2]))("#9aa0a8", *filets)
    return c(ACIER, cyl(2.75, 3, n=40) - hexagon(2.5, 3).translate([0, 0, 1.5]) + tige)("#9aa0a8", *filets)


def ecrou(): return Composant("Écrou M3", "5,5 mm entre plats, 2,4 mm d'épaisseur", "")(ACIER, hexagon(5.5, 2.4) - cyl(1.45, 9, n=24).translate([0, 0, -1]))
def joint(): return Composant("Joint torique 9 × 2 mm", "9 mm d'intérieur, 2 mm d'épaisseur", "L'embrayage : il serre la roue sur l'axe, et la laisse glisser si on tourne l'oreille.")(NOIR, Manifold.revolve(CrossSection.circle(1, 24).translate([5.5, 0]), 72))


def collier(autour, axe, a, points, tete, large=2.5):
    """Un collier de serrage tendu autour de ce qu'il tient, déjà en place : `axe` le traverse, il commence à `a`.
    `points` : le plastique pris dans la boucle. `tete` : de quel côté dépasse sa tête."""
    u, v = (1, 2) if axe == 0 else (2, 0) if axe == 1 else (0, 1)
    tranche = [[-999, 999]] * 3
    tranche[axe] = [a, a + large]
    pris = [m ^ box(*sum(map(list, tranche), [])) for m in autour]
    at = np.vstack([np.array(points, float)] + [m.to_mesh().vert_properties[:, [u, v]] for m in pris if m.volume() > 0])
    dedans = CrossSection.hull_points(at)
    d = np.array(tete, float) / np.hypot(*tete)
    bord = max((p for s in dedans.to_polygons() for p in s), key=lambda p: p @ d) + d * 1.6
    boucle = Manifold.extrude(dedans.offset(.9, JoinType.Round, 2, 24) - dedans, large)
    tete_ = box(-2.2, 2.2, -1.5, 1.5, -.8, large + .8).rotate([0, 0, math.degrees(math.atan2(d[1], d[0])) - 90]).translate([*(bord), 0])
    m = (boucle + tete_ - Manifold.extrude(dedans, 20).translate([0, 0, -5])).translate([0, 0, a])
    m = m if axe == 2 else m.rotate([90, 0, 90]) if axe == 0 else m.rotate([0, -90, -90])
    return Composant("Collier de serrage", "2,5 mm de large", "")("#e9e7e0", m)


CARTES = {"esp32": esp32, "moteur": moteur, "uln2003": uln2003, "as5600": as5600, "petite-carte": petite_carte, "ruban": lambda: ruban(3), "prise": prise, "ttp223": ttp223,
          "ecran": ecran, "max98357": max98357, "haut-parleur": haut_parleur, "inmp441": inmp441, "pn532": pn532, "ld2410c": ld2410c}

if __name__ == "__main__":
    for cle, faire in CARTES.items():
        c = faire()
        b = np.array([m.bounding_box() for _, m in c.formes])
        print(f"{cle:14}", np.round(b[:, 3:].max(0) - b[:, :3].min(0), 1), len(c.broches), "broches", sum(m.num_tri() for _, m in c.formes), "triangles")
        assert all(m.status().name == "NoError" and not m.is_empty() for _, m in c.formes), cle
