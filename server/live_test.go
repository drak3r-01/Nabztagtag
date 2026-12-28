package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"os/exec"
	"strings"
	"testing"
	"time"
)

// Against the real services. They can be down, so only LIVE=1 runs it.
func TestLive(t *testing.T) {
	if os.Getenv("LIVE") == "" {
		t.Skip("LIVE is not set")
	}
	say := func(name string, f func() (string, error)) {
		t.Run(name, func(t *testing.T) {
			text, err := f()
			if err != nil || text == "" {
				t.Fatalf("%q, %v", text, err)
			}
			t.Log(text)
		})
	}
	say("weather", func() (string, error) { return weatherSentence("Lyon") })
	say("air", func() (string, error) { return airSentence("Lyon") })
	say("stock", func() (string, error) { return stockSentence("^FCHI") })
	say("news", func() (string, error) { return headlines("https://www.lemonde.fr/rss/une.xml") })
	say("podcast", func() (string, error) {
		u, err := latestEpisode("https://feeds.npr.org/510289/podcast.xml")
		if err != nil {
			return "", err
		}
		body, ctype, err := resource{url: u}.open(context.Background())
		if err != nil {
			return "", err
		}
		defer body.Close()
		return http.StatusText(http.StatusOK) + " " + ctype, nil
	})
	var radios []struct{ Name, URL string }
	list, _ := os.ReadFile("web/assets/radios.json")
	if err := json.Unmarshal(list, &radios); err != nil {
		t.Fatal(err)
	}
	for _, radio := range radios {
		say(radio.Name, func() (string, error) {
			body, ctype, err := resource{url: radio.URL}.open(context.Background())
			if err != nil {
				return "", err
			}
			defer body.Close()
			if !strings.HasPrefix(ctype, "audio/mpeg") {
				return "", errors.New(ctype)
			}
			return ctype, nil
		})
	}
	if tts, asr := os.Getenv("TTS_SERVER"), os.Getenv("ASR_SERVER"); tts != "" && asr != "" {
		// What one says, the other must understand; the voice is never twice the same.
		for try := range 6 {
			say("voice", func() (string, error) {
				var wav []byte
				var err error
				for range 60 { // the models are being downloaded
					if wav, err = wyomingSpeak(tts, "Quelle est la météo aujourd'hui ?"); err == nil {
						break
					}
					time.Sleep(3 * time.Second)
				}
				if err != nil {
					return "", err
				}
				cmd := exec.Command("ffmpeg", "-loglevel", "error", "-i", "-", "-f", "s16le", "-ac", "1", "-ar", "8000", "-")
				cmd.Stdin = strings.NewReader(string(wav))
				pcm, err := cmd.Output()
				if err != nil {
					return "", err
				}
				var text string
				for range 60 {
					if text, err = wyomingListen(asr, pcm); err == nil {
						break
					}
					time.Sleep(3 * time.Second)
				}
				if a, ok := understand(text, nil); err == nil && (!ok || a.Type != "weather") {
					err = fmt.Errorf("try %d was understood as %+v", try, a)
				}
				return text, err
			})
		}
	}
}
