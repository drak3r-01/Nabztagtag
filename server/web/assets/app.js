// The frame around the pages: navigation, search, theme.
import { $, $$, el, icon, iconButton, ask, api, toast } from './ui.js'
import { store, rabbit, settings, load, follow, choose, onChange, act, unread } from './store.js'
import { ACTIONS, describe, iconOf, sounds, dances, bare } from './actions.js'
import { stage, updateStage } from './stage.js'
import { home, shortcuts, anything } from './page-home.js'
import { messages } from './page-messages.js'
import { soundsPage } from './page-sounds.js'
import { studio } from './page-studio.js'
import { schedule } from './page-schedule.js'
import { tags } from './page-tags.js'
import { settingsPage } from './page-settings.js'
import { journal } from './page-journal.js'
import { system } from './page-system.js'
import { setup } from './page-setup.js'

const PAGES = {
  '': ['Accueil', 'house', home], messages: ['Messages', 'message-circle', messages, 'Ce qu’on lui dit, et qu’il répète.'], programme: ['Programme', 'calendar-clock', schedule, 'Ce qu’il fait tout seul, à l’heure ou au hasard.'],
  sons: ['Sons', 'music', soundsPage, 'Musiques, livres et jingles.'], danses: ['Danses', 'wand-sparkles', studio, 'Composez des lumières et des oreilles.'], puces: ['Ztamps', 'nfc', tags, 'Les puces posées sur son nez, et le bouton de sa tête.'],
  reglages: ['Réglages', 'sliders-horizontal', settingsPage, 'Son nom, sa voix et ce qu’il suit.'], journal: ['Journal', 'scroll-text', journal, 'Ce qui s’est passé.'], systeme: ['Système', 'cpu', system, 'Santé, sauvegarde et firmware.'],
}
const PHONE = ['', 'messages', 'programme', 'danses'] // the rest is behind "Plus"

