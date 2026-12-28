package main

import (
	"bytes"
	"cmp"
	"encoding/json"
	"encoding/xml"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"time"
)

const (
	maxRecording = 4 << 20
	maxUpload    = 20 << 20
)

func (s *Server) routes() http.Handler {
	m := http.NewServeMux()

	// what the rabbit asks for; with or without the /vl it was set up with
	for _, vl := range []string{"", "/vl"} {
		m.HandleFunc("GET "+vl+"/bc.jsp", func(w http.ResponseWriter, r *http.Request) {
			q := r.URL.Query()
			slog.Info("a rabbit starts", "from", r.RemoteAddr, "mac", mac(q.Get("m")), "firmware", q.Get("fw"))
			s.started(mac(q.Get("m")), q.Get("fw"))
			serve(w, "application/octet-stream", s.program)
		})
		m.HandleFunc("GET "+vl+"/locate.jsp", s.handleLocate)
		m.HandleFunc("GET "+vl+"/rfid.jsp", s.handleRFID)
		m.HandleFunc("POST "+vl+"/record.jsp", s.handleRecord)
		m.HandleFunc(vl+"/itmode.jsp", s.handleInteractive)
		m.HandleFunc("GET "+vl+"/fw/app.bin", s.handleFirmware)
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
	m.HandleFunc("GET /{$}", s.handlePage)
	m.HandleFunc("GET /assets/{path...}", func(w http.ResponseWriter, r *http.Request) {
		serveSite(w, r, "assets/"+r.PathValue("path"), http.StatusOK)
	})
	m.HandleFunc("POST /login", func(w http.ResponseWriter, r *http.Request) {
		if err := ownSite(r); err != nil {
			http.Error(w, "cross-site request", http.StatusForbidden)
			return
		}
		s.handleLogin(w, r)
	})
	m.HandleFunc("POST /logout", s.owner(func(w http.ResponseWriter, r *http.Request) { s.setCookie(w, r, "", -1) }))
	m.HandleFunc("GET /api/events", s.owner(s.handleEvents))
	m.HandleFunc("GET /api/status", s.owner(s.handleStatus))
	m.HandleFunc("PUT /api/rabbits/{mac}", s.owner(s.handleUpdate))
	m.HandleFunc("DELETE /api/rabbits/{mac}", s.owner(s.handleForget))
	m.HandleFunc("POST /api/rabbits/{mac}/action", s.owner(s.handleAction))
	m.HandleFunc("POST /api/rabbits/{mac}/preview", s.owner(s.handlePreview))
	m.HandleFunc("POST /api/rabbits/{mac}/ears", s.owner(s.handleEars))
	m.HandleFunc("POST /api/rabbits/{mac}/ambient", s.owner(s.handleAmbient))
	m.HandleFunc("POST /api/rabbits/{mac}/audio", s.owner(s.handleAudio))
	m.HandleFunc("GET /api/rabbits/{mac}/recording", s.owner(s.handleGetRecording))
	m.HandleFunc("POST /api/rabbits/{mac}/messages", s.owner(s.handleLeave))
	m.HandleFunc("GET /api/rabbits/{mac}/messages/{id}", s.owner(s.handleListen))
	m.HandleFunc("DELETE /api/rabbits/{mac}/messages/{id}", s.owner(func(w http.ResponseWriter, r *http.Request) {
		reply(w, s.forget(r.PathValue("mac"), r.PathValue("id")))
	}))
	m.HandleFunc("GET /api/library/{name}", s.owner(func(w http.ResponseWriter, r *http.Request) {
		s.serveFile(w, r, r.PathValue("name"))
	}))
	m.HandleFunc("PUT /api/library/{name}", s.owner(s.handleKeep))
	m.HandleFunc("DELETE /api/library/{name}", s.owner(func(w http.ResponseWriter, r *http.Request) {
		path, err := s.libraryFile(r.PathValue("name"))
		if err == nil {
			err = os.Remove(path)
			s.changed()
		}
		reply(w, err)
	}))
	m.HandleFunc("GET /api/program.pub", s.owner(func(w http.ResponseWriter, r *http.Request) {
		serve(w, "application/octet-stream", s.programKey)
	}))
	m.HandleFunc("PUT /api/firmware", s.owner(s.handleKeepFirmware))
	m.HandleFunc("POST /api/rabbits/{mac}/firmware", s.owner(func(w http.ResponseWriter, r *http.Request) {
		reply(w, s.updateFirmware(r.PathValue("mac")))
	}))
	m.HandleFunc("GET /api/backup", s.owner(s.handleBackup))
	m.HandleFunc("PUT /api/backup", s.owner(s.handleRestore))
	for _, name := range []string{"api.jsp", "api_stream.jsp"} {
		m.HandleFunc("/vl/FR/"+name, s.owner(s.handleVioletAPI))
	}
	return m
}

func serve(w http.ResponseWriter, ctype string, data []byte) {
	w.Header().Set("Content-Type", ctype)
	w.Header().Set("Content-Length", strconv.Itoa(len(data)))
	w.Write(data)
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
	Playing   bool              `json:"playing"`
	LastTag   string            `json:"lastTag"`
	LastTagAt time.Time         `json:"lastTagAt,omitzero"`
	Last      *Done             `json:"last,omitempty"`
	Sky       *Sky              `json:"sky,omitempty"`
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
		st.LastTag, st.LastTagAt = s.lastTag[m].id, s.lastTag[m].at
		st.Last, st.Sky = s.done[m], s.skies[m]
		st.Playing = s.streams[m] != nil || s.playing[m] != nil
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
	s.mu.Lock()
	events := slices.Clone(s.events)
	s.mu.Unlock()
	slices.Reverse(events)
	_, firmware, _ := s.firmware() // none is the usual case
	json.NewEncoder(w).Encode(map[string]any{"firmware": firmware, "rabbits": list, "jingles": jingles(), "library": s.library(), "sizes": s.sizes(), "events": events, "site": siteID, "locked": s.password != "",
		"bytecode": bytecodeRevision, "natural": s.ttsServer != "", "listens": s.asrServer != ""})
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

// handlePreview gives a sentence as the rabbit would say it, to hear it here.
func (s *Server) handlePreview(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Text, Voice  string
		Speed, Pitch int
	}
	if !body(w, r, &in) {
		return
	}
	c, ok := s.rabbit(r.PathValue("mac"))
	if !ok {
		reply(w, errOffline)
		return
	}
	if in.Voice != "" {
		c.Voice, c.Speed, c.Pitch = in.Voice, in.Speed, in.Pitch
		if err := c.check(); err != nil {
			reply(w, err)
			return
		}
	}
	wav, err := s.speak(in.Text, c)
	if err != nil {
		reply(w, err)
		return
	}
	serve(w, "audio/wav", wav)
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

// handleLeave takes {"from","text"}, or a sound as is with ?from=.
func (s *Server) handleLeave(w http.ResponseWriter, r *http.Request) {
	m := r.PathValue("mac")
	if _, ok := s.rabbit(m); !ok {
		reply(w, errOffline)
		return
	}
	var msg struct{ From, Text string }
	var audio []byte
	if strings.HasPrefix(r.Header.Get("Content-Type"), "audio/") {
		var err error
		msg.From = r.URL.Query().Get("from")
		if audio, err = io.ReadAll(http.MaxBytesReader(w, r.Body, maxUpload)); err != nil || len(audio) == 0 {
			http.Error(w, "fichier vide ou de plus de 20 Mo", http.StatusBadRequest)
			return
		}
	} else if !body(w, r, &msg) {
		return
	}
	msg.From, msg.Text = strings.TrimSpace(msg.From), strings.TrimSpace(msg.Text)
	if msg.Text == "" && audio == nil || len(msg.Text) > 4000 || len(msg.From) > 100 {
		http.Error(w, "message vide ou trop long", http.StatusBadRequest)
		return
	}
	reply(w, s.leave(m, cmp.Or(msg.From, "la maison"), msg.Text, audio))
}

func (s *Server) handleListen(w http.ResponseWriter, r *http.Request) {
	rabbit, _ := s.rabbit(r.PathValue("mac"))
	for _, m := range rabbit.Inbox {
		if m.ID == r.PathValue("id") && m.Audio != "" {
			raw, err := os.ReadFile(filepath.Join(s.dir(messagesDir), m.Audio))
			if err != nil {
				break
			}
			if pcm, err := decodeRecording(raw); err == nil && raw[20] == 0x11 { // left by a rabbit
				raw = pcm
			}
			serve(w, soundType(m.Audio), raw)
			return
		}
	}
	http.NotFound(w, r)
}

func (s *Server) serveFile(w http.ResponseWriter, r *http.Request, name string) {
	path, err := s.libraryFile(name)
	if err != nil {
		http.NotFound(w, r)
		return
	}
	if strings.HasSuffix(name, ".chor") {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
	}
	w.Header().Set("X-Content-Type-Options", "nosniff")
	http.ServeFile(w, r, path)
}

func (s *Server) handleKeep(w http.ResponseWriter, r *http.Request) {
	path, err := s.libraryFile(r.PathValue("name"))
	if err != nil {
		reply(w, err)
		return
	}
	var in io.Reader = http.MaxBytesReader(w, r.Body, maxSound)
	if strings.HasSuffix(path, ".chor") {
		raw, err := io.ReadAll(io.LimitReader(in, 256<<10))
		if err == nil {
			_, err = parseChor(string(raw))
		}
		if err != nil {
			reply(w, err)
			return
		}
		in = bytes.NewReader(raw)
	}
	err = keep(path, in)
	s.changed()
	reply(w, err)
}

// handleBackup gives every setting, passwords included: the file is as secret
// as they are.
func (s *Server) handleBackup(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	raw, err := json.MarshalIndent(s.rabbits, "", "  ")
	s.mu.Unlock()
	if err != nil {
		reply(w, err)
		return
	}
	w.Header().Set("Content-Disposition", `attachment; filename="nabaztag-reglages.json"`)
	serve(w, "application/json", raw)
}

func (s *Server) handleRestore(w http.ResponseWriter, r *http.Request) {
	var all map[string]Rabbit
	if !body(w, r, &all) {
		return
	}
	if len(all) == 0 {
		http.Error(w, "sauvegarde vide", http.StatusBadRequest)
		return
	}
	for m, n := range all {
		if !reMAC.MatchString(m) {
			reply(w, fmt.Errorf("sauvegarde invalide : %q", m))
			return
		}
		if err := n.check(); err != nil {
			reply(w, fmt.Errorf("%s : %w", m, err))
			return
		}
		all[m] = n
	}
	s.mu.Lock()
	for m, n := range all {
		for svc, v := range n.Ambient {
			if limit, ok := ambientMax[svc]; !ok || v > limit {
				delete(n.Ambient, svc)
			}
		}
		for i := range n.Inbox { // it names files: only ones of ours
			n.Inbox[i].Audio = filepath.Base(n.Inbox[i].Audio)
			if n.Inbox[i].Audio == "." {
				n.Inbox[i].Audio = ""
			}
		}
		s.rabbits[m] = &n
	}
	err := s.save()
	s.mu.Unlock()
	reply(w, err)
}

// handleVioletAPI is the public API Violet offered in 2006, for the scripts
// written for it: api.jsp?sn=...&token=...&tts=...&posleft=...&posright=...
func (s *Server) handleVioletAPI(w http.ResponseWriter, r *http.Request) {
	r.ParseForm()
	m := mac(r.Form.Get("sn"))
	answer, err := s.violet(m, r.Form)
	if err != nil {
		slog.Warn("violet api", "mac", m, "err", err)
		var b bytes.Buffer
		xml.EscapeText(&b, []byte(err.Error()))
		answer = "<message>ERROR</message><comment>" + b.String() + "</comment>"
	}
	w.Header().Set("Content-Type", "text/xml; charset=utf-8")
	io.WriteString(w, `<?xml version="1.0" encoding="UTF-8"?><rsp>`+answer+"</rsp>")
}

func (s *Server) violet(m string, q url.Values) (string, error) {
	r, ok := s.rabbit(m)
	if !ok {
		return "<message>NOGOODSERIAL</message>", nil
	}
	var out strings.Builder
	message := func(name string) { out.WriteString("<message>" + name + "</message>") }
	tag := func(name, value string) {
		out.WriteString("<" + name + ">")
		xml.EscapeText(&out, []byte(value))
		out.WriteString("</" + name + ">")
	}
	left, right := r.Ambient[svcEarLeft], r.Ambient[svcEarRight]
	if q.Has("posleft") || q.Has("posright") {
		var err1, err2 error
		if q.Has("posleft") {
			left, err1 = strconv.Atoi(q.Get("posleft"))
		}
		if q.Has("posright") {
			right, err2 = strconv.Atoi(q.Get("posright"))
		}
		if err1 != nil || err2 != nil || min(left, right) < 0 || max(left, right) > earMax {
			message("EARPOSITIONNOTSENT")
		} else if err := s.moveEars(m, left, right); err != nil {
			return "", err
		} else {
			message("EARPOSITIONSENT")
		}
	}
	if q.Has("ears") {
		message("POSITIONEAR")
		tag("leftposition", strconv.Itoa(left))
		tag("rightposition", strconv.Itoa(right))
	}
	switch q.Get("action") {
	case "3":
		fmt.Fprintf(&out, `<listreceivedmsg nb="%d"/>`, len(r.Inbox))
	case "4":
		tag("timezone", time.Now().Location().String())
	case "7":
		tag("rabbitSleep", map[bool]string{true: "YES", false: "NO"}[r.Asleep])
	case "8":
		tag("rabbitVersion", "V2")
	case "9":
		fmt.Fprintf(&out, `<voiceListTTS nb="1"/><voice lang="fr" command="%s"/>`, r.Voice)
	case "10":
		tag("rabbitName", r.Name)
	case "11":
		out.WriteString(`<langListUser nb="1"/><myLang lang="fr"/>`)
	case "13", "14":
		if err := s.setAsleep(m, q.Get("action") == "13"); err != nil {
			return "", err
		}
		message("COMMANDSENT")
	}
	if text := q.Get("chor"); text != "" {
		if err := s.do(m, Action{Type: "chor", Value: text}); err != nil {
			return "", err
		}
		message("CHORSENT")
	}
	if text := q.Get("tts"); text != "" {
		if err := s.say(m, text); err != nil {
			return "", err
		}
		message("TTSSENT")
	}
	if list := q.Get("urlList"); list != "" {
		for u := range strings.SplitSeq(list, "|") {
			if err := s.playURL(m, u, 0); err != nil {
				return "", err
			}
		}
		message("WEBRADIOSENT")
	}
	return out.String(), nil
}
