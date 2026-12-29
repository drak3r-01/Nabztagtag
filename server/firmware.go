package main

import (
	"bytes"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/binary"
	"errors"
	"hash/crc32"
	"io"
	"io/fs"
	"net/http"
	"os"
	"regexp"
	"slices"
	"strconv"
	"time"
)

// Our own firmware: one signed file, which its rescue program downloads,
// checks and writes. The layout is firmware/boot/slots.h, then the signature.
const (
	firmwareFile = "firmware.bin"
	slotMagic    = 0x3142414E
	slotHeader   = 44
	slotMax      = 0x1F000 - 0x0E000
	signature    = 64
)

var reVersion = regexp.MustCompile(`^\d{1,10}$`)

// slotVersion refuses what the rescue would refuse, but for the signature: only
// the rabbit has the public key.
func slotVersion(file []byte) (string, error) {
	n := len(file) - signature
	if n <= slotHeader || n > slotMax || n%4 != 0 {
		return "", errors.New("ce n'est pas un firmware signé pour le lapin (taille)")
	}
	le := binary.LittleEndian
	if le.Uint32(file) != slotMagic || int(le.Uint32(file[4:])) != n || le.Uint32(file[8:]) != crc32.ChecksumIEEE(file[12:n]) {
		return "", errors.New("ce fichier de firmware est abîmé, ou n'est pas pour le lapin")
	}
	return strconv.FormatUint(uint64(le.Uint32(file[12:])), 10), nil
}

func (s *Server) firmware() (file []byte, version string, err error) {
	if file, err = os.ReadFile(s.dir(firmwareFile)); err != nil {
		return nil, "", errors.New("aucun firmware sur le serveur")
	}
	version, err = slotVersion(file)
	return file, version, err
}

func (s *Server) handleFirmware(w http.ResponseWriter, r *http.Request) {
	file, _, err := s.firmware()
	if err != nil {
		http.Error(w, err.Error(), http.StatusNotFound)
		return
	}
	serve(w, "application/octet-stream", file)
}

func (s *Server) handleKeepFirmware(w http.ResponseWriter, r *http.Request) {
	file, err := io.ReadAll(http.MaxBytesReader(w, r.Body, slotMax+signature))
	if err == nil {
		_, err = slotVersion(file)
	}
	if err == nil {
		err = keep(s.dir(firmwareFile), bytes.NewReader(file))
		s.changed()
	}
	reply(w, err)
}

// started remembers what a rabbit said of its firmware; a stock one says nothing.
func (s *Server) started(mac, version string) {
	if mac == "" {
		return
	}
	if !reVersion.MatchString(version) {
		version = ""
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.booted) < 1000 { // anyone on the network can ask
		s.booted[mac] = version
	}
}

func (s *Server) updateFirmware(mac string) error {
	x := s.session(mac)
	if x == nil {
		return errOffline
	}
	if r, _ := s.rabbit(mac); r.Firmware == "" {
		return errors.New("ce lapin a son firmware d'origine, il ne se met pas à jour à distance")
	}
	// Without a file the rabbit would wait in its rescue until unplugged.
	_, version, err := s.firmware()
	if err != nil {
		return err
	}
	x.mu.Lock()
	program := x.fields["bytecode_revision"]
	x.mu.Unlock()
	if program != "" && program != bytecodeRevision {
		return errors.New("débranchez et rebranchez d'abord le lapin, son programme n'est pas à jour")
	}
	if err := x.push("urgent", time.Minute, block{blockUpdate, nil}); err != nil {
		return err
	}
	s.note(mac, "firmware", "Mise à jour vers le firmware %s demandée", version)
	return nil
}

const programKeyFile = "program.key"

// signProgram adds what our firmware asks of the program it downloads: a
// signature by this server's own key. A stock rabbit stops reading at "Mind".
func (s *Server) signProgram() error {
	path := s.dir(programKeyFile)
	seed, err := os.ReadFile(path)
	if errors.Is(err, fs.ErrNotExist) {
		seed = make([]byte, ed25519.SeedSize)
		rand.Read(seed)
		err = keep(path, bytes.NewReader(seed))
	}
	if err != nil {
		return err
	}
	if len(seed) != ed25519.SeedSize { // a new one would lock out the rabbits built for it
		return errors.New(path + " is damaged, restore it from a copy")
	}
	key := ed25519.NewKeyFromSeed(seed)
	program := bootcode[len("amber")+8 : len(bootcode)-len("Mind")]
	s.program = slices.Concat(bootcode, ed25519.Sign(key, slices.Concat([]byte("NABPROG1"), program)))
	s.programKey = key.Public().(ed25519.PublicKey)
	s.secret = seed
	return nil
}
