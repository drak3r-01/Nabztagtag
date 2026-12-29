// Everything a rabbit can be asked: what it is called, what it needs, and the
// form to choose it.
import { el, icon, button, iconButton, field, select, listen, listenButton, $, $$ } from './ui.js'
import { store, settings } from './store.js'
import { jingle as playJingle } from './midi.js'

// type: [group, icon, name, what its value is, label or example]
export const ACTIONS = {
  say: ['Parler', 'megaphone', 'Dire un texte', 'text', 'Texte à dire'],
  time: ['Parler', 'clock', "Dire l’heure"],
  weather: ['Parler', 'cloud', 'Dire la météo'],
  air: ['Parler', 'wind', "Dire la qualité de l’air"],
  news: ['Parler', 'newspaper', 'Lire les titres', 'url', 'Adresse du flux RSS'],
  freshnews: ['Parler', 'newspaper', 'Lire seulement les nouveaux titres', 'url', 'Adresse du flux RSS'],
  mail: ['Parler', 'mail', 'Dire combien de mails attendent'],
  stock: ['Parler', 'trending-up', 'Dire la bourse'],
  messages: ['Parler', 'message-circle', 'Lire les messages'],
  play: ['Écouter', 'radio', 'Jouer une radio', 'radio', 'Adresse MP3 de la radio'],
  sound: ['Écouter', 'music', 'Jouer un de mes sons', 'sound'],
  player: ['Écouter', 'book-open', 'Lire un livre ou un album', 'player'],
  podcast: ['Écouter', 'podcast', "Jouer le dernier épisode d’un podcast", 'url', 'Adresse du podcast (RSS)'],
  jingle: ['Écouter', 'bell', 'Jouer un jingle', 'jingle'],
  dance: ["S’amuser", 'shuffle', 'Danser au hasard'],
  chor: ["S’amuser", 'wand-sparkles', 'Danser une de mes danses', 'chor'],
  surprise: ["S’amuser", 'sparkles', 'Dire une surprise'],
  oracle: ["S’amuser", 'gem', "Répondre comme l’oracle"],
  dice: ["S’amuser", 'dices', 'Lancer les dés', 'number', 'Nombre de dés'],
  chrono: ['Se souvenir', 'timer', 'Chronomètre : départ ou arrivée'],
  counter: ['Se souvenir', 'hash', 'Compter', 'words', 'Ce qui est compté (cafés, par exemple)'],
  remember: ['Se souvenir', 'history', 'Dire quand était la dernière fois', 'words', "Ce qu’il faut retenir (arrosage des plantes)"],
  summary: ['Se souvenir', 'chart-no-axes-column', 'Faire son bilan'],
  sleep: ['Vivre', 'moon', "S’endormir"],
  wake: ['Vivre', 'sun', 'Se réveiller'],
  toggle: ['Vivre', 'sun-moon', 'Dormir ou se réveiller'],
  stop: ['Vivre', 'circle-stop', 'Arrêter le son'],
  webhook: ['Vivre', 'webhook', 'Appeler une adresse (domotique)', 'url', 'Adresse à appeler'],
}
export const RECORD = {
  repeat: ["Avec l’enregistrement", 'repeat', 'Répéter ce qui a été dit'],
  partner: ["Avec l’enregistrement", 'heart', 'Envoyer au lapin marié'],
  voice: ["Avec l’enregistrement", 'mic', 'Obéir à la voix'],
}
const TIMED = ['play', 'podcast', 'sound', 'player']
const find = type => ACTIONS[type] || RECORD[type]
export const iconOf = a => find(a?.type)?.[1] || 'ellipsis'
export const sounds = () => store.status.library.filter(f => !f.endsWith('.chor'))
export const dances = () => store.status.library.filter(f => f.endsWith('.chor'))
/** Violet's file names, in words. */
const JINGLES = { connexion: 'Connexion', tension: 'Tension', interf_communion: 'Communion', interf_compris: 'Compris', interf_efface: 'Effacé', interf_nomessavant: 'Pas de message', interf_precedent: 'Précédent', interf_stop: 'Stop' }
const TUNED = { Chimes: 'Carillon ', Glock: 'Glockenspiel ', Vibra: 'Vibraphone ' }
export const jingleName = j => JINGLES[j] ?? j.replace(/^1note/, 'Note ').replace(/^[2-9]notes/, 'Notes ').replace(/([A-G]b?[0-9])(?=[A-G])/g, '$1 ').replace(/^(Chimes|Glock|Vibra)/, m => TUNED[m])
export const bare = file => file.replace(/\.(mp3|wav|chor)$/, '')

/** An action in a few words. */
export function describe(a) {
  const d = find(a?.type)
  if (!d) return 'Rien'
  const v = a.value || '', radio = store.radios.find(r => r.url === v), host = u => { try { return new URL(u).hostname.replace(/^www\./, '') } catch { return u } }
  let text = d[2]
  if (a.type === 'say') text = `Dire « ${v} »`
  else if (a.type === 'play') text = 'Jouer ' + (radio?.name || host(v))
  else if (a.type === 'sound') text = 'Jouer ' + bare(v)
  else if (a.type === 'jingle' && v) text = 'Jouer ' + jingleName(v)
  else if (a.type === 'player') text = 'Lire ' + (v.startsWith('http') ? host(v) : v.split('|').map(bare).join(', '))
  else if (a.type === 'chor') text = 'Danser ' + (v.endsWith('.chor') ? bare(v) : 'une danse')
  else if (d[3] === 'url' && v) text += ` (${host(v)})`
  else if (d[3] === 'words' && v) text = `${a.type === 'counter' ? 'Compter' : 'Retenir'} : ${v}`
  return text + (a.minutes ? ` pendant ${a.minutes} min` : '')
}

