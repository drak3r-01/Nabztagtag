# Une image par usage :
#   dev    travailler sur le serveur et le site (voir docker-compose.dev.yml)
#   prod   le serveur seul, sans système autour ; c'est ce que donne "docker build ."
# L'image qui construit le code du lapin est à part : docker/lapin/Dockerfile.

FROM golang:1.27-alpine AS dev
RUN apk add --no-cache espeak-ng
WORKDIR /src/server
COPY server/ .
RUN go build ./... # garde le cache de compilation dans l'image, pour redémarrer vite
ENV DATA_DIR=/data WEB_DIR=/src/server/web
VOLUME /data
EXPOSE 80 5222
CMD ["go", "run", "."]

# Compile sur la machine qui construit, pour l'architecture demandée : pas
# d'émulation, même pour un NAS ARM.
FROM --platform=$BUILDPLATFORM golang:1.27-alpine AS build
ARG TARGETOS TARGETARCH TARGETVARIANT
WORKDIR /src
COPY server/ .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH GOARM=${TARGETVARIANT#v} \
	go build -trimpath -ldflags="-s -w" -o /out/nabaztag .

# La voix simple, avec ses seules bibliothèques.
FROM alpine:3.25 AS voice
RUN apk add --no-cache espeak-ng ca-certificates
RUN mkdir -p /out/usr/share /out/etc/ssl/certs /out/data /out/tmp && chown 1000:1000 /out/data && chmod 1777 /out/tmp \
	&& cp /etc/ssl/certs/ca-certificates.crt /out/etc/ssl/certs/ \
	&& cp -r /usr/share/espeak-ng-data /out/usr/share/ \
	&& { echo /usr/bin/espeak-ng; ldd /usr/bin/espeak-ng | grep -o '/[^ ]*'; } | sort -u | while read -r f; do install -D "$f" "/out$f"; done
# elle doit marcher avec ce qui a été copié, et rien d'autre
RUN chroot /out /usr/bin/espeak-ng -v fr -w /tmp/essai.wav "Bonjour" && rm /out/tmp/essai.wav

FROM scratch AS prod
COPY --from=voice /out/ /
COPY --from=build /out/nabaztag /nabaztag
USER 1000:1000
ENV DATA_DIR=/data PATH=/usr/bin
VOLUME /data
EXPOSE 80 5222
HEALTHCHECK --interval=1m --timeout=10s --start-period=30s --start-interval=2s CMD ["/nabaztag", "health"]
ENTRYPOINT ["/nabaztag"]
