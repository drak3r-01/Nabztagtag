package main

import (
	"errors"
	"fmt"
	"math/rand/v2"
	"net/url"
	"slices"
	"strconv"
	"strings"
	"time"
)

func pick[T any](list []T) T { return list[rand.IntN(len(list))] }

// The rabbit's moods, in place of Violet's lost recordings.
var surprises = []string{
	"J'ai faim. Quelqu'un a vu ma carotte ?",
	"Je m'ennuie un peu. Et vous ?",
	"Si je pouvais sauter, je serais déjà loin.",
	"J'ai rêvé que j'étais un grille-pain. C'était chaud.",
	"Mes oreilles me disent qu'il se passe quelque chose.",
	"Chut. J'écoute le silence.",
	"Un, deux, trois, soleil !",
	"Je suis né en deux mille six. Je me sens encore tout jeune.",
	"Et si on dansait ?",
	"Je connais un secret, mais je ne le dirai pas.",
	"Vous avez bu assez d'eau aujourd'hui ?",
	"Tenez-vous droit. Moi, je n'ai pas le choix.",
	"Je vous regarde. Enfin, j'essaie.",
	"Atchoum. Pardon, un courant d'air dans l'oreille gauche.",
	"La vie est belle, vue d'une étagère.",
}

var oracle = []string{
	"Oui, sans aucun doute.", "Non, et tu le savais déjà.", "Demande-moi demain.", "Mes oreilles disent oui.",
	"Mes oreilles disent non.", "Seulement si tu manges une carotte.", "C'est bien parti.", "Je n'y compterais pas trop.",
	"La réponse est en toi. Cherche bien.", "Très probable.", "Le brouillard est trop épais, recommence.", "Fonce !",
}

// sentence makes what the talking actions say; empty when there is nothing new.
func (s *Server) sentence(mac string, r Rabbit, a Action) (string, error) {
	now := time.Now()
	switch a.Type {
	case "time":
		return timeSentence(now), nil
	case "weather":
		return weatherSentence(r.City)
	case "air":
		return airSentence(r.City)
	case "news":
		return headlines(a.Value)
	case "freshnews":
		return s.freshHeadlines(mac, r, a.Value)
	case "mail":
		n, err := unread(r.Mail)
		if err != nil {
			return "", err
		}
		return fmt.Sprintf("Vous avez %s non %s.", plural(n, "courrier"), agree(n, "lu")), nil
	case "stock":
		return stockSentence(r.Stock)
	case "surprise":
		return pick(slices.Concat(surprises, r.Sayings)), nil
	case "oracle":
		return pick(oracle), nil
	case "dice":
		n, _ := strconv.Atoi(a.Value)
		text := ""
		for range min(max(n, 1), 6) {
			text += strconv.Itoa(1+rand.IntN(6)) + ". "
		}
		return text, nil
	case "chrono", "counter", "remember":
		return s.count(mac, a, now), nil
	case "summary":
		return s.summary(mac, r), nil
	}
	return "", fmt.Errorf("action inconnue : %q", a.Type)
}

func agree(n int, word string) string {
	if n > 1 {
		return word + "s"
	}
	return word
}

func plural(n int, word string) string {
	if n == 0 {
		return "aucun " + word
	}
	return fmt.Sprintf("%d %s", n, agree(n, word))
}

// count is Violet's three Ztamp applications that remember: a stopwatch, a
// counter, and "when did I last". Value names what is counted.
func (s *Server) count(mac string, a Action, now time.Time) (text string) {
	key := a.Type + " " + a.Value
	s.change(mac, func(r *Rabbit) {
		c := r.Counters[key]
		switch a.Type {
		case "chrono":
			if c.At.IsZero() {
				text = "Top chrono !"
				c.At = now
			} else {
				text = duration(now.Sub(c.At)) + "."
				c = count{}
			}
		case "counter":
			c = count{c.N + 1, now}
			text = strings.TrimSpace(fmt.Sprintf("%s : %d.", a.Value, c.N))
		case "remember":
			text = a.Value + ". "
			if c.At.IsZero() {
				text += "C'est la première fois."
			} else {
				text += "La dernière fois, c'était " + ago(c.At, now) + "."
			}
			c = count{c.N + 1, now}
		}
		put(&r.Counters, key, c)
	})
	return text
}

