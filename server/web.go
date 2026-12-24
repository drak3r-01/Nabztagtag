package main

import (
	"crypto/subtle"
	_ "embed"
	"encoding/json"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/url"
	"regexp"
	"strconv"
	"strings"
)

//go:embed index.html
var page []byte

const (
	maxRecording = 4 << 20
	maxUpload    = 20 << 20
)

func (s *Server) routes() http.Handler {
	m := http.NewServeMux()

	// what the rabbit asks for; with or without the /vl it was set up with
	for _, vl := range []string{"", "/vl"} {
		m.HandleFunc("GET "+vl+"/bc.jsp", func(w http.ResponseWriter, r *http.Request) {
			slog.Info("a rabbit starts", "from", r.RemoteAddr, "mac", mac(r.URL.Query().Get("m")))
			serve(w, "application/octet-stream", bootcode)
		})
		m.HandleFunc("GET "+vl+"/locate.jsp", s.handleLocate)
		m.HandleFunc("GET "+vl+"/rfid.jsp", s.handleRFID)
		m.HandleFunc("POST "+vl+"/record.jsp", s.handleRecord)
	}
	m.HandleFunc("GET /res/{id}", func(w http.ResponseWriter, r *http.Request) {
		if item, ok := s.store.get(r.PathValue("id")); ok {
			serve(w, item.ctype, item.data)
			return
		}
		http.NotFound(w, r)
	})
	m.HandleFunc("GET /stream/{id}", s.handleStream)
	m.Handle("GET /sounds/", http.FileServerFS(sounds))

	// people and home automation
	m.HandleFunc("GET /{$}", s.owner(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
		serve(w, "text/html; charset=utf-8", page)
	}))
	m.HandleFunc("GET /api/status", s.owner(s.handleStatus))
	m.HandleFunc("PUT /api/rabbits/{mac}", s.owner(s.handleUpdate))
	m.HandleFunc("DELETE /api/rabbits/{mac}", s.owner(s.handleForget))
	m.HandleFunc("POST /api/rabbits/{mac}/action", s.owner(s.handleAction))
	m.HandleFunc("POST /api/rabbits/{mac}/ears", s.owner(s.handleEars))
	m.HandleFunc("POST /api/rabbits/{mac}/ambient", s.owner(s.handleAmbient))
	m.HandleFunc("POST /api/rabbits/{mac}/audio", s.owner(s.handleAudio))
	m.HandleFunc("GET /api/rabbits/{mac}/recording", s.owner(s.handleGetRecording))
	m.HandleFunc("GET /vl/FR/api.jsp", s.owner(s.handleVioletAPI))
	return m
}

func serve(w http.ResponseWriter, ctype string, data []byte) {
	w.Header().Set("Content-Type", ctype)
	w.Header().Set("Content-Length", strconv.Itoa(len(data)))
	w.Write(data)
}

// owner guards everything but the rabbit's own requests, which carry no
// credential. No password set means whoever is on the home network.
func (s *Server) owner(h http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if site := r.Header.Get("Sec-Fetch-Site"); site == "cross-site" || site == "same-site" {
			if r.Method != "GET" || r.URL.Path != "/" { // a link to the page is fine
				http.Error(w, "cross-site request", http.StatusForbidden)
				return
			}
		}
		if s.password != "" {
			_, given, _ := r.BasicAuth()
			if t := r.URL.Query().Get("token"); t != "" {
				given = t
			}
			if subtle.ConstantTimeCompare([]byte(given), []byte(s.password)) != 1 {
				w.Header().Set("WWW-Authenticate", `Basic realm="Nabaztag"`)
				http.Error(w, "mot de passe", http.StatusUnauthorized)
				return
			}
		}
		h(w, r)
	}
}

func mac(sn string) string {
	sn = strings.ToLower(strings.ReplaceAll(sn, ":", ""))
	if !reMAC.MatchString(sn) {
		return ""
	}
	return sn
}

var reHost = regexp.MustCompile(`^[\w.-]+(:\d+)?$`)

// handleLocate tells the rabbit where everything is: here, under the address
// it already used to get here, unless SERVER_ADDRESS says otherwise.
func (s *Server) handleLocate(w http.ResponseWriter, r *http.Request) {
	addr := s.address
	if addr == "" {
		addr = r.Host
	}
	if !reHost.MatchString(addr) {
		http.Error(w, "host", http.StatusBadRequest)
		return
	}
	name, _, _ := strings.Cut(addr, ":")
	serve(w, "text/plain", []byte("ping "+addr+"\nbroad "+addr+"\nxmpp_domain "+name+"\n"))
}

func (s *Server) handleRFID(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	m, tag := mac(q.Get("sn")), strings.ToLower(q.Get("t"))
	if m == "" || s.session(m) == nil || !regexp.MustCompile(`^[0-9a-f]{2,32}$`).MatchString(tag) {
		http.Error(w, "rfid", http.StatusBadRequest)
		return
	}
	s.onTag(m, tag)
	// The rabbit runs the answer, and takes an empty one for an error: give it
	// what its belly already shows.
	serve(w, "application/octet-stream", frame(s.initBlocks(m)[0]))
}

func (s *Server) handleRecord(w http.ResponseWriter, r *http.Request) {
	m := mac(r.URL.Query().Get("sn"))
	if m == "" || s.session(m) == nil {
		http.Error(w, "record", http.StatusForbidden)
		return
	}
	wav, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxRecording))
	if err == nil {
		_, err = decodeRecording(wav)
	}
	if err != nil {
		http.Error(w, "record", http.StatusBadRequest)
		return
	}
	s.onRecording(m, wav)
	serve(w, "text/plain", []byte("ok"))
}

