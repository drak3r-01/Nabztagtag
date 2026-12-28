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

Tout se règle depuis la page web, y compris sur téléphone.

- **Parler** : texte, heure (à la demande ou chaque heure), météo, qualité de l'air, bourse, titres d'un flux RSS (tous ou seulement les nouveaux), courriers non lus.
- **Jouer** : radio, podcast, jingles d'origine, vos propres MP3 et WAV, avec une durée maximale au choix.
- **Lire des livres et des albums** : les oreilles passent d'une piste à l'autre, la tête met en pause, et la lecture reprend plus tard au même endroit. La valeur est un début de nom (`Conte*`), une liste (`a.mp3|b.mp3`) ou l'adresse d'un podcast.
- **Garder des messages** : son nez clignote jusqu'à ce qu'on clique sur sa tête pour les entendre.
- **Danser** : taï-chi, danses au hasard, et vos chorégraphies composées sur la page.
- **S'amuser** : surprises (avec vos phrases), oracle, dés, chronomètre, compteurs, aide-mémoire, bilan.
- **Montrer** sur son ventre la météo, l'air, la bourse, le trafic et les courriers.
- **Réagir** au bouton (clic, double clic), aux Ztamps et aux puces RFID : une action au choix pour chacun.
- **Écouter** : un appui long enregistre votre voix, à répéter, à envoyer à l'autre lapin, ou à comprendre comme une commande (voir plus bas).
- **Suivre un programme** : à une heure, à intervalle régulier ou au hasard dans une plage, selon les jours.
- **Se marier** : deux lapins recopient leurs oreilles, si chacun est réglé avec l'autre.

La page montre aussi l'état du lapin (Wi-Fi, adresse, version de son programme), un journal, et permet de télécharger ou restaurer une sauvegarde des réglages.

