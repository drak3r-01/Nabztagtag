package main

import (
	"cmp"
	"crypto/hmac"
	"crypto/sha256"
	"crypto/subtle"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"log/slog"
	"net"
	"net/http"
	"os"
	"path"
	"strconv"
	"strings"
	"time"
)

// The web site: static files, the password page, and what tells an open page
// that something just happened.

//go:embed web
var embedded embed.FS

var (
	siteFS fs.FS
	siteID string // changes with the files, so that an open page reloads itself
)

func init() {
	siteFS, _ = fs.Sub(embedded, "web")
	siteID = fingerprint(siteFS)
}

// fingerprint sums up every file: its content where it is embedded, which has
// no dates, else its size and date.
func fingerprint(files fs.FS) string {
	h := sha256.New()
	fs.WalkDir(files, ".", func(name string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		info, err := d.Info()
		if err != nil {
			return err
		}
		fmt.Fprintln(h, name, info.Size(), info.ModTime().UnixNano())
		if info.ModTime().IsZero() {
			raw, _ := fs.ReadFile(files, name)
			h.Write(raw)
		}
		return nil
	})
	return hex.EncodeToString(h.Sum(nil)[:8])
}

// developSite serves the site from a folder, and has open pages reload when a
// file of it changes.
func (s *Server) developSite(dir string) {
	siteFS = os.DirFS(dir)
	last := fingerprint(siteFS)
	siteID = last + "-" + strconv.FormatInt(time.Now().Unix(), 36)
	slog.Info("development site", "dir", dir)
	go func() {
		for range time.Tick(400 * time.Millisecond) {
			if now := fingerprint(siteFS); now != last {
				last = now
				s.tell("reload", nil)
			}
		}
	}()
}

var ctypes = map[string]string{".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".html": "text/html; charset=utf-8",
	".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2", ".json": "application/json", ".webmanifest": "application/manifest+json"}

func serveSite(w http.ResponseWriter, r *http.Request, name string, code int) {
	raw, err := fs.ReadFile(siteFS, name)
	ctype := ctypes[path.Ext(name)]
	if err != nil || ctype == "" {
		http.NotFound(w, r)
		return
	}
	sum := sha256.Sum256(raw)
	tag := `"` + hex.EncodeToString(sum[:8]) + `"`
	h := w.Header()
	h.Set("X-Content-Type-Options", "nosniff")
	h.Set("Referrer-Policy", "no-referrer")
	h.Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
	h.Set("Cache-Control", "no-cache") // kept, but always asked for again
	h.Set("ETag", tag)
	if code == http.StatusOK && r.Header.Get("If-None-Match") == tag {
		w.WriteHeader(http.StatusNotModified)
		return
	}
	h.Set("Content-Type", ctype)
	h.Set("Content-Length", strconv.Itoa(len(raw)))
	w.WriteHeader(code)
	w.Write(raw)
}

func (s *Server) handlePage(w http.ResponseWriter, r *http.Request) {
	if err := s.allowed(r); err != nil {
		serveSite(w, r, "login.html", http.StatusUnauthorized)
		return
	}
	serveSite(w, r, "index.html", http.StatusOK)
}

// --- who may come in ---

const (
	cookieName = "nabaztag"
	cookieLife = 90 * 24 * time.Hour
	maxGuesses = 5
	guessPause = 30 * time.Second
)

var (
	errPassword = errors.New("mot de passe incorrect")
	errGuesses  = errors.New("trop d'essais, attendez une demi-minute")
)

type guesses struct {
	n     int
	until time.Time
}

// guess checks a password, and makes whoever keeps failing wait.
func (s *Server) guess(from, given string) error {
	host, _, _ := net.SplitHostPort(from)
	s.mu.Lock()
	defer s.mu.Unlock()
	g := s.guesses[host]
	if g.n >= maxGuesses && time.Now().Before(g.until) {
		return errGuesses
	}
	if subtle.ConstantTimeCompare([]byte(given), []byte(s.password)) == 1 {
		delete(s.guesses, host)
		return nil
	}
	if len(s.guesses) > 1000 {
		clear(s.guesses)
	}
	s.guesses[host] = guesses{g.n + 1, time.Now().Add(guessPause)}
	return errPassword
}

// pass is what the cookie holds: an end date and its proof. Another password
// makes every pass worthless.
func (s *Server) pass(end int64) string {
	h := hmac.New(sha256.New, s.secret)
	fmt.Fprintf(h, "session|%d|%s", end, s.password)
	return fmt.Sprintf("%d.%x", end, h.Sum(nil))
}

