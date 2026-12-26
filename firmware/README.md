# Nouveau firmware du lapin (en cours)

**Rien ici n'est à flasher.** Seuls le choix au démarrage et les règles de mise à jour existent, essayés sur PC et sur un processeur ARM7 émulé, jamais sur un lapin.

## La puce

Oki ML67Q4051 (ARM7TDMI) : 128 Ko de flash, 16 Ko de RAM interne, plus une RAM externe. Il n'y a pas d'autre mémoire qui garde son contenu sans courant : deux firmwares complets côte à côte ne tiennent pas.

## Découpage prévu

| Zone | Taille | Rôle | Réécrite par une mise à jour |
|---|---|---|---|
| garde | 4 Ko | choisit quoi lancer (`boot/guard.c`) | jamais |
| secours | 52 Ko | Wi-Fi, téléchargement, page de réglage, écriture de la flash | jamais |
| application | 68 Ko | tout le reste, avec les pilotes du secours | oui |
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

La taille du secours est une **estimation** : les pilotes d'origine nécessaires (USB, radio, Wi-Fi) pèsent 29 Ko compilés avec GCC 13 `-Os`, il reste à ajouter le réseau, la vérification de signature, le WPA2 et la page de réglage. Naboot a constaté que `-Os` ne marchait pas sur un vrai lapin : avec `-O1` tout sera un peu plus gros.

## Contraintes pour le secours et l'application

- Commencer par `struct slot_header` (`boot/slots.h`).
- Ne pas toucher aux 40 premiers octets de la RAM interne.
- Démarrer le chien de garde en premier ; l'application remet le compteur de plantages à zéro une fois le serveur joint.

## Langage

C, comme l'original : le code de Violet (environ 17 000 lignes, pilotes radio et USB compris) se compile avec GCC, et Rust n'a qu'un support de dernier rang pour ce vieux processeur.

## Essayer

```sh
firmware/build.sh   # gcc, gcc-arm-none-eabi, pip install unicorn
```
