# Terrier, le serveur du Nabaztag:tag

Un serveur léger qui refait vivre un **Nabaztag:tag** (le lapin de 2006 avec micro et lecteur de Ztamps), et un site pour lui parler, le faire danser et le programmer.

![La page d'accueil : le lapin dit « Le dîner est prêt ! »](docs/accueil.jpg)

| | |
|---|---|
| ![L'éditeur de danses](docs/danses.jpg) | ![Le programme de la semaine](docs/programme.jpg) |
| ![La nuit, en thème sombre](docs/nuit.jpg) | <img src="docs/telephone.jpg" alt="Sur téléphone" width="260"> |

> **État des essais.** Le serveur a été essayé avec un lapin émulé, qui exécute le vrai programme de démarrage de Violet, et le site avec un faux lapin qui parle le même protocole. **Rien n'a encore été essayé sur un vrai lapin.** Le firmware moderne n'est pas prêt à être installé : voir [Flasher le lapin](#flasher-le-lapin).

## Sommaire

1. [Démarrer en cinq minutes](#démarrer-en-cinq-minutes)
2. [Déployer sur un NAS](#déployer-sur-un-nas) : réglages, mise à jour, sauvegarde, HTTPS, voix naturelle
3. [Utiliser un lapin normal](#utiliser-un-lapin-normal)
4. [Le site, page par page](#le-site-page-par-page)
5. [Flasher le lapin](#flasher-le-lapin)
6. [Utiliser un lapin flashé](#utiliser-un-lapin-flashé)
7. [Créer l'image Docker et la publier](#créer-limage-docker-et-la-publier) : Docker Hub, GitHub
8. [Développer](#développer)
9. [Piloter par l'API](#piloter-par-lapi)
10. [Dépannage](#dépannage)
11. [Limites](#limites) et [licences](#origine-et-licences)

Le dépôt :

| Dossier | Contenu |
|---|---|
| `server/` | le serveur, un seul programme en Go sans dépendance |
| `server/web/` | le site, en HTML, CSS et JavaScript simples, sans étape de construction |
| `server/fauxlapin/` | un faux lapin pour développer sans le vrai |
| `bytecode/` | le programme officiel de Violet, corrigé et amélioré, que le lapin télécharge à chaque démarrage |
| `firmware/` | le nouveau firmware, en préparation |
| [`luno/`](luno/README.md) | Luno, un lapin neuf à fabriquer soi-même autour d'un ESP32 : pièces 3D, câblage, programme, guide |
| `docker/lapin/` | l'image qui construit le programme et le firmware |

## Démarrer en cinq minutes

Il faut une machine allumée en permanence avec Docker (NAS, Raspberry Pi, mini PC), et une adresse IP fixe pour elle (réservation DHCP dans la box).

```sh
git clone https://github.com/drak3r-01/Nabztagtag.git
cd Nabztagtag
echo 'PASSWORD=choisissez-en-un' > .env
docker compose up -d --build
```

Le site est sur `http://<adresse IP du serveur>/`. Il attend votre lapin et explique comment le brancher.

Pas encore de lapin sous la main ? Le [mode développement](#développer) en fournit un faux.

## Déployer sur un NAS

Le serveur tient dans une image de 15 Mo, sans système d'exploitation autour : le programme, la voix simple, et rien d'autre. Le conteneur tourne sans droits d'administrateur, avec un disque en lecture seule, et n'écrit que dans son volume `data`.

### Avec Synology, QNAP ou un autre NAS

**En ligne de commande (SSH)**, c'est la même chose que ci-dessus. Le dépôt étant privé, `git clone` demande vos identifiants GitHub ; vous pouvez aussi copier le dossier du projet sur le NAS.

**Sans construire sur le NAS**, ce qui est plus simple : [publiez l'image](#créer-limage-docker-et-la-publier), puis mettez seulement deux fichiers dans un dossier du NAS, `docker-compose.yml` et `.env` :

```sh
IMAGE=votrecompte/nabaztag:latest
PASSWORD=choisissez-en-un
HTTP_PORT=8080
```

```sh
docker compose pull && docker compose up -d
```

L'interface graphique du NAS accepte en général ce même `docker-compose.yml` : chez Synology, dans Container Manager, rubrique « Projet ».

### Port 80 déjà pris

C'est le cas courant sur un NAS. Choisissez un autre port dans `.env`, par exemple `HTTP_PORT=8080`. Le site est alors sur `http://<adresse IP>:8080/`, et l'adresse à donner au lapin devient `<adresse IP>:8080/vl`.

Le port **5222**, lui, doit être libre : il est imposé par le lapin.

### Tous les réglages

Dans le fichier `.env`, à côté de `docker-compose.yml` :

| Variable | Défaut | Rôle |
|---|---|---|
| `PASSWORD` | aucun | mot de passe du site et de l'API |
| `HTTP_PORT` | `80` | port du site et du lapin sur votre machine |
| `IMAGE` | `nabaztag` | image à utiliser, si vous l'avez publiée |
| `TZ` | `Europe/Paris` | fuseau horaire |
| `SERVER_ADDRESS` | déduite | adresse donnée au lapin, si la détection se trompe |
| `COMPOSE_PROFILES`, `TTS_SERVER`, `ASR_SERVER` | aucun | voix naturelle et commandes vocales, voir plus bas |
| `DEBUG` | non | journal détaillé |

Après un changement : `docker compose up -d`.

### Mettre à jour

```sh
git pull && docker compose up -d --build        # si vous construisez sur place
docker compose pull && docker compose up -d     # si vous utilisez une image publiée
```

Puis débranchez et rebranchez le lapin si la page « Système » dit qu'un nouveau programme l'attend. Le serveur ne redémarre pas un lapin d'origine à distance, car son Wi-Fi peut rester éteint après un tel redémarrage.

### Sauvegarder

La page « Système » télécharge et restaure les réglages. Le volume `data` contient en plus vos sons, les messages et la clé `program.key`. Pour tout garder :

```sh
docker compose cp nabaztag:/data ./sauvegarde
```

Et pour tout remettre :

```sh
docker run --rm --volumes-from nabaztag -v "$PWD/sauvegarde:/sauvegarde:ro" alpine \
  sh -c 'cp -r /sauvegarde/. /data/ && chown -R 1000:1000 /data'
docker compose restart
```

> **Gardez une copie de `program.key`.** Un lapin d'origine n'en a pas besoin. Un lapin flashé, lui, refuse tout programme qui n'est pas signé par cette clé.

Pour ranger les données dans un dossier du NAS plutôt que dans un volume Docker, remplacez `data:/data` par `/volume1/docker/nabaztag:/data` dans `docker-compose.yml`, et donnez ce dossier au conteneur : `sudo chown 1000:1000 /volume1/docker/nabaztag`.

### HTTPS et proxy inverse

Inutile chez soi, sauf pour **enregistrer un message au micro depuis le navigateur**, que les navigateurs réservent aux sites en HTTPS. Le proxy doit transmettre le nom du site tel quel, sinon le serveur refuse les changements. Pour nginx :

```nginx
location / {
    proxy_pass http://192.168.1.20:8080;
    proxy_set_header Host $http_host;
    client_max_body_size 200m;
    proxy_read_timeout 1h;
}
```

Le lapin, lui, garde l'adresse directe, en `http` et par son adresse IP.

**N'ouvrez pas ce serveur sur Internet.** Pour y accéder de dehors, passez par le VPN de la box ou du NAS.

### Voix naturelle et commandes vocales (facultatif)

Deux programmes libres tournent à côté du serveur, chez vous : [Piper](https://hub.docker.com/r/rhasspy/wyoming-piper) pour parler et [Whisper](https://hub.docker.com/r/rhasspy/wyoming-whisper) pour comprendre. Ils demandent nettement plus de mémoire que le serveur et téléchargent leurs modèles au premier lancement. Ajoutez à `.env` :

```sh
COMPOSE_PROFILES=voix
TTS_SERVER=piper:10200
ASR_SERVER=whisper:10300
```

Relancez `docker compose up -d`, puis choisissez « Obéir à la voix » pour l'appui long (page « Ztamps »). Il comprend par exemple « quelle heure est-il », « la météo », « dors », ou le nom donné à un Ztamp. Si Piper ne répond pas, le lapin reprend la voix simple.

## Utiliser un lapin normal

« Normal » veut dire avec son firmware d'origine : rien à ouvrir, rien à flasher, et toutes les fonctions du site marchent.

### 1. Lui donner un Wi-Fi qu'il connaît

Le lapin date de 2006. D'après le code source publié par Violet, il accepte seulement :

| Réseau | Accepté |
|---|---|
| Ouvert, WEP | oui |
| **WPA avec TKIP** | oui |
| WPA2 (AES), WPA3 | **non** |
| 5 GHz | non |

La plupart des box sont en WPA2 ou WPA3. Il faut alors un réseau 2,4 GHz à part pour le lapin : un vieux routeur ou un petit point d'accès réglé en « WPA (TKIP) ». Un mode mixte « WPA/WPA2 » ne suffit que s'il annonce aussi TKIP comme chiffrement de groupe.

Ces protections sont faibles : ce réseau ne devrait donner accès qu'au serveur du lapin et à Internet.

### 2. Lui donner l'adresse du serveur

1. Débranchez le lapin. Appuyez sur sa tête et rebranchez-le en gardant le doigt appuyé, jusqu'à ce que ses lumières passent au bleu.
2. Avec un téléphone ou un ordinateur, rejoignez le Wi-Fi `NabaztagXX`, puis ouvrez `http://192.168.0.1`.
3. Choisissez votre réseau Wi-Fi, sa sécurité et sa clé.
4. Dans les réglages avancés, remplacez « Violet Platform » par `<adresse IP du serveur>/vl`, par exemple `192.168.1.20/vl`, ou `192.168.1.20:8080/vl` si vous avez changé de port. 40 caractères au plus, sans `http://`.
5. Enregistrez. Le lapin redémarre, télécharge son programme et apparaît tout seul sur le site.

Aucun nom de domaine ni réglage DNS n'est nécessaire. Seuls votre Wi-Fi et l'adresse du serveur sont enregistrés dans le lapin : le programme, lui, repart de zéro à chaque démarrage. Pour revenir en arrière, il suffit de remettre l'ancienne adresse.

### 3. S'en servir sans le site

| Geste | Ce qu'il fait, au départ |
|---|---|
| Un clic sur la tête | lit les messages qui attendent, sinon dit l'heure |
| Double clic | le réveille, sinon dit la météo |
| Appui long | enregistre votre voix, puis la répète |
| Tourner une oreille | la position est notée, et recopiée par un lapin marié |
| Poser un Ztamp sur le nez | l'action que vous lui avez donnée |

Clic, double clic et appui long se changent dans la page « Ztamps ».

## Le site, page par page

Il marche sur ordinateur, tablette et téléphone, de jour comme de nuit, et se met à jour en direct : si quelqu'un tourne une oreille du vrai lapin, celle de l'écran tourne aussi. **Ctrl+K** (⌘K sur Mac) ouvre une recherche qui mène partout et lance n'importe quelle action. Sur téléphone, « Ajouter à l'écran d'accueil » en fait une application.

- **Accueil.** Le lapin en 3D, avec ses vraies lumières et le temps qu'il fait. Attrapez une oreille pour la tourner, touchez sa tête pour un clic. À côté : le faire parler, vos raccourcis, ce qui est prévu, ses lumières, les dernières nouvelles.
- **Messages.** Laissez un mot, un fichier son ou un enregistrement : son nez clignote jusqu'à ce que quelqu'un clique sur sa tête.
- **Programme.** La semaine d'un coup d'œil. Une action à une heure, à intervalle régulier ou au hasard dans une plage, selon les jours. Chaque ligne se met en pause sans être effacée.
- **Sons.** Déposez vos MP3 et WAV, écoutez-les ici ou sur le lapin. Les 47 jingles d'origine sont là aussi.
- **Danses.** Un éditeur de chorégraphies : peignez les lumières et les oreilles sur une grille, regardez le résultat, puis envoyez-le au lapin ou gardez-le.
- **Ztamps.** « Associer une puce », posez-la sur son nez, choisissez ce qui se passe : lire un livre, lancer une radio, dire un texte, appeler votre domotique.
- **Réglages.** Son nom, sa voix, ses surprises, la ville pour la météo, la valeur de bourse, le courrier, le mariage avec un autre lapin.
- **Journal.** Ce qui s'est passé, et à quelles heures il est le plus actif.
- **Système.** Santé, fiche technique, sauvegarde, firmware, et les adresses pour le piloter d'ailleurs.

Ce que le lapin sait faire :

- **Parler** : texte, heure (à la demande ou chaque heure), météo, qualité de l'air, bourse, titres d'un flux RSS (tous ou seulement les nouveaux), courriers non lus.
- **Jouer** : radio, podcast, jingles, vos sons, avec une durée maximale au choix.
- **Lire des livres et des albums** : les oreilles passent d'une piste à l'autre, la tête met en pause, et la lecture reprend plus tard au même endroit.
- **S'amuser** : taï-chi, danses au hasard, surprises (avec vos phrases), oracle, dés, chronomètre, compteurs, aide-mémoire, bilan.
- **Montrer** sur son ventre la météo, l'air, la bourse, le trafic et les courriers.
- **Se marier** : deux lapins recopient leurs oreilles, si chacun est réglé avec l'autre.

La météo et l'air viennent d'[Open-Meteo](https://open-meteo.com), gratuit et sans compte, et seulement si vous donnez une ville. La bourse vient de Yahoo Finance, par une adresse non officielle qui peut cesser de répondre.

## Flasher le lapin

> ### ⛔ Pas encore. Ne flashez pas votre lapin aujourd'hui.
>
> Le firmware moderne existe et se construit, mais il n'a tourné que sur un processeur émulé. **Il n'existe pas de procédure utilisable pour la première installation.** Une coupure de courant ou un défaut pendant cette première écriture rend le lapin inutilisable, et la seule réparation est une sonde JTAG, donc ouvrir le lapin.
>
> Votre lapin d'origine a déjà toutes les fonctions du site. Le firmware moderne n'apporte que la sécurité et le Wi-Fi d'aujourd'hui.

Le guide complet, tenu à jour avec le firmware, est dans **[firmware/FLASHER.md](firmware/FLASHER.md)** : les adresses en mémoire, ce qui reste à vérifier, le secours. Voici où on en est, et ce que vous pouvez déjà préparer sans aucun risque pour le lapin.

| Étape | État |
|---|---|
| 1. Créer les clés | faisable, sur votre ordinateur |
| 2. Construire le firmware | faisable, sur votre ordinateur |
| 3. Première installation dans le lapin | **pas de procédure : s'arrêter ici** |
| 4. Mises à jour suivantes, par le site | écrites, essayées sur émulateur seulement |

### 1. Créer les clés

Le firmware n'accepte que des mises à jour signées par vous, et n'exécute que le programme signé par votre serveur. Il y a donc deux clés :

| Clé | Où est le secret | Si elle est perdue |
|---|---|---|
| `update.key`, les mises à jour | chez vous, **jamais** sur le serveur ni dans le dépôt | plus aucune mise à jour, définitivement |
| `program.key`, le programme | dans le volume `data` du serveur, qui la crée seul | réparable par le secours, voir FLASHER.md |

```sh
sudo apt install python3-cryptography
mkdir -p ~/cles && python3 firmware/sign.py keygen ~/cles      # une seule fois, puis à sauvegarder
```

Rassemblez ensuite les deux clés **publiques** dans un dossier à part. `program.pub` se télécharge dans la page « Système », sous « Pour construire le firmware moderne ».

```sh
mkdir ~/cles-publiques
cp ~/cles/update.pub ~/Téléchargements/program.pub ~/cles-publiques/
```

### 2. Construire le firmware

Avec Docker, sans rien installer d'autre :

```sh
docker build -f docker/lapin/Dockerfile --target firmware --output sortie \
  --build-context cles=$HOME/cles-publiques .
```

On obtient `sortie/garde/guard.bin`, `sortie/secours/rescue.bin`, `sortie/app/app.bin`, et le programme `sortie/bootcode.bin`. La construction s'arrête si `update.key` se trouve dans le dossier : elle n'a rien à y faire.

### 3. Première installation

À écrire quand elle aura été essayée sur un vrai lapin. Les deux voies envisagées, et les points à vérifier avant, sont dans [FLASHER.md](firmware/FLASHER.md#premier-flash).

## Utiliser un lapin flashé

Cette partie décrit ce qui est écrit et essayé sur émulateur, pour le jour où un lapin aura ce firmware.

Le serveur est le même, et le site aussi : il reconnaît le firmware tout seul, et les deux sortes de lapins peuvent vivre ensemble. Les différences :

- **Wi-Fi.** WPA2 et WPA3 en 2,4 GHz : plus besoin de point d'accès à part. Le programme de secours, lui, ne sait pas rejoindre un réseau en WPA3 seul, donc gardez une box qui accepte aussi WPA2.
- **Programme signé.** Le lapin n'exécute que ce que signe la clé `program.key` de votre serveur. Si vous changez de serveur, emportez cette clé avec le dossier `data`.
- **Mises à jour à distance**, depuis la page « Système ».

### Mettre à jour son firmware

1. Construisez la nouvelle version, comme plus haut.
2. Signez-la avec votre clé :
   ```sh
   python3 firmware/sign.py sign ~/cles/update.key sortie/app/app.bin firmware.bin
   ```
3. Dans « Système », touchez « Déposer un firmware signé » et choisissez `firmware.bin`.
4. Touchez « Mettre à jour ». Laissez le lapin branché : il redémarre dans son secours, télécharge, vérifie la signature, écrit et revient.

Ce bouton n'existe pas pour un lapin d'origine.

### S'il ne démarre plus

Le secours prend la main si l'application est abîmée, après trois plantages de suite, ou si on **tient le bouton de tête en branchant** le lapin. Il reprend alors le firmware déposé sur le serveur. Sans réglages valables, il crée un réseau Wi-Fi ouvert `Nabaztag-xxxx` : rejoignez-le et ouvrez `http://192.168.1.1/`. Les détails sont dans [FLASHER.md](firmware/FLASHER.md#secours).

## Créer l'image Docker et la publier

Trois images, une par usage :

| Usage | Commande | Résultat |
|---|---|---|
| **Production** | `docker compose build` | le serveur seul, à déployer |
| **Développement** | `docker compose -f docker-compose.dev.yml up --build --watch` | le site qui se recharge, et un faux lapin |
| **Code du lapin** | `docker build -f docker/lapin/Dockerfile --output sortie .` | `sortie/bootcode.bin`, et le firmware avec `--target firmware` |

Publier l'image de production permet de l'installer sur le NAS sans y copier le code. Elle ne contient ni mot de passe, ni clé, ni réglage.

### À la main, sur Docker Hub

1. Créez un compte sur [hub.docker.com](https://hub.docker.com), puis un dépôt `nabaztag`, public ou privé.
2. Créez un [jeton d'accès personnel](https://docs.docker.com/security/access-tokens/personal-access-tokens/) avec le droit d'écrire. Il sert de mot de passe ici :
   ```sh
   docker login -u votrecompte
   ```
3. Construisez et envoyez.

   **Pour une machine comme la vôtre** (un PC et un NAS Intel ou AMD, par exemple) :
   ```sh
   docker build -t votrecompte/nabaztag:latest .
   docker push votrecompte/nabaztag:latest
   ```
   **Pour toutes à la fois** (PC, NAS ARM, Raspberry Pi) :
   ```sh
   docker run --privileged --rm tonistiigi/binfmt --install all      # une fois, inutile avec Docker Desktop
   docker buildx create --name toutes --driver docker-container --use # une fois
   docker buildx build --platform linux/amd64,linux/arm64,linux/arm/v7 \
     -t votrecompte/nabaztag:1.0.0 -t votrecompte/nabaztag:latest --push .
   ```
4. Sur le NAS, mettez `IMAGE=votrecompte/nabaztag:latest` dans `.env`, puis :
   ```sh
   docker login -u votrecompte      # seulement si le dépôt est privé
   docker compose pull && docker compose up -d
   ```

### Automatiquement, avec GitHub

Le dépôt sait le faire seul (`.github/workflows/publish.yml`). Donnez un numéro de version :

```sh
git tag v1.0.0 && git push origin v1.0.0
```

ou lancez-le à la main dans l'onglet « Actions », « publish », « Run workflow ». L'image est testée, construite pour les trois sortes de processeurs, et envoyée sur :

- **le registre de GitHub**, sans rien régler : `ghcr.io/drak3r-01/nabaztag`. Elle y est privée au départ. Rendez-la publique dans [ses réglages](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility), ou connectez le NAS avec `docker login ghcr.io` et un [jeton GitHub](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) qui a le droit `read:packages` ;
- **Docker Hub**, si vous ajoutez deux secrets dans « Settings », « Secrets and variables », « Actions » : `DOCKERHUB_USERNAME` et `DOCKERHUB_TOKEN` (le jeton de l'étape 2).

### Sans registre

```sh
docker save nabaztag | gzip > nabaztag.tar.gz      # sur votre ordinateur
docker load < nabaztag.tar.gz                      # sur le NAS, même sorte de processeur
```

## Développer

### Le serveur et le site

```sh
docker compose -f docker-compose.dev.yml up --build --watch
```

- <http://localhost:8080> : le site. Un changement dans `server/web` recharge la page aussitôt ; un changement dans un fichier Go redémarre le serveur.
- <http://localhost:8099> : le **faux lapin**. Il se connecte comme un vrai, « joue » en silence ce qu'on lui envoie, et fait ce que ferait une main :

```sh
curl localhost:8099/clic
curl localhost:8099/double
curl "localhost:8099/oreilles?g=3&d=12"
curl "localhost:8099/puce?id=d0021a0353184691"
```

`DEV_PASSWORD=essai` montre la page de mot de passe, `FAUX_FW=1798478636` fait passer le faux lapin pour un lapin flashé, `DEV_PORT` change le port du site.

Sans Docker, avec [Go](https://go.dev) 1.27 et `espeak-ng` :

```sh
cd server
WEB_DIR=web HTTP_LISTEN=:8080 go run .
go run ./fauxlapin -server 127.0.0.1:8080      # dans un autre terminal
go test ./...
```

Le faux lapin parle le protocole, rien de plus : il ne dit rien de ce que ferait le vrai programme ou le vrai firmware.

**Comment c'est fait.** Le serveur n'utilise que la bibliothèque standard de Go. Le lapin garde une connexion XMPP ouverte (port 5222) et vient chercher le reste en HTTP. Le site est servi tel quel depuis `server/web`, embarqué dans le programme : pas de Node, pas de paquets, pas de construction. `store.js` tient l'état, reçu en direct par `/api/events` ; chaque page a son fichier `page-….js` ; `rabbit.js` dessine le lapin en WebGL, avec les animations de lumières de Violet, et un dessin simple si le navigateur n'a pas WebGL.

### Le programme du lapin (`bytecode/`)

```sh
docker build -f docker/lapin/Dockerfile --output sortie .
cp sortie/bootcode.bin server/
```

ou, avec perl et python3 : `bytecode/build.sh`. Le résultat, `server/bootcode.bin`, fait partie du dépôt, et la CI vérifie qu'il correspond aux sources. Ce que ce programme améliore par rapport à celui de Violet :

- Une coupure du serveur ou du Wi-Fi ne bloque plus le lapin et ne le fait plus redémarrer : il se reconnecte seul.
- Une adresse IP suffit comme serveur, sur n'importe quel port. Le programme d'origine demandait un nom de domaine et des enregistrements DNS.
- Les réponses DHCP et DNS sont vérifiées, et une connexion morte est détectée en 2 minutes et demie.
- Un Ztamp laissé sur le nez est lu une fois, au lieu de biper à chaque seconde.
- Le bouton et les Ztamps sont signalés même quand le lapin dort.
- La couleur du socle peut être choisie par le serveur.
- Un son demandé pendant un enregistrement ne bloque plus le lapin.

### Le firmware (`firmware/`)

Voir [firmware/README.md](firmware/README.md) pour son découpage et ses essais, et [firmware/AUDIT.md](firmware/AUDIT.md) pour sa relecture.

### Ce que vérifie la CI

À chaque envoi : les tests du serveur ; l'image de production, démarrée, sauvegardée et restaurée avec un faux lapin ; sa construction pour ARM ; l'image de développement ; la construction du programme et du firmware ; les tests du firmware. Un dernier travail, `live`, essaie les vrais services (météo, bourse, radios, Piper, Whisper) et ne bloque rien s'ils sont en panne.

## Piloter par l'API

Tout ce que fait le site passe par là : Home Assistant, un script ou un raccourci de téléphone peuvent en faire autant. L'adresse MAC s'écrit en minuscules sans séparateur. Avec un mot de passe, ajoutez `-u x:motdepasse`.

```sh
R=http://192.168.1.20/api/rabbits/0019db000000
curl -X POST $R/action -d '{"type":"say","value":"Le linge est prêt"}'
curl -X POST $R/action -d '{"type":"play","value":"http://exemple.fr/radio.mp3","minutes":30}'
curl -X POST $R/messages -d '{"from":"Maman","text":"Je rentre à 19 h"}'
curl -X POST $R/ears -d '{"left":5,"right":10}'
curl -T conte.mp3 http://192.168.1.20/api/library/conte.mp3
curl http://192.168.1.20/api/status
curl -N http://192.168.1.20/api/events      # tout ce qui se passe, en direct (SSE)
```

Actions : `say`, `time`, `weather`, `air`, `news`, `freshnews`, `mail`, `stock`, `play`, `podcast`, `sound`, `player`, `jingle`, `dance`, `chor`, `messages`, `surprise`, `oracle`, `dice`, `chrono`, `counter`, `remember`, `summary`, `sleep`, `wake`, `toggle`, `stop`, `webhook`, et pour l'appui long `repeat`, `partner`, `voice`.

L'action `webhook` appelle une adresse de votre choix : un Ztamp ou le bouton peut donc déclencher un scénario Home Assistant.

L'ancienne API de Violet (`/vl/FR/api.jsp` et `api_stream.jsp`) répond aussi, pour les vieux scripts.

## Dépannage

| Ce qui se passe | À regarder |
|---|---|
| Le lapin n'apparaît pas | Son Wi-Fi (WPA avec TKIP, 2,4 GHz), l'adresse dans « Violet Platform » (avec `/vl`, sans `http://`), et le port 5222 ouvert dans le pare-feu du NAS |
| `port is already allocated` au démarrage | Un autre service utilise le port 80 (`HTTP_PORT=8080`) ou 5222 (à libérer) |
| Il se connecte puis se coupe | `DEBUG=1` dans `.env`, `docker compose up -d`, puis `docker compose logs -f nabaztag` |
| Il est connecté mais ne télécharge pas les sons | Donnez l'adresse vous-même : `SERVER_ADDRESS=192.168.1.20:8080` |
| Le site dit « cross-origin » ou refuse tout changement | Le proxy ne transmet pas le nom du site : `proxy_set_header Host $http_host` |
| « permission denied » dans le journal | Le dossier de données n'appartient pas à l'utilisateur 1000 : `sudo chown -R 1000:1000 <dossier>` |
| Mot de passe oublié | Changez `PASSWORD` dans `.env`, puis `docker compose up -d` |
| Trop d'essais de mot de passe | Après cinq erreurs, attendez une demi-minute |

## Limites

- La voix fournie d'office (espeak-ng) est compréhensible mais robotique.
- Le trafic se règle à la main ou par l'API, faute de source gratuite et sans compte.
- Non repris des services de Violet : Facebook, Twitter, le pilotage d'un ordinateur, le Mir:ror, le premier Nabaztag sans micro, les phrases dans d'autres langues que le français, et le courrier en POP3 (IMAP seulement).
- Le volume se règle avec la molette du lapin.
- Le journal est gardé en mémoire : les 300 derniers événements, depuis le démarrage du serveur.
- Sans `PASSWORD`, toute personne sur votre réseau peut commander le lapin.

## Origine et licences

- Code officiel de Violet, licence MIT : [sebastienhouzet/nabaztag-source-code](https://github.com/sebastienhouzet/nabaztag-source-code).
- Compilateur et plusieurs corrections, licence Apache 2.0 : [ClaraVnk/nabaztag](https://github.com/ClaraVnk/nabaztag).
- Icônes [Lucide](https://lucide.dev) (ISC), polices [Figtree](https://github.com/erikdkennedy/figtree) et [Gabarito](https://github.com/naipefoundry/gabarito) (SIL OFL 1.1).
- L'image Docker contient aussi [espeak-ng](https://github.com/espeak-ng/espeak-ng), sous licence GPL 3 : à savoir si vous la rendez publique.
- Détails dans [LICENSE](LICENSE).
