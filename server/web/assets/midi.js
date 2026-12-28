// Plays Violet's little MIDI jingles in this browser, to know them before
// sending them to the rabbit.
let audio, nodes = []

export async function jingle(name) {
  const r = await fetch(`sounds/${encodeURIComponent(name)}.mid`)
  if (!r.ok) return
  audio ||= new AudioContext()
  if (audio.state === 'suspended') await audio.resume()
  nodes.forEach(n => { try { n.stop() } catch { /* already over */ } })
  nodes = []
  const start = audio.currentTime + .06
  for (const n of notes(new DataView(await r.arrayBuffer()))) ring(n, start)
}

function ring({ at, length, key, loud }, start) { // a small bell
  const t = start + at, end = t + Math.max(length, .25) + .5, gain = audio.createGain()
  gain.gain.setValueAtTime(0, t)
  gain.gain.linearRampToValueAtTime(loud * .22, t + .008)
  gain.gain.exponentialRampToValueAtTime(.0008, end)
  gain.connect(audio.destination)
  for (const [ratio, level] of [[1, 1], [2.01, .35], [4.1, .12]]) {
    const o = audio.createOscillator(), g = audio.createGain()
    o.frequency.value = 440 * 2 ** ((key - 69) / 12) * ratio
    g.gain.value = level; o.connect(g).connect(gain); o.start(t); o.stop(end); nodes.push(o)
  }
}

/** Every note of a MIDI file: when and how long in seconds, key, loudness. */
export function notes(d) {
  const division = d.getUint16(12), out = [], tempos = [{ tick: 0, us: 500000 }]
  for (let i = 14; i + 8 <= d.byteLength;) {
    const end = Math.min(i + 8 + d.getUint32(i + 4), d.byteLength), open = {}
    let status = 0, tick = 0
    i += 8
    const number = () => { let n = 0, b; do { b = d.getUint8(i++); n = n << 7 | b & 127 } while (b & 128); return n }
    while (i < end) {
      tick += number()
      if (d.getUint8(i) & 128) status = d.getUint8(i++)
      if (status === 0xff || status === 0xf0 || status === 0xf7) {
        const meta = status === 0xff ? d.getUint8(i++) : 0, n = number()
        if (meta === 0x51) tempos.push({ tick, us: d.getUint8(i) << 16 | d.getUint16(i + 1) })
        i += n
      } else {
        const kind = status >> 4, key = `${status & 15}/${d.getUint8(i)}`, a = d.getUint8(i++), b = kind === 12 || kind === 13 ? 0 : d.getUint8(i++)
        if (kind === 9 && b) (open[key] ||= []).push(out[out.push({ from: tick, to: tick, key: a, loud: b / 127 }) - 1])
        else if (kind === 8 || kind === 9) { const n = open[key]?.shift(); if (n) n.to = tick }
      }
    }
    i = end
  }
  tempos.sort((a, b) => a.tick - b.tick)
  const seconds = tick => tempos.reduce((s, t, k) => s + Math.max(0, Math.min(tick, tempos[k + 1]?.tick ?? Infinity) - t.tick) * t.us / division / 1e6, 0)
  return out.map(n => ({ at: seconds(n.from), length: seconds(n.to) - seconds(n.from), key: n.key, loud: n.loud }))
}
