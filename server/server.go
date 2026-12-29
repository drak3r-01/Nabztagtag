package main

import (
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"log/slog"
	"maps"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"sync"
	"time"
)

// Action is what a click, a tag, the clock or the page can make a rabbit do.
type Action struct {
	Type    string `json:"type"`
	Value   string `json:"value,omitempty"`
	Minutes int    `json:"minutes,omitempty"` // a sound stops by itself after that long
}

// Schedule runs an action at Time or, with Every, from Time to Until.
type Schedule struct {
	Time   string `json:"time"` // "07:30"
	Until  string `json:"until,omitempty"`
	Every  int    `json:"every,omitempty"`  // minutes
	Random bool   `json:"random,omitempty"` // at chance, about that often
	Days   []int  `json:"days"`             // 0 is Sunday; empty is every day
	Off    bool   `json:"off,omitempty"`    // kept, but not run
	Action Action `json:"action"`
}

// Shortcut is a button of the page, one press away.
type Shortcut struct {
	Name   string `json:"name"`
	Icon   string `json:"icon,omitempty"`
	Action Action `json:"action"`
}

type Tag struct {
	Name   string `json:"name"`
	Action Action `json:"action"`
}

type Mailbox struct {
	Host     string `json:"host"` // "imap.example.org" or with ":993"
	User     string `json:"user"`
	Password string `json:"password,omitempty"`
}

// Rabbit is one rabbit's settings, as kept on disk.
type Rabbit struct {
	Name        string         `json:"name"`
	Voice       string         `json:"voice"`
	Speed       int            `json:"speed"`
	Pitch       int            `json:"pitch"`
	City        string         `json:"city"`
	ShowWeather bool           `json:"showWeather"`
	ShowAir     bool           `json:"showAir"`
	Clock       bool           `json:"clock"`
	SayMail     bool           `json:"sayMail"`
	Stock       string         `json:"stock"`     // a Yahoo Finance symbol, such as ^FCHI
	Palette     int            `json:"palette"`   // colours while it plays: 0 at random, else 1 to 7
	Signature   string         `json:"signature"` // jingle before it speaks
	Sayings     []string       `json:"sayings"`   // the owner's own surprises
	Mail        Mailbox        `json:"mail"`
	Partner     string         `json:"partner"`
	Click       Action         `json:"click"`
	DoubleClick Action         `json:"doubleClick"`
	Record      Action         `json:"record"`
	Tags        map[string]Tag `json:"tags"`
	Schedule    []Schedule     `json:"schedule"`
	Shortcuts   []Shortcut     `json:"shortcuts"` // null until the owner changes them

	State
}

// State is what the rabbit's life changes, and the settings page never sends.
type State struct {
	Ambient   map[int]int       `json:"ambient"` // what its belly and nose show
	Asleep    bool              `json:"asleep"`
	Inbox     []Message         `json:"inbox"`
	Bookmarks map[string]mark   `json:"bookmarks"` // where a book was left
	Counters  map[string]count  `json:"counters"`  // chrono, counter, remember
	Seen      map[string]string `json:"seen"`      // last title read, per feed
	Stats     map[string]int    `json:"stats"`     // since the last summary
	Firmware  string            `json:"firmware"`  // version of our own firmware, empty for a stock rabbit
}

type Message struct {
	ID    string    `json:"id"`
	From  string    `json:"from"`
	At    time.Time `json:"at"`
	Text  string    `json:"text,omitempty"`
	Audio string    `json:"audio,omitempty"` // file in the messages folder
	Read  bool      `json:"read"`
}

type mark struct {
	Track, At int
}

type count struct {
	N  int
	At time.Time
}

func (r Rabbit) unread() (n int) {
	for _, m := range r.Inbox {
		if !m.Read {
			n++
		}
	}
	return n
}

func defaultRabbit(mac string) *Rabbit {
	return &Rabbit{
		Name: "Lapin " + mac[8:], Voice: "fr", Speed: 150, Pitch: 60,
		Click: Action{Type: "time"}, DoubleClick: Action{Type: "weather"}, Record: Action{Type: "repeat"},
		Tags: map[string]Tag{}, State: State{Ambient: map[int]int{svcTaichi: 40}},
	}
}

type seenTag struct {
	id string
	at time.Time
}