let update, current, here
const route = () => { const r = location.hash.replace(/^#\/?/, ''); return r in PAGES ? r : '' }

function nav() {
  const link = r => el('a', { href: '#/' + r, dataset: { r } }, icon(PAGES[r][1]), el('span', PAGES[r][0]), r === 'messages' && el('i.count', { hidden: true }))
  $('#nav').append(...Object.keys(PAGES).map(r => { const a = link(r); if (!PHONE.includes(r)) a.classList.add('later'); return a }),
    el('button.plus', { type: 'button', 'aria-expanded': 'false', onclick: e => { const open = $('#side').classList.toggle('open'); e.currentTarget.ariaExpanded = String(open) } }, icon('ellipsis'), el('span', 'Plus')))
  const themes = { auto: ['sun-moon', 'Thème de l’appareil'], light: ['sun', 'Thème clair'], dark: ['moon', 'Thème sombre'] }
  const theme = iconButton('', 'sun-moon', () => {
    const next = { auto: 'light', light: 'dark', dark: 'auto' }[localStorage.theme || 'auto']
    localStorage.theme = next
    if (next === 'auto') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = next
    draw()
  })
  const draw = () => { const [i, t] = themes[localStorage.theme || 'auto']; theme.replaceChildren(icon(i)); theme.title = theme.ariaLabel = t }
  draw()
  const exit = iconButton('Se déconnecter', 'log-out', async () => { if (await api('/logout', 'POST')) location.reload() }, 'exit')
  $('#foot').append(el('button.find', { type: 'button', onclick: palette }, icon('search'), el('span', 'Chercher'), el('kbd', navigator.platform.startsWith('Mac') ? '⌘K' : 'Ctrl K')), theme, exit)
}

async function show(force) {
  const r = rabbit() ? route() : 'bienvenue'
  if (r === current && !force) return
  if (update?.dirty?.() && !await ask('Quitter sans enregistrer ?', 'Des réglages ont changé.', 'Quitter', true)) { history.replaceState(null, '', '#/' + current); return }
  const swap = () => {
    update?.leave?.()
    current = r
    const page = $('#page'), root = el('div.page', { class: 'p-' + (r || 'accueil') })
    const [title, , build, hint] = PAGES[r] || ['Bienvenue', , setup]
    if (hint) root.append(el('header.title', el('h1', title), el('p', hint)))
    update = build(root) || (() => {})
    page.replaceChildren(root)
    refresh()
    document.title = (settings()?.name ? settings().name + ', ' : '') + title.toLowerCase()
    $$('#nav a').forEach(a => a.dataset.r === r ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'))
    $('#side').classList.remove('open'); $('#nav .plus').ariaExpanded = 'false'
    scrollTo(0, 0)
  }
  if (document.startViewTransition && here && !matchMedia('(prefers-reduced-motion: reduce)').matches) document.startViewTransition(swap); else swap()
  here = true
}

function refresh() {
  const r = rabbit(), n = unread(), list = store.status.rabbits
  updateStage()
  if (r || current === 'bienvenue') update()
  const c = $('#nav .count'); c.hidden = !n; c.textContent = n
  const who = JSON.stringify([store.mac, store.online, list.map(x => [x.mac, x.settings.name, x.online])])
  if (who !== $('#who').dataset.key) {
    $('#who').dataset.key = who
    $('#who').replaceChildren(...list.map(x => el('button', { type: 'button', 'aria-pressed': String(x.mac === store.mac), class: x.online && store.online ? 'on' : '', onclick: () => choose(x.mac) }, el('i'), el('span', x.settings.name))))
  }
  $('#foot .exit').hidden = !store.status.locked
}

/** Everything, one shortcut away. */
function palette() {
  if ($('dialog.palette')) return
  const go = r => () => { location.hash = '#/' + r }
  const all = [...Object.entries(PAGES).map(([r, p]) => [p[1], p[0], 'Aller à', go(r)])]
  if (rabbit()) all.push(...shortcuts().map(c => [iconOf(c.action), c.name, 'Raccourci', () => act(c.action, c.name)]),
    ...Object.entries(ACTIONS).filter(([, d]) => !d[3] || d[3] === 'jingle' || d[3] === 'number').map(([type, d]) => [d[1], d[2], d[0], () => act({ type }, d[2])]),
    ...sounds().map(f => ['music', bare(f), 'Son', () => act({ type: 'sound', value: f }, bare(f))]), ...dances().map(f => ['wand-sparkles', bare(f), 'Danse', () => act({ type: 'chor', value: f }, bare(f))]), ['command', 'Autre action…', '', anything])
  const plain = t => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
  let some = all, at = 0
  const input = el('input', { type: 'text', placeholder: 'Une page, une action, un son…', 'aria-label': 'Chercher', role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'found' }), list = el('ul', { id: 'found', role: 'listbox' })
  const run = x => { d.close(); x?.[3]() }
  const draw = () => {
    const say = input.value.trim()
    some = all.filter(x => plain(x[1] + ' ' + x[2]).includes(plain(say)))
    if (say && rabbit()) some.push(['megaphone', `Dire « ${say} »`, 'Parler', () => act({ type: 'say', value: say }, 'Il le dit')])
    at = Math.min(at, some.length - 1)
    list.replaceChildren(...some.map((x, i) => el('li', { role: 'option', id: 'o' + i, 'aria-selected': String(i === at), onclick: () => run(x), onpointermove: () => { if (at !== i) { at = i; mark() } } }, icon(x[0]), el('span.grow', x[1]), el('small', x[2]))))
    mark()
  }
  const mark = () => { $$('li', list).forEach((l, i) => l.setAttribute('aria-selected', String(i === at))); input.setAttribute('aria-activedescendant', 'o' + at) }
  input.oninput = () => { at = 0; draw() }
  input.onkeydown = e => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key]
    if (step) { e.preventDefault(); at = (at + step + some.length) % some.length; mark(); list.children[at]?.scrollIntoView({ block: 'nearest' }) } else if (e.key === 'Enter') { e.preventDefault(); run(some[at]) }
  }
  const d = el('dialog.palette', el('div.search', icon('search'), input), list)
  d.onclick = e => e.target === d && d.close()
  d.onclose = () => d.remove()
  document.body.append(d); d.showModal(); draw()
}

addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); palette() } })
addEventListener('hashchange', () => show($('#page .page')?.leaveFreely))
addEventListener('beforeunload', e => { if (update?.dirty?.()) e.preventDefault() })
document.addEventListener('pointerdown', e => { if (!e.target.closest('#side')) $('#side').classList.remove('open') })

// in the page itself, so that icons still show when the server is away
fetch('assets/icons.svg').then(r => r.text()).then(t => { const svg = new DOMParser().parseFromString(t, 'image/svg+xml').documentElement; svg.setAttribute('hidden', ''); document.body.append(svg) })
nav()
fetch('assets/radios.json').then(r => r.json()).then(r => store.radios = r).catch(() => {}).then(load).then(() => {
  if (!store.status) return toast('Le serveur ne répond pas.', 'bad')
  show()
  onChange(other => { if (other || !!rabbit() === (current === 'bienvenue')) show(true); else refresh() })
  follow()
})
