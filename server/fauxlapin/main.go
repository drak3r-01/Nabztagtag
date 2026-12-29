// Fauxlapin stands in for a rabbit while working on the server or its site. It
// connects, plays what it is sent (in silence), and does what a hand would:
//
//	go run ./fauxlapin -server 127.0.0.1:8080
//	curl localhost:8099/clic        /double  /oreilles?g=3&d=12  /puce?id=d0021a0353184691
//
// It speaks the protocol only: it says nothing of what the real program or the
// real firmware would do.
package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"sync"
	"time"
)

var (
	server   = flag.String("server", "127.0.0.1:80", "server's web address")
	xmpp     = flag.String("xmpp", "", "server's XMPP address (default: port 5222 of -server)")
	mac      = flag.String("mac", "0019db00beef", "MAC address")
	control  = flag.String("control", ":8099", "where to receive clicks, ears and tags")
	firmware = flag.String("fw", "", "version of the modern firmware to claim, none for a stock rabbit")

	rePacket   = regexp.MustCompile(`<packet[^>]*>([^<]+)</packet>`)
	reIQ       = regexp.MustCompile(`<iq [^>]*id='([^']+)'[^>]*><command[^>]*node='(\w+)'`)
	reRevision = regexp.MustCompile(`\$Rev: (\d+) \$`)
)

type rabbit struct {
	conn     net.Conn
	writing  sync.Mutex
	revision string
	jobs     chan []string // programs, run one after the other
}

func main() {
	flag.Parse()
	host, _, err := net.SplitHostPort(*server)
	if err != nil {
		log.Fatal(err)
	}
	if *xmpp == "" {
		*xmpp = net.JoinHostPort(host, "5222")
	}
	r := &rabbit{jobs: make(chan []string, 100)}
	go r.work()
	go r.listen()
	for {
		log.Print("déconnecté : ", r.live())
		time.Sleep(2 * time.Second)
	}
}

func (r *rabbit) get(path string, limit int64) ([]byte, error) {
	res, err := http.Get("http://" + *server + "/" + path)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return nil, errors.New(path + " : " + res.Status)
	}
	return io.ReadAll(io.LimitReader(res.Body, limit))
}

func (r *rabbit) send(format string, args ...any) {
	r.writing.Lock()
	defer r.writing.Unlock()
	if r.conn != nil {
		fmt.Fprintf(r.conn, format, args...)
	}
}

// live is one start: the program, then the connection until it is lost.
func (r *rabbit) live() error {
	boot, err := r.get("vl/bc.jsp?v=0.0.0.13&m="+*mac+"&fw="+*firmware, 1<<20)
	if err != nil {
		return err
	}
	if m := reRevision.FindSubmatch(boot); m != nil {
		r.revision = string(m[1])
	}
	conn, err := net.Dial("tcp", *xmpp)
	if err != nil {
		return err
	}
	defer conn.Close()
	r.writing.Lock()
	r.conn = conn
	r.writing.Unlock()

	buf, chunk := "", make([]byte, 64<<10)
	read := func() error {
		conn.SetReadDeadline(time.Now().Add(150 * time.Second)) // as the real one
		n, err := conn.Read(chunk)
		buf += string(chunk[:n])
		return err
	}
	ask := func(send, want string) error {
		r.send("%s", send)
		for !strings.Contains(buf, want) {
			if err := read(); err != nil {
				return fmt.Errorf("waiting for %q: %w", want, err)
			}
		}
		buf = ""
		return nil
	}
	stream := "<stream:stream to='" + *server + "'>"
	for _, step := range [][2]string{
		{stream, "</stream:features>"},
		{"<auth mechanism='DIGEST-MD5'/>", "</challenge>"},
		{"<response>" + base64.StdEncoding.EncodeToString([]byte(`username="`+*mac+`",realm="x"`)) + "</response>", "<success"},
		{stream, "</stream:features>"},
		{"<iq from='" + *mac + "@x/' type='set' id='1'><bind xmlns='urn:ietf:params:xml:ns:xmpp-bind'><resource>idle</resource></bind></iq>", "</iq>"},
	} {
		if err := ask(step[0], step[1]); err != nil {
			return err
		}
	}
	r.send("<iq from='%s@x/idle' to='x' type='get' id='2'><query xmlns='violet:iq:sources'><packet/></query></iq><presence from='x'></presence>", *mac)
	log.Print("connecté, programme ", r.revision)
	for {
		if err := read(); err != nil {
			return err
		}
		end := strings.LastIndexByte(buf, '>') + 1 // whole tags; a packet cut in two waits
		if i := strings.LastIndex(buf[:end], "<packet"); i >= 0 && !strings.Contains(buf[i:end], "</packet>") {
			end = i
		}
		for _, m := range rePacket.FindAllStringSubmatch(buf[:end], -1) {
			if raw, err := base64.StdEncoding.DecodeString(m[1]); err == nil {
				r.obey(raw)
			}
		}
		for _, m := range reIQ.FindAllStringSubmatch(buf[:end], -1) {
			r.send("<iq type='result' id='%s'><command node='%s'><x>%s</x></command></iq>", m[1], m[2], r.fields())
		}
		buf = buf[end:]
	}
}

