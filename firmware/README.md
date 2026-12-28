# Nouveau firmware du lapin (en cours)

**Rien ici n'est à flasher.** La garde, le secours et l'application existent, essayés sur PC et sur un processeur ARM7 émulé, jamais sur un lapin.

## La puce

Oki ML67Q4051 (ARM7TDMI) : 128 Ko de flash, 16 Ko de RAM interne, plus une RAM externe. Il n'y a pas d'autre mémoire qui garde son contenu sans courant : deux firmwares complets côte à côte ne tiennent pas.

## Découpage prévu

| Zone | Taille | Rôle | Réécrite par une mise à jour |
|---|---|---|---|
| garde | 4 Ko | choisit quoi lancer (`boot/guard.c`) | jamais |
| secours | 52 Ko | Wi-Fi, téléchargement, page de réglage, écriture de la flash | jamais |
| application | 68 Ko | tout le reste, compressé | oui |
| réglages | 4 Ko | comme le firmware d'origine | par le lapin |

La garde lance le secours si l'application est incomplète ou abîmée, si on tient la tête au branchement, ou après trois démarrages sans que l'application se déclare en bonne santé.

## Ce qui est garanti, et ce qui ne l'est pas

| Situation | Résultat prévu | Vérifié |
|---|---|---|
| Coupure de courant pendant une mise à jour de l'application | le secours démarre, on recommence | sur PC, à chaque opération d'écriture |
| Application complète mais qui se bloque | tenir la tête au branchement | choix testé, pas sur lapin |
| Coupure pendant le **premier** flash depuis le firmware d'origine | **lapin briqué**, réparable seulement en ouvrant le lapin (JTAG) | impossible à éviter : c'est Violet qui écrit |
| Bug dans la garde ou le secours | peut briquer, ou retirer la possibilité de se réparer | ils doivent être essayés sur lapin avant tout |
| Flash usée qui n'écrit plus | rien à faire | |

## L'application (`app/`)

C'est le firmware de Violet avec toutes ses fonctions, plus WPA2 et WPA3. Il pèse 125 172 octets pour une place de 69 632 : il est donc stocké compressé (LZMA, 68 548 octets) et un petit chargeur le décompresse au démarrage dans la mémoire externe du lapin (`0xD00E0000`, au-dessus de la mémoire du programme Violet), d'où il s'exécute. La garde et le secours ne changent pas.

Ce qui diffère du firmware d'origine :

