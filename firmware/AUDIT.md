# Relecture avant le premier essai (2026-12-28)

Relecture faite par celui qui a écrit le code : ce n'est pas un audit indépendant. Rien n'a tourné sur un lapin.

## Ce qui écrit la flash

| Code | Où il peut écrire | Verdict |
|---|---|---|
| secours, `app_write` | de 0x0E000 à 0x1F000 seulement, en-tête écrit en dernier | borné, testé |
| secours, page de réglage | le secteur des réglages | testé |
| application, réglages (`write_uc_flash`) | le secteur des réglages ; la copie est bornée à 4 Ko | code de Violet, relu |
| application, mise à jour de Violet (`flash_uc`) | tout depuis 0 | supprimée de l'application, la construction le vérifie |

La garde et le secours ne sont écrits par aucun de ces chemins.

## Ce qui peut encore briquer

- **Une coupure pendant le premier flash** depuis le firmware d'origine (réparable en JTAG seulement).
- **Un défaut dans la garde ou le secours**, qui ne se mettent pas à jour.
- **Un serveur malveillant** (ou quelqu'un du réseau qui se fait passer pour lui). Le programme qu'il envoie n'est pas signé et la machine virtuelle de Violet n'est pas sûre en mémoire : il peut prendre le contrôle du lapin, donc écrire n'importe où dans la flash. Le firmware d'origine a le même défaut (il offre même l'ordre de flash). **Non corrigé.**

## Autres points ouverts

- Le secours accepte une ancienne version signée : quelqu'un qui imite le serveur peut faire revenir à une application plus vieille. Se décide avant le premier flash.
- Une application qui se bloque avant d'armer le chien de garde ne revient pas seule au secours : il faut brancher en tenant le bouton de tête.
- Le secours tire l'aléa WPA2 d'un générateur prévisible. La valeur tirée circule en clair dans l'échange, la clé n'en dépend pas pour rester secrète.
- Qualité de l'aléa WPA3 non mesurée.

## À vérifier sur le vrai lapin, que l'émulateur ne dit pas

1. La puce exécute du code depuis la mémoire externe, et assez vite (tout repose dessus).
2. La mémoire interne survit à un redémarrage par le chien de garde (compteur de plantages).
3. La radio : WPA2, WPA3, mode point d'accès, trames chiffrées bien signalées comme telles par la puce (sinon le lapin ne reçoit plus rien sur un réseau protégé).
4. L'écriture de la flash en durée réelle, avec le chien de garde.

L'ordre d'essai doit commencer par ce qui ne touche pas la flash : charger un programme en mémoire par JTAG, si une sonde est disponible. Sans sonde, le premier flash est sans retour en cas d'erreur.
