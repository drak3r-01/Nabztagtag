package main

import (
	"embed"
	"encoding/binary"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Violet's own jingles, MIDI files the rabbit's sound chip plays by itself.
//
//go:embed sounds/*.mid
var sounds embed.FS

func jingles() []string {
	files, _ := sounds.ReadDir("sounds")
	names := make([]string, len(files))
	for i, f := range files {
		names[i] = strings.TrimSuffix(f.Name(), ".mid")
	}
	return names
}

var reVoice = regexp.MustCompile(`^[a-zA-Z0-9+_-]{1,40}$`)

// speak turns text into a WAV the rabbit plays as is (22 kHz, 16-bit, mono).
func speak(text string, r Rabbit) ([]byte, error) {
	text = strings.TrimSpace(text)
	if text == "" {
		return nil, errors.New("rien à dire")
	}
	if len(text) > 4000 {
		return nil, errors.New("texte trop long")
	}
	// to a file: on stdout espeak-ng cannot write the length in the header
	f, err := os.CreateTemp("", "say-*.wav")
	if err != nil {
		return nil, err
	}
	f.Close()
	defer os.Remove(f.Name())
	cmd := exec.Command("espeak-ng", "-b", "1", "--stdin", "-w", f.Name(), "-v", r.Voice,
		"-s", strconv.Itoa(r.Speed), "-p", strconv.Itoa(r.Pitch))
	cmd.Stdin = strings.NewReader(text)
	if out, err := cmd.CombinedOutput(); err != nil {
		return nil, fmt.Errorf("espeak-ng: %w %s", err, out)
	}
	return os.ReadFile(f.Name())
}

// store keeps the sounds and dances a rabbit is about to fetch.
type store struct {
	mu    sync.Mutex
	items map[string]resource
}

type resource struct {
	data  []byte
	ctype string
	until time.Time
}

func newStore() *store { return &store{items: map[string]resource{}} }

func (st *store) add(data []byte, ctype string) string {
	id := randomHex(8)
	st.mu.Lock()
	defer st.mu.Unlock()
	for k, r := range st.items {
		if time.Now().After(r.until) {
			delete(st.items, k)
		}
	}
	// as long as the rabbit may keep the program that names it in its queue
	st.items[id] = resource{data, ctype, time.Now().Add(time.Hour + 5*time.Minute)}
	return id
}

func (st *store) get(id string) (resource, bool) {
	st.mu.Lock()
	defer st.mu.Unlock()
	r, ok := st.items[id]
	return r, ok
}

var (
	adpcmStep = [89]int{7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55,
		60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449,
		494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749,
		3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899,
		15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767}
	adpcmIndex = [8]int{-1, -1, -1, -1, 2, 4, 6, 8}
)

const (
	recordHeader = 60 // the fixed RIFF header the bytecode writes (mkriff)
	recordBlock  = 256
	recordRate   = 8000
)

// decodeRecording turns the rabbit's recording (IMA ADPCM, which browsers and
// speech recognition do not read) into plain PCM.
func decodeRecording(wav []byte) ([]byte, error) {
	if len(wav) < recordHeader || string(wav[:4]) != "RIFF" || string(wav[8:12]) != "WAVE" {
		return nil, errors.New("not a rabbit's recording")
	}
	var pcm []byte
	for data := wav[recordHeader:]; len(data) >= 4; {
		b := data[:min(recordBlock, len(data))]
		data = data[len(b):]
		value, index := int(int16(binary.LittleEndian.Uint16(b))), min(int(b[2]), 88)
		pcm = binary.LittleEndian.AppendUint16(pcm, uint16(int16(value)))
		for _, two := range b[4:] {
			for _, n := range [2]byte{two & 15, two >> 4} {
				step := adpcmStep[index]
				diff := step >> 3
				if n&1 != 0 {
					diff += step >> 2
				}
				if n&2 != 0 {
					diff += step >> 1
				}
				if n&4 != 0 {
					diff += step
				}
				if n&8 != 0 {
					diff = -diff
				}
				value = min(max(value+diff, -32768), 32767)
				index = min(max(index+adpcmIndex[n&7], 0), 88)
				pcm = binary.LittleEndian.AppendUint16(pcm, uint16(int16(value)))
			}
		}
	}
	le := binary.LittleEndian
	h := append([]byte("RIFF"), le.AppendUint32(nil, uint32(36+len(pcm)))...)
	h = append(h, "WAVEfmt "...)
	h = le.AppendUint32(h, 16)
	h = le.AppendUint16(h, 1)
	h = le.AppendUint16(h, 1)
	h = le.AppendUint32(h, recordRate)
	h = le.AppendUint32(h, recordRate*2)
	h = le.AppendUint16(h, 2)
	h = le.AppendUint16(h, 16)
	h = le.AppendUint32(append(h, "data"...), uint32(len(pcm)))
	return append(h, pcm...), nil
}
