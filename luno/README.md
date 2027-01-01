# Luno, un lapin à imprimer et à programmer

![Luno](images/luno.jpg)

Luno est un lapin connecté **original** : sa forme, son nom, ses sons et ses lumières sont à lui. Il fait ce que faisait le lapin de 2006 (parler, écouter, danser, montrer la météo, lire des badges) avec un ESP32-S3, des pièces imprimées et le serveur de ce dépôt.

> **Ce qui est vérifié, et ce qui ne l'est pas.** Aucun Luno n'a encore été construit.
>
> | Vérifié | Comment |
> |---|---|
> | Le cœur du programme | Essayé avec le vrai serveur sur un Luno émulé : 15 scénarios, de la connexion à la coupure du serveur |
> | La partie ESP32 | Elle se compile sans erreur. Elle n'a jamais tourné sur une carte |
> | Les pièces 3D | Calculées : fermées, sans paroi trop fine, elles s'emboîtent sans se toucher, chaque partie se monte sans accrocher, les oreilles font le tour. Jamais imprimées |
| Le projet pour la Bambu Lab H2D | Ses 9 plateaux se découpent sans erreur dans OrcaSlicer 2.5.3, avec les réglages officiels de Bambu Lab. Pas ouvert dans Bambu Studio, jamais imprimé |
> | Le câblage | Comparé automatiquement au programme. Les tensions et les broches viennent des fiches techniques. Jamais branché |
>
> Attends-toi donc à quelques retouches. Achète et essaie dans l'ordre du guide : chaque étape vérifie la suivante avant que tu aies tout collé.

## Ce qu'il y a dans le dossier

| | |
|---|---|
| [`3d/luno-h2d.3mf`](3d/luno-h2d.3mf) | le projet pour la Bambu Lab H2D : 9 plateaux, réglages compris |
| [`3d/stl/`](3d/stl) | les pièces, déjà posées comme il faut sur le plateau |
| [`3d/luno.py`](3d/luno.py) | le dessin, pour changer une cote et tout recalculer |
| [`cablage/schema.svg`](cablage/schema.svg) | le schéma de câblage (aussi en PDF, PNG, et en tableau dans `branchements.csv`) |
| [`MATERIEL.md`](MATERIEL.md) | la liste de tout ce qu'il faut acheter |
| [`firmware/`](firmware) | le code source |
| [`simulation/`](simulation) | le lapin animé en 3D |

## 1. Choisir ses modules

Seuls l'ESP32, les deux moteurs, la touche et les lumières sont obligatoires. Le reste s'ajoute quand tu veux : tu montes le module, puis tu le coches sur la page de Luno.

| Module | Ce qu'il apporte | Sans lui |
|---|---|---|
| Deux écrans ronds | des yeux animés, qui regardent, clignent et sourient | deux lumières derrière des yeux translucides |
| Un écran large | les deux mêmes yeux sur un seul écran, un seul montage | |
| Ampli et haut-parleur | voix, musique, radio, sons | il répond avec ses yeux, ses oreilles et ses lumières |
| Micro | tu gardes la main sur sa tête et tu lui parles | un appui long ne fait rien |
| Lecteur de badges | un badge posé sur sa tête lance une action | |
| Radar de présence | il te salue quand tu reviens après 20 minutes d'absence | |
| Capteurs d'oreilles | il sent qu'on tourne ses oreilles et sait toujours où elles sont | il compte ses pas ; mets ses oreilles droites avant de le brancher |

Les trois visages (deux écrans, un écran, sans écran) tiennent par les mêmes aimants : tu en changes à la main, sans tournevis.

## 2. Mesurer, puis imprimer

1. Mesure tes composants au pied à coulisse et compare avec le haut de [`3d/luno.py`](3d/luno.py), partie « À MESURER ». Les cartes d'un même nom changent d'un vendeur à l'autre. Si une cote diffère de plus de 0,3 mm, corrige-la puis relance :

    ```sh
    pip install manifold3d numpy
    python3 luno.py        # refait les STL et dit si quelque chose se touche
    ```

2. Imprime **d'abord le plateau 1**, « Essais ». Il te dit si tes composants entrent, avant les longues impressions.