type Server struct {
	password, address string
	ttsServer         string // Wyoming servers: a natural voice, speech recognition
	asrServer         string
	file              string
	store             *store

	mu         sync.Mutex
	rabbits    map[string]*Rabbit
	sessions   map[string]*session
	streams    map[string]*context.CancelFunc // stops the stream a rabbit is playing
	records    map[string][]byte              // last recording, as the rabbit sent it
	lastTag    map[string]seenTag
	playing    map[string]*playlist // what a rabbit in interactive mode plays
	mails      map[string]int       // unread mails at the last look
	program    []byte               // the bytecode as rabbits download it, signed
	programKey []byte               // the public key that checks it
	booted     map[string]string    // firmware each rabbit gave when it started, until it connects
	events     []Event
	done       map[string]*Done // last thing each was asked
	skies      map[string]*Sky
	secret     []byte             // signs the pages' passes
	guesses    map[string]guesses // wrong passwords, by address

	pagesMu sync.Mutex // on its own: pages are told things with mu held
	pages   map[chan string]struct{}
}

type Done struct {
	At     time.Time `json:"at"`
	Action Action    `json:"action"`
}

// Event is a line of the page's journal.
type Event struct {
	At   time.Time `json:"at"`
	MAC  string    `json:"mac"`
	Kind string    `json:"kind"` // on, off, click, ears, tag, voice, message, firmware, error
	Text string    `json:"text"`
}

const maxEvents = 300

func (s *Server) note(mac, kind, format string, args ...any) {
	defer s.changed()
	e := Event{time.Now(), mac, kind, fmt.Sprintf(format, args...)}
	slog.Info(e.Text, "mac", mac)
	s.mu.Lock()
	defer s.mu.Unlock()
	s.events = append(s.events[max(0, len(s.events)-maxEvents+1):], e)
}

func newServer(file string) (*Server, error) {
	s := &Server{file: file, store: newStore(), rabbits: map[string]*Rabbit{}, sessions: map[string]*session{},
		streams: map[string]*context.CancelFunc{}, records: map[string][]byte{}, lastTag: map[string]seenTag{}, playing: map[string]*playlist{}, mails: map[string]int{}, booted: map[string]string{},
		done: map[string]*Done{}, skies: map[string]*Sky{}, guesses: map[string]guesses{}, pages: map[chan string]struct{}{}}
	for _, dir := range []string{s.dir(libraryDir), s.dir(messagesDir)} {
		if err := os.MkdirAll(dir, 0o700); err != nil {
			return nil, err
		}
	}
	if err := s.signProgram(); err != nil {
		return nil, err
	}
	raw, err := os.ReadFile(file)
	if errors.Is(err, fs.ErrNotExist) {
		return s, nil
	}
	if err != nil {
		return nil, err
	}
	if err := json.Unmarshal(raw, &s.rabbits); err != nil {
		return nil, fmt.Errorf("%s: %w", file, err)
	}
	return s, nil
}

// save is called with mu held. A new file replaces the old one whole, so that a
// power cut never leaves half of it.
func (s *Server) save() error {
	defer s.changed()
	raw, err := json.MarshalIndent(s.rabbits, "", "  ")
	if err != nil {
		return err
	}
	tmp := s.file + ".tmp"
	if err = os.WriteFile(tmp, raw, 0o600); err == nil {
		err = os.Rename(tmp, s.file)
	}
	if err != nil {
		slog.Error("saving the settings", "err", err)
	}
	return err
}

func (s *Server) dir(name string) string { return filepath.Join(filepath.Dir(s.file), name) }

// rabbit returns a copy of the settings, safe to read without the lock.
func (s *Server) rabbit(mac string) (c Rabbit, ok bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	r := s.rabbits[mac]
	if r == nil {
		return c, false
	}
	raw, err := json.Marshal(r)
	if err == nil {
		err = json.Unmarshal(raw, &c)
	}
	return c, err == nil
}

// change edits a rabbit's settings and keeps them.
func (s *Server) change(mac string, edit func(*Rabbit)) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	r := s.rabbits[mac]
	if r == nil {
		return errOffline
	}
	edit(r)
	return s.save()
}

func put[K comparable, V any](m *map[K]V, k K, v V) {
	if *m == nil {
		*m = map[K]V{}
	}
	(*m)[k] = v
}

func (s *Server) session(mac string) *session {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.sessions[mac]
}

func (s *Server) register(x *session) {
	s.mu.Lock()
	old := s.sessions[x.mac]
	s.sessions[x.mac] = x
	if s.rabbits[x.mac] == nil {
		s.rabbits[x.mac] = defaultRabbit(x.mac)
		s.save()
	}
	updated := false
	if v, started := s.booted[x.mac]; started {
		delete(s.booted, x.mac)
		if r := s.rabbits[x.mac]; r.Firmware != v {
			r.Firmware, updated = v, v != ""
			s.save()
		}
	}
	firmware := s.rabbits[x.mac].Firmware
	s.mu.Unlock()
	if updated {
		s.note(x.mac, "firmware", "Démarré avec le firmware %s", firmware)
	}
	if old != x {
		s.note(x.mac, "on", "Connecté")
		if old != nil {
			old.conn.Close()
		}
	}
}

