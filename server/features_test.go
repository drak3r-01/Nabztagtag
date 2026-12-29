package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"
)

const testMAC = "0019db00beef"

// a server with one rabbit online, whose orders come out of the channel
func withRabbit(t *testing.T) (*Server, chan string) {
	t.Helper()
	s := testServer(t)
	mine, theirs := net.Pipe()
	t.Cleanup(func() { mine.Close(); theirs.Close() })
	sent := make(chan string, 100)
	go func() {
		in := bufio.NewReader(theirs)
		for {
			line, err := in.ReadString('>')
			if err != nil {
				return
			}
			sent <- line
		}
	}()
	s.register(&session{srv: s, conn: mine, mac: testMAC, domain: "violet", resource: "idle"})
	return s, sent
}

func TestPlaylist(t *testing.T) {
	s, _ := withRabbit(t)
	for _, name := range []string{"Conte 1.mp3", "Conte 2.mp3", "Autre.mp3"} {
		if err := keep(filepath.Join(s.dir(libraryDir), name), strings.NewReader("0123456789")); err != nil {
			t.Fatal(err)
		}
	}
	if err := s.do(testMAC, Action{Type: "player", Value: "Conte*"}); err != nil {
		t.Fatal(err)
	}
	file := func(lines []string) (string, int) {
		t.Helper()
		_, id, ok := strings.Cut(lines[len(lines)-1], "ST broadcast/stream/")
		if !ok {
			t.Fatal(lines)
		}
		item, _ := s.store.get(id)
		return filepath.Base(item.file), item.at
	}
	if f, at := file(s.step(testMAC, "start", 0, "", false, false)); f != "Conte 1.mp3" || at != 0 {
		t.Fatal(f, at)
	}
	if f, _ := file(s.step(testMAC, "ear", 5, "", true, false)); f != "Conte 2.mp3" {
		t.Fatal(f)
	}
	if f, _ := file(s.step(testMAC, "ear", 5, "", false, true)); f != "Conte 1.mp3" {
		t.Fatal(f)
	}
	if f, _ := file(s.step(testMAC, "done", 0, "", false, false)); f != "Conte 2.mp3" {
		t.Fatal(f)
	}
	if got := s.step(testMAC, "btn", 7, "1", false, false); got[0] != "IE" {
		t.Fatal(got)
	}
	// taken up where the head stopped it, by the bytes themselves
	if err := s.do(testMAC, Action{Type: "player", Value: "Conte*"}); err != nil {
		t.Fatal(err)
	}
	lines := s.step(testMAC, "start", 0, "", false, false)
	if f, at := file(lines); f != "Conte 2.mp3" || at != 7 {
		t.Fatal(f, at)
	}
	w := httptest.NewRecorder()
	s.routes().ServeHTTP(w, httptest.NewRequest("GET", "/stream/"+lines[len(lines)-1][len("ST broadcast/stream/"):], nil))
	if w.Body.String() != "789" {
		t.Fatalf("%q", w.Body)
	}
	if got := s.step(testMAC, "done", 0, "", false, false); got[0] != "IE" {
		t.Fatal(got)
	}
	if r, _ := s.rabbit(testMAC); len(r.Bookmarks) != 0 {
		t.Fatal("a finished book keeps no bookmark", r.Bookmarks)
	}
}

func TestInbox(t *testing.T) {
	s, _ := withRabbit(t)
	wav := wavFile(make([]byte, 100), 8000, 1)
	for range 2 {
		if err := s.leave(testMAC, "Zoé", "", wav); err != nil {
			t.Fatal(err)
		}
	}
	r, _ := s.rabbit(testMAC)
	if r.unread() != 2 || s.initBlocks(testMAC)[0].data[len(s.initBlocks(testMAC)[0].data)-3] != 2 {
		t.Fatal("the nose should blink", r.Inbox, s.initBlocks(testMAC)[0].data)
	}
	if err := s.do(testMAC, Action{Type: "messages"}); err != nil {
		t.Fatal(err)
	}
	s.step(testMAC, "start", 0, "", false, false)
	s.step(testMAC, "btn", 10, "1", false, false) // a click goes to the next
	if got := s.step(testMAC, "done", 0, "", false, false); got[0] != "IE" {
		t.Fatal(got)
	}
	if r, _ = s.rabbit(testMAC); r.unread() != 0 {
		t.Fatal("still unread")
	}
	path := filepath.Join(s.dir(messagesDir), r.Inbox[0].Audio)
	if err := s.forget(testMAC, r.Inbox[0].ID); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("its sound is still there")
	}
}

