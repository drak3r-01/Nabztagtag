package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"time"
)

// The Wyoming protocol, spoken by Piper (a natural voice) and Whisper (speech
// recognition): a line of JSON, then data_length bytes of JSON and
// payload_length bytes of sound.
type wyomingEvent struct {
	Type    string         `json:"type"`
	Data    map[string]any `json:"data,omitempty"`
	DataLen int            `json:"data_length,omitempty"`
	Length  int            `json:"payload_length,omitempty"`
	payload []byte
}

// wyoming sends events and hands the answers to each until it says stop.
func wyoming(addr string, send []wyomingEvent, each func(wyomingEvent) (stop bool)) error {
	conn, err := net.DialTimeout("tcp", addr, 3*time.Second)
	if err != nil {
		return err
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(time.Minute))
	out := bufio.NewWriter(conn)
	for _, e := range send {
		e.Length = len(e.payload)
		line, err := json.Marshal(e)
		if err != nil {
			return err
		}
		out.Write(append(line, '\n'))
		out.Write(e.payload)
	}
	if err := out.Flush(); err != nil {
		return err
	}
	in := bufio.NewReader(io.LimitReader(conn, 64<<20))
	for {
		line, err := in.ReadBytes('\n')
		if err != nil {
			return err
		}
		var e wyomingEvent
		if err := json.Unmarshal(line, &e); err != nil {
			return err
		}
		if e.DataLen < 0 || e.DataLen > 1<<20 || e.Length < 0 || e.Length > 16<<20 {
			return errors.New("wyoming : réponse invalide")
		}
		data := make([]byte, e.DataLen)
		if _, err := io.ReadFull(in, data); err != nil {
			return err
		}
		if len(data) > 0 {
			if err := json.Unmarshal(data, &e.Data); err != nil {
				return err
			}
		}
		e.payload = make([]byte, e.Length)
		if _, err := io.ReadFull(in, e.payload); err != nil {
			return err
		}
		if e.Type == "error" {
			return fmt.Errorf("wyoming : %v", e.Data["text"])
		}
		if each(e) {
			return nil
		}
	}
}

func wyomingSpeak(addr, text string) ([]byte, error) {
	var pcm []byte
	rate, channels := 22050, 1
	err := wyoming(addr, []wyomingEvent{{Type: "synthesize", Data: map[string]any{"text": text}}}, func(e wyomingEvent) bool {
		switch e.Type {
		case "audio-start":
			if v, ok := e.Data["rate"].(float64); ok {
				rate = int(v)
			}
			if v, ok := e.Data["channels"].(float64); ok {
				channels = int(v)
			}
		case "audio-chunk":
			pcm = append(pcm, e.payload...)
		}
		return e.Type == "audio-stop"
	})
	if err == nil && len(pcm) == 0 {
		err = errors.New("aucun son")
	}
	return wavFile(pcm, rate, channels), err
}

// wyomingListen gives the words of a recording (16-bit samples, no header).
func wyomingListen(addr string, pcm []byte) (text string, err error) {
	format := map[string]any{"rate": recordRate, "width": 2, "channels": 1}
	send := []wyomingEvent{{Type: "transcribe", Data: map[string]any{"language": "fr"}}, {Type: "audio-start", Data: format}}
	for len(pcm) > 0 {
		n := min(len(pcm), 8192)
		send = append(send, wyomingEvent{Type: "audio-chunk", Data: format, payload: pcm[:n]})
		pcm = pcm[n:]
	}
	err = wyoming(addr, append(send, wyomingEvent{Type: "audio-stop"}), func(e wyomingEvent) bool {
		if e.Type != "transcript" {
			return false
		}
		text, _ = e.Data["text"].(string)
		return true
	})
	return text, err
}
