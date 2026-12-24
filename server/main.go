// Nabaztag home server: everything a stock Nabaztag:tag needs, in one binary.
package main

import (
	_ "embed"
	"log/slog"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"
	_ "time/tzdata"
)

// The program every rabbit downloads when it starts, built from ../bytecode.
//
//go:embed bootcode.bin
var bootcode []byte

func env(name, def string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return def
}

func main() {
	level := slog.LevelInfo
	if os.Getenv("DEBUG") != "" {
		level = slog.LevelDebug
	}
	slog.SetDefault(slog.New(slog.NewTextHandler(os.Stdout, &slog.HandlerOptions{Level: level})))

	srv, err := newServer(filepath.Join(env("DATA_DIR", "data"), "nabaztag.json"))
	if err != nil {
		slog.Error("reading the settings", "err", err)
		os.Exit(1)
	}
	srv.password = os.Getenv("PASSWORD")
	srv.address = os.Getenv("SERVER_ADDRESS")

	xmpp, err := net.Listen("tcp", env("XMPP_LISTEN", ":5222"))
	if err != nil {
		slog.Error("xmpp", "err", err)
		os.Exit(1)
	}
	go srv.serveXMPP(xmpp)
	go srv.runServices()

	web := &http.Server{Addr: env("HTTP_LISTEN", ":80"), Handler: srv.routes(), ReadHeaderTimeout: 10 * time.Second, IdleTimeout: time.Minute}
	go func() {
		stop := make(chan os.Signal, 1)
		signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
		<-stop
		web.Close()
	}()
	slog.Info("ready", "http", web.Addr, "xmpp", xmpp.Addr())
	if err := web.ListenAndServe(); err != http.ErrServerClosed {
		slog.Error("http", "err", err)
		os.Exit(1)
	}
}