func TestChoreography(t *testing.T) {
	got, err := parseChor("10,0,motor,1,90,0,0,2,led,1,250,0,0,3,palette,2,7")
	want := []byte{0, 0, 0, 20, 0, 1, 10, 0, 8, 1, 5, 0, 2, 7, 1, 250, 0, 0, 0, 0, 1, 0x0E, 2, 0xF7, 0, 0, 0, 0}
	if err != nil || !bytes.Equal(got[4:], want[4:]) || int(got[3]) != len(want)-8 {
		t.Fatalf("% x %v", got, err)
	}
	for _, bad := range []string{"", "0,0,led,1,1,1,1", "10,0,led,9,0,0,0", "10,0,led,1,1", "10,0,foo,1", "10,0", "10,900,led,1,1,1,1"} {
		if _, err := parseChor(bad); err == nil {
			t.Errorf("%q accepted", bad)
		}
	}
}

func TestLibraryNames(t *testing.T) {
	s := testServer(t)
	for _, bad := range []string{"../nabaztag.json", "a/b.mp3", ".x.mp3", "x.html", "a|b.mp3", "a*.mp3", ""} {
		if _, err := s.libraryFile(bad); err == nil {
			t.Errorf("%q accepted", bad)
		}
	}
	h := s.routes()
	do := func(method, path, body string) int {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w.Code
	}
	if c := do("PUT", "/api/library/%C3%89t%C3%A9%201.mp3", "x"); c != 204 {
		t.Fatal(c)
	}
	if c := do("PUT", "/api/library/x.chor", "nonsense"); c != 400 {
		t.Fatal(c)
	}
	if got := s.library(); !slices.Equal(got, []string{"Été 1.mp3"}) {
		t.Fatal(got)
	}
	if c := do("DELETE", "/api/library/%C3%89t%C3%A9%201.mp3", ""); c != 204 || len(s.library()) != 0 {
		t.Fatal(c)
	}
}

func TestRepeat(t *testing.T) {
	at := func(h, m int) time.Time { return time.Date(2026, 12, 21, h, m, 0, 0, time.UTC) }
	list := []Schedule{{Time: "09:00", Until: "10:00", Every: 30}, {Time: "09:00", Off: true}}
	for _, c := range []struct {
		h, m   int
		asleep bool
		want   int
	}{{9, 0, false, 1}, {9, 15, false, 0}, {10, 0, false, 1}, {10, 30, false, 0}, {9, 0, true, 0}, {8, 30, false, 0}} {
		if got := len(due(list, at(c.h, c.m), c.asleep)); got != c.want {
			t.Errorf("%d:%d asleep %v: %d", c.h, c.m, c.asleep, got)
		}
	}
}

func TestCounters(t *testing.T) {
	s, _ := withRabbit(t)
	now := time.Date(2026, 12, 26, 18, 5, 0, 0, time.UTC)
	s.count(testMAC, Action{Type: "chrono"}, now)
	if got := s.count(testMAC, Action{Type: "chrono"}, now.Add(62*time.Second)); got != "1 minute 2 secondes." {
		t.Error(got)
	}
	s.count(testMAC, Action{Type: "counter", Value: "Cafés"}, now)
	if got := s.count(testMAC, Action{Type: "counter", Value: "Cafés"}, now); got != "Cafés : 2." {
		t.Error(got)
	}
	s.count(testMAC, Action{Type: "remember", Value: "Plantes"}, now.Add(-24*time.Hour))
	if got := s.count(testMAC, Action{Type: "remember", Value: "Plantes"}, now); got != "Plantes. La dernière fois, c'était hier à 18 heures 5." {
		t.Error(got)
	}
}

func TestFreshNewsAndStock(t *testing.T) {
	list := []string{"un"}
	web := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/^FCHI" {
			io.WriteString(w, `{"chart":{"result":[{"meta":{"shortName":"CAC 40","regularMarketPrice":98.5,"chartPreviousClose":100}}]}}`)
			return
		}
		io.WriteString(w, "<rss><channel>")
		for _, x := range list {
			fmt.Fprintf(w, "<item><title>%s</title></item>", x)
		}
		io.WriteString(w, "</channel></rss>")
	}))
	defer web.Close()
	s, _ := withRabbit(t)
	fresh := func() string {
		r, _ := s.rabbit(testMAC)
		text, err := s.freshHeadlines(testMAC, r, web.URL)
		if err != nil {
			t.Fatal(err)
		}
		return text
	}
	if got := fresh(); got != "" {
		t.Fatalf("the first look only learns: %q", got)
	}
	list = []string{"trois", "deux", "un"}
	if got := fresh(); got != "trois.\n\ndeux.\n\n" {
		t.Fatalf("%q", got)
	}
	if got := fresh(); got != "" {
		t.Fatalf("%q", got)
	}
	stockURL = web.URL + "/"
	if got, err := stockSentence("^FCHI"); err != nil || got != "CAC 40 baisse de 1 virgule 5 pour cent." {
		t.Fatal(got, err)
	}
	if trend(-1.5) != 1 || trend(0) != 3 || trend(9) != 6 {
		t.Fatal("trend")
	}
}

