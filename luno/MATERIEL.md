# La liste du matériel

Une référence précise par pièce, avec sa page. Prix TTC et stocks **lus le 1er janvier 2027**, parfois sur une copie récente de la page : ils bougent, regarde avant de payer. La version complète revient à environ **102 € d'électronique et d'aimants**, sans les ports, les vis ni le filament.

## TinyTronics (Pays-Bas)

| Pièce | Référence | Nombre | Prix | Cotes de la page |
|---|---|---|---|---|
| Moteur 28BYJ-48, **5 V** | [007485](https://www.tinytronics.nl/en/mechanics-and-actuators/motors/stepper-motors/28byj-48-stepper-motor-5v) | 2 | 2,50 € | Ø 28 mm, 19 mm d'épaisseur, axe de 5 mm |
| Carte moteur ULN2003 | [007486](https://www.tinytronics.nl/en/mechanics-and-actuators/motor-controllers-and-drivers/stepper-motor-controllers-and-drivers/uln2003-stepper-motor-driver-module) | 2 | 3,00 € | 35 × 32 mm |
| Capteur d'angle AS5600, **aimant diamétral compris** | [004634](https://www.tinytronics.nl/en/sensors/magnetic-field/as5600-magnetic-angle-sensor-encoder-module) | 2 | 3,00 € | 23 × 23 mm |
| Touche TTP223B, petit modèle | [000953](https://www.tinytronics.nl/en/sensors/touch/touch-module-ttp223b-1-channel-small) | 1 | 1,00 € | 15 × 11 mm |
| Haut-parleur 4 Ω 3 W | [000272](https://www.tinytronics.nl/en/audio/speakers/speakers/small-speaker-4%CF%89-3w) | 1 | 2,00 € | Ø 39 mm, 18 mm de haut |
| Ruban WS2812B, 60 lumières par mètre, 1 m | [000438](https://www.tinytronics.nl/en/lighting/led-strips/led-strips/worldsemi-ws2812b-digital-5050-rgb-led-strip-60-leds-1m) | 1 | 11,50 € | 10 mm de large. Il en faut 30 cm |
| Puce SN74AHCT125N, DIP-14 | [003161](https://www.tinytronics.nl/en/components/ics-and-microcontroller-chips/ics/sn74ahct125n-4-channel-level-converter-3.3v-to-5v-14-pin-dip) | 1 | 1,00 € | délai de 2 à 4 semaines annoncé |
| Condensateur 1000 µF 25 V, lot de 5 | [AISHI](https://www.tinytronics.nl/en/components/capacitors/aishi-elektrolytic-capacitor-1000uf-25v-5-pieces) | 1 | 1,10 € | 22 mm de long au plus |
| Plaque à trous 2 × 8 cm, à recouper | [PCB2x8DUB](https://www.tinytronics.nl/en/tools-and-mounting/prototyping-supplies/experiment-pcbs/experiment-pcb-2cm*8cm-double-sided) | 1 | 0,60 € | à couper à 18 × 34 mm |

Ajoute une résistance de 330 Ω, 1/4 W (n'importe laquelle).

## Otronic (Pays-Bas, livre en France)

| Pièce | Référence | Nombre | Prix | Cotes de la page |
|---|---|---|---|---|
| Carte ESP32-S3 **N16R8**, 44 broches, deux USB-C | [OT1022](https://www.otronic.fr/fr/esp32-s3-n16r8-carte-de-developpement-16-mo-de-flash-et-8-mo-de-psram) | 1 | 9,95 € | non données : la place prévue est de 28 × 70 mm |
| Micro INMP441, carte ronde | [OT6767](https://www.otronic.nl/en/omnidirectional-microphone-inmp441-mems-3-3v) | 1 | 6,10 € | 14 × 14 mm |
| Ampli MAX98357A | [OT6745](https://www.otronic.nl/en/i2s-dac-with-3w-amplifier-max98357a) | 1 | 5,35 € | non données. Le modèle d'Adafruit, dont il reprend la description, fait [19,4 × 17,8 mm](https://www.adafruit.com/product/3006) |
| Prise USB-C femelle sur carte | [OT2308](https://www.otronic.nl/en/usb-c-female-socket-breakout-board) | 1 | 0,90 € | 14,3 × 9 × 3,1 mm |
| Chargeur 5 V **3 A, sortie USB-A** | [OT4742](https://www.otronic.nl/en/power-supply-5v-3a-adapter-usb-female-universal) | 1 | 6,49 € | |

Avec ce chargeur, prends un **câble USB-A vers USB-C** donné pour 3 A. La page de la prise ne dit pas si elle a ses deux résistances de 5,1 kΩ : sans elles, un chargeur à sortie USB-C ne donnerait rien, alors qu'un chargeur USB-A marche toujours.

L'original d'Espressif, [ESP32-S3-DevKitC-1-N16R8](https://www.tinytronics.nl/en/development-boards/microcontroller-boards/with-wi-fi/espressif-esp32-s3-devkitc-1-n16r8-16mb-flash-8mb-psram) (63 × 26 mm, 20 €), convient aussi, avec 2 à 4 semaines de délai. Les broches doivent être dans le même ordre que sur le [plan d'Espressif](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html) : lis les noms imprimés sur la carte, ce sont eux qui comptent.

## OpenELAB, Kubii, Supermagnete

| Pièce | Référence | Nombre | Prix | Cotes de la page |
|---|---|---|---|---|
| Radar **HLK-LD2410C** (le C compte) | [OpenELAB](https://openelab.io/products/hlk-ld2410c-24ghz-human-precense-radar-module) | 1 | 2,90 € | 16 × 22 mm. Pas une version longue de 7 × 35 mm |
| Lecteur de badges PN532 **V3**, avec une carte et un porte-clés | [TB-PN532-V3, OpenELAB](https://openelab.io/products/pn532-nfc-rfid-v3-kit-unsoldered-header) | 1 | 3,10 € | 42 × 40 mm |
| Écran rond GC9A01 **Waveshare 19192** | [WV19192, Kubii](https://www.kubii.com/en/displays-supports/3242-128inch-round-lcd-screen-3272496305625.html) | 2 | 14,95 € | carte **ronde** de 37,5 mm, 40,4 mm avec sa languette, câble compris |
| Aimant 6 × 2 mm, lot de 10 | [S-06-02-N](https://www.supermagnete.fr/eng/disc-magnets-neodymium/disc-magnet-6mm-2mm_S-06-02-N) | 1 | 3,10 € | visage et calotte |

**Attention aux écrans.** Il existe un GC9A01 moins cher sur une carte **rectangulaire de 36 × 44 mm** (TinyTronics, Otronic, AliExpress) : il n'entre pas dans la tête.

*Au lieu des deux écrans ronds*, un seul écran large : [Waveshare 23822](https://www.waveshare.com/1.9inch-lcd-module.htm), ST7789 de 1,9 pouce, 51,2 × 27,3 mm.

## Ce qui est facultatif

Obligatoires : carte ESP32, moteurs et leurs cartes, touche, ruban, puce 74AHCT125, condensateur, résistance, plaque, prise, chargeur, aimants de 6 × 2 mm. Conseillés : les capteurs d'angle. Tout le reste se rajoute plus tard.

## Vis et petites fournitures

| Pièce | Quantité | Où |
|---|---|---|
| Vis M3 × 30, tête cylindrique | 2 | les oreilles |
| Vis M3 × 20, tête cylindrique | 4 | le corps, par dessous |
| Vis M3 × 16, tête cylindrique | 2 | le support du ventre |
| Vis M3 × 10, tête fraisée | 4 | le châssis sur le socle |
| Vis M3 × 10, tête cylindrique | 9 | moteurs (4), plateau des capteurs (4), queue (1) |
| Écrou M3 | 4 | les moteurs |
| Vis M3 × 8, tête fraisée **DIN 7991**, en **acier** (pas en inox) | 8 | ce que les aimants attirent : visage (4) et calotte (4) |
| Aimant rond 6 × 2 mm, ordinaire | 8 | visage (4) et calotte (4), pris dans le lot de 10. Ne les confonds pas avec les deux aimants diamétraux des oreilles |
| Joint torique en caoutchouc (NBR), **9 mm d'intérieur, 2 mm d'épaisseur** | 2 | l'embrayage des oreilles |
| Colliers de serrage, 2,5 mm de large | une dizaine | cartes et fils |
| Mousse adhésive double face, colle | un peu | touche, lecteur, radar, lumières |
| Fil souple : 0,3 mm² pour le 5 V et le GND, 0,1 mm² pour le reste | 3 m et 5 m | |
| Connecteurs JST-XH ou Dupont | 4 broches et plus | entre le mécanisme et le visage, et entre le mécanisme et la calotte, pour pouvoir les retirer |
| Filament PLA mat clair, pour le corps | 260 g | pas de filament chargé en carbone ou en métal : il gêne le Wi-Fi, les badges et le radar |
| Filament PETG, pour la mécanique | 120 g | |
| Filament PLA : accent, noir, translucide | 15 g de chaque | |

## Outils

Une imprimante 3D avec un plateau de 180 mm au moins, un fer à souder, un multimètre, un pied à coulisse, un tournevis pour chaque vis.

## D'où viennent les choix et les cotes

**Les choix.** Des modules courants, peu chers, vendus par plusieurs boutiques, documentés, et qui ont une bibliothèque pour l'ESP32. La carte N16R8 parce qu'elle a la mémoire pour le son et les deux écrans, et assez de broches. Le moteur 28BYJ-48 parce qu'il est lent, peu bruyant et marche en 5 V. L'AS5600 parce qu'il mesure l'angle sans contact.

| Cote utilisée | Source | Confiance |
|---|---|---|
| Moteur : Ø 28 mm, 20 mm d'épaisseur, axe de 5 mm et 3 mm entre méplats | [ProtoSupplies](https://protosupplies.com/product/stepper-motor-with-uln2003a-driver-board/) | bonne |
| Moteur : trous à 35 mm, axe décalé de 8 mm | [KapyCAD](https://kapycad.com/en/academy/power-and-motors/28byj-48-and-uln2003). [BerryBase](https://www.berrybase.de/en/28byj-48-stepper-motor-5v-dc-uln2003a-driver-board) écrit 32 mm | **à mesurer** |
| Écran rond : 32,4 mm visibles, carte de 37,5 mm | [Waveshare](https://www.waveshare.com/1.28inch-lcd-module.htm) | bonne |
| Écran rond : verre de 35,6 × 37,7 mm, 1,56 mm d'épaisseur | [fiche Midas](https://www.farnell.com/datasheets/3799732.pdf) d'un écran de même taille | moyenne : `cale-ecran` le vérifie |
| Écran rond : largeur de sa languette, 22 mm au plus | supposée, le plan n'a pas pu être lu | **à mesurer** |
| Écran large : 51,2 × 27,3 mm, 42,7 × 22,7 mm visibles | [Waveshare](https://www.waveshare.com/1.9inch-lcd-module.htm) | bonne |
| Radar, capteurs, touche, cartes moteur, haut-parleur, micro | pages des produits ci-dessus | bonne |
| Lecteur de badges : 42,7 × 40,4 mm | [ShillehTek](https://shillehtek.com/blogs/shillehtek-product-manuals/pn532-nfc-rfid-reader-writer-module-v3-manual) | bonne, il est collé à la mousse |
| Aimant diamétral 6 × 2,5 mm | taille habituelle, la page du capteur ne la donne pas | `cale-essai` le vérifie |
| Carte ESP32 et ampli d'Otronic | pas de cote sur leur page | de la marge est prévue, ils tiennent par des colliers |
| Jeux entre les pièces, formes, engrenages | calculés et choisis pour ce lapin | à confirmer en imprimant le plateau 1 |
