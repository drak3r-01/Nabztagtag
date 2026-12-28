# Le firmware d'origine, compilé avec un compilateur actuel

**Ne pas flasher.** Il n'a tourné que sur processeur émulé, avec le matériel remplacé par des bouchons : aucun pilote (USB, Wi-Fi, moteurs, lumières, son) n'a été essayé.

```sh
./build.sh /tmp/lapin          # gcc-arm-none-eabi avec newlib, python3
python3 test_boot.py /tmp/lapin   # pip install unicorn
```

## Corrections faites pour qu'il démarre avec GCC 13

- **Plan mémoire** (`sys/ml67q4051.ld`) : les sections `.bss.*` n'étaient ni mises à zéro ni comptées, et débordaient sur les piles. Les deux tampons de 4 Ko passent en RAM externe, et la construction échoue si les variables atteignent les piles. Naboot a documenté la même panne sur de vrais lapins.
- **Programme embarqué** (`build.sh`) : l'en-tête « amber » est retiré, sinon la machine virtuelle part hors de la mémoire.

## WPA2 (essayé sur PC avec `../test/run.sh`, jamais sur la radio)

- `src/net/eapol.c` : l'échange de clés est réécrit. L'original faisait confiance aux longueurs annoncées par la trame, n'avait pas d'AES (`aes128.c` vide), ne lisait jamais la clé de groupe WPA2 (donc ni DHCP ni ARP) et avançait son compteur anti-rejeu sur des trames falsifiées.
- `src/net/aes128.c` : déchiffrement de la clé de groupe.
- `src/net/ieee80211.c` : bornes sur les balises et les demandes de sonde reçues, chiffrement de groupe distinct (box en mode mixte), analyse des balises WPA2 réparée.

## WPA3 (même essai, même limite)

Compilé avec `-DWPA3` : dans le firmware complet, pas dans le secours. SAE (par recherche du point et par « hash-to-element »), jeton anti-saturation, trames de gestion protégées (802.11w). La machine à états est dans `src/wpa3/station.c`.

`src/wpa3/{p256,sae,sha256,cmac}.c`, leurs en-têtes et `../test/wpa3/` viennent de [ClaraVnk/nabaztag](https://github.com/ClaraVnk/nabaztag) (commit `04dffa4`, Apache 2.0, licence dans `src/wpa3/LICENSE`). Une correction : `bip_cmac_128` couvrait aussi la durée et le numéro de séquence, aucune vraie trame diffusée ne passait.

À vérifier sur un vrai lapin : la durée des calculs (plusieurs secondes à chaque connexion, environ 1,4 s par multiplication sur la courbe d'après leur estimation), la pile, le déchiffrement par la puce des trames de gestion adressées au lapin. Le hasard vient du minuteur et de la force du signal : faible, à remplacer.

Si le WPA3 échoue sur une box qui accepte aussi le WPA2, la tentative suivante se fait en WPA2.

Reste connu, présent à l'origine : une trame de données non chiffrée est acceptée sur un réseau WPA. À traiter avec la radio sous la main.

## Origine

[RedoXyde/nabgcc](https://github.com/RedoXyde/nabgcc), branche `wpa2`, commit `2c05b53`, licence MIT, reprise de la copie de [ClaraVnk/nabaztag](https://github.com/ClaraVnk/nabaztag). C'est le code de Violet porté sur GCC. Les fichiers modifiés sont ci-dessus et ci-dessous. Certains fichiers gardent un en-tête de droits d'Oki (le fabricant de la puce) ou le pilote radio Ralink écrit pour Violet, sans licence propre : sans souci pour un usage chez soi, à vérifier avant de rediffuser une image.
