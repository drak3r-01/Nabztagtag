import { el, icon, empty, time, day, $$ } from './ui.js'
import { store, nameOf } from './store.js'

const KINDS = { on: ['plug-zap', 'Connexions'], off: ['wifi-off', 'Connexions'], click: ['hand', 'Gestes'], ears: ['ear', 'Gestes'], tag: ['nfc', 'Puces'], voice: ['mic', 'Voix'], message: ['message-circle', 'Messages'], firmware: ['refresh-cw', 'Système'], error: ['triangle-alert', 'Problèmes'] }

export const eventLine = e => el('li', { class: e.kind }, el('span.dot', icon(KINDS[e.kind]?.[0] || 'ellipsis')), el('span.grow', e.text, store.status.rabbits.length > 1 && el('small', nameOf(e.mac))), el('time', { title: day(e.at) }, time(e.at)))

export function journal(root) {
  let only = ''
  const chart = el('div.hours-chart'), chips = el('div.chips'), list = el('div')
  root.append(el('section.card', el('h2', icon('chart-no-axes-column'), 'Les dernières 24 heures'), chart), el('section.card', el('header', el('h2', icon('scroll-text'), 'Journal'), chips), list, el('p.soft', 'Les 300 derniers événements, depuis le démarrage du serveur.')))
  let shown = ''
  const update = () => {
    const events = store.status.events, key = only + events.length + events[0]?.at + new Date().getHours()
    if (key === shown) return
    shown = key
    const now = new Date(); now.setMinutes(0, 0, 0)
    const hours = Array.from({ length: 24 }, (_, i) => ({ at: +now - (23 - i) * 36e5, n: 0 }))
    for (const e of events) { const i = 23 - Math.ceil((+now - new Date(e.at)) / 36e5); if (hours[i]) hours[i].n++ }
    const most = Math.max(4, ...hours.map(h => h.n))
    chart.replaceChildren(...hours.map((h, i) => { const hour = new Date(h.at).getHours(); return el('div', { title: `${hour} h : ${h.n} événement${h.n > 1 ? 's' : ''}` }, el('i', { vars: { v: h.n / most }, class: h.n ? 'some' : '' }), el('small', i % 6 === 5 ? hour + ' h' : '')) }))
    chart.role = 'img'; chart.ariaLabel = `${hours.reduce((n, h) => n + h.n, 0)} événements en 24 heures`
    const kinds = [...new Set(events.map(e => KINDS[e.kind]?.[1]).filter(Boolean))]
    chips.replaceChildren(...['', ...kinds].map(k => el('button.chip', { type: 'button', class: k === only ? 'on' : '', 'aria-pressed': String(k === only), onclick: () => { only = k; update() } }, k || 'Tout')))
    const some = events.filter(e => !only || KINDS[e.kind]?.[1] === only)
    list.replaceChildren(...(some.length ? Object.entries(Object.groupBy(some, e => day(e.at))).map(([d, l]) => [el('h3', d), el('ul.feed', l.map(eventLine))]).flat() : [empty('scroll-text', 'Rien pour l’instant')]))
  }
  return update
}