- **La mise à jour de Violet est désactivée** : elle écrivait depuis le début de la flash, ce qui aurait effacé la garde et le secours. La construction échoue si quelque chose l'appelle encore. Un ordre « nouveau firmware » avec nos propres clés (`0x0E414231`, `0x05504454`), que le lapin d'origine ignore, redémarre désormais le lapin dans le secours, qui télécharge `/vl/fw/app.bin`, vérifie sa signature et l'installe ; ce que le serveur a envoyé avec l'ordre est ignoré. Si le serveur n'a pas le fichier, le lapin attend dans le secours jusqu'à ce qu'on le débranche.
- Elle annonce sa version au serveur (`bc.jsp?…&fw=<version>`, la même que dans l'en-tête de la zone ; par défaut la date de construction). C'est ce qui distingue ce firmware d'un lapin d'origine.
- **Elle n'exécute que les programmes signés** par la clé de ton serveur (Ed25519). La clé publique est donnée à la construction : `app/build.sh <dossier> <clé publique, 32 octets>`. Le serveur ajoute après le `Mind` de `bc.jsp` les 64 octets de la signature de `"NABPROG1"` suivi du programme ; le lapin d'origine les ignore. La clé privée reste sur ta machine de serveur, jamais dans le dépôt. C'est `program.key` dans le dossier de données du serveur, à sauvegarder ; la clé publique se télécharge dans le panneau (« Système » ou `/api/program.pub`). Si la clé privée est perdue, le lapin refuse tout programme et ne reçoit plus l'ordre de mise à jour : il faut le brancher en tenant le bouton de tête, pour que le secours installe une application construite avec la nouvelle clé publique.
- Après une minute en route et connecté au Wi-Fi, elle remet à zéro le compteur de la garde. Sinon, au quatrième démarrage, la garde lance le secours.

`app/test.sh` vérifie le décompresseur, construit l'application et la démarre depuis la garde sur le processeur émulé. `app/test_update.sh` rejoue une mise à jour à distance avec les vrais binaires : redémarrage dans le secours, téléchargement, vérification, écriture, puis démarrage de la nouvelle application.

**Non vérifié : que la puce du lapin exécute du code depuis sa mémoire externe**, et à quelle vitesse (le son et les moteurs en dépendent). C'est la première chose à essayer sur un vrai lapin.

## Le secours (`rescue/`)

52 404 octets sur 53 248 : il n'y a presque plus de place. Il lit les réglages Wi-Fi et l'adresse du serveur là où la page de réglage de Violet les enregistre (sa propre page écrit au même endroit), demande une adresse (DHCP ou fixe), télécharge `http://<serveur>/vl/fw/app.bin`, vérifie sa signature Ed25519, écrit la zone application et redémarre. Il utilise les pilotes d'origine de Violet (USB, radio), l'échange de clés WPA et WPA2 (voir `original/`) et une petite pile réseau écrite pour lui.

| Essai | Ce qu'il couvre | Ce qu'il ne couvre pas |
|---|---|---|
| `rescue/test.sh` | la pile réseau contre le TCP de Linux avec des trames perdues, 20 000 sessions de trames abîmées, la signature | la puce |
| `rescue/test.sh` (page de réglage) | la page servie à un vrai client TCP avec des trames perdues, l'adresse distribuée, les saisies refusées, ce qui est écrit, 20 000 visites abîmées | un vrai téléphone, le mode point d'accès de la radio |
| `test/run.sh` | le code Wi-Fi contre notre propre point d'accès sur PC : WPA, WPA2, modes mixtes, renouvellement de clé, trames rejouées, falsifiées ou abîmées, WPA3 (SAE, trames de gestion protégées) | la puce radio, qui fait elle-même le chiffrement |
| `rescue/test_fallback.sh` | les vrais binaires garde et secours, du démarrage sans réglages ni application : page de réglage, écriture des réglages, téléchargement, lancement de la nouvelle | **la radio et le Wi-Fi** (remplacés), la durée réelle, la vraie flash |

### La page de réglage

Sans réglages valables, ou pendant 5 minutes après 5 échecs de suite, le lapin allume ses lampes en bleu et crée un réseau Wi-Fi ouvert, `Nabaztag-xxxx`. On s'y connecte, on ouvre `http://192.168.1.1/`, on donne le réseau, le mot de passe et l'adresse du serveur (des chiffres, pas un nom) ; il enregistre et redémarre. Comme ce réseau est ouvert, quelqu'un à portée peut pendant ce temps changer l'adresse du serveur, mais pas installer de programme : les mises à jour restent signées. La page n'est pas préremplie.

Il manque au secours :

- **Un essai du WPA2 sur la vraie radio** : l'échange de clés est testé, mais le chiffrement AES est fait par la puce Wi-Fi et rien ici ne la remplace.
- **WPA3** : environ 12 Ko de code, il en reste moins de 1. Le secours exige donc une box en WPA2, ou en mode mixte WPA2/WPA3.
- **Un vrai aléa** pour l'échange WPA (il est prévisible, comme à l'origine).

La clé publique qui accepte les mises à jour est donnée à la construction (`rescue/build.sh <dossier> <clé>`). La clé privée reste chez le propriétaire, jamais dans le dépôt : la perdre interdit toute mise à jour.

## Contraintes pour le secours et l'application

- Commencer par `struct slot_header` (`boot/slots.h`).
- Ne pas toucher aux 40 premiers octets de la RAM interne.
- Démarrer le chien de garde en premier ; l'application remet le compteur de plantages à zéro une fois le serveur joint.

## Langage

C, comme l'original : le code de Violet (environ 17 000 lignes, pilotes radio et USB compris) se compile avec GCC, et Rust n'a qu'un support de dernier rang pour ce vieux processeur.

Construire, signer, installer et remettre en route : [FLASHER.md](FLASHER.md).

## Essayer

```sh
firmware/build.sh                  # gcc, gcc-arm-none-eabi, pip install unicorn
firmware/test/run.sh               # gcc, pip install cryptography
firmware/rescue/test.sh            # root ou sudo, pip install cryptography
firmware/rescue/test_fallback.sh   # idem
```