| Pièce d'essai | Ce qu'elle vérifie | Si ça ne va pas, dans `luno.py` |
|---|---|---|
| `cale-essai` | trois tailles de chaque trou, de la plus serrée (un point) à la plus lâche (trois points) : axe d'oreille, axe du moteur, aimant, vis M3 | le trou à deux points est celui des pièces. L'axe doit tourner librement, l'aimant entrer en forçant un peu. Sinon change `SLIDE`, `MOTOR_FIT`, `MAGNET_FIT` ou `SCREW` |
| `cale-ecran` | un écran rond dans son creux, broches du côté de la fente. Il doit entrer sans forcer, le dos du circuit bleu au ras du plastique ou un peu plus bas | `CARD` et `ROUND`, partie « À MESURER » |
| `cale-prise` | la prise USB-C dans son logement. Cale-la et colle-la une fois un câble branché, bien droit | `USB` |

3. Imprime le reste.

### Avec une Bambu Lab H2D

Ouvre [`luno-h2d.3mf`](3d/luno-h2d.3mf) dans Bambu Studio. Les pièces sont déjà posées, avec leurs parois, leur remplissage et leurs supports. Associe les cinq filaments à ceux de ton AMS, vérifie que le plateau choisi est le PEI texturé, puis découpe. Si Bambu Studio te signale un fichier d'une version plus récente, mets-le à jour.

![Les neuf plateaux](images/plateaux.jpg)

| Plateau | Filament | Durée | Poids |
|---|---|---|---|
| 1 Essais, en premier | PETG | 0 h 50 | 21 g |
| 2 Mécanique | PETG | 4 h 30 | 96 g |
| 3 Corps | PLA mat clair | 3 h | 150 g |
| 4 Socle et calotte | PLA mat clair | 4 h | 72 g |
| 5 Oreilles et queue | PLA mat clair **et** accent | 1 h 25 | 38 g |
| 6 Lumières | PLA translucide | 0 h 20 | 10 g |
| 7a Visage à deux écrans et son cadre | PLA noir | 0 h 42 | 18 g |
| *ou* 7b, *ou* 7c, les autres visages | PLA noir | 0 h 25 | 11 à 13 g |

Durées et poids sont calculés par OrcaSlicer. Compte environ 14 h 30 et 400 g pour un lapin. Un seul plateau demande deux couleurs à la fois : le cœur s'imprime dans l'oreille, il n'y a rien à coller.

Les choix, pièce par pièce :

| Pièce | Réglage | Pourquoi |
|---|---|---|
| Corps | debout, 3 parois, 15 %, bordure, **sans support** | c'est un tube ouvert, ses pentes tiennent seules |
| Calotte | couches de 0,12 mm, supports à l'intérieur seulement | un dessus lisse, des traces que personne ne voit. Les creux des aimants restent sans support |
| Oreilles | 4 parois, 8 % | légères : l'embrayage doit les tenir en l'air |
| Roues, axes, clips | PETG, 0,12 mm, 100 % | ce sont les pièces qui forcent |
| Châssis, supports de cartes | PETG, 3 ou 4 parois, 20 à 25 % | les moteurs tiédissent, le PLA ramollit vers 55 °C |
| Lumières, nez, yeux | translucide, 100 % | un remplissage à trous ferait des ombres |

**Pour ne pas bloquer les signaux**, n'utilise ni filament chargé en carbone ni filament « métal » : le carbone et le métal gênent le Wi-Fi, les badges et le radar. Le PLA et le PETG ordinaires les laissent passer. Les vis et les moteurs sont à 12 mm au moins de l'antenne de l'ESP32, et rien de métallique ne passe devant le lecteur ni devant le radar : `luno.py` le vérifie à chaque calcul.

### Avec une autre imprimante

Prends les STL, déjà posés dans le bon sens. Buse de 0,4 mm, couches de 0,2 mm, et les parois et remplissages du tableau ci-dessus. Il faut un plateau de 180 mm au moins.

| Fichier | Nombre | Couleur | Supports |
|---|---|---|---|
| `corps`, `socle` | 1 de chaque | corps | non |
| `calotte` | 1 | corps | oui, à l'intérieur seulement |
| `anneau-lumineux`, `nez` | 1 de chaque | translucide ou blanc | non |
| `chassis`, `plateau-capteurs`, `support-ventre` | 1 de chaque | au choix, PETG | non |
| `rehausse-lecteur`, avec le lecteur de badges | 1 | au choix | non |
| `axe-oreille`, `clip-axe`, `roue-oreille`, `roue-moteur` | 2 de chaque | au choix, PETG | non |
| `oreille` | 2 | corps | non |
| `coeur-oreille` (à coller), `pastille-oreille` | 2 de chaque | accent | non |
| `queue` | 1 | accent | un peu |
| `visage-deux-ecrans` **ou** `visage-un-ecran` **ou** `visage-simple` | 1 | noir | non |
| `cadre-ecrans`, avec `visage-deux-ecrans` seulement | 1 | noir | non |
| `oeil-simple`, avec `visage-simple` seulement | 2 | translucide ou blanc | non |