/** A form that chooses an action; .read() gives it. */
export function actionForm(action = {}, { extra = {}, none = false } = {}) {
  const all = { ...(none ? { none: ['', 'x', 'Rien'] } : {}), ...extra, ...ACTIONS }
  let type = action.type && all[action.type] ? action.type : none ? 'none' : ''
  const box = el('div.action-form'), detail = el('div.action-detail')
  let read = () => ''
  const minutes = el('input', { type: 'number', min: 1, max: 600, value: action.minutes || '', placeholder: 'jusqu’à la fin' })

  const values = {
    text: (v, label) => simple(el('textarea', { rows: 3, maxLength: 2000, required: true, value: v }), label),
    words: (v, label) => simple(el('input', { required: true, maxLength: 100, value: v }), label),
    url: (v, label) => simple(el('input', { type: 'url', required: true, value: v, placeholder: 'https://…' }), label),
    number: (v, label) => simple(el('input', { type: 'number', min: 1, max: 6, value: v || 1 }), label),
    radio(v, label) {
      const input = el('input', { type: 'url', required: true, value: v, placeholder: 'https://…' })
      const chips = el('div.chips', store.radios.map(r => el('button.chip', { type: 'button', onclick: () => { input.value = r.url; mark() } }, r.name)))
      const mark = () => $$('.chip', chips).forEach((c, i) => c.classList.toggle('on', store.radios[i].url === input.value))
      input.oninput = mark; mark()
      read = () => input.value.trim()
      return [chips, field(label, input, 'Une adresse qui donne du MP3. Le serveur s’occupe du HTTPS et des listes M3U.')]
    },
    sound: v => library(v, sounds(), 'Son', 'Ajoutez d’abord un son dans « Sons ».', f => 'api/library/' + encodeURIComponent(f)),
    chor: v => library(v, dances(), 'Danse', 'Composez d’abord une danse dans « Danses ».'),
    jingle(v) {
      const s = select([['', 'Un au hasard'], ...store.status.jingles.map(j => [j, jingleName(j)])], v)
      read = () => s.value
      return field('Jingle', el('div.row', s, iconButton('Écouter ici', 'headphones', () => playJingle(s.value || store.status.jingles[0]))))
    },
    player(v) {
      const chosen = new Set(v.startsWith('http') ? [] : v.split('|').flatMap(n => n.endsWith('*') ? sounds().filter(f => f.startsWith(n.slice(0, -1))) : [n]).filter(Boolean))
      const url = el('input', { type: 'url', placeholder: 'https://…', value: v.startsWith('http') ? v : '' })
      const pattern = v.includes('*') ? v : '' // kept as written while nothing is ticked or unticked
      let touched = false
      const list = el('div.ticks', sounds().map(f => el('label', el('input', { type: 'checkbox', checked: chosen.has(f), onchange: e => { touched = true; e.target.checked ? chosen.add(f) : chosen.delete(f) } }), bare(f))))
      read = () => url.value.trim() || !touched && pattern || [...chosen].join('|')
      return [sounds().length ? field('Pistes, dans l’ordre où vous les cochez', list) : el('p.soft', 'Vos sons apparaîtront ici.'), field('Ou l’adresse d’un podcast', url),
        el('p.soft', 'Les oreilles passent d’une piste à l’autre, la tête met en pause, et la lecture reprend plus tard au même endroit.')]
    },
  }
  function simple(input, label) { read = () => input.value.trim(); return field(label, input) }
  function library(v, list, label, none, listenTo) {
    if (v && !list.includes(v)) list = [v, ...list]
    if (!list.length) { read = () => ''; return el('p.soft', none) }
    const s = select(list.map(f => [f, bare(f)]), v || list[0])
    read = () => s.value
    return field(label, listenTo ? el('div.row', s, listenButton(() => listenTo(s.value))) : s)
  }

  const groups = Object.entries(Object.groupBy(Object.entries(all), ([, d]) => d[0]))
  const tiles = el('div.action-tiles', groups.map(([name, list]) => [name && el('h3', name), el('div.tiles', list.map(([k, d]) =>
    el('button.tile', { type: 'button', dataset: { type: k }, onclick: () => pick(k) }, icon(d[1]), el('span', d[2]))))]))
  const chosen = el('div.chosen')
  function pick(k, value = '') {
    type = k
    const d = all[k]
    chosen.replaceChildren(icon(d[1]), el('b', d[2]), button('Changer', null, () => { box.classList.remove('picked'); $(`[data-type=${type}]`, tiles).focus() }, 'small'))
    read = () => ''
    detail.replaceChildren(...[d[3] ? values[d[3]](value, d[4]) : [], TIMED.includes(k) ? field('S’arrêter après (minutes)', minutes) : []].flat(9))
    $$('.tile', tiles).forEach(t => t.classList.toggle('on', t.dataset.type === k))
    box.classList.add('picked')
    box.onpick?.(k)
  }
  box.append(tiles, chosen, detail)
  if (type) pick(type, action.value)
  box.read = () => ({ type, value: read(), ...(TIMED.includes(type) && +minutes.value ? { minutes: +minutes.value } : {}) })
  /** What is missing, in words, or nothing. */
  box.missing = () => !type ? 'Choisissez une action.' : ['radio', 'sound', 'player', 'chor', 'url', 'text', 'words'].includes(all[type][3]) && !read() ? 'Il manque une valeur à cette action.' : ''
  return box
}
export { listen }
