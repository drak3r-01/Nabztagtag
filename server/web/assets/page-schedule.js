import { el, icon, button, iconButton, field, select, check, empty, dialog, ask, toast, $, $$ } from './ui.js'
import { settings, save } from './store.js'
import { actionForm, describe, iconOf } from './actions.js'

const DAYS = [[1, 'lun'], [2, 'mar'], [3, 'mer'], [4, 'jeu'], [5, 'ven'], [6, 'sam'], [0, 'dim']]
const minutes = t => +t.slice(0, 2) * 60 + +t.slice(3)
const runsOn = (e, day) => !e.days?.length || e.days.includes(day)
const FIP = 'https://icecast.radiofrance.fr/fip-midfi.mp3'
const IDEAS = [
  ['Réveil de semaine', 'alarm-clock', { time: '07:30', days: [1, 2, 3, 4, 5], action: { type: 'wake' } }],
  ['Bonne nuit', 'moon', { time: '21:30', days: [], action: { type: 'sleep' } }],
  ['Météo du matin', 'cloud', { time: '07:45', days: [], action: { type: 'weather' } }],
  ['Radio du matin', 'radio', { time: '07:50', days: [1, 2, 3, 4, 5], action: { type: 'play', value: FIP, minutes: 30 } }],
  ['Surprises de la journée', 'sparkles', { time: '10:00', until: '19:00', every: 120, random: true, days: [], action: { type: 'surprise' } }],
  ['Pause toutes les deux heures', 'coffee', { time: '10:00', until: '18:00', every: 120, days: [1, 2, 3, 4, 5], action: { type: 'say', value: 'C’est l’heure de faire une petite pause.' } }],
]

/** The next times something runs; what comes at random has none. */
export function nextRuns(list, count, now = new Date()) {
  const out = []
  for (const entry of list) {
    if (entry.off || entry.random) continue
    let found = 0
    for (let d = 0; d < 8 && found < (entry.every ? 2 : 1); d++) {
      const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() + d)
      if (!runsOn(entry, day.getDay())) continue
      const from = minutes(entry.time), to = entry.every ? minutes(entry.until || '23:59') : from
      for (let m = from; m <= to && found < (entry.every ? 2 : 1); m += entry.every || 1) {
        const at = new Date(day.getFullYear(), day.getMonth(), day.getDate(), 0, m)
        if (at > now) { out.push({ at: +at, entry }); found++ }
      }
    }
  }
  return out.sort((a, b) => a.at - b.at).slice(0, count)
}

export const daysText = days => {
  const d = days?.length ? [...days].sort((a, b) => (a || 7) - (b || 7)) : [], k = d.join()
  return !d.length || d.length === 7 ? 'Tous les jours' : k === '1,2,3,4,5' ? 'En semaine' : k === '6,0' ? 'Le week-end' : d.map(n => DAYS.find(x => x[0] === n)[1]).join(', ')
}
const moment = e => e.every ? e.random ? `de ${e.time} à ${e.until}, au hasard` : `de ${e.time} à ${e.until}, toutes les ${e.every % 60 ? e.every + ' min' : e.every / 60 + ' h'}` : e.time

/** What runs within the hour stands side by side, not one over the other. */
function clusters(list) {
  const out = []
  let last
  for (const x of list) {
    if (x[0].every) out.push([x])
    else if (last && minutes(x[0].time) - minutes(last[0][0].time) < 60) last.push(x)
    else out.push(last = [x])
  }
  return out
}

