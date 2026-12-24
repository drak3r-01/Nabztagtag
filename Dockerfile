FROM golang:1.27-alpine AS build
WORKDIR /src
COPY server/ .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /nabaztag .

FROM alpine:3.22
RUN apk add --no-cache espeak-ng && adduser -D -H -u 1000 nabaztag && install -d -o nabaztag /data
COPY --from=build /nabaztag /nabaztag
USER nabaztag
ENV DATA_DIR=/data
VOLUME /data
EXPOSE 80 5222
HEALTHCHECK --interval=1m CMD wget -qO /dev/null http://127.0.0.1/vl/locate.jsp || exit 1
ENTRYPOINT ["/nabaztag"]
