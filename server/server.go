package main

import (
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
	Type  string `json:"type"`
	Value string `json:"value,omitempty"`
}

type Schedule struct {
	Time   string `json:"time"` // "07:30"
	Days   []int  `json:"days"` // 0 is Sunday; empty is every day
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
	Mail        Mailbox        `json:"mail"`
	Partner     string         `json:"partner"`
	Click       Action         `json:"click"`
	DoubleClick Action         `json:"doubleClick"`
	Record      Action         `json:"record"`
	Tags        map[string]Tag `json:"tags"`
	Schedule    []Schedule     `json:"schedule"`

	Ambient map[int]int `json:"ambient"` // what its belly and nose show
	Asleep  bool        `json:"asleep"`
}

func defaultRabbit(mac string) *Rabbit {
	return &Rabbit{
		Name: "Lapin " + mac[8:], Voice: "fr", Speed: 150, Pitch: 60,
		Click: Action{Type: "time"}, DoubleClick: Action{Type: "weather"}, Record: Action{Type: "repeat"},
		Tags: map[string]Tag{}, Ambient: map[int]int{svcTaichi: 40},
	}
}

type seenTag struct {
	id string
	at time.Time
}

type Server struct {
	password, address string
	file              string
	store             *store

	mu       sync.Mutex
	rabbits  map[string]*Rabbit
	sessions map[string]*session
	streams  map[string]*context.CancelFunc // stops the stream a rabbit is playing
	records  map[string][]byte              // last recording, as the rabbit sent it
	lastTag  map[string]seenTag
}

func newServer(file string) (*Server, error) {
	s := &Server{file: file, store: newStore(), rabbits: map[string]*Rabbit{}, sessions: map[string]*session{},
		streams: map[string]*context.CancelFunc{}, records: map[string][]byte{}, lastTag: map[string]seenTag{}}
	if err := os.MkdirAll(filepath.Dir(file), 0o700); err != nil {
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

// rabbit returns a copy of the settings, safe to read without the lock.
func (s *Server) rabbit(mac string) (Rabbit, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	r := s.rabbits[mac]
	if r == nil {
		return Rabbit{}, false
	}
	c := *r
	c.Tags, c.Ambient, c.Schedule = maps.Clone(r.Tags), maps.Clone(r.Ambient), slices.Clone(r.Schedule)
	return c, true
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
	s.mu.Unlock()
	if old != x {
		slog.Info("rabbit connected", "mac", x.mac)
		if old != nil {
			old.conn.Close()
		}
	}
}

func (s *Server) unregister(x *session) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if x.mac != "" && s.sessions[x.mac] == x {
		delete(s.sessions, x.mac)
		slog.Info("rabbit gone", "mac", x.mac)
	}
}

func (s *Server) initBlocks(mac string) []block {
	r, _ := s.rabbit(mac)
	values := map[int]int{svcMessages: 0}
	maps.Copy(values, r.Ambient)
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
	if r.Ambient == nil {
		r.Ambient = map[int]int{}
	}
	if value < 0 {
		delete(r.Ambient, svc)
	} else {
		r.Ambient[svc] = value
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
	return s.push(mac, "urgent", time.Hour, ambientBlock(map[int]int{
		svcEarLeft: min(max(left, 0), earMax), svcEarRight: min(max(right, 0), earMax)}))
}

func (s *Server) stopStream(mac string) {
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
	wav, err := speak(text, r)
	if err != nil {
		return err
	}
	return s.play(mac, "ST broadcast/res/"+s.store.add(wav, "audio/x-wav"))
}

// do runs an action. mac must be a rabbit already known.
func (s *Server) do(mac string, a Action) error {
	r, ok := s.rabbit(mac)
	if !ok {
		return errOffline
	}
	slog.Info("action", "mac", mac, "type", a.Type)
	switch a.Type {
	case "", "none":
		return nil
	case "say":
		return s.say(mac, a.Value)
	case "play":
		return s.playURL(mac, a.Value)
	case "podcast":
		audio, err := latestEpisode(a.Value)
		if err != nil {
			return err
		}
		return s.playURL(mac, audio)
	case "news":
		text, err := headlines(a.Value)
		if err != nil {
			return err
		}
		return s.say(mac, text)
	case "jingle":
		if !slices.Contains(jingles(), a.Value) {
			return errors.New("jingle inconnu")
		}
		return s.play(mac, "MU broadcast/sounds/"+a.Value+".mid", "MW")
	case "dance":
		return s.play(mac, "CH broadcast/res/"+s.store.add(randomDance(), "application/octet-stream"))
	case "time":
		return s.say(mac, timeSentence(time.Now()))
	case "weather":
		text, err := weatherSentence(r.City)
		if err != nil {
			return err
		}
		return s.say(mac, text)
	case "sleep", "wake":
		return s.setAsleep(mac, a.Type == "sleep")
	case "toggle":
		return s.setAsleep(mac, !r.Asleep)
	case "stop":
		s.stopStream(mac)
		return nil
	case "repeat":
		return s.playRecording(mac, mac)
	case "partner":
		return s.playRecording(mac, r.Partner)
	case "webhook":
		return callWebhook(a.Value, mac, nil)
	}
	return fmt.Errorf("action inconnue : %q", a.Type)
}

func (s *Server) recording(mac string) []byte {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.records[mac]
}

func (s *Server) playRecording(from, to string) error {
	wav := s.recording(from)
	if wav == nil {
		return errors.New("aucun enregistrement")
	}
	return s.play(to, "MU broadcast/res/"+s.store.add(wav, "audio/x-wav"), "MW")
}

// try is do for events nobody waits an answer to.
func (s *Server) try(mac string, a Action) {
	if err := s.do(mac, a); err != nil {
		slog.Warn("action failed", "mac", mac, "type", a.Type, "err", err)
	}
}

func (s *Server) onClick(mac string, double bool) {
	r, ok := s.rabbit(mac)
	if !ok {
		return
	}
	slog.Info("click", "mac", mac, "double", double)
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
	} else {
		go s.try(mac, r.Click)
	}
}

// onEars: two "married" rabbits keep their ears alike.
func (s *Server) onEars(mac string, left, right int) {
	r, _ := s.rabbit(mac)
	slog.Info("ears moved", "mac", mac, "left", left, "right", right)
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
	slog.Info("tag", "mac", mac, "tag", tag, "name", known.Name)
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
	slog.Info("recording", "mac", mac, "bytes", len(wav))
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

var reTime = regexp.MustCompile(`^([01]\d|2[0-3]):[0-5]\d$`)

// update replaces a rabbit's settings with what the page sent. State the page
// does not own (belly, sleep, stored password) is kept.
func (s *Server) update(mac string, n Rabbit) error {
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
	for _, e := range n.Schedule {
		if !reTime.MatchString(e.Time) {
			return fmt.Errorf("heure invalide : %q", e.Time)
		}
	}
	if n.Tags == nil {
		n.Tags = map[string]Tag{}
	}
	s.mu.Lock()
	r := s.rabbits[mac]
	if r == nil {
		s.mu.Unlock()
		return errOffline
	}
	n.Ambient, n.Asleep = r.Ambient, r.Asleep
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
