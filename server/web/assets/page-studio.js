// Dances: a grid of time, one line per light and ear, played on the rabbit of
// the page before it goes to the real one. Kept in the text form of Violet's
// API, at ten ticks a second.
import { el, icon, button, iconButton, field, select, empty, api, ask, toast, dialog, $, $$ } from './ui.js'
import { store, act, load } from './store.js'
import { dances, bare } from './actions.js'
import { used } from './page-sounds.js'
import { stage, theRabbit } from './stage.js'

const TRACKS = [['led4', 'Nez'], ['led1', 'Ventre gauche'], ['led2', 'Ventre milieu'], ['led3', 'Ventre droite'], ['led0', 'Socle'], ['ear1', 'Oreille gauche'], ['ear0', 'Oreille droite']]
const COLORS = ['#ff0000', '#ff7a00', '#ffd000', '#28e000', '#00d8c8', '#0060ff', '#8000ff', '#ff00a0', '#ffffff', '#000000']
const EARS = [[0, 'en haut'], [45, 'un peu en avant'], [90, 'devant'], [180, 'en bas'], [270, 'derrière']]
const isEar = t => t.startsWith('ear')

const hsl = (h, l = .5) => '#' + [0, 8, 4].map(n => { const k = (n + h / 30) % 12; return Math.round(255 * (l - Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, '0') }).join('')
const MODELS = {
  'Arc-en-ciel': d => { for (let i = 0; i < 16; i++) ['led1', 'led2', 'led3', 'led0'].forEach((t, k) => d.put(t, i * 5, hsl(i * 45 + k * 40))); d.put('ear1', 0, 90); d.put('ear0', 0, 90); d.put('ear1', 40, 0); d.put('ear0', 40, 0) },
  'Gyrophare': d => { for (let i = 0; i < 16; i++) { d.put('led1', i * 5, i % 2 ? '#000000' : '#0040ff'); d.put('led3', i * 5, i % 2 ? '#0040ff' : '#000000'); d.put('led0', i * 5, i % 2 ? '#ff0000' : '#0040ff') } },
  'Cœur qui bat': d => { for (let i = 0; i < 6; i++) for (const [t, c] of [[0, '#ff0030'], [2, '#400010'], [4, '#ff0030'], [6, '#200008']]) for (const k of ['led1', 'led2', 'led3', 'led4']) d.put(k, i * 12 + t, c) },
  'Coucou': d => { for (let i = 0; i < 4; i++) { d.put('ear1', i * 15, i % 2 ? 0 : 90); d.put('ear0', i * 15, i % 2 ? 90 : 0); d.put('led4', i * 15, i % 2 ? '#ffd000' : '#ff00a0') } d.put('ear1', 60, 0); d.put('ear0', 60, 0) },
  'Aube': d => { ['#100400', '#301000', '#602000', '#a04000', '#ff7a00', '#ffb000', '#ffd880', '#ffffff'].forEach((c, i) => { d.put('led0', i * 10, c); if (i > 1) d.put('led2', i * 10, c); if (i > 3) { d.put('led1', i * 10, c); d.put('led3', i * 10, c) } }); d.put('ear1', 0, 180); d.put('ear0', 0, 180); d.put('ear1', 50, 0); d.put('ear0', 50, 0) },
  'Vague': d => { for (let i = 0; i < 24; i++) ['led1', 'led2', 'led3'].forEach((t, k) => d.put(t, i * 2, i % 6 === k || i % 6 === 5 - k && k ? '#00d8c8' : '#001840')) },
}

/** A dance: for each track, what changes at which tick. */
export class Dance {
  constructor(tracks) { this.tracks = tracks || Object.fromEntries(TRACKS.map(([t]) => [t, {}])) }
  put(track, tick, value) { this.tracks[track][tick] = value }
  get end() { return Math.max(0, ...Object.values(this.tracks).flatMap(t => Object.keys(t).map(Number))) }
  list() { return Object.entries(this.tracks).flatMap(([t, all]) => Object.entries(all).map(([tick, v]) => ({ tick: +tick, track: t, n: +t.at(-1), v }))).sort((a, b) => a.tick - b.tick) }
  text() { const l = this.list(); return l.length ? [10, ...l.flatMap(s => isEar(s.track) ? [s.tick, 'motor', s.n, s.v, 0, 0] : [s.tick, 'led', s.n, ...[1, 3, 5].map(i => parseInt(s.v.slice(i, i + 2), 16))])].join(',') : '' }
  steps() { return this.list().map(s => isEar(s.track) ? { at: s.tick * 100, ear: s.n, pos: Math.floor(s.v * 20 / 360) % 20 } : { at: s.tick * 100, led: s.n, rgb: [1, 3, 5].map(i => parseInt(s.v.slice(i, i + 2), 16) / 255) }) }
  static read(text) {
    const w = text.trim().split(',').map(x => x.trim()), d = new Dance(), fps = +w[0] || 10
    for (let i = 1; i < w.length;) {
      const tick = Math.round(w[i] * 10 / fps), kind = w[i + 1], n = w[i + 2]
      if (kind === 'led') { d.put('led' + n, tick, '#' + [3, 4, 5].map(k => (+w[i + k]).toString(16).padStart(2, '0')).join('')); i += 6 }
      else if (kind === 'motor') { d.put('ear' + n, tick, +w[i + 3] % 360); i += 6 }
      else i += 4 // a palette, which has no colour of its own
    }
    return d
  }
}

// kept while one looks at another page
const work = { dance: null, name: '', step: 5, seconds: 8, undo: [], redo: [], dirty: false }
function start(build) { work.dance = new Dance(); build?.(work.dance); fit() }
function fit() { // a grid long and fine enough for it
  work.seconds = Math.min(120, Math.max(8, Math.ceil((work.dance.end + 5) / 10)))
  const l = work.dance.list()
  if (l.length) work.step = [work.step, 5, 2, 1].find(n => l.every(s => s.tick % n === 0))
}

export function studio(root) {
  if (!work.dance) { start(MODELS['Coucou']); work.name = 'Coucou' }
  let color = COLORS[6], ear = 90, tool = 'paint', cursor = [0, 0]
  const scene = stage()
  scene.className = 'stage small'
  scene.querySelector('.stage-top').replaceChildren(); scene.querySelector('.stage-bottom').replaceChildren()

  const grid = el('div.grid', { tabIndex: 0, role: 'application', 'aria-label': 'Grille de la danse. Flèches pour se déplacer, Espace pour poser, Effacer pour retirer.' })
  const names = el('div.tracks', el('span'), TRACKS.map(([, n]) => el('span', n))), head = el('i.playhead', { hidden: true })
  const name = el('input', { value: work.name, maxLength: 60, placeholder: 'Ma danse', 'aria-label': 'Nom de la danse', oninput: () => work.name = name.value })
  const keep = () => { work.undo.push(JSON.stringify(work.dance.tracks)); if (work.undo.length > 100) work.undo.shift(); work.redo = []; work.dirty = true }
  const go = (from, to) => { if (!from.length) return; to.push(JSON.stringify(work.dance.tracks)); work.dance = new Dance(JSON.parse(from.pop())); draw() }
  const replace = d => { keep(); work.dance = d; fit(); draw() }

  const columns = () => Math.ceil(work.seconds * 10 / work.step)
  const at = (track, col) => { // what was put within this cell, and what holds from before
    const t = work.dance.tracks[track], from = col * work.step
    let put, held, best = -1
    for (const [k, v] of Object.entries(t)) { const n = +k; if (n >= from && n < from + work.step) put = v; if (n < from + work.step && n > best) { best = n; held = v } }
    return [put, held]
  }
  function drawCell(c, track, col) {
    const [put, held] = at(track, col)
    c.className = 'cell' + (put !== undefined ? ' put' : '') + (cursor[0] === +c.dataset.r && cursor[1] === col ? ' cursor' : '') + (col * work.step % 10 === 0 ? ' beat' : '')
    if (isEar(track)) { c.classList.add('ear'); c.style.setProperty('--turn', (held ?? 0) + 'deg'); c.style.setProperty('--c', 'transparent') } else c.style.setProperty('--c', held && held !== '#000000' ? held : 'transparent')
  }
  function drawRow(r) { rows[r].forEach((c, col) => drawCell(c, TRACKS[r][0], col)) }
  let rows = []
  function draw() {
    const n = columns()
    grid.style.setProperty('--n', n)
    rows = TRACKS.map((_, r) => Array.from({ length: n }, (_, col) => el('i', { dataset: { r, col } })))
    grid.replaceChildren(...Array.from({ length: n }, (_, col) => el('span.tick', col * work.step % 10 === 0 ? col * work.step / 10 + ' s' : '')), ...rows.flat(), head)
    rows.forEach((_, r) => drawRow(r))
    back.disabled = !work.undo.length; forth.disabled = !work.redo.length
    length.value = work.seconds; step.value = work.step
  }
  function touch(r, col) {
    const track = TRACKS[r][0], t = work.dance.tracks[track], from = col * work.step
    for (const k of Object.keys(t)) if (+k >= from && +k < from + work.step) delete t[k]
    if (tool === 'paint') t[from] = isEar(track) ? ear : color
    cursor = [r, col]; drawRow(r); back.disabled = false; forth.disabled = true
  }
  let painting = false
  grid.onpointerdown = e => { const c = e.target.closest('[data-r]'); if (!c || e.button) return; keep(); painting = true; touch(+c.dataset.r, +c.dataset.col); if (e.pointerType !== 'mouse') painting = false }
  grid.onpointermove = e => { if (!painting) return; const c = document.elementFromPoint(e.clientX, e.clientY)?.closest('[data-r]'); if (c && (+c.dataset.r !== cursor[0] || +c.dataset.col !== cursor[1])) touch(+c.dataset.r, +c.dataset.col) }
  const lift = () => painting = false
  addEventListener('pointerup', lift)
  grid.onkeydown = e => {
    const [r, col] = cursor, move = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key]
    if (move) { cursor = [Math.min(6, Math.max(0, r + move[0])), Math.min(columns() - 1, Math.max(0, col + move[1]))]; drawRow(r); drawRow(cursor[0]); rows[cursor[0]][cursor[1]].scrollIntoView({ block: 'nearest', inline: 'nearest' }) }
    else if (e.key === ' ' || e.key === 'Enter') { keep(); touch(r, col) }
    else if (e.key === 'Delete' || e.key === 'Backspace') { keep(); const was = tool; tool = 'erase'; touch(r, col); tool = was }
    else return
    e.preventDefault()
  }
  const keys = e => { if ((e.ctrlKey || e.metaKey) && !e.target.matches('input,textarea') && 'zy'.includes(e.key.toLowerCase())) { e.preventDefault(); e.key.toLowerCase() === 'y' || e.shiftKey ? go(work.redo, work.undo) : go(work.undo, work.redo) } }
  addEventListener('keydown', keys)

  const custom = el('input', { type: 'color', value: '#8000ff', title: 'Une autre couleur', oninput: () => { color = custom.value; tool = 'paint'; mark() } })
  const colors = el('div.swatches', COLORS.map(c => el('button', { type: 'button', vars: { c }, title: c === '#000000' ? 'Éteint' : c, 'aria-label': c === '#000000' ? 'Éteint' : 'Couleur ' + c, onclick: () => { color = c; tool = 'paint'; mark() } })), custom)
  const turns = el('div.turns', EARS.map(([v, n]) => el('button', { type: 'button', title: 'Oreille ' + n, 'aria-label': 'Oreille ' + n, vars: { turn: v + 'deg' }, onclick: () => { ear = v; tool = 'paint'; mark() } }, el('i'))))
  const rubber = iconButton('Gomme', 'eraser', () => { tool = tool === 'erase' ? 'paint' : 'erase'; mark() })
  const mark = () => {
    $$('button', colors).forEach((b, i) => b.setAttribute('aria-pressed', String(tool === 'paint' && COLORS[i] === color)))
    custom.classList.toggle('on', tool === 'paint' && !COLORS.includes(color))
    $$('button', turns).forEach((b, i) => b.setAttribute('aria-pressed', String(tool === 'paint' && EARS[i][0] === ear)))
    rubber.classList.toggle('on', tool === 'erase')
  }
  const back = iconButton('Annuler', 'undo-2', () => go(work.undo, work.redo)), forth = iconButton('Rétablir', 'redo-2', () => go(work.redo, work.undo))
  const length = el('input', { type: 'number', min: 1, max: 120, 'aria-label': 'Durée en secondes', onchange: () => { work.seconds = Math.min(120, Math.max(1, +length.value || 8)); draw() } })
  const step = select([[1, '0,1 s'], [2, '0,2 s'], [5, '0,5 s'], [10, '1 s']], work.step, { 'aria-label': 'Finesse', onchange: () => { work.step = +step.value; cursor = [0, 0]; draw() } })
  const play = button('Voir', 'play', () => {
    const r = theRabbit()
    if (r.dancing) { r.stop(); progress(null) } else if (work.dance.end || work.dance.list().length) { r.dance(work.dance.steps(), progress); $('span', play).textContent = 'Arrêter' }
  })
  const progress = t => {
    if (t === null || t === undefined) { head.hidden = true; $('span', play).textContent = 'Voir'; return }
    const x = t / 100 / work.step
    head.hidden = x > columns(); head.style.setProperty('--at', x)
  }
  const send = async () => { const text = work.dance.text(); if (!text) return toast('Cette danse est vide.', 'bad'); act({ type: 'chor', value: text }, 'Il danse') }
  const store_ = async () => {
    const n = name.value.trim(), text = work.dance.text()
    if (!n) { name.focus(); return toast('Donnez-lui un nom.', 'bad') }
    if (!text) return toast('Cette danse est vide.', 'bad')
    if (dances().includes(n + '.chor') && work.saved !== n && !await ask('Remplacer cette danse ?', `« ${n} » existe déjà.`, 'Remplacer')) return
    if (await api('library/' + encodeURIComponent(n + '.chor'), 'PUT', text, 'Danse gardée')) { work.dirty = false; work.saved = n; load() }
  }
  const leave = async () => !work.dirty || await ask('Laisser la danse en cours ?', 'Ses derniers changements ne sont pas gardés.', 'Laisser', true)
  const open = async f => {
    if (!await leave()) return
    const r = await api('library/' + encodeURIComponent(f))
    if (!r) return
    work.dance = Dance.read(await r.text()); work.name = name.value = work.saved = bare(f); work.undo = []; work.redo = []; work.dirty = false; fit()
    draw(); scrollTo({ top: 0, behavior: 'smooth' })
  }

  const kept = el('div.dances')
  root.append(el('div.studio', scene,
    el('section.card.tools', el('div.row', name, button('Garder', 'download', store_), button('Danser', 'send', send, 'main')),
      el('div.row', play, back, forth, rubber, colors), el('div.row', el('span.soft', 'Oreilles'), turns, el('span.grow'), el('label.inline', 'Durée', length, 's'), el('label.inline', 'Finesse', step)),
      el('div.row', el('span.soft', 'Partir d’un modèle'), el('div.chips', Object.entries(MODELS).map(([n, f]) => el('button.chip', { type: 'button', onclick: async () => { if (!await leave()) return; const d = new Dance(); f(d); replace(d); name.value = work.name = n; work.saved = ''; work.dirty = false; theRabbit().dance(d.steps(), progress); $('span', play).textContent = 'Arrêter' } }, n)),
        el('button.chip', { type: 'button', onclick: () => replace(new Dance()) }, 'Vide')))),
    el('section.card.timeline', names, el('div.scroll', grid))),
    el('section.card', el('h2', icon('wand-sparkles'), 'Mes danses'), kept))
  mark(); draw()

  let shown = ''
  const update = () => {
    const key = JSON.stringify([dances()])
    if (key === shown) return
    shown = key
    kept.replaceChildren(...(dances().length ? dances().map(f => el('div.sound', el('span.cover.dance', icon('wand-sparkles')), el('div.grow', el('b', bare(f))),
      button('Danser', 'play', () => act({ type: 'chor', value: f }, bare(f))), iconButton('Ouvrir', 'pencil', () => open(f)),
      iconButton('Effacer', 'trash-2', async () => { if (await ask(`Effacer « ${bare(f)} » ?`, used(f) ? 'Un Ztamp, un raccourci ou le programme s’en sert encore.' : 'La danse sera supprimée du serveur.', 'Effacer', true) && await api('library/' + encodeURIComponent(f), 'DELETE', undefined, 'Effacé')) load() })))
      : [empty('wand-sparkles', 'Aucune danse gardée', 'Partez d’un modèle, changez-le, et donnez-lui un nom.')]))
  }
  update.leave = () => { removeEventListener('pointerup', lift); removeEventListener('keydown', keys); theRabbit().stop() }
  return update
}