func (s *Server) unregister(x *session) {
	s.mu.Lock()
	gone := x.mac != "" && s.sessions[x.mac] == x
	if gone {
		delete(s.sessions, x.mac)
	}
	s.mu.Unlock()
	if gone {
		s.note(x.mac, "off", "Déconnecté")
	}
}

func (s *Server) initBlocks(mac string) []block {
	r, _ := s.rabbit(mac)
	values := map[int]int{}
	maps.Copy(values, r.Ambient)
	values[svcMessages] = min(r.unread(), 2)
	return []block{ambientBlock(values), sleepBlock(r.Asleep)}
}

var errOffline = errors.New("ce lapin n'est pas connecté")

func (s *Server) push(mac, resource string, ttl time.Duration, blocks ...block) error {
	x := s.session(mac)
	if x == nil {
		return errOffline
	}
	return x.push(resource, ttl, blocks...)
}

// play runs a program once the rabbit is awake and free.
func (s *Server) play(mac string, lines ...string) error {
	if r, _ := s.rabbit(mac); r.Palette > 0 {
		lines = append([]string{fmt.Sprintf("PL %d", r.Palette-1)}, lines...)
	}
	return s.push(mac, "idle", time.Hour, programBlock(lines...))
}

// setAmbient changes what the belly, base or nose shows; a negative value
// clears that service.
func (s *Server) setAmbient(mac string, svc, value int) error {
	limit, ok := ambientMax[svc]
	if !ok || value > limit {
		return fmt.Errorf("service %d : valeur %d hors limites", svc, value)
	}
	s.mu.Lock()
	r := s.rabbits[mac]
	if r == nil {
		s.mu.Unlock()
		return errOffline
	}
	old, had := r.Ambient[svc]
	if had && old == value || !had && value < 0 {
		s.mu.Unlock()
		return nil
	}
	if value < 0 {
		delete(r.Ambient, svc)
	} else {
		put(&r.Ambient, svc, value)
	}
	s.save()
	s.mu.Unlock()
	if svc >= svcMessages && value < 0 {
		value = 0
		if svc == svcBase {
			value = 5 // Violet's violet
		}
	}
	err := s.push(mac, "urgent", time.Hour, ambientBlock(map[int]int{svc: value}))
	if errors.Is(err, errOffline) {
		return nil // it gets it when it connects
	}
	return err
}

func (s *Server) setAsleep(mac string, asleep bool) error {
	s.mu.Lock()
	if r := s.rabbits[mac]; r != nil && r.Asleep != asleep {
		r.Asleep = asleep
		s.save()
	}
	s.mu.Unlock()
	s.stopStream(mac)
	err := s.push(mac, "urgent", time.Hour, sleepBlock(asleep))
	if errors.Is(err, errOffline) {
		return nil
	}
	return err
}

func (s *Server) moveEars(mac string, left, right int) error {
	left, right = min(max(left, 0), earMax), min(max(right, 0), earMax)
	s.earsAt(mac, left, right)
	return s.push(mac, "urgent", time.Hour, ambientBlock(map[int]int{svcEarLeft: left, svcEarRight: right}))
}

// earsAt remembers them, for the page and for when the rabbit comes back.
func (s *Server) earsAt(mac string, left, right int) {
	s.change(mac, func(r *Rabbit) {
		put(&r.Ambient, svcEarLeft, left)
		put(&r.Ambient, svcEarRight, right)
	})
}

func (s *Server) stopStream(mac string) {
	s.tell("show", Show{MAC: mac, Kind: "stop"})
	s.mu.Lock()
	delete(s.playing, mac)
	s.mu.Unlock()
	s.cutStream(mac)
}

// cutStream ends the sound but not the playlist it is part of.
func (s *Server) cutStream(mac string) {
	s.mu.Lock()
	stop := s.streams[mac]
	s.mu.Unlock()
	if stop != nil {
		(*stop)()
	}
}

