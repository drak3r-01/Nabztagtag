#!/usr/bin/env python3
"""Rassemble ce que PlatformIO a construit : un fichier pour la première
installation (à écrire à l'adresse 0), un autre pour les mises à jour par la page de Luno."""
import pathlib, shutil

here = pathlib.Path(__file__).parent
build, out = here / ".pio/build/luno", here / "sortie"
boot = next(pathlib.Path.home().glob(".platformio/packages/framework-arduinoespressif32*/tools/partitions/boot_app0.bin"))
image = b""
for at, file in [(0x0, build / "bootloader.bin"), (0x8000, build / "partitions.bin"), (0xE000, boot), (0x10000, build / "firmware.bin")]:
    part = file.read_bytes()
    assert len(image) <= at, f"{file.name} serait écrit sur la partie d'avant"
    image = image.ljust(at, b"\xff") + part
out.mkdir(exist_ok=True)
(out / "luno-premiere-installation.bin").write_bytes(image)
shutil.copy(build / "firmware.bin", out / "luno-mise-a-jour.bin")
print(*(f"{f.name} : {f.stat().st_size // 1024} Ko" for f in sorted(out.iterdir())), sep="\n")
