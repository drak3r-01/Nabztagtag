package main

import (
	"bytes"
	"encoding/base64"
	"encoding/binary"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func testServer(t *testing.T) *Server {
	t.Helper()
	s, err := newServer(filepath.Join(t.TempDir(), "n.json"))
	if err != nil {
		t.Fatal(err)
	}
	return s
}

// what the bytecode's uncrypt does
func unscramble(data []byte) string {
	key, out := byte(0x47), []byte{}
	for _, c := range data[1:] {
		p := (c - 47) * key
		out = append(out, p)
		key = 2*p + 1
	}
	return string(out)
}

func TestProgramBlock(t *testing.T) {
	want := "ST broadcast/res/é\nMW\n"
	if got := unscramble(programBlock("ST broadcast/res/é", "MW").data); got != want {
		t.Fatalf("%q", got)
	}
}

func TestFrame(t *testing.T) {
	got := frame(ambientBlock(map[int]int{svcNose(): 1, svcWeather: -1}), sleepBlock(true))
	want := []byte{0x7F, 4, 0, 0, 8, 0x7F, 0xFF, 0xFF, 0xFE, 0, 1, 8, 1, 11, 0, 0, 1, 1, 0xFF}
	if !bytes.Equal(got, want) {
		t.Fatalf("% x", got)
	}
}

func svcNose() int { return svcMessages }

func TestNextStanza(t *testing.T) {
	buf := "<?xml version='1.0'?>\n<stream:stream to='x'> <presence id='1'/><iq id='2'><a>é</a></iq><iq id='3'>"
	var got []string
	for {
		s, rest, ok := nextStanza(buf)
		buf = rest
		if !ok {
			break
		}
		got = append(got, s)
	}
	if strings.Join(got, "|") != "<stream:stream to='x'>|<presence id='1'/>|<iq id='2'><a>é</a></iq>" || buf != "<iq id='3'>" {
		t.Fatalf("%q rest %q", got, buf)
	}
}

// A rabbit's whole start, then a program pushed to it.
func TestSession(t *testing.T) {
	s := testServer(t)
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer l.Close()
	go s.serveXMPP(l)
	c, err := net.Dial("tcp", l.Addr().String())
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	c.SetDeadline(time.Now().Add(5 * time.Second))
	ask := func(send, want string) string {
		t.Helper()
		io.WriteString(c, send)
		buf, got := make([]byte, 4096), ""
		for !strings.Contains(got, want) {
			n, err := c.Read(buf)
			if err != nil {
				t.Fatalf("waiting for %q: %v, got %q", want, err, got)
			}
			got += string(buf[:n])
		}
		return got
	}
	ask("<stream:stream to='10.0.0.1'>", "DIGEST-MD5")
	ask("<auth mechanism='DIGEST-MD5'/>", "</challenge>")
	ask("<response>"+base64.StdEncoding.EncodeToString([]byte(`username="0019db00beef",realm="x"`))+"</response>", "<success")
	ask("<stream:stream to='10.0.0.1'>", "xmpp-session")
	ask(`<iq from="0019db00beef@10.0.0.1/" type='set' id='1'><bind xmlns='urn:ietf:params:xml:ns:xmpp-bind'><resource>idle</resource></bind></iq>`, "0019db00beef@10.0.0.1/idle")
	ask("<presence from='x'></presence>", "<presence from='10.0.0.1'")
	if err := s.play("0019db00beef", "MW"); err != nil {
		t.Fatal(err)
	}
	ask("", "</message>")
	if err := s.setAmbient("0019db00beef", svcWeather, 6); err == nil {
		t.Fatal("a value past the rabbit's table was accepted")
	}
	again, err := newServer(s.file)
	if err != nil || again.rabbits["0019db00beef"] == nil {
		t.Fatalf("the rabbit was not kept: %v", err)
	}
}

func TestDecodeRecording(t *testing.T) {
	wav := make([]byte, recordHeader+recordBlock)
	copy(wav, "RIFF")
	copy(wav[8:], "WAVE")
	wav[recordHeader+4] = 0x77 // two full steps up
	pcm, err := decodeRecording(wav)
	if err != nil || len(pcm) != 44+505*2 {
		t.Fatalf("%d bytes, %v", len(pcm), err)
	}
	if first, second := int16(binary.LittleEndian.Uint16(pcm[46:])), int16(binary.LittleEndian.Uint16(pcm[48:])); first != 11 || second != 41 {
		t.Fatalf("samples %d %d", first, second)
	}
	if _, err := decodeRecording([]byte("hello")); err == nil {
		t.Fatal("anything passes for a recording")
	}
}

func TestDue(t *testing.T) {
	monday := time.Date(2026, 12, 21, 7, 30, 0, 0, time.UTC)
	list := []Schedule{{Time: "07:30", Days: []int{1}, Action: Action{Type: "wake"}}, {Time: "07:30", Action: Action{Type: "time"}}, {Time: "07:31"}}
	if n := len(due(list, monday, false)); n != 2 {
		t.Fatal(n)
	}
	if n := len(due(list, monday.AddDate(0, 0, 1), false)); n != 1 {
		t.Fatal(n)
	}
}

func TestLocateAndGuards(t *testing.T) {
	s := testServer(t)
	h := s.routes()
	get := func(target string, change func(*http.Request)) *httptest.ResponseRecorder {
		r := httptest.NewRequest("GET", target, nil)
		if change != nil {
			change(r)
		}
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	if got := get("http://192.168.1.10/vl/locate.jsp?sn=0019db00beef", nil).Body.String(); got != "ping 192.168.1.10\nbroad 192.168.1.10\nxmpp_domain 192.168.1.10\n" {
		t.Fatalf("%q", got)
	}
	s.address = "nas.lan:8080"
	if got := get("http://x/vl/locate.jsp", nil).Body.String(); got != "ping nas.lan:8080\nbroad nas.lan:8080\nxmpp_domain nas.lan\n" {
		t.Fatalf("%q", got)
	}
	if c := get("/api/status", func(r *http.Request) { r.Header.Set("Sec-Fetch-Site", "cross-site") }).Code; c != 403 {
		t.Fatal(c)
	}
	s.password = "secret"
	if c := get("/api/status", nil).Code; c != 401 {
		t.Fatal(c)
	}
	if c := get("/api/status", func(r *http.Request) { r.SetBasicAuth("", "secret") }).Code; c != 200 {
		t.Fatal(c)
	}
	if c := get("/vl/bc.jsp", nil).Code; c != 200 {
		t.Fatal("the rabbit has no password to give", c)
	}
}

func TestUpdateKeepsPassword(t *testing.T) {
	s := testServer(t)
	r := defaultRabbit("0019db00beef")
	r.Mail = Mailbox{"imap.example.org", "me", "secret"}
	s.rabbits["0019db00beef"] = r
	n := *r
	n.Mail.Password, n.City = "", ""
	if err := s.update("0019db00beef", n); err != nil {
		t.Fatal(err)
	}
	if got, _ := s.rabbit("0019db00beef"); got.Mail.Password != "secret" {
		t.Fatal("password lost")
	}
	n.Mail.Host = "imap.evil.example"
	s.update("0019db00beef", n)
	if got, _ := s.rabbit("0019db00beef"); got.Mail.Password != "" {
		t.Fatal("password carried to another host")
	}
}

func TestInternet(t *testing.T) {
	web := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/geo":
			io.WriteString(w, `{"results":[{"name":"Paris","latitude":48.85,"longitude":2.35}]}`)
		case "/sky":
			io.WriteString(w, `{"current":{"weather_code":61,"temperature_2m":6.6},"daily":{"weather_code":[63,63],"temperature_2m_max":[8.4,8.4],"temperature_2m_min":[-1.2,-1.2]}}`)
		case "/air":
			io.WriteString(w, `{"current":{"european_aqi":42}}`)
		case "/rss":
			w.Write([]byte("<?xml version='1.0' encoding='ISO-8859-1'?><rss><channel><title>x</title><item><title>\xc9t\xe9 &amp; soleil</title><enclosure url='http://" + r.Host + "/a.mp3' type='audio/mpeg'/></item></channel></rss>"))
		case "/radio.m3u":
			io.WriteString(w, "#EXTM3U\nhttp://"+r.Host+"/a.mp3\n")
		case "/a.mp3":
			w.Header().Set("Content-Type", "audio/mpeg")
		}
	}))
	defer web.Close()
	geocodeURL, forecastURL, airURL = web.URL+"/geo", web.URL+"/sky", web.URL+"/air"
	text, err := weatherSentence("Paris")
	if err != nil || !strings.HasSuffix(text, "pluie. De -1 à 8 degrés. En ce moment, 7 degrés.") {
		t.Fatal(text, err)
	}
	if aqi, err := airQuality("Paris"); err != nil || aqi != 42 {
		t.Fatal(aqi, err)
	}
	if text, err := headlines(web.URL + "/rss"); err != nil || text != "Été & soleil.\n\n" {
		t.Fatalf("%q %v", text, err)
	}
	if u, err := latestEpisode(web.URL + "/rss"); err != nil || u != web.URL+"/a.mp3" {
		t.Fatal(u, err)
	}
	if u, err := resolveAudio(web.URL + "/radio.m3u"); err != nil || u != web.URL+"/a.mp3" {
		t.Fatal(u, err)
	}
	if _, err := resolveAudio("file:///etc/passwd"); err == nil {
		t.Fatal("not a web address")
	}
}

func TestIMAP(t *testing.T) {
	client, server := net.Pipe()
	go func() {
		io.WriteString(server, "* OK ready\r\n")
		buf := make([]byte, 256)
		for _, answer := range []string{"a0 OK\r\n", "* STATUS INBOX (UNSEEN 12)\r\na1 OK\r\n", "* BYE\r\na2 OK\r\n"} {
			server.Read(buf)
			io.WriteString(server, answer)
		}
	}()
	if n, err := imapUnseen(client, "me", `p"w`); err != nil || n != 12 {
		t.Fatal(n, err)
	}
}
