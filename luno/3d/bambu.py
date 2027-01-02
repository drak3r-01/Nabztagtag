#!/usr/bin/env python3
"""Les plateaux de Luno pour la Bambu Lab H2D : ../3d/luno-h2d.3mf, à ouvrir dans Bambu Studio.

    python3 bambu.py <orca-slicer> <dossier profiles/BBL d'OrcaSlicer>

OrcaSlicer place les pièces, découpe tout pour vérifier, puis on garde le projet sans le code machine.
"""
import json, os, pathlib, re, subprocess, sys, tempfile, zipfile

import luno
from luno import BED, CROWN, PARTS, SEAM, coeur_integre, cyl, save, total

HERE = pathlib.Path(__file__).parent
PRINTER, PROCESS, PLATE = "Bambu Lab H2D 0.4 nozzle", "0.20mm Standard @BBL H2D", "Textured PEI Plate"
CORPS, ACCENT, NOIR, CLAIR, MECA = 1, 2, 3, 4, 5
FILAMENTS = [("Bambu PLA Matte @BBL H2D", "#F4F0EA"), ("Bambu PLA Matte @BBL H2D", "#EF7F5F"), ("Bambu PLA Basic @BBL H2D", "#17181C"),
             ("Bambu PLA Translucent @BBL H2D", "#E8F4F1"), ("Bambu PETG HF @BBL H2D 0.4 nozzle", "#8E9089")]

walls = lambda n, fill, **more: {"wall_loops": n, "sparse_infill_density": f"{fill}%", "sparse_infill_pattern": "gyroid", **more}
PLEIN = {"wall_loops": 6, "sparse_infill_density": "100%", "sparse_infill_pattern": "zig-zag"}
ARBRE = {"enable_support": 1, "support_type": "tree(auto)", "support_on_build_plate_only": 1}
BORD = {"brim_type": "outer_only", "brim_width": 5}
FIN = {"layer_height": 0.12}
# pièce : (filament, réglages)
HOW = {
    "cale-essai": (MECA, walls(4, 25)), "cale-ecran": (MECA, walls(3, 20)), "cale-prise": (MECA, walls(3, 20)),
    "chassis": (MECA, walls(4, 25)), "plateau-capteurs": (MECA, walls(4, 25)), "support-ventre": (MECA, walls(3, 20)), "rehausse-lecteur": (MECA, walls(2, 15)),
    "axe-oreille": (MECA, PLEIN | FIN | BORD), "clip-axe": (MECA, PLEIN | FIN), "roue-oreille": (MECA, PLEIN | FIN), "roue-moteur": (MECA, PLEIN | FIN),
    "socle": (CORPS, walls(3, 20)), "calotte": (CORPS, walls(3, 15) | FIN | ARBRE), "corps": (CORPS, walls(3, 15, seam_position="back") | BORD),
    "oreille": (CORPS, walls(4, 8)), "queue": (ACCENT, walls(2, 8) | ARBRE | BORD), "pastille-oreille": (ACCENT, walls(3, 100)),
    "anneau-lumineux": (CLAIR, walls(3, 100, seam_position="back")), "nez": (CLAIR, PLEIN), "oeil-simple": (CLAIR, PLEIN),
    "visage-deux-ecrans": (NOIR, walls(4, 25)), "cadre-ecrans": (NOIR, walls(4, 25)), "visage-un-ecran": (NOIR, walls(4, 25)), "visage-simple": (NOIR, walls(4, 25)),
}
EXTRA = {"oreille": "coeur", "calotte": "sans-support"}      # la deuxième pièce d'un objet double
PLATES = [
    ("1 Essais, en premier", "cale-essai cale-ecran cale-prise"),
    ("2 Mecanique (PETG)", "chassis plateau-capteurs support-ventre rehausse-lecteur axe-oreille clip-axe roue-oreille roue-moteur"),
    ("3 Corps", "corps"),
    ("4 Socle et calotte", "socle calotte"),
    ("5 Oreilles et queue", "oreille queue pastille-oreille"),
    ("6 Lumieres", "anneau-lumineux nez oeil-simple"),
    ("7a Visage deux ecrans", "visage-deux-ecrans cadre-ecrans"),
    ("7b Visage un ecran", "visage-un-ecran"),
    ("7c Visage sans ecran", "visage-simple"),
]


def preset(root, kind, name):
    """Un réglage officiel, avec tout ce dont il hérite."""
    own = json.loads(next(root.glob(f"{kind}/**/{name}.json")).read_text())
    full = preset(root, kind, own["inherits"]) if own.get("inherits") else {}
    for part in own.get("include", []): full |= {k: v for k, v in preset(root, kind, part).items() if k not in ("name", "type", "from", "instantiation")}
    return full | {k: v for k, v in own.items() if k not in ("inherits", "include")}