La météo et l'air viennent d'[Open-Meteo](https://open-meteo.com), gratuit et sans compte, et seulement si vous donnez une ville. La bourse vient de Yahoo Finance, par une adresse non officielle qui peut cesser de répondre.

## Mettre à jour

```sh
git pull && docker compose up -d --build
```

Puis débranchez et rebranchez le lapin : il télécharge le nouveau programme à chaque démarrage. La page « Système » signale quand c'est nécessaire. Le serveur ne redémarre pas le lapin à distance, car le Wi-Fi d'un vrai lapin peut rester éteint après un tel redémarrage.

### Le nouveau firmware (en cours)

Le panneau sait déjà mettre à jour à distance un lapin qui a notre futur firmware : dans « Système », on dépose le fichier signé, puis « Mettre à jour le lapin ». Le lapin télécharge le fichier, vérifie sa signature et l'installe.

Ce firmware n'exécutera que les programmes signés par votre serveur. La clé est créée au premier démarrage dans le volume `data`, fichier `program.key` : gardez-en une copie à l'abri. Si elle est perdue, le lapin refuse le programme du serveur jusqu'à ce qu'on lui installe un firmware construit avec la nouvelle clé publique, téléchargeable dans « Système ».

Ce bouton est bloqué pour un lapin d'origine, et l'ordre envoyé n'a aucun effet sur lui. Rien n'a encore été essayé sur un vrai lapin : il n'y a pour l'instant aucun firmware à installer.

## Voix naturelle et commandes vocales (facultatif)

Deux programmes libres tournent à côté du serveur, chez vous : [Piper](https://hub.docker.com/r/rhasspy/wyoming-piper) pour parler et [Whisper](https://hub.docker.com/r/rhasspy/wyoming-whisper) pour comprendre. Ils demandent nettement plus de mémoire que le serveur et téléchargent leurs modèles au premier lancement. Ajoutez à `.env` :

```sh
COMPOSE_PROFILES=voix
TTS_SERVER=piper:10200
ASR_SERVER=whisper:10300
```

Puis relancez `docker compose up -d` et choisissez « Obéir à la voix » pour l'appui long. Il comprend par exemple « quelle heure est-il », « la météo », « dors », ou le nom donné à un Ztamp. Si Piper ne répond pas, le lapin reprend la voix simple.

## Piloter depuis Home Assistant ou un script

L'adresse MAC s'écrit en minuscules sans séparateur. Avec un mot de passe, ajoutez `-u x:motdepasse`.

```sh
R=http://192.168.1.20/api/rabbits/0019db000000
curl -X POST $R/action -d '{"type":"say","value":"Le linge est prêt"}'
curl -X POST $R/action -d '{"type":"play","value":"http://exemple.fr/radio.mp3","minutes":30}'
curl -X POST $R/messages -d '{"from":"Maman","text":"Je rentre à 19 h"}'
curl -X POST $R/ears -d '{"left":5,"right":10}'
curl -T conte.mp3 http://192.168.1.20/api/library/conte.mp3
curl http://192.168.1.20/api/status
```

Actions : `say`, `time`, `weather`, `air`, `news`, `freshnews`, `mail`, `stock`, `play`, `podcast`, `sound`, `player`, `jingle`, `dance`, `chor`, `messages`, `surprise`, `oracle`, `dice`, `chrono`, `counter`, `remember`, `summary`, `sleep`, `wake`, `toggle`, `stop`, `webhook`, et pour l'appui long `repeat`, `partner`, `voice`.

L'action `webhook` appelle une adresse de votre choix : un Ztamp ou le bouton peut donc déclencher un scénario Home Assistant.

L'ancienne API de Violet (`/vl/FR/api.jsp` et `api_stream.jsp`) répond aussi, pour les vieux scripts.

## Ce qui est amélioré par rapport au programme officiel

- Une coupure du serveur ou du Wi-Fi ne bloque plus le lapin et ne le fait plus redémarrer : il se reconnecte seul.
- Une adresse IP suffit comme serveur. Le programme d'origine demandait un nom de domaine et des enregistrements DNS.
- Le serveur peut être sur un autre port que le 80 sans réglage de plus.
- Les réponses DHCP et DNS sont vérifiées, et une connexion morte est détectée en 2 minutes et demie.
- Un Ztamp laissé sur le nez est lu une fois, au lieu de biper à chaque seconde.
- Le bouton et les Ztamps sont signalés même quand le lapin dort.
- La couleur de la base peut être choisie par le serveur.
- Un son demandé pendant un enregistrement ne bloque plus le lapin.

Le lapin télécharge ce programme en mémoire à chaque démarrage. Seuls votre Wi-Fi et l'adresse du serveur sont enregistrés dedans, par sa propre page de réglage.

## Limites

- La voix fournie d'office (espeak-ng) est compréhensible mais robotique.
- Le trafic se règle à la main ou par l'API, faute de source gratuite et sans compte.
- Non repris des services de Violet : Facebook, Twitter, le pilotage d'un ordinateur, le Mir:ror, le premier Nabaztag sans micro, les phrases dans d'autres langues que le français, et le courrier en POP3 (IMAP seulement).
- Le volume se règle avec la molette du lapin.
- La sauvegarde ne contient ni la clé `program.key`, ni vos sons ni les messages enregistrés : ils sont dans le volume `data`.
- Sans `PASSWORD`, toute personne sur votre réseau peut commander le lapin. N'ouvrez pas ce serveur sur Internet.

## Réglages du conteneur

| Variable | Défaut | Rôle |
|---|---|---|
| `HTTP_PORT` | `80` | port de la page web et du lapin sur votre machine |
| `TZ` | `Europe/Paris` | fuseau horaire |
| `PASSWORD` | aucun | mot de passe de la page et de l'API |
| `SERVER_ADDRESS` | déduite | adresse donnée au lapin, si la détection se trompe |
| `COMPOSE_PROFILES`, `TTS_SERVER`, `ASR_SERVER` | aucun | voix naturelle et commandes vocales, voir plus haut |
| `DEBUG` | non | journal détaillé |

Les réglages sont dans le volume `data`, fichier `nabaztag.json`, avec vos sons dans `library`.

## Développer

```sh
cd server && go test ./...                         # serveur
bytecode/build.sh && docker compose up -d --build  # programme du lapin (perl et python3)
```

## Origine et licences

- Code officiel de Violet, licence MIT : [sebastienhouzet/nabaztag-source-code](https://github.com/sebastienhouzet/nabaztag-source-code).
- Compilateur et plusieurs corrections, licence Apache 2.0 : [ClaraVnk/nabaztag](https://github.com/ClaraVnk/nabaztag).
- Détails dans [LICENSE](LICENSE).