export function schedule(root) {
  const week = el('div.week'), list = el('div.entries'), ideas = el('div.ideas', IDEAS.map(([n, ico, e]) => el('button.idea', { type: 'button', onclick: () => edit(null, e) }, icon(ico), el('b', n), el('small', moment(e)))))
  const all = () => settings().schedule || []
  const put = (i, e, done) => { const l = structuredClone(all()); if (i === null) l.push(e); else if (e) l[i] = e; else l.splice(i, 1); l.sort((a, b) => a.time.localeCompare(b.time)); return save({ schedule: l }, done) }

  async function edit(i, e) {
    const kind = select([['once', 'À une heure'], ['every', 'Régulièrement'], ['random', 'Au hasard dans une plage']], e.random ? 'random' : e.every ? 'every' : 'once')
    const time = el('input', { type: 'time', required: true, value: e.time }), until = el('input', { type: 'time', required: true, value: e.until || '22:00' }), every = el('input', { type: 'number', required: true, min: 1, max: 1440, value: e.every || 60 })
    const days = el('div.days', DAYS.map(([n, name]) => el('label', el('input', { type: 'checkbox', checked: runsOn(e, n), value: n }), el('span', name))))
    const range = el('div.pair', field('Jusqu’à', until), field('Toutes les (minutes)', every)), form = actionForm(e.action)
    const show = () => { range.hidden = kind.value === 'once'; until.disabled = every.disabled = range.hidden }
    kind.onchange = show; show()
    await dialog({
      title: i === null ? 'Ajouter au programme' : 'Modifier', ico: 'calendar-clock', wide: true, body: [el('div.pair', field('Quand', kind), field('Heure', time)), range, field('Jours', days), el('h3', 'Ce qu’il fait'), form],
      extra: i !== null && button('Retirer', 'trash-2', async ev => { if (await put(i, null, 'Retiré')) ev.target.closest('dialog').finish(true) }, 'quiet'),
      onOk() {
        const missing = form.missing(), d = $$('input:checked', days).map(x => +x.value)
        if (!d.length) { toast('Choisissez au moins un jour.', 'bad'); return false }
        if (!range.hidden && until.value < time.value) { toast('La fin est avant le début.', 'bad'); return false }
        if (missing) { toast(missing, 'bad'); return false }
        return put(i, { time: time.value, days: d.length === 7 ? [] : d, action: form.read(), ...(e.off && { off: true }), ...(range.hidden ? {} : { until: until.value, every: +every.value, random: kind.value === 'random' }) })
      },
    })
  }

  root.append(el('section.card', el('header', el('h2', icon('calendar-clock'), 'La semaine'), button('Ajouter', 'plus', () => edit(null, { time: '08:00', days: [], action: {} }), 'main')), el('div.scroll', week)),
    list, el('section.card', el('h2', icon('lightbulb'), 'Des idées'), ideas))
  const line = () => { const now = new Date(); $('.now-line', week)?.style.setProperty('--at', (now.getHours() * 60 + now.getMinutes()) / 1440) }
  let shown = ''
  return () => {
    const l = all(), key = JSON.stringify([l, new Date().toDateString()])
    line()
    if (key === shown) return
    shown = key
    const today = new Date().getDay()
    week.replaceChildren(el('div.hours', [0, 6, 12, 18].map(h => el('span', { vars: { at: h / 24 } }, h + ' h'))), ...DAYS.map(([n, name]) => el('div.day', { class: n === today ? 'today' : '' }, el('b', name), el('div.lane',
      clusters(l.map((e, i) => [e, i]).filter(([e]) => !e.off && runsOn(e, n))).map(group => el('div', { class: group[0][0].every ? 'span' : 'point', vars: { at: minutes(group[0][0].time) / 1440, to: minutes(group[0][0].until || '23:59') / 1440 } },
        group.map(([e, i]) => el('button', { type: 'button', title: `${moment(e)} : ${describe(e.action)}`, 'aria-label': `${name} ${moment(e)}, ${describe(e.action)}`, onclick: () => edit(i, e) }, icon(iconOf(e.action)))))),
      n === today && el('i.now-line')))))
    list.replaceChildren(...(l.length ? l.map((e, i) => el('article.card.entry', { class: e.off ? 'off' : '' }, el('span.entry-icon', icon(iconOf(e.action))),
      el('div.grow', el('b', describe(e.action)), el('small', `${daysText(e.days)}, ${moment(e)}`)),
      check('', !e.off, ev => put(i, { ...e, off: !ev.target.checked }, ev.target.checked ? 'Activé' : 'En pause')), iconButton('Modifier', 'pencil', () => edit(i, e)))) : []))
    line()
    $$('.entry .switch input', list).forEach(x => x.ariaLabel = 'Actif')
  }
}
