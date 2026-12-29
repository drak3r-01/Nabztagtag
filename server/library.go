package main

import (
	"errors"
	"fmt"
	"io"
	"math"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"unicode/utf8"
)

const (
	libraryDir  = "library"
	messagesDir = "messages"
	maxSound    = 200 << 20 // an audio book
)

// no "|" nor "*", which make playlists, and no "/"
var reFile = regexp.MustCompile(`^[\p{L}\p{N}][\p{L}\p{M}\p{N} _.,'()&+-]*\.(mp3|wav|chor)$`)

func soundType(name string) string {
	if strings.HasSuffix(name, ".wav") {
		return "audio/x-wav"
	}
	return "audio/mpeg"
}

func (s *Server) library() []string {
	entries, _ := os.ReadDir(s.dir(libraryDir))
	names := []string{}
	for _, e := range entries {
		if reFile.MatchString(e.Name()) {
			names = append(names, e.Name())
		}
	}
	return names
}

func (s *Server) sizes() map[string]int64 {
	out := map[string]int64{}
	for _, name := range s.library() {
		if info, err := os.Stat(filepath.Join(s.dir(libraryDir), name)); err == nil {
			out[name] = info.Size()
		}
	}
	return out
}

func (s *Server) libraryFile(name string) (string, error) {
	if !reFile.MatchString(name) || len(name) > 150 || !utf8.ValidString(name) {
		return "", fmt.Errorf("nom de fichier non accepté : %q (lettres, chiffres, espaces, .mp3 ou .wav)", name)
	}
	return filepath.Join(s.dir(libraryDir), name), nil
}

// keep writes a file whole or not at all.
func keep(path string, in io.Reader) error {
	f, err := os.CreateTemp(filepath.Dir(path), ".tmp-*")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name())
	n, err := io.Copy(f, in)
	if cerr := f.Close(); err == nil {
		err = cerr
	}
	if err == nil && n == 0 {
		err = errors.New("fichier vide")
	}
	if err != nil {
		return err
	}
	return os.Rename(f.Name(), path)
}

// tracks lists what a player action names: a podcast's address, or sounds of
// the library, "a.mp3|b.mp3", where "Conte*" stands for all that start so.
func (s *Server) tracks(value string) ([]track, error) {
	var out []track
	if strings.HasPrefix(value, "http") {
		list, err := episodes(value)
		for _, u := range list {
			out = append(out, track{url: u})
		}
		return out, err
	}
	all := s.library()
	for name := range strings.SplitSeq(value, "|") {
		name = strings.TrimSpace(name)
		prefix, many := strings.CutSuffix(name, "*")
		for _, f := range all {
			if !strings.HasSuffix(f, ".chor") && (f == name || many && strings.HasPrefix(f, prefix)) {
				out = append(out, track{file: filepath.Join(s.dir(libraryDir), f)})
			}
		}
	}
	if len(out) == 0 {
		return nil, fmt.Errorf("aucun son ne correspond à %q", value)
	}
	return out, nil
}

// choreography compiles one kept in the library, or written in place.
func (s *Server) choreography(value string) ([]byte, error) {
	if strings.HasSuffix(value, ".chor") {
		path, err := s.libraryFile(value)
		if err != nil {
			return nil, err
		}
		raw, err := os.ReadFile(path)
		if err != nil {
			return nil, errors.New("chorégraphie introuvable")
		}
		value = string(raw)
	}
	return parseChor(value)
}

const earHoles = 20

// parseChor reads the text form of Violet's API: ticks per second, then
// "tick,led,which,r,g,b", "tick,motor,ear,degrees,0,direction" or
// "tick,palette,led,colour".
func parseChor(text string) ([]byte, error) {
	words := strings.Split(strings.TrimSpace(text), ",")
	bad := func(i int) error { return fmt.Errorf("chorégraphie invalide vers l'élément %d", i+1) }
	number := func(i, limit int) (int, error) {
		if i >= len(words) {
			return 0, bad(i)
		}
		n, err := strconv.Atoi(strings.TrimSpace(words[i]))
		if err != nil || n < 0 || n > limit {
			return 0, bad(i)
		}
		return n, nil
	}
	fps, err := number(0, 100)
	if err != nil || fps == 0 {
		return nil, bad(0)
	}
	if len(words) > 5000 {
		return nil, errors.New("chorégraphie trop longue")
	}
	type step struct {
		tick int
		cmd  []byte
	}
	var steps []step
	limits := map[string][]int{"led": {4, 255, 255, 255}, "motor": {1, 360, 1 << 20, 1}, "palette": {4, 7}}
	for i := 1; i < len(words); {
		tick, err := number(i, 1<<20)
		if err != nil {
			return nil, err
		}
		if i+1 >= len(words) {
			return nil, bad(i)
		}
		kind := strings.TrimSpace(words[i+1])
		max, ok := limits[kind]
		if !ok {
			return nil, bad(i + 1)
		}
		i += 2
		v := make([]int, len(max))
		for k := range max {
			if v[k], err = number(i+k, max[k]); err != nil {
				return nil, err
			}
		}
		i += len(max)
		switch kind {
		case "led":
			steps = append(steps, step{tick, []byte{7, byte(v[0]), byte(v[1]), byte(v[2]), byte(v[3]), 0, 0}})
		case "motor":
			steps = append(steps, step{tick, []byte{8, byte(v[0]), byte(v[1] * earHoles / 360 % earHoles), byte(v[3])}})
		case "palette":
			steps = append(steps, step{tick, []byte{0x0E, byte(v[0]), 0xF0 + byte(v[1])}})
		}
	}
	slices.SortStableFunc(steps, func(a, b step) int { return a.tick - b.tick })
	c := newChor(int(math.Round(100/float64(fps))) * 10)
	for _, st := range steps {
		if st.tick-c.last > 255 {
			return nil, errors.New("pas plus de 255 temps entre deux mouvements")
		}
		c.at(st.tick, st.cmd...)
	}
	return c.bytes(), nil
}
