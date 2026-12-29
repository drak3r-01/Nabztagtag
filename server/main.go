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
	"regexp"
	"syscall"
	"time"
	_ "time/tzdata"
)

// The program every rabbit downloads when it starts, built from ../bytecode.
//
//go:embed bootcode.bin
var bootcode []byte

// what the rabbit gives as its own; higher here means it has not restarted
// since the server was updated
var bytecodeRevision = string(regexp.MustCompile(`\$Rev: (\d+) \$`).FindSubmatch(bootcode)[1])

func env(name, def string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return def
}

// healthy is the container's health check: its image holds no other program.
func healthy() bool {
	_, port, _ := net.SplitHostPort(env("HTTP_LISTEN", ":80"))
	res, err := (&http.Client{Timeout: 5 * time.Second}).Get("http://127.0.0.1:" + port + "/vl/locate.jsp")
	if err != nil {
		return false
	}
	res.Body.Close()
	return res.StatusCode == http.StatusOK
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "health" {
		if !healthy() {
			os.Exit(1)
		}
		return
	}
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
	srv.ttsServer, srv.asrServer = os.Getenv("TTS_SERVER"), os.Getenv("ASR_SERVER")

	if dir := os.Getenv("WEB_DIR"); dir != "" {
		srv.developSite(dir)
	}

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