func TestUnderstand(t *testing.T) {
	tags := map[string]Tag{"d0": {Name: "Petit Prince", Action: Action{Type: "player"}}}
	for text, want := range map[string]string{
		"Quel temps fait-il aujourd'hui ?": "weather", "Quelle heure est-il ?": "time", "Bonne nuit !": "sleep",
		"Joue le petit prince": "player", "Lance le dé": "dice", "Arrête": "stop", "blabla": ""} {
		if a, _ := understand(text, tags); a.Type != want {
			t.Errorf("%q: %q", text, a.Type)
		}
	}
}

func TestWyoming(t *testing.T) {
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer l.Close()
	heard := 0
	go func() {
		for {
			c, err := l.Accept()
			if err != nil {
				return
			}
			in := bufio.NewReader(c)
			for {
				line, err := in.ReadBytes('\n')
				if err != nil {
					break
				}
				var e wyomingEvent
				json.Unmarshal(line, &e)
				n, _ := io.CopyN(io.Discard, in, int64(e.Length))
				heard += int(n)
				if e.Type == "synthesize" {
					io.WriteString(c, "{\"type\":\"audio-start\",\"data_length\":27}\n{\"rate\":16000,\"channels\":1}")
					io.WriteString(c, "{\"type\":\"audio-chunk\",\"payload_length\":4}\nabcd{\"type\":\"audio-stop\"}\n")
				}
				if e.Type == "audio-stop" {
					io.WriteString(c, "{\"type\":\"transcript\",\"data\":{\"text\":\"Bonjour\"}}\n")
				}
			}
			c.Close()
		}
	}()
	wav, err := wyomingSpeak(l.Addr().String(), "Salut")
	if err != nil || !bytes.Equal(wav, wavFile([]byte("abcd"), 16000, 1)) {
		t.Fatalf("% x %v", wav, err)
	}
	if text, err := wyomingListen(l.Addr().String(), make([]byte, 20000)); err != nil || text != "Bonjour" || heard != 20000 {
		t.Fatal(text, err, heard)
	}
}

func TestVioletAPI(t *testing.T) {
	s, _ := withRabbit(t)
	h := s.routes()
	get := func(q string) string {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("GET", "/vl/FR/api.jsp?sn=0019DB00BEEF&"+q, nil))
		_, body, _ := strings.Cut(w.Body.String(), "<rsp>")
		return strings.TrimSuffix(body, "</rsp>")
	}
	for q, want := range map[string]string{
		"posleft=4&posright=9&ears=ok": "<message>EARPOSITIONSENT</message><message>POSITIONEAR</message><leftposition>4</leftposition><rightposition>9</rightposition>",
		"posleft=99":                   "<message>EARPOSITIONNOTSENT</message>",
		"action=7":                     "<rabbitSleep>NO</rabbitSleep>",
		"action=10":                    "<rabbitName>Lapin beef</rabbitName>",
		"chor=10,0,led,1,0,0,255":      "<message>CHORSENT</message>",
	} {
		if got := get(q); got != want {
			t.Errorf("%s: %s", q, got)
		}
	}
}

func TestBackup(t *testing.T) {
	s, _ := withRabbit(t)
	h := s.routes()
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest("GET", "/api/backup", nil))
	other := testServer(t)
	put := func(body string) int {
		w := httptest.NewRecorder()
		other.routes().ServeHTTP(w, httptest.NewRequest("PUT", "/api/backup", strings.NewReader(body)))
		return w.Code
	}
	if c := put(w.Body.String()); c != 204 {
		t.Fatal(c)
	}
	if r, ok := other.rabbit(testMAC); !ok || r.Name != "Lapin beef" {
		t.Fatal("not restored")
	}
	for _, bad := range []string{"{}", "[]", `{"x":{}}`, `{"0019db00beef":{"name":""}}`} {
		if c := put(bad); c != 400 {
			t.Errorf("%s: %d", bad, c)
		}
	}
	evil := strings.Replace(w.Body.String(), `"inbox": null`, `"inbox":[{"id":"a","audio":"../nabaztag.json"}]`, 1)
	if put(evil); other.rabbits[testMAC].Inbox[0].Audio != "nabaztag.json" {
		t.Fatal("a message can name any file", other.rabbits[testMAC].Inbox)
	}
}
