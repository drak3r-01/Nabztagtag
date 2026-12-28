package main

import (
	"bytes"
	"encoding/binary"
	"math/rand/v2"
	"sort"
	"strings"
)

// Violet's binary frames, sent base64-encoded inside XMPP stanzas:
// 0x7F, then {type, length (3 bytes), data} per block, then 0xFF.
const (
	blockAmbient = 0x04
	blockProgram = 0x0A
	blockSleep   = 0x0B
	blockUpdate  = 0x0E // ours: fetch the new firmware, ignored by a stock one
)

// Services of the ambient block. The value picks an animation, so it must stay
// inside the rabbit's own table: past its end the 2006 code reads garbage.
const (
	svcRemove   = 0
	svcWeather  = 1
	svcStock    = 2
	svcTraffic  = 3
	svcEarLeft  = 4
	svcEarRight = 5
	svcMail     = 6
	svcAir      = 7
	svcMessages = 8
	svcBase     = 9
	svcTaichi   = 14
)

var ambientMax = map[int]int{
	svcWeather: 5, svcStock: 6, svcTraffic: 6, svcMail: 3, svcAir: 10,
	svcMessages: 2, svcBase: 7, svcTaichi: 255, svcEarLeft: earMax, svcEarRight: earMax,
}

const earMax = 16

type block struct {
	kind byte
	data []byte
}

func frame(blocks ...block) []byte {
	out := []byte{0x7F}
	for _, b := range blocks {
		n := len(b.data)
		out = append(out, b.kind, byte(n>>16), byte(n>>8), byte(n))
		out = append(out, b.data...)
	}
	return append(out, 0xFF)
}

func ambientBlock(values map[int]int) block {
	keys := make([]int, 0, len(values))
	for k := range values {
		keys = append(keys, k)
	}
	sort.Ints(keys)
	data := []byte{0x7F, 0xFF, 0xFF, 0xFE} // "new format" marker
	for _, k := range keys {
		if v := values[k]; v < 0 {
			data = append(data, svcRemove, byte(k))
		} else {
			data = append(data, byte(k), byte(v))
		}
	}
	return block{blockAmbient, data}
}

func sleepBlock(asleep bool) block {
	if asleep {
		return block{blockSleep, []byte{1}}
	}
	return block{blockSleep, []byte{0}}
}

// programBlock scrambles a program (one "KEY value" command per line) the way
// the bytecode's uncrypt(val, 1, nil, 0x47, 47) undoes it: each byte is
// multiplied by the inverse mod 256 of 2*previous+1.
func programBlock(lines ...string) block {
	text := strings.Join(lines, "\n") + "\n"
	out := make([]byte, 1, len(text)+1)
	key := byte(0x47)
	for i := 0; i < len(text); i++ {
		out = append(out, inverse(key)*text[i]+47)
		key = 2*text[i] + 1
	}
	return block{blockProgram, out}
}

// inverse of an odd number mod 256, by Newton's iteration.
func inverse(a byte) byte {
	x := a
	for range 3 {
		x *= 2 - a*x
	}
	return x
}

// A choreography file: ears and lights over time.
type chor struct {
	body []byte
	last int
}

func newChor(tempoMS int) *chor {
	return &chor{body: []byte{0, 1, byte(min(max(tempoMS/10, 1), 255))}}
}

func (c *chor) at(tick int, cmd ...byte) *chor {
	c.body = append(append(c.body, byte(min(max(tick-c.last, 0), 255))), cmd...)
	c.last = tick
	return c
}

func (c *chor) led(tick int, led byte, rgb [3]byte) *chor {
	return c.at(tick, 7, led, rgb[0], rgb[1], rgb[2], 0, 0)
}

func (c *chor) ear(tick int, ear, position, direction byte) *chor {
	return c.at(tick, 8, ear, position, direction)
}

func (c *chor) bytes() []byte {
	var b bytes.Buffer
	binary.Write(&b, binary.BigEndian, uint32(len(c.body)))
	b.Write(c.body)
	b.Write(make([]byte, 4))
	return b.Bytes()
}

func randomDance() []byte {
	c := newChor(100)
	for t := 0; t < 80; t += 4 {
		for led := range byte(5) {
			c.led(t, led, [3]byte{byte(rand.IntN(2) * 255), byte(rand.IntN(2) * 255), byte(rand.IntN(2) * 255)})
		}
		if t%16 == 0 {
			c.ear(t, 0, byte(rand.IntN(earMax)), byte(rand.IntN(2)))
			c.ear(t, 1, byte(rand.IntN(earMax)), byte(rand.IntN(2)))
		}
	}
	for led := range byte(5) {
		c.led(80, led, [3]byte{})
	}
	c.ear(80, 0, 0, 0)
	c.ear(80, 1, 0, 0)
	return c.bytes()
}
