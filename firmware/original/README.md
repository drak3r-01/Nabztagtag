# Le firmware d'origine, compilé avec un compilateur actuel

**Ne pas flasher.** Il n'a tourné que sur processeur émulé, avec le matériel remplacé par des bouchons : aucun pilote (USB, Wi-Fi, moteurs, lumières, son) n'a été essayé.

```sh
./build.sh /tmp/lapin          # gcc-arm-none-eabi avec newlib, python3
python3 test_boot.py /tmp/lapin   # pip install unicorn
```

## Corrections faites pour qu'il démarre avec GCC 13

- **Plan mémoire** (`sys/ml67q4051.ld`) : les sections `.bss.*` n'étaient ni mises à zéro ni comptées, et débordaient sur les piles. Les deux tampons de 4 Ko passent en RAM externe, et la construction échoue si les variables atteignent les piles. Naboot a documenté la même panne sur de vrais lapins.
- **Programme embarqué** (`build.sh`) : l'en-tête « amber » est retiré, sinon la machine virtuelle part hors de la mémoire.

## Origine

[RedoXyde/nabgcc](https://github.com/RedoXyde/nabgcc), branche `wpa2`, commit `2c05b53`, licence MIT, reprise de la copie de [ClaraVnk/nabaztag](https://github.com/ClaraVnk/nabaztag). C'est le code de Violet porté sur GCC. Seul le script d'édition de liens est modifié. Certains fichiers gardent un en-tête de droits d'Oki (le fabricant de la puce) ou le pilote radio Ralink écrit pour Violet, sans licence propre : sans souci pour un usage chez soi, à vérifier avant de rediffuser une image.