func (s *Server) say(mac, text string) error {
	if s.session(mac) == nil {
		return errOffline
	}
	r, _ := s.rabbit(mac)
	wav, err := s.speak(text, r)
	if err != nil {
		return err
	}
	var lines []string
	if r.Signature != "" {
		lines = []string{"MU broadcast/sounds/" + r.Signature + ".mid", "MW"}
	}
	err = s.play(mac, append(lines, "ST broadcast/res/"+s.store.add(wav, "audio/x-wav"))...)
	if err == nil {
		s.tell("show", Show{MAC: mac, Kind: "say", Text: text, MS: wavLength(wav)})
	}
	return err
}

func (s *Server) dance(mac string, body []byte) error {
	err := s.play(mac, "CH broadcast/res/"+s.store.add(body, "application/octet-stream"))
	if err == nil {
		s.tell("show", Show{MAC: mac, Kind: "chor", Chor: body})
	}
	return err
}

// do runs an action. mac must be a rabbit already known.
func (s *Server) do(mac string, a Action) error {
	r, ok := s.rabbit(mac)
	if !ok {
		return errOffline
	}
	if a.Type == "" || a.Type == "none" {
		return nil
	}
	slog.Info("action", "mac", mac, "type", a.Type)
	s.change(mac, func(r *Rabbit) {
		put(&r.Stats, a.Type, r.Stats[a.Type]+1)
		s.done[mac] = &Done{time.Now(), a}
	})
	limit := time.Duration(a.Minutes) * time.Minute
	switch a.Type {
	case "say":
		return s.say(mac, a.Value)
	case "play":
		return s.playURL(mac, a.Value, limit)
	case "podcast":
		audio, err := latestEpisode(a.Value)
		if err != nil {
			return err
		}
		return s.playURL(mac, audio, limit)
	case "sound":
		file, err := s.libraryFile(a.Value)
		if err != nil {
			return err
		}
		return s.play(mac, "ST broadcast/stream/"+s.store.put(resource{file: file, ctype: soundType(file), mac: mac, limit: limit}))
	case "player":
		tracks, err := s.tracks(a.Value)
		if err != nil {
			return err
		}
		return s.startPlaylist(mac, &playlist{tracks: tracks, key: a.Value, at: r.Bookmarks[a.Value], limit: limit})
	case "messages":
		return s.readMessages(mac, r)
	case "chor":
		body, err := s.choreography(a.Value)
		if err != nil {
			return err
		}
		return s.dance(mac, body)
	case "jingle":
		if a.Value == "" {
			a.Value = pick(jingles())
		}
		if !slices.Contains(jingles(), a.Value) {
			return errors.New("jingle inconnu")
		}
		err := s.play(mac, "MU broadcast/sounds/"+a.Value+".mid", "MW")
		if err == nil {
			s.tell("show", Show{MAC: mac, Kind: "jingle", Text: a.Value})
		}
		return err
	case "dance":
		return s.dance(mac, randomDance())
	case "sleep", "wake":
		return s.setAsleep(mac, a.Type == "sleep")
	case "toggle":
		return s.setAsleep(mac, !r.Asleep)
	case "stop":
		s.stopStream(mac)
		return nil
	case "repeat":
		wav := s.recording(mac)
		if wav == nil {
			return errors.New("aucun enregistrement")
		}
		return s.play(mac, "MU broadcast/res/"+s.store.add(wav, "audio/x-wav"), "MW")
	case "partner":
		return s.sendRecording(mac, r)
	case "voice":
		return s.obey(mac, r)
	case "webhook":
		return callWebhook(a.Value, mac, nil)
	}
	text, err := s.sentence(mac, r, a)
	if err != nil || text == "" {
		return err
	}
	return s.say(mac, text)
}

func (s *Server) recording(mac string) []byte {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.records[mac]
}

// try is do for events nobody waits an answer to.
func (s *Server) try(mac string, a Action) {
	if err := s.do(mac, a); err != nil {
		s.note(mac, "error", "Échec de l'action « %s » : %v", a.Type, err)
	}
}

func (s *Server) onClick(mac string, double bool) {
	r, ok := s.rabbit(mac)
	if !ok {
		return
	}
	s.note(mac, "click", "%s sur la tête", map[bool]string{false: "Clic", true: "Double clic"}[double])
	s.tell("show", Show{MAC: mac, Kind: "click"})
	s.mu.Lock()
	playing := s.streams[mac] != nil
	s.mu.Unlock()
	if playing { // the head stops a radio; it is not a new request
		s.stopStream(mac)
		return
	}
	if r.Asleep {
		if double {
			go s.try(mac, Action{Type: "wake"})
		}
		return
	}
	if double {
		go s.try(mac, r.DoubleClick)
	} else if r.unread() > 0 { // its nose blinks for them
		go s.try(mac, Action{Type: "messages"})
	} else {
		go s.try(mac, r.Click)
	}
}

