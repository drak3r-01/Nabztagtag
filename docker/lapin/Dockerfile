# Construit le code du lapin, depuis la racine du dépôt :
#
#   docker build -f docker/lapin/Dockerfile --output sortie .
#       -> sortie/bootcode.bin : le programme que le serveur envoie au lapin
#
#   docker build -f docker/lapin/Dockerfile --target firmware --output sortie \
#       --build-context cles=$HOME/cles .
#       -> en plus garde/guard.bin, secours/rescue.bin et app/app.bin, le nouveau firmware
#          (cles contient update.pub et program.pub, jamais les clés secrètes)
#
# À lire avant d'utiliser le firmware : firmware/FLASHER.md.

# Ubuntu 24.04 et pas autre chose : avec un autre compilateur, l'application peut
# ne plus tenir dans la mémoire du lapin.
FROM ubuntu:24.04 AS outils
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends perl python3 && rm -rf /var/lib/apt/lists/*
WORKDIR /src

FROM outils AS outils-firmware
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev gcc-arm-none-eabi libnewlib-arm-none-eabi \
	python3-cryptography python3-pip && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --break-system-packages unicorn

FROM outils AS compile-programme
COPY bytecode/ bytecode/
RUN mkdir -p server /out && bytecode/build.sh && cp server/bootcode.bin /out/

# Remplacé par le dossier donné avec --build-context cles=…
FROM scratch AS cles

FROM outils-firmware AS compile-firmware
COPY bytecode/ bytecode/
COPY firmware/ firmware/
COPY --from=cles / /cles/
ARG VERSION=
RUN if [ -e /cles/update.key ]; then echo "update.key est secrète : ne donnez que les fichiers .pub" >&2; exit 1; fi; \
	for f in update.pub program.pub; do [ -f /cles/$f ] || { echo "il manque $f dans le dossier des clés" >&2; exit 1; }; done
RUN firmware/build.sh /tmp/garde && firmware/rescue/build.sh /tmp/secours /cles/update.pub \
	&& VERSION=${VERSION:-$(date +%s)} firmware/app/build.sh /tmp/app /cles/program.pub
RUN mkdir -p /out/garde /out/secours /out/app && cp /tmp/garde/guard.bin /out/garde/ \
	&& cp /tmp/secours/rescue.bin /out/secours/ && cp /tmp/app/app.bin /out/app/

FROM scratch AS firmware
COPY --from=compile-programme /out/ /
COPY --from=compile-firmware /out/ /

FROM scratch AS programme
COPY --from=compile-programme /out/ /