func (r *rabbit) fields() string {
	out := ""
	for _, f := range [][2]string{{"net_ip", "192.168.1.42"}, {"wifi_ssid", base64.StdEncoding.EncodeToString([]byte("Maison"))}, {"wifi_crypt", "3"},
		{"server_url", *server + "/vl"}, {"bytecode_revision", r.revision}} {
		out += "<field var='" + f[0] + "'><value>" + f[1] + "</value></field>"
	}
	return out
}

// programs reads a frame and gives the lines of the programs in it.
func programs(frame []byte) (lines []string) {
	for i := 1; i+4 < len(frame); {
		kind, n := frame[i], int(frame[i+1])<<16|int(frame[i+2])<<8|int(frame[i+3])
		if i+4+n > len(frame) {
			break
		}
		data := frame[i+4 : i+4+n]
		i += 4 + n
		if kind != 0x0A || n == 0 {
			log.Printf("bloc %d : % x", kind, data)
			continue
		}
		key, text := byte(0x47), []byte{}
		for _, c := range data[1:] {
			p := (c - 47) * key
			text = append(text, p)
			key = 2*p + 1
		}
		lines = append(lines, strings.Split(strings.TrimSpace(string(text)), "\n")...)
	}
	return lines
}

func (r *rabbit) obey(frame []byte) {
	if lines := programs(frame); len(lines) > 0 {
		r.jobs <- lines
	}
}

func (r *rabbit) work() {
	for lines := range r.jobs {
		r.run(lines)
	}
}

func (r *rabbit) run(lines []string) {
	for _, line := range lines {
		log.Print("programme : ", line)
		verb, value, _ := strings.Cut(line, " ")
		path := strings.TrimPrefix(value, "broadcast/")
		switch verb {
		case "MU", "CH":
			if body, err := r.get(path, 20<<20); err != nil {
				log.Print(err)
			} else if verb == "CH" {
				time.Sleep(time.Duration(len(body)) * 3 * time.Millisecond)
			} else {
				time.Sleep(time.Second)
			}
		case "ST":
			r.stream(path)
		case "IS":
			for event := "start"; ; event = "done" {
				answer, err := r.get("vl/itmode.jsp?pos=0&sn="+*mac+"&st="+event, 1<<20)
				if err != nil {
					log.Print(err)
					break
				}
				next := programs(answer)
				if len(next) == 0 || next[0] == "IE" {
					break
				}
				r.run(next)
			}
		}
	}
}

// stream takes a sound at the pace it plays, about: 48 KB/s for a WAV, 16 for
// an MP3. The server cuts it to stop.
func (r *rabbit) stream(path string) {
	ctx, cancel := context.WithTimeout(context.Background(), time.Hour)
	defer cancel()
	req, _ := http.NewRequestWithContext(ctx, "GET", "http://"+*server+"/"+path, nil)
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		log.Print(err)
		return
	}
	defer res.Body.Close()
	pace := int64(16 << 10)
	if strings.Contains(res.Header.Get("Content-Type"), "wav") {
		pace = 44100
	}
	for err == nil {
		var n int64
		n, err = io.CopyN(io.Discard, res.Body, pace/4)
		time.Sleep(time.Duration(n) * time.Second / time.Duration(pace))
	}
}

func (r *rabbit) listen() {
	event := func(ns, inner string) {
		r.send("<message from='%s@x/idle' to='x' id='e'><%s>%s</%s></message>", *mac, ns, inner, strings.Fields(ns)[0])
	}
	do := func(path string, f func(url.Values)) {
		http.HandleFunc(path, func(w http.ResponseWriter, q *http.Request) {
			f(q.URL.Query())
			io.Copy(w, bytes.NewBufferString("ok\n"))
		})
	}
	do("/clic", func(url.Values) { event("button xmlns='violet:nabaztag:button'", "<clic>1</clic>") })
	do("/double", func(url.Values) { event("button xmlns='violet:nabaztag:button'", "<clic>2</clic>") })
	do("/oreilles", func(q url.Values) {
		event("ears xmlns='violet:nabaztag:ears'", "<left>"+q.Get("g")+"</left><right>"+q.Get("d")+"</right>")
	})
	do("/puce", func(q url.Values) {
		if answer, err := r.get("vl/rfid.jsp?sn="+*mac+"&t="+url.QueryEscape(q.Get("id")), 1<<20); err != nil {
			log.Print(err)
		} else {
			r.obey(answer)
		}
	})
	log.Fatal(http.ListenAndServe(*control, nil))
}
