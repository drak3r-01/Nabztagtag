# Monter Luno, étape par étape

Écrit par `livre.py` à partir de `../3d/montage.py` : ne le change pas à la main. Les mêmes étapes, animées : [la vue 3D](https://claude.ai/artifact/FYFEzcLZPnx7W2qgXK6wgS), « Montage ».

## 1. Les axes des oreilles

![Étape 1](images/etape-1.jpg)

*Il faut : 2 × Axe d'oreille, 2 × Aimant diamétral 6 × 2,5 mm, 2 × Joint torique 9 × 2 mm, 2 × Roue d'oreille.*

1. Colle l'aimant diamétral au bout de l'axe, au ras du plastique.
2. Passe le joint torique dans la gorge de la roue de 20 dents.
3. Enfile la roue sur l'axe, son moyeu fendu vers la collerette de l'axe.
4. Recommence pour la deuxième oreille.

> La roue doit tourner sur l'axe **en forçant un peu** : c'est l'embrayage. Trop libre ? Un joint plus serré, ou deux tours de ruban adhésif sous le joint. Avant de coller l'aimant, vérifie sur la page de Luno que le capteur le voit.

## 2. Les moteurs

![Étape 2](images/etape-2.jpg)

*Il faut : 2 × Moteur 28BYJ-48, 5 V, 4 × Vis M3 × 10, tête cylindrique, 4 × Écrou M3, 1 × Châssis.*

1. Glisse chaque moteur par l'avant du châssis, son axe dans l'encoche et tourné vers l'extérieur.
2. Le capot bleu et les fils vont vers le bas.
3. Fixe-le avec deux vis M3 × 10 et deux écrous, écrous à l'intérieur.

> Serre les quatre vis à moitié, vérifie que l'axe est centré dans l'encoche, puis finis de serrer.

## 3. Les axes dans le châssis

![Étape 3](images/etape-3.jpg)

*Il faut : 2 × Clip d'axe.*

1. Enfile chaque axe par l'extérieur, l'aimant en premier.
2. Pousse le clip dans la rainure de l'axe, par le dessus, à l'intérieur du châssis.

> L'axe doit tourner librement entre les doigts et ne plus pouvoir sortir.

## 4. Les roues des moteurs

![Étape 4](images/etape-4.jpg)

*Il faut : 2 × Roue du moteur.*

1. Pousse la roue de 30 dents sur l'axe de chaque moteur, ses méplats en face des méplats de l'axe.
2. Fais un tour complet à la main, doucement, en tenant la roue d'oreille.

> Les dents s'engrènent sans point dur. Sinon, desserre le moteur, recentre-le et resserre.

## 5. Les cartes des moteurs

![Étape 5](images/etape-5.jpg)

*Il faut : 2 × Carte moteur ULN2003, 4 × collier de serrage.*

1. Pose chaque carte ULN2003 sur le flanc du châssis, sur un carré de mousse adhésive, ses LED vers le haut et ses broches IN1 à IN4 vers le bas.
2. Passe deux colliers de serrage dans les fentes, autour de la carte.
3. Branche le connecteur blanc du moteur : il n'entre que dans un sens.

> Ne serre pas les colliers à fond : ils tiennent la carte, ils ne doivent pas la plier.

## 6. L'ESP32

![Étape 6](images/etape-6.jpg)

*Il faut : 1 × ESP32-S3-DevKitC-1 N16R8, 2 × collier de serrage.*

1. Soude tes fils au bout des broches de l'ESP32 et isole-les à la gaine thermorétractable. Il n'y a pas la place pour des fiches derrière lui.
2. Présente la carte à l'arrière du châssis, l'antenne en haut et les deux prises USB en bas.
3. Attache-la avec deux colliers, par les quatre fentes.

> L'antenne doit rester devant la fenêtre du châssis, sans fil ni métal autour d'elle.

## 7. La petite carte d'alimentation

![Étape 7](images/etape-7.jpg)

*Il faut : 1 × Petite carte d'alimentation, 1 × collier de serrage.*

1. Soude la petite carte d'après le plan de ce livre et contrôle-la au multimètre.
2. Pose-la à côté de l'ESP32, sur deux carrés de mousse adhésive.
3. Un collier passe par la fente du bas et par la fenêtre du châssis.

> La mousse éloigne les soudures du châssis. La puce va en haut, le condensateur en bas.

## 8. Les capteurs d'angle

![Étape 8](images/etape-8.jpg)

*Il faut : 2 × Capteur d'angle AS5600, 1 × Plateau des capteurs.*

1. Soude cinq fils sur chaque AS5600 : VCC, GND, DIR, SCL et SDA. DIR se relie au GND.
2. Glisse chaque capteur dans son cadre, la puce vers l'extérieur.
3. Un point de colle dans deux coins.

> Les deux capteurs sont dos à dos. Chacun regarde l'aimant de son côté.

## 9. Le plateau et la rehausse

![Étape 9](images/etape-9.jpg)

*Il faut : 4 × Vis M3 × 10, tête cylindrique, 1 × Rehausse du lecteur.*

1. Descends le plateau entre les deux axes, capteurs vers le bas.
2. Pose la rehausse dessus, ses quatre pattes sur les quatre trous. Sans lecteur de badges, passe-t'en.
3. Serre le tout avec quatre vis M3 × 10 : elles traversent la rehausse et le plateau, et se vissent dans le châssis.

> Il reste un peu plus d'un millimètre entre chaque aimant et sa puce. S'ils se touchent, l'aimant dépasse de l'axe.

## 10. Le lecteur de badges

![Étape 10](images/etape-10.jpg)

*Il faut : 1 × Lecteur de badges PN532 V3, 1 × collier de serrage.*

1. Mets l'interrupteur 1 du PN532 sur ON et le 2 sur OFF : c'est le mode I²C.
2. Soude quatre fils : GND, VCC, SDA et SCL.
3. Pose le lecteur sur les deux piliers de la rehausse, puces vers le haut, avec un peu de mousse adhésive.
4. Passe un collier de 15 cm dans les deux piliers et par-dessus la carte, entre la puce et les interrupteurs. Serre sans plier la carte.

> Le lecteur est facultatif. Tu peux l'ajouter plus tard : il faut alors ressortir les quatre vis pour glisser la rehausse dessous.

## 11. Le haut-parleur et la prise

![Étape 11](images/etape-11.jpg)

*Il faut : 1 × Socle, 1 × Haut-parleur 4 Ω, 3 W, 1 × Prise USB-C femelle sur carte.*

1. Soude un fil rouge sur VBUS et un fil noir sur GND de la prise USB-C.
2. Descends la prise dans son logement, pousse-la vers l'extérieur, cale-la avec un câble branché, puis colle-la.
3. Colle le haut-parleur dans sa cuvette, la membrane vers le bas.

> Pour la prise, prends une **colle époxy** à deux composants, et mets-en aussi derrière la carte : c'est elle seule qui la retient quand tu branches un câble. Pour le haut-parleur, colle le bord, jamais la membrane.

## 12. L'anneau de lumières

![Étape 12](images/etape-12.jpg)

*Il faut : 1 × Anneau de douze lumières, 1 × Anneau lumineux.*

1. Coupe douze lumières d'un seul tenant, au milieu des pastilles de cuivre.
2. Soude trois fils du côté DIN, puis colle le ruban autour de la petite paroi, lumières vers l'extérieur.
3. Pars de la prise, passe devant, et arrête-toi à l'ouverture de l'ESP32.
4. Pose l'anneau translucide par-dessus. Il reste libre : c'est le corps qui le bloquera, à l'étape 21.

> Les flèches imprimées sur le ruban montrent le sens du signal. Il entre par DIN, à côté de la prise.

## 13. Le châssis sur le socle

![Étape 13](images/etape-13.jpg)

*Il faut : 4 × Vis M3 × 10, tête fraisée.*

1. Pose le châssis sur le socle. Les prises de l'ESP32 tombent dans l'ouverture arrière.
2. Retourne le tout et visse quatre vis M3 × 10 à tête fraisée, par dessous.

> Les têtes doivent être au ras : Luno est posé dessus.

## 14. Le support du ventre

![Étape 14](images/etape-14.jpg)

*Il faut : 1 × Support du ventre, 3 × Ruban WS2812B, 60 lumières par mètre, 1 × Ampli MAX98357A, 2 × collier de serrage, 1 × Radar de présence HLK-LD2410C.*

1. Colle trois lumières devant, d'une seule chaîne. La première est du côté gauche de Luno.
2. Attache l'ampli derrière avec deux colliers, son bornier en haut.
3. Colle le radar devant sa fenêtre, ses antennes vers l'avant et sa puce vers l'arrière.

> Rien de métallique ne doit passer devant le radar.

## 15. Le support sur le socle

![Étape 15](images/etape-15.jpg)

*Il faut : 2 × Vis M3 × 16, tête cylindrique.*

1. Pose le support devant le châssis, sur ses deux plots.
2. Visse deux vis M3 × 16 par dessous.

> **Arrête-toi ici et essaie tout.** Le mécanisme est entier et accessible : branche, teste les moteurs, les lumières, le son et les capteurs avant de fermer.

## 16. Préparer le corps

![Étape 16](images/etape-16.jpg)

*Il faut : 1 × Corps, 8 × Vis M3 × 8, tête fraisée, 1 × Queue, 1 × Vis M3 × 10, tête cylindrique.*

1. Visse quatre vis M3 × 8 à tête fraisée dans la niche du visage, et quatre sur le bord du haut. Au ras du plastique.
2. Présente la queue à l'arrière et visse-la par l'intérieur avec une vis M3 × 10.

> Il faut des vis en **acier** : l'inox n'est presque pas attiré par un aimant.

## 17. Le nez

![Étape 17](images/etape-17.jpg)

*Il faut : 1 × Visage deux écrans, 1 × Nez.*

1. Pousse le nez dans son trou, par l'arrière du visage.
2. Une goutte de colle sur sa collerette.

> Essuie tout de suite la colle qui déborde : elle blanchit le plastique.

## 18. Les écrans et leur cadre

![Étape 18](images/etape-18.jpg)

*Il faut : 2 × Écran rond GC9A01, 1,28 pouce, 1 × Cadre des écrans.*

1. Retire le film des écrans et essaie-les une dernière fois.
2. Pose chaque écran dans son creux, la vitre vers l'avant et **les huit broches en bas**.
3. Pousse les quatre picots du cadre dans les trous du visage : il serre les deux écrans.
4. Une goutte de colle sur chaque picot, jamais sur un écran.

> Le programme retourne l'image, parce que les broches sont en bas. Sur la table, des yeux à l'envers sont donc normaux.

## 19. Les aimants, le micro et la lumière du nez

![Étape 19](images/etape-19.jpg)

*Il faut : 1 × Ruban WS2812B, 60 lumières par mètre, 4 × Aimant 6 × 2 mm, 1 × Micro INMP441.*

1. Colle un aimant de 6 × 2 mm dans chacun des quatre creux, au ras du plastique.
2. Colle le micro dans son rond, la puce vers l'arrière. Son petit trou tombe en face de celui du visage.
3. Colle une lumière derrière le nez, et branche les fiches Dupont sur les broches des écrans.

> Les aimants n'ont pas de sens à respecter : ils attirent des vis, pas d'autres aimants.

## 20. Préparer la calotte

![Étape 20](images/etape-20.jpg)

*Il faut : 1 × Calotte, 1 × Touche TTP223B, 4 × Aimant 6 × 2 mm.*

1. Soude trois fils sur la touche TTP223 : GND, VCC et SIG.
2. Colle-la bien à plat dans son creux, sous le sommet.
3. Colle un aimant de 6 × 2 mm dans chacun des quatre creux du bord.

> Aucun vide entre la touche et le plastique, sinon elle sent mal la main.

## 21. Descendre le corps

![Étape 21](images/etape-21.jpg)

*Il faut : 4 × Vis M3 × 20, tête cylindrique.*

1. Fais passer les fils du visage et de la calotte par les ouvertures.
2. Descends le corps bien droit sur le mécanisme.
3. Visse quatre vis M3 × 20 par dessous.

> Ne force pas. Si le corps s'arrête, un fil ou un collier dépasse.

## 22. Les oreilles

![Étape 22](images/etape-22.jpg)

*Il faut : 2 × Oreille, 2 × Cœur de l'oreille, 2 × Vis M3 × 30, tête cylindrique.*

1. Emboîte chaque oreille dans le six-pans de son axe, son cœur de couleur vers l'extérieur.
2. Serre la vis M3 × 30, sans forcer.

> L'oreille doit tourner avec l'axe, sans frotter le corps.

## 23. Le visage

![Étape 23](images/etape-23.jpg)

1. Branche les fils du visage par la niche et range-les derrière.
2. Approche le visage : les aimants le mettent en place tout seuls.

> Pour le retirer, tire sur l'encoche du bas avec un ongle.

## 24. La calotte

![Étape 24](images/etape-24.jpg)

1. Branche les trois fils de la touche.
2. Pose la calotte : elle se centre sur le bord et tient par ses aimants.

> Ne mets pas la main dessus quand tu branches Luno : la touche se règle à cet instant.

## 25. Étalonner, puis les cache-vis

![Étape 25](images/etape-25.jpg)

*Il faut : 2 × Cache-vis.*

1. Étalonne les oreilles, comme l'explique la page « Étalonner les oreilles ».
2. Pousse un cache-vis au centre de chaque oreille, sans colle.

> Sans colle, tu pourras le ressortir pour atteindre la vis.
