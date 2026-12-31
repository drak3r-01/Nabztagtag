# La liste du matériel

Les prix sont des **ordres de grandeur pour des modules génériques, estimés de mémoire et non relevés chez un vendeur**. Compte environ 60 à 70 € pour la version complète, 35 à 40 € pour la plus simple, sans le filament.

## Toujours

| Pièce | Quantité | Ce qu'il faut vérifier en achetant | Environ |
|---|---|---|---|
| ESP32-S3-DevKitC-1, version **N16R8** | 1 | 16 Mo de flash et 8 Mo de PSRAM. Broches soudées vers le dessous. | 10 € |
| Moteur 28BYJ-48 **5 V** avec sa carte ULN2003 | 2 | La version 5 V, pas la 12 V. | 6 € les deux |
| Touche capacitive TTP223 | 1 | | 1 € |
| Ruban WS2812B **5 V, 60 lumières par mètre**, 10 mm de large | 18 lumières (30 cm) | Prends un mètre : il se coupe entre chaque lumière. | 6 € |
| Puce 74AHCT125 (ou 74HCT125), format DIP-14 | 1 | Pas un 74HC125 : il ne lirait pas bien le signal de 3,3 V. | 1 € |
| Résistance 330 Ω, condensateur 1000 µF 10 V | 1 de chaque | Condensateur de 10 mm de diamètre, 12 mm de haut au plus, ou couché. | 1 € |
| Plaque à trous, 18 × 34 mm | 1 | Une plus grande se recoupe. | 1 € |
| Prise USB-C femelle sur petite carte | 1 | **Avec ses deux résistances de 5,1 kΩ** (marquées 512), sinon un chargeur USB-C vers USB-C ne donne rien. Carte de 13,5 × 9 mm au plus. | 1 € |
| Chargeur USB 5 V, **3 A** | 1 | | 10 € |

## Conseillé

| Pièce | Quantité | À quoi ça sert | Environ |
|---|---|---|---|
| Capteur d'angle AS5600, carte de 23 mm | 2 | Savoir où est l'oreille, et sentir qu'on la tourne. Sans lui, il compte ses pas, et il faut mettre les oreilles droites avant de le brancher. | 5 € les deux |
| Aimant rond 6 × 2,5 mm **diamétral** | 2 | Souvent livré avec le capteur. Un aimant ordinaire (axial) ne marche pas : le nord et le sud doivent être sur les côtés. | compris |

## Au choix

| Module | Pièce | Environ |
|---|---|---|
| Deux yeux ronds | 2 écrans GC9A01 de 1,28 pouce, 240 × 240, SPI | 10 € |
| *ou* un seul écran | 1 écran ST7789 de 1,9 pouce, 170 × 320, SPI | 7 € |
| Voix et musique | 1 ampli MAX98357A et 1 haut-parleur 4 Ω 3 W de 40 mm, 20 mm de haut au plus | 7 € |
| Il t'écoute | 1 micro INMP441, carte ronde de 14 mm | 3 € |
| Badges | 1 lecteur PN532 (carte rouge « V3 ») et des étiquettes NTAG213 ou Mifare | 7 € |
| Il te voit arriver | 1 radar HLK-LD2410C | 4 € |

## Vis et petites fournitures

| Pièce | Quantité | Où |
|---|---|---|
| Vis M3 × 30, tête cylindrique | 2 | les oreilles |
| Vis M3 × 20, tête cylindrique | 4 | le corps, par dessous |
| Vis M3 × 16, tête cylindrique | 2 | le support du ventre |
| Vis M3 × 10, tête fraisée | 4 | le châssis sur le socle |
| Vis M3 × 10, tête cylindrique | 9 | moteurs (4), plateau des capteurs (4), queue (1) |
| Écrou M3 | 4 | les moteurs |
| Vis M3 × 8, tête fraisée, en **acier** (pas en inox) | 8 | ce que les aimants attirent : visage (4) et calotte (4) |
| Aimant rond 6 × 2 mm, ordinaire | 8 | visage (4) et calotte (4). Ne les confonds pas avec les deux aimants diamétraux des oreilles |
| Joint torique 9 × 2 mm | 2 | l'embrayage des oreilles |
| Colliers de serrage, 2,5 mm de large | une dizaine | cartes et fils |
| Mousse adhésive double face, colle | un peu | touche, lecteur, radar, lumières |
| Fil souple : 0,3 mm² pour le 5 V et le GND, 0,1 mm² pour le reste | 3 m et 5 m | |
| Connecteurs JST-XH ou Dupont | 4 broches et plus | entre le mécanisme et le visage, et entre le mécanisme et la calotte, pour pouvoir les retirer |
| Filament PLA mat clair, pour le corps | 260 g | pas de filament chargé en carbone ou en métal : il gêne le Wi-Fi, les badges et le radar |
| Filament PETG, pour la mécanique | 120 g | |
| Filament PLA : accent, noir, translucide | 15 g de chaque | |

## Outils

Une imprimante 3D avec un plateau de 180 mm au moins, un fer à souder, un multimètre, un pied à coulisse, un tournevis pour chaque vis.