func reply(w http.ResponseWriter, err error) {
	if err != nil {
		code := http.StatusBadRequest
		if errors.Is(err, errOffline) {
			code = http.StatusConflict
		}
		http.Error(w, err.Error(), code)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

func body(w http.ResponseWriter, r *http.Request, into any) bool {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20)).Decode(into); err != nil {
		http.Error(w, "JSON invalide : "+err.Error(), http.StatusBadRequest)
		return false
	}
	return true
}

type rabbitStatus struct {
	MAC       string            `json:"mac"`
	Online    bool              `json:"online"`
	Since     string            `json:"since,omitempty"`
	State     map[string]string `json:"state,omitempty"`
	Recording bool              `json:"recording"`
	LastTag   string            `json:"lastTag"`
	Settings  Rabbit            `json:"settings"`
}

func (s *Server) handleStatus(w http.ResponseWriter, r *http.Request) {
	list := []rabbitStatus{}
	for _, m := range s.macs() {
		c, ok := s.rabbit(m)
		if !ok {
			continue
		}
		c.Mail.Password = ""
		st := rabbitStatus{MAC: m, Settings: c, Recording: s.recording(m) != nil}
		s.mu.Lock()
		st.LastTag = s.lastTag[m].id
		s.mu.Unlock()
		if x := s.session(m); x != nil {
			x.mu.Lock()
			st.Online, st.Since, st.State = true, x.since.Format("2006-01-02T15:04:05Z07:00"), x.fields
			x.mu.Unlock()
		}
		list = append(list, st)
	}
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	json.NewEncoder(w).Encode(map[string]any{"rabbits": list, "jingles": jingles()})
}

func (s *Server) handleUpdate(w http.ResponseWriter, r *http.Request) {
	var n Rabbit
	if body(w, r, &n) {
		reply(w, s.update(r.PathValue("mac"), n))
	}
}

func (s *Server) handleForget(w http.ResponseWriter, r *http.Request) {
	m := r.PathValue("mac")
	if s.session(m) != nil {
		http.Error(w, "débranchez d'abord ce lapin", http.StatusConflict)
		return
	}
	s.mu.Lock()
	delete(s.rabbits, m)
	err := s.save()
	s.mu.Unlock()
	reply(w, err)
}

func (s *Server) handleAction(w http.ResponseWriter, r *http.Request) {
	var a Action
	if body(w, r, &a) {
		reply(w, s.do(r.PathValue("mac"), a))
	}
}

func (s *Server) handleEars(w http.ResponseWriter, r *http.Request) {
	var e struct{ Left, Right int }
	if body(w, r, &e) {
		reply(w, s.moveEars(r.PathValue("mac"), e.Left, e.Right))
	}
}

func (s *Server) handleAmbient(w http.ResponseWriter, r *http.Request) {
	var values map[int]int
	if !body(w, r, &values) {
		return
	}
	for svc, v := range values {
		if err := s.setAmbient(r.PathValue("mac"), svc, v); err != nil {
			reply(w, err)
			return
		}
	}
	reply(w, nil)
}

func (s *Server) handleAudio(w http.ResponseWriter, r *http.Request) {
	data, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxUpload))
	if err != nil || len(data) == 0 {
		http.Error(w, "fichier vide ou de plus de 20 Mo", http.StatusBadRequest)
		return
	}
	reply(w, s.play(r.PathValue("mac"), "ST broadcast/res/"+s.store.add(data, "audio/mpeg")))
}

func (s *Server) handleGetRecording(w http.ResponseWriter, r *http.Request) {
	wav := s.recording(r.PathValue("mac"))
	if wav == nil {
		http.NotFound(w, r)
		return
	}
	pcm, err := decodeRecording(wav)
	if err != nil {
		reply(w, err)
		return
	}
	w.Header().Set("Cache-Control", "no-store")
	serve(w, "audio/wav", pcm)
}

// handleVioletAPI is the public API Violet offered in 2006, for the scripts
// written for it: api.jsp?sn=...&token=...&tts=...&posleft=...&posright=...
func (s *Server) handleVioletAPI(w http.ResponseWriter, r *http.Request) {
	q, m := r.URL.Query(), mac(r.URL.Query().Get("sn"))
	err := s.violet(m, q)
	w.Header().Set("Content-Type", "text/xml; charset=utf-8")
	if err != nil {
		slog.Warn("violet api", "mac", m, "err", err)
		io.WriteString(w, `<?xml version="1.0" encoding="UTF-8"?><rsp><message>ERROR</message></rsp>`)
		return
	}
	io.WriteString(w, `<?xml version="1.0" encoding="UTF-8"?><rsp><message>COMMANDSENT</message></rsp>`)
}

func (s *Server) violet(m string, q url.Values) error {
	if s.session(m) == nil {
		return errOffline
	}
	if q.Has("posleft") || q.Has("posright") {
		left, err1 := strconv.Atoi(q.Get("posleft"))
		right, err2 := strconv.Atoi(q.Get("posright"))
		if err1 != nil || err2 != nil {
			return errors.New("positions d'oreilles invalides")
		}
		if err := s.moveEars(m, left, right); err != nil {
			return err
		}
	}
	switch q.Get("action") {
	case "13":
		return s.do(m, Action{Type: "sleep"})
	case "14":
		return s.do(m, Action{Type: "wake"})
	}
	if t := q.Get("tts"); t != "" {
		return s.say(m, t)
	}
	if u := q.Get("urlList"); u != "" {
		return s.playURL(m, u)
	}
	return nil
}
