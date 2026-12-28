package main

import (
	"crypto/rand"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"log/slog"
	"maps"
	"net"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

// The rabbit only obeys stanzas from Violet's own platform address.
const platform = "net.violet.platform@xmpp.objects.violet.net/services"

const (
	keepaliveEvery = 45 * time.Second // the bytecode gives up after 150 s of silence
	deadAfter      = 100 * time.Second
	maxStanza      = 64 << 10
)

var (
	reMAC      = regexp.MustCompile(`^[0-9a-f]{12}$`)
	reTag      = regexp.MustCompile(`^<([a-zA-Z0-9:_-]+)`)
	reID       = regexp.MustCompile(`\sid=["']([\w.-]*)["']`)
	reFrom     = regexp.MustCompile(`\sfrom=["']([\w.@/:-]*)["']`)
	reTo       = regexp.MustCompile(`\sto=["']([\w.@/:-]*)["']`)
	reResource = regexp.MustCompile(`<resource>\s*([\w-]+)\s*</resource>`)
	reUser     = regexp.MustCompile(`username="?([0-9a-fA-F]{12})"?`)
	reBody     = regexp.MustCompile(`>\s*([A-Za-z0-9+/=]+)\s*<`)
	reRegister = regexp.MustCompile(`<username>([0-9a-fA-F]{12})</username>\s*<password>([0-9a-fA-F]*)</password>`)
	reClick    = regexp.MustCompile(`<clic>\s*(\d+)\s*</clic>`)
	reLeft     = regexp.MustCompile(`<left>\s*(\d+)\s*</left>`)
	reRight    = regexp.MustCompile(`<right>\s*(\d+)\s*</right>`)
	reField    = regexp.MustCompile(`<field var=["'](\w+)["']><value>([^<]*)</value>`)
	reDomain   = regexp.MustCompile(`\sto=["']([\w.-]+)["']`)
)

func attr(re *regexp.Regexp, s string) string {
	if m := re.FindStringSubmatch(s); m != nil {
		return m[1]
	}
	return ""
}

// session is one rabbit's XMPP connection.
type session struct {
	srv    *Server
	conn   net.Conn
	mac    string
	domain string
	authed bool

	mu       sync.Mutex // guards what follows, and writes
	resource string
	presence time.Time
	fields   map[string]string // its last getrunningstate and getconfig answers
	lastTx   time.Time
	seq      int
	since    time.Time
}

func (s *Server) serveXMPP(l net.Listener) error {
	slots := make(chan struct{}, 32)
	for {
		conn, err := l.Accept()
		if errors.Is(err, net.ErrClosed) {
			return err
		}
		if err != nil {
			slog.Error("xmpp accept", "err", err)
			time.Sleep(time.Second)
			continue
		}
		select {
		case slots <- struct{}{}:
			go func() {
				defer func() { <-slots }()
				(&session{srv: s, conn: conn, domain: "violet", since: time.Now()}).run()
			}()
		default:
			conn.Close()
		}
	}
}

func (x *session) run() {
	defer func() {
		x.conn.Close()
		x.srv.unregister(x)
	}()
	done := make(chan struct{})
	defer close(done)
	go x.keepalive(done)

	chunk := make([]byte, 4096)
	buf := ""
	opened := time.Now()
	for {
		wait := deadAfter
		if x.mac == "" {
			wait = 30*time.Second - time.Since(opened)
		}
		x.conn.SetReadDeadline(time.Now().Add(wait))
		n, err := x.conn.Read(chunk)
		if err != nil {
			return
		}
		buf += string(chunk[:n])
		var ok bool
		for {
			var stanza string
			stanza, buf, ok = nextStanza(buf)
			if !ok {
				break
			}
			if stanza == "</stream:stream>" {
				return
			}
			x.handle(stanza)
		}
		if len(buf) > maxStanza {
			slog.Warn("xmpp: oversized stanza", "from", x.conn.RemoteAddr())
			return
		}
	}
}

// nextStanza cuts one complete top-level element off buf. The stream header is
// returned alone, since it is only closed at the end of the connection.
func nextStanza(buf string) (stanza, rest string, ok bool) {
	for {
		i := strings.IndexByte(buf, '<')
		if i < 0 {
			return "", "", false // blanks between stanzas
		}
		buf = buf[i:]
		end := strings.IndexByte(buf, '>')
		if end < 0 {
			return "", buf, false
		}
		if strings.HasPrefix(buf, "<?xml") {
			buf = buf[end+1:]
			continue
		}
		head := buf[:end+1]
		if strings.HasPrefix(head, "</stream:stream") {
			return "</stream:stream>", buf[end+1:], true
		}
		if strings.HasPrefix(head, "<stream:stream") || strings.HasSuffix(head, "/>") {
			return head, buf[end+1:], true
		}
		m := reTag.FindStringSubmatch(head)
		if m == nil {
			buf = buf[end+1:]
			continue
		}
		closing := "</" + m[1] + ">"
		j := strings.Index(buf, closing)
		if j < 0 {
			return "", buf, false
		}
		j += len(closing)
		return buf[:j], buf[j:], true
	}
}

func (x *session) send(format string, args ...any) error {
	x.mu.Lock()
	defer x.mu.Unlock()
	return x.write(fmt.Sprintf(format, args...))
}

func (x *session) write(s string) error {
	x.lastTx = time.Now()
	x.conn.SetWriteDeadline(time.Now().Add(15 * time.Second))
	_, err := x.conn.Write([]byte(s))
	if err != nil {
		x.conn.Close()
	}
	return err
}

// push sends binary blocks. resource says when the rabbit may run them:
// "urgent" is at once, whatever it is doing; "idle" waits until it is awake and
// free, in its own queue, for ttl at most.
func (x *session) push(resource string, ttl time.Duration, blocks ...block) error {
	x.mu.Lock()
	defer x.mu.Unlock()
	x.seq++
	return x.write(fmt.Sprintf(
		"<message from='%s' to='%s@%s/%s' id='nab-%d'><packet xmlns='violet:packet' format='1.0' ttl='%d'>%s</packet></message>",
		platform, x.mac, x.domain, resource, x.seq, int(ttl.Seconds()),
		base64.StdEncoding.EncodeToString(frame(blocks...))))
}

func (x *session) keepalive(done <-chan struct{}) {
	asked := false
	t := time.NewTicker(5 * time.Second)
	defer t.Stop()
	for {
		select {
		case <-done:
			return
		case <-t.C:
		}
		x.mu.Lock()
		due := x.resource == "idle" && !asked || x.resource != "" && time.Since(x.lastTx) >= keepaliveEvery
		x.mu.Unlock()
		if due {
			x.ask("getrunningstate")
			if !asked { // once is enough: its Wi-Fi and version last as long as the session
				asked = true
				x.ask("getconfig")
			}
		}
	}
}

// ask is the keepalive too. A whole stanza the rabbit answers, never a
// blank: the original parser loses the stanza that follows a blank.
func (x *session) ask(node string) {
	x.mu.Lock()
	defer x.mu.Unlock()
	x.seq++
	x.write(fmt.Sprintf("<iq type='set' from='%s' to='%s@%s/%s' id='ka-%d'><command xmlns='http://jabber.org/protocol/commands' node='%s' action='execute'/></iq>",
		platform, x.mac, x.domain, x.resource, x.seq, node))
}

func (x *session) setMAC(mac string) {
	mac = strings.ToLower(mac)
	if x.mac == "" && reMAC.MatchString(mac) {
		x.mac = mac
	}
}

func randomHex(n int) string {
	b := make([]byte, n)
	rand.Read(b)
	return hex.EncodeToString(b)
}

func (x *session) handle(s string) {
	slog.Debug("xmpp <-", "mac", x.mac, "stanza", s)
	id := attr(reID, s)
	if id == "" {
		id = "1"
	}
	switch {
	case strings.HasPrefix(s, "<stream:stream"):
		if d := attr(reDomain, s); d != "" {
			x.domain = d
		}
		features := "<mechanisms xmlns='urn:ietf:params:xml:ns:xmpp-sasl'><mechanism>DIGEST-MD5</mechanism><mechanism>PLAIN</mechanism></mechanisms>" +
			"<register xmlns='http://violet.net/features/violet-register'/>"
		if x.authed {
			features = "<bind xmlns='urn:ietf:params:xml:ns:xmpp-bind'><required/></bind><session xmlns='urn:ietf:params:xml:ns:xmpp-session'/>"
		}
		x.send("<?xml version='1.0'?><stream:stream xmlns='jabber:client' xmlns:stream='http://etherx.jabber.org/streams' id='%s' from='%s' version='1.0' xml:lang='en'><stream:features>%s</stream:features>",
			randomHex(4), x.domain, features)

	case strings.HasPrefix(s, "<iq") && strings.Contains(s, "violet:iq:register"):
		// A rabbit whose settings were reset asks for an account. The password is
		// not kept: Violet's is lost, so none is ever checked.
		if m := reRegister.FindStringSubmatch(s); m != nil {
			x.setMAC(m[1])
			x.send("<iq type='result' id='%s' from='%s'><query xmlns='violet:iq:register'><username>%s</username><password>%s</password></query></iq>", id, x.domain, m[1], m[2])
		} else {
			x.send("<iq type='result' id='%s' from='%s'><query xmlns='violet:iq:register'><instructions>Choose a username and password to register with this server</instructions><username/><password/></query></iq>", id, x.domain)
		}

	case strings.HasPrefix(s, "<auth"):
		challenge := fmt.Sprintf(`realm="%s",nonce="%s",qop="auth",charset=utf-8,algorithm=md5-sess`, x.domain, randomHex(6))
		x.send("<challenge xmlns='urn:ietf:params:xml:ns:xmpp-sasl'>%s</challenge>", base64.StdEncoding.EncodeToString([]byte(challenge)))

	case strings.HasPrefix(s, "<response"):
		if raw, err := base64.StdEncoding.DecodeString(attr(reBody, s)); err == nil {
			x.setMAC(attr(reUser, string(raw)))
		}
		x.authed = true
		x.send("<success xmlns='urn:ietf:params:xml:ns:xmpp-sasl'/>")

	case strings.HasPrefix(s, "<iq") && strings.Contains(s, "<unbind"):
		x.send("<iq type='result' id='%s'/>", id)

	case strings.HasPrefix(s, "<iq") && strings.Contains(s, "urn:ietf:params:xml:ns:xmpp-bind"):
		if from, _, ok := strings.Cut(attr(reFrom, s), "@"); ok {
			x.setMAC(from)
		}
		res := attr(reResource, s)
		if x.mac == "" || res == "" {
			x.conn.Close()
			return
		}
		x.mu.Lock()
		x.resource = res
		x.mu.Unlock()
		x.send("<iq type='result' id='%s'><bind xmlns='urn:ietf:params:xml:ns:xmpp-bind'><jid>%s@%s/%s</jid></bind></iq>", id, x.mac, x.domain, res)
		x.srv.register(x)
		x.nudge(time.Now(), 3)

	case strings.HasPrefix(s, "<iq") && strings.Contains(s, "violet:iq:sources"):
		// The answer that ends its boot: what its belly shows, and if it sleeps.
		from, to := attr(reFrom, s), attr(reTo, s)
		x.send("<iq from='%s' to='%s' type='result' id='%s'><query xmlns='violet:iq:sources'><packet xmlns='violet:packet' format='1.0' ttl='604800'>%s</packet></query></iq>",
			to, from, id, base64.StdEncoding.EncodeToString(frame(x.srv.initBlocks(x.mac)...)))

	case strings.HasPrefix(s, "<iq") && (strings.Contains(s, "getrunningstate") || strings.Contains(s, "getconfig")):
		x.mu.Lock()
		fields := maps.Clone(x.fields) // status hands out the old map
		for _, m := range reField.FindAllStringSubmatch(s, -1) {
			put(&fields, m[1], m[2])
		}
		x.fields = fields
		x.mu.Unlock()
		x.srv.changed()

	case strings.HasPrefix(s, "<iq"):
		if strings.Contains(s, "xmpp-session") || strings.Contains(s, "ping") {
			x.send("<iq type='result' id='%s'/>", id)
		}

	case strings.HasPrefix(s, "<presence"):
		// It obeys nothing until a presence comes back.
		x.mu.Lock()
		x.presence = time.Now()
		x.write(fmt.Sprintf("<presence from='%s' to='%s@%s/%s'/>", x.domain, x.mac, x.domain, x.resource))
		x.mu.Unlock()

	case strings.Contains(s, "violet:nabaztag:button"):
		switch attr(reClick, s) {
		case "1":
			x.srv.onClick(x.mac, false)
		case "2":
			x.srv.onClick(x.mac, true)
		}

	case strings.Contains(s, "violet:nabaztag:ears"):
		left, err1 := strconv.Atoi(attr(reLeft, s))
		right, err2 := strconv.Atoi(attr(reRight, s))
		if err1 == nil && err2 == nil {
			x.srv.onEars(x.mac, min(left, earMax), min(right, earMax))
		}
	}
}

// nudge repeats the presence a rabbit waits for after a bind: were the first
// one lost, it would stay connected and deaf until unplugged.
func (x *session) nudge(bound time.Time, left int) {
	if left == 0 {
		return
	}
	time.AfterFunc(5*time.Second, func() {
		x.mu.Lock()
		answered := x.presence.After(bound)
		if !answered {
			x.write(fmt.Sprintf("<presence from='%s' to='%s@%s/%s'/>", x.domain, x.mac, x.domain, x.resource))
		}
		x.mu.Unlock()
		if !answered {
			x.nudge(bound, left-1)
		}
	})
}
