#!/usr/bin/env python3
"""Dessine schema.svg et branchements.csv, et vérifie qu'ils disent la même chose que le programme (src/pins.h)."""
import csv, pathlib, re, sys
from html import escape

HERE = pathlib.Path(__file__).parent
GAUCHE = "3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V GND".split()
DROITE = "GND 43 44 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 GND GND".split()

# Une broche : (son nom sur le module, où elle va, son rôle, sa constante dans pins.h)
V5, V3, G = "5V", "3V3", "GND"
uln = lambda pins, const: [("IN%d" % (i + 1), p, "moteur, bobine %d" % (i + 1), const) for i, p in enumerate(pins)] + [("+", V5, "", ""), ("−", G, "", "")]
MODULES = [
    ("g", "Moteur de l'oreille gauche", "carte ULN2003 + 28BYJ-48", "toujours", uln("4567", "LEFT_EAR")),
    ("g", "Moteur de l'oreille droite", "carte ULN2003 + 28BYJ-48", "toujours", uln(["15", "16", "17", "18"], "RIGHT_EAR")),
    ("g", "Écrans", "2 × GC9A01 ronds, ou 1 × ST7789 large", "facultatif", [
        ("VCC", V3, "", ""), ("GND", G, "", ""), ("RST", "RST", "remise à zéro, avec la carte", ""), ("BL", "8", "éclairage", "LCD_LIGHT"), ("DC", "46", "donnée ou ordre", "LCD_DC"), ("CS écran droit", "9", "deux écrans seulement", "LCD_CS_RIGHT"),
        ("CS écran gauche", "10", "ou l'écran unique", "LCD_CS_LEFT"), ("SDA (MOSI)", "11", "données", "LCD_MOSI"), ("SCL (SCK)", "12", "horloge", "LCD_SCLK")]),
    ("g", "Micro", "INMP441", "facultatif", [("SD", "3", "le son", "MIC_SD"), ("SCK", "14", "horloge", "MIC_SCK"), ("WS", "21", "horloge des mots", "MIC_WS"), ("L/R", G, "voie gauche", ""), ("VDD", V3, "", ""), ("GND", G, "", "")]),
    ("g", "Radar de présence", "LD2410C", "facultatif", [("OUT", "13", "il y a quelqu'un", "PRESENCE"), ("VCC", V5, "", ""), ("GND", G, "", "")]),
    ("d", "Capteur de l'oreille gauche", "AS5600", "conseillé", [("VCC", V3, "", ""), ("GND", G, "", ""), ("DIR", G, "", ""), ("SDA", "1", "I²C gauche", "SDA_LEFT"), ("SCL", "2", "I²C gauche", "SCL_LEFT")]),
    ("d", "Lecteur de badges", "PN532, sélecteurs sur I²C", "facultatif", [("SDA", "1", "I²C gauche", "SDA_LEFT"), ("SCL", "2", "I²C gauche", "SCL_LEFT"), ("VCC", V3, "", ""), ("GND", G, "", "")]),
    ("d", "Capteur de l'oreille droite", "AS5600", "conseillé", [("SDA", "42", "I²C droit", "SDA_RIGHT"), ("SCL", "41", "I²C droit", "SCL_RIGHT"), ("VCC", V3, "", ""), ("GND", G, "", ""), ("DIR", G, "", "")]),
    ("d", "Ampli et haut-parleur", "MAX98357A + 4 Ω 3 W", "facultatif", [("BCLK", "40", "horloge", "AMP_BCLK"), ("LRC", "39", "gauche ou droite", "AMP_LRC"), ("DIN", "47", "le son", "AMP_DIN"), ("VIN", V5, "", ""), ("GND", G, "", "")]),
    ("d", "Touche de la tête", "TTP223", "toujours", [("SIG", "38", "une main est là", "TOUCH"), ("VCC", V3, "", ""), ("GND", G, "", "")]),
    ("d", "Adaptateur des lumières", "74AHCT125", "toujours", [("1A (broche 2)", "48", "données du ruban", "LEDS"), ("1OE (broche 1)", G, "", ""), ("GND (broche 7)", G, "", ""), ("VCC (broche 14)", V5, "", "")]),
]
CARTE = [("5V", V5), ("GND", G)]
COLOURS = ["#2f6fd0", "#d9822b", "#7a4bc2", "#1f9d6a", "#c23b78", "#8a6a2f", "#1796a8", "#d4572a", "#5b6b7d"]
RAIL = {V5: ("#d42a2a", "5 V"), V3: ("#e58a00", "3V3"), G: ("#1c1c20", "GND")}