func duration(d time.Duration) string {
	h, m, sec := int(d.Hours()), int(d.Minutes())%60, int(d.Seconds())%60
	var parts []string
	for _, p := range []struct {
		n    int
		word string
	}{{h, "heure"}, {m, "minute"}, {sec, "seconde"}} {
		if p.n > 0 {
			parts = append(parts, fmt.Sprintf("%d %s", p.n, agree(p.n, p.word)))
		}
	}
	if len(parts) == 0 {
		return "moins d'une seconde"
	}
	return strings.Join(parts, " ")
}

var (
	weekdays = []string{"dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"}
	months   = []string{"janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"}
)

func ago(t, now time.Time) string {
	t = t.In(now.Location())
	clock := fmt.Sprintf(" à %d heures %d", t.Hour(), t.Minute())
	midnight := time.Date(now.Year(), now.Month(), now.Day(), 0, 0, 0, 0, now.Location())
	switch d := now.Sub(t); {
	case d < time.Minute:
		return "à l'instant"
	case d < 12*time.Hour:
		return "il y a " + duration(d.Truncate(time.Minute))
	case !t.Before(midnight):
		return "aujourd'hui" + clock
	case !t.Before(midnight.AddDate(0, 0, -1)):
		return "hier" + clock
	case !t.Before(midnight.AddDate(0, 0, -6)):
		return weekdays[t.Weekday()] + clock
	}
	return fmt.Sprintf("le %d %s", t.Day(), months[t.Month()-1]) + clock
}

// summary is Violet's weekly "bilan"; it starts the count again.
func (s *Server) summary(mac string, r Rabbit) string {
	s.change(mac, func(r *Rabbit) { r.Stats = nil })
	total := 0
	for _, n := range r.Stats {
		total += n
	}
	heard := r.Stats["play"] + r.Stats["podcast"] + r.Stats["sound"] + r.Stats["player"]
	return fmt.Sprintf("Voici mon bilan. J'ai fait %d %s : parlé %d fois, joué %s, dansé %d fois. Et il reste %s à écouter.",
		total, agree(total, "chose"), r.Stats["say"], plural(heard, "son"), r.Stats["dance"]+r.Stats["chor"], plural(r.unread(), "message"))
}

func airSentence(city string) (string, error) {
	if city == "" {
		return "", errors.New("aucune ville réglée pour ce lapin")
	}
	aqi, err := airQuality(city)
	if err != nil {
		return "", err
	}
	// the bands of the European index
	word := "extrêmement mauvais"
	for _, b := range []struct {
		max  float64
		word string
	}{{20, "bon"}, {40, "correct"}, {60, "moyen"}, {80, "mauvais"}, {100, "très mauvais"}} {
		if aqi <= b.max {
			word = b.word
			break
		}
	}
	return fmt.Sprintf("L'air est %s aujourd'hui. Indice %d.", word, int(aqi)), nil
}

// --- the stock exchange, from Yahoo Finance: free, but not an official API ---

var stockURL = "https://query1.finance.yahoo.com/v8/finance/chart/"

// stock gives a symbol's name and its change today, in percent.
func stock(symbol string) (name string, percent float64, err error) {
	if symbol == "" {
		return "", 0, errors.New("aucune valeur boursière réglée")
	}
	var r struct {
		Chart struct {
			Result []struct {
				Meta struct {
					Name   string  `json:"shortName"`
					Price  float64 `json:"regularMarketPrice"`
					Before float64 `json:"chartPreviousClose"`
				} `json:"meta"`
			} `json:"result"`
		} `json:"chart"`
	}
	if err := getJSON(stockURL+url.PathEscape(symbol), url.Values{"range": {"1d"}, "interval": {"1d"}}, &r); err != nil {
		return "", 0, err
	}
	if len(r.Chart.Result) == 0 || r.Chart.Result[0].Meta.Before == 0 {
		return "", 0, fmt.Errorf("valeur inconnue : %q", symbol)
	}
	m := r.Chart.Result[0].Meta
	if m.Name == "" {
		m.Name = symbol
	}
	return m.Name, (m.Price/m.Before - 1) * 100, nil
}