func (s *Server) allowed(r *http.Request) error {
	if s.password == "" {
		return nil
	}
	// Violet's API acts on a plain GET, which a link from another site can do
	// with our cookie: it takes the password only.
	if c, err := r.Cookie(cookieName); err == nil && !strings.HasPrefix(r.URL.Path, "/vl/") {
		text, _, _ := strings.Cut(c.Value, ".")
		if end, err := strconv.ParseInt(text, 10, 64); err == nil && time.Now().Unix() < end &&
			hmac.Equal([]byte(c.Value), []byte(s.pass(end))) {
			return nil
		}
	}
	_, given, _ := r.BasicAuth()
	if given = cmp.Or(r.URL.Query().Get("token"), given); given == "" {
		return errPassword
	}
	return s.guess(r.RemoteAddr, given)
}

func (s *Server) handleLogin(w http.ResponseWriter, r *http.Request) {
	var in struct{ Password string }
	if !body(w, r, &in) {
		return
	}
	if err := s.guess(r.RemoteAddr, in.Password); err != nil {
		http.Error(w, err.Error(), map[error]int{errPassword: http.StatusUnauthorized, errGuesses: http.StatusTooManyRequests}[err])
		return
	}
	s.setCookie(w, r, s.pass(time.Now().Add(cookieLife).Unix()), int(cookieLife.Seconds()))
}

func (s *Server) setCookie(w http.ResponseWriter, r *http.Request, value string, age int) {
	http.SetCookie(w, &http.Cookie{Name: cookieName, Value: value, Path: "/", MaxAge: age, HttpOnly: true,
		SameSite: http.SameSiteLaxMode, Secure: r.TLS != nil || r.Header.Get("X-Forwarded-Proto") == "https"})
	w.WriteHeader(http.StatusNoContent)
}

// owner guards everything but the rabbit's own requests, which carry no
// credential. No password set means whoever is on the home network.
func (s *Server) owner(h http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if err := ownSite(r); err != nil {
			http.Error(w, "cross-site request", http.StatusForbidden)
			return
		}
		if err := s.allowed(r); err != nil {
			// browsers have the password page, and would open a box of theirs
			if !strings.HasPrefix(r.UserAgent(), "Mozilla/") {
				w.Header().Set("WWW-Authenticate", `Basic realm="Nabaztag"`)
			}
			http.Error(w, err.Error(), http.StatusUnauthorized)
			return
		}
		h(w, r)
	}
}

var crossOrigin = http.NewCrossOriginProtection()

// ownSite refuses what another site has a browser do here. Over plain HTTP
// browsers send no Sec-Fetch-Site, only an Origin with what changes something.
func ownSite(r *http.Request) error {
	if site := r.Header.Get("Sec-Fetch-Site"); site == "cross-site" || site == "same-site" {
		return errors.New(site)
	}
	return crossOrigin.Check(r)
}

// --- live pages ---

// Show is what a rabbit starts doing, for the page to draw it.
type Show struct {
	MAC  string `json:"mac"`
	Kind string `json:"kind"` // say, chor, play, jingle, stop, click, tag
	Text string `json:"text,omitempty"`
	MS   int    `json:"ms,omitempty"`
	Chor []byte `json:"chor,omitempty"` // as the rabbit gets it
}

// tell sends an event to every open page. One too slow to follow misses some:
// it asks for the whole state anyway.
func (s *Server) tell(event string, data any) {
	raw, _ := json.Marshal(data)
	line := fmt.Sprintf("event: %s\ndata: %s\n\n", event, raw)
	s.pagesMu.Lock()
	defer s.pagesMu.Unlock()
	for page := range s.pages {
		select {
		case page <- line:
		default:
		}
	}
}

func (s *Server) changed() { s.tell("status", nil) }

const maxPages = 50

func (s *Server) handleEvents(w http.ResponseWriter, r *http.Request) {
	page := make(chan string, 32)
	s.pagesMu.Lock()
	full := len(s.pages) >= maxPages
	if !full {
		s.pages[page] = struct{}{}
	}
	s.pagesMu.Unlock()
	if full {
		http.Error(w, "trop de pages ouvertes", http.StatusServiceUnavailable)
		return
	}
	defer func() {
		s.pagesMu.Lock()
		delete(s.pages, page)
		s.pagesMu.Unlock()
	}()
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("X-Accel-Buffering", "no") // for nginx, common in front of a NAS
	rc := http.NewResponseController(w)
	line := fmt.Sprintf("event: hello\ndata: %q\n\n", siteID)
	alive := time.NewTicker(25 * time.Second)
	defer alive.Stop()
	for {
		rc.SetWriteDeadline(time.Now().Add(20 * time.Second))
		if _, err := w.Write([]byte(line)); err != nil || rc.Flush() != nil {
			return
		}
		select {
		case <-r.Context().Done():
			return
		case line = <-page:
		case <-alive.C:
			line = ":\n\n"
		}
	}
}