def check():
    code = (HERE / "../firmware/src/pins.h").read_text()
    real = {}
    for name, value in re.findall(r"(\w+)(?:\[4\])? = (\{[^}]*\}|\d+)", code):
        real[name] = re.findall(r"\d+", value)
    seen, bad = {}, []
    for side, name, *_, pins in MODULES:
        for label, to, _role, const in pins:
            if to in RAIL or to == "RST": continue
            seen.setdefault(const, [])
            if to not in seen[const]: seen[const].append(to)
            if to not in GAUCHE + DROITE: bad.append(f"{name} {label} : la carte n'a pas de broche {to}")
            if to in ("35", "36", "37"): bad.append(f"{name} {label} : {to} est prise par la mémoire")
    for const in real.keys() | seen.keys():
        if real.get(const) != seen.get(const): bad.append(f"{const} : {real.get(const)} dans le programme, {seen.get(const)} sur le schéma")
    used = [p for ps in seen.values() for p in ps]
    bad += [f"la broche {p} sert deux fois" for p in set(used) if used.count(p) > 1]
    return bad


def draw():
    W, ROW, HEAD, BW = 1640, 27, 56, 330
    out, wires = [], []
    text = lambda x, y, s, size=15, fill="#1c1c20", anchor="start", weight=400: out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>')
    rect = lambda x, y, w, h, fill, r=8, stroke="none": out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
    top = 130
    # La carte
    CX, CW, STEP = W / 2, 190, 40
    cy = top + 170
    pin = {}
    for i, (a, b) in enumerate(zip(GAUCHE, DROITE)):
        y = cy + 40 + i * STEP
        pin.setdefault(("g", a), (CX - CW / 2, y)), pin.setdefault(("d", b), (CX + CW / 2, y))
    height = 40 + len(GAUCHE) * STEP + 26
    def rail(x, y, kind, side):   # une étiquette d'alimentation
        colour, name = RAIL[kind]
        x0 = x if side == "d" else x - 46
        rect(x0, y - 11, 46, 22, colour, 5), text(x0 + 23, y + 5, name, 13, "#fff", "middle", 600)
    ends = {"g": top, "d": top}
    marks = []
    for side, name, ref, when, pins in MODULES:
        x = 40 if side == "g" else W - 40 - BW
        y, h = ends[side], HEAD + ROW * len(pins) + 10
        ends[side] += h + 22
        rect(x, y, BW, h, "#fff", 10, "#b9b2ac"), rect(x, y, BW, 6, {"toujours": "#1c1c20", "conseillé": "#1796a8", "facultatif": "#d9822b"}[when], 3)
        text(x + 14, y + 27, name, 17, weight=600), text(x + 14, y + 46, ref, 14, "#5f5751"), text(x + BW - 12, y + 27, when, 13, "#5f5751", "end")
        edge = x + BW if side == "g" else x
        for i, (label, to, role, _) in enumerate(pins):
            py = y + HEAD + ROW * i + 14
            if side == "g": text(edge - 14, py + 5, label, 15, anchor="end", weight=600), text(x + 14, py + 5, role, 13, "#6b635d")
            else: text(edge + 14, py + 5, label, 15, weight=600), text(x + BW - 12, py + 5, role, 13, "#6b635d", "end")
            marks.append((edge, py))
            if to in RAIL: rail(edge + 8 if side == "g" else edge - 8, py, to, "d" if side == "g" else "g")
            else: wires.append([side, to, edge, py])
    # Les fils : chacun son couloir, rangés pour se croiser le moins possible.
    lines, tint = [], {}
    for side in "gd":
        mine = [w for w in wires if w[0] == side]
        for w in mine: w.append(pin.get((side, w[1])) or pin[("d" if side == "g" else "g", w[1])])
        board = CX - CW / 2 if side == "g" else CX + CW / 2
        edge = 40 + BW if side == "g" else W - 40 - BW
        far = lambda w: (0, w[4][1]) if w[3] > w[4][1] else (1, -w[4][1])   # qui descend : le plus haut va le plus loin
        order = sorted(mine, key=far)
        for k, w in enumerate(order):
            lane = edge + (board - edge) * (.2 + .62 * k / (len(order) - 1))
            sx, sy = w[4]
            colour = tint.setdefault(w[1], COLOURS[len(tint) % len(COLOURS)])
            if (sx < CX) != (side == "g"):   # le fil passe sous la carte
                under = cy + height + 24
                out2 = CX + CW / 2 + 22
                path = f"M{sx} {sy}H{out2}V{under}H{lane}V{w[3]}H{w[2]}"
            else: path = f"M{sx} {sy}H{lane:.1f}V{w[3]}H{w[2]}"
            lines.append(f'<path d="{path}" fill="none" stroke="#f6f1ea" stroke-width="7"/><path d="{path}" fill="none" stroke="{colour}" stroke-width="2.6" stroke-linejoin="round"/>')
            lines.append(f'<rect x="{w[2] + (8 if side == "g" else -40)}" y="{w[3] - 10}" width="32" height="20" rx="4" fill="{colour}"/><text x="{w[2] + (24 if side == "g" else -24)}" y="{w[3] + 5}" font-size="13" font-weight="600" fill="#fff" text-anchor="middle">{w[1]}</text>')
    out[0:0] = lines
    out += [f'<circle cx="{x}" cy="{y}" r="4.5" fill="#d9a441" stroke="#8a6a2f"/>' for x, y in marks]
    rect(CX - CW / 2, cy, CW, height, "#23242b", 12), rect(CX - 48, cy - 26, 96, 74, "#b9bec6", 6), text(CX, cy + 16, "antenne", 13, "#23242b", "middle")
    text(CX, cy + 390, "ESP32-S3", 22, "#fff", "middle", 600), text(CX, cy + 414, "DevKitC-1", 16, "#d9d5d0", "middle"), text(CX, cy + 436, "N16R8", 16, "#d9d5d0", "middle")
    rect(CX - 62, cy + height - 22, 46, 34, "#b9bec6", 5), rect(CX + 16, cy + height - 22, 46, 34, "#b9bec6", 5), text(CX, cy + height - 32, "USB", 13, "#fff", "middle")
    used = {w[1] for w in wires}
    for side, names in (("g", GAUCHE), ("d", DROITE)):
        first = set()
        for i, n in enumerate(names):
            x, y = CX + (-1 if side == "g" else 1) * CW / 2, cy + 40 + i * STEP
            out.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#d9a441" stroke="#8a6a2f"/>')
            text(x + (14 if side == "g" else -14), y + 5, n, 15, "#fff" if n in used or n in RAIL else "#8c8a90", "start" if side == "g" else "end", 600)
            if n in RAIL and n not in first and not (side == "d"): first.add(n), rail(x - 10, y, n, "g")
    # L'alimentation et le ruban
    y = max(ends["g"], ends["d"], cy + height + 50) + 10
    H = y + 400
    rect(40, y, 760, 370, "#fff", 12, "#b9b2ac"), text(64, y + 38, "L'alimentation", 20, weight=600)
    rect(64, y + 70, 150, 92, "#23242b", 8), text(139, y + 108, "Prise USB-C", 16, "#fff", "middle", 600), text(139, y + 130, "5 V, 3 A", 15, "#d9d5d0", "middle")
    for dy, kind in ((26, V5), (68, G)):
        c = RAIL[kind][0]
        out.append(f'<path d="M214 {y + 70 + dy}H776" stroke="{c}" stroke-width="5" fill="none"/>')
        text(226, y + 62 + dy, {"5V": "5 V", "GND": "GND, commun à tout"}[kind], 14, c, weight=600)
    cap = 440
    out.append(f'<path d="M{cap} {y + 96}V{y + 110}M{cap} {y + 124}V{y + 138}" stroke="#1c1c20" stroke-width="3"/><path d="M{cap - 20} {y + 110}H{cap + 20}" stroke="#1c1c20" stroke-width="5"/><path d="M{cap - 20} {y + 126}Q{cap} {y + 116} {cap + 20} {y + 126}" stroke="#1c1c20" stroke-width="5" fill="none"/>')
    text(cap + 32, y + 122, "470 µF, 10 V ou plus : sa patte marquée − au GND", 14)
    for i, line in enumerate(("Sur le 5 V : les 2 cartes moteur, la broche 5V de l'ESP32, le ruban, l'adaptateur, l'ampli, le radar.",
                              "Sur le 3V3 de l'ESP32 : les écrans, le micro, les capteurs d'oreille, le lecteur de badges, la touche.",
                              "Le micro et les écrans ne supportent pas le 5 V.")):
        text(64, y + 196 + i * 26, line, 15.5)
    rect(64, y + 272, 712, 74, "#fde3dc", 8), text(82, y + 303, "Jamais deux alimentations à la fois.", 17, "#8c1d12", weight=600)
    text(82, y + 329, "Débranche la prise de Luno avant de brancher l'USB de l'ESP32 à un ordinateur, et l'inverse.", 15, "#8c1d12")
    x0 = 830
    rect(x0, y, W - 40 - x0, 370, "#fff", 12, "#b9b2ac"), text(x0 + 24, y + 38, "Le ruban de lumières (WS2812B, 5 V)", 20, weight=600)
    chain = [("1Y, broche 3", "74AHCT125", "#23242b"), ("330 Ω", "tout près du ruban", "#8a6a2f"), ("Nez", "1 lumière", "#7a4bc2"), ("Ventre", "3 : gauche, milieu, droite", "#d9822b"), ("Anneau", "12 lumières", "#c23b78"), ("Yeux", "2, sans écran seulement", "#1796a8")]
    for i, (a, b, c) in enumerate(chain):
        bx, by = x0 + 24 + (i % 3) * 246, y + 70 + (i // 3) * 104
        rect(bx, by, 206, 66, c, 8), text(bx + 103, by + 28, a, 17, "#fff", "middle", 600), text(bx + 103, by + 50, b, 14, "#fff", "middle")
        if i % 3 < 2: out.append(f'<path d="M{bx + 208} {by + 33}h30m-9 -7l9 7l-9 7" stroke="#1c1c20" stroke-width="2.6" fill="none"/>')
        elif i < 5: out.append(f'<path d="M{bx + 103} {by + 66}v19H{x0 + 127}v11m-7 -9l7 9l7 -9" stroke="#1c1c20" stroke-width="2.6" fill="none"/>')
    for i, line in enumerate(("Les flèches du ruban vont dans ce sens : DOUT de l'un vers DIN du suivant.", "Chaque morceau reçoit aussi son 5 V et son GND.", "Sur le 74AHCT125, relie aussi au GND les broches 4, 5, 9, 10, 12 et 13.",
                              "Ampli : laisse SD et GAIN libres.  Capteurs d'oreille : laisse OUT libre.")):
        text(x0 + 24, y + 268 + i * 26, line, 15.5)
    head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H:.0f}" width="{W}" height="{H:.0f}" font-family="Figtree, Inter, Helvetica, Arial, sans-serif"><rect width="100%" height="100%" fill="#f6f1ea"/>'
    title = ('<text x="40" y="62" font-size="34" font-weight="600" fill="#1c1c20">Le câblage de Luno</text>'
             '<text x="40" y="94" font-size="16" fill="#5f5751">Le chiffre au bout de chaque fil est la broche de l’ESP32. Les étiquettes 5 V, 3V3 et GND se relient entre elles, sans fil dessiné. Un module facultatif absent : ses broches restent libres.</text>')
    (HERE / "schema.svg").write_text(head + title + "".join(out) + "</svg>\n")
    with open(HERE / "branchements.csv", "w", newline="") as f:
        table = csv.writer(f)
        table.writerow(["module", "référence", "utilité", "broche du module", "va à", "rôle"])
        for _, name, ref, when, pins in MODULES:
            for label, to, role, _ in pins: table.writerow([name, ref, when, label, {"5V": "5 V (alimentation)", "3V3": "3V3 (ESP32)", "GND": "GND", "RST": "RST (ESP32)"}.get(to, "GPIO" + to), role])
        for label, to in CARTE: table.writerow(["ESP32-S3-DevKitC-1", "N16R8", "toujours", label, {"5V": "5 V (alimentation)", "GND": "GND"}[to], ""])
        table.writerow(["Ruban WS2812B", "18 lumières", "toujours", "DIN", "74AHCT125, broche 3, à travers 330 Ω", "données"])


if __name__ == "__main__":
    bad = check()
    draw()
    print("\n".join(bad) or "Le schéma et le programme disent la même chose.")
    sys.exit(bool(bad))
