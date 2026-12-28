// The rabbit on its shelf, in front of a sky that follows the hour and the
// weather. There is one, and it moves to the page that shows it.
import { el, icon, button, api, toast } from './ui.js'
import { store, rabbit, settings, unread, path, act, onShow, load } from './store.js'
import { Rabbit, readChor } from './rabbit.js'

export const SKIES = [['sun', 'soleil'], ['cloud', 'nuages'], ['cloud-fog', 'brouillard'], ['cloud-rain', 'pluie'], ['cloud-snow', 'neige'], ['cloud-lightning', 'orage']]

// hour: high sky, low sky, shelf, how dark it is
const HOURS = [[0, '#17153a', '#322a63', '#2a2140', 1], [5.5, '#2b2558', '#6a4a86', '#3d2d52', .85], [7.5, '#8fb3dd', '#ffc9a3', '#c99a83', .15],
  [10, '#6db9e8', '#c9e9f6', '#e2cdb8', 0], [17, '#74b6e2', '#dcebee', '#e2cdb8', 0], [19.5, '#6d6bb0', '#ff9f80', '#a9707c', .35], [22, '#1f1b48', '#47367a', '#33274c', .95], [24, '#17153a', '#322a63', '#2a2140', 1]]
const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16))
function skyAt(hour) {
  const k = HOURS.findIndex(h => h[0] > hour), a = HOURS[k - 1], b = HOURS[k], f = (hour - a[0]) / (b[0] - a[0])
  const mix = i => hex(a[i]).map((v, j) => Math.round(v + (hex(b[i])[j] - v) * f))
  return { high: mix(1), low: mix(2), shelf: mix(3), night: a[4] + (b[4] - a[4]) * f }
}

let node, model, bubble, timer
export const theRabbit = () => model

export function stage() {
  if (node) return node
  const canvas = el('canvas', { role: 'img', tabIndex: 0 })
  bubble = el('div.bubble', { hidden: true })
  node = el('div.stage', el('div.sky', el('i.disc'), el('i.cloud'), el('i.cloud.b'), el('div.drops', Array.from({ length: 26 }, (_, i) => el('i', { vars: { x: (i * 37 % 100) + '%', d: (i * 53 % 100) / -40 + 's', s: .7 + (i * 29 % 60) / 100 } })))), canvas, bubble, el('div.stage-top'), el('div.stage-bottom'))
  model = new Rabbit(canvas, {
    onEars: async (left, right) => { if (rabbit()) { await api(path('/ears'), 'POST', { left, right }, rabbit().online ? 'Oreilles déplacées' : 'Il les bougera à son retour'); load() } },
    onHead: () => rabbit()?.online && act(unread() ? { type: 'messages' } : settings().click, 'Clic sur la tête'),
  })
  canvas.onkeydown = e => {
    const a = settings()?.ambient || {}, step = { ArrowUp: -1, ArrowDown: 1 }[e.key]
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); model.pressHead(); model.onHead() }
    else if (step) { e.preventDefault(); const l = Math.min(16, Math.max(0, (a[4] ?? 0) + step)), r = Math.min(16, Math.max(0, (a[5] ?? 0) + step)); model.setEars(l, r); model.onEars(l, r) }
  }
  onShow(show)
  setInterval(drawSky, 60000)
  return node
}

function say(text, ms) {
  clearTimeout(timer)
  bubble.textContent = text.length > 170 ? text.slice(0, 168) + '…' : text
  bubble.hidden = false
  timer = setTimeout(() => bubble.hidden = true, Math.min(Math.max(ms, 2500), 20000))
}

function show(s) {
  if (s.mac !== store.mac) return
  if (s.kind === 'say') { model.talk(s.ms || 2000); say(s.text, s.ms) }
  else if (s.kind === 'chor') model.dance(readChor(Uint8Array.from(atob(s.chor), c => c.charCodeAt(0))))
  else if (s.kind === 'jingle') { model.talk(1800); say('♪', 1800) }
  else if (s.kind === 'click') model.pressHead()
  else if (s.kind === 'stop') { model.stop(); bubble.hidden = true }
}

function drawSky() {
  const now = new Date(), s = skyAt(now.getHours() + now.getMinutes() / 60), sky = rabbit()?.sky
  const grey = [0, .25, .6, .6, .4, .75][sky?.now ?? 0], dull = c => c.map(v => Math.round(v + ((c[0] + c[1] + c[2]) / 3 * (1 - grey * .25) - v) * grey))
  const css = c => `rgb(${c.join(' ')})`
  for (const [k, v] of Object.entries({ high: css(dull(s.high)), low: css(dull(s.low)), shelf: css(dull(s.shelf)) })) node.style.setProperty('--' + k, v)
  node.dataset.sky = sky?.now ?? 0
  node.classList.toggle('night', s.night > .5)
  model.set({ night: s.night, sky: dull(s.high).map(v => v / 255), ground: dull(s.shelf).map(v => v / 255) })
}

export function updateStage() {
  if (!node) return
  const r = rabbit(), s = r?.settings
  drawSky()
  model.set({ ambient: s?.ambient || {}, unread: s ? unread() : 0, online: !!r?.online && store.online, asleep: !s || s.asleep || !r.online })
  if (s) model.setEars(s.ambient?.[4] ?? 0, s.ambient?.[5] ?? 0)
  node.querySelector('canvas').ariaLabel = !s ? 'Un lapin endormi' : `${s.name}, ${!r.online ? 'déconnecté' : s.asleep ? 'endormi' : 'éveillé'}. Oreille gauche ${s.ambient?.[4] ?? 0} sur 16, oreille droite ${s.ambient?.[5] ?? 0} sur 16. Entrée pour cliquer sur sa tête, flèches pour bouger les oreilles.`
}