### Les marges prévues

| Endroit | Prévu | Ça marche encore jusqu'à |
|---|---|---|
| Axe d'oreille dans le châssis | 0,3 mm de jeu | trop serré : passe un foret de 8 mm à la main |
| Entre l'aimant et son capteur | 1,3 mm | 3 mm, d'après la fiche du capteur |
| Entre les deux roues | 0,15 mm de plus que l'exact | environ 0,2 mm d'écart |
| Entre deux pièces qui s'emboîtent | 0,3 mm de chaque côté, à peu près | un coup de lime si une couche a bavé |
| Au-dessus de la touche | 1,8 mm de plastique | réglable, voir le dépannage |

## 3. Installer le programme

Fais-le **avant de câbler**, avec la carte seule.

1. Il te faut un ordinateur avec Chrome ou Edge, et un câble USB-C qui transporte les données.
2. Branche la prise marquée « USB » ou « UART » de la carte.
3. Ouvre [l'outil d'Espressif](https://espressif.github.io/esptool-js/), clique sur *Connect* et choisis la carte. Si elle n'apparaît pas : garde *BOOT* appuyé, appuie une fois sur *RESET*, relâche *BOOT*.
4. Choisis le fichier `luno-premiere-installation.bin`, mets l'adresse **0x0**, puis *Program*.
5. Appuie sur *RESET*.

Avec un terminal, c'est la même chose :

```sh
pip install esptool
esptool --chip esp32s3 write-flash 0x0 luno-premiere-installation.bin
```

Pour construire toi-même le programme : ouvre `firmware/` dans VS Code avec l'extension PlatformIO, puis *Upload*. À chaque changement du dépôt, GitHub le construit aussi et range les deux fichiers dans l'onglet *Actions*, « luno », sous *Artifacts*.

## 4. Premiers réglages

1. Luno ouvre un réseau Wi-Fi nommé **Luno**, mot de passe **lapin-luno**. Connecte-toi avec ton téléphone.
2. La page de réglage s'ouvre. Sinon, va sur `http://192.168.4.1`.
3. Remplis le nom et le mot de passe de ton Wi-Fi (2,4 GHz), l'adresse du serveur et un mot de passe pour cette page. L'adresse du serveur est celle du site de ton lapin, sans `http://`, par exemple `192.168.1.20:8080`. Laisse les modules décochés pour l'instant.
4. Il redémarre. Sa page est maintenant sur `http://luno.local`, identifiant `luno`.
5. Il apparaît sur le site du serveur, à côté de ton autre lapin s'il est branché.

Le serveur est celui de ce dépôt, sans rien y changer. Le port **5222** doit aussi être ouvert vers ta machine. Voir le [guide du serveur](../README.md).

## 5. Câbler sur la table, un module à la fois

![Le schéma de câblage](cablage/schema.png)

**Trois règles avant tout :**

- **Une seule alimentation à la fois.** Débranche la prise de Luno avant de brancher l'USB de l'ESP32 à un ordinateur, et l'inverse. [Espressif le demande](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html).
- Avant le premier branchement, **mesure au multimètre** qu'il n'y a pas de contact entre 5 V et GND, ni entre 3V3 et GND. Mesure ensuite le 5 V, sans l'ESP32 dessus.
- Débranche tout avant de changer un fil.

Dans cet ordre, en essayant à chaque fois :

1. **L'alimentation** : prise USB-C, condensateur (la patte marquée − au GND), broches 5V et GND de l'ESP32. Il démarre et rejoint le Wi-Fi.
2. **Les lumières** : le 74AHCT125, la résistance, puis le ruban coupé en morceaux : 1 pour le nez, 3 pour le ventre, 12 pour l'anneau, 2 pour les yeux si tu n'as pas d'écran. Suis les flèches du ruban. L'anneau respire en violet quand le serveur répond ; il tourne en bleu tant qu'il le cherche.
3. **La touche** : pose un doigt, il fait un bruit ou remue.
4. **Les moteurs**, sans rien dessus. Les prises des moteurs entrent dans leur carte dans un seul sens.
5. **Les capteurs d'oreilles**. Chacun a son propre bus, car ils ont la même adresse. Relie leur broche DIR au GND.
6. **Le haut-parleur**, puis coche-le. Laisse libres les broches SD et GAIN de l'ampli.
7. **Le micro**, puis coche-le. Sa broche L/R va au GND.
8. **Les écrans**, puis choisis-les dans la liste. Les deux écrans partagent tous leurs fils sauf CS. Sur la carte bleue de 36 × 44 mm, des fils Dupont femelles se branchent sur les huit broches : rien à souder côté visage. SDA reçoit le fil MOSI, SCL le fil SCLK, RES le fil RST, BLK la lumière, VCC le 3,3 V. Les broches sont en bas une fois dans le visage, et le programme retourne l'image : des yeux à l'envers sur ta table, c'est normal.
9. **Le lecteur de badges** : [interrupteur 1 sur ON, 2 sur OFF](https://shillehtek.com/blogs/shillehtek-product-manuals/pn532-nfc-rfid-reader-writer-module-v3-manual), puis coche-le.
10. **Le radar**, puis coche-le. Il se nourrit de [5 V, sa sortie est en 3,3 V](https://www.sudo.is/docs/esphome/components/ld2410/HLK-LD2410C_manual_v1.00.pdf).

### Ce que tout cela consomme

| | Au plus, à peu près |
|---|---|
| Deux moteurs en marche | 480 mA |
| Lumières (limitées par le programme) | 450 mA |
| Ampli, au plus fort | 800 mA |
| ESP32, écrans, micro, capteurs, lecteur | 600 mA |
| Radar | 80 mA |
| **Total** | **2,4 A**, d'où le chargeur de 3 A |

Prends du fil de 0,3 mm² pour le 5 V et le GND. Le 3V3 vient du régulateur de l'ESP32 : n'y branche rien d'autre que ce que montre le schéma.

## 6. Monter le corps

![Vue éclatée](images/eclate.jpg)

La [simulation](simulation) montre chaque pièce à sa place : mets-la sur « Démonté » et touche une pièce pour lire son nom.

**Les axes d'oreilles**

1. Colle l'aimant au bout de l'axe, au ras. Vérifie avant de coller que le capteur le voit : la page de Luno le dit.
2. Passe le joint torique dans la gorge de la roue d'oreille, puis enfile la roue sur l'axe, le moyeu fendu vers l'extérieur. Elle doit tourner en forçant un peu : c'est l'embrayage. Elle glisse trop : mets un joint plus serré ou deux tours de ruban sous le joint.
3. Enfile l'axe par l'extérieur du châssis, puis pousse le clip dans sa rainure, à l'intérieur.

**Le châssis**

4. Glisse les moteurs par l'avant, leur axe vers l'extérieur. Quatre vis M3 × 10 et quatre écrous. Pousse la roue de 30 dents sur l'axe. Les deux roues doivent tourner sans point dur.
5. Attache les cartes des moteurs sur les flancs avec des colliers, l'ESP32 à l'arrière, prises vers le bas, et la petite carte d'alimentation à côté.
6. Visse le plateau des capteurs dessus, capteurs vers le bas entre les deux axes. Il doit rester environ 1 mm entre l'aimant et la puce, sans se toucher. Colle la rehausse sur le plateau, puis le lecteur de badges sur la rehausse, à la mousse.

**Le socle**

7. Colle le haut-parleur dans sa cuvette, la membrane vers le bas, et la prise USB-C dans son logement.
8. Colle les 12 lumières autour de la petite paroi, vers l'extérieur. Pars de la prise, passe par son côté gauche, puis devant, puis son côté droit, et arrête-toi à l'ouverture de l'ESP32.
9. Pose l'anneau. Visse le châssis (4 vis M3 × 10 fraisées, par dessous), puis le support du ventre (2 vis M3 × 16) avec ses trois lumières en haut, l'ampli derrière et le radar dans sa fenêtre, sous les lumières.

**À ce stade, tout le mécanisme est accessible. Branche-le et essaie tout avant de continuer.**

**Les aimants et leurs vis**

Le visage et la calotte tiennent par des petits aimants attirés par des vis en acier. Il n'y a pas de sens à respecter.

10. Visse huit vis M3 × 8 fraisées dans le corps, à ras : quatre dans la niche du visage, quatre sur le bord du haut. Il faut de l'acier : l'inox n'est presque pas attiré.
11. Colle un aimant de 6 × 2 mm dans chacun des huit creux, quatre derrière le visage et quatre sous la calotte. Au ras, sans dépasser.

**Le visage**

12. Pousse le nez par derrière, une goutte de colle, sa lumière derrière lui. Fais de même pour les yeux sans écran.
13. Avec deux écrans ronds : retire leur film, pose chacun dans son creux, la vitre vers l'avant et **les broches en bas**, près du nez. Essaie-les une dernière fois. Pousse ensuite les quatre picots du cadre dans les trous du visage : il serre les écrans. Une goutte de colle sur chaque picot, jamais sur un écran. Les aimants vont dans le cadre.
14. Pose le micro dans son creux. Son petit trou doit tomber en face du trou du visage.

![Le visage à deux écrans, vu de derrière : visage, écrans, cadre, micro](images/visage.jpg)

**La calotte**

15. Colle la touche à plat dans son creux, sous le sommet. Aucun vide entre elle et le plastique.

**Fermer : cinq gestes**

16. Visse la queue par l'intérieur du corps, puis descends le corps bien droit sur le mécanisme. Quatre vis M3 × 20 par dessous.
17. Emboîte chaque oreille dans le six-pans de son axe et serre la vis M3 × 30, sans forcer.
18. Branche les fils du visage par la niche, puis pose-le : il se met en place tout seul.
19. Branche la touche, puis pose la calotte.
20. Pousse le cache-vis de chaque oreille **après l'étalonnage**, sans colle : il faut pouvoir le ressortir.

**Pour rouvrir** : soulève la calotte, tu atteins le lecteur, la touche et les branchements. Tire le visage par l'encoche du bas, tu atteins les écrans et le micro. Pour l'ESP32, l'ampli ou le radar : retire les deux oreilles et les quatre vis du dessous, le corps se lève.

![Tout à l'intérieur](images/dedans.jpg)

## 7. Étalonner les oreilles

1. Mets les deux oreilles bien droites, à la main.
2. Sur `http://luno.local`, touche *Étalonner*. Chaque oreille avance un peu.
3. Depuis le site du serveur, envoie une oreille en position 5 : elle doit pointer **devant**. Si elle va derrière, touche *Inverser* pour ce côté, remets les oreilles droites et étalonne de nouveau.
4. C'est bon ? Pousse les cache-vis en place.

## 8. Vivre avec Luno

| Geste | Effet |
|---|---|
| Un ou deux petits appuis sur la tête | ce que tu as choisi sur le site |
| Garder la main sur la tête | il écoute, 8 secondes au plus, et répond quand tu lâches |
| Tourner une oreille | le serveur le sait, et peut faire bouger celle d'un lapin ami |
| Poser un badge sur la tête | l'action choisie pour ce badge |
| Garder la main sur la tête **en le branchant**, 10 secondes | il oublie le Wi-Fi et le mot de passe de sa page |

| Lumière du socle | Sens |
|---|---|
| Violet, qui respire | tout va bien (la couleur se change sur le site) |
| Orange, qui tourne | il attend ses réglages |
| Bleu, qui tourne | il cherche le Wi-Fi ou le serveur |
| Violet, qui tourne | il réfléchit |
| Rouge, fixe | il écoute |

**Mettre à jour** : sur sa page, *Mise à jour*, avec `luno-mise-a-jour.bin`. S'il n'arrive pas à redémarrer, il revient tout seul à la version d'avant.

**Sécurité.** Sa page demande un mot de passe, mais circule sans chiffrement, comme tout ce qu'il échange avec le serveur. Garde-le sur ton réseau, sans l'ouvrir sur Internet. Ne le laisse pas branché sans surveillance les premiers jours, et touche les moteurs et les cartes après une heure : tièdes, c'est normal, brûlants, non.

## 9. Si quelque chose ne va pas

| Ce que tu vois | Regarde |
|---|---|
| Le visage ou la calotte ne tient pas | des vis en inox au lieu d'acier, ou une tête trop enfoncée |
| L'oreille retombe toute seule | l'embrayage : joint torique trop lâche, ou oreille trop remplie |
| Rien ne s'allume | le 5 V au multimètre. Le chargeur a-t-il une sortie USB-A ? Une prise sans ses deux résistances de 5,1 kΩ ne reçoit rien d'un chargeur USB-C |
| Il redémarre quand il parle ou bouge | chargeur trop faible, fils du 5 V trop fins, condensateur absent |
| La première lumière va, pas les autres | le sens des flèches, et le GND de chaque morceau |
| Lumières qui clignotent au hasard | un GND non relié, ou un 74**HC**125 au lieu d'un 74**AHCT**125 |
| « Capteur ou aimant absent » | SDA et SCL inversés, aimant axial au lieu de diamétral, plus de 3 mm d'écart |
| Un moteur vibre sans tourner | l'ordre des fils IN1 à IN4 |
| L'oreille bouge, puis s'arrête | l'embrayage glisse : serre le joint. Ou une roue a un point dur |
| Écran noir ou blanc | CS ou DC mal relié, mauvais choix dans la liste « Yeux » |
| Il n'entend rien | L/R au GND, 3,3 V et pas 5 V, trou du micro bouché |
| La tête ne répond pas | un vide entre la touche et la calotte. La touche se règle au branchement : ne mets pas la main dessus à ce moment |
| Badge non lu | les interrupteurs du lecteur, et l'épaisseur au-dessus de lui (2 à 7 cm au plus selon le badge) |
| Il cherche le serveur sans fin | l'adresse **avec son port**, et le port 5222 |

## 10. Lui ajouter des choses

Restent libres : le bus de gauche (GPIO 1 et 2), qui accepte d'autres modules I²C, et le GPIO 43 si tu n'utilises pas la prise « UART ». Ne branche rien sur le GPIO 44 : la carte s'en sert elle-même. Des idées, **pas encore programmées** :

| Module | Pour faire | Branchement |
|---|---|---|
| AHT20 (température, humidité) | « il fait 19 degrés dans le salon » | bus de gauche |
| BH1750 (lumière) | baisser ses lumières quand la pièce est sombre | bus de gauche |
| VL53L0X (distance) | réagir à une main qui s'approche | bus de gauche |
| SGP40 (air) | prévenir quand il faut aérer | bus de gauche |
| Batterie externe USB | l'emporter dans une autre pièce | sur sa prise, sans rien changer |

Pour en ajouter un : la lecture va dans `firmware/src/board.cpp`, la case à cocher dans `config.h`, `config.cpp` et `portal.cpp`, et ce qu'il en fait dans `firmware/lib/luno/brain.cpp`. Un essai s'écrit dans `firmware/test/test.cpp`.

## 11. Pour bidouiller

| Dossier | Rôle |
|---|---|
| `firmware/lib/luno/` | tout ce qui ne dépend pas de la carte : protocole, danses, sons, yeux, lumières, humeurs. Tourne aussi sur PC |
| `firmware/src/` | ce qui touche au matériel : broches, moteurs, écrans, son, page de réglage |
| `firmware/test/` | les essais, et un Luno émulé qui parle au vrai serveur |

```sh
cd luno/firmware/test
make test sim && ./test ../../../server essai.mp3
(cd ../../../server && go build -o /tmp/terrier .) && python3 essai.py /tmp/terrier ./sim
python3 ../../cablage/cablage.py            # redessine le schéma et le compare au programme
cd ../../simulation && python3 -m http.server   # puis http://localhost:8000
```

Tu changes une broche ? Change `firmware/src/pins.h` **et** `cablage/cablage.py` : le second refuse de passer s'ils ne disent pas la même chose. Tu changes une pièce ? `luno.py`, puis `scene.py` pour la simulation et `bambu.py` pour le projet de la H2D (il lui faut OrcaSlicer).

### Pourquoi l'ESP32-S3

Il a le Wi-Fi, deux cœurs, de quoi garder du son en mémoire et assez de broches pour tous les modules. L'ESP32-P4 est plus puissant, mais n'a pas de Wi-Fi à lui : il lui faut une deuxième puce, pour rien ici.

### Ce qui vient du lapin d'origine

Le protocole et le format des danses sont ceux du lapin de 2006, relus dans les [sources publiées par Violet sous licence MIT](../bytecode). Le programme de Luno est réécrit en C++ : l'original tourne sur une machine virtuelle faite pour une autre puce. Le lecteur MP3 est [minimp3](https://github.com/lieff/minimp3) (CC0). Les écrans et les lumières passent par les bibliothèques d'Adafruit (MIT, BSD, et LGPL pour NeoPixel).

Luno n'est lié ni à Violet, ni à Aldebaran, ni à la marque Nabaztag.
