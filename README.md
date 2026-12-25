# Nabaztag:tag chez soi

Un serveur léger qui refait vivre un **Nabaztag:tag** (le modèle de 2006 avec micro et lecteur de Ztamps), sans ouvrir le lapin, sans le modifier et sans changer son firmware.

- `bytecode/` : le programme officiel de Violet que le lapin télécharge à chaque démarrage, corrigé et amélioré.
- `server/` : le serveur, un seul programme en Go sans dépendance, à lancer dans Docker.

> **État des essais.** Tout a été essayé avec un lapin émulé, qui exécute le vrai programme de démarrage de Violet. Rien n'a encore été essayé sur un vrai lapin ni avec son vrai Wi-Fi.

## Avant de commencer : le Wi-Fi

Le lapin date de 2006. D'après le code source publié par Violet, il accepte seulement :

| Réseau | Accepté |
|---|---|
| Ouvert, WEP | oui |
| **WPA avec TKIP** | oui |
| WPA2 (AES), WPA3 | **non** |
| 5 GHz | non |

La plupart des box sont en WPA2 ou WPA3. Il faut alors un réseau 2,4 GHz à part pour le lapin : un vieux routeur ou un petit point d'accès réglé en « WPA (TKIP) ». Un mode mixte « WPA/WPA2 » ne suffit que s'il annonce aussi TKIP comme chiffrement de groupe.

Ces protections sont faibles : ce réseau ne devrait donner accès qu'au serveur du lapin et à Internet.

## Installation

Il faut une machine allumée en permanence avec Docker (Raspberry Pi, NAS, mini PC), et une adresse IP fixe pour elle (réservation DHCP dans la box).

```sh
git clone https://github.com/drak3r-01/Nabztagtag.git
cd Nabztagtag
echo 'PASSWORD=choisissez-en-un' > .env
docker compose up -d --build
```

La page de réglage est sur `http://<adresse IP du serveur>/`. Le nom d'utilisateur demandé par le navigateur est libre, seul le mot de passe compte.

**Port 80 déjà pris** (cas courant sur un NAS) : choisissez-en un autre, par exemple 8080, avant de lancer le conteneur.

```sh
echo 'HTTP_PORT=8080' >> .env
```

La page est alors sur `http://<adresse IP du serveur>:8080/`, et l'adresse à donner au lapin devient `<adresse IP du serveur>:8080/vl`. Vos autres services ne bougent pas.

Le port 5222, lui, doit être libre : il est imposé par le lapin.

## Brancher le lapin

1. Débranchez le lapin. Appuyez sur sa tête et rebranchez-le en gardant le doigt appuyé, jusqu'à ce que ses lumières passent au bleu.
2. Avec un téléphone ou un ordinateur, rejoignez le Wi-Fi `NabaztagXX`, puis ouvrez `http://192.168.0.1`.
3. Choisissez votre réseau Wi-Fi, sa sécurité et sa clé.
4. Dans les réglages avancés, remplacez « Violet Platform » par `<adresse IP du serveur>/vl`, par exemple `192.168.1.20/vl`, ou `192.168.1.20:8080/vl` si vous avez changé de port (40 caractères au plus, sans `http://`).
5. Enregistrez. Le lapin redémarre, télécharge son programme et apparaît sur la page de réglage.

Aucun nom de domaine ni réglage DNS n'est nécessaire.

## Ce que fait le lapin

- Il parle (synthèse vocale sur place, sans service extérieur), joue une radio, un podcast, un MP3 ou les jingles d'origine.
- Il donne l'heure (à la demande ou chaque heure), la météo, les nouvelles d'un flux RSS et annonce vos courriers non lus.
- Son ventre montre la météo, la qualité de l'air et les courriers, comme à l'origine.
- Ses oreilles se règlent depuis la page, à la main, et deux lapins mariés se recopient.
- Bouton de la tête (clic, double clic), Ztamps et puces RFID : une action au choix pour chacun.
- Un appui long enregistre un message, à écouter sur la page, à répéter ou à envoyer à l'autre lapin.
- Il danse (tai-chi, chorégraphies), dort et se réveille à l'heure voulue.
- Un programme par jour et par heure lance n'importe quelle action.