def main(orca, root):
    orca, root = os.path.abspath(orca), pathlib.Path(root).resolve()
    tmp = pathlib.Path(tempfile.mkdtemp())
    for i, (kind, name) in enumerate([("machine", PRINTER), ("process", PROCESS)] + [("filament", n) for n, _ in FILAMENTS]):
        full = preset(root, kind, name) | {"from": "system"}
        if kind == "filament": full["filament_colour"] = [FILAMENTS[i - 2][1]]
        (tmp / f"{i}.json").write_text(json.dumps(full))
    plates, group = [], 0
    for title, names in PLATES:
        objects = []
        for name in names.split():
            make, count, _, how, *_ = PARTS[name]
            filament, params = HOW[name]
            shape = make()
            bits = [(shape, filament)]
            if name == "oreille": bits = [(shape - coeur_integre(), filament), (coeur_integre(), ACCENT)]
            if name == "calotte": bits.append((total([cyl(3.4, 4).translate([x, y, SEAM]) for x, y in CROWN]), filament))   # pas de support dans les logements d'aimants
            x0, y0, z0, x1, y1, _ = shape.rotate(BED[how]).bounding_box()
            for copy in range(count if len(bits) > 1 else 1):
                group += 1
                for k, (m, colour) in enumerate(bits):
                    file = tmp / f"{name if k == 0 else EXTRA[name]}.stl"
                    save(m.rotate(BED[how]).translate([-(x0 + x1) / 2, -(y0 + y1) / 2, -z0]), file)
                    n = 1 if len(bits) > 1 else count
                    entry = {"path": str(file), "count": n, "filaments": [colour], "print_params": {a: str(b) for a, b in params.items()}}
                    if len(bits) > 1: entry |= {"assemble_index": [group], "pos_x": [0], "pos_y": [0], "pos_z": [0]}
                    objects.append(entry)
        plates.append({"plate_name": title, "need_arrange": True, "plate_params": {"curr_bed_type": PLATE}, "objects": objects})
    (tmp / "plateaux.json").write_text(json.dumps({"plates": plates}))
    run = subprocess.run([orca, "--debug", "2", "--curr-bed-type", PLATE, "--load-settings", f"{tmp}/0.json;{tmp}/1.json", "--load-filaments", ";".join(f"{tmp}/{i + 2}.json" for i in range(len(FILAMENTS))),
                          "--load-assemble-list", str(tmp / "plateaux.json"), "--slice", "0", "--outputdir", str(tmp), "--export-3mf", "tout.3mf"], env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}, capture_output=True, text=True)
    result = json.loads((tmp / "result.json").read_text())
    if result["return_code"]: sys.exit(run.stdout[-3000:] + result["error_string"])
    clean(tmp / "tout.3mf", HERE / "luno-h2d.3mf", root, orca)


def clean(src, dst, root, orca):
    """Le même projet sans code machine ni réglages propres à OrcaSlicer, puis redécoupé tel quel pour le vérifier."""
    known = set().union(*(json.loads(f.read_text()) for f in root.glob("*/**/*.json")))
    known |= {"version", "from", "name", "filament_colour", "filament_map", "filament_map_mode", "filament_settings_id", "print_settings_id", "printer_settings_id", "different_settings_to_system", "inherits_group",
              "curr_bed_type", "nozzle_volume_type", "flush_volumes_matrix", "flush_volumes_vector", "flush_multiplier", "wipe_tower_x", "wipe_tower_y", "filament_ids", "enable_support"}
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as b:
        for name in a.namelist():
            if ".gcode" in name or name.endswith(("slice_info.config", "filament_sequence.json", "model_settings.config.rels")) or re.search(r"plate_\d+\.json", name): continue
            data = a.read(name)
            if name.endswith("project_settings.config"):
                data = json.dumps({k: v for k, v in json.loads(data).items() if k in known}, indent=4).encode()
            if name.endswith("3dmodel.model"):
                data = re.sub(rb' <metadata name="OrcaSlicer">.*?</metadata>\n', b"", data).replace(b'"Title"></', "\"Title\">Luno, le lapin à fabriquer</".encode())
            if name.endswith("model_settings.config"):
                data = re.sub(rb' *<metadata key="gcode_file"[^\n]*\n', b"", data)
                data = re.sub(rb'"assemble_\d+"(?=/>.*?key="name" value="(\w+)_1")', rb'"\1"', data, flags=re.S)
                data, n = re.subn(rb'normal_part(">\s*<metadata key="name" value="sans-support)', rb"support_blocker\1", data)
                assert n == 1
            b.writestr(name, data)
    again = pathlib.Path(tempfile.mkdtemp())
    subprocess.run([orca, "--debug", "1", "--allow-newer-file", "--slice", "0", "--outputdir", str(again), "--export-3mf", "verif.3mf", str(dst)], env={**os.environ, "QT_QPA_PLATFORM": "offscreen"}, capture_output=True)
    result = json.loads((again / "result.json").read_text())
    assert result["return_code"] == 0 and len(result["sliced_plates"]) == len(PLATES), result
    for plate in re.findall(r"<plate>.*?</plate>", zipfile.ZipFile(again / "verif.3mf").read("Metadata/slice_info.config").decode(), re.S):
        get = lambda key: re.search(rf'key="{key}" value="([^"]*)"', plate)[1]
        grams = ", ".join(f"n°{i} {float(g):.0f} g" for i, g in re.findall(r'<filament id="(\d+)".*?used_g="([^"]*)"', plate))
        warn = sorted(set(re.findall(r'<warning msg="([^"]*)"', plate)))
        print(f"{PLATES[int(get('index')) - 1][0]:26}{int(get('prediction')) // 3600:3} h {int(get('prediction')) % 3600 // 60:02}   {grams}   {' '.join(warn)}")
    print(dst.name, dst.stat().st_size // 1000, "Ko, découpé dans", again)


if __name__ == "__main__":
    main(*sys.argv[1:3])
