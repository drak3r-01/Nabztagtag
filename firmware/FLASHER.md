# Construire, signer, installer

**Rien ici n'a tourné sur un vrai lapin.** Tout est essayé sur PC et sur un processeur ARM7 émulé. La première installation n'est pas prête : lire « Premier flash » avant tout.

## Outils

Ubuntu 24.04 (celui de la CI) : `gcc-arm-none-eabi libnewlib-arm-none-eabi gcc python3 python3-cryptography`. L'application ne laisse qu'environ 1 Ko de marge dans sa zone : avec un autre compilateur (Debian, Alpine), elle peut ne plus y tenir, et la construction s'arrête alors. Construire depuis la racine du dépôt (l'application utilise aussi `bytecode/compiler`).

Les essais demandent en plus `pip install unicorn`, et pour ceux du secours et de la mise à jour : root et `/dev/net/tun` (dans Docker : `--cap-add NET_ADMIN --device /dev/net/tun`).

## Les deux clés

| Clé | Sert à | Où est le secret |
|---|---|---|
| mise à jour (`update.key`) | accepter un nouveau firmware | chez toi, **pas** sur le serveur, jamais dans le dépôt |
| programme (`program.key`) | accepter le programme que le serveur envoie à chaque démarrage | dans le dossier de données du serveur, créée par lui |

```sh
mkdir -p ~/cles && python3 firmware/sign.py keygen ~/cles    # une seule fois ; à sauvegarder
```

La clé publique du serveur (`program.pub`) se télécharge dans sa page, rubrique « Système ».

Perdre `update.key` : plus aucune mise à jour du firmware, définitivement (la clé publique est dans le secours, qui ne se remplace pas sans rouvrir le lapin). Perdre `program.key` : voir « Secours ».

## Construire

```sh
firmware/build.sh sortie/garde                              # guard.bin (demande unicorn : il la teste)
firmware/rescue/build.sh sortie/secours ~/cles/update.pub   # rescue.bin
firmware/app/build.sh sortie/app program.pub                # app.bin
```

La garde sort sous le nom `sortie/garde/guard.bin`.

| Fichier | Adresse dans la flash | Place |
|---|---|---|
| `guard.bin` | 0x00000 | 4 Ko |
| `rescue.bin` | 0x01000 | 52 Ko |
| `app.bin` | 0x0E000 | 68 Ko |
| (réglages, ne pas écraser) | 0x1F000 | 4 Ko |

## Premier flash

**Il n'existe pas encore de procédure utilisable.** Deux voies, aucune essayée :

1. **Sonde JTAG** reliée au lapin (il faut l'ouvrir) : écrire les trois fichiers aux adresses ci-dessus. C'est la seule voie qui permet de revenir en arrière. Sauvegarder d'abord les 128 Ko d'origine. Le câblage n'a pas été vérifié par ce projet ; le dépôt `ClaraVnk/nabaztag` (dossier `firmware-arm/jtag`) en documente un.
2. **Sans ouvrir le lapin**, par la mise à jour réseau du firmware d'origine. Il manque un outil qui assemble l'image complète et un ordre du serveur, volontairement pas écrits : une coupure de courant ou un défaut pendant cette écriture rend le lapin inutilisable, sans autre réparation que la voie 1.

Ce qu'il faut vérifier sur un vrai lapin avant de s'y fier :

- la puce exécute du code depuis sa mémoire externe (toute l'application en dépend) ;
- la mémoire interne survit à un redémarrage par le chien de garde ;
- la radio : WPA2, WPA3, mode point d'accès ;
- l'écriture de la flash.

Détails dans [AUDIT.md](AUDIT.md).

## Mettre à jour à distance

Une fois le firmware installé :

```sh
firmware/app/build.sh sortie/app program.pub
python3 firmware/sign.py sign ~/cles/update.key sortie/app/app.bin firmware.bin
```

Déposer `firmware.bin` dans la page du serveur, puis lancer la mise à jour. Le lapin redémarre dans le secours, télécharge, vérifie la signature, écrit et repart. Chaque construction porte un numéro de version plus grand (la date).

## Secours

Le secours prend la main si l'application est abîmée, après trois plantages de suite, ou si on **tient le bouton de tête en branchant** le lapin. Il télécharge alors `/vl/fw/app.bin` sur le serveur enregistré.

Sans réglages valables, ou après 5 échecs, il crée un réseau Wi-Fi ouvert `Nabaztag-xxxx` : s'y connecter, ouvrir `http://192.168.1.1/`, donner le réseau, le mot de passe et l'adresse du serveur (des chiffres, par exemple `192.168.1.10:8080/vl`). Le secours ne sait pas rejoindre un réseau en WPA3 seul : la box doit accepter WPA2.

Si `program.key` est perdue (le lapin refuse le programme du serveur) : construire une application avec la nouvelle `program.pub`, la signer, la déposer dans la page, puis brancher le lapin en tenant le bouton de tête.
