package main

import (
	"bufio"
	"bytes"
	"context"
	"crypto/tls"
	"encoding/json"
	"encoding/xml"
	"errors"
	"fmt"
	"html"
	"io"
	"log/slog"
	"math"
	"math/rand/v2"
	"net"
	"net/http"
	"net/url"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"
)

var (
	quick = &http.Client{Timeout: 15 * time.Second}
	// for radios: no overall limit, only one on the answer's start
	streaming = &http.Client{Transport: &http.Transport{Proxy: http.ProxyFromEnvironment, ResponseHeaderTimeout: 15 * time.Second,
		DialContext: (&net.Dialer{Timeout: 10 * time.Second}).DialContext}}
)

func fetch(client *http.Client, ctx context.Context, u string) (*http.Response, error) {
	p, err := url.Parse(u)
	if err != nil || p.Host == "" || p.Scheme != "http" && p.Scheme != "https" {
		return nil, fmt.Errorf("adresse invalide : %q", u)
	}
	req, err := http.NewRequestWithContext(ctx, "GET", u, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("User-Agent", "nabaztag-server")
	res, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	if res.StatusCode != http.StatusOK {
		res.Body.Close()
		return nil, fmt.Errorf("%s : %s", p.Host, res.Status)
	}
	return res, nil
}

func fetchAll(u string) ([]byte, error) {
	res, err := fetch(quick, context.Background(), u)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	return io.ReadAll(io.LimitReader(res.Body, 4<<20))
}

// runServices is the clock behind everything the rabbit does by itself.
func (s *Server) runServices() {
	for {
		now := time.Now()
		time.Sleep(now.Truncate(time.Minute).Add(time.Minute).Sub(now))
		now = time.Now()
		for _, mac := range s.macs() {
			r, ok := s.rabbit(mac)
			if !ok {
				continue
			}
			ran := false
			for _, a := range due(r.Schedule, now) {
				ran = true
				go s.try(mac, a)
			}
			if r.Clock && now.Minute() == 0 && !r.Asleep && !ran && s.session(mac) != nil {
				go s.try(mac, Action{Type: "time"})
			}
			if now.Minute()%5 == 0 {
				go s.checkMail(mac, r)
			}
			if now.Minute()%30 == 0 {
				go s.checkSky(mac, r)
			}
		}
	}
}

func (s *Server) macs() []string {
	s.mu.Lock()
	defer s.mu.Unlock()
	var out []string
	for mac := range s.rabbits {
		out = append(out, mac)
	}
	slices.Sort(out)
	return out
}

func due(list []Schedule, now time.Time) []Action {
	var out []Action
	for _, e := range list {
		if e.Time == now.Format("15:04") && (len(e.Days) == 0 || slices.Contains(e.Days, int(now.Weekday()))) {
			out = append(out, e.Action)
		}
	}
	return out
}

// refresh updates the belly right after the settings changed.
func (s *Server) refresh(mac string) {
	if r, ok := s.rabbit(mac); ok {
		s.checkMail(mac, r)
		s.checkSky(mac, r)
	}
}

func (s *Server) show(mac string, svc, value int, err error) {
	if err == nil {
		err = s.setAmbient(mac, svc, value)
	}
	if err != nil {
		slog.Warn("service", "mac", mac, "svc", svc, "err", err)
	}
}

func (s *Server) checkMail(mac string, r Rabbit) {
	if r.Mail.Host == "" {
		return
	}
	n, err := unread(r.Mail)
	s.show(mac, svcMail, min(n, 3), err)
}

func (s *Server) checkSky(mac string, r Rabbit) {
	if r.City == "" {
		return
	}
	if r.ShowWeather {
		w, err := weather(r.City)
		if err == nil {
			err = s.setAmbient(mac, svcWeather, skyOf(w.Current.Code))
		}
		if err != nil {
			slog.Warn("weather", "mac", mac, "err", err)
		}
	}
	if r.ShowAir {
		aqi, err := airQuality(r.City)
		s.show(mac, svcAir, min(int(aqi/10), 10), err)
	}
}

func timeSentence(t time.Time) string {
	h, m := t.Hour(), t.Minute()
	s := fmt.Sprintf("Il est %d heures", h)
	switch h {
	case 0:
		s = "Il est minuit"
	case 1:
		s = "Il est une heure"
	case 12:
		s = "Il est midi"
	}
	if m > 0 {
		return fmt.Sprintf("%s %d.", s, m)
	}
	extra := []string{"", "", " Déjà !", " Comme le temps passe.", " Mes oreilles sont formelles.", " Et tout va bien."}
	return s + "." + extra[rand.IntN(len(extra))]
}

// --- weather, from Open-Meteo: free, no account ---

type place struct {
	Name      string  `json:"name"`
	Latitude  float64 `json:"latitude"`
	Longitude float64 `json:"longitude"`
}

var places sync.Map // city -> place

var (
	geocodeURL  = "https://geocoding-api.open-meteo.com/v1/search"
	forecastURL = "https://api.open-meteo.com/v1/forecast"
	airURL      = "https://air-quality-api.open-meteo.com/v1/air-quality"
)

func getJSON(u string, q url.Values, into any) error {
	raw, err := fetchAll(u + "?" + q.Encode())
	if err != nil {
		return err
	}
	return json.Unmarshal(raw, into)
}

func locate(city string) (place, error) {
	if p, ok := places.Load(city); ok {
		return p.(place), nil
	}
	var r struct{ Results []place }
	if err := getJSON(geocodeURL, url.Values{"name": {city}, "count": {"1"}, "language": {"fr"}}, &r); err != nil {
		return place{}, err
	}
	if len(r.Results) == 0 {
		return place{}, fmt.Errorf("ville inconnue : %q", city)
	}
	places.Store(city, r.Results[0])
	return r.Results[0], nil
}

func (p place) query() url.Values {
	return url.Values{"latitude": {strconv.FormatFloat(p.Latitude, 'f', 3, 64)},
		"longitude": {strconv.FormatFloat(p.Longitude, 'f', 3, 64)}, "timezone": {"auto"}}
}

type forecast struct {
	place   place
	Current struct {
		Code int     `json:"weather_code"`
		Temp float64 `json:"temperature_2m"`
	} `json:"current"`
	Daily struct {
		Code []int     `json:"weather_code"`
		Max  []float64 `json:"temperature_2m_max"`
		Min  []float64 `json:"temperature_2m_min"`
	} `json:"daily"`
}

func weather(city string) (f forecast, err error) {
	if city == "" {
		return f, errors.New("aucune ville réglée pour ce lapin")
	}
	if f.place, err = locate(city); err != nil {
		return f, err
	}
	q := f.place.query()
	q.Set("current", "weather_code,temperature_2m")
	q.Set("daily", "weather_code,temperature_2m_max,temperature_2m_min")
	q.Set("forecast_days", "2")
	if err = getJSON(forecastURL, q, &f); err != nil {
		return f, err
	}
	if len(f.Daily.Code) < 2 || len(f.Daily.Max) < 2 || len(f.Daily.Min) < 2 {
		return f, errors.New("réponse météo incomplète")
	}
	return f, nil
}

func airQuality(city string) (float64, error) {
	p, err := locate(city)
	if err != nil {
		return 0, err
	}
	q := p.query()
	q.Set("current", "european_aqi")
	var r struct {
		Current struct {
			AQI *float64 `json:"european_aqi"`
		} `json:"current"`
	}
	if err := getJSON(airURL, q, &r); err != nil {
		return 0, err
	}
	if r.Current.AQI == nil {
		return 0, errors.New("pas de mesure de l'air")
	}
	return max(*r.Current.AQI, 0), nil
}

// skyOf maps a WMO weather code to Violet's six skies: sun, clouds, fog, rain,
// snow, storm.
func skyOf(code int) int {
	switch {
	case code <= 1:
		return 0
	case code <= 3:
		return 1
	case code <= 48:
		return 2
	case code >= 95:
		return 5
	case code >= 71 && code <= 77, code == 85, code == 86:
		return 4
	}
	return 3
}

var skyNames = [6]string{"soleil", "nuages", "brouillard", "pluie", "neige", "orage"}

func degrees(t float64) string { return strconv.Itoa(int(math.Round(t))) }

func weatherSentence(city string) (string, error) {
	f, err := weather(city)
	if err != nil {
		return "", err
	}
	day, name := 0, "Aujourd'hui"
	if time.Now().Hour() >= 18 {
		day, name = 1, "Demain"
	}
	return fmt.Sprintf("Météo à %s. %s, %s. De %s à %s degrés. En ce moment, %s degrés.", f.place.Name, name,
		skyNames[skyOf(f.Daily.Code[day])], degrees(f.Daily.Min[day]), degrees(f.Daily.Max[day]), degrees(f.Current.Temp)), nil
}

// --- news and podcasts ---

type feed struct {
	RSS  []feedItem `xml:"channel>item"`
	RDF  []feedItem `xml:"item"`
	Atom []feedItem `xml:"entry"`
}

type feedItem struct {
	Title     string `xml:"title"`
	Enclosure []struct {
		URL  string `xml:"url,attr"`
		Type string `xml:"type,attr"`
	} `xml:"enclosure"`
}

func readFeed(u string) ([]feedItem, error) {
	raw, err := fetchAll(u)
	if err != nil {
		return nil, err
	}
	d := xml.NewDecoder(bytes.NewReader(raw))
	d.Strict = false
	d.Entity = xml.HTMLEntity
	d.CharsetReader = func(_ string, in io.Reader) (io.Reader, error) { // Latin-1, the only other one still met
		b, err := io.ReadAll(in)
		r := make([]rune, len(b))
		for i, c := range b {
			r[i] = rune(c)
		}
		return strings.NewReader(string(r)), err
	}
	var f feed
	if err := d.Decode(&f); err != nil {
		return nil, fmt.Errorf("flux illisible : %w", err)
	}
	items := slices.Concat(f.RSS, f.RDF, f.Atom)
	if len(items) == 0 {
		return nil, errors.New("flux vide")
	}
	return items, nil
}

func headlines(u string) (string, error) {
	items, err := readFeed(u)
	if err != nil {
		return "", err
	}
	var b strings.Builder
	for _, it := range items[:min(4, len(items))] {
		b.WriteString(strings.TrimSpace(html.UnescapeString(it.Title)) + ".\n\n")
	}
	return b.String(), nil
}

func latestEpisode(u string) (string, error) {
	items, err := readFeed(u)
	if err != nil {
		return "", err
	}
	for _, it := range items {
		for _, e := range it.Enclosure {
			if strings.HasPrefix(e.Type, "audio/") {
				return e.URL, nil
			}
		}
	}
	return "", errors.New("aucun épisode audio dans ce flux")
}

// playURL plays a sound or a radio. It always goes through this server: the
// rabbit speaks neither HTTPS nor playlists.
func (s *Server) playURL(mac, u string) error {
	u, err := resolveAudio(u)
	if err != nil {
		return err
	}
	// the store keeps the address, and whose it is where a sound has its type
	return s.play(mac, "ST broadcast/stream/"+s.store.add([]byte(u), mac))
}

func resolveAudio(u string) (string, error) {
	for range 3 {
		ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
		res, err := fetch(streaming, ctx, u)
		if err != nil {
			cancel()
			return "", err
		}
		ctype := strings.ToLower(res.Header.Get("Content-Type"))
		path := strings.ToLower(res.Request.URL.Path)
		var raw []byte
		list := strings.Contains(ctype, "mpegurl") || strings.Contains(ctype, "scpls") ||
			strings.HasSuffix(path, ".m3u") || strings.HasSuffix(path, ".pls")
		if list {
			raw, _ = io.ReadAll(io.LimitReader(res.Body, 64<<10))
		}
		res.Body.Close()
		cancel()
		switch {
		case bytes.Contains(raw, []byte("#EXT-X-")), strings.Contains(ctype, "aac"), strings.Contains(ctype, "mp4"),
			strings.Contains(ctype, "ogg"), strings.Contains(ctype, "text/html"):
			return "", errors.New("format non lu par le lapin : il lui faut une adresse MP3 ou WAV")
		case !list:
			return u, nil
		}
		u = regexp.MustCompile(`https?://[^\s"]+`).FindString(string(raw))
	}
	return "", errors.New("liste de lecture sans fin")
}

func (s *Server) handleStream(w http.ResponseWriter, r *http.Request) {
	item, ok := s.store.get(r.PathValue("id"))
	if !ok {
		http.NotFound(w, r)
		return
	}
	mac := item.ctype
	ctx, cancel := context.WithCancel(r.Context())
	defer cancel()
	res, err := fetch(streaming, ctx, string(item.data))
	if err != nil {
		slog.Warn("stream", "mac", mac, "err", err)
		http.Error(w, "stream", http.StatusBadGateway)
		return
	}
	defer res.Body.Close()
	s.stopStream(mac)
	s.mu.Lock()
	s.streams[mac] = &cancel
	s.mu.Unlock()
	defer func() {
		s.mu.Lock()
		if s.streams[mac] == &cancel { // not the one that replaced it
			delete(s.streams, mac)
		}
		s.mu.Unlock()
	}()
	w.Header().Set("Content-Type", res.Header.Get("Content-Type"))
	rc := http.NewResponseController(w)
	buf := make([]byte, 8<<10)
	for {
		n, err := res.Body.Read(buf)
		if n > 0 {
			rc.SetWriteDeadline(time.Now().Add(time.Minute))
			if _, werr := w.Write(buf[:n]); werr != nil {
				return
			}
			rc.Flush()
		}
		if err != nil {
			return
		}
	}
}

func callWebhook(u, mac string, wav []byte) error {
	body, ctype := []byte(fmt.Sprintf(`{"mac":%q}`, mac)), "application/json"
	if wav != nil {
		body, ctype = wav, "audio/wav"
	}
	req, err := http.NewRequest("POST", u, bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", ctype)
	req.Header.Set("X-Nabaztag", mac)
	res, err := quick.Do(req)
	if err != nil {
		return err
	}
	res.Body.Close()
	if res.StatusCode >= 300 {
		return fmt.Errorf("webhook : %s", res.Status)
	}
	return nil
}

// --- mail: the number of unread messages, over IMAP ---

var reUnseen = regexp.MustCompile(`(?i)UNSEEN (\d+)`)

func unread(m Mailbox) (int, error) {
	addr := m.Host
	if _, _, err := net.SplitHostPort(addr); err != nil {
		addr = net.JoinHostPort(addr, "993")
	}
	conn, err := tls.DialWithDialer(&net.Dialer{Timeout: 10 * time.Second}, "tcp", addr, nil)
	if err != nil {
		return 0, err
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(20 * time.Second))
	return imapUnseen(conn, m.User, m.Password)
}

func imapUnseen(conn io.ReadWriter, user, password string) (int, error) {
	if strings.ContainsAny(user+password, "\r\n") {
		return 0, errors.New("identifiants invalides")
	}
	quote := func(s string) string { return `"` + strings.NewReplacer(`\`, `\\`, `"`, `\"`).Replace(s) + `"` }
	in := bufio.NewReader(io.LimitReader(conn, 64<<10))
	if _, err := in.ReadString('\n'); err != nil {
		return 0, err
	}
	count := -1
	for i, cmd := range []string{"LOGIN " + quote(user) + " " + quote(password), "STATUS INBOX (UNSEEN)", "LOGOUT"} {
		tag := fmt.Sprintf("a%d ", i)
		if _, err := io.WriteString(conn, tag+cmd+"\r\n"); err != nil {
			return 0, err
		}
		for {
			line, err := in.ReadString('\n')
			if err != nil {
				return 0, err
			}
			if m := reUnseen.FindStringSubmatch(line); m != nil {
				count, _ = strconv.Atoi(m[1])
			}
			if status, ok := strings.CutPrefix(line, tag); ok {
				if !strings.HasPrefix(status, "OK") {
					return 0, fmt.Errorf("imap : %s", strings.TrimSpace(status))
				}
				break
			}
		}
	}
	if count < 0 {
		return 0, errors.New("imap : pas de réponse")
	}
	return count, nil
}