La météo et l'air viennent d'[Open-Meteo](https://open-meteo.com), gratuit et sans compte. C'est le seul service extérieur appelé par défaut, et seulement si vous donnez une ville.

## Piloter depuis Home Assistant ou un script

L'adresse MAC s'écrit en minuscules sans séparateur. Avec un mot de passe, ajoutez `-u x:motdepasse`.

```sh
curl -X POST http://192.168.1.20/api/rabbits/0019db000000/action -d '{"type":"say","value":"Le linge est prêt"}'
curl -X POST http://192.168.1.20/api/rabbits/0019db000000/ears -d '{"left":5,"right":10}'
curl http://192.168.1.20/api/status
```

Actions : `say`, `time`, `weather`, `play`, `podcast`, `news`, `jingle`, `dance`, `sleep`, `wake`, `toggle`, `stop`, `repeat`, `partner`, `webhook`.

L'action `webhook` appelle une adresse de votre choix : un Ztamp ou le bouton peut donc déclencher un scénario Home Assistant.

L'ancienne API de Violet (`/vl/FR/api.jsp`) répond aussi, pour les vieux scripts.

## Ce qui est amélioré par rapport au programme officiel

- Une coupure du serveur ou du Wi-Fi ne bloque plus le lapin et ne le fait plus redémarrer : il se reconnecte seul.
- Une adresse IP suffit comme serveur. Le programme d'origine demandait un nom de domaine et des enregistrements DNS.
- Le serveur peut être sur un autre port que le 80 sans réglage de plus.
- Les réponses DHCP et DNS sont vérifiées, et une connexion morte est détectée en 2 minutes et demie.
- Un Ztamp laissé sur le nez est lu une fois, au lieu de biper à chaque seconde.
- Le bouton et les Ztamps sont signalés même quand le lapin dort.
- La couleur de la base peut être choisie par le serveur.

Le lapin télécharge ce programme en mémoire à chaque démarrage. Seuls votre Wi-Fi et l'adresse du serveur sont enregistrés dedans, par sa propre page de réglage.

## Limites

- La voix (espeak-ng) est compréhensible mais robotique.
- Les valeurs « bourse » et « trafic » se règlent à la main ou par l'API, faute de source gratuite.
- Les jeux interactifs de Violet ne sont pas repris.
- Le volume se règle avec la molette du lapin.
- Sans `PASSWORD`, toute personne sur votre réseau peut commander le lapin. N'ouvrez pas ce serveur sur Internet.

## Réglages du conteneur

| Variable | Défaut | Rôle |
|---|---|---|
| `HTTP_PORT` | `80` | port de la page web et du lapin sur votre machine |
| `TZ` | `Europe/Paris` | fuseau horaire |
| `PASSWORD` | aucun | mot de passe de la page et de l'API |
| `SERVER_ADDRESS` | déduite | adresse donnée au lapin, si la détection se trompe |
| `DEBUG` | non | journal détaillé |

Les réglages sont dans le volume `data`, fichier `nabaztag.json`.

## Développer

```sh
cd server && go test ./...                         # serveur
bytecode/build.sh && docker compose up -d --build  # programme du lapin (perl et python3)
```

## Origine et licences

- Code officiel de Violet, licence MIT : [sebastienhouzet/nabaztag-source-code](https://github.com/sebastienhouzet/nabaztag-source-code).
- Compilateur et plusieurs corrections, licence Apache 2.0 : [ClaraVnk/nabaztag](https://github.com/ClaraVnk/nabaztag).
- Détails dans [LICENSE](LICENSE).
