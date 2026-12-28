package main

import (
	"bytes"
	"crypto/ed25519"
	"encoding/binary"
	"hash/crc32"
	"net/http/httptest"
	"os"
	"testing"
)

func signedSlot(version uint32) []byte {
	b := make([]byte, 400+signature)
	le := binary.LittleEndian
	le.PutUint32(b, slotMagic)
	le.PutUint32(b[4:], 400)
	le.PutUint32(b[12:], version)
	le.PutUint32(b[8:], crc32.ChecksumIEEE(b[12:400]))
	return b
}

func TestFirmware(t *testing.T) {
	s, _ := withRabbit(t)
	h := s.routes()
	do := func(method, path string, body []byte) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, bytes.NewReader(body)))
		return w
	}
	const order = "/api/rabbits/" + testMAC + "/firmware"
	boot := func(fw string) {
		do("GET", "/vl/bc.jsp?v=0.0.0.13&m=00:19:db:00:be:ef"+fw, nil)
		s.register(s.session(testMAC))
	}
	boot("&fw=6")
	if c := do("POST", order, nil).Code; c != 400 {
		t.Fatal("ordered with no file to give:", c)
	}
	good := signedSlot(7)
	broken := bytes.Clone(good)
	broken[100] ^= 1
	for _, bad := range [][]byte{nil, good[:200], good[:len(good)-4], broken, append(bytes.Clone(good), 0, 0, 0, 0), make([]byte, slotMax+signature+4)} {
		if c := do("PUT", "/api/firmware", bad).Code; c != 400 {
			t.Errorf("%d bytes: %d", len(bad), c)
		}
	}
	if c := do("GET", "/vl/fw/app.bin", nil).Code; c != 404 {
		t.Fatal(c)
	}
	if c := do("PUT", "/api/firmware", good).Code; c != 204 {
		t.Fatal(c)
	}
	if w := do("GET", "/vl/fw/app.bin", nil); !bytes.Equal(w.Body.Bytes(), good) || w.Header().Get("Content-Length") != "464" {
		t.Fatal(w.Code, w.Header())
	}
	if c := do("POST", order, nil).Code; c != 204 {
		t.Fatal(c)
	}
	for _, stock := range []string{"", "&fw=", "&fw=x"} {
		boot("&fw=6")
		if boot(stock); do("POST", order, nil).Code != 400 {
			t.Errorf("a stock rabbit (%q) was given the order", stock)
		}
	}
}

func TestSignedProgram(t *testing.T) {
	s := testServer(t)
	get := func(s *Server, path string) []byte {
		w := httptest.NewRecorder()
		s.routes().ServeHTTP(w, httptest.NewRequest("GET", path, nil))
		return w.Body.Bytes()
	}
	sent, key := get(s, "/vl/bc.jsp"), get(s, "/api/program.pub")
	end := len(bootcode)
	if !bytes.Equal(sent[:end], bootcode) || len(sent) != end+64 {
		t.Fatal("a stock rabbit would not find its program")
	}
	if !ed25519.Verify(key, append([]byte("NABPROG1"), sent[13:end-4]...), sent[end:]) {
		t.Fatal("bad signature")
	}
	again, err := newServer(s.file)
	if err != nil || !bytes.Equal(again.program, s.program) {
		t.Fatal("the key changed after a restart", err)
	}
	os.WriteFile(s.dir(programKeyFile), []byte("short"), 0o600)
	if _, err := newServer(s.file); err == nil {
		t.Fatal("a damaged key was accepted")
	}
}
