import { el, icon, button, iconButton, field, select, dialog, api, toast, listen, time, day, $ } from './ui.js'
import { store, rabbit, settings, unread, path, act, save, load } from './store.js'
import { actionForm, describe, iconOf } from './actions.js'
import { stage, SKIES } from './stage.js'
import { eventLine } from './page-journal.js'
import { nextRuns } from './page-schedule.js'

const DEFAULTS = [
  { name: "L’heure", action: { type: 'time' } }, { name: 'La météo', action: { type: 'weather' } }, { name: 'Une surprise', action: { type: 'surprise' } },
  { name: 'Danser', action: { type: 'dance' } }, { name: 'Oracle', action: { type: 'oracle' } }, { name: 'FIP, une heure', action: { type: 'play', value: 'https://icecast.radiofrance.fr/fip-midfi.mp3', minutes: 60 } },
]
export const shortcuts = () => settings().shortcuts ?? DEFAULTS
const LIGHTS = [
  [1, 'cloud', 'Météo', SKIES.map(s => s[1])], [2, 'trending-up', 'Bourse', ['forte baisse', 'baisse', 'légère baisse', 'stable', 'légère hausse', 'hausse', 'forte hausse']],
  [3, 'traffic-cone', 'Trafic', ['fluide', 'presque fluide', 'un peu chargé', 'chargé', 'dense', 'très dense', 'bouché']], [6, 'mail', 'Courrier', ['aucun', '1 mail', '2 mails', '3 et plus']],
  [7, 'wind', 'Air', ['très bon', 'très bon', 'bon', 'bon', 'moyen', 'moyen', 'dégradé', 'dégradé', 'mauvais', 'mauvais', 'très mauvais']],
]
const BASES = [['#1b1622', 'éteint'], ['#2f5bff', 'bleu'], ['#28c840', 'vert'], ['#2bd4e8', 'cyan'], ['#ff3b30', 'rouge'], ['#c33bff', 'violet'], ['#ffd02b', 'jaune'], ['#ffffff', 'blanc']]
const TAICHI = [[0, 'Jamais'], [40, 'Parfois'], [80, 'Normal'], [255, 'Souvent']]

const recent = () => { try { return JSON.parse(localStorage.phrases) } catch { return [] } }

export function home(root) {
  const text = el('textarea', { rows: 2, maxLength: 2000, placeholder: 'Le dîner est prêt !', 'aria-label': 'Texte à dire' })
  const phrases = el('div.chips')
  const drawPhrases = () => phrases.replaceChildren(...recent().map(p => el('button.chip', { type: 'button', onclick: () => { text.value = p; text.focus() } }, p.length > 34 ? p.slice(0, 33) + '…' : p)))
  const say = async () => {
    const t = text.value.trim()
    if (!t) return text.focus()
    if (!await act({ type: 'say', value: t }, 'Il le dit')) return
    localStorage.phrases = JSON.stringify([t, ...recent().filter(p => p !== t)].slice(0, 4))
    text.value = ''; drawPhrases()
  }
  text.onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) say() }
  const hear = button('Écouter ici', 'headphones', async () => {
    if (!text.value.trim()) return text.focus()
    const r = await api(path('/preview'), 'POST', { text: text.value })
    if (r) listen(URL.createObjectURL(await r.blob()))
  })
  drawPhrases()

  const tiles = el('div.shortcuts'), next = el('div'), lights = el('div.lights'), news = el('ul.feed')
  const scene = stage()
  scene.className = 'stage hero'
  root.append(el('div.home',
    scene,
    el('div.stack',
      el('section.card.say', el('h2', 'Faites-le parler'), text, phrases, el('div.row', hear, el('span.grow'), button('Dire', 'send', say, 'main'))),
      el('section.card', el('header', el('h2', 'Raccourcis'), iconButton('Modifier les raccourcis', 'pencil', () => editShortcuts())), tiles, button('Autre chose…', 'command', anything, 'quiet'))),
    el('section.card', el('header', el('h2', 'À venir'), el('a.more', { href: '#/programme' }, 'Programme')), next),
    el('section.card', el('header', el('h2', 'Ses lumières')), lights),
    el('section.card', el('header', el('h2', 'Dernières nouvelles'), el('a.more', { href: '#/journal' }, 'Journal')), news)))

  let last = {}
  const changed = (k, v) => { const j = JSON.stringify(v); return last[k] === j ? false : (last[k] = j, true) }
  return () => {
    const r = rabbit(), s = r.settings, waiting = unread(), sky = r.sky
    if (changed('top', [s.name, r.online, store.online, s.asleep, r.playing, sky])) $('.stage-top', scene).replaceChildren(
      el('div', el('h1', s.name), el('p.state', { class: !r.online || !store.online ? 'off' : s.asleep ? 'asleep' : 'on' }, el('i'), !store.online ? 'Serveur injoignable' : !r.online ? 'Déconnecté' : s.asleep ? 'Il dort' : r.playing ? 'Il joue' : 'Éveillé')),
      sky ? el('div.weather', icon(SKIES[sky.now][0]), el('div', el('b', Math.round(sky.temp) + '°'), el('small', `${sky.city}, ${Math.round(sky.days[0].min)}° à ${Math.round(sky.days[0].max)}°`), sky.days[1] && el('small', `Demain ${SKIES[sky.days[1].sky][1]}, ${Math.round(sky.days[1].max)}°`)))
        : el('a.weather', { href: '#/reglages' }, icon('sun'), el('small', 'Choisir une ville')))
    if (changed('bottom', [r.online, s.asleep, r.playing, waiting, r.playing && r.last])) $('.stage-bottom', scene).replaceChildren(
      ...[r.playing && el('div.now', el('i.bars', el('i'), el('i'), el('i')), el('span', r.last ? describe(r.last.action) : 'Un son'), button('Arrêter', 'circle-stop', () => act({ type: 'stop' }, 'Arrêté'), 'glass')),
        waiting > 0 && button(waiting > 1 ? `Lire ses ${waiting} messages` : 'Lire son message', 'message-circle', () => act({ type: 'messages' }, 'Il les lit'), 'glass'),
        button(s.asleep ? 'Réveiller' : 'Endormir', s.asleep ? 'sun' : 'moon', () => act({ type: s.asleep ? 'wake' : 'sleep' }, s.asleep ? 'Bonjour !' : 'Bonne nuit'), 'glass')].filter(Boolean))
    if (changed('tiles', shortcuts())) tiles.replaceChildren(...shortcuts().map(c => {
      const b = el('button.shortcut', { type: 'button', title: describe(c.action), onclick: async () => { b.classList.add('sent'); await act(c.action, c.name); setTimeout(() => b.classList.remove('sent'), 500) } }, icon(c.icon || iconOf(c.action)), el('span', c.name))
      return b
    }))
    const runs = nextRuns(s.schedule || [], 4)
    if (changed('next', runs)) next.replaceChildren(runs.length ? el('ol.next', runs.map(n => el('li', el('time', time(n.at)), icon(iconOf(n.entry.action)), el('span', describe(n.entry.action), el('small', day(n.at) === "Aujourd’hui" ? '' : new Date(n.at).toLocaleDateString('fr-FR', { weekday: 'long' }))))))
      : el('div.empty', icon('calendar-clock'), el('p', 'Rien de prévu. Un réveil, peut-être ?'), el('a.btn', { href: '#/programme' }, 'Ajouter')))
    if (changed('lights', s.ambient) && !lights.contains(document.activeElement)) lights.replaceChildren(...drawLights(s.ambient || {}))
    if (changed('news', store.status.events.slice(0, 6))) news.replaceChildren(...store.status.events.slice(0, 6).map(e => eventLine(e)))
  }
}