// onEars: two "married" rabbits keep their ears alike.
func (s *Server) onEars(mac string, left, right int) {
	r, _ := s.rabbit(mac)
	s.note(mac, "ears", "Oreilles bougées à la main : %d et %d", left, right)
	s.earsAt(mac, left, right)
	if r.Partner != "" && r.Partner != mac {
		s.moveEars(r.Partner, left, right)
	}
}

func (s *Server) onTag(mac, tag string) {
	s.mu.Lock()
	r := s.rabbits[mac]
	if r == nil {
		s.mu.Unlock()
		return
	}
	last := s.lastTag[mac]
	s.lastTag[mac] = seenTag{tag, time.Now()}
	known := r.Tags[tag]
	s.mu.Unlock()
	if last.id == tag && time.Since(last.at) < 3*time.Second {
		return // left on the nose, a tag is reported every second
	}
	s.note(mac, "tag", "Puce lue : %s", cmp.Or(known.Name, tag))
	s.tell("show", Show{MAC: mac, Kind: "tag", Text: tag})
	go s.try(mac, known.Action)
}

func (s *Server) onRecording(mac string, wav []byte) {
	r, ok := s.rabbit(mac)
	if !ok {
		return
	}
	s.mu.Lock()
	s.records[mac] = wav
	s.mu.Unlock()
	s.note(mac, "voice", "Voix enregistrée")
	if r.Record.Type != "webhook" {
		go s.try(mac, r.Record)
		return
	}
	go func() { // the only webhook that carries sound
		pcm, err := decodeRecording(wav)
		if err == nil {
			err = callWebhook(r.Record.Value, mac, pcm)
		}
		if err != nil {
			slog.Warn("recording webhook", "mac", mac, "err", err)
		}
	}()
}

var reIcon = regexp.MustCompile(`^[a-z0-9-]{0,30}$`)

var reTime = regexp.MustCompile(`^([01]\d|2[0-3]):[0-5]\d$`)

// check tidies settings that came from outside, or says what is wrong.
func (n *Rabbit) check() error {
	n.Name = strings.TrimSpace(n.Name)
	if n.Name == "" || len(n.Name) > 60 {
		return errors.New("nom vide ou trop long")
	}
	if !reVoice.MatchString(n.Voice) {
		return errors.New("voix invalide")
	}
	n.Speed, n.Pitch = min(max(n.Speed, 80), 300), min(max(n.Pitch, 0), 99)
	if n.Partner != "" && !reMAC.MatchString(n.Partner) {
		return errors.New("partenaire invalide")
	}
	if n.Palette < 0 || n.Palette > 7 || n.Signature != "" && !slices.Contains(jingles(), n.Signature) {
		return errors.New("palette ou jingle inconnu")
	}
	for _, e := range n.Schedule {
		if !reTime.MatchString(e.Time) || e.Until != "" && (!reTime.MatchString(e.Until) || e.Until < e.Time) {
			return fmt.Errorf("heure invalide : %q %q", e.Time, e.Until)
		}
		if e.Every < 0 || e.Every > 1440 {
			return errors.New("répétition invalide")
		}
	}
	if len(n.Shortcuts) > 40 {
		return errors.New("pas plus de 40 raccourcis")
	}
	for _, c := range n.Shortcuts {
		if c.Name == "" || len(c.Name) > 60 || !reIcon.MatchString(c.Icon) {
			return fmt.Errorf("raccourci invalide : %q", c.Name)
		}
	}
	n.Sayings = slices.DeleteFunc(n.Sayings, func(t string) bool { return strings.TrimSpace(t) == "" })
	if n.Tags == nil {
		n.Tags = map[string]Tag{}
	}
	return nil
}

// update replaces a rabbit's settings with what the page sent. State the page
// does not own (belly, sleep, stored password) is kept.
func (s *Server) update(mac string, n Rabbit) error {
	if err := n.check(); err != nil {
		return err
	}
	s.mu.Lock()
	r := s.rabbits[mac]
	if r == nil {
		s.mu.Unlock()
		return errOffline
	}
	n.State = r.State
	if n.Mail.Password == "" && n.Mail.Host == r.Mail.Host && n.Mail.User == r.Mail.User {
		n.Mail.Password = r.Mail.Password
	}
	*r = n
	err := s.save()
	s.mu.Unlock()
	if err == nil {
		go s.refresh(mac)
	}
	return err
}
