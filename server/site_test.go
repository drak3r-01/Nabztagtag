package main

import (
	"bufio"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"
)

func TestLogin(t *testing.T) {
	s, _ := withRabbit(t)
	s.password = "carotte"
	h := s.routes()
	do := func(method, path, body string, edit func(*http.Request)) *httptest.ResponseRecorder {
		r := httptest.NewRequest(method, path, strings.NewReader(body))
		if edit != nil {
			edit(r)
		}
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	if w := do("GET", "/", "", nil); w.Code != 401 || !strings.Contains(w.Body.String(), `id="password"`) {
		t.Fatal("no password page", w.Code)
	}
	w := do("POST", "/login", `{"password":"carotte"}`, nil)
	if w.Code != 204 {
		t.Fatal(w.Code)
	}
	cookie := w.Result().Cookies()[0]
	with := func(value string) func(*http.Request) {
		return func(r *http.Request) { r.AddCookie(&http.Cookie{Name: cookieName, Value: value}) }
	}
	if !cookie.HttpOnly || do("GET", "/api/status", "", with(cookie.Value)).Code != 200 {
		t.Fatal("the pass does not open the API")
	}
	if c := do("GET", "/vl/FR/api.jsp?sn="+testMAC+"&action=13", "", with(cookie.Value)).Code; c != 401 {
		t.Fatal("a mere link can use Violet's API", c)
	}
	end, proof, _ := strings.Cut(cookie.Value, ".")
	for _, bad := range []string{"", ".", "9" + end + "." + proof, end + ".00", s.pass(time.Now().Unix() - 1)} {
		if c := do("GET", "/api/status", "", with(bad)).Code; c != 401 {
			t.Errorf("%q: %d", bad, c)
		}
	}
	if c := do("POST", "/login", `{"password":"carotte"}`, func(r *http.Request) { r.Header.Set("Origin", "http://evil.example") }).Code; c != 403 {
		t.Error("another site can write here", c)
	}
	for range maxGuesses {
		do("POST", "/login", `{"password":"x"}`, nil)
	}
	if c := do("POST", "/login", `{"password":"carotte"}`, nil).Code; c != 429 {
		t.Error("guessing is free", c)
	}
	if c := do("GET", "/api/status", "", with(cookie.Value)).Code; c != 200 {
		t.Error("someone else's guesses close the owner's pass", c)
	}
	s.password = "navet"
	if c := do("GET", "/api/status", "", with(cookie.Value)).Code; c != 401 {
		t.Error("the pass outlives the password", c)
	}
}

func TestEvents(t *testing.T) {
	s, _ := withRabbit(t)
	web := httptest.NewServer(s.routes())
	defer web.Close()
	res, err := http.Get(web.URL + "/api/events")
	if err != nil {
		t.Fatal(err)
	}
	defer res.Body.Close()
	in := bufio.NewReader(res.Body)
	next := func(event string) string {
		t.Helper()
		for {
			line, err := in.ReadString('\n')
			if err != nil {
				t.Fatal(err)
			}
			if line == "event: "+event+"\n" {
				data, _ := in.ReadString('\n')
				return strings.TrimPrefix(data, "data: ")
			}
		}
	}
	next("hello")
	if err := s.do(testMAC, Action{Type: "chor", Value: "10,0,led,1,0,0,255"}); err != nil {
		t.Fatal(err)
	}
	var show Show
	if err := json.Unmarshal([]byte(next("show")), &show); err != nil || show.Kind != "chor" || show.MAC != testMAC || len(show.Chor) == 0 {
		t.Fatal(show, err)
	}
	s.note(testMAC, "on", "x")
	next("status")
}

func TestSite(t *testing.T) {
	h := testServer(t).routes()
	get := func(path, tag string) *httptest.ResponseRecorder {
		r := httptest.NewRequest("GET", path, nil)
		r.Header.Set("If-None-Match", tag)
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	w := get("/", "")
	if w.Code != 200 || w.Header().Get("Content-Security-Policy") == "" {
		t.Fatal(w.Code)
	}
	if c := get("/", w.Header().Get("ETag")).Code; c != 304 {
		t.Error("the page is sent again unchanged", c)
	}
	for _, path := range []string{"/assets/", "/assets/none.js", "/assets/../login.html", "/assets/%2e%2e/login.html"} {
		if c := get(path, "").Code; c == 200 {
			t.Errorf("%s: %d", path, c)
		}
	}
	// every file a page, a style sheet or a module names is there
	for _, page := range []string{"index.html", "login.html"} {
		raw, _ := os.ReadFile("web/" + page)
		for _, part := range strings.Split(string(raw), `"assets/`)[1:] {
			name, _, _ := strings.Cut(part, `"`)
			name, _, _ = strings.Cut(name, "#")
			if get("/assets/"+name, "").Code != 200 {
				t.Errorf("%s names %s, which is not there", page, name)
			}
		}
	}
}

func TestWavLength(t *testing.T) {
	if got := wavLength(wavFile(make([]byte, 44100), 22050, 1)); got != 1000 {
		t.Fatal(got)
	}
	if wavLength([]byte("RIFF")) != 0 {
		t.Fatal("not a WAV")
	}
}