function drawLights(a) {
  const set = async (svc, v) => { await api(path('/ambient'), 'POST', { [svc]: +v }, 'Affiché'); load() }
  return [
    ...LIGHTS.map(([svc, ico, name, values]) => el('label.light', icon(ico), el('span', name), select([[-1, 'rien'], ...values.map((v, i) => [i, v])], a[svc] ?? -1, { onchange: e => { e.target.blur(); set(svc, e.target.value) } }))),
    el('div.light', icon('lightbulb'), el('span', 'Socle'), el('div.swatches', BASES.map(([c, name], i) => el('button', { type: 'button', title: name, 'aria-label': 'Socle ' + name, 'aria-pressed': String((a[9] ?? 5) === i), vars: { c }, onclick: () => set(9, i) })))),
    el('label.light', icon('leaf'), el('span', 'Taï-chi'), select(TAICHI, a[14] ?? 0, { onchange: e => { e.target.blur(); set(14, e.target.value) } })),
  ]
}

export async function anything() {
  const form = actionForm({})
  dialog({ title: 'Que doit-il faire ?', ico: 'command', body: form, ok: 'Lancer', cancel: 'Fermer', wide: true, onOk: () => { const m = form.missing(); if (m) { toast(m, 'bad'); return false } return act(form.read()) } })
}

function editShortcuts() {
  const list = structuredClone(shortcuts()), box = el('div.edit-list')
  const draw = () => box.replaceChildren(...list.map((c, i) => el('div.line', icon(c.icon || iconOf(c.action)), el('div.grow', el('b', c.name), el('small', describe(c.action))),
    i > 0 && iconButton('Monter', 'undo-2', () => { list.splice(i - 1, 0, list.splice(i, 1)[0]); draw() }, 'up'),
    iconButton('Modifier', 'pencil', () => edit(c, x => { list[i] = x; draw() })), iconButton('Retirer', 'trash-2', () => { list.splice(i, 1); draw() }))))
  const edit = (c, done) => {
    const name = el('input', { value: c?.name || '', required: true, maxLength: 30, placeholder: 'Bonne nuit les enfants' }), form = actionForm(c?.action)
    dialog({ title: c ? 'Modifier le raccourci' : 'Nouveau raccourci', ico: 'zap', wide: true, body: [field('Nom', name), form], ok: 'Valider', onOk() { const m = form.missing(); if (m) { toast(m, 'bad'); return false } done({ name: name.value.trim(), action: form.read() }); return true } })
  }
  draw()
  dialog({ title: 'Vos raccourcis', ico: 'zap', body: box, extra: button('Ajouter', 'plus', () => edit(null, x => { list.push(x); draw() })), onOk: () => save({ shortcuts: list }) })
}