// trend is one of the seven lights, from a sharp fall to a sharp rise.
func trend(percent float64) int {
	for i, limit := range []float64{-2, -1, -0.2, 0.2, 1, 2} {
		if percent < limit {
			return i
		}
	}
	return 6
}

func (s *Server) checkStock(mac string, r Rabbit) {
	_, percent, err := stock(r.Stock)
	s.show(mac, svcStock, trend(percent), err)
}

func stockSentence(symbol string) (string, error) {
	name, percent, err := stock(symbol)
	if err != nil {
		return "", err
	}
	way := "est stable"
	if t := trend(percent); t != 3 {
		way = map[bool]string{true: "monte de ", false: "baisse de "}[t > 3] +
			strings.Replace(strconv.FormatFloat(max(percent, -percent), 'f', 1, 64), ".", " virgule ", 1) + " pour cent"
	}
	return name + " " + way + ".", nil
}

// --- voice commands ---

var plain = strings.NewReplacer("é", "e", "è", "e", "ê", "e", "à", "a", "â", "a", "î", "i", "ï", "i", "ô", "o", "û", "u", "ù", "u", "ç", "c", "’", " ", "'", " ", "-", " ")

// The first group with a word in the sentence wins.
var orders = []struct {
	words  []string
	action Action
}{
	{[]string{"stop", "arrete", "tais toi", "silence"}, Action{Type: "stop"}},
	{[]string{"dors", "bonne nuit", "couche"}, Action{Type: "sleep"}},
	{[]string{"meteo", "quel temps", "pluie", "parapluie"}, Action{Type: "weather"}},
	{[]string{"quelle heure", "l heure"}, Action{Type: "time"}},
	{[]string{"message"}, Action{Type: "messages"}},
	{[]string{"courrier", "mail"}, Action{Type: "mail"}},
	{[]string{"qualite de l air", "pollution"}, Action{Type: "air"}},
	{[]string{"bourse"}, Action{Type: "stock"}},
	{[]string{"danse", "tai chi"}, Action{Type: "dance"}},
	{[]string{"de a jouer", "lance le de", "lance les des", "lance un de"}, Action{Type: "dice", Value: "1"}},
	{[]string{"chrono"}, Action{Type: "chrono"}},
	{[]string{"bilan"}, Action{Type: "summary"}},
	{[]string{"est ce que", "vais je", "dois je"}, Action{Type: "oracle"}},
	{[]string{"raconte", "surprise", "ca va"}, Action{Type: "surprise"}},
}

// understand picks what a sentence asks: first a Ztamp by its name, so that
// anything given to a Ztamp also answers to the voice.
func understand(text string, tags map[string]Tag) (Action, bool) {
	clean := func(s string) string { return " " + plain.Replace(strings.ToLower(s)) + " " }
	said := clean(text)
	for _, t := range tags {
		if len(t.Name) > 2 && strings.Contains(said, strings.TrimSpace(clean(t.Name))) {
			return t.Action, true
		}
	}
	for _, o := range orders {
		for _, w := range o.words {
			if strings.Contains(said, " "+w) {
				return o.action, true
			}
		}
	}
	return Action{}, false
}

func (s *Server) obey(mac string, r Rabbit) error {
	if s.asrServer == "" {
		return errors.New("la reconnaissance vocale n'est pas installée (ASR_SERVER)")
	}
	wav, err := decodeRecording(s.recording(mac))
	if err != nil {
		return err
	}
	text, err := wyomingListen(s.asrServer, wav[44:])
	if err != nil {
		return err
	}
	s.note(mac, "voice", "Compris : « %s »", strings.TrimSpace(text))
	a, ok := understand(text, r.Tags)
	if !ok || a.Type == "voice" { // which would listen to the same words again
		return s.say(mac, "Je n'ai pas compris.")
	}
	return s.do(mac, a)
}
