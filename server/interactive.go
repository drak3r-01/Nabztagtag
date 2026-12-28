package main

import (
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"time"
)

// Violet's interactive mode: the rabbit asks itmode.jsp what to do at each
// step, and tells of its head, its ears and the end of each sound.

type track struct {
	url, file string
	message   string // the inbox message it reads
	text      string // spoken
}

// playlist is what one rabbit plays: a book, an album, or its messages.
type playlist struct {
	tracks []track
	key    string // where its bookmark is kept; empty for messages
	at     mark
	limit  time.Duration
}

// An ear pulled back within the first seconds goes to the track before.
const fewSeconds = 80 << 10

func (s *Server) startPlaylist(mac string, p *playlist) error {
	if p.at.Track >= len(p.tracks) {
		p.at = mark{}
	}
	s.stopStream(mac)
	if err := s.play(mac, "IS player"); err != nil {
		return err
	}
	s.mu.Lock()
	s.playing[mac] = p
	s.mu.Unlock()
	if p.limit > 0 {
		time.AfterFunc(p.limit, func() {
			s.mu.Lock()
			still := s.playing[mac] == p
			s.mu.Unlock()
			if still {
				s.stopStream(mac)
			}
		})
	}
	return nil
}

func (s *Server) handleInteractive(w http.ResponseWriter, r *http.Request) {
	q, m := r.URL.Query(), mac(r.URL.Query().Get("sn"))
	if m == "" || s.session(m) == nil {
		http.Error(w, "itmode", http.StatusForbidden)
		return
	}
	pos, _ := strconv.Atoi(q.Get("pos"))
	lines := s.step(m, q.Get("st"), max(pos, 0), q.Get("btn"), q.Get("el") == "1", q.Get("er") == "1")
	serve(w, "application/octet-stream", frame(programBlock(lines...)))
}

// step moves the playlist and gives the program that goes on with it.
func (s *Server) step(mac, event string, pos int, button string, next, previous bool) []string {
	s.mu.Lock()
	p := s.playing[mac]
	if p == nil {
		s.mu.Unlock()
		return []string{"IE"}
	}
	left, ended := p.at.Track, false
	switch {
	case event == "start":
		left = -1
	case event == "done", event == "ear" && next, event == "btn" && p.key == "" && button == "1":
		p.at = mark{Track: p.at.Track + 1}
	case event == "ear" && previous:
		if p.at.At+pos < fewSeconds && p.at.Track > 0 {
			p.at.Track--
		}
		p.at.At = 0
	default: // the head, or anything unknown, ends it and leaves a bookmark
		p.at.At += pos
		ended = true
	}
	finished := p.at.Track >= len(p.tracks)
	if ended || finished {
		delete(s.playing, mac)
	}
	at := p.at
	s.mu.Unlock()

	if left >= 0 && p.tracks[left].message != "" {
		s.markRead(mac, p.tracks[left].message)
	}
	if p.key != "" {
		s.change(mac, func(r *Rabbit) {
			delete(r.Bookmarks, p.key)
			if !finished {
				put(&r.Bookmarks, p.key, at)
			}
		})
	}
	if ended || finished {
		return []string{"IE"}
	}
	t := p.tracks[at.Track]
	item := resource{url: t.url, file: t.file, mac: mac, at: at.At}
	if t.file != "" {
		item.ctype = soundType(t.file)
		if item.ctype == "audio/x-wav" {
			item.at = 0 // its header is needed
		}
	}
	if t.text != "" {
		r, _ := s.rabbit(mac)
		wav, err := s.speak(t.text, r)
		if err != nil {
			slog.Warn("reading a message", "mac", mac, "err", err)
			return []string{"IE"}
		}
		item.data, item.ctype = wav, "audio/x-wav"
	}
	var lines []string
	if event == "start" {
		lines = []string{"IC record.enabled=false", "IC int.mask=8"} // no tag while it plays
	}
	return append(lines, "ST broadcast/stream/"+s.store.put(item))
}

// --- messages left for the rabbit's people ---

const maxInbox = 50

// leave keeps a message until someone clicks the head; the nose blinks.
func (s *Server) leave(mac, from, text string, audio []byte) error {
	m := Message{ID: randomHex(8), From: from, At: time.Now(), Text: text}
	if audio != nil {
		m.Audio = m.ID + ".mp3"
		if string(audio[:min(4, len(audio))]) == "RIFF" {
			m.Audio = m.ID + ".wav"
		}
		if err := os.WriteFile(filepath.Join(s.dir(messagesDir), m.Audio), audio, 0o600); err != nil {
			return err
		}
	}
	var dropped []Message
	err := s.change(mac, func(r *Rabbit) {
		r.Inbox = append(r.Inbox, m)
		if extra := len(r.Inbox) - maxInbox; extra > 0 {
			dropped = slices.Clone(r.Inbox[:extra])
			r.Inbox = r.Inbox[extra:]
		}
	})
	for _, d := range dropped {
		s.dropAudio(d)
	}
	if err != nil {
		s.dropAudio(m)
		return err
	}
	s.note(mac, "message", "Message reçu de %s", from)
	s.showNose(mac)
	if r, _ := s.rabbit(mac); !r.Asleep && s.session(mac) != nil {
		return s.play(mac, "MU broadcast/sounds/"+pick(jingles())+".mid", "MW")
	}
	return nil
}

func (s *Server) dropAudio(m Message) {
	if m.Audio != "" {
		os.Remove(filepath.Join(s.dir(messagesDir), m.Audio))
	}
}

func (s *Server) forget(mac, id string) error {
	err := s.change(mac, func(r *Rabbit) {
		r.Inbox = slices.DeleteFunc(r.Inbox, func(m Message) bool {
			if m.ID == id {
				s.dropAudio(m)
			}
			return m.ID == id
		})
	})
	s.showNose(mac)
	return err
}

func (s *Server) markRead(mac, id string) {
	s.change(mac, func(r *Rabbit) {
		for i := range r.Inbox {
			if r.Inbox[i].ID == id {
				r.Inbox[i].Read = true
			}
		}
	})
	s.showNose(mac)
}

func (s *Server) showNose(mac string) {
	if r, ok := s.rabbit(mac); ok {
		s.push(mac, "urgent", time.Hour, ambientBlock(map[int]int{svcMessages: min(r.unread(), 2)}))
	}
}

// readMessages plays the unread ones, else all of them again.
func (s *Server) readMessages(mac string, r Rabbit) error {
	p := &playlist{}
	for _, m := range r.Inbox {
		if m.Read && r.unread() > 0 {
			continue
		}
		t := track{message: m.ID, text: fmt.Sprintf("Message de %s. %s", m.From, m.Text)}
		if m.Audio != "" {
			t = track{message: m.ID, file: filepath.Join(s.dir(messagesDir), m.Audio)}
		}
		p.tracks = append(p.tracks, t)
	}
	if len(p.tracks) == 0 {
		return s.say(mac, "Aucun message.")
	}
	return s.startPlaylist(mac, p)
}

// sendRecording gives the married rabbit what was just said to this one.
func (s *Server) sendRecording(mac string, r Rabbit) error {
	wav := s.recording(mac)
	if wav == nil {
		return errors.New("aucun enregistrement")
	}
	to, ok := s.rabbit(r.Partner)
	if !ok {
		return errors.New("ce lapin n'est pas marié")
	}
	if to.Asleep || s.session(r.Partner) == nil {
		return s.leave(r.Partner, r.Name, "", wav)
	}
	return s.play(r.Partner, "MU broadcast/res/"+s.store.add(wav, "audio/x-wav"), "MW")
}
